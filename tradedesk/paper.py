"""Live paper trading: separate simulated accounts ("books"), each running one strategy on the SAME
portfolio engine as the research.

How it works (forward-only, no look-ahead):
- Each book gets a fixed start time the first time it runs (state/paper/start.json).
- Slow books update every hour on hourly candles; fast books update every 5 minutes on 5-minute candles.
  Each update replays the book from its start to the latest closed bar. Signals only see past bars and fill
  at the next bar's open, so a replay reproduces the same history and adds the new bars on top: the same
  code for backtest and paper.
- Results go to state/paper/<book>.json (one file per account, for the app's account switcher) and an
  aggregate of all books goes into the journal (mode "paper"). Nothing here can place a real order.

Assumptions (label them in anything you publish):
- Prices are Coinbase SPOT candles. Perp books use the perp cost model on those prices
  (basis ignored; funding ASSUMED 0.001%/h against longs).
- Spot fees 0.90% taker per side (assumed entry tier). Perp 0.06% + 0.02% per side.
- The fast books LOST MONEY after costs in the backtests (reports/legacy/tournament-latest.md). They run so
  the owner can watch fast trading on live prices, not because the evidence supports them.
"""
import glob
import json
import os
import re
import time

from . import candidates as C
from . import data as D
from . import library as LIB
from . import portfolio as P
from . import risk as RK
from . import strategies as S
from .market import Market

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYMS = ["BTC", "ETH", "SOL"]
RISK = 0.01  # within the owner's 1% ceiling; the live target is 0.5%
FUNDING = 0.00001

BOOKS = [
    {"id": "pb_trend_perp", "name": "Trend ensemble (perp)", "cls": S.TrendEnsemble, "report": "trend_ensemble-perp",
     "mode": "perp", "equity": 10000.0, "cadence": "slow", "note": "Best corrected backtest; daily signals"},
    {"id": "pb_vmt_perp", "name": "Vol-managed trend (perp)", "cls": C.VolManagedTrend, "report": "vol_managed_trend-perp",
     "mode": "perp", "equity": 10000.0, "cadence": "slow", "note": "Daily signals, volatility-scaled size"},
    {"id": "pb_breakout_perp", "name": "Vol-filtered breakout (perp)", "cls": C.VolFilteredBreakout,
     "report": "vol_filtered_breakout-perp", "mode": "perp", "equity": 10000.0, "cadence": "slow",
     "note": "Daily channel breakouts"},
    {"id": "pb_rotation_spot", "name": "Weekly rotation (spot)", "cls": C.WeeklyStrengthRotation,
     "report": "weekly_strength_rotation-spot", "mode": "spot", "equity": 10000.0, "cadence": "slow",
     "note": "Holds the strongest coin, rebalanced Mondays"},
    # id kept from the $50 days so its history stays in one file; owner raised it to $100 on 2026-11-27
    {"id": "pb_pilot_spot50", "name": "$100 spot pilot mirror", "cls": LIB.DailyTSMOMATR,
     "params": {"momentum_days": 90, "stop_atr": 2.5},
     "mode": "spot", "equity": 100.0, "cadence": "slow", "protected": True,
     "note": "What a real $100 pilot would do (buys only, spot fees). Never rotated out"},
    {"id": "pb_fast_mtf", "name": "Fast: 4-timeframe alignment (5m)", "cls": S.MTFQuick, "mode": "perp",
     "equity": 10000.0, "cadence": "fast",
     "note": "Your 1h/30m/15m/5m method. Checked every 5 min, trades about once a day. Lost money after costs in backtests"},
    {"id": "pb_fast_vwap", "name": "Fast: VWAP reclaim (5m)", "cls": S.VWAPReclaim, "mode": "perp",
     "equity": 10000.0, "cadence": "fast",
     "note": "US-session VWAP reclaims, 8 AM-3 PM ET only. About 1-2 trades a day. Lost money after costs in backtests"},
    {"id": "pb_fast_rsi2", "name": "Fast: RSI(2) dip-buy (15m)", "cls": S.RSI2Reversion, "mode": "perp",
     "equity": 10000.0, "cadence": "fast",
     "note": "Short-term mean reversion. About 2-3 trades a day. Lost money after costs in backtests"},
    # Small size and one position at a time, so fees drain it slowly; it still stops itself at -10% like every book.
    {"id": "pb_fast_scalp10", "name": "Fast: 10-minute scalper (5m)", "cls": S.Scalp10, "mode": "perp",
     "equity": 10000.0, "cadence": "fast", "risk": 0.0025, "pos_lev": 0.1, "gross_lev": 0.1,
     "note": "Trades about every 10 minutes, one coin at a time, small size. Fees make it lose in tests; "
             "expect it to hit its -10% stop in about a week"},
]
SEED_IDS = {b["id"] for b in BOOKS}
from . import library as LIB  # noqa: E402  strategies added from the research bank
from . import basket as BK
from . import rules as RU  # noqa: E402
from . import manual as MAN  # noqa: E402
from . import combo as CB  # noqa: E402
from . import premium as PR  # noqa: E402
from . import nearhigh as NH  # noqa: E402

REGISTRY = {c.id: c for c in S.ALL + [S.Scalp10] + C.ALL + LIB.ALL + [BK.Basket, RU.RuleStrategy, MAN.ManualStrategy, PR.USPremium,
                                                              NH.NearHigh]}
FAST_WARMUP_DAYS = 30
_SAFE_ID = re.compile(r"^pb_[a-z0-9_]{1,60}$")


# ---------------- roster: the accounts running now (BOOKS is only the first roster)
def _roster_path(state_dir):
    return os.path.join(state_dir, "paper", "roster.json")


def _spec(b):
    d = {k: v for k, v in b.items() if k != "cls"}
    d["cls"] = b["cls"].id if isinstance(b["cls"], type) else b["cls"]
    return d


def roster(state_dir):
    """Active accounts: state/paper/roster.json once the weekly shake-up has written it, else BOOKS."""
    p = _roster_path(state_dir)
    specs = [_spec(b) for b in BOOKS]
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                specs = json.load(f)
        except (OSError, ValueError):
            pass  # a half-written file never stops the desk; the next read gets the new one
    return [dict(d, cls=REGISTRY[d["cls"]]) for d in specs if d.get("cls") in REGISTRY]


def save_roster(state_dir, books):
    from . import freeze as FZ
    bad = FZ.changed(state_dir, books)
    if bad:
        raise ValueError("frozen settings cannot be changed: %s. Add a new account instead" % ", ".join(bad))
    p = _roster_path(state_dir)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump([_spec(b) for b in books], f, indent=1)
    os.replace(p + ".tmp", p)


def retired_books(state_dir):
    out = []
    for p in sorted(glob.glob(os.path.join(state_dir, "paper", "retired", "pb_*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                out.append(json.load(f))
        except (OSError, ValueError):
            continue
    return out


def retire(state_dir, book_id, reason, now=None):
    """Move an account out of the roster into paper/retired/. Its result leaves the "All accounts" total (owner, 2026-11-10)."""
    bk = load_book(state_dir, book_id)
    if bk is None:
        return None
    bk.update(retired=int(now or time.time()), retired_reason=reason, open=[], pending=[])
    d = os.path.join(state_dir, "paper", "retired")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, book_id + ".json"), "w", encoding="utf-8") as f:
        json.dump(bk, f, default=str)
    os.remove(os.path.join(state_dir, "paper", book_id + ".json"))
    return bk


def names(state_dir):
    out = {b["id"]: b["name"] + " (retired)" for b in retired_books(state_dir)}
    out.update({b["id"]: b["name"] for b in roster(state_dir) + CB.specs(state_dir)})
    return out


def latest_params(report):
    """Parameters chosen by the most recent walk-forward window of the corrected tournament."""
    if not report:
        return {}, None
    p = os.path.join(ROOT, "reports", "corrected", report + ".json")
    if not os.path.exists(p):
        return {}, None
    with open(p, encoding="utf-8") as f:
        r = json.load(f)
    w = [x for x in r.get("windows", []) if x.get("params") is not None]
    cs, ts = r.get("curve_stats", {}), r.get("trade_stats", {})
    bt = {"oos_trades": ts.get("trades"), "pf": ts.get("profit_factor"), "avg_R": ts.get("avg_R"),
          "max_dd": cs.get("max_dd_daily"), "cagr": cs.get("cagr"), "sharpe": cs.get("sharpe")}
    return (dict(w[-1]["params"]) if w else {}), bt


# Per-account drawdown brake on paper accounts: off (owner, 2026-11-25). With it on, a paper account that dipped
# 10% from its high stopped taking trades for good, because nothing ever resumed it (the owner's original froze on
# Nov 20 and missed every trade after). The owner's drawdown rules still protect the real-money side (desk.py), and
# the whole paper desk still turns the kill switch on at max_drawdown_pct (rebuild below).
PAPER_DD_BRAKE = False


def _cfg(book, rules=None):
    """rules: the owner's rules.json; paper accounts follow its risk_pct (never above 1%) and
    max_trades_per_day (per account). Without rules (research tests) the defaults apply."""
    risk = min(RISK, (rules or {}).get("risk_pct", RISK), book.get("risk", RISK))
    cap = (rules or {}).get("max_trades_per_day")
    cap_from = (rules or {}).get("_cap_from")
    pause = {"stop_streak": book.get("stop_streak"), "streak_pause_s": int(3600 * book.get("streak_pause_h", 24))}
    if book["mode"] == "spot":
        return P.Config("spot", equity=book["equity"], risk=risk, pos_lev=1.0, gross_lev=1.0, dd_policy=PAPER_DD_BRAKE,
                        resume_days=10 ** 6, min_notional=1.0, max_trades_day=cap, cap_from=cap_from, **pause)
    # a book may only set smaller risk or leverage than the defaults, never larger
    return P.Config("perp", equity=book["equity"], risk=risk,
                    pos_lev=min(1.5, book.get("pos_lev", 1.5)), gross_lev=min(1.5, book.get("gross_lev", 1.5)),
                    dd_policy=PAPER_DD_BRAKE, resume_days=10 ** 6, funding_per_h=FUNDING, max_trades_day=cap,
                    cap_from=cap_from, **pause)


PILOT = "pb_pilot_spot50"  # mirrors a real $100 pilot: keeps its own $100, outside the split


def allocation(rules, active):
    """Dollars each paper account is shown with: the paper budget split evenly (the pilot mirror keeps $100)."""
    n = len([b for b in active if b["id"] != PILOT]) or 1
    return float((rules or {}).get("paper_total_usd", 50000.0)) / n


def _scale(res, k):
    """Show a simulated account at its share of the budget. Every trade stays exactly as simulated (same
    entries, exits and percentages); only the dollar amounts are multiplied by k."""
    res["sim_equity"], res["scale"] = res["start_equity"], k
    for key in ("start_equity", "equity", "pnl"):
        res[key] = res[key] * k
    res["curve"] = [[t, round(e * k, 2)] for t, e in res["curve"]]
    for x in res["trades"]:
        for key in ("qty", "gross", "fees", "funding", "pnl", "risk_usd"):
            if key in x:
                x[key] = x[key] * k
    for x in res["open"]:
        for key in ("qty", "fees", "funding", "unrealized", "risk_usd"):
            if key in x:
                x[key] = x[key] * k
    return res


def _variants(markets, book, params):
    if book["cls"] is C.WeeklyStrengthRotation:
        coord = C.RotationCoordinator(markets, params.get("lookback", 90))
        out = {s: [book["cls"](m, coordinator=coord, **params)] for s, m in markets.items()}
    else:
        p = dict(book.get("extra", {}), **params)
        out = {s: [book["cls"](m, **p)] for s, m in markets.items()}
    if book.get("skip"):  # an improved version from tradedesk/study.py: same rules, skips some conditions
        from .study import Filtered
        out = {s: [Filtered(v[0], book["skip"], s)] for s, v in out.items()}
    if book.get("market_days"):  # skips trades against the whole market's direction
        from .gauge import WithMarket, readings
        signs = readings(markets, int(book["market_days"]))
        out = {s: [WithMarket(v[0], signs)] for s, v in out.items()}
    return out


def _state(pdir, now, rules, active):
    sp = os.path.join(pdir, "start.json")
    st = {}
    if os.path.exists(sp):
        with open(sp, encoding="utf-8") as f:
            st = json.load(f)
    books = st.setdefault("books", {})
    live = st.setdefault("live", {})  # when each account really joined the desk (its trades before that are replayed)
    desk0 = st.get("start")
    if desk0 and not st.get("backfill_v"):
        # owner (2026-12-06): every strategy shows results from the desk's first day, so all accounts compare
        # over the same period. Trades before an account joined are a replay on real prices with fees.
        for k in list(books):
            if k != MAN.MANUAL and books[k] > desk0:
                live.setdefault(k, books[k])
                books[k] = desk0
        st["backfill_v"] = 1
    for b in active:
        if b["id"] not in books:
            gran = 3600 if b["cadence"] == "slow" else 300
            if b["id"] == MAN.MANUAL and b.get("added"):  # from the first tap, even if the desk runs a bar later
                books[b["id"]] = int(b["added"]) - int(b["added"]) % gran
            else:
                live[b["id"]] = now - now % gran
                books[b["id"]] = desk0 - desk0 % gran if desk0 else now - now % gran
    st.setdefault("trade_cap_from", now - now % 300)  # owner's daily trade cap applies from here on
    ids = {b["id"] for b in active}
    for k in [k for k in books if k not in ids]:
        books.pop(k)  # retired by the weekly shake-up
        live.pop(k, None)
    if rules.get("kill_switch") and not st.get("kill_at"):
        st["kill_at"] = now - now % 300
    elif not rules.get("kill_switch") and st.get("kill_at"):
        st.pop("kill_at")  # owner resumed: new entries allowed from now on
        st.setdefault("resumes", []).append(now)
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(st, f)
    return st


_CACHE = {}  # (symbol, gran) -> bars kept in memory between updates; the file is rewritten at most hourly
_SAVED = {}


def _bars(s, gran, now, fetch):
    root = os.path.join(ROOT, "data")
    key = (s, gran)
    path = D.cache_path(root, D.PERPS[s]["spot"], gran)
    if key not in _CACHE:
        _CACHE[key] = D.load(path) if os.path.exists(path) else \
            D.update_cache(root, D.PERPS[s]["spot"], gran, days=730, log=lambda *a: None)
        _SAVED[key] = now
    bars = _CACHE[key]
    if fetch:
        end = now - now % gran
        # Coinbase keeps finishing a candle for a little while after it closes, so a candle fetched right after
        # its close can be incomplete. Refetch the last few candles every time, and the last 2 days once an hour
        # (also after the computer was off), replacing what is cached (audit 2026-12-21).
        deep = now - _CHECKED.get(key, 0) >= 3600
        back = REFRESH_DEEP_S if deep else REFRESH_BARS * gran
        a = min(bars[-1][0] + gran, end - back)
        if a < end:
            new = D.fetch_spot(D.PERPS[s]["spot"], gran, a, end)
            if new:
                _merge(bars, new)
            if deep:
                _CHECKED[key] = now
        if now - _SAVED.get(key, 0) >= 3600:
            D.save(path, bars)
            _SAVED[key] = now
    return bars


REFRESH_BARS = 6
REFRESH_DEEP_S = 2 * 86400
_CHECKED = {}


def _merge(bars, new):
    """Put fresh candles into the cached list in place: replace those already there, append the rest."""
    first = new[0][0]
    k = len(bars)
    while k > 0 and bars[k - 1][0] >= first:
        k -= 1
    merged = {b[0]: b for b in bars[k:]}
    merged.update({b[0]: b for b in new})
    bars[k:] = [merged[t] for t in sorted(merged)]


def _markets(gran, now, fetch, since=None):
    markets, stale = {}, []
    for s in SYMS:
        bars = _bars(s, gran, now, fetch)
        if since is not None:
            bars = [b for b in bars if b[0] >= since]
        markets[s] = Market(bars, s, gran)
        if bars and now - (bars[-1][0] + gran) > 3 * max(gran, 3600):
            stale.append(s)
    return markets, stale


def _write_whole(path, data):
    """Write beside the file, then swap it in, so a reader (the phone link) never sees a half-written account."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, default=str)
    for k in range(20):
        try:
            return os.replace(tmp, path)
        except PermissionError:  # Windows: someone is reading it right now
            if k == 19:
                raise
            time.sleep(0.1)


def update(state_dir, journal, rules, log=print, now=None, fetch=True, cadence="slow"):
    """Refresh data and replay the books of one cadence; then rebuild the aggregate. Returns the summary."""
    now = int(now or time.time())
    pdir = os.path.join(state_dir, "paper")
    os.makedirs(pdir, exist_ok=True)
    active = roster(state_dir)
    st = _state(pdir, now, rules, active)
    rules = dict(rules, _cap_from=st.get("trade_cap_from"))
    books = [b for b in active if b["cadence"] == cadence]
    if not books:
        return rebuild(state_dir, journal, rules, now)
    gran = 3600 if cadence == "slow" else 300
    first = min(st["books"][b["id"]] for b in books)
    extra = [b for b in CB.copies(state_dir, active) if b["cadence"] == cadence]  # run only inside a combined account
    since = None if cadence == "slow" else first - FAST_WARMUP_DAYS * 86400
    markets, stale = _markets(gran, now, fetch, since)
    if fetch and any(b["cls"] is PR.USPremium for b in books + extra):
        try:
            PR.refresh(os.path.join(ROOT, "data"), now)
        except Exception as e:  # the last readings stay in use and no new day is acted on until they are back
            journal.event("warn", "US buyers' premium not updated: %s" % str(e)[:200])
    step = 1 if cadence == "slow" else 3  # stored curve resolution: hourly, or every 15 minutes
    results = []
    man = MAN.load(state_dir)  # the owner's own paper closes and orders, replayed every time
    for book in books + extra:
        if book.get("report"):
            params, bt = latest_params(book["report"])
        else:
            params, bt = dict(book.get("params") or {}), None
        if book["cls"] is MAN.ManualStrategy:
            params = dict(params, orders=man["orders"])
        start = st["books"][book.get("copy_of", book["id"])]
        cfg = _cfg(book, rules)
        cfg.manual_exits = {k: sorted(v) for k, v in MAN.exits_for(state_dir, book["id"], man).items()}
        if hasattr(book["cls"], "replay"):  # trades coins the engine has no prices for, so it brings its own replay
            try:
                r = book["cls"].replay(params, start, now, book["equity"], fetch, kill_at=st.get("kill_at"))
            except Exception as e:  # one source being down never stops the other accounts
                journal.event("warn", "%s not updated: %s" % (book["name"], str(e)[:200]))
                continue
        else:
            r = P.run(markets, _variants(markets, book, params), cfg, start_t=start, close_at_end=False,
                      kill_at=st.get("kill_at"))
        curve = r["curve"] or [(start, book["equity"])]
        eq = curve[-1][1]
        res = {"id": book["id"], "name": book["name"], "mode": book["mode"], "cadence": cadence,
               "note": book.get("note", ""), "params": params, "backtest": bt, "start": start,
               "live_from": st.get("live", {}).get(book["id"], start),
               "start_equity": book["equity"], "equity": eq, "pnl": eq - book["equity"], "updated": now,
               "closed": len(r["trades"]), "open": r["open"], "pending": r.get("pending", []), "stale": stale,
               "events": [list(e) for e in r["events"] if e[1] != "skip"][-20:],
               "skips": [list(e) for e in r["events"] if e[1] == "skip"][-10:],
               "curve": [[t, round(e, 2)] for t, e in curve[::step]] + [[curve[-1][0], round(curve[-1][1], 2)]],
               "trades": r["trades"], "protected": bool(book.get("protected")), "added": book.get("added"),
               "screen": book.get("screen")}
        if hasattr(book["cls"], "replay"):
            res["own_rules_only"] = True  # its trades cannot be closed by hand
        if book["cls"] is MAN.ManualStrategy:
            res["params"] = {"orders": len(params.get("orders") or [])}
        if book["id"] != PILOT:
            _scale(res, allocation(rules, active) / book["equity"])
        results.append(res)
    live = {b["id"] for b in roster(state_dir) + extra}  # the shake-up may have retired a book while this ran
    for res in results:
        if res["id"] in live:
            _write_whole(os.path.join(pdir, res["id"] + ".json"), res)
    if stale:
        journal.event("warn", "paper (%s): stale data for %s; signals wait" % (cadence, ",".join(stale)))
    return rebuild(state_dir, journal, rules, now)


def load_book(state_dir, book_id):
    if not book_id or not _SAFE_ID.match(book_id):
        return None
    p = os.path.join(state_dir, "paper", book_id + ".json")
    if not os.path.exists(p):
        combo = next((c for c in CB.specs(state_dir) if c["id"] == book_id), None)
        return CB.book(state_dir, combo) if combo else None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def rebuild(state_dir, journal, rules, now=None):
    """Aggregate all books into the journal (the app's 'All accounts' view) and the paper drawdown halt."""
    now = int(now or time.time())
    books = [x for x in (load_book(state_dir, b["id"]) for b in roster(state_dir)) if x]
    retired = retired_books(state_dir)
    # Owner's choice (2026-11-10): the 'All accounts' balance, chart and trade list show only the accounts
    # still running; a retired account's result is reported separately (retired_pnl). The paper drawdown
    # halt still uses the full record, retired losses included, so retiring a loser never loosens it.
    def pnl_series(group):
        agg = {}
        for bk in group:
            for t, e in bk["curve"]:
                agg.setdefault(int(t) - int(t) % 3600, {})[bk["id"]] = e - bk["start_equity"]
        last, out = {}, []
        for t in sorted(agg):
            last.update(agg[t])
            out.append((t, total0 + sum(last.values())))
        return out

    total0 = sum(bk["start_equity"] for bk in books)
    banked = sum(bk["equity"] - bk["start_equity"] for bk in retired)
    rows = [("closed", bk, x) for bk in books for x in bk["trades"]] + [("open", bk, x) for bk in books for x in bk["open"]]
    series = pnl_series(books)
    total = sum(bk["equity"] for bk in books)
    full = pnl_series(books + retired)
    peak = max([total0] + [e for _, e in full] + [total + banked])
    out = {"t": now, "books": [{k: v for k, v in bk.items() if k not in ("curve", "trades")} for bk in books],
           "total_start": total0, "total_equity": total, "retired_pnl": banked, "retired_count": len(retired),
           "total_with_retired": total + banked,
           "drawdown": (peak - (total + banked)) / peak if peak else 0.0}
    _write_journal(journal, series, rows)
    with open(os.path.join(state_dir, "paper", "summary.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=str)
    if out["drawdown"] >= rules["max_drawdown_pct"] and not rules["kill_switch"]:
        rules["kill_switch"] = True
        RK.save_rules(os.path.join(state_dir, "rules.json"), rules)
        journal.event("warn", "PAPER MAX DRAWDOWN %.1f%%: kill switch on" % (100 * out["drawdown"]))
    return out


def _write_journal(j, series, rows):
    """Replace the paper rows with the replayed state (idempotent)."""
    with j.lock:
        db = j.db
        db.execute("DELETE FROM trades WHERE mode='paper'")
        db.execute("DELETE FROM equity WHERE mode='paper'")
        db.executemany("INSERT INTO equity(t,mode,equity) VALUES(?,?,?)", [(int(t), "paper", e) for t, e in series])
        for kind, book, x in rows:
            feat = json.dumps({"book": book["name"]})
            if kind == "closed":
                db.execute("INSERT INTO trades(mode,strategy,symbol,side,contracts,entry,stop,target,t0,exit,t1,why,pnl_usd,"
                           "fees_usd,R,risk_usd,leverage,status,feat) VALUES('paper',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'closed',?)",
                           (book["id"], x["sym"], x["side"], x["qty"], x["entry"], x["stop"], None, int(x["t0"]),
                            x["exit"], int(x["t1"]), x["why"], x["pnl"], x["fees"] + x["funding"], x["R"],
                            x["risk_usd"], 0.0, feat))
            else:
                r = x["unrealized"] / x["risk_usd"] if x["risk_usd"] else 0.0
                db.execute("INSERT INTO trades(mode,strategy,symbol,side,contracts,entry,stop,target,t0,pnl_usd,fees_usd,R,"
                           "risk_usd,leverage,status,feat) VALUES('paper',?,?,?,?,?,?,?,?,?,?,?,?,?,'open',?)",
                           (book["id"], x["sym"], x["side"], x["qty"], x["entry"], x["stop"], x["target"], int(x["t0"]),
                            x["unrealized"], x["fees"] + x["funding"], r, x["risk_usd"], 0.0, feat))
        db.commit()


def load_summary(state_dir):
    p = os.path.join(state_dir, "paper", "summary.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def book_files(state_dir):
    return sorted(glob.glob(os.path.join(state_dir, "paper", "pb_*.json")))


# ---------------- per-account views for the phone API
def _row(bk, x, status, k):
    lev = (x["qty"] * x["entry"]) / bk["start_equity"] if bk["start_equity"] else 0.0
    base = {"id": k, "mode": "paper", "strategy": bk["id"], "strategy_name": bk["name"], "symbol": x["sym"],
            "side": x["side"], "contracts": x["qty"], "entry": x["entry"], "stop": x["stop"], "target": x.get("target"),
            "t0": int(x["t0"]), "leverage": round(lev, 2), "status": status}
    if status == "closed":
        base.update(exit=x["exit"], t1=int(x["t1"]), why=x["why"], pnl_usd=x["pnl"], R=x["R"])
    else:
        base.update(exit=None, t1=None, why=None, pnl_usd=x["unrealized"],
                    R=x["unrealized"] / x["risk_usd"] if x["risk_usd"] else 0.0)
    return base


def account_trades(bk, status):
    if status == "open":
        return [_row(bk, x, "open", 100000 + k) for k, x in enumerate(bk["open"])]
    rows = [_row(bk, x, "closed", k + 1) for k, x in enumerate(bk["trades"])]
    return sorted(rows, key=lambda r: -r["t1"])[:200]


def account_summary(bk, kill_switch):
    closed = bk["trades"]
    now = int(time.time())
    day0 = now - now % 86400
    prior = [e for t, e in bk["curve"] if t < day0]
    eq = bk["equity"]
    wins = [x for x in closed if x["pnl"] > 0]
    gl = -sum(x["pnl"] for x in closed if x["pnl"] <= 0)
    peak, mdd = bk["start_equity"], 0.0
    for _, e in bk["curve"]:
        peak = max(peak, e)
        mdd = max(mdd, (peak - e) / peak if peak else 0)
    return {"mode": "paper", "account": bk["id"], "account_name": bk["name"], "note": bk.get("note", ""),
            "balance": eq, "pnl_all": eq - bk["start_equity"],
            "pnl_all_pct": (eq - bk["start_equity"]) / bk["start_equity"] if bk["start_equity"] else 0,
            "pnl_today": eq - (prior[-1] if prior else bk["start_equity"]),
            "win_rate": len(wins) / len(closed) if closed else None,
            "profit_factor": (sum(x["pnl"] for x in wins) / gl) if gl > 0 else None, "max_drawdown": mdd,
            "open_trades": account_trades(bk, "open"), "strategies_running": len(bk.get("parts") or [1]), "kill_switch": kill_switch,
            "updated": bk.get("updated"), "events": []}


RANGES = {"1D": 86400, "1W": 7 * 86400, "1M": 30 * 86400, "ALL": 10 ** 10}


def account_equity(bk, secs, max_points=300):
    cut = int(time.time()) - secs
    pts = [{"t": int(t), "equity": e} for t, e in bk["curve"] if t >= cut]
    step = max(1, len(pts) // max_points)
    return pts[::step] + (pts[-1:] if pts and (len(pts) - 1) % step else [])


EARLY_DAYS = 7


def projection(bk, now=None):
    """Straight-line pace: average dollars per day since the account started, times 30 and 365 days.
    No compounding, and labelled early under 7 days. Plus the pre-start test pace when there is one.
    A pace is not a forecast: most strategies regress toward their costs."""
    now = int(now or time.time())
    days = max((now - int(bk["start"])) / 86400.0, 1e-9)
    per_day = bk["pnl"] / days
    eq0 = bk["start_equity"] or 1.0
    out = {"days": round(days, 1), "early": days < EARLY_DAYS, "per_day": round(per_day, 2),
           "month": round(per_day * 30, 2), "year": round(per_day * 365, 2),
           "month_pct": round(per_day * 30 / eq0, 4), "year_pct": round(per_day * 365 / eq0, 4)}
    s = bk.get("screen") or {}
    if s.get("days"):
        out["test_month_pct"] = round(s["ret_pct"] / 100.0 / s["days"] * 30, 4)
        out["test_year_pct"] = round(s["ret_pct"] / 100.0 / s["days"] * 365, 4)
    bt = bk.get("backtest") or {}
    if bt.get("cagr") is not None:
        out["backtest_year_pct"] = bt["cagr"]
    return out


CATEGORIES = ["My trades", "Your method", "Daily trend", "4-hour trend & breakouts", "Hourly", "Short-term (5–15 min)",
              "Calendar & seasonal", "Rotation & pilot", "Other"]


def ensure_manual(state_dir, now=None):
    """Adds the owner's "My trades" paper account the first time they open a trade by hand. Protected: the
    weekly shake-up never retires it. It gets the same share of the paper budget as every account."""
    books = roster(state_dir)
    if any(b["id"] == MAN.MANUAL for b in books):
        return False
    spec = {"id": MAN.MANUAL, "cls": MAN.ManualStrategy, "name": "My trades", "mode": "perp", "cadence": "fast",
            "equity": 10000.0, "protected": True, "category": "My trades", "added": int(now or time.time()),
            "note": "Trades you open by hand in the app. Paper only: same 1% risk and 1.5x leverage limits as "
                    "every account, fees included."}
    save_roster(state_dir, books + [spec])
    return True


def category(spec):
    """Group for the phone's account list: the spec's own, or worked out from the strategy."""
    if spec.get("category"):
        return spec["category"]
    if spec.get("family"):
        return "Your method"
    cls = spec["cls"]
    tf = getattr(cls, "tf", None) or (spec.get("params") or {}).get("tf") or getattr(cls, "defaults", {}).get("tf")
    if spec["mode"] == "spot":
        return "Rotation & pilot"
    if getattr(cls, "family", "") == "seasonality":
        return "Calendar & seasonal"
    if tf == 86400 or spec["cadence"] == "slow" and tf is None:
        return "Daily trend"
    if tf == 14400:
        return "4-hour trend & breakouts"
    if tf == 3600:
        return "Hourly"
    return "Short-term (5–15 min)" if spec["cadence"] == "fast" else "Other"


def accounts(state_dir, specs=None):
    """The phone's account list: every running account, or only `specs` (used for the combined accounts)."""
    out = []
    for b in roster(state_dir) if specs is None else specs:
        bk = load_book(state_dir, b["id"])
        if not bk:
            continue
        curve = bk["curve"]
        step = max(1, len(curve) // 40)
        spark = [round(e, 2) for _, e in curve[::step]] + ([round(curve[-1][1], 2)] if curve else [])
        wins = [t for t in bk["trades"] if t["pnl"] > 0]
        out.append({"id": b["id"], "name": b["name"], "mode": b["mode"], "cadence": b["cadence"],
                    "note": b.get("note", ""), "start_equity": bk["start_equity"], "equity": bk["equity"],
                    "pnl": bk["pnl"], "pnl_pct": bk["pnl"] / bk["start_equity"] if bk["start_equity"] else 0.0,
                    "open": len(bk["open"]), "closed": bk["closed"], "updated": bk.get("updated"),
                    "unrealized": sum(o["unrealized"] for o in bk["open"]),
                    "win_rate": len(wins) / len(bk["trades"]) if bk["trades"] else None,
                    "spark": spark, "backtest": bk.get("backtest"), "protected": bool(b.get("protected")),
                    "added": b.get("added"), "start": bk.get("start"), "projection": projection(bk),
                    "category": category(b), "family": b.get("family"), "main": bool(b.get("main"))})
    return out


def _longterm(state_dir, book_id):
    """Full-year results with fees for one account ($10k test, no drawdown brake), written by the audit:
    {"asof": t, "y1": last year, "y0": the year before, "since_start": since the desk's first day}."""
    p = os.path.join(state_dir, "paper", "longterm.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f).get(book_id)
    except (OSError, ValueError):
        return None


def _readable(params):
    """Basket members as names for the phone, instead of raw strategy ids."""
    if "members" in (params or {}):
        names = [REGISTRY[c].name if c in REGISTRY else c for c, _ in params["members"]]
        return dict({k: v for k, v in params.items() if k != "members"}, strategies=", ".join(names))
    if isinstance((params or {}).get("rules"), dict):  # an imported rule strategy: one line per rule
        r = params["rules"]
        out = {k: v for k, v in params.items() if k != "rules"}
        out["signal timeframe"] = r.get("tf")
        for k in ("long", "short", "exit_long", "exit_short"):
            if r.get(k):
                out[k.replace("_", " ")] = " and ".join(r[k]) if k in ("long", "short") else " or ".join(r[k])
        out["stop"] = "%s x ATR" % r.get("stop_atr")
        if r.get("target_r"):
            out["target"] = "%s x the stop distance" % r["target_r"]
        if r.get("max_hold_bars"):
            out["max hold"] = "%s bars" % r["max_hold_bars"]
        return out
    if any(k in (params or {}) for k in ("be_r", "trail_r", "giveback")):  # exit management (portfolio.manage)
        out = {k: v for k, v in params.items() if k not in ("be_r", "trail_r", "trail_from_r", "giveback", "giveback_from_r")}
        lines = []
        if params.get("be_r"):
            lines.append("stop moves to break-even once up %sx the starting risk" % params["be_r"])
        if params.get("trail_r"):
            lines.append("from %sx up, the stop trails the best price by %sx the starting risk"
                         % (params.get("trail_from_r", 1.0), params["trail_r"]))
        if params.get("giveback"):
            lines.append("from %sx up, exit if it gives back %d%% of the best move"
                         % (params.get("giveback_from_r", 1.0), round(100 * params["giveback"])))
        out["exit management"] = "; ".join(lines)
        return out
    return params


def account_detail(state_dir, book_id):
    """Everything the phone's account screen shows: explanation, settings, stats, breakdowns, study."""
    from . import explain as EX
    from . import study as ST
    spec = next((b for b in roster(state_dir) + CB.specs(state_dir) if b["id"] == book_id), None)
    bk = load_book(state_dir, book_id)
    if not spec or not bk:
        return None
    cls = spec["cls"]
    tr = bk["trades"]
    wins, losses = [x for x in tr if x["pnl"] > 0], [x for x in tr if x["pnl"] <= 0]
    gw, gl = sum(x["pnl"] for x in wins), -sum(x["pnl"] for x in losses)
    peak, mdd = bk["start_equity"], 0.0
    for _, e in bk["curve"]:
        peak = max(peak, e)
        mdd = max(mdd, (peak - e) / peak if peak else 0.0)

    def split(key):
        out = {}
        for x in tr:
            k = key(x)
            d = out.setdefault(k, {"name": k, "trades": 0, "wins": 0, "pnl": 0.0})
            d["trades"] += 1
            d["wins"] += x["pnl"] > 0
            d["pnl"] = round(d["pnl"] + x["pnl"], 2)
        return sorted(out.values(), key=lambda d: -d["pnl"])
    params = dict(getattr(cls, "defaults", {}))
    params.update(spec.get("extra") or {})
    params.update(latest_params(spec["report"])[0] if spec.get("report") else (spec.get("params") or {}))
    params = {k: (list(v) if isinstance(v, tuple) else v) for k, v in params.items()
              if not (k in ("adx_min", "min_atr_frac", "daily_fast_ema", "weekday_only") and not v)
              and not (k == "exit_confirm" and v == 1)}
    st = ST.load(state_dir) or {}
    sa = next((a for a in st.get("accounts", []) if a["id"] == book_id), {})
    best = max(tr, key=lambda x: x["pnl"]) if tr else None
    worst = min(tr, key=lambda x: x["pnl"]) if tr else None
    unreal = sum(o["unrealized"] for o in bk["open"])
    return {
        "id": book_id, "name": bk["name"], "strategy": cls.id, "strategy_name": cls.name,
        "family": getattr(cls, "family", ""), "cadence": spec["cadence"], "mode": spec["mode"],
        "note": (spec.get("note", "") + (" Trades before %s are a replay on real prices with fees (this account "
                 "joined then); everything after is live paper." % time.strftime("%b %d", time.gmtime(bk["live_from"]))
                 if bk.get("live_from", bk["start"]) > bk["start"] else "")).strip(),
        "protected": bool(spec.get("protected")),
        "improved_from": spec.get("parent"), "improved_why": spec.get("improved_why"), "skip": spec.get("skip") or [],
        "added": spec.get("added"), "start": bk["start"], "live_from": bk.get("live_from", bk["start"]), "explain": spec.get("explain") or EX.explain(cls), "settings": _readable(params),
        "risk": {"risk_per_trade": min(RISK, spec.get("risk", RISK)), "max_leverage": min(1.5, spec.get("pos_lev", 1.5))},
        "stats": {
            "start_equity": bk["start_equity"], "equity": bk["equity"], "pnl": bk["pnl"],
            "realized": round(gw - gl, 2), "unrealized": round(unreal, 2), "closed": len(tr), "open": len(bk["open"]),
            "wins": len(wins), "losses": len(losses), "win_rate": len(wins) / len(tr) if tr else None,
            "avg_win": gw / len(wins) if wins else None, "avg_loss": -gl / len(losses) if losses else None,
            "profit_factor": gw / gl if gl > 0 else None, "max_drawdown": mdd,
            "avg_hold_hours": sum(x["hours"] for x in tr) / len(tr) if tr else None,
            "fees": round(sum(x["fees"] + x["funding"] for x in tr), 2), "total_R": round(sum(x["R"] for x in tr), 2),
            "best": best and {"sym": best["sym"], "pnl": best["pnl"], "t1": int(best["t1"])},
            "worst": worst and {"sym": worst["sym"], "pnl": worst["pnl"], "t1": int(worst["t1"])},
        },
        "by_coin": split(lambda x: x["sym"]),
        "by_side": split(lambda x: "long" if x["side"] == 1 else "short"),
        "insights": sa.get("insights", []),
        "groups": [g for g in sa.get("groups", []) if g["n"] >= 2],
        "projection": projection(bk), "backtest": bk.get("backtest"), "screen": spec.get("screen"), "longterm": _longterm(state_dir, book_id),
        "recent": account_trades(bk, "closed")[:15], "open_trades": account_trades(bk, "open"),
        "skipped": [{"t": int(e[0]), "sym": e[2], "why": e[3]} for e in bk.get("skips", [])][-5:],
        "trading": trading_profile(spec, bk), "category": category(spec),
        "family": family_view(state_dir, spec),
        "lab": _lab_view((st.get("labs") or {}).get(book_id), params, bk.get("scale", 1.0)),
    }


def trading_profile(spec, bk):
    """How the account trades, in plain numbers: leverage, shorting, size per trade, costs per trade."""
    perp = spec["mode"] == "perp"
    tr = bk["trades"] + bk["open"]
    eq0 = bk["start_equity"] or 1.0
    levs = [x["qty"] * x["entry"] / eq0 for x in tr]
    days = max((time.time() - bk["start"]) / 86400.0, 1e-9)
    risk = min(RISK, spec.get("risk", RISK))
    closed = bk["trades"]
    return {
        "leveraged": perp, "can_short": perp,
        "instrument": "Perpetual-style futures on Coinbase Financial Markets (paper)" if perp else "Spot coins (paper)",
        "max_leverage_per_coin": min(1.5, spec.get("pos_lev", 1.5)) if perp else 1.0,
        "max_total_leverage": min(1.5, spec.get("gross_lev", 1.5)) if perp else 1.0,
        "avg_leverage": round(sum(levs) / len(levs), 2) if levs else None,
        "max_leverage_used": round(max(levs), 2) if levs else None,
        "risk_per_trade_pct": risk, "risk_per_trade_usd": round(risk * bk["equity"], 2),
        "avg_position_usd": round(sum(x["qty"] * x["entry"] for x in tr) / len(tr), 2) if tr else None,
        "avg_cost_per_trade": round(sum(x["fees"] + x["funding"] for x in closed) / len(closed), 2) if closed else None,
        "trades_per_day": round(len(tr) / days, 2), "coins": sorted({x["sym"] for x in tr}) or SYMS,
        "fees_model": ("0.06% exchange fee or $0.15 per contract, whichever is more, each side; 0.02% slippage "
                       "on market fills, 0.04% on stop exits; funding 0.001%/hour against longs (assumed)") if perp
                      else "0.9% fee each side, 0.05% slippage",
    }


def _lab_view(lab, params=None, scale=1.0):
    if not lab:
        return None
    from .lab import phrase
    base = lab.get("base_params") or {}
    built = [phrase(k, v) for k, v in sorted(base.items()) if (params or {}).get(k) != v]
    def t(m):  # dollar figures shown at this account's share of the paper budget
        out = {k: m.get(k) for k in ("ret_pct", "max_dd_pct", "trades", "wins", "gross", "fees", "prior_ret_pct",
                                     "prior_trades", "shadow_pnl", "long_pnl", "short_pnl")}
        for k in ("gross", "fees", "shadow_pnl", "long_pnl", "short_pnl"):
            if out.get(k) is not None:
                out[k] = round(out[k] * scale, 2)
        return out
    return {"generation": lab["generation"], "parent": t(lab["parent"]), "diagnosis": lab["diagnosis"],
            "built_on": built,
            "promoted": lab.get("promoted"),
            "versions": [{"why": v["why"], "combined": bool(v.get("combined")), "test": t(v["test"])}
                         for v in lab["versions"]]}


def family_view(state_dir, spec):
    """The account's family: the original strategy and its sub-strategies, each a separate paper account."""
    root = spec.get("family")
    if not root:
        return []
    out = []
    for b in roster(state_dir):
        if b.get("family") != root:
            continue
        bk = load_book(state_dir, b["id"])
        sc = b.get("screen") or {}
        out.append({"id": b["id"], "name": b["name"], "original": b["id"] == root,
                    "pnl": bk["pnl"] if bk else 0.0, "pnl_pct": (bk["pnl"] / bk["start_equity"]) if bk else 0.0,
                    "days": round((time.time() - bk["start"]) / 86400.0, 1) if bk else 0.0,
                    "closed": bk["closed"] if bk else 0, "what": b.get("improved_why") or "Your original rules.",
                    "backtest_year_pct": sc.get("ret_pct") if b["id"] != root else None})
    return sorted(out, key=lambda x: (not x["original"], -x["pnl"]))
