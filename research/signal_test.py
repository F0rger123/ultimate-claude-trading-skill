"""Owner's idea (2026-12-30): keep the winning strategies, but let other signals say when to sit out. Paper research only.

Same price sets, fees and separate years as chop_test.py, on the best five. Each signal is read once a day, only from what
was known the day before (get_signals.py stamps the outside ones). "High" = above its own middle of the past year.
  outside   fear and greed, stock-market fear (VIX), Nasdaq, dollar, stablecoin money, BTC funding (how crowded longs are),
            BTC price against its average cost (MVRV), active addresses, coins moving to exchanges.
            Each one tried both ways as a pause, and both ways as "longs only when high, shorts only when low".
  short     short pauses: 1, 2 or 3 days after 2 or 3 losses in a row, after a losing day, on a trading-volume drop, or while
            the three coins disagree.
Rule, written before any result: keep a signal only if the best five earn more a year AND have no larger worst drop on every
set, and it beats 95% of 40 copies of itself moved to random dates on every set.

    python research/signal_test.py HOURLY_DIR SIGNALS.json ROSTER.json OUT.json [workers]
"""
import json
import multiprocessing as mp
import os
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chop_test as C  # noqa: E402

T, DAY, SETS, FIVE, PA = C.T, 86400, C.SETS, C.FIVE, C.PA
OPEN = (True, True)  # (longs allowed, shorts allowed)


class Gate(C.Gate):
    def entry(self, i):
        e = self.inner.entry(i)
        return e if e and self.ok.get((self.inner.m.b.t[i] + self.inner.m.base) // DAY, OPEN)[0 if e["side"] == 1 else 1] else None


def gated(j):
    key, bk, w, y, ok = j
    base = PA._variants
    try:
        PA._variants = lambda ms, b, p: {s: [Gate(v[0], ok)] for s, v in base(ms, b, p).items()}
        return T.one((key, bk, w, y, 0, 0))[:4]
    finally:
        PA._variants = base


def filled(series, a, z):
    """One value a day from a to z: the newest one already usable, or nothing when it is over 7 days old."""
    s, out, last = {int(k): v for k, v in series.items()}, [], (None, -99)
    for d in range(a - 420, z + 1):
        if d in s:
            last = (s[d], d)
        out.append(last[0] if d - last[1] <= 7 else np.nan)
    return np.array(out, float)


def outside(sig, a, z):
    out = {}
    for k, v in sig.items():
        x = filled(v, a, z)
        n = {"fear_greed": 0, "vix": 0, "funding": 0, "mvrv": 0, "exchange_netflow": 0}.get(k, 30)
        if k == "exchange_netflow":
            x = np.array([np.nanmean(x[max(0, i - 6):i + 1]) if np.isfinite(x[i]) else np.nan for i in range(len(x))])
        if n:  # these only ever grow or drift: use the 30-day change
            x = np.concatenate([[np.nan] * n, x[n:] / x[:-n] - 1])
        name, high = {"fear_greed": "greed", "vix": "stock-market fear"}.get(k, k.replace("_", " ")) + (", 30-day change" if n else ""), {}
        for i in range(420, len(x)):
            past = x[i - 365:i]
            if np.isfinite(x[i]) and np.isfinite(past).sum() >= 90:
                high[a - 420 + i] = bool(x[i] > np.nanmedian(past))
        out["trade only when %s is high" % name] = {d: (h, h) for d, h in high.items()}
        out["trade only when %s is low" % name] = {d: (not h, not h) for d, h in high.items()}
        out["%s high = longs only, low = shorts only" % name] = {d: (h, not h) for d, h in high.items()}
        out["%s high = shorts only, low = longs only" % name] = {d: (not h, h) for d, h in high.items()}
    return out


def market(d, w):
    with open(os.path.join(d, w + ".pkl"), "rb") as f:
        raw = pickle.load(f)
    end, V, P = min(x[0] for x in raw.values()) // DAY, {}, {}
    for s, (_, b) in raw.items():
        for x in b:
            V.setdefault(s, {}).setdefault(x[0] // DAY, 0.0)
            V[s][x[0] // DAY] += x[5] * x[4]
            P.setdefault(s, {})[x[0] // DAY] = x[4]
    out = {"trade only when yesterday's volume was above its month": {}, "trade only when volume is rising (3 against 20 days)": {},
           "trade only when all three coins moved the same way (3 days)": {}, "trade only when all three coins moved the same way (7 days)": {},
           "trade only with all three coins' last 3 days": {}}
    n1, n2, n3, n4, n5 = out
    for x in range(end - 4 * 365, end + 1):
        try:
            v = [sum(V[s][x - k] / np.mean([V[s][x - q] for q in range(1, 31)]) for s in V) for k in range(1, 21)]
            m3, m7 = ([np.sign(P[s][x - 1] / P[s][x - 1 - n] - 1) for s in P] for n in (3, 7))
        except KeyError:
            continue
        out[n1][x], out[n2][x] = (v[0] > 3,) * 2, (np.mean(v[:3]) > np.mean(v),) * 2
        out[n3][x], out[n4][x] = (abs(sum(m3)) == 3,) * 2, (abs(sum(m7)) == 3,) * 2
        out[n5][x] = (sum(m3) == 3, sum(m3) == -3)
    return out, end


def losses(trades, end):
    """Short pauses from the account's own closed trades, as if it had taken every one of them."""
    tr, out = sorted((x[3], x[5]) for x in trades), {}
    for n in (2, 3):
        for hold in (1, 2, 3):
            shut, run = set(), 0
            for z, p in tr:
                run = 0 if p > 0 else run + 1
                if run >= n:
                    shut |= {z // DAY + k for k in range(1, hold + 1)}
                    run = 0
            out["pause %d day%s after %d losses in a row" % (hold, "s" * (hold > 1), n)] = {d: (d not in shut,) * 2 for d in range(end - 4 * 365, end + 1)}
    by = {}
    for z, p in tr:
        by[z // DAY] = by.get(z // DAY, 0) + p
    out["pause the day after a losing day"] = {d: (by.get(d - 1, 0) >= 0,) * 2 for d in range(end - 4 * 365, end + 1)}
    return out


def moved(ok, k, end):
    """The same signal, k days later (wrapping round): same pauses, wrong dates."""
    a, n = end - 4 * 365, 4 * 365 + 1
    return {a + i: ok.get(a + (i - k) % n, OPEN) for i in range(n)}


if __name__ == "__main__":
    d, sig, roster, out = sys.argv[1:5]
    T0, got, trades = time.time(), {}, {}
    sig, books = json.load(open(sig)), {b["id"]: b for b in json.load(open(roster, encoding="utf-8")) if b["id"] in FIVE}

    def five(k, w):
        return T.stats([np.mean([got[b, k][w][y] for b in FIVE], axis=0) for y in range(4)])
    with mp.Pool(int(sys.argv[5]) if len(sys.argv) > 5 else 12, initializer=T.init, initargs=(d,)) as p:
        def run(f, js, n):
            for r in p.imap_unordered(f, js, chunksize=n):
                got.setdefault(r[0], {}).setdefault(r[1], [None] * 4)[3 - r[2]] = r[3]
                if len(r) > 4 and r[4]:
                    trades.setdefault((r[0][0], r[1]), []).extend(r[4])
        run(T.one, [((b, "base"), books[b], w, y, 0, 1) for w in SETS for y in range(4) for b in FIVE], 2)
        G, END = {}, {}
        for w in SETS:
            mk, END[w] = market(d, w)
            mk.update(outside(sig, END[w] - 4 * 365, END[w]))
            for b in FIVE:
                G[b, w] = dict(mk, **losses(trades[b, w], END[w]))
        names, base = list(G[FIVE[0], "dev"]), {w: five("base", w) for w in SETS}
        print("%d signals, start %.0fs" % (len(names), time.time() - T0), file=sys.stderr, flush=True)
        run(gated, [((b, g), books[b], w, y, G[b, w][g]) for w in SETS for y in range(4) for g in names for b in FIVE], 10)
        res = {"base": base, "signals": {g: {"r": {w: five(g, w) for w in SETS}} for g in names}}

        def good(g):
            r = res["signals"][g]["r"]
            return all(r[w][0] > base[w][0] and r[w][1] <= base[w][1] for w in SETS)
        first = [g for g in names if good(g)]
        rng, js = np.random.default_rng(5), []
        for g in first:
            for k in rng.integers(60, 1400, 40):
                js += [((b, "%s @%d" % (g, k)), books[b], w, y, moved(G[b, w][g], int(k), END[w])) for w in SETS for y in range(4) for b in FIVE]
            res["signals"][g]["shifts"] = sorted({q[0][1] for q in js if q[0][1].startswith(g + " @")})
        js.sort(key=lambda j: (j[2], j[3]))
        run(gated, js, 20)
    for g in first:
        x = res["signals"][g]
        x["beats_wrong_dates"] = {w: round(float(np.mean([x["r"][w][0] > five(k, w)[0] for k in x["shifts"]])), 2) for w in SETS}
        x["keep"] = all(v >= .95 for v in x["beats_wrong_dates"].values())
        x.pop("shifts")
    print("best five as it is", base)
    for g in sorted(names, key=lambda g: -min(res["signals"][g]["r"][w][0] - base[w][0] for w in SETS)):
        x = res["signals"][g]
        print("%-5s %-68s %s %s" % ("KEEP" if x.get("keep") else "first" if g in first else "", g, "  ".join("%+5.1f/%2.0f" % x["r"][w] for w in SETS), x.get("beats_wrong_dates", "")))
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    print("%d signals, %d passed the first check, %.0fs" % (len(names), len(first), time.time() - T0))
