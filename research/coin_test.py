"""Does the owner's method do better on some coins? Each version is run on one coin at a time with its own $10,000,
4 separate years, with fees. Sets are those of fresh_test.py.

    python research/coin_test.py SET DATA_DIR FRESH_DIR OUT.json [workers]
"""
import json
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fresh_test as F  # noqa: E402

V = {"original": None, "shorts only": {"side_only": -1}, "Supertrend 14": F.KNOWN["KNOWN Supertrend 14"],
     "breakouts": {"range_break_d": 10, "exit_tf": 1800}, "breakouts weekdays": F.BASE, "breakouts weekdays 4h": dict(F.BASE, trend_gate_h=4)}
F.KNOWN.update({"C " + k: v for k, v in V.items()})
NAMES = {"dev": ("BTC", "ETH", "SOL"), **F.FILES}


def one(j):
    k, slot, y = j
    full = dict(F.L._MK)
    try:
        for s in list(full):
            if s != slot:
                del F.L._MK[s]
        return j, F.one(("C " + k, y))[1]
    finally:
        F.L._MK.clear()
        F.L._MK.update(full)


if __name__ == "__main__":
    which, data, fresh, out = sys.argv[1:5]
    slots, res = F.PA.SYMS, {}
    for y in range(4):
        with mp.Pool(int(sys.argv[5]) if len(sys.argv) > 5 else 2, initializer=F.load, initargs=(which, data, fresh, y)) as p:
            for (k, s, y_), v in p.imap_unordered(one, [(k, s, y) for k in V for s in slots]):
                res.setdefault(k, {}).setdefault(NAMES[which][slots.index(s)], [None] * 4)[y_] = v
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f)
    for k in V:
        for c in NAMES[which]:
            v = res[k][c]
            print("%-5s %-22s %-4s %+6.1f%%/yr %s drop %2.0f%% %4d" % (which, k, c, F.yr(v), " ".join("%+4.0f" % x["pct"] for x in v), max(x["dd"] for x in v), sum(x["n"] for x in v)))
