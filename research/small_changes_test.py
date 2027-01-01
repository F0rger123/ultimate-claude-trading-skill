"""Small one-rule changes to the owner's method that no earlier test covered. Paper research only.

Two starting points: "break" (10-day breakouts, weekdays, stop 2.0, 4-hour trend) and "st14" (sturdy Supertrend 14).
Sets, four separate years each, every year fresh at $10,000 with fees:
  dev = BTC, ETH, SOL 2022-26   old = BTC, ETH, LTC 2018-22   other = LTC, LINK, AVAX 2022-26
  new = XRP, DOGE, ADA 2022-26 (never used by any earlier test; Binance prices)
Rule, written before any result: a change is kept only if its yearly return beats its starting point on all four sets
and its return per worst drop is not lower on dev. Changes that only skip trades must also beat every coin flip on dev
that keeps a similar share of trades. About 40 ideas on two starting points, so one or two passes can still be luck.

    python research/small_changes_test.py SET FILES_DIR OUT.json [workers] [idea;idea]
FILES_DIR holds SET-COIN-USD.csv.gz with 5-minute candles.
"""
import collections
import gzip
import json
import multiprocessing as mp
import os
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tradedesk import indicators as I, paper as PA, portfolio as P  # noqa: E402
from tradedesk.market import Market  # noqa: E402
from tradedesk.strategies import MTFQuick  # noqa: E402

DAY, H4, H1, M30, M15 = 86400, 14400, 3600, 1800, 900
BASES = {"break": {"range_break_d": 10, "exit_tf": M30, "weekday_only": 1, "stop_atr": 2.0, "trend_gate_h": 4},
         "st14": {"chop_mode": 1, "exit_tf": H1, "entry_confirm": 3, "trend_gate_h": 4, "vol_k": 1.8, "stop_atr": 2.5,
                  "adx_min": 30, "weekday_only": 1, "st_n": 14}}
SETS = {"dev": ("BTC", "ETH", "SOL"), "old": ("BTC", "ETH", "LTC"), "other": ("LTC", "LINK", "AVAX"), "new": ("XRP", "DOGE", "ADA")}
IDEAS = {
    # several coins at once
    "one trade per direction at a time": {"z_same": 1}, "two trades per direction at a time": {"z_same": 2},
    "half size for the second coin the same way": {"z_samehalf": 1}, "Bitcoin's 1h signal agrees": {"z_btc": 1},
    # winners and partial exits (owner: "you exit at half the profit")
    "add half again once 1R ahead": {"z_add": (1.0, 0.5)}, "add full again once 1R ahead": {"z_add": (1.0, 1.0)},
    "add half again once 2R ahead": {"z_add": (2.0, 0.5)}, "sell half at 2R": {"z_part": 2.0}, "sell half at 4R": {"z_part": 4.0},
    "break-even at 1R": {"be_r": 1.0}, "break-even at 2R": {"be_r": 2.0},
    "trail 3R from 3R ahead": {"trail_r": 3.0, "trail_from_r": 3.0},
    # where the stop goes
    "stop at the 1h Supertrend line": {"z_line": H1}, "stop at the 30m Supertrend line": {"z_line": M30},
    "stop behind the last 12 hours' low or high": {"z_swing": 144},
    "stop from the 1h range (1.0 ATR)": {"z_atr1h": 1.0}, "stop from the 1h range (1.5 ATR)": {"z_atr1h": 1.5},
    # volume, the owner's confirmation, read in other ways
    "last hour's volume 1.5x": {"z_hvol": 1.5}, "last hour's volume 2x": {"z_hvol": 2.0},
    "last 4 hours' volume 1.3x": {"z_4vol": 1.3}, "up-volume beats down-volume, last 6h": {"z_updn": 72},
    "up-volume beats down-volume, last 24h": {"z_updn": 288},
    # how fresh or late the move is
    "1h signal younger than 12h": {"z_young": 12}, "1h signal younger than 24h": {"z_young": 24},
    "1h signal older than 6h": {"z_old": 6}, "day has not run 1 normal day yet": {"z_ran": 1.0},
    "day has not run 1.5 normal days yet": {"z_ran": 1.5}, "one entry per coin per day": {"z_once": 1},
    # better confirmation
    "bar closes in its best third": {"z_strong": 1}, "three Supertrend lengths agree on 1h": {"z_vote": 1},
    "trend strength rising over 6h": {"z_adxup": 6}, "right side of the 50-day average": {"z_d50": 50},
    "right side of the 20-day average": {"z_d50": 20}, "right side of the week's average price": {"z_vwap": 7},
    "closes outside the closing range": {"z_close": 10}, "1h UT Bot agrees too": {"z_ut": 1},
    # how it leaves
    "leave only if 30m and 1h both flip": {"z_xboth": (M30, H1)}, "leave only if 15m and 30m both flip": {"z_xboth": (M15, M30)},
    # bet size
    "size by how many ranges broke (5/10/20/40 days)": {"z_votes": 1}, "size up to 1x by trend strength": {"z_adxsize": 1}}
# added after dev: is adding to winners only a bigger bet, and does its setting matter?
IDEAS.update({"control: every trade 1.25x": {"z_size": 1.25}, "control: every trade 1.5x": {"z_size": 1.5},
              "add half again once 0.5R ahead": {"z_add": (0.5, 0.5)}, "add half again once 1.5R ahead": {"z_add": (1.5, 0.5)},
              "add half again once 3R ahead": {"z_add": (3.0, 0.5)}, "add full again once 2R ahead": {"z_add": (2.0, 1.0)}})
# the one change that passed all four sets ("last 24h" on "break"): other lengths, and coin flips that skip as few trades
IDEAS.update({"up-volume beats down-volume, last %dh" % h: {"z_updn": h * 12} for h in (12, 16, 20, 30, 36, 48)})
FLIPS = {"coin flip 93%% #%d" % s: {"z_rand": (.93, 100 + s)} for s in range(24)}
FLIPS.update({"coin flip %d%% #%d" % (100 * k, s): {"z_rand": (k, s)} for k in (.35, .5, .65, .8, .92) for s in range(4)})
ALL = dict({"base": {}}, **IDEAS, **FLIPS)
_MK, _INFO = {}, [0, "", 0]


def st_line(h, l, c, n, mult):
    """The Supertrend line itself: the price at which the signal flips."""
    a, out, up, dn, d = I.atr(h, l, c, n), [None] * len(c), None, None, 1
    for i in range(len(c)):
        if a[i] is None:
            continue
        mid = (h[i] + l[i]) / 2
        bu, bd = mid - mult * a[i], mid + mult * a[i]
        if up is None:
            up, dn = bu, bd
        else:
            up = max(bu, up) if c[i - 1] > up else bu
            dn = min(bd, dn) if c[i - 1] < dn else bd
            d = -1 if d == 1 and c[i] < up else 1 if d == -1 and c[i] > dn else d
        out[i] = up if d == 1 else dn
    return out


class New(MTFQuick):
    """`slot` is the coin's key in this run; `desk` is shared by the coins of one run: {slot: (time seen, side)}."""
    slot, desk, main, leg = "", None, None, None

    def adx(self):
        f = self.m.frame(H1)
        return f.memo(("adx", 14), lambda: I.adx(f.h, f.l, f.c, 14))[0]

    def csum(self, kind):
        def make():
            out, s, b = [0.0], 0.0, self.m.b
            for o, c, v, h, l in zip(b.o, b.c, b.v, b.h, b.l):
                s += v if kind == "v" else v * ((c > o) - (c < o)) if kind == "d" else v * (h + l + c) / 3
                out.append(s)
            return out
        return self.m.b.memo(("csum", kind), make)

    def same_way(self, i, s):
        t = self.m.b.t[i]
        return sum(1 for k, (u, d) in self.desk.items() if k != self.slot and d == s and t - u <= 300)

    def ok(self, i, s, c):
        p, m, b = self.p, self.m, self.m.b
        t = b.t[i] + 300
        if p.get("z_rand"):
            k, seed = p["z_rand"]
            if zlib.crc32(("%s|%s|%d|%d" % (seed, self.slot, t // 14400, s)).encode()) / 2 ** 32 >= k:
                return False
        if p.get("z_same") and self.same_way(i, s) >= p["z_same"]:
            return False
        if p.get("z_btc"):
            o = _MK["BTC"]
            k = o.where.get(b.t[i])
            f = o.frame(H1)
            g = f.memo(("sig", "supertrend", p["st_n"], p["st_mult"]), lambda: I.signal_line(f.h, f.l, f.c, "supertrend", n=p["st_n"], mult=p["st_mult"], o=f.o))
            if k is None or o.at(H1, g, k) != s:
                return False
        for name, n in (("z_hvol", 12), ("z_4vol", 48)):
            if p.get(name):
                v = self.csum("v")
                if i < 2016 or (v[i + 1] - v[i + 1 - n]) / n < p[name] * (v[i + 1] - v[i + 1 - 2016]) / 2016:
                    return False
        if p.get("z_updn"):
            v = self.csum("d")
            if i < p["z_updn"] or (v[i + 1] - v[i + 1 - p["z_updn"]]) * s <= 0:
                return False
        if p.get("z_young") or p.get("z_old"):
            h, j = self.sig[H1], m.maps[H1][i]
            age = 1
            while j - age >= 0 and h[j - age] == s and age < 400:
                age += 1
            if h[j] != s:
                age = 0
            if (p.get("z_young") and age > p["z_young"]) or (p.get("z_old") and age < p["z_old"]):
                return False
        if p.get("z_ran"):
            a, k = m.at(DAY, self.atr_tf(DAY), i), i - 288
            if not a or k < 0 or (c - b.c[k]) * s > p["z_ran"] * a:
                return False
        if p.get("z_once") and getattr(self, "_day", None) == t // DAY:
            return False
        if p.get("z_strong") and (b.h[i] <= b.l[i] or ((c - b.l[i]) if s > 0 else (b.h[i] - c)) < (b.h[i] - b.l[i]) * 2 / 3):
            return False
        if p.get("z_vote"):
            f = m.frame(H1)
            for n in (7, 21):
                g = f.memo(("sig", "supertrend", n, 3.0), lambda: I.signal_line(f.h, f.l, f.c, "supertrend", n=n, mult=3.0, o=f.o))
                if m.at(H1, g, i) != s:
                    return False
        if p.get("z_adxup"):
            a, j = self.adx(), m.maps[H1][i]
            if j < 6 or a[j - 6] is None or a[j] <= a[j - 6]:
                return False
        if p.get("z_d50"):
            f, n = m.frame(DAY), p["z_d50"]
            x = m.at(DAY, f.memo(("sma", n), lambda: I.sma(f.c, n)), i)
            if x is None or (c - x) * s <= 0:
                return False
        if p.get("z_vwap"):
            n, v, q = p["z_vwap"] * 288, self.csum("v"), self.csum("pv")
            if i < n or v[i + 1] <= v[i + 1 - n] or (c - (q[i + 1] - q[i + 1 - n]) / (v[i + 1] - v[i + 1 - n])) * s <= 0:
                return False
        if p.get("z_close"):
            f, j, n = m.frame(DAY), m.maps[DAY][i], p["z_close"]
            if j < n or (c - (max if s > 0 else min)(f.c[j - n + 1:j + 1])) * s <= 0:
                return False
        if p.get("z_ut"):
            f = m.frame(H1)
            if m.at(H1, f.memo(("sig", "ut3"), lambda: I.ut_bot(f.h, f.l, f.c, 10, 3.0)), i) != s:
                return False
        return True

    def entry(self, i):
        p, m, b = self.p, self.m, self.m.b
        if self.leg == "add":  # joins the first leg's trade once it is far enough ahead, once per trade
            x = self.main
            if getattr(x, "_seen", None) != i or getattr(self, "_done", None) == x._i0:
                return None
            s, c = x._side, b.c[i]
            if (c - b.o[x._i0]) * s < p["z_add"][0] * x._risk or MTFQuick.exit(self, i, {"side": s, "i0": x._i0}):
                return None
            self._done = x._i0
            return {"side": s, "stop": c - s * x._risk, "target": None, "size_mult": p["z_add"][1]}
        if self.leg == "part" and getattr(self.main, "_seen", -9) >= i - 1:
            return None  # the half with the target opens only together with the other half
        g = MTFQuick.entry(self, i)
        if g is None:
            return None
        s, c = g["side"], b.c[i]
        if not self.ok(i, s, c):
            return None
        d = abs(c - g["stop"])
        if p.get("z_line"):
            f = m.frame(p["z_line"])
            x = m.at(p["z_line"], f.memo(("line", p["st_n"], p["st_mult"]), lambda: st_line(f.h, f.l, f.c, p["st_n"], p["st_mult"])), i)
            if x is None:
                return None
            d = max((c - x) * s, 0.5 * d)
        if p.get("z_swing"):
            n = p["z_swing"]
            x = min(b.l[max(0, i - n + 1):i + 1]) if s > 0 else max(b.h[max(0, i - n + 1):i + 1])
            d = max((c - x) * s * 1.001, 0.5 * d)
        if p.get("z_atr1h"):
            a = m.at(H1, self.atr_tf(H1), i)
            if not a:
                return None
            d = p["z_atr1h"] * a
        g["stop"], self._risk = c - s * d, d
        k = g.get("size_mult", 1.0) * p.get("z_size", 1.0)
        if p.get("z_samehalf") and self.same_way(i, s):
            k *= 0.5
        if p.get("z_votes"):
            f, j = m.frame(DAY), m.maps[DAY][i]
            k *= sum(j >= n and (c - (max(f.h[j - n + 1:j + 1]) if s > 0 else min(f.l[j - n + 1:j + 1]))) * s > 0 for n in (5, 10, 20, 40)) / 4
            if k <= 0:
                return None
        if p.get("z_adxsize"):
            a = m.at(H1, self.adx(), i)
            k *= min(1.0, max(0.25, (a or 0) / 40.0))
        if self.leg:
            k *= 0.5
            if self.leg == "part":
                g["target"] = c + s * p["z_part"] * d
        g["size_mult"] = k
        self._day = (b.t[i] + 300) // DAY
        self.desk[self.slot] = (b.t[i], s)
        return g

    def exit(self, i, pos):
        p, s = self.p, pos["side"]
        self._seen, self._side, self._i0 = i, s, pos["i0"]
        self.desk[self.slot] = (self.m.b.t[i], s)
        if p.get("z_xboth"):
            v = []
            for g in p["z_xboth"]:
                d = self.m.at(g, self.sig[g], i)
                v.append(d is not None and d != s)
            return all(v)
        return MTFQuick.exit(self, i, pos)


def rows(path, a=0, z=1 << 40):
    """Candles between two times, read line by line so a worker never holds all years in memory."""
    with gzip.open(path, "rt", newline="") as f:
        next(f)
        for line in f:
            t = int(line[:10])
            if a <= t < z:
                x = line.split(",")
                yield (t,) + tuple(float(v) for v in x[1:6])


def load(which, files, year):
    """Called once per worker and year, at the lowest priority so the computer stays usable."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)
    paths = [os.path.join(files, "%s-%s-USD.csv.gz" % (which, c)) for c in SETS[which]]
    t = 1 << 40
    for p in paths:
        with gzip.open(p, "rt", newline="") as f:
            last = collections.deque(f, 1)[0]
        t = min(t, int(last[:10]) + 300)
    _INFO[:] = [t - t % DAY - year * 365 * DAY, which, year]
    for s, p in zip(PA.SYMS, paths):
        m = _MK[s] = Market(list(rows(p, _INFO[0] - 485 * DAY, _INFO[0])), s, 300)
        m.where = {t: i for i, t in enumerate(m.b.t)}


def one(j):
    bn, k = j
    extra = dict(ALL[k])
    p = dict(BASES[bn], **extra)
    mk, desk, var = dict(_MK), {}, {}
    for s in PA.SYMS:
        x = New(_MK[s], **p)
        x.slot, x.desk = s, desk
        var[s] = [x]
        if "z_add" in p or "z_part" in p:
            y = New(_MK[s], **p)
            y.slot, y.desk, y.main, y.leg = s + "#2", {}, x, "add" if "z_add" in p else "part"
            if "z_part" in p:
                x.leg = "rest"
            mk[s + "#2"], var[s + "#2"] = _MK[s], [y]
    cfg = PA._cfg({"id": "x", "mode": "perp", "equity": 10000.0, "cadence": "fast"})
    cfg.dd_policy = False
    if _INFO[1] == "dev":
        cfg.contracts = dict(cfg.contracts, **{s + "#2": v for s, v in cfg.contracts.items()})
    else:
        cfg.contracts = {}
        cfg.costs["taker"] = cfg.costs["maker"] = 0.001
    r = P.run(mk, var, cfg, start_t=_INFO[0] - 365 * DAY, end_t=_INFO[0], close_at_end=True)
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
    which, files, out = sys.argv[1:4]
    names = ["base"] + [n.strip() for n in sys.argv[5].split(";")] if len(sys.argv) > 5 else list(ALL)
    bases = sys.argv[6].split(",") if len(sys.argv) > 6 else list(BASES)
    jobs = [(b, k) for b in bases for k in names if not (b == "st14" and k.startswith("size by how many"))]
    res, t0 = {"%s|%s" % j: [None] * 4 for j in jobs}, time.time()
    for year in range(4):
        with mp.Pool(int(sys.argv[4]) if len(sys.argv) > 4 else 4, initializer=load, initargs=(which, files, year)) as pool:
            for j, v in pool.imap_unordered(one, jobs):
                res["%s|%s" % j][year] = v
        print("%s year -%d done, %.0fs" % (which, year, time.time() - t0), file=sys.stderr, flush=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f)
    for bn in bases:
        b = res[bn + "|base"]
        print("== %s on %s" % (bn, which))
        for k in sorted((k for k in res if k.startswith(bn + "|")), key=lambda k: -yr(res[k])):
            v = res[k]
            print("%s %-62s %+6.1f%%/yr %s drop %2.0f%% %4d" % ("*" if yr(v) > yr(b) else " ", k, yr(v), " ".join("%+4.0f" % x["pct"] for x in v), max(x["dd"] for x in v), sum(x["n"] for x in v)))
