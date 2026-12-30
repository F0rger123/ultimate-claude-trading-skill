"""Owner's idea (2026-12-30): pause new trades while the market isn't moving much. Paper research only.

Same price sets, fees and separate years as chop_test.py, on four fast accounts and the best five.
"Moving" is judged once a day from the average of the three coins and used from the next day on.
Rule, written before any result: a pause is kept for an account only if it raises the yearly return on every set, without
a larger worst drop, and the account then makes money on every set.

    python research/pause_test.py fast|slow HOURLY_DIR DATA_DIR FRESH_DIR ROSTER.json OUT.json [workers]
"""
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chop_test as C  # noqa: E402
import stack_test as S  # noqa: E402

T, DAY = C.T, 86400
FAST = ("pb_fast_mtf", "pb_mtf_st14", "pb_mtf_quick_261123", "pb_mtf_break_4h")
OLD = ("straight move, 14 days", "moved 10% in 30 days", "volatility above its year's middle", "volatility rising")
NEW = ("last 3 days busier than usual", "3-day move bigger than usual", "7-day move bigger than usual")


def gates(d, w):
    _, ds, px = C.daily(d, w)
    r = np.vstack([[0, 0, 0], np.diff(np.log(px), axis=0)]).mean(axis=1)
    ix, out = np.cumsum(r), {k: v for k, v in C.market_gates(d, w).items() if k in OLD}
    for name, f, n in ((NEW[0], lambda i: np.abs(r[i - 2:i + 1]).sum(), 3), (NEW[1], lambda i: abs(ix[i] - ix[i - 3]), 3), (NEW[2], lambda i: abs(ix[i] - ix[i - 7]), 7)):
        x = np.array([f(i) if i >= n else np.nan for i in range(len(r))])  # usual = the middle of the past 180 days
        out[name] = {int(ds[i]) + 1: bool(i < 60 or x[i] > np.nanmedian(x[max(0, i - 180):i])) for i in range(len(r))}
    return out


def fast(j):
    bk, g, y, ok = j
    base = S.F.PA._variants
    try:
        if ok:
            S.F.PA._variants = lambda ms, b, p: {s: [C.Gate(v[0], ok)] for s, v in base(ms, b, p).items()}
        k, y, v = S.curve((bk, y))
        return k, g, y, np.array(v)
    finally:
        S.F.PA._variants = base


if __name__ == "__main__":
    kind, d, data, fresh, roster, out = sys.argv[1:7]
    T0, n, got = time.time(), int(sys.argv[7]) if len(sys.argv) > 7 else 5, {}
    ids = FAST if kind == "fast" else C.FIVE
    books = {b["id"]: b for b in json.load(open(roster, encoding="utf-8")) if b["id"] in ids}
    G = {w: dict({"no pause": None}, **gates(d, w)) for w in C.SETS}
    if kind == "fast":
        for w in C.SETS:
            for y in range(4):
                with mp.Pool(n, initializer=S.load, initargs=(w, data, fresh, y, 0)) as p:
                    for k, g, y_, v in p.imap_unordered(fast, [(books[b], g, y, ok) for g, ok in G[w].items() for b in ids]):
                        got.setdefault((k, g), {}).setdefault(w, [None] * 4)[3 - y_] = v
                print(w, y, "%.0fs" % (time.time() - T0), file=sys.stderr, flush=True)
    else:
        with mp.Pool(n, initializer=T.init, initargs=(d,)) as p:
            for k, w, y, v in p.imap_unordered(C.gated, [((b, g), books[b], w, y, ok or {}) for w in C.SETS for y in range(4) for g, ok in G[w].items() for b in ids], chunksize=8):
                got.setdefault(k, {}).setdefault(w, [None] * 4)[3 - y] = v
        for g in G["dev"]:
            got["BEST FIVE", g] = {w: [np.mean([got[b, g][w][y] for b in ids], axis=0) for y in range(4)] for w in C.SETS}
        ids = ("BEST FIVE",)
    res = {}
    for b in ids:
        r = res[b] = {g: {w: T.stats(got[b, g][w]) for w in C.SETS} for g in G["dev"]}
        print(b)
        for g in r:
            ok = g != "no pause" and all(r[g][w][0] > max(0, r["no pause"][w][0]) and r[g][w][1] <= r["no pause"][w][1] for w in C.SETS)
            print("  %-4s %-36s" % ("KEEP" if ok else "", g), "  ".join("%s %+6.1f%%/yr drop %3.0f%%" % (w, *r[g][w]) for w in C.SETS))
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    print("%.0fs" % (time.time() - T0))
