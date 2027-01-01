"""Volume surge ride: buy a large coin whose 24h jump is unusual against its peers and comes on double volume; hold 72h."""
import os, time
import numpy as np
DAY = 86400
STABLE = set('''USDC BUSD TUSD PAX USDP DAI FDUSD UST USTC USDS USDSB SUSD USDE RLUSD EUR GBP AUD TRY RUB BRL
AEUR EURI USDT USD1 XUSD BFUSD WBTC WBETH BETH BNSOL PAXG XAUT'''.split())


def excluded(s):
    return s in STABLE or (s.endswith(('UP', 'DOWN', 'BULL', 'BEAR')) and s not in ('JUP', 'SUPER', 'SYRUP'))


def load(data_dir, only=None, top_n=10):
    """Hourly grid plus, for each day, the top coins by dollar volume over the previous 30 finished days."""
    hd = os.path.join(data_dir, 'hourly')
    names = sorted(f[:-4] for f in os.listdir(hd) if f.endswith('.npy'))
    a = np.load(os.path.join(hd, 'BTC.npy'))
    t0 = int(a[0, 0]) // DAY * DAY
    n = (int(a[-1, 0]) - t0) // 3600 + 1
    nd = (n + 23) // 24
    if only:
        names = list(only)
        top = np.ones((nd, len(names)), bool)
    else:
        z = np.load(os.path.join(data_dir, 'daily.npz'))
        ds = [s for s in z.files if not excluded(s.replace('USDT', ''))]
        v = np.zeros((nd + 31, len(ds)))
        for j, s in enumerate(ds):
            d = z[s]
            i = ((d[:, 0] - (t0 - 31 * DAY)) // DAY).astype(int)
            k = (i >= 0) & (i < len(v))
            v[i[k], j] = d[k, 5]
        liq = np.zeros((nd, len(ds)))
        for d in range(nd):
            w = v[d + 1:d + 31]                       # days d-30 .. d-1
            liq[d] = np.where((w > 0).all(0), w.sum(0), 0)
        rank = np.argsort(np.argsort(-liq, 1, kind='stable'), 1)
        col = {s.replace('USDT', ''): j for j, s in enumerate(ds)}
        top = np.zeros((nd, len(names)), bool)
        for k, s in enumerate(names):
            if s in col:
                top[:, k] = (rank[:, col[s]] < top_n) & (liq[:, col[s]] > 0)
        keep = top.any(0)
        names = [s for s, q in zip(names, keep) if q]
        top = top[:, keep]
    m = len(names)
    O = np.full((n, m), np.nan); C = O.copy(); Q = np.zeros((n, m))
    for k, s in enumerate(names):
        a = np.load(os.path.join(hd, s + '.npy'))
        i = ((a[:, 0] - t0) // 3600).astype(int)
        q = (i >= 0) & (i < n)
        O[i[q], k] = a[q, 1]; C[i[q], k] = a[q, 4]; Q[i[q], k] = a[q, 5]
    live = ~np.isnan(C)
    gap = np.zeros(m, int)
    jump_ok = np.ones((n, m), bool)
    for i in range(1, n):                             # holes: price stands still
        q = ~live[i]
        C[i, q] = C[i - 1, q]; O[i, q] = C[i - 1, q]
        jump_ok[i] = gap <= 72                        # relisted under the same name: no return across the hole
        gap = np.where(q, gap + 1, 0)
    up = np.nan_to_num(O[1:] / C[:-1], nan=1.0)       # last close -> this open
    up = np.vstack([np.ones((1, m)), up])
    up[~jump_ok] = 1.0
    into = np.nan_to_num(C / O, nan=1.0)              # this open -> this close
    ret = np.zeros((n, m))
    ret[1:] = np.nan_to_num(C[1:] / C[:-1], nan=1.0) - 1
    ret[~jump_ok] = 0
    use = np.repeat(top, 24, 0)[:n] & live
    return names, t0, n, up, into, np.log1p(np.clip(ret, -.9, 5)), Q, use, live


def rolling(x, k):
    c = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, 0)])
    o = np.zeros_like(x)
    o[k - 1:] = c[k:] - c[:-k]
    return o


def account(target, names, t0, n, up, into, cost_mult=1.0):
    """target[i] = None (no change) or dict coin_index -> share of account, traded at the open of hour i.
    A position is sized once when opened and then left alone until closed."""
    fee = np.array([.001 if s in ('BTC', 'ETH', 'SOL') else .0015 for s in names]) * cost_mult
    eq, pos, out, start = 1.0, {}, [], 1.0
    for i in range(n):
        for j in pos:
            g = pos[j] * (up[i, j] - 1); pos[j] += g; eq += g
        new = target[i]
        if new is not None:
            base = eq
            for j in list(pos):
                if j not in new:
                    eq -= abs(pos.pop(j)) * fee[j]
            for j, w in new.items():
                if j not in pos:
                    pos[j] = w * base; eq -= abs(pos[j]) * fee[j]
        gross = sum(abs(p) for p in pos.values())
        if gross > 1.5 * eq:                          # never above 1.5x the account
            s = 1.5 * eq / gross
            for j in pos:
                eq -= abs(pos[j]) * (1 - s) * fee[j]; pos[j] *= s
        for j in pos:
            g = pos[j] * (into[i, j] - 1)
            eq += g - max(pos[j], 0) * .0003 / 24
            pos[j] += g
        if i % 24 == 23:
            out.append((t0 + (i - 23) * 3600, eq / start - 1)); start = eq
    return out


LOOK, Z, VOL, HOLD, SIZE, MAXPOS = 24, 2.0, 2.0, 72, 0.15, 6


def run(data_dir, cost_mult=1.0):
    names, t0, n, up, into, l, Q, use, live = load(data_dir)
    m = len(names)
    market = np.log1p((np.expm1(l) * use).sum(1) / np.maximum(use.sum(1), 1))
    excess = rolling(l, LOOK) - rolling(market[:, None], LOOK)
    sigma = np.sqrt(rolling(l * l, 720) / 720) + 1e-9
    z = excess / (sigma * LOOK ** .5)
    vr = rolling(Q, LOOK) / (rolling(Q, 720) * LOOK / 720 + 1)
    sig = use & (np.cumsum(live, 0) > 24 * 31) & (z > Z) & (vr > VOL)
    target = [None] * n
    until = {}
    for x in range(744, n - 1):                       # bar x has closed; trade at the open of x+1
        before = set(until)
        for j in [j for j in until if until[j] <= x]:
            del until[j]
        for j in np.flatnonzero(sig[x]):
            if j in until or len(until) < MAXPOS:
                until[j] = x + HOLD                   # a fresh signal extends the hold
        if set(until) != before:
            target[x + 1] = {int(j): SIZE for j in until}
    return [r for r in account(target, names, t0, n, up, into, cost_mult) if r[0] >= t0 + 31 * DAY]
