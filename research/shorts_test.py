"""Backtest of the original method with shorts only: every 43-day stretch of 4 years, started fresh, fees in.

    python research/shorts_test.py DATA_DIR YEAR(0..3)   -> one line of JSON per stretch
"""
import json
import sys

import idea_test as T
from luck_test import P, PA


def sim(params, a, b):
    bk = {"id": "w", "cls": PA.REGISTRY["mtf_quick"], "mode": "perp", "equity": 10000.0, "cadence": "fast", "params": params}
    c = PA._cfg(bk)
    c.dd_policy = False
    r = P.run(T.L._MK, PA._variants(T.L._MK, bk, params), c, start_t=a, end_t=b, close_at_end=True)
    return round(r["curve"][-1][1] / 100 - 100, 1), len(r["trades"]), round(sum(t["gross"] for t in r["trades"])), round(sum(t["fees"] for t in r["trades"]))


if __name__ == "__main__":
    T.load(sys.argv[1], int(sys.argv[2]))
    W, end = 43 * 86400, T._END[0]
    for k in range(8):
        a, b = end - W * (k + 1), end - W * k
        mv = []
        for m in T.L._MK.values():
            q = m.b.t.index(a), m.b.t.index(b - 300)
            mv.append(100 * (m.b.c[q[1]] / m.b.c[q[0]] - 1))
        print(json.dumps({"start": a, "coins": round(sum(mv) / 3, 1), "shorts": sim({"side_only": -1}, a, b), "both": sim({}, a, b)}))
