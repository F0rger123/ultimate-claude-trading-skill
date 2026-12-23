"""Longs only and shorts only against both sides, for the owner's method. Each year starts fresh at $10,000, fees in.

    python research/side_test.py DATA_DIR DESK_START_EPOCH
"""
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import luck_test as L  # noqa: E402
from luck_test import P, PA  # noqa: E402

SETUPS = {"original": {}, "Supertrend 14": L.NAMED["Supertrend 14"]}
SIDES = {"both": {}, "longs only": {"side_only": 1}, "shorts only": {"side_only": -1}}


def sim(mk, p, start, end=None):
    b = {"id": "side", "cls": PA.REGISTRY["mtf_quick"], "mode": "perp", "equity": 10000.0, "cadence": "fast", "params": p}
    c = PA._cfg(b)
    c.dd_policy = False
    r = P.run(mk, PA._variants(mk, b, p), c, start_t=start, end_t=end, close_at_end=True)
    return r["curve"][-1][1] / 100 - 100, len(r["trades"])


def one(j):
    s, d, y = j
    end = L._end() - y * 365 * L.DAY
    pct, n = sim(L._MK, dict(SETUPS[s], **SIDES[d]), end - 365 * L.DAY, end)
    return j, pct, n


if __name__ == "__main__":
    jobs = [(s, d, y) for s in SETUPS for d in SIDES for y in range(4)]
    with mp.Pool(4, initializer=L._load, initargs=(sys.argv[1],)) as pool:
        res = {j: (p, n) for j, p, n in pool.imap_unordered(one, jobs)}
    L._load(sys.argv[1])
    for y in range(4):
        e = L._end() - y * 365 * L.DAY
        print("year -%d:" % y, " ".join("%s %+.0f%%" % (k, 100 * (m.b.c[m.b.t.index(e - 300)] / m.b.c[m.b.t.index(e - 365 * L.DAY)] - 1)) for k, m in L._MK.items()))
    now, start = int(time.time()), int(sys.argv[2])
    mk = PA._markets(300, now, False, start - PA.FAST_WARMUP_DAYS * 86400)[0]
    print("since desk start:", " ".join("%s %+.0f%%" % (k, 100 * (m.b.c[-1] / next(c for t, c in zip(m.b.t, m.b.c) if t >= start) - 1)) for k, m in mk.items()))
    for s in SETUPS:
        for d in SIDES:
            v = [res[(s, d, y)] for y in range(4)]
            g = 1.0
            for p, _ in v:
                g *= max(0.0, 1 + p / 100)
            pct, n = sim(mk, dict(SETUPS[s], **SIDES[d]), start)
            print("%-14s %-12s last year first %s  %+.1f%%/yr  %d trades | since start %+.1f%% (%d)" % (
                s, d, ["%+.0f" % p for p, _ in v], 100 * (g ** .25 - 1), sum(n_ for _, n_ in v), pct, n))
