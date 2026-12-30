"""Combined paper accounts: several running accounts shown as one, with its own budget.

A combined account never trades by itself. It adds up the trades its parts already make on paper, as if its budget
had been split evenly between them on the desk's first day. It is kept outside the "All accounts" total, because the
same trades are already counted there. Setup: state/paper/combos.json, a list of
{"id": "pb_...", "name": ..., "equity": 50000, "parts": [account ids], "note": ..., "added": time}.
With "market_days": N the parts are private copies of those accounts that skip trades against the market's direction
over the last N days (gauge.py). The copies are replayed from the same first day and appear only inside this account.
"main": true marks the one account whose balance is the phone's main number; the desk's other accounts are watch-only.
"""
import json
import os

CATEGORY = "Best strategies"


class Combo:
    id = "combo"
    name = "Several accounts combined"
    family = "combined"
    source = "Combined from accounts already on the desk"
    defaults = {}


def specs(state_dir):
    try:
        with open(os.path.join(state_dir, "paper", "combos.json"), encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return []
    return [dict(c, cls=Combo, mode="perp", cadence=c.get("cadence", "slow"), category=CATEGORY, protected=True) for c in raw]


def main_id(state_dir):
    """The combined account that is the owner's main number, or None (then the desk total is)."""
    return next((c["id"] for c in specs(state_dir) if c.get("main")), None)


def _copy_id(book_id, days):
    return "%s_mkt%d" % (book_id, days)


def copies(state_dir, active):
    """Specs of the private copies the combined accounts need, built from the accounts now running."""
    by_id, out = {b["id"]: b for b in active}, {}
    for c in specs(state_dir):
        n = int(c.get("market_days") or 0)
        for i in c["parts"] if n else ():
            if i in by_id:
                k = _copy_id(i, n)
                out[k] = dict(by_id[i], id=k, copy_of=i, market_days=n)
    return list(out.values())


def _part(state_dir, book_id):
    from . import paper as PA
    bk = PA.load_book(state_dir, book_id)
    if bk is None:  # retired since: its result stays, it just stops trading
        bk = next((b for b in PA.retired_books(state_dir) if b["id"] == book_id), None)
    return bk


def _merge(rows, k, is_open):
    """Parts often take the very same trade: show it once, with the sizes and dollars added up."""
    out = {}
    for x, scale in rows:
        key = (x["sym"], x["side"], int(x["t0"]), x["entry"], x["stop"]) + (() if is_open else (int(x["t1"]), x["exit"]))
        d = out.get(key)
        if d is None:
            d = out[key] = dict(x, **{f: 0.0 for f in k if f in x})
        for f in k:
            if f in x:
                d[f] += x[f] * scale
    rows = sorted(out.values(), key=lambda x: (x["t0"] if is_open else x["t1"]))
    seen = set()
    for d in rows:  # the phone finds a trade by coin and start time, so keep that pair unique
        while (d["sym"], int(d["t0"])) in seen:
            d["t0"] = int(d["t0"]) + 1
        seen.add((d["sym"], int(d["t0"])))
        if not is_open and d.get("risk_usd"):
            d["R"] = d["pnl"] / d["risk_usd"]
    return rows


def book(state_dir, spec):
    n = int(spec.get("market_days") or 0)
    ids = [_copy_id(i, n) if n else i for i in spec["parts"]]
    parts = [p for p in (_part(state_dir, i) for i in ids) if p]
    if not parts:
        return None
    share = spec["equity"] / len(parts)
    scale = [share / p["start_equity"] for p in parts]
    pts = sorted({int(t) for p in parts for t, _ in p["curve"]})
    pos, last, curve = [0] * len(parts), [p["start_equity"] for p in parts], []
    for t in pts:
        for n, p in enumerate(parts):
            c = p["curve"]
            while pos[n] < len(c) and c[pos[n]][0] <= t:
                last[n] = c[pos[n]][1]
                pos[n] += 1
        curve.append([t, round(sum(e * k for e, k in zip(last, scale)), 2)])
    money = ("qty", "gross", "fees", "funding", "pnl", "risk_usd", "unrealized")
    trades = _merge([(x, k) for p, k in zip(parts, scale) for x in p["trades"]], money, False)
    opened = _merge([(x, k) for p, k in zip(parts, scale) for x in p["open"]], money, True)
    equity = sum(p["equity"] * k for p, k in zip(parts, scale))
    start = min(p["start"] for p in parts)
    return {"id": spec["id"], "name": spec["name"], "mode": "perp", "cadence": spec["cadence"], "note": spec.get("note", ""),
            "params": {}, "backtest": None, "start": start, "live_from": spec.get("added", start),
            "start_equity": float(spec["equity"]), "equity": equity, "pnl": equity - spec["equity"],
            "updated": min(p.get("updated") or 0 for p in parts), "closed": len(trades), "open": opened, "pending": [],
            "stale": sorted({s for p in parts for s in p.get("stale", [])}), "events": [], "skips": [], "curve": curve,
            "trades": trades, "protected": True, "added": spec.get("added"), "screen": None,
            "parts": [{"id": p["id"], "name": p["name"], "pnl": (p["equity"] - p["start_equity"]) * k} for p, k in zip(parts, scale)]}
