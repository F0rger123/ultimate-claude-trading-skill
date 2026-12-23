"""Frozen settings: a clean forward test of the owner's method (owner's request, 2026-12-22).

Every year of past prices has already been used to choose settings, so only trades made after the freeze are
a fair test. `freeze` writes each account's exact settings and the time to state/paper/frozen.json, once.
From then on:
- `paper.save_roster` refuses to change a frozen account's settings. New versions must be new accounts.
- `check` replays each frozen account from the freeze on, starting flat with $10,000, even if the weekly
  shake-up has retired it since. Dropping the losers would make the survivors look better than they are.
Accounts that join later get their own freeze (a `tag`, saved as frozen-<tag>.json) with its own start time, so the
first one is never rewritten. One account is named as the main one up front, so the best of many cannot be picked afterwards. Paper only.
"""
import glob
import json
import os
import subprocess
import time

FIELDS = ("cls", "mode", "cadence", "params", "extra", "risk", "pos_lev", "gross_lev", "skip", "stop_streak",
          "streak_pause_h")
MIN_TRADES = 30  # closed trades of the main account before its result is read as a verdict


def path(state_dir, tag=""):
    return os.path.join(state_dir, "paper", "frozen%s.json" % ("-" + tag if tag else ""))


def tags(state_dir):
    """Every freeze there is: "" is the first one."""
    out = []
    for p in sorted(glob.glob(os.path.join(state_dir, "paper", "frozen*.json"))):
        n = os.path.basename(p)[len("frozen"):-len(".json")]
        if n == "" or n.startswith("-"):
            out.append(n[1:])
    return out


def load(state_dir, tag=""):
    try:
        with open(path(state_dir, tag), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def settings(spec):
    d = {k: spec.get(k) for k in FIELDS if spec.get(k) not in (None, {}, [])}
    if isinstance(d.get("cls"), type):
        d["cls"] = d["cls"].id
    return d


def freeze(state_dir, main, cls_id="mtf_quick", now=None, tag="", ids=None):
    """ids: only these accounts (a later freeze); default is every account of the strategy."""
    from . import paper as PA
    if load(state_dir, tag):
        raise ValueError("already frozen; a freeze is never rewritten")
    now = int(now or time.time())
    books = {b["id"]: dict(settings(b), name=b["name"]) for b in PA.roster(state_dir)
             if b["cls"].id == cls_id and (ids is None or b["id"] in ids)}
    if main not in books:
        raise ValueError("unknown main account")
    try:
        code = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PA.ROOT, capture_output=True, text=True).stdout.strip()
    except OSError:
        code = ""
    out = {"frozen_at": now - now % 300, "main": main, "min_trades": MIN_TRADES, "code": code, "books": books}
    with open(path(state_dir, tag), "x", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    return out


def changed(state_dir, books):
    """Ids of frozen accounts whose settings in `books` differ from the freeze. Retired ones are not an error."""
    want = {}
    for tag in tags(state_dir):
        for k, v in load(state_dir, tag)["books"].items():
            want.setdefault(k, {x: y for x, y in v.items() if x != "name"})
    return [b["id"] for b in books if b["id"] in want and settings(b) != want[b["id"]]]


def check(state_dir, now=None, markets=None, tag=""):
    from . import paper as PA
    from . import portfolio as P
    fz = load(state_dir, tag)
    if not fz:
        raise ValueError("nothing is frozen yet")
    now = int(now or time.time())
    start = fz["frozen_at"]
    mk = markets or PA._markets(300, now, False, start - PA.FAST_WARMUP_DAYS * 86400)[0]
    rows = []
    for bid, s in fz["books"].items():
        book = dict(s, id=bid, cls=PA.REGISTRY[s["cls"]], equity=10000.0)
        params = dict(s.get("params") or {})
        r = P.run(mk, PA._variants(mk, book, params), PA._cfg(book), start_t=start, close_at_end=False)
        eq = r["curve"][-1][1] if r["curve"] else 10000.0
        rows.append({"id": bid, "name": s["name"], "main": bid == fz["main"], "pct": round(eq / 100.0 - 100.0, 2),
                     "closed": len(r["trades"]), "open": len(r["open"])})
    return {"frozen_at": start, "days": round((now - start) / 86400.0, 1), "min_trades": fz["min_trades"],
            "changed": changed(state_dir, PA.roster(state_dir)), "accounts": rows}
