"""A reel's five breakout strategies on our coins, and its rule for combining strategies. Paper research only.

Reel (italian_founder, Dec 2026): keep a strategy only if net profit / worst drop of the whole mix is higher with it.
Its strategies trade gold, dollar-yen and the S&P 500; here four of them run on coins. The fifth (4H failed-break
retest) is left out: the reel's rules are too vague to code, and its author dropped it.

`rules`: the four strategies, with the reel's stops and with stops 4x wider (chosen beforehand; coins move more).
One third of the account per coin, no leverage, 0.06% a side on dev and 0.10% on the other sets.
`curves`: daily returns of every perp account on the desk, 4 separate years per set (sets of fresh_test.py).
`stack`: build the mix by the reel's rule on dev only, then grade it unchanged on the other sets.

    python research/stack_test.py rules  DATA_DIR FRESH_DIR
    python research/stack_test.py curves DATA_DIR FRESH_DIR ROSTER.json OUT.json [workers]
    python research/stack_test.py stack  OUT.json
"""
import datetime as dt
import json
import multiprocessing as mp
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fresh_test as F  # noqa: E402
from tradedesk import data as D  # noqa: E402
REGISTRY = F.PA.REGISTRY

DAY, SETS = 86400, ("dev", "old", "other")
NAMES = {"dev": ("BTC", "ETH", "SOL"), **F.FILES}


# ---------- the reel's strategies ----------
def bucharest(t):
    y = dt.datetime.fromtimestamp(t, dt.timezone.utc).year

    def last_sunday(m):
        d = dt.datetime(y, m, 31, 1, tzinfo=dt.timezone.utc)
        return (d - dt.timedelta(days=(d.weekday() + 1) % 7)).timestamp()
    return t + (10800 if last_sunday(3) <= t < last_sunday(10) else 7200)


def hourly(b):
    out = []
    for i, x in enumerate(b):
        h = x[0] - x[0] % 3600
        if out and out[-1][0] == h:
            o = out[-1]
            o[2], o[3], o[4], o[6] = max(o[2], x[2]), min(o[3], x[3]), x[4], i
        else:
            out.append([h, x[1], x[2], x[3], x[4], x[5], i])
    return out


def walk(b, i, side, e, stop, target=None, until=None, trail=None):
    """Follow 5-minute bars from i. If stop and target sit in one bar, the stop counts first."""
    best = e
    while i < len(b):
        _, o, h, l, c, _ = b[i]
        if until is not None and b[i][0] >= until:
            return i, o
        if (l <= stop) if side > 0 else (h >= stop):
            return i, (min(o, stop) if side > 0 else max(o, stop))
        if target is not None and ((h >= target) if side > 0 else (l <= target)):
            return i, target
        if trail:
            best = max(best, h) if side > 0 else min(best, l)
            if (best / e - 1) * side >= trail[0]:
                s = best * (1 - side * trail[1])
                stop = max(stop, s) if side > 0 else min(stop, s)
        i += 1
    return len(b) - 1, b[-1][4]


def candle(b, h, k):
    out, busy, atr = [], -1, None
    for j in range(1, len(h) - 1):
        x = h[j]
        tr = max(x[2], h[j - 1][4]) - min(x[3], h[j - 1][4])
        if atr and j > 200 and x[6] >= busy and x[2] - x[3] > 2.5 * atr:
            p = (x[4] - x[3]) / (x[2] - x[3])
            s = 1 if p >= .75 else -1 if p <= .25 else 0  # "closes strong": outer quarter of the candle
            if s:
                i = x[6] + 1
                e = b[i][1]
                busy, q = walk(b, i, s, e, e * (1 - s * .005 * k), e * (1 + s * .035 * k))
                out.append((b[i][0], s, e, q))
        atr = tr if atr is None else atr + (tr - atr) / 200
    return out


def channel(b, h, k):
    out, busy = [], -1
    for j in range(176, len(h) - 1):
        x = h[j]
        if x[6] < busy:
            continue
        hi, lo = max(y[2] for y in h[j - 175:j]), min(y[3] for y in h[j - 175:j])
        s = 1 if x[4] > hi else -1 if x[4] < lo else 0
        if s:
            i = x[6] + 1
            e = b[i][1]
            busy, q = walk(b, i, s, e, e * (1 - s * .005 * k), e * (1 + s * .01 * k), trail=(.005 * k, .001 * k))
            out.append((b[i][0], s, e, q))
    return out


def morning(b, start, end, leave):
    days, out = {}, []
    for i, x in enumerate(b):
        z = bucharest(x[0])
        days.setdefault(int(z // DAY), []).append((int(z % DAY) / 3600, i))
    for d in days.values():
        r = [i for z, i in d if start <= z < end]
        if len(r) < (end - start) * 10:
            continue
        hi, lo = max(b[i][2] for i in r), min(b[i][3] for i in r)
        for i in (i for z, i in d if end <= z < leave):
            up, dn = b[i][2] > hi, b[i][3] < lo
            if up and dn:
                break  # cannot tell which side came first
            if up or dn:
                s = 1 if up else -1
                e = max(b[i][1], hi) if up else min(b[i][1], lo)
                last = [j for z, j in d if z < leave][-1]
                _, q = walk(b, i + 1, s, e, lo if up else hi, until=b[last][0] + 300) if i < last else (i, b[i][4])
                out.append((b[i][0], s, e, q))
                break
    return out


REEL = {"1 ATR candle breakout": lambda b, h: candle(b, h, 1), "1 ... stops 4x": lambda b, h: candle(b, h, 4),
        "2 Daily range 00-06, out 21": lambda b, h: morning(b, 0, 6, 21),
        "3 Donchian 175 scalper": lambda b, h: channel(b, h, 1), "3 ... stops 4x": lambda b, h: channel(b, h, 4),
        "5 Range 03-06, out 18": lambda b, h: morning(b, 3, 6, 18)}


def reel(j):
    which, c, path = j
    b = D.load(path)
    end = b[-1][0] + 300
    end -= end % DAY
    b = [x for x in b if end - 4 * 365 * DAY - 20 * DAY <= x[0] < end]
    h, fee, out = hourly(b), 0.0006 if which == "dev" else 0.001, {}
    for k, f in REEL.items():
        out[k] = [(t, s * (q / e - 1), s * (q / e - 1) - 2 * fee) for t, s, e, q in f(b, h) if t >= end - 4 * 365 * DAY]
    return which, c, end, out


def rules(data, fresh):
    jobs = [("dev", s, D.cache_path(data, D.PERPS[s]["spot"], 300)) for s in NAMES["dev"]]
    jobs += [(w, c, os.path.join(fresh, "%s-%s-USD.csv.gz" % (w, c))) for w in F.FILES for c in F.FILES[w]]
    with mp.Pool(4) as p:
        got = p.map(reel, jobs, chunksize=1)
    for w in SETS:
        for k in REEL:
            tr = sorted((t, g, n, e) for a, _, e, o in got if a == w for t, g, n in o[k])
            yrs, eq, peak, dd = [1.0] * 4, 1.0, 1.0, 0.0
            for t, g, n, e in tr:
                yrs[min(3, int((e - t) // (365 * DAY)))] *= 1 + n / 3
                eq *= 1 + n / 3
                peak = max(peak, eq)
                dd = max(dd, 1 - eq / peak)
            print("%-5s %-28s %5d trades  before fees %+.3f%%  after %+.3f%% a trade  %+6.1f%%/yr %s drop %2.0f%%" % (
                w, k, len(tr), 100 * np.mean([x[1] for x in tr]), 100 * np.mean([x[2] for x in tr]), 100 * (eq ** .25 - 1),
                " ".join("%+4.0f" % (100 * y - 100) for y in yrs), 100 * dd))


# ---------- the desk's accounts ----------
def load(which, data, fresh, year, slow):
    F.load(which, data, fresh, year)
    if slow:
        for s, m in list(F.L._MK.items()):
            b = m.b
            h = hourly(list(zip(b.t, b.o, b.h, b.l, b.c, b.v)))
            v = {}
            for t, x in zip(b.t, b.v):
                v[t - t % 3600] = v.get(t - t % 3600, 0) + x
            F.L._MK[s] = F.L.Market([(x[0], x[1], x[2], x[3], x[4], v[x[0]]) for x in h], s, 3600)


def curve(j):
    bk, y = j
    end, which = F._END
    bk = dict(bk, cls=REGISTRY[bk["cls"]], equity=10000.0)
    cfg = F.PA._cfg(bk)
    cfg.dd_policy = False
    if which != "dev":
        cfg.contracts = {}
        cfg.costs["taker"] = cfg.costs["maker"] = 0.001
    r = F.P.run(F.L._MK, F.PA._variants(F.L._MK, bk, dict(bk.get("params") or {})), cfg, start_t=end - 365 * DAY, end_t=end, close_at_end=True)
    e = np.full(366, np.nan)
    e[0] = 10000.0
    for t, x in r["curve"]:
        e[min(365, max(0, int((t - end + 365 * DAY) // DAY) + 1))] = x
    for i in range(1, 366):
        if np.isnan(e[i]):
            e[i] = e[i - 1]
    return bk["id"], y, [round(float(x), 6) for x in e[1:] / e[:-1] - 1]


def curves(data, fresh, roster, out, workers=5):
    books = [b for b in json.load(open(roster, encoding="utf-8")) if b["mode"] == "perp" and b["cls"] in REGISTRY]
    res = {"names": {b["id"]: b["name"] for b in books}}
    for w in SETS:
        res[w] = {b["id"]: [None] * 4 for b in books}
        for y in range(4):
            for slow in (0, 1):
                js = [(b, y) for b in books if (b["cadence"] == "slow") == bool(slow)]
                with mp.Pool(workers, initializer=load, initargs=(w, data, fresh, y, slow)) as p:
                    for k, y_, v in p.imap_unordered(curve, js):
                        res[w][k][3 - y_] = v  # oldest year first
            print(w, y, "done", file=sys.stderr, flush=True)
            json.dump(res, open(out, "w", encoding="utf-8"))


# ---------- the reel's rule for combining ----------
def stack(path):
    res = json.load(open(path, encoding="utf-8"))
    ids = [k for k in res["dev"]]
    R = {w: {k: np.concatenate([np.array(v) for v in res[w][k]]) for k in ids} for w in SETS}
    vol = {k: R["dev"][k].std() for k in ids}  # equal risk, measured on dev only

    def mix(w, ks):
        return sum(R[w][k] / vol[k] for k in ks) / len(ks)

    def rf(x):
        c = np.concatenate([[0], np.cumsum(x)])
        return c[-1] / (np.maximum.accumulate(c) - c).max()

    def show(tag, ks):
        print("%-34s" % tag, "  ".join("%s %5.2f" % (w, rf(mix(w, ks))) for w in SETS))
    single = sorted(ids, key=lambda k: -rf(R["dev"][k]))
    print("net profit / worst drop, 4 years, fixed size:")
    for k in single:
        show(res["names"][k][-34:].encode("ascii", "replace").decode(), [k])
    keep = [single[0]]
    while True:
        k = max((k for k in ids if k not in keep), key=lambda k: rf(mix("dev", keep + [k])))
        if rf(mix("dev", keep + [k])) <= rf(mix("dev", keep)):
            break
        keep.append(k)
        show("+ " + res["names"][k][-32:].encode("ascii", "replace").decode(), keep)
    show("THE STACK (%d)" % len(keep), keep)
    show("ALL %d EQUAL" % len(ids), ids)
    good = [k for k in ids if rf(R["dev"][k]) > 0]
    print("average correlation, dev: all %.2f, stack %.2f" % tuple(
        (np.corrcoef([R["dev"][k] for k in g]).sum() - len(g)) / max(1, len(g) * (len(g) - 1)) for g in (good, keep)))
    rng = np.random.default_rng(7)
    for w in ("old", "other"):
        x = [rf(mix(w, list(rng.choice(good, len(keep), replace=False)))) for _ in range(2000)]
        print("%s: random mixes of the same size, median %.2f; the stack beats %.0f%% of them" % (w, np.median(x), 100 * np.mean(np.array(x) < rf(mix(w, keep)))))


if __name__ == "__main__":
    a = sys.argv[2:]
    {"rules": rules, "stack": stack}.get(sys.argv[1], lambda *q: curves(*q[:4], workers=int(q[4]) if len(q) > 4 else 5))(*a)
