"""Phone alerts and the weekly summary. Paper accounts only; nothing here can trade or change a rule.

The desk calls tick() after each paper update. It writes state/alerts.json, which the phone app reads
through /api/alerts every few minutes and shows as notifications:
- a big closed win (at least BIG_WIN of the account) or a big closed loss (at least BIG_LOSS),
- an open trade that is up at least RUNNING of the account (once per trade),
- the weekly summary, once the Monday shake-up has run (or SUMMARY_WAIT after its slot if it did not).

The same trade in sister accounts (same coin, side and entry time) becomes one alert naming every account.
Retired accounts are never in the weekly totals (owner's rule, 2026-11-29); their week is listed apart.
"""
import json
import os
import time

from . import paper as PA

BIG_WIN = 0.02  # closed trade made 2% of its account or more
BIG_LOSS = 0.0125  # closed trade lost 1.25% or more: worse than a normal 1% stop (slipped or gapped)
RUNNING = 0.025  # open trade up 2.5% of its account or more
RECENT = 6 * 3600  # only trades that closed in the last 6 hours alert (a replay never re-alerts old ones)
SUMMARY_WAIT = 3 * 3600
KEEP = 300
DAY = 86400


def _path(state_dir, name):
    return os.path.join(state_dir, name)


def _load(p, default):
    if not os.path.exists(p):
        return default
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(p, obj):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, default=str)
    os.replace(p + ".tmp", p)


def load(state_dir):
    return _load(_path(state_dir, "alerts.json"), {"next": 1, "items": []})


def since(state_dir, after=0):
    """Alerts newer than id `after`, oldest first."""
    a = load(state_dir)
    return {"latest": a["next"] - 1, "items": [x for x in a["items"] if x["id"] > after]}


def _add(store, item, now):
    item = dict(item, id=store["next"], t=now)
    store["next"] += 1
    store["items"] = (store["items"] + [item])[-KEEP:]
    return item


def _key(x):
    return "%s|%d" % (x["sym"], int(x["t0"]))


def _side(s):
    return "long" if s == 1 else "short"


def _px(v):
    return "${:,.2f}".format(v) if v < 1000 else "${:,.0f}".format(v)


def _usd(v):
    return ("+" if v >= 0 else "-") + ("${:,.0f}" if abs(v) >= 10 else "${:,.2f}").format(abs(v))


def _books(state_dir):
    out = []
    for spec in PA.roster(state_dir):
        bk = PA.load_book(state_dir, spec["id"])
        if bk and bk.get("start_equity"):
            out.append(bk)
    return out


def scan(state_dir, now=None, books=None):
    """Find new big trades. The first scan only remembers what exists (no flood of old trades)."""
    now = int(now or time.time())
    books = _books(state_dir) if books is None else books
    seen_p = _path(state_dir, "alerts_seen.json")
    seen = _load(seen_p, None)
    first = seen is None
    seen = seen or {"closed": {}, "running": {}}
    groups = {}
    for bk in books:
        se = bk["start_equity"]
        done = set(seen["closed"].get(bk["id"], []))
        for x in bk["trades"]:
            k = _key(x)
            if k in done:
                continue
            done.add(k)
            pct = x["pnl"] / se
            if first or now - int(x.get("t1") or 0) > RECENT:
                continue
            kind = "win" if pct >= BIG_WIN else "loss" if pct <= -BIG_LOSS else None
            if kind:
                g = groups.setdefault((kind, x["sym"], x["side"], int(x["t0"])), {"x": x, "books": []})
                g["books"].append((bk, pct, x["pnl"]))
        seen["closed"][bk["id"]] = sorted(done)[-400:]
        hit = set(seen["running"].get(bk["id"], []))
        for x in bk["open"]:
            k = _key(x)
            pct = x["unrealized"] / se
            if k in hit or pct < RUNNING:
                continue
            hit.add(k)
            if not first:
                g = groups.setdefault(("running", x["sym"], x["side"], int(x["t0"])), {"x": x, "books": []})
                g["books"].append((bk, pct, x["unrealized"]))
        seen["running"][bk["id"]] = sorted(hit)[-100:]
    store = load(state_dir)
    made = []
    for (kind, sym, side, t0), g in sorted(groups.items(), key=lambda kv: kv[0][3]):
        x = g["x"]
        bk, pct, pnl = max(g["books"], key=lambda b: abs(b[1]))
        n = len(g["books"])
        names = [b[0]["name"] for b in g["books"]]
        more = (" (and %d sister account%s)" % (n - 1, "s" if n > 2 else "")) if n > 1 else ""
        if kind == "running":
            title = "%s %s is up %s (%+.1f%%), still open" % (sym, _side(side), _usd(pnl), 100 * pct)
            body = "%s%s. Entry %s, stop %s. Tap to watch it live." % (bk["name"], more, _px(x["entry"]), _px(x["stop"]))
        else:
            hours = (int(x["t1"]) - int(x["t0"])) / 3600.0
            title = "Big %s: %s %s %s (%+.1f%%)" % ("win" if kind == "win" else "loss", sym, _side(side), _usd(pnl), 100 * pct)
            why = {"signal": "on its exit signal", "stop": "at its stop", "stop_gap": "past its stop (price gapped)",
                   "target": "at its take-profit"}.get(x.get("why"), (x.get("why") or "").replace("_", " "))
            body = "%s%s. Closed %s after %.1f h: %s to %s." % (bk["name"], more, why, hours, _px(x["entry"]), _px(x["exit"]))
        made.append(_add(store, {"kind": kind, "title": title, "body": body, "account": bk["id"], "accounts": names,
                                 "sym": sym, "side": side, "t0": t0, "pnl": round(pnl, 2), "pct": round(pct, 5)}, now))
    _save(seen_p, seen)
    if made:
        _save(_path(state_dir, "alerts.json"), store)
    return made


# ---------------------------------------------------------------- weekly summary
def _eq_at(bk, t):
    """Account equity at time t (its start equity if it had not started yet)."""
    if bk["start"] >= t:
        return bk["start_equity"]
    e = bk["start_equity"]
    for tt, v in bk["curve"]:
        if tt > t:
            break
        e = v
    return e


def week_report(state_dir, start, end, now=None, books=None, run=None):
    """What happened from start to end: totals over the accounts running now (retired ones apart),
    best and worst accounts, biggest trades, and the shake-up's cuts and additions."""
    now = int(now or time.time())
    books = _books(state_dir) if books is None else books
    rows, trades = [], []
    for bk in books:
        a, b = _eq_at(bk, start), _eq_at(bk, end) if end < now else bk["equity"]
        closed = [x for x in bk["trades"] if start <= int(x["t1"]) < end]
        trades += [dict(x, account=bk["name"], account_id=bk["id"], pct=x["pnl"] / bk["start_equity"]) for x in closed]
        rows.append({"id": bk["id"], "name": bk["name"], "change": round(b - a, 2), "pct": round((b - a) / a, 5) if a else 0.0,
                     "trades": len(closed), "wins": sum(1 for x in closed if x["pnl"] > 0), "new": bk["start"] >= start})
    rows.sort(key=lambda r: -r["change"])
    a_tot = sum(_eq_at(bk, start) for bk in books)
    b_tot = sum(_eq_at(bk, end) if end < now else bk["equity"] for bk in books)
    wins = [x for x in trades if x["pnl"] > 0]

    def t_row(x):
        return {"account": x["account"], "account_id": x["account_id"], "sym": x["sym"], "side": x["side"],
                "pnl": round(x["pnl"], 2), "pct": round(x["pct"], 5), "t0": int(x["t0"]), "t1": int(x["t1"]),
                "why": x.get("why")}
    out = {"start": start, "end": end, "made": now, "accounts": len(books), "equity_start": round(a_tot, 2),
           "equity_end": round(b_tot, 2), "change": round(b_tot - a_tot, 2),
           "change_pct": round((b_tot - a_tot) / a_tot, 5) if a_tot else 0.0,
           "trades": len(trades), "wins": len(wins), "fees": round(sum(x.get("fees", 0) for x in trades), 2),
           "winners": sum(1 for r in rows if r["change"] > 0), "losers": sum(1 for r in rows if r["change"] < 0),
           "best": rows[:3], "worst": [r for r in reversed(rows) if r["change"] < 0][:3], "all": rows,
           "biggest_win": t_row(max(trades, key=lambda x: x["pnl"])) if wins else None,
           "biggest_loss": t_row(min(trades, key=lambda x: x["pnl"])) if any(x["pnl"] <= 0 for x in trades) else None,
           "open_now": sum(len(bk["open"]) for bk in books),
           "since_start": round(sum(bk["equity"] - bk["start_equity"] for bk in books), 2)}
    main = PA.CB.main_id(state_dir)
    bk = PA.load_book(state_dir, main) if main else None
    if bk:  # the owner's main number, apart from the watch-only totals above
        a, b = _eq_at(bk, start), _eq_at(bk, end) if end < now else bk["equity"]
        closed = [x for x in bk["trades"] if start <= int(x["t1"]) < end]
        out["main"] = {"id": main, "name": bk["name"], "equity_start": round(a, 2), "equity_end": round(b, 2), "change": round(b - a, 2),
                       "change_pct": round((b - a) / a, 5) if a else 0.0, "trades": len(closed), "wins": sum(1 for x in closed if x["pnl"] > 0)}
    if run:
        out["shakeup"] = {"cut": [{"name": r["name"], "pnl_pct": r["pnl_pct"], "days": r.get("days")} for r in run["cut"]],
                          "added": [{"name": s["name"], "note": s.get("note", "")} for s in run["added"]],
                          "tested": run.get("tested", 0)}
    # retired accounts: shown apart, never in the totals above
    retired = [r for r in PA.retired_books(state_dir) if start <= int(r.get("retired") or 0) < end]
    out["retired_this_week"] = [{"name": r.get("name"), "pnl": round(r.get("pnl", 0.0), 2),
                                 "why": r.get("retired_reason", "")} for r in retired]
    try:
        from . import study as ST
        out["insights"] = ((ST.load(state_dir) or {}).get("insights") or [])[:4]
    except Exception:
        out["insights"] = []
    return out


def _weekly_dir(state_dir):
    return os.path.join(state_dir, "weekly")


def weekly_list(state_dir):
    d = _weekly_dir(state_dir)
    if not os.path.isdir(d):
        return []
    return sorted((f[:-5] for f in os.listdir(d) if f.endswith(".json")), reverse=True)


def weekly_load(state_dir, week):
    if not week or "/" in week or "\\" in week or ".." in week:
        return None
    return _load(os.path.join(_weekly_dir(state_dir), week + ".json"), None)


def week_so_far(state_dir, now=None):
    from . import rotation as ROT
    now = int(now or time.time())
    s = ROT.slot(now)
    start = s if now >= s else s - 7 * DAY
    r = week_report(state_dir, start, now, now)
    r["week"], r["partial"] = "this week so far", True
    return r


def maybe_weekly(state_dir, now=None, books=None):
    """After this week's shake-up (Monday 14:00 UTC), write the report for the 7 days before it. Once per week."""
    from . import rotation as ROT
    now = int(now or time.time())
    slot = ROT.slot(now)
    if now < slot:
        return None
    wk = ROT.week_key(now)
    if weekly_load(state_dir, wk):
        return None
    led = ROT.load_ledger(state_dir, now)
    run = next((r for r in reversed(led.get("runs", [])) if r.get("week") == wk and not r.get("manual")), None)
    if run is None and now < slot + SUMMARY_WAIT:
        return None  # give the shake-up time to finish first
    rep = week_report(state_dir, slot - 7 * DAY, slot, now, books, run)
    rep["week"], rep["partial"] = wk, False
    if run is None:
        rep["shakeup"] = None
    _save(os.path.join(_weekly_dir(state_dir), wk + ".json"), rep)
    store = load(state_dir)
    sh = rep.get("shakeup") or {}
    cuts, adds = len(sh.get("cut", [])), len(sh.get("added", []))
    top = rep.get("main") or rep
    title = "Weekly summary: %s (%+.1f%%)" % (_usd(top["change"]), 100 * top["change_pct"])
    body = "%s%d accounts, %d trades (%d won). %s Tap for the full week." % (
        "%s: %d trades (%d won). Watch-only: %s, " % (top["name"], top["trades"], top["wins"], _usd(rep["change"])) if rep.get("main") else "",
        rep["accounts"], rep["trades"], rep["wins"],
        ("Shake-up: cut %d, added %d." % (cuts, adds)) if rep.get("shakeup") is not None else "No shake-up ran.")
    _add(store, {"kind": "weekly", "title": title, "body": body, "week": wk, "pnl": top["change"],
                 "pct": top["change_pct"]}, now)
    _save(_path(state_dir, "alerts.json"), store)
    return rep


def tick(state_dir, now=None):
    books = _books(state_dir)
    made = scan(state_dir, now, books)
    maybe_weekly(state_dir, now, books)
    return made
