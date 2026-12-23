"""One-change ideas for the owner's method, tested against coin-flip filters. Paper research only.

Each idea adds ONE rule to a base version. Every year starts fresh at $10,000 with fees. A filter that removes
trades from a losing strategy always "helps", so each idea is compared with placebos: filters that keep a random
share of signals. The pass rule was written before any result was seen:
  1. beats its base in both halves (the two older years, and the two newer years), and
  2. beats every placebo of the same base over the four years, and
  3. makes at least 15% a year over the four years.

    python research/idea_test.py DATA_DIR OUT.json [workers]
"""
import json
import multiprocessing as mp
import os
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import luck_test as L  # noqa: E402
from luck_test import P, PA  # noqa: E402
from tradedesk import data as D, indicators as I  # noqa: E402
from tradedesk.strategies import MTFQuick  # noqa: E402

DAY, H1, H4 = 86400, 3600, 14400
ST14 = L.NAMED["Supertrend 14"]
BASES = {"original": {}, "original shorts": {"side_only": -1}, "Supertrend 14": ST14}
# rules the engine already has
OLD = {"ADX 25": {"adx_min": 25}, "ADX 30": {"adx_min": 30}, "weekdays": {"weekday_only": 1}, "volume 1.8x": {"vol_k": 1.8},
       "4h trend": {"trend_gate_h": 4}, "stop 2.5": {"stop_atr": 2.5},
       "stop 3.5": {"stop_atr": 3.5}, "exit on 30m": {"exit_tf": 1800}, "exit on 1h": {"exit_tf": 3600},
       "chop rules": {"chop_mode": 1, "exit_tf": 3600, "entry_confirm": 3}, "Supertrend 14": {"st_n": 14}}
# new rules
NEW = {"daily EMA 50/200": {"x_dema": 1}, "side by 50-day average": {"x_sma": 50}, "side by 100-day average": {"x_sma": 100}, "side by 200-day average": {"x_sma": 200},
       "side by 30-day move": {"x_mom": 30}, "side by 90-day move": {"x_mom": 90},
       "shorts only under 100-day average": {"x_sma": 100, "side_only": -1},
       "shorts only under 200-day average": {"x_sma": 200, "side_only": -1},
       "longs only": {"side_only": 1}, "shorts only": {"side_only": -1},
       "longs need ADX 40": {"x_long_adx": 40},
       "US hours": {"x_hours": (13, 21)}, "Europe + US hours": {"x_hours": (7, 21)}, "Asia hours": {"x_hours": (0, 8)},
       "no chasing (2 ATR from 1h average)": {"x_ext": 2.0}, "no chasing (3 ATR)": {"x_ext": 3.0},
       "skip after 3-day move over 10%": {"x_burst": 0.10}, "skip after 3-day move over 15%": {"x_burst": 0.15},
       "BTC 4h trend agrees": {"x_btc": 1},
       "break of 10-day range": {"x_brk": 10}, "break of 20-day range": {"x_brk": 20},
       "calm half of volatility": {"x_vol": (0, .5)}, "jumpy half of volatility": {"x_vol": (.5, 1)}}
PLACEBO = {"coin flip %d%% #%d" % (100 * k, s): {"x_rand": (k, s)} for k in (.25, .5, .75) for s in range(8)}
if os.environ.get("ROUND") == "2":
    # round 2, written after round 1: grow the one rule that rescued the original (break of the 10 or 20-day range)
    BASES = {"original + 10-day break": {"x_brk": 10}, "original + 20-day break": {"x_brk": 20}}
    NEW = {k: v for k, v in NEW.items() if not k.startswith(("side by", "skip", "no chasing", "break"))}
    NEW.update({"break of %d-day range" % n: {"x_brk": n} for n in (5, 7, 15, 30, 40, 55)})
    OLD.update({"wait for 2 exit bars": {"exit_confirm": 2}, "entry held 3 bars": {"entry_confirm": 3}})
if os.environ.get("ROUND") == "3":  # the round-2 leaders, split by side and with neighbouring range lengths
    BASES = {"break + exit on 30m": {"exit_tf": 1800, "x_brk": 10}}
    OLD = {}
    NEW = {"%s, %d-day" % (n, k): dict(d, x_brk=k) for k in (7, 10, 15, 20, 30) for n, d in
           (("both", {}), ("shorts only", {"side_only": -1}), ("longs only", {"side_only": 1}))}
IDEAS = dict({"base": {}}, **OLD, **NEW, **PLACEBO)
_DAILY = {}


class Idea(MTFQuick):
    def gates_ok(self, i, side, tf):
        return MTFQuick.gates_ok(self, i, side, tf) and self.extra_ok(i, side)

    def day(self, i):
        """Index of the last daily candle that has closed."""
        d = _DAILY[self.m.symbol]
        return d, d["idx"].get((self.m.b.t[i] + 300) // DAY - 1)

    def extra_ok(self, i, side):
        p, m = self.p, self.m
        t = m.b.t[i] + 300
        if p.get("x_rand"):
            k, s = p["x_rand"]
            if zlib.crc32(("%s|%s|%d|%d" % (s, m.symbol, t // 14400, side)).encode()) / 2 ** 32 >= k:
                return False
        if p.get("x_hours"):
            a, b = p["x_hours"]
            if not a <= (t // 3600) % 24 < b:
                return False
        c = m.b.c[i]
        if any(p.get(k) for k in ("x_sma", "x_mom", "x_brk", "x_burst", "x_dema")):
            d, j = self.day(i)
            if j is None:
                return False
            if p.get("x_sma"):
                n = p["x_sma"]
                if j < n or (c - sum(d["c"][j - n + 1:j + 1]) / n) * side <= 0:
                    return False
            if p.get("x_mom"):
                n = p["x_mom"]
                if j < n or (c - d["c"][j - n + 1]) * side <= 0:
                    return False
            if p.get("x_dema") and (d["e50"][j] is None or d["e200"][j] is None or (d["e50"][j] - d["e200"][j]) * side <= 0):
                return False
            if p.get("x_burst") and (c / d["c"][j - 2] - 1) * side > p["x_burst"]:
                return False
            if p.get("x_brk"):
                n = p["x_brk"]
                if (side > 0 and c <= max(d["h"][j - n + 1:j + 1])) or (side < 0 and c >= min(d["l"][j - n + 1:j + 1])):
                    return False
        f = m.frame(H1)
        if p.get("x_long_adx") and side > 0:
            x = m.at(H1, f.memo(("adx", 14), lambda: I.adx(f.h, f.l, f.c, 14))[0], i)
            if x is None or x < p["x_long_adx"]:
                return False
        if p.get("x_ext"):
            e, a = m.at(H1, f.memo(("ema", 20), lambda: I.ema(f.c, 20)), i), m.at(H1, self.atr_tf(H1), i)
            if e is None or not a or (c - e) * side > p["x_ext"] * a:
                return False
        if p.get("x_vol"):
            a = self.atr_tf(H1)
            r = m.at(H1, f.memo(("x_rank",), lambda: I.percentile_rank([None if x is None else x / y for x, y in zip(a, f.c)], 720)), i)
            if r is None or not p["x_vol"][0] <= r <= p["x_vol"][1]:
                return False
        if p.get("x_btc"):
            b = L._MK["BTC"]
            g = b.frame(H4)
            k = b.memo_idx.get(m.b.t[i])
            if k is None:
                return False
            x = b.at(H4, g.memo(("ema", 50), lambda: I.ema(g.c, 50)), k)
            y = b.at(H4, g.memo(("ema", 200), lambda: I.ema(g.c, 200)), k)
            if x is None or y is None or (x - y) * side <= 0:
                return False
        return True


def daily(data):
    """Daily candles from 2021 on (Coinbase, public), kept in DATA_DIR, so long averages are ready in the first year."""
    import datetime
    import urllib.request
    p = os.path.join(data, "daily.json")
    if not os.path.exists(p):
        out = {}
        for s in PA.SYMS:
            rows, t, now = {}, 1609459200, int(time.time()) // DAY * DAY
            while t < now:
                iso = [datetime.datetime.fromtimestamp(x, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") for x in (t, t + 299 * DAY)]
                u = "https://api.exchange.coinbase.com/products/%s/candles?granularity=86400&start=%s&end=%s" % (D.PERPS[s]["spot"], iso[0], iso[1])
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "candles"}), timeout=30) as f:
                    rows.update({r[0]: r for r in json.load(f)})
                t += 300 * DAY
                time.sleep(0.2)
            out[s] = [rows[k] for k in sorted(rows) if k < now]
        with open(p, "w", encoding="utf-8") as f:
            json.dump(out, f)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


_END = [0]


def load(data, year):
    """One test year plus 120 days of warm-up, to keep each worker small."""
    raw = {s: D.load(D.cache_path(data, D.PERPS[s]["spot"], 300)) for s in PA.SYMS}
    t = min(r[-1][0] for r in raw.values()) + 300
    _END[0] = end = t - t % DAY - year * 365 * DAY
    dd = daily(data)
    for s in PA.SYMS:
        m = L._MK[s] = L.Market([r for r in raw[s] if end - 485 * DAY <= r[0] < end], s, 300)
        m.symbol = s
        m.memo_idx = {t: i for i, t in enumerate(m.b.t)} if s == "BTC" else None
        c = [r[4] for r in dd[s]]  # time, low, high, open, close, volume
        _DAILY[s] = {"c": c, "h": [r[2] for r in dd[s]], "l": [r[1] for r in dd[s]], "e50": I.ema(c, 50), "e200": I.ema(c, 200),
                     "idx": {r[0] // DAY: i for i, r in enumerate(dd[s])}}


def one(j):
    b, k, y = j
    p = dict(BASES[b], **IDEAS[k])
    end = _END[0]
    bk = {"id": "idea", "cls": Idea, "mode": "perp", "equity": 10000.0, "cadence": "fast", "params": p}
    cfg = PA._cfg(bk)
    cfg.dd_policy = False
    r = P.run(L._MK, PA._variants(L._MK, bk, p), cfg, start_t=end - 365 * DAY, end_t=end, close_at_end=True)
    peak = dd = 0.0
    for _, e in r["curve"]:
        peak = max(peak, e)
        dd = max(dd, 1 - e / peak)
    tr = r["trades"]
    return j, {"pct": r["curve"][-1][1] / 100 - 100, "n": len(tr), "dd": 100 * dd, "fees": sum(t["fees"] for t in tr),
               "gross": sum(t["gross"] for t in tr), "win": sum(t["pnl"] > 0 for t in tr)}


def yr(v):
    g = 1.0
    for x in v:
        g *= max(0.0, 1 + x["pct"] / 100)
    return 100 * (g ** (1.0 / len(v)) - 1)


def report(res):
    for b in BASES:
        rows = {k: res[b][k] for k in IDEAS if k in res[b]}
        base = rows["base"]
        plc = [yr(rows[k]) for k in PLACEBO]
        print("\n%s: base %+.1f%%/yr; coin-flip filters best %+.1f%%, median %+.1f%%" % (b, yr(base), max(plc), sorted(plc)[len(plc) // 2]))
        for k, v in sorted(((k, v) for k, v in rows.items() if k not in PLACEBO), key=lambda x: -yr(x[1])):
            both = yr(v[2:]) > yr(base[2:]) and yr(v[:2]) > yr(base[:2])
            ok = k != "base" and both and yr(v) > max(plc) and yr(v) >= 15
            print("%s %-36s %+7.1f%%/yr  last year first %s  drop %2.0f%%  %4d trades" % (
                "PASS" if ok else "    ", k, yr(v), " ".join("%+5.0f" % x["pct"] for x in v), max(x["dd"] for x in v), sum(x["n"] for x in v)))


if __name__ == "__main__":
    out = sys.argv[2]
    daily(sys.argv[1])
    res = {b: {k: [None] * 4 for k in IDEAS} for b in BASES}
    t0 = time.time()
    for year in range(4):
        jobs = [(b, k, year) for b in BASES for k in IDEAS if k in PLACEBO or not os.environ.get("PLACEBO_ONLY")]
        with mp.Pool(int(sys.argv[3]) if len(sys.argv) > 3 else 6, initializer=load, initargs=(sys.argv[1], year)) as pool:
            for (b, k, y), v in pool.imap_unordered(one, jobs):
                res[b][k][y] = v
        print("year -%d done, %.0fs" % (year, time.time() - t0), file=sys.stderr, flush=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f)
    if os.environ.get("PLACEBO_ONLY"):
        for b in BASES:
            print(b, "coin flips", sorted(round(yr(res[b][k]), 1) for k in PLACEBO))
    else:
        report(res)
