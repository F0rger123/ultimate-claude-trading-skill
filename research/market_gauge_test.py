"""Owner's idea (2026-12-27): the desk would do well if it knew which way the whole market is moving.
A market gauge says up or down once a day, from the average of all three coins, and trades against it are skipped.
Rule, written before any result: a gauge helps an account only if it raises the yearly return on all three price sets
of fresh_test.py AND beats every one of 8 made-up gauges that flip at random each week. Paper research only.

    python research/market_gauge_test.py DATA_DIR FRESH_DIR ROSTER.json OUT.json [workers]
"""
import json
import multiprocessing as mp
import os
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stack_test as S  # noqa: E402

F, DAY = S.F, 86400
BOOKS = ("pb_4h_volume_confirmed_donchian", "pb_imp_quiet_break_v2_weekdays", "pb_4h_atr_trailing_trend", "pb_4h_atr_trail_wkday",
         "pb_4h_atr_trail_slow", "pb_mtf_break_4h", "pb_mtf_st14", "pb_fast_mtf")
GAUGES = {"last 3 days": ("ret", 3), "last 7 days": ("ret", 7), "last 30 days": ("ret", 30), "above 20-day average": ("sma", 20),
          "above 50-day average": ("sma", 50), "above 200-day average": ("sma", 200), "50-day above 200-day": ("cross", 0),
          "2 of 3 coins above 50-day": ("breadth", 50)}
FLIPS = {"random gauge #%d" % s: ("flip", s) for s in range(8)}
ALL = dict({"base": None}, **GAUGES, **FLIPS)
_G = {}


def gauges():
    cl = [dict(zip((t // DAY for t in m.frame(DAY).t), m.frame(DAY).c)) for m in F.L._MK.values()]
    days = sorted(set(cl[0]) & set(cl[1]) & set(cl[2]))
    C = np.array([[c[d] for d in days] for c in cl])
    ix = np.exp(np.concatenate([[0], np.cumsum(np.diff(np.log(C), axis=1).mean(axis=0))]))  # equal-weight market

    def sma(x, n):
        c = np.cumsum(np.concatenate([[0], x]))
        return np.concatenate([np.full(n - 1, np.nan), (c[n:] - c[:-n]) / n])
    for k, (kind, n) in dict(GAUGES, **FLIPS).items():
        if kind == "ret":
            v = np.concatenate([np.full(n, np.nan), ix[n:] / ix[:-n] - 1])
        elif kind == "sma":
            v = ix - sma(ix, n)
        elif kind == "cross":
            v = sma(ix, 50) - sma(ix, 200)
        elif kind == "breadth":
            v = sum(np.sign(x - sma(x, n)) for x in C)
        else:
            v = np.array([1 if zlib.crc32(b"%d|%d" % (n, d // 7)) & 1 else -1 for d in days], float)
        # a day's reading is used only from the next day on
        _G[k] = {d + 1: (0 if np.isnan(x) else int(np.sign(x))) for d, x in zip(days, v)}


def load(*a):
    S.load(*a)
    gauges()


def one(j):
    bk, g, y = j
    base = F.PA.REGISTRY[bk["cls"]]
    if g != "base":
        sig = _G[g]

        class Gauged(base):
            def entry(self, i):
                e = base.entry(self, i)
                return None if e and sig.get((self.m.b.t[i] + self.m.base) // DAY, 0) * e["side"] < 0 else e
        S.REGISTRY = dict(F.PA.REGISTRY, gauged=Gauged)
        bk = dict(bk, cls="gauged")
    else:
        S.REGISTRY = F.PA.REGISTRY
    k, y, v = S.curve((bk, y))
    return k, g, y, v


def yr(v):
    return 100 * (np.prod(1 + np.concatenate(v)) ** .25 - 1)


def dd(v):
    e = np.concatenate([[1], np.cumprod(1 + np.concatenate(v))])
    return 100 * (1 - e / np.maximum.accumulate(e)).max()


if __name__ == "__main__":
    data, fresh, roster, out = sys.argv[1:5]
    books, got = {b["id"]: b for b in json.load(open(roster, encoding="utf-8"))}, {}
    for w in S.SETS:
        for y in range(4):
            for slow in (1, 0):
                js = [(books[b], g, y) for b in BOOKS for g in ALL if (books[b]["cadence"] == "slow") == bool(slow)]
                with mp.Pool(int(sys.argv[5]) if len(sys.argv) > 5 else 6, initializer=load, initargs=(w, data, fresh, y, slow)) as p:
                    for k, g, y_, v in p.imap_unordered(one, js):
                        got.setdefault(k, {}).setdefault(g, {}).setdefault(w, [None] * 4)[3 - y_] = v
            print(w, y, file=sys.stderr, flush=True)
    five = BOOKS[:5]
    got["THE FIVE SLOW ACCOUNTS"] = {g: {w: [np.mean([got[b][g][w][y] for b in five], axis=0) for y in range(4)] for w in S.SETS} for g in ALL}
    res = {}
    for k in ["THE FIVE SLOW ACCOUNTS"] + list(BOOKS):
        r = res[k] = {g: {w: [round(float(yr(got[k][g][w])), 1), round(float(dd(got[k][g][w])), 1)] for w in S.SETS} for g in ALL}
        print(k)
        for g in ["base"] + list(GAUGES):
            ok = all(r[g][w][0] > max([r["base"][w][0]] + [r[f][w][0] for f in FLIPS]) for w in S.SETS)
            print("  %-4s %-28s" % ("KEEP" if ok and g != "base" else "", g), "  ".join("%s %+6.1f%%/yr drop %3.0f%%" % (w, *r[g][w]) for w in S.SETS))
        print("       best random gauge           ", "  ".join("%s %+6.1f%%/yr" % (w, max(r[f][w][0] for f in FLIPS)) for w in S.SETS))
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
