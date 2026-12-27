"""Small one-step changes to the desk's three steadiest slow accounts, on all three price sets of fresh_test.py.
Rule, written before any result: keep a change only if profit per worst drop AND the yearly return beat the base on
every set. Fees 0.06% a side on dev, 0.10% on the others. Paper research only.

    python research/steady_test.py DATA_DIR FRESH_DIR ROSTER.json OUT.json [workers]
"""
import json
import multiprocessing as mp
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stack_test as S  # noqa: E402

BASES = ("pb_4h_volume_confirmed_donchian", "pb_imp_quiet_break_v2_weekdays", "pb_4h_atr_trail_wkday")
CH = {"base": {}, "weekdays only": {"weekday_only": 1}, "all days": {"weekday_only": 0}, "stop 2.0": {"stop_atr": 2.0}, "stop 2.5": {"stop_atr": 2.5},
      "stop 3.5": {"stop_atr": 3.5}, "stop 4.5": {"stop_atr": 4.5}, "shorts only": {"side_only": -1}, "longs only": {"side_only": 1},
      "half size against 30-day direction": {"lean_days": 30}, "strong trend only (ADX 25)": {"adx_min": 25},
      "break-even after 1R": {"be_r": 1.0}, "break-even after 2R": {"be_r": 2.0}, "trail 2R once 3R ahead": {"trail_r": 2.0, "trail_from_r": 3.0},
      "volume 1.2x": {"volume_ratio": 1.2}, "volume 2x": {"volume_ratio": 2.0}, "20-bar range": {"breakout_lookback": 20}, "45-bar range": {"breakout_lookback": 45},
      "pause a coin 24h after a stop": {"_book": {"stop_streak": 1, "streak_pause_h": 24}},
      "pause a coin 3 days after 2 stops": {"_book": {"stop_streak": 2, "streak_pause_h": 72}}}


def stats(v):
    e = np.concatenate([[1], np.cumprod(1 + np.concatenate(v))])
    return 100 * (e[-1] ** .25 - 1), 100 * (1 - e / np.maximum.accumulate(e)).max()


if __name__ == "__main__":
    data, fresh, roster, out = sys.argv[1:5]
    books, got = {b["id"]: b for b in json.load(open(roster, encoding="utf-8"))}, {}
    jobs = []
    for b in BASES:
        for n, c in CH.items():
            c = dict(c)
            bk = dict(books[b], id=b + "|" + n, **c.pop("_book", {}))
            bk["params"] = dict(bk.get("params") or {}, **c)
            if "stop_atr" in c and "rules" in bk["params"]:
                bk["params"]["rules"] = dict(bk["params"]["rules"], stop_atr=c["stop_atr"])
            jobs.append(bk)
    for w in S.SETS:
        for y in range(4):
            with mp.Pool(int(sys.argv[5]) if len(sys.argv) > 5 else 6, initializer=S.load, initargs=(w, data, fresh, y, 1)) as p:
                for k, y_, v in p.imap_unordered(S.curve, [(b, y) for b in jobs], chunksize=4):
                    got.setdefault(k, {}).setdefault(w, [None] * 4)[3 - y_] = v
    res = {k: {w: [round(x, 2) for x in stats(v[w])] for w in S.SETS} for k, v in got.items()}
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    for b in BASES:
        print(books[b]["name"])
        base = res[b + "|base"]
        for n in CH:
            r = res[b + "|" + n]
            if n != "base" and r == base:
                continue  # the switch does nothing for this strategy
            ok = all(r[w][0] > base[w][0] and r[w][0] / r[w][1] > base[w][0] / base[w][1] for w in S.SETS)
            print("  %-4s %-36s" % ("KEEP" if ok and n != "base" else "", n), "  ".join("%s %+5.1f%%/yr drop %2.0f%%" % (w, *r[w]) for w in S.SETS))
