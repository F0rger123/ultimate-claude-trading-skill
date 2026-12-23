"""UT Bot Alerts against Supertrend inside the owner's 4-timeframe method. The list of settings was fixed first.

    python research/ut_bot_test.py --data DIR --out FILE          # 4 years with fees
    python research/ut_bot_test.py --desk STATE_START_EPOCH       # same rules since the desk's first day
"""
import argparse
import json
import math
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import luck_test as L  # noqa: E402
from luck_test import P, PA  # noqa: E402

SIGNALS = {"Supertrend 10x3": {}, "Supertrend 14x3": {"st_n": 14}}
for _k in (1.0, 2.0, 3.0):
    SIGNALS["UT Bot key %g" % _k] = {"kind": "ut_bot", "st_mult": _k}
    SIGNALS["UT Bot key %g, Heikin Ashi" % _k] = {"kind": "ut_bot_ha", "st_mult": _k}
SETUPS = {"original": {}, "top filters": L.NAMED["top (ADX 30, weekdays)"], "safe + quiet": L.NAMED["safe + quiet"]}
JOBS = [(s, g, dict(SETUPS[s], **SIGNALS[g])) for s in SETUPS for g in SIGNALS]


def four_years(job):
    s, g, p = job
    _, r, n = L._one(p)
    yrs = [round(100 * (math.exp(float(y.sum())) - 1), 1) for y in r.reshape(L.YEARS, 365)]
    return {"setup": s, "signal": g, "yearly": round(L.yr(r.mean()), 1), "years_old_to_new": yrs, "trades": n}


def desk(start):
    now = int(time.time())
    mk = PA._markets(300, now, False, start - PA.FAST_WARMUP_DAYS * 86400)[0]
    for s, g, p in JOBS:
        b = {"id": "ut", "cls": PA.REGISTRY["mtf_quick"], "mode": "perp", "equity": 10000.0, "cadence": "fast", "params": p}
        cfg = PA._cfg(b)
        cfg.dd_policy = False
        r = P.run(mk, PA._variants(mk, b, p), cfg, start_t=start, close_at_end=True)
        t = r["trades"]
        print("%-13s %-28s %+6.1f%%  %3d trades  %2.0f%% won" % (
            s, g, r["curve"][-1][1] / 100 - 100, len(t), 100 * sum(x["pnl"] > 0 for x in t) / max(1, len(t))), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="reports/luck/ut_bot.json")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--desk", type=int, default=0)
    a = ap.parse_args()
    if a.desk:
        desk(a.desk)
    else:
        with mp.Pool(a.workers, initializer=L._load, initargs=(a.data,)) as pool:
            rows = pool.map(four_years, JOBS, chunksize=1)
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1)
        for r in rows:
            print("%-13s %-28s %+6.1f%%/yr  %-34s %d trades" % (r["setup"], r["signal"], r["yearly"], r["years_old_to_new"], r["trades"]))
