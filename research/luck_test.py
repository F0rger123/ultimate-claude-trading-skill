"""Is the owner's 4-timeframe method better than luck? Paper research only.

Step 1 (`run`): backtest a full grid of the settings that were searched, over 4 years with fees, and save one
daily return series per version. The grid was fixed before any result was looked at.
Step 2 (`score`):
- Luck test (White 2000 reality check, plus Hansen's studentized version): remove each version's own average
  return, redraw the days in blocks, and record how good the best version looks when no version has an edge.
- Overfitting test (Bailey et al., CSCV): cut the days into 16 blocks, pick the best version on 8, grade it on
  the other 8, for all 12,870 splits. PBO = how often the pick lands in the bottom half on the unseen blocks.

    python research/luck_test.py run   --data DIR --out DIR [--workers 12] [--limit N]
    python research/luck_test.py score --data DIR --out DIR
"""
import argparse
import itertools
import json
import math
import multiprocessing as mp
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tradedesk import data as D, paper as PA, portfolio as P  # noqa: E402
from tradedesk.market import Market  # noqa: E402

DAY = 86400
YEARS = 4
CHOP = {"chop_mode": 1, "exit_tf": 3600, "entry_confirm": 3}
MODES = [{"exit_tf": 1800}, {"exit_tf": 1800, "exit_confirm": 2}, CHOP, dict(CHOP, exit_confirm=2)]
EXTRAS = [{}, {"weekday_only": 1}, {"min_atr_frac": 0.005}]
BASE = dict(CHOP, trend_gate_h=4, vol_k=1.8, adx_min=30)
NAMED = {
    "original": {},
    "top (ADX 30, weekdays)": dict(BASE, stop_atr=2.5, weekday_only=1),
    "Supertrend 14": dict(BASE, stop_atr=2.5, weekday_only=1, st_n=14),
    "Supertrend 14, stop 2.0": dict(BASE, stop_atr=2.0, weekday_only=1, st_n=14),
    "safe + quiet": {"stop_atr": 3.5, "adx_min": 30, "vol_k": 1.8, "trend_gate_h": 4, "exit_tf": 1800,
                     "min_atr_frac": 0.005, "exit_confirm": 2},
}


def key(p):
    return json.dumps(p, sort_keys=True)


def grid():
    out = {}
    for adx, stop, vol, gate, mode, extra, n in itertools.product(
            (0, 20, 25, 30), (1.5, 2.5, 3.5), (1.0, 1.8), (0, 4), MODES, EXTRAS, (10, 14)):
        p = dict(mode, stop_atr=stop, vol_k=vol, **extra)
        if adx:
            p["adx_min"] = adx
        if gate:
            p["trend_gate_h"] = gate
        if n != 10:
            p["st_n"] = n
        out[key(p)] = p
    for p in NAMED.values():
        out[key(p)] = p
    return list(out.values())


_MK = {}


def _load(data):
    for s in PA.SYMS:
        _MK[s] = Market(D.load(D.cache_path(data, D.PERPS[s]["spot"], 300)), s, 300)


def _end():
    t = min(m.b.t[-1] for m in _MK.values()) + 300
    return t - t % DAY


def _one(p):
    end = _end()
    start = end - YEARS * 365 * DAY
    book = {"id": "luck", "cls": PA.REGISTRY["mtf_quick"], "mode": "perp", "equity": 10000.0, "cadence": "fast",
            "params": p}
    cfg = PA._cfg(book)
    cfg.dd_policy = False
    r = P.run(_MK, PA._variants(_MK, book, p), cfg, start_t=start, end_t=end, close_at_end=True)
    eq = np.full(YEARS * 365, np.nan)
    for t, e in r["curve"]:
        k = int((t - start) // DAY)
        if 0 <= k < len(eq):
            eq[k] = e
    last = 10000.0
    for i in range(len(eq)):
        if math.isnan(eq[i]):
            eq[i] = last
        last = eq[i] = max(eq[i], 1.0)
    return key(p), np.diff(np.log(np.concatenate([[10000.0], eq]))), len(r["trades"])


def run(a):
    g = grid()[:a.limit or None]
    t0 = time.time()
    keys, rets, n = [], [], []
    with mp.Pool(a.workers, initializer=_load, initargs=(a.data,)) as pool:
        for i, (k, r, c) in enumerate(pool.imap_unordered(_one, g), 1):
            keys.append(k)
            rets.append(r)
            n.append(c)
            if i % 25 == 0 or i == len(g):
                print("%d/%d  %.0fs" % (i, len(g), time.time() - t0), flush=True)
    os.makedirs(a.out, exist_ok=True)
    np.savez_compressed(os.path.join(a.out, "luck.npz"), keys=np.array(keys), rets=np.array(rets), trades=np.array(n))


def boot_index(T, block, rng):
    """Stationary bootstrap (Politis and Romano): blocks of random length, average `block` days, wrapping round."""
    new = rng.random(T) < 1.0 / block
    new[0] = True
    pos = np.flatnonzero(new)
    seg = np.cumsum(new) - 1
    starts = rng.integers(0, T, len(pos))
    return (starts[seg] + np.arange(T) - pos[seg]) % T


def luck(R, block, draws, seed=7):
    """R: versions x days. Returns the best score of each lucky world: (plain mean, studentized mean)."""
    rng = np.random.default_rng(seed)
    T = R.shape[1]
    mu = R.mean(1)
    X = R - mu[:, None]
    B = np.empty((draws, len(R)), dtype=np.float32)
    for i in range(draws):
        w = np.bincount(boot_index(T, block, rng), minlength=T) / T
        B[i] = X @ w
    se = B.std(0)
    ok = se > 0
    return mu, se, B.max(1), (B[:, ok] / se[ok]).max(1)


def cscv(R, S=16):
    """Pick on half the blocks, grade on the other half. Scores: 'mean' (growth) and 'sharpe'."""
    T = R.shape[1] - R.shape[1] % S
    X = R[:, :T].reshape(len(R), S, T // S)
    s1, s2, m = X.sum(2), (X ** 2).sum(2), T // 2
    res = {"mean": [], "sharpe": []}
    allb = set(range(S))
    for c in itertools.combinations(range(S), S // 2):
        o = sorted(allb - set(c))
        a1, a2, b1, b2 = s1[:, c].sum(1) / m, s2[:, c].sum(1) / m, s1[:, o].sum(1) / m, s2[:, o].sum(1) / m
        sa, sb = a1 / np.sqrt(np.maximum(a2 - a1 ** 2, 1e-18)), b1 / np.sqrt(np.maximum(b2 - b1 ** 2, 1e-18))
        for nm, i_, o_ in (("mean", a1, b1), ("sharpe", sa, sb)):
            k = int(np.argmax(i_))
            res[nm].append((((o_ < o_[k]).sum() + 0.5 * ((o_ == o_[k]).sum() - 1)) / (len(o_) - 1), a1[k], b1[k]))
    return {k: np.array(v) for k, v in res.items()}


def yr(m):
    return 100 * (math.exp(365 * float(m)) - 1)


def score(a):
    z = np.load(os.path.join(a.out, "luck.npz"))
    keys, R, n = list(z["keys"]), z["rets"], z["trades"]
    mu = R.mean(1)
    best = int(np.argmax(mu))
    out = {"versions": len(R), "days": int(R.shape[1]), "profitable": int((mu > 0).sum()),
           "best": {"params": keys[best], "yearly": yr(mu[best]), "trades": int(n[best])}, "luck": {}, "pbo": {}}
    for block in (5, 10, 20):
        mu, se, bm, bt = luck(R, block, a.draws)
        t = np.where(se > 0, mu / np.where(se > 0, se, 1), 0)
        row = {"lucky_best_median_yearly": yr(np.median(bm)), "lucky_best_p95_yearly": yr(np.quantile(bm, .95)),
               "p_best": float((bm >= mu.max()).mean()), "p_best_studentized": float((bt >= t.max()).mean())}
        for nm, p in NAMED.items():
            i = keys.index(key(p)) if key(p) in keys else None
            if i is not None:
                row[nm] = {"yearly": yr(mu[i]), "trades": int(n[i]), "p": float((bm >= mu[i]).mean()),
                           "p_studentized": float((bt >= t[i]).mean()), "rank": int((mu > mu[i]).sum()) + 1}
        out["luck"][str(block)] = row
    for nm, r in cscv(R).items():
        out["pbo"][nm] = {"pbo": float((r[:, 0] < 0.5).mean()), "picked_yearly_median": yr(np.median(r[:, 1])),
                          "unseen_yearly_median": yr(np.median(r[:, 2])), "unseen_loss": float((r[:, 2] < 0).mean()),
                          "unseen_rank_median": float(np.median(r[:, 0]))}
    with open(os.path.join(a.out, "luck.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "score"))
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="reports/luck")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--draws", type=int, default=5000)
    A = ap.parse_args()
    {"run": run, "score": score}[A.cmd](A)
