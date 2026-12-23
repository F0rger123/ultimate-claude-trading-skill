"""Owner's idea (2026-12-23): read bull or bear from the daily chart, then trade mostly longs or mostly shorts.

`forecast`: how well each daily "compass" says what comes next, and what simply following it earns.
`trade`: the owner's method leaning with each compass, 4 years with fees, each year fresh at $10,000. Lean modes:
  only   = no trades against the compass
  half   = trades against it at half size
  proof  = trades against it only when the 1h ADX is 40 or more
Placebos: compasses that flip at random (about every 40 days). Pass rule, written before the results: beats its base
in both halves, beats every random compass, and makes at least 15% a year.
Also here: a round of other small changes to the breakout version, against coin-flip filters (same pass rule).

    python research/regime_test.py forecast DATA_DIR
    python research/regime_test.py trade DATA_DIR OUT.json [workers]
"""
import json
import multiprocessing as mp
import random
import sys
import time

import idea_test as T
from luck_test import P, PA
from tradedesk import indicators as I

DAY = T.DAY
BREAK = {"range_break_d": 10, "exit_tf": 1800}
BASES = {"original": {}, "breakouts only": BREAK, "Supertrend 14": T.ST14}
NAMES = {"st": "daily Supertrend buy/sell", "sma50": "above/below 50-day average", "sma200": "above/below 200-day average",
         "cross": "50-day over/under 200-day (golden cross)", "mom30": "up/down over 30 days", "mom90": "up/down over 90 days",
         "btc200": "Bitcoin above/below its 200-day average", "vote": "majority of st, sma50, sma200, mom30, mom90"}
MODES = ("only", "half", "proof")
SMALL = {"weekdays": {"weekday_only": 1}, "stop 1.0": {"stop_atr": 1.0}, "stop 2.0": {"stop_atr": 2.0}, "stop 2.5": {"stop_atr": 2.5},
         "stop 3.5": {"stop_atr": 3.5}, "ADX 20": {"adx_min": 20}, "ADX 30": {"adx_min": 30}, "no volume check": {"vol_k": 0},
         "volume 1.3x": {"vol_k": 1.3}, "volume 1.8x": {"vol_k": 1.8}, "4h trend": {"trend_gate_h": 4},
         "exit on 1h": {"exit_tf": 3600}, "2-bar exit": {"exit_confirm": 2}, "entry held 2 bars": {"entry_confirm": 2},
         "entry held 3 bars": {"entry_confirm": 3}, "Supertrend 7": {"st_n": 7}, "Supertrend 14": {"st_n": 14},
         "Supertrend width 2": {"st_mult": 2.0}, "Supertrend width 4": {"st_mult": 4.0}, "break-even at 1R": {"be_r": 1.0},
         "break-even at 2R": {"be_r": 2.0}, "trail 3R from 2R": {"trail_r": 3.0, "trail_from_r": 2.0},
         "skip quiet markets": {"min_atr_frac": 0.005}, "BTC 4h trend agrees": {"x_btc": 1},
         "no chasing (3 ATR)": {"x_ext": 3.0}, "Europe + US hours": {"x_hours": (7, 21)}}


def compass(d, btc):
    """name -> list of +1 (bull), -1 (bear) or 0 (not known yet), one per closed day."""
    c = d["c"]
    n = len(c)

    def sma(k):
        return [None if i < k - 1 else sum(c[i - k + 1:i + 1]) / k for i in range(n)]

    def sign(a, b):
        return [0 if x is None or y is None else (1 if x > y else -1) for x, y in zip(a, b)]
    s50, s200 = sma(50), sma(200)
    o = {"st": [x or 0 for x in I.signal_line(d["h"], d["l"], c, "supertrend", n=10, mult=3.0)],
         "sma50": sign(c, s50), "sma200": sign(c, s200), "cross": sign(s50, s200),
         "mom30": sign(c, [None] * 30 + c[:-30]), "mom90": sign(c, [None] * 90 + c[:-90])}
    if btc is not None:
        o["btc200"] = [btc.get(t, 0) for t in d["t"]]
    o["vote"] = [(s > 0) - (s < 0) for s in (o["st"][i] + o["sma50"][i] + o["sma200"][i] + o["mom30"][i] + o["mom90"][i] for i in range(n))]
    return o


def attach():
    for s, d in T._DAILY.items():
        d["t"] = sorted(d["idx"], key=d["idx"].get)
    b = T._DAILY["BTC"]
    btc = dict(zip(b["t"], compass(b, None)["sma200"]))
    for s, d in T._DAILY.items():
        d["cmp"] = compass(d, btc)
        c = d["c"]
        for k in (15, 20, 25, 40, 50, 60):  # neighbours of the 30-day move
            d["cmp"]["mom%d" % k] = [0 if i < k else (1 if c[i] > c[i - k] else -1) for i in range(len(c))]
        for k in range(12):
            r, v, out = random.Random("%s%d" % (s, k)), 1, []
            for _ in d["c"]:
                if r.random() < 1 / 40:
                    v = -v
                out.append(v)
            d["cmp"]["rand%d" % k] = out


_Idea = T.Idea


class Lean(_Idea):
    def entry(self, i):
        g = _Idea.entry(self, i)
        k = self.p.get("x_cmp")
        if g is None or not k:
            return g
        d, j = self.day(i)
        v = 0 if j is None else d["cmp"][k][j]
        if v == g["side"]:
            return g
        mode = self.p["x_mode"]
        if mode == "half":
            return dict(g, size_mult=0.5)
        if mode == "proof":
            f = self.m.frame(3600)
            x = self.m.at(3600, f.memo(("adx", 14), lambda: I.adx(f.h, f.l, f.c, 14))[0], i)
            return g if x is not None and x >= 40 else None
        return None


T.Idea = Lean


def init(data, year):
    T.load(data, year)
    attach()
    T.BASES, T.IDEAS = BASES, dict(IDEAS, **FINAL)


RAND = {"random #%d %s" % (k, m): {"x_cmp": "rand%d" % k, "x_mode": m} for m in MODES for k in range(12 if m == "only" else 8)}
LEANS = {"%s: %s" % (m, NAMES[k]): {"x_cmp": k, "x_mode": m} for k in NAMES for m in MODES}
WD = {"weekday_only": 1}
FINAL = dict({"weekdays": WD, "weekdays, 20-day range": dict(WD, range_break_d=20), "weekdays, 15-day range": dict(WD, range_break_d=15),
              "weekdays, stop 2.0": dict(WD, stop_atr=2.0), "weekdays, stop 1.75": dict(WD, stop_atr=1.75), "stop 1.75": {"stop_atr": 1.75},
              "weekdays, 20-day range, lean 30d": dict(WD, x_mode="half", range_break_d=20, x_cmp="mom30")},
             **{"weekdays, lean %dd" % k: dict(WD, x_mode="half", x_cmp="mom%d" % k) for k in (15, 20, 25, 30, 40, 50, 60)},
             **{"weekdays, lean %s" % k: dict(WD, x_mode="half", x_cmp=k) for k in ["st", "sma50"] + ["rand%d" % q for q in range(8)]})
IDEAS = dict({"base": {}}, **LEANS, **RAND, **SMALL, **T.PLACEBO)


def forecast(data):
    raw = T.daily(data)
    for s, r in raw.items():
        T._DAILY[s] = {"c": [x[4] for x in r], "h": [x[2] for x in r], "l": [x[1] for x in r], "idx": {x[0] // DAY: i for i, x in enumerate(r)}}
    attach()
    T0 = 1669852800 // DAY  # Dec 2022: the same four years as the trading test
    print("share of days the call was right | average move after a bull call / after a bear call")
    for k in NAMES:
        hit, avg, flips, gain = {1: [], 7: [], 30: []}, {(h, v): [] for h in (1, 7, 30) for v in (1, -1)}, 0, []
        for s, d in T._DAILY.items():
            v, c, eq = d["cmp"][k], d["c"], 1.0
            for i in range(200, len(c) - 1):
                if d["t"][i] < T0 or not v[i]:
                    continue
                if v[i] != v[i - 1]:
                    flips += 1
                    eq *= 1 - 0.0015 * 2
                eq *= 1 + v[i] * (c[i + 1] / c[i] - 1)
                for h in hit:
                    if i + h < len(c):
                        m = c[i + h] / c[i] - 1
                        hit[h].append(m * v[i] > 0)
                        avg[(h, v[i])].append(m)
            gain.append(eq)
        yrs = (len(d["c"]) - d["idx"][T0]) / 365
        print("%-46s right: next day %.0f%%, week %.0f%%, 30 days %.0f%% | 30-day move after bull %+.1f%%, after bear %+.1f%% | %d flips/coin/yr | follow it: %s, avg %+.0f%%/yr" % (
            NAMES[k], *(100 * sum(hit[h]) / len(hit[h]) for h in (1, 7, 30)), 100 * sum(avg[(30, 1)]) / len(avg[(30, 1)]),
            100 * sum(avg[(30, -1)]) / len(avg[(30, -1)]), flips / 3 / yrs, " ".join("%+.0f%%" % (100 * g - 100) for g in gain),
            100 * ((sum(gain) / 3) ** (1 / yrs) - 1)))
    for s, d in T._DAILY.items():
        i = d["idx"][T0]
        up = sum(d["c"][j + 30] > d["c"][j] for j in range(i, len(d["c"]) - 30)) / (len(d["c"]) - 30 - i)
        print(s, "just hold since Dec 2022: %+.0f%% ; up over the next 30 days %.0f%% of the time" % (100 * (d["c"][-1] / d["c"][i] - 1), 100 * up))


def report(res):
    for b, r in res.items():
        base = r["base"]
        for title, group, plc in [(m, [k for k in LEANS if k.startswith(m)], [k for k in RAND if k.endswith(m)]) for m in MODES] + [("small", list(SMALL), list(T.PLACEBO))]:
            pv = sorted(T.yr(r[k]) for k in plc if r[k][0])
            rows = [k for k in group if r[k][0]]
            if not rows:
                continue
            print("\n%s / %s: base %+.1f%%/yr; random best %+.1f%%, median %+.1f%%" % (b, title, T.yr(base), pv[-1], pv[len(pv) // 2]))
            for k in sorted(rows, key=lambda k: -T.yr(r[k])):
                v = r[k]
                ok = T.yr(v[2:]) > T.yr(base[2:]) and T.yr(v[:2]) > T.yr(base[:2]) and T.yr(v) > pv[-1] and T.yr(v) >= 15
                print("%s %-52s %+6.1f%%/yr  %s  drop %2.0f%%  %4d" % ("PASS" if ok else "    ", k, T.yr(v), " ".join("%+4.0f" % x["pct"] for x in v), max(x["dd"] for x in v), sum(x["n"] for x in v)))


if __name__ == "__main__":
    if sys.argv[1] == "forecast":
        forecast(sys.argv[2])
        sys.exit()
    if sys.argv[1] == "final":  # the two winners together, and nearby settings
        out = {k: [None] * 4 for k in FINAL}
        for year in range(4):
            with mp.Pool(5, initializer=init, initargs=(sys.argv[2], year)) as pool:
                for (b, k, y), v in pool.imap_unordered(T.one, [("breakouts only", k, year) for k in FINAL]):
                    out[k][y] = v
        with open(sys.argv[3], "w", encoding="utf-8") as f:
            json.dump(out, f)
        for k, v in sorted(out.items(), key=lambda x: -T.yr(x[1])):
            print("%-34s %+6.1f%%/yr  %s  drop %2.0f%%  %4d" % (k, T.yr(v), " ".join("%+4.0f" % x["pct"] for x in v), max(x["dd"] for x in v), sum(x["n"] for x in v)))
        sys.exit()
    res = {b: {k: [None] * 4 for k in IDEAS} for b in BASES}
    small = set(SMALL) | set(T.PLACEBO)
    t0 = time.time()
    for year in range(4):
        jobs = [(b, k, year) for b in BASES for k in IDEAS if b == "breakouts only" or k not in small]
        with mp.Pool(int(sys.argv[4]) if len(sys.argv) > 4 else 5, initializer=init, initargs=(sys.argv[2], year)) as pool:
            for (b, k, y), v in pool.imap_unordered(T.one, jobs):
                res[b][k][y] = v
        print("year -%d done, %.0fs" % (year, time.time() - t0), file=sys.stderr, flush=True)
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(res, f)
    report(res)
