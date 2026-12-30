"""Why the desk bleeds in sideways weeks, and whether anything fixes it (2026-12-30). Paper research only.

Same price sets, fees and separate years as proof_test.py.
Rules, written before any result:
  gates    Stop new trades while a gate says "choppy". Keep a gate only if the best five earn more a year AND have no larger
           worst drop on every set, and beat 95% of 40 random gates (weekly blocks, same share of open days) on every set.
  chop     Seven strategies built for sideways markets and eight market-neutral coin pickers. Keep one only if it makes money
           on every set after fees and giving it 30% of the money raises return per worst drop of the best five on every set.
  normal   How often the best five were down as much over 14 days as they are now, and what came next.

    python research/chop_test.py HOURLY_DIR ROSTER.json OUT.json [workers]
"""
import json
import multiprocessing as mp
import os
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import proof_test as T  # noqa: E402
from tradedesk import paper as PA, portfolio as P  # noqa: E402

NOW14 = -.052  # the best five account, 14 days to 2026-12-30
DAY, H, SETS, FIVE = T.DAY, T.H, T.SETS, T.FIVE


def rule(tf, long, short, xl, xs, stop, hold):
    return {"cls": "rules", "params": {"rules": {"tf": tf, "long": long, "short": short, "exit_long": xl, "exit_short": xs, "stop_atr": stop, "max_hold_bars": hold}}}


CHOP = {
    "4h Bollinger fade": rule("4h", ["close < bb_lower(20,2)"], ["close > bb_upper(20,2)"], ["close > sma(20)"], ["close < sma(20)"], 3, 30),
    "4h Bollinger fade, weak trend only": rule("4h", ["close < bb_lower(20,2)", "adx(14) < 20"], ["close > bb_upper(20,2)", "adx(14) < 20"], ["close > sma(20)"], ["close < sma(20)"], 3, 30),
    "1h Bollinger 2.5 fade, weak trend only": rule("1h", ["close < bb_lower(20,2.5)", "adx(14) < 20"], ["close > bb_upper(20,2.5)", "adx(14) < 20"], ["close > sma(20)"], ["close < sma(20)"], 3, 48),
    "1h RSI2 dip with the 4h trend": rule("1h", ["rsi(2) < 5", "close > ema(200)@4h"], ["rsi(2) > 95", "close < ema(200)@4h"], ["rsi(2) > 60"], ["rsi(2) < 40"], 3, 48),
    "4h RSI turn": rule("4h", ["rsi(14) crosses_above 30"], ["rsi(14) crosses_below 70"], ["rsi(14) > 50"], ["rsi(14) < 50"], 3, 42),
    "4h failed breakout": rule("4h", ["low < lowest(30)[1]", "close > lowest(30)[1]"], ["high > highest(30)[1]", "close < highest(30)[1]"], ["close > sma(20)"], ["close < sma(20)"], 2, 30),
    "1d Bollinger fade": rule("1d", ["close < bb_lower(20,2)"], ["close > bb_upper(20,2)"], ["close > sma(20)"], ["close < sma(20)"], 2, 20)}
GATES = ("straight move, 14 days", "straight move, 30 days", "volatility rising", "volatility falling", "volatility above its year's middle",
         "moved 10% in 30 days", "away from the 20-day average", "account up over its last 30 days", "account's last 10 trades up")


def daily(d, w):
    with open(os.path.join(d, w + ".pkl"), "rb") as f:
        raw = pickle.load(f)
    t = min(x[0] for x in raw.values())
    end, C = t - t % DAY, {}
    for s, (_, b) in raw.items():
        for x in b:
            if x[0] < end:
                C.setdefault(x[0] // DAY, {})[s] = x[4]
    ds = sorted(k for k, v in C.items() if len(v) == 3)
    return end // DAY, np.array(ds), np.array([[C[k][s] for s in raw] for k in ds])


def market_gates(d, w):
    _, ds, C = daily(d, w)
    r = np.vstack([[0, 0, 0], np.diff(np.log(C), axis=0)]).mean(axis=1)
    ix = np.cumsum(r)

    def back(f, n):
        return np.array([f(i) if i >= n else np.nan for i in range(len(ix))])
    vol = {n: back(lambda i, n=n: r[i - n + 1:i + 1].std(), n) for n in (10, 60, 30)}
    straight = {n: back(lambda i, n=n: abs(ix[i] - ix[i - n]) / np.abs(r[i - n + 1:i + 1]).sum(), n) for n in (14, 30)}
    med = np.array([np.nanmedian(vol[30][max(0, i - 365):i + 1]) if i > 60 else np.nan for i in range(len(ix))])
    v = {GATES[0]: straight[14] - .25, GATES[1]: straight[30] - .2, GATES[2]: vol[10] / vol[60] - 1, GATES[3]: 1 - vol[10] / vol[60], GATES[4]: vol[30] / med - 1,
         GATES[5]: back(lambda i: abs(ix[i] - ix[i - 30]), 30) - .1, GATES[6]: back(lambda i: abs(ix[i] - ix[i - 19:i + 1].mean()), 20) / vol[30] - 2}
    return {k: {int(a) + 1: bool(np.isnan(x) or x > 0) for a, x in zip(ds, y)} for k, y in v.items()}  # used from the next day on


def own_gates(trades, last):
    """The account's own results if it had taken every trade: only trades closed before the day count."""
    out, tr = {GATES[7]: {}, GATES[8]: {}}, sorted((x[3], x[5]) for x in trades)
    for day in range(last - 4 * 365, last + 1):
        t = day * DAY
        m = [p for z, p in tr if t - 30 * DAY <= z < t]
        q = [p for z, p in tr if z < t][-10:]
        out[GATES[7]][day], out[GATES[8]][day] = not m or sum(m) > 0, len(q) < 10 or sum(q) > 0
    return out


class Gate:
    def __init__(self, inner, ok):
        self.inner, self.ok, self.max_bars = inner, ok, inner.max_bars

    def entry(self, i):
        e = self.inner.entry(i)
        return e if e and self.ok.get((self.inner.m.b.t[i] + self.inner.m.base) // DAY, True) else None

    def __getattr__(self, k):
        return getattr(self.inner, k)


def gated(j):
    key, bk, w, y, ok = j
    base = PA._variants
    try:
        PA._variants = lambda ms, b, p: {s: [Gate(v[0], ok)] for s, v in base(ms, b, p).items()}
        return T.one((key, bk, w, y, 0, 0))[:4]
    finally:
        PA._variants = base


def neutral(d, w):
    """Each day hold the strongest coin and short the weakest (or the reverse), half the account each."""
    last, ds, C = daily(d, w)
    fee, r, out = (.0006 if w == "dev" else .001) + .0002, C[1:] / C[:-1] - 1, {}
    for n in (7, 14, 30, 90):
        for rev in (0, 1):
            W = np.zeros_like(C)
            for i in range(n, len(C)):
                if (ds[i] % 7) != 0 and i > n:
                    W[i] = W[i - 1]  # change once a week
                    continue
                o = np.argsort(C[i] / C[i - n])
                W[i, o[-1]], W[i, o[0]] = (.5, -.5) if not rev else (-.5, .5)
            x = (W[:-1] * r).sum(axis=1) - np.abs(np.diff(np.vstack([[0, 0, 0], W]), axis=0))[:-1].sum(axis=1) * fee
            x = x[(ds[1:] >= last - 4 * 365) & (ds[1:] < last)]
            out["%s of the last %d days, short the other end" % ("buy the weakest" if rev else "buy the strongest", n)] = [x[k * 365:(k + 1) * 365] for k in range(4)]
    return out


if __name__ == "__main__":
    d, roster, out = sys.argv[1:4]
    T0, books = time.time(), {b["id"]: b for b in json.load(open(roster, encoding="utf-8")) if b["id"] in FIVE}
    chop = {k: dict(v, id=k, mode="perp", equity=10000.0, cadence="slow") for k, v in CHOP.items()}
    got, trades = {}, {}

    def five(k, w):
        return [np.mean([got[b, k][w][y] for b in FIVE], axis=0) for y in range(4)]
    with mp.Pool(int(sys.argv[4]) if len(sys.argv) > 4 else 12, initializer=T.init, initargs=(d,)) as p:
        def run(f, js, n=10):
            for r in p.imap_unordered(f, js, chunksize=n):
                got.setdefault(r[0], {}).setdefault(r[1], [None] * 4)[3 - r[2]] = r[3]
                if len(r) > 4 and r[4]:
                    trades.setdefault((r[0], r[1]), []).extend(r[4])
        run(T.one, [((b, "base"), books[b], w, y, 0, 1) for w in SETS for y in range(4) for b in FIVE] + [((k, "chop"), v, w, y, 0, 1) for w in SETS for y in range(4) for k, v in chop.items()], 4)
        G, LAST = {}, {w: daily(d, w)[0] for w in SETS}
        for w in SETS:
            mk, last = market_gates(d, w), LAST[w]
            for b in FIVE:
                G[b, w] = dict(mk, **own_gates(trades[(b, "base"), w], last))
        print("replays start %.0fs" % (time.time() - T0), file=sys.stderr, flush=True)
        run(gated, [((b, g), books[b], w, y, G[b, w][g]) for w in SETS for y in range(4) for g in GATES for b in FIVE])
        base = {w: T.stats(five("base", w)) for w in SETS}
        res = {"base": base, "gates": {}, "chop": {}}
        print("best five", base)
        for g in GATES:
            r = {w: T.stats(five(g, w)) for w in SETS}
            share = {w: round(float(np.mean([np.mean([v for k, v in G[b, w][g].items() if k >= LAST[w] - 4 * 365]) for b in FIVE])), 2) for w in SETS}
            ok = all(r[w][0] > base[w][0] and r[w][1] <= base[w][1] for w in SETS)
            res["gates"][g] = {"r": r, "open_share": share, "passes_first": ok}
            print("  %-36s %s" % (g, "FIRST PASS" if ok else ""), r, "open", list(share.values()))
        for g in [g for g in GATES if res["gates"][g]["passes_first"]]:
            rng, js = np.random.default_rng(3), []
            for w in SETS:
                last, sh = LAST[w], res["gates"][g]["open_share"][w]
                for s in range(40):
                    wk = rng.random(400) < sh
                    ok = {k: bool(wk[(k - last) // 7]) for k in range(last - 1500, last + 1)}
                    js += [((b, "%s rnd%d" % (g, s)), books[b], w, y, ok) for y in range(4) for b in FIVE]
            js.sort(key=lambda j: (j[2], j[3]))
            run(gated, js, 20)
            b95 = {w: round(float(np.mean([res["gates"][g]["r"][w][0] > T.stats(five("%s rnd%d" % (g, s), w))[0] for s in range(40)])), 2) for w in SETS}
            res["gates"][g]["beats_random"] = b95
            print("  ", g, "beats random gates", b95)
    N = {w: neutral(d, w) for w in SETS}
    for k in list(chop) + list(N["dev"]):
        r, mix, cor = {}, {}, {}
        for w in SETS:
            v = got[k, "chop"][w] if k in chop else N[w][k]
            f = five("base", w)
            r[w], mix[w] = T.stats(v), T.stats([.7 * a + .3 * b for a, b in zip(f, v)])
            cor[w] = round(float(np.corrcoef(np.concatenate(f), np.concatenate(v))[0, 1]), 2)
        ok = all(r[w][0] > 0 and mix[w][0] / mix[w][1] > base[w][0] / base[w][1] for w in SETS)
        res["chop"][k] = {"alone": r, "mix70_30": mix, "moves_with_five": cor, "keep": ok}
        print("  %-58s %-4s" % (k, "KEEP" if ok else ""), "alone", list(r.values()), "mix", list(mix.values()), "cor", list(cor.values()))
    # ---- is the present slump normal? (days, share of accounts' 14-day results at or below it, spells, what came next)
    res["normal"] = {}
    for w in SETS:
        e = np.concatenate([[1], np.cumprod(1 + np.concatenate(five("base", w)))])
        r14 = e[14:] / e[:-14] - 1
        bad = [i + 14 for i in range(len(r14)) if r14[i] <= NOW14]
        nxt = [e[i + 60] / e[i] - 1 for i in bad if i + 60 < len(e)]
        spells = sum(1 for n, i in enumerate(bad) if n == 0 or i - bad[n - 1] > 14)
        hi, under, longest = e[0], 0, 0
        for x in e:
            hi, under = max(hi, x), 0 if x >= hi else under + 1
            longest = max(longest, under)
        res["normal"][w] = {"worst_14d": round(100 * float(r14.min()), 1), "pct_of_days": round(100 * len(bad) / len(r14), 1), "spells": spells,
                            "next_60d_middle": round(100 * float(np.median(nxt)), 1) if nxt else None, "longest_wait_days": longest}
        print(w, res["normal"][w])
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    print("%.0fs" % (time.time() - T0))
