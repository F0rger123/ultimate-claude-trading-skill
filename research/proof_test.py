"""Three checks on the owner's best five accounts (2026-12-27). Paper research only; no account is changed.

Price sets of fresh_test.py, four separate years each: dev, old, other. Fees 0.06% a side on dev, 0.10% on the others.
Rules, written before any result:
  cost   Skip a trade when its stop distance is less than K round-trip costs (K = 10, 15, 20, 30). Keep K only if the five
         together earn more a year on every set AND the skipping beats 95% of 10,000 random skips of the same size there.
  flips  Move the same trades (coin, side, length, risk) to random dates 10,000 times. The five pass if they beat 95% of
         the random runs on every set AND all but 1 in 620 over all sets (0.05 / 31, because they were picked from 31).
  nudge  Change every number in the rules at once by a random -25% to +25%, 60 times, for each account. The five are
         sturdy if on every set 90% of the versions make money and the middle one keeps 2/3 of the original return.
         Each number is also moved alone by 25% to find the touchy ones.

    python research/proof_test.py HOURLY_DIR ROSTER.json OUT.json [workers]
HOURLY_DIR holds dev.pkl, old.pkl, other.pkl: {coin slot: (end, [hourly bars])}, made from the 5-minute files.
"""
import json
import multiprocessing as mp
import os
import pickle
import random
import re
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from tradedesk import library as LB, paper as PA, portfolio as P  # noqa: E402
from tradedesk.market import Market  # noqa: E402

DAY, H, SETS, N = 86400, 3600, ("dev", "old", "other"), 10000
FIVE = ("pb_4h_volume_confirmed_donchian", "pb_imp_quiet_break_v2_weekdays", "pb_4h_atr_trailing_trend", "pb_4h_atr_trail_wkday",
        "pb_4h_atr_trail_slow")
KS = (10, 15, 20, 30)
RT = {"dev": 2 * .0006 + .0006, "old": 2 * .001 + .0006, "other": 2 * .001 + .0006}  # both fees plus slippage in and at the stop
_D, _M = [None], {}


class Don(LB.FourHourVolumeDonchian):
    """The account's rules with the fixed numbers opened up."""
    def setup(self):
        p = self.p
        self.e50, self.e200, self.va = self.ema(p.get("fast", 50)), self.ema(p.get("slow", 200)), self.vsma(p.get("vol_n", 20))

    def hold_s(self):
        return self.p.get("hold_d", 21) * DAY

    def ex(self, i, j, side, j0):
        n = self.p.get("exit_n", 10)
        ll, hh = LB._ll(self.f.l, j, n), LB._hh(self.f.h, j, n)
        return False if ll is None else self.f.c[j] < ll if side == 1 else self.f.c[j] > hh


class Atr(LB.FourHourATRTrail):
    def setup(self):
        self.e100 = self.ema(self.p.get("ema", 100))

    def hold_s(self):
        return self.p.get("hold_d", 30) * DAY


NUMS = {"lib_4h_volume_donchian": {"breakout_lookback": 30, "volume_ratio": 1.5, "stop_atr": 2.8, "fast": 50, "slow": 200, "vol_n": 20, "hold_d": 21, "exit_n": 10},
        "lib_4h_atr_trail": {"new_close_lookback": 10, "stop_atr": 3.0, "ema": 100, "hold_d": 30},
        "rules": {"range": 48, "quiet": .015, "ema": 200, "exit_ema": 30, "stop_atr": 3.5, "max_hold_bars": 240, "adx_min": 22}}
WHOLE = {"breakout_lookback", "fast", "slow", "vol_n", "exit_n", "new_close_lookback", "ema", "range", "exit_ema", "max_hold_bars"}


def nudged(bk, f):
    """f: {number: factor}"""
    p, v = dict(bk.get("params") or {}), {}
    for k, d in NUMS[bk["cls"]].items():
        x = p.get(k, d) * f.get(k, 1)
        v[k] = max(2, int(round(x))) if k in WHOLE else x
    if bk["cls"] == "rules":
        def sub(c):
            c = c.replace("(48)", "(%d)" % v["range"]).replace("< 0.015", "< %.5f" % v["quiet"])
            return re.sub(r"ema\(30\)", "ema(%d)" % v["exit_ema"], c.replace("ema(200)", "ema(%d)" % v["ema"]))
        r = {k: [sub(c) for c in x] if isinstance(x, list) else x for k, x in p["rules"].items()}
        p.update(adx_min=v["adx_min"], rules=dict(r, stop_atr=v["stop_atr"], max_hold_bars=v["max_hold_bars"]))
    else:
        p.update(v)
    return dict(bk, params=p, open_cls=1)


def init(d):
    _D[0] = d


def markets(w, y):
    if (w, y) not in _M:
        _M.clear()
        with open(os.path.join(_D[0], w + ".pkl"), "rb") as f:
            raw = pickle.load(f)
        t = min(x[0] for x in raw.values())
        end = t - t % DAY - y * 365 * DAY
        _M[w, y] = end, {s: Market([b for b in x[1] if end - 485 * DAY <= b[0] < end], s, H) for s, x in raw.items()}
    return _M[w, y]


class Costly:
    def __init__(self, inner, least):
        self.inner, self.least, self.max_bars = inner, least, inner.max_bars

    def entry(self, i):
        e, c = self.inner.entry(i), self.inner.m.b.c[i]
        return None if e and abs(c - e["stop"]) / c < self.least else e

    def __getattr__(self, k):
        return getattr(self.inner, k)


def one(j):
    key, bk, w, y, k, full = j
    end, ms = markets(w, y)
    cls = {"lib_4h_volume_donchian": Don, "lib_4h_atr_trail": Atr}.get(bk["cls"]) if bk.get("open_cls") else None
    bk = dict(bk, cls=cls or PA.REGISTRY[bk["cls"]], equity=10000.0)
    cfg = PA._cfg(bk)
    cfg.dd_policy = False
    if w != "dev":
        cfg.contracts = {}
        cfg.costs["taker"] = cfg.costs["maker"] = 0.001
    v = PA._variants(ms, bk, dict(bk.get("params") or {}))
    if k:
        v = {s: [Costly(x[0], k * RT[w])] for s, x in v.items()}
    r = P.run(ms, v, cfg, start_t=end - 365 * DAY, end_t=end, close_at_end=True)
    t0, e = end - 365 * DAY, np.full(366, np.nan)
    e[0] = 10000.0
    for t, x in r["curve"]:
        e[min(365, max(0, int((t - t0) // DAY) + 1))] = x
    for i in range(1, 366):
        if np.isnan(e[i]):
            e[i] = e[i - 1]
    tr = []
    if full:
        eq = dict(r["curve"])
        for x in r["trades"]:
            q = eq.get(x["t0"] - H, 10000.0)
            tr.append((x["sym"], x["side"], x["t0"], x["t1"], x["qty"] * x["entry"] / q, x["pnl"] / q, abs(x["entry"] - x["stop"]) / x["entry"],
                       x["fees"] / q, x["gross"] / q))
    return key, w, y, e[1:] / e[:-1] - 1, tr


def stats(years):
    e = np.concatenate([[1], np.cumprod(1 + np.concatenate(years))])
    return round(float(100 * (e[-1] ** .25 - 1)), 1), round(float(100 * (1 - e / np.maximum.accumulate(e)).max()), 1)


def pct(logsum):
    return 100 * (np.exp(logsum / 4) - 1)


def flips(d, w, trades, seed):
    """10,000 yearly returns with each account's trades moved, all by the same random distance, around the four years."""
    with open(os.path.join(d, w + ".pkl"), "rb") as f:
        raw = pickle.load(f)
    t = min(x[0] for x in raw.values())
    end = t - t % DAY
    t0, n = end - 4 * 365 * DAY, 4 * 365 * 24
    rng = np.random.default_rng(seed)
    off = rng.integers(7 * 24, n - 7 * 24, N)
    lp, vol = {}, {}
    for s, (_, bars) in raw.items():
        o = np.full(n + 1, np.nan)
        for b in bars:
            i = (b[0] - t0) // H
            if 0 <= i <= n:
                o[i] = b[1]
        for i in range(n + 1):
            if np.isnan(o[i]):
                o[i] = o[i - 1] if i else bars[0][1]
        r = np.diff(np.log(o))
        lp[s] = np.concatenate([[0], np.cumsum(np.concatenate([r, r]))])  # the four years joined end to start
        c = np.concatenate([[0], np.cumsum(np.concatenate([r, r]) ** 2)])
        k = np.arange(2 * n) + 0
        a = np.maximum(k - 168, 0)
        vol[s] = np.sqrt((c[k] - c[a]) / np.maximum(k - a, 24)) + 1e-5
    fee = 2 * (.0006 if w == "dev" else .001) + 2 * .0002
    tot, same = np.zeros(N), 0.0
    for s, side, a, b, lev, pnl, _, _, _ in trades:
        i, h = (a - t0) // H, max(1, (b - a) // H)
        k = (i + off) % n
        k = np.where(k < 168, k + n, k)
        k = np.where(k + h > 2 * n, k - n, k)
        L = np.minimum(1.5, lev * vol[s][i + n if i < 168 else i] / vol[s][k])
        x = side * L * (np.exp(lp[s][k + h] - lp[s][k]) - 1) - L * fee - side * L * PA.FUNDING * h
        tot += np.log1p(np.maximum(x, -.95))
        same += np.log1p(max(-.95, side * lev * (np.exp(lp[s][i + h] - lp[s][i]) - 1) - lev * fee - side * lev * PA.FUNDING * h))
    return tot, same


def flip_job(j):
    d, w, b, trades = j
    return (w, b) + flips(d, w, trades, 1 if w == "old" else 2)  # dev and other share the same calendar, so the same moves


if __name__ == "__main__":
    d, roster, out = sys.argv[1:4]
    T0 = time.time()
    books = {b["id"]: b for b in json.load(open(roster, encoding="utf-8")) if b["id"] in FIVE}
    rnd, var = random.Random(27), {}
    for b in FIVE:
        ks = list(NUMS[books[b]["cls"]])
        for i in range(60):
            var[b, "all#%d" % i] = nudged(books[b], {k: rnd.uniform(.75, 1.25) for k in ks})
        for k in ks:
            for f in (.75, 1.25):
                var[b, "%s x%.2f" % (k, f)] = nudged(books[b], {k: f})
        var[b, "opened, unchanged"] = nudged(books[b], {})
    jobs = []
    for w in SETS:
        for y in range(4):
            jobs += [((b, "base"), books[b], w, y, 0, 1) for b in FIVE]
            jobs += [((b, "cost %d" % k), books[b], w, y, k, 0) for b in FIVE for k in KS]
            jobs += [(kk, v, w, y, 0, 0) for kk, v in var.items()]
    got, trades = {}, {}
    with mp.Pool(int(sys.argv[4]) if len(sys.argv) > 4 else 10, initializer=init, initargs=(d,)) as p:
        for key, w, y, v, tr in p.imap_unordered(one, jobs, chunksize=30):
            got.setdefault(key, {}).setdefault(w, [None] * 4)[3 - y] = v
            if tr:
                trades.setdefault((key[0], w), []).extend(tr)
        print("replays done, %.0fs" % (time.time() - T0), file=sys.stderr, flush=True)
        fl = {(w, b): (a, s) for w, b, a, s in p.imap_unordered(flip_job, [(d, w, b, trades[b, w]) for b in FIVE for w in SETS])}
    res = {}

    def five(name):
        return {w: [np.mean([got[b, name][w][y] for b in FIVE], axis=0) for y in range(4)] for w in SETS}
    base = {w: stats(five("base")[w]) for w in SETS}
    res["base"] = {"five": base, **{b: {w: stats(got[b, "base"][w]) for w in SETS} for b in FIVE}}
    print("BASE five", base)
    for b in FIVE:
        assert all(np.allclose(got[b, "base"][w], got[b, "opened, unchanged"][w]) for w in SETS), b
    # ---- cost filter
    res["cost"], rng = {}, np.random.default_rng(5)
    for w in SETS:
        res["cost"]["share " + w] = {b: [len(trades[b, w]), round(100 * sum(x[7] for x in trades[b, w]) / max(1e-9, sum(x[8] for x in trades[b, w])), 1),
                                         round(float(np.median([x[6] / RT[w] for x in trades[b, w]])), 1)] for b in FIVE}
        print("trades, fees as % of profit before fees, middle stop / cost:", w, list(res["cost"]["share " + w].values()))
    for k in KS:
        r = res["cost"][k] = {}
        for w in SETS:
            act, rand, cut, n = 0, np.zeros(N), 0, 0
            for b in FIVE:
                g = np.log1p([x[5] for x in trades[b, w]])
                bad = np.array([x[6] / RT[w] < k for x in trades[b, w]])
                m = int(bad.sum())
                act += -g[bad].sum() / 5
                if m:
                    rand += np.array([-g[rng.choice(len(g), m, replace=False)].sum() for _ in range(N // 5)] * 5) / 5
                cut, n = cut + m, n + len(g)
            r[w] = {"five": stats(five("cost %d" % k)[w]), "skipped_pct": round(100 * cut / n, 1), "beats_random_pct": round(float(100 * (act > rand).mean()), 1)}
        ok = all(r[w]["five"][0] > base[w][0] and r[w]["beats_random_pct"] >= 95 for w in SETS)
        r["keep"] = ok
        print("cost K=%d %s" % (k, "KEEP" if ok else ""), {w: tuple(r[w].values()) for w in SETS})
    # ---- flips
    res["flips"] = {}
    for b in ("five",) + FIVE:
        r, allr, alla = res["flips"].setdefault(b, {}), 0, 0
        for w in SETS:
            ids = FIVE if b == "five" else (b,)
            a = np.mean([np.log1p([x[5] for x in trades[i, w]]).sum() for i in ids])
            R = np.mean([fl[w, i][0] for i in ids], axis=0)
            r[w] = {"real": round(float(pct(a)), 1), "same_yardstick": round(float(pct(np.mean([fl[w, i][1] for i in ids]))), 1), "random_middle": round(float(pct(np.median(R))), 1),
                    "random_top5pct": round(float(pct(np.quantile(R, .95))), 1), "beaten_by": int((R >= a).sum())}
            allr, alla = allr + R, alla + a
        r["all_sets_beaten_by"] = int((allr >= alla).sum())
        r["pass"] = bool(all(r[w]["beaten_by"] <= .05 * N for w in SETS) and r["all_sets_beaten_by"] <= N / 620)
        print("flips", b, "PASS" if r["pass"] else "fail", r)
    # ---- nudges
    res["nudge"] = {}
    for b in ("five",) + FIVE:
        r = res["nudge"][b] = {}
        for w in SETS:
            v = [stats(five("all#%d" % i)[w] if b == "five" else got[b, "all#%d" % i][w]) for i in range(60)]
            o = res["base"][b][w][0]
            x = np.array([a for a, _ in v])
            r[w] = {"original": o, "middle": round(float(np.median(x)), 1), "worst": float(x.min()), "best": float(x.max()), "money_pct": round(float(100 * (x > 0).mean())),
                    "original_beats_pct": round(float(100 * (o > x).mean())), "middle_drop": round(float(np.median([q for _, q in v])), 1)}
        r["sturdy"] = bool(all(r[w]["money_pct"] >= 90 and r[w]["middle"] >= 2 / 3 * r[w]["original"] for w in SETS))
        print("nudge", b, "STURDY" if r["sturdy"] else "no", {w: tuple(r[w].values()) for w in SETS})
    res["one_number"] = {b: {n: {w: stats(got[b, n][w])[0] for w in SETS} for (q, n) in var if q == b and " x" in n} for b in FIVE}
    for b in FIVE:
        print(b, res["base"][b])
        for n, r in res["one_number"][b].items():
            print("   %-26s" % n, r)
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    print("%.0fs" % (time.time() - T0))
