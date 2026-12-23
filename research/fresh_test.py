"""New small changes for the breakout version, then an exam on prices no earlier test has touched. Paper research only.

Sets, four separate years each, every year fresh at $10,000 with fees:
  dev   = BTC, ETH, SOL, Dec 2022 to Dec 2026 (searched many times already)
  old   = BTC, ETH, LTC, Dec 2018 to Dec 2022 (never used)
  other = LTC, LINK, AVAX, Dec 2022 to Dec 2026 (never used, but the same market years as dev)
On the unused sets fees are 0.10% a side and whole-contract rounding is off, because contract sizes do not fit those prices.
Rule, written before any result: a change is kept only if it beats its base in both halves of dev AND over old AND over
other. Changes that skip trades must also beat every coin-flip filter on dev.

    python research/fresh_test.py SET DATA_DIR FRESH_DIR OUT.json [workers] [names,comma,separated]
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

DAY, H1, M30 = 86400, 3600, 1800
BASE = {"range_break_d": 10, "exit_tf": 1800, "weekday_only": 1, "stop_atr": 2.0}
# versions already on the desk: the exam also grades them
KNOWN = {"KNOWN original": None, "KNOWN shorts only": {"side_only": -1}, "KNOWN Supertrend 14": L.NAMED["Supertrend 14"],
         "KNOWN breakouts": {"range_break_d": 10, "exit_tf": 1800},
         "KNOWN breakouts, weekdays, lean": {"range_break_d": 10, "exit_tf": 1800, "weekday_only": 1, "lean_days": 30},
         "KNOWN breakouts, weekdays": {"range_break_d": 10, "exit_tf": 1800, "weekday_only": 1}}
NEW = {
    # which breakouts
    "fresh break only (inside range 1 day ago)": {"z_fresh": 1}, "fresh break only (inside range 3 days ago)": {"z_fresh": 3},
    "after a tight range": {"z_tight": 1}, "break by 0.25 of a day's range": {"z_buf": 0.25}, "break by 0.5 of a day's range": {"z_buf": 0.5},
    "another coin breaks out too": {"z_breadth": 1}, "full size only if 20-day breaks too": {"z_two": 1},
    "busy day (volume above 20-day average)": {"z_dvol": 1},
    "not stretched (within 3 days' range of 20-day average)": {"z_far": 3.0},
    # when
    "no Monday": {"z_skip": 0}, "no Friday": {"z_skip": 4}, "not 21-24 UTC": {"z_quiet": 1},
    # how it leaves
    "leave if back inside the range": {"z_fail": 1}, "leave if not ahead after 6 hours": {"z_time": 6},
    "leave if not ahead after 12 hours": {"z_time": 12}, "leave if not ahead after 24 hours": {"z_time": 24},
    "exit on 1h once 2R ahead": {"z_ride": 2.0}, "exit on 1h once 1R ahead": {"z_ride": 1.0},
    "take profit at 4R": {"z_tgt": 4.0}, "take profit at 8R": {"z_tgt": 8.0}, "2-bar exit": {"exit_confirm": 2},
    # how much and how often
    "pause a coin 24h after 2 stops": {"_book": {"stop_streak": 2, "streak_pause_h": 24}},
    "pause a coin 24h after 1 stop": {"_book": {"stop_streak": 1, "streak_pause_h": 24}},
    "half size when jumpy": {"z_jump": 1}, "half size against 30-day direction": {"lean_days": 30},
    "volume 1.3x": {"vol_k": 1.3}, "4h trend": {"trend_gate_h": 4}}
# combinations of the round's dev winners, added after dev and before the exam sets were opened
NEW.update({"4h trend + half size unless 20-day breaks": {"trend_gate_h": 4, "z_two": 1},
            "4h trend + half size against 30-day": {"trend_gate_h": 4, "lean_days": 30}})
FLIPS = {"coin flip %d%% #%d" % (100 * k, s): {"z_rand": (k, s)} for k in (.4, .6, .8) for s in range(6)}
IDEAS = dict({"base": {}}, **NEW, **KNOWN, **FLIPS)
FILES = {"old": ("BTC", "ETH", "LTC"), "other": ("LTC", "LINK", "AVAX")}
_END = [0, ""]


class New(MTFQuick):
    def day(self, i, back=0):
        f = self.m.frame(DAY)
        return f, self.m.maps[DAY][i] - back

    def outside(self, i, side, n):
        f, j = self.day(i)
        if j < n:
            return False
        c = self.m.b.c[i]
        return c > max(f.h[j - n + 1:j + 1]) if side > 0 else c < min(f.l[j - n + 1:j + 1])

    def gates_ok(self, i, side, tf):
        if not MTFQuick.gates_ok(self, i, side, tf):
            return False
        p, m = self.p, self.m
        t, c = m.b.t[i] + 300, m.b.c[i]
        if p.get("z_rand"):
            k, s = p["z_rand"]
            if zlib.crc32(("%s|%s|%d|%d" % (s, m.symbol, t // 14400, side)).encode()) / 2 ** 32 >= k:
                return False
        if "z_skip" in p and (t // DAY + 3) % 7 == p["z_skip"]:
            return False
        if p.get("z_quiet") and (t // 3600) % 24 >= 21:
            return False
        f, j = self.day(i)
        a = self.atr_tf(DAY)
        if j < 45 or a[j] is None:
            return False
        if p.get("z_fresh"):
            k = i - p["z_fresh"] * 288
            if k < 0 or self.outside(k, side, 10):
                return False
        if p.get("z_tight"):
            w = [max(f.h[q - 9:q + 1]) / min(f.l[q - 9:q + 1]) for q in range(j - 30, j + 1)]
            if w[-1] > sorted(w)[len(w) // 2]:
                return False
        if p.get("z_buf"):
            e = max(f.h[j - 9:j + 1]) if side > 0 else min(f.l[j - 9:j + 1])
            if (c - e) * side < p["z_buf"] * a[j]:
                return False
        if p.get("z_dvol") and sum(m.b.v[max(0, i - 287):i + 1]) < sum(f.v[j - 19:j + 1]) / 20:
            return False
        if p.get("z_far") and (c - sum(f.c[j - 19:j + 1]) / 20) * side > p["z_far"] * a[j]:
            return False
        if p.get("z_breadth"):
            ok = False
            for s, o in L._MK.items():
                if s != m.symbol:
                    k = o.where.get(m.b.t[i])
                    g = o.frame(DAY)
                    q = o.maps[DAY][k] if k is not None else -1
                    if q >= 10:
                        ok |= o.b.c[k] > max(g.h[q - 9:q + 1]) if side > 0 else o.b.c[k] < min(g.l[q - 9:q + 1])
            if not ok:
                return False
        return True

    def entry(self, i):
        g = MTFQuick.entry(self, i)
        if g is None:
            return None
        p, c, s = self.p, self.m.b.c[i], g["side"]
        if p.get("z_tgt"):
            g["target"] = c + s * p["z_tgt"] * abs(c - g["stop"])
        if p.get("z_two") and not self.outside(i, s, 20):
            g["size_mult"] = 0.5
        if p.get("z_jump"):
            f, a = self.m.frame(H1), self.atr_tf(H1)
            r = self.m.at(H1, f.memo(("z_rank",), lambda: I.percentile_rank([None if x is None else x / y for x, y in zip(a, f.c)], 720)), i)
            if r is not None and r > 0.8:
                g["size_mult"] = 0.5
        self.risk = abs(c - g["stop"])
        return g

    def exit(self, i, pos):
        p, b, s, k = self.p, self.m.b, pos["side"], pos["i0"]
        ahead = (b.c[i] - b.o[k]) * s
        if p.get("z_time") and i - k == int(p["z_time"] * 12) and ahead <= 0:
            return True
        if p.get("z_fail") and i - k >= 12:
            f, j = self.day(k)
            e = max(f.h[j - 9:j + 1]) if s > 0 else min(f.l[j - 9:j + 1])
            if (b.c[i] - e) * s < 0:
                return True
        if p.get("z_ride") and ahead >= 0:
            if getattr(self, "_k", None) != k:
                self._k, self._best = k, 0.0
            self._best = max(self._best, ahead)
            if self._best >= p["z_ride"] * self.risk:
                d = self.m.at(H1, self.sig[H1], i)
                return d is not None and d != s
        return MTFQuick.exit(self, i, pos)


def load(which, data, fresh, year):
    if which == "dev":
        raw = {s: D.load(D.cache_path(data, D.PERPS[s]["spot"], 300)) for s in PA.SYMS}
    else:  # stand in for the engine's three coin slots
        raw = {s: D.load(os.path.join(fresh, "%s-%s-USD.csv.gz" % (which, c))) for s, c in zip(PA.SYMS, FILES[which])}
    t = min(r[-1][0] for r in raw.values()) + 300
    _END[:] = [t - t % DAY - year * 365 * DAY, which]
    for s in PA.SYMS:
        m = L._MK[s] = L.Market([r for r in raw[s] if _END[0] - 485 * DAY <= r[0] < _END[0]], s, 300)
        m.where = {t: i for i, t in enumerate(m.b.t)}


def one(j):
    k, y = j
    p = {} if k in KNOWN and KNOWN[k] is None else dict(KNOWN[k]) if k in KNOWN else dict(BASE, **IDEAS[k])
    bk = dict({"id": "new", "cls": MTFQuick if k in KNOWN else New, "mode": "perp", "equity": 10000.0, "cadence": "fast"}, **p.pop("_book", {}))
    bk["params"] = p
    cfg = PA._cfg(bk)
    cfg.dd_policy = False
    if _END[1] != "dev":
        cfg.contracts = {}
        cfg.costs["taker"] = cfg.costs["maker"] = 0.001
    r = P.run(L._MK, PA._variants(L._MK, bk, p), cfg, start_t=_END[0] - 365 * DAY, end_t=_END[0], close_at_end=True)
    peak = dd = 0.0
    for _, e in r["curve"]:
        peak = max(peak, e)
        dd = max(dd, 1 - e / peak)
    return j, {"pct": round(r["curve"][-1][1] / 100 - 100, 2), "n": len(r["trades"]), "dd": round(100 * dd, 1)}


def yr(v):
    g = 1.0
    for x in v:
        g *= max(0.0, 1 + x["pct"] / 100)
    return 100 * (g ** (1.0 / len(v)) - 1)


if __name__ == "__main__":
    which, data, fresh, out = sys.argv[1:5]
    names = [n.strip() for n in sys.argv[6].split(";")] if len(sys.argv) > 6 else list(IDEAS)
    res, t0 = {k: [None] * 4 for k in names}, time.time()
    for year in range(4):
        with mp.Pool(int(sys.argv[5]) if len(sys.argv) > 5 else 4, initializer=load, initargs=(which, data, fresh, year)) as pool:
            for (k, y), v in pool.imap_unordered(one, [(k, year) for k in names]):
                res[k][y] = v
        print("%s year -%d done, %.0fs" % (which, year, time.time() - t0), file=sys.stderr, flush=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f)
    fl = sorted(yr(res[k]) for k in names if k in FLIPS)
    if fl:
        print("%s: coin flips best %+.1f%%, median %+.1f%%" % (which, fl[-1], fl[len(fl) // 2]))
    b = res.get("base")
    for k in sorted((k for k in names if k not in FLIPS), key=lambda k: -yr(res[k])):
        v = res[k]
        tag = "" if not b or k == "base" or k in KNOWN else "both" if yr(v[:2]) > yr(b[:2]) and yr(v[2:]) > yr(b[2:]) else ""
        print("%-4s %-56s %+6.1f%%/yr %s drop %2.0f%% %4d" % (tag, k, yr(v), " ".join("%+4.0f" % x["pct"] for x in v), max(x["dd"] for x in v), sum(x["n"] for x in v)))
