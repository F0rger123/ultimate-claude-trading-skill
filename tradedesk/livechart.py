"""Live trade chart for the phone: candles around one paper trade, its entry, stop and take-profit, and the
latest Coinbase price. Public market data only (no keys); short in-memory caches keep the desk polite."""
import json
import re
import threading
import time
import urllib.request

from . import data as D
from . import paper as PA
from . import portfolio as P

TICKER = "https://api.exchange.coinbase.com/products/%s/ticker"
GRANS = (60, 300, 900, 3600, 21600, 86400)
_LOCK = threading.Lock()
_PRICE = {}  # sym -> (fetched at, price)
_CANDLES = {}  # (sym, gran, start) -> (fetched at, bars)


def _get(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": D.UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


BINANCE = "https://data-api.binance.vision/api/v3/"  # coins outside D.PERPS: the same prices their account uses
_IV = {60: "1m", 300: "5m", 900: "15m", 3600: "1h", 21600: "6h", 86400: "1d"}


def _known(sym):
    if sym not in D.PERPS and not re.fullmatch(r"[A-Z0-9]{1,12}", sym or ""):
        raise ValueError("unknown coin")
    return sym in D.PERPS


def _fetch(sym, gran, start, end):
    if _known(sym):
        return D.fetch_spot(D.PERPS[sym]["spot"], gran, start, end, sleep=0.0)
    rows = _get(BINANCE + "klines?symbol=%sUSDT&interval=%s&limit=1000&startTime=%d&endTime=%d" % (sym, _IV[gran], start * 1000, end * 1000 - 1))
    return [(int(r[0]) // 1000,) + tuple(float(v) for v in r[1:6]) for r in rows]


def _px(x):
    """Prices keep 6 decimals, small coins 8 significant digits."""
    return round(x, 6) if abs(x) >= 1 else float("%.8g" % x)


def price(sym, max_age=2.0):
    """Latest spot trade price; cached for a couple of seconds."""
    now = time.time()
    with _LOCK:
        hit = _PRICE.get(sym)
        if hit and now - hit[0] < max_age:
            return hit[1]
    px = float(_get(TICKER % D.PERPS[sym]["spot"] if _known(sym) else BINANCE + "ticker/price?symbol=%sUSDT" % sym)["price"])
    with _LOCK:
        _PRICE[sym] = (now, px)
    return px


def _gran(span, cadence):
    """Smallest candle size that shows the whole trade in at most ~240 candles (5m for fast accounts)."""
    floor = 300 if cadence == "fast" else 900
    for g in GRANS:
        if g >= floor and span / g <= 240:
            return g
    return GRANS[-1]


def candles(sym, gran, start, end, max_age=20.0):
    key = (sym, gran, start - start % gran)
    now = time.time()
    with _LOCK:
        hit = _CANDLES.get(key)
        if hit and now - hit[0] < max_age and hit[1] and hit[1][-1][0] + gran >= end - gran:
            return hit[1]
    bars = _fetch(sym, gran, start, end + gran)
    with _LOCK:
        if len(_CANDLES) > 64:
            _CANDLES.clear()
        _CANDLES[key] = (now, bars)
    return bars


def find(bk, sym, t0):
    for x in bk["open"]:
        if x["sym"] == sym and int(x["t0"]) == t0:
            return x, True
    for x in bk["trades"]:
        if x["sym"] == sym and int(x["t0"]) == t0:
            return x, False
    return None, False


def trade_chart(state_dir, account, sym, t0, now=None):
    now = int(now or time.time())
    bk = PA.load_book(state_dir, account)
    if not bk:
        raise ValueError("unknown account")
    x, is_open = find(bk, sym, int(t0))
    if x is None:
        raise ValueError("trade not found (it may have closed and been replayed)")
    spec = next((b for b in PA.roster(state_dir) if b["id"] == account), {})
    cadence = bk.get("cadence", "slow")
    t_end = now if is_open else int(x["t1"])
    span = max(t_end - int(x["t0"]), 3600)
    g = _gran(span * 1.6, cadence)
    start = int(x["t0"]) - max(int(span * 0.5), 40 * g)
    end = now if is_open else min(now, t_end + max(int(span * 0.15), 12 * g))
    bars = candles(sym, g, start - start % g, end)
    try:
        live = price(sym)
    except Exception:
        live = bars[-1][4] if bars else None
    spot = bk.get("mode") == "spot"
    k = P.SPOT_COSTS if spot else P.PERP_COSTS
    exit_rule = ""
    try:
        from . import explain as EX
        exit_rule = (spec.get("explain") or EX.explain(spec["cls"]) or {}).get("exit", "") if spec.get("cls") else ""
    except Exception:
        pass
    out = {"account": account, "account_name": bk["name"], "sym": sym, "side": x["side"], "open": is_open,
           "mode": bk.get("mode"), "qty": x["qty"], "entry": x["entry"], "stop": x["stop"], "target": x.get("target"),
           "t0": int(x["t0"]), "t1": None if is_open else int(x["t1"]), "exit": None if is_open else x["exit"],
           "why": None if is_open else x.get("why"), "fees_paid": x.get("fees", 0.0), "funding": x.get("funding", 0.0),
           "exit_fee_rate": k["taker"] + k.get("slip", 0.0), "risk_usd": x.get("risk_usd"),
           "start_equity": bk["start_equity"], "pnl": x["unrealized"] if is_open else x["pnl"],
           "price": live, "price_t": now, "gran": g, "exit_rule": exit_rule,
           "candles": [[b[0]] + [_px(v) for v in b[1:5]] for b in bars]}
    return out


SIGNAL_GRANS = (300, 900, 3600, 21600, 86400)
SIGNAL_BARS = 200


def signal_chart(state_dir, account, sym, gran, end=None, now=None):
    """Candles for one coin at the chosen candle size, with every paper buy and sell of one account (or of all
    accounts with "all") that falls in the window: where each trade opened, where it closed, and why."""
    now = int(now or time.time())
    if sym not in D.PERPS:
        raise ValueError("unknown coin")
    gran = int(gran)
    if gran not in SIGNAL_GRANS:
        raise ValueError("candle size must be one of %s" % (SIGNAL_GRANS,))
    end = min(int(end or now), now)
    end -= end % gran
    start = end - (SIGNAL_BARS - 1) * gran
    bars = candles(sym, gran, start, end + gran, max_age=20.0 if end >= now - gran else 3600.0)
    bars = [b for b in bars if start <= b[0] <= end]
    ids = [b["id"] for b in PA.roster(state_dir)] if account == "all" else [account]
    names = PA.names(state_dir)
    marks = []
    for bid in ids:
        bk = PA.load_book(state_dir, bid)
        if not bk:
            if account != "all":
                raise ValueError("unknown account")
            continue
        for x, is_open in [(x, True) for x in bk["open"]] + [(x, False) for x in bk["trades"]]:
            if x["sym"] != sym:
                continue
            t0, t1 = int(x["t0"]), (None if is_open else int(x["t1"]))
            if t0 > end + gran or (t1 if t1 is not None else now) < start:
                continue
            marks.append({"account": bid, "account_name": names.get(bid, bk["name"]), "side": x["side"],
                          "t0": t0, "entry": x["entry"], "t1": t1, "exit": None if is_open else x["exit"],
                          "why": None if is_open else x.get("why"), "open": is_open,
                          "pnl": x["unrealized"] if is_open else x["pnl"], "stop": x["stop"], "target": x.get("target")})
    marks.sort(key=lambda m: m["t0"])
    try:
        live = price(sym) if end >= now - gran else None
    except Exception:
        live = None
    return {"account": account, "sym": sym, "gran": gran, "start": start, "end": end, "latest": end >= now - gran,
            "price": live, "grans": list(SIGNAL_GRANS), "marks": marks,
            "candles": [[b[0]] + [_px(v) for v in b[1:5]] for b in bars]}
