"""Coins near their high: buy the big coins closest to their 60-day high, bet against the ones furthest below it.
Paper research only.

Half of the money in use is on each side, so the account does not depend on the whole market going up or down. It
looks at the 20 most traded coins of the month, once a day at midnight UTC:
  buys   the 4 nearest their 60-day high; sold when a coin is no longer among the nearest 8
  shorts the 4 furthest below their 60-day high; closed when a coin is no longer among the furthest 8
  size   calmer coins get more, 70% of the account in total, no coin above 17.5%
  stop   35% against the entry on every trade
Costs: 0.08% a side on BTC, ETH and SOL, 0.15% on every other coin, 0.05% more on a stop, 0.024% a day for holding a
buy. Shorts are credited nothing. Prices are Binance's public daily candles (no key). The month's coins are kept in
data/near_coins.json. Tested in research/new_ideas/, with the coins that later died included.

This account has its own replay because the desk's engine only knows Bitcoin, Ethereum and Solana.
"""
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor

from . import data as D
from .strategies import Strategy

DAY = 86400
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
SEED = os.path.join(os.path.dirname(ROOT), "research", "new_ideas", "coins.json")
BINANCE = "https://data-api.binance.vision/api/v3/"
MONTH0, MONTH = 1543622400, 30 * DAY  # the list of coins is made again every 30 days
MAJOR = ("BTC", "ETH", "SOL")
NOT_COINS = {"USDC", "BUSD", "TUSD", "PAX", "USDP", "FDUSD", "DAI", "USDS", "USDSB", "SUSD", "UST", "USTC", "EUR", "GBP", "AUD",
             "TRY", "RUB", "BRL", "JPY", "AEUR", "EURI", "PAXG", "XAUT", "WBTC", "WBETH", "BETH", "BNSOL", "USD1", "USDE",
             "XUSD", "BFUSD", "RLUSD", "U"}
B_COINS = {"BNB", "SHIB", "ARB", "CKB", "GNB", "BB", "TRB", "YB", "OMB"}  # any other name ending in B is a stock token
_LAST = {}  # root -> candles of the last good download


def _leveraged(n):
    return any(n.endswith(x) and len(n) > len(x) + 1 for x in ("UP", "DOWN", "BULL", "BEAR")) and n not in ("JUP", "SYRUP", "SUPER")


def is_coin(n):
    return n.isascii() and n.isalnum() and n not in NOT_COINS and not _leveraged(n)


def is_stock(n):
    return n.endswith("B") and n not in B_COINS


def month_of(t):
    return int(t - (t - MONTH0) % MONTH)


def _days(coin, limit, end=None):
    """[(day number, open, high, low, close, dollars traded)], the running day last."""
    u = BINANCE + "klines?symbol=%sUSDT&interval=1d&limit=%d" % (coin, limit)
    return [(int(r[0]) // 1000 // DAY, float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[7]))
            for r in D._get(u + ("&endTime=%d" % (end * 1000 - 1) if end else ""))]


def pick_coins(month, days=_days):
    """The 20 most traded coins of the 30 days before `month`, listed for at least 120 days."""
    rows = [r for r in D._get(BINANCE + "ticker/24hr?type=MINI") if r["symbol"].endswith("USDT") and is_coin(r["symbol"][:-4])]
    busy = [r["symbol"][:-4] for r in sorted(rows, key=lambda r: -float(r["quoteVolume"]))[:80]]
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(lambda n: days(n, 130, month), busy))
    score = [(sum(x[5] for x in g[-30:]), n) for n, g in zip(busy, got) if len(g) >= 120 and month // DAY - g[-1][0] <= 2]
    return [n for _, n in sorted(score, reverse=True)[:20]]


def _read(p):
    try:
        with open(p, encoding="utf-8") as f:
            return {int(k): v for k, v in json.load(f).items()}
    except (OSError, ValueError):
        return {}


def coins(root, start, now, fetch=True):
    """{month start: its coins} for every month from start to now. A finished list never changes."""
    p = os.path.join(root, "near_coins.json")
    have = dict(_read(SEED), **_read(p))
    want = range(month_of(start), int(now) + 1, MONTH)
    new = [m for m in want if m not in have]
    if new and fetch:
        for m in new:
            have[m] = pick_coins(m)
        os.makedirs(root, exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump({str(m): have[m] for m in sorted(have) if m >= want[0]}, f)
        os.replace(p + ".tmp", p)
    return {m: have[m] for m in want if m in have}


def candles(root, names, start, now, fetch=True):
    """Daily candles since 100 days before start; the last good download is used when Binance does not answer."""
    if fetch:
        n = min(1000, int((now - start) // DAY) + 102)
        with ThreadPoolExecutor(6) as ex:
            _LAST[root] = dict(zip(names, ex.map(lambda c: _days(c, n), names)))
    return _LAST.get(root) or {}


def _stats(rows, look):
    """{day: (nearness to the high, daily swing)} from closed days."""
    out, c = {}, [r[4] for r in rows]
    sq = [0.0] + [min(5.0, max(-.99, c[i] / c[i - 1] - 1)) ** 2 for i in range(1, len(c))]
    cum = [0.0]
    for x in sq:
        cum.append(cum[-1] + x)
    for i in range(max(look - 1, 30), len(rows)):
        top = max(r[2] for r in rows[i - look + 1:i + 1])
        out[rows[i][0]] = (c[i] / top, math.sqrt((cum[i + 1] - cum[i - 29]) / 30) + 1e-4)
    return out


def play(data, months, start, now, p, equity=10000.0, kill_at=None):
    """Replay the account day by day. data: {coin: daily rows}, months: {month start: coins}. After kill_at (the kill
    switch) everything is closed at the next daily look and nothing new is opened."""
    rows = {n: {r[0]: r for r in v} for n, v in data.items() if v}
    st = {n: _stats(v, int(p["high_days"])) for n, v in data.items() if v}
    top, keep, stop, use = int(p["top"]), int(p["keep"]), p["stop_pct"], p["size"]
    today, cash, pos, trades, curve = int(now) // DAY, equity, {}, [], [(int(start), equity)]

    def rate(n):
        return .0008 if n in MAJOR else .0015

    def close(n, px, why, t):
        nonlocal cash
        x = pos.pop(n)
        fee = (rate(n) + (.0005 if why == "stop" else 0)) * x["qty"] * px
        gross = x["side"] * x["qty"] * (px - x["entry"])
        cash += gross - fee
        net = gross - fee - x["fees"] - x["funding"]
        trades.append(dict(x, t1=t, exit=px, why=why, gross=gross, fees=x["fees"] + fee, pnl=net, R=net / x["risk_usd"],
                           hours=(t - x["t0"]) / 3600.0, variant=0))

    def worth(px):
        return cash + sum(x["side"] * x["qty"] * (px[n] - x["entry"]) for n, x in pos.items())

    seen = {}
    for d in range(int(start) // DAY, today + 1):
        t, over = (d + 1) * DAY, d < today
        for n in list(pos):
            r, x = rows[n].get(d), pos[n]
            if r is None:  # no price that day: taken off the exchange, so out at the last price
                if over:
                    close(n, seen[n], "delisted", t)
                continue
            if x["side"] > 0 and over:
                f = .00024 * x["qty"] * seen[n]
                x["funding"] += f
                cash -= f
            hit = r[3] <= x["stop"] if x["side"] > 0 else r[2] >= x["stop"]
            px = (min if x["side"] > 0 else max)(r[1], x["stop"]) if hit else r[4]
            if hit and over:
                close(n, px, "stop", t)
            seen[n] = px
        killed = kill_at is not None and t >= kill_at
        if killed:
            for n in list(pos):
                close(n, seen[n], "kill_switch", min(t, int(now)))
        if not over:
            break
        e = worth(seen)
        names = [n for n in months.get(month_of(d * DAY), []) if n in st and d in st[n] and not is_stock(n)]
        if len(names) >= 10 and e > .02 * equity and not killed:
            order = sorted(names, key=lambda n: -st[n][d][0])
            k = min(keep, len(order) // 2)
            stay = {1: set(order[:k]), -1: set(order[-k:])}
            for n in list(pos):
                if n not in stay[pos[n]["side"]]:
                    close(n, rows[n][d][4], "signal", t)
            for side, line in ((1, order), (-1, order[::-1])):
                pick = line[:top]
                w = [1 / st[n][d][1] for n in pick]
                have = sum(x["side"] == side for x in pos.values())
                for n, v in zip(pick, w):
                    if have >= top or n in pos:
                        continue
                    px = rows[n][d][4]
                    q = min(v / sum(w) * use / 2, use / 4) * e / px
                    fee = rate(n) * q * px
                    cash -= fee
                    pos[n] = {"sym": n, "side": side, "t0": t, "entry": px, "stop": px * (1 - side * stop), "target": None,
                              "qty": q, "fees": fee, "funding": 0.0, "risk_usd": q * px * stop, "size_mult": 1.0, "feat": {}}
                    seen[n] = px
                    have += 1
        curve.append((t, worth(seen)))
    if now > curve[-1][0]:
        curve.append((int(now), worth(seen)))
    opened = [dict(x, unrealized=x["side"] * x["qty"] * (seen[n] - x["entry"]) - x["fees"] - x["funding"])
              for n, x in sorted(pos.items())]
    return {"trades": trades, "curve": curve, "open": opened, "events": [], "pending": []}


class NearHigh(Strategy):
    """Buys the big coins closest to their 60-day high and bets against the ones furthest below it."""
    id = "near_high"
    name = "Coins near their high"
    family = "relative strength"
    source = "Desk research 2026-12-30, research/new_ideas"
    cadence = "slow"
    defaults = {"high_days": 60, "top": 4, "keep": 8, "stop_pct": 0.35, "size": 0.7}

    @classmethod
    def replay(cls, params, start, now, equity, fetch=True, root=ROOT, kill_at=None):
        months = coins(root, start, now, fetch)
        names = sorted({n for v in months.values() for n in v if not is_stock(n)})
        data = candles(root, names, start, now, fetch)
        if not data:
            raise RuntimeError("no prices for %s yet" % cls.name)
        return play(data, months, start, now, dict(cls.defaults, **params), equity, kill_at)
