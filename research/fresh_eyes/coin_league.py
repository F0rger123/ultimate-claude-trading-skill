"""Coin league table (Elo). Every day the 60 most traded coins 'play' each other; only who beat whom counts, not by how much.
Own the 6 highest rated of the 30 most traded, short the 6 lowest. One seventh of the book is renewed each day."""
import numpy as np, warnings
LEAGUE, PICK, K, SHARE, HOLD, SIDE = 60, 30, 0.15, 0.2, 7, 0.5
MINVOL, CARRY = 1e6, 0.0003
NOT_COINS = set('TUSD PAX USDC USDSOLD USDSB BUSD EUR BKRW GBP AUD SUSD PAXG XAUT UST USTC USDP FDUSD EURI AEUR WBTC WBETH BNSOL BETH '
                'DAI USDS USDE USD1 XUSD BFUSD RLUSD FRAX PYUSD USDD GUSD BTCST BULL BEAR'.split())

def _names(files):
    s = set(files)
    lev = lambda n: any(n.endswith(x) and n[:-len(x)] in s for x in ('UP', 'DOWN', 'BULL', 'BEAR'))
    return sorted(n for n in files if n not in NOT_COINS and not lev(n))

def _rank(a):
    r = np.empty(len(a)); r[np.argsort(a, kind='stable')] = np.arange(len(a)); return r

def run(data_dir, mult=1.0, league=LEAGUE, pick=PICK, k_=K, share=SHARE, hold=HOLD, late=0):
    z = np.load(str(data_dir) + '/daily.npz'); names = _names(z.files); A = [z[n] for n in names]
    d0 = int(min(a[0, 0] for a in A) // 86400); T = int(max(a[-1, 0] for a in A) // 86400) - d0 + 1; N = len(names)
    O = np.full((T, N), np.nan); H, L, C, V = O.copy(), O.copy(), O.copy(), O.copy()
    for j, a in enumerate(A):
        i = (a[:, 0] // 86400).astype(int) - d0
        for M, c in ((O, 1), (H, 2), (L, 3), (C, 4), (V, 5)): M[i, j] = a[:, c]
    cost = np.array([.001 if n in ('BTC', 'ETH', 'SOL') else .0015 for n in names]) * mult
    R = np.full((T, N), np.nan); R[1:] = C[1:] / C[:-1] - 1
    E = np.zeros(N); miss = np.zeros(N); tr = np.zeros((T, N)); W = np.zeros((T, N)); cnt = np.cumsum(np.isfinite(V), 0)
    h = np.zeros(N); lastC = np.full(N, np.nan); out = []; started = False
    for t in range(1, T):
        # --- day t: trade at the open using what was decided at earlier closes
        ok = np.isfinite(O[t]); gap = np.where(ok & np.isfinite(lastC), O[t] / lastC - 1, 0.); g = h @ gap; h = h * (1 + gap) / (1 + g)
        w = np.where(ok, W[t - 1 - late] if t - 1 - late >= 0 else 0., 0.); fee = np.abs(w - h) @ cost
        x = np.where(ok, C[t] / O[t] - 1, 0.); d = w @ x
        r = (1 + g) * (1 + d - fee - CARRY * w[w > 0].sum()) - 1; h = w * (1 + x) / (1 + d); lastC = np.where(ok, C[t], lastC)
        started = started or w.any()
        if started: out.append(((t + d0) * 86400, round(float(r), 10)))
        # --- after the close of day t: matches, ratings, new picks
        miss = np.where(np.isfinite(C[t]), 0, miss + 1); E[miss > 5] = 0
        if t < 29: continue
        full = (cnt[t] - (cnt[t - 30] if t >= 30 else 0)) == 30
        c = np.where(full)[0]
        if len(c) == 0: continue
        mv = np.median(V[t - 29:t + 1, c], 0)
        moves = (np.max(H[t - 29:t + 1, c], 0) / np.min(L[t - 29:t + 1, c], 0)) > 1.03   # pegged coins do not play
        m = (mv > MINVOL) & moves; c = c[m]; mv = mv[m]; o = np.argsort(-mv, kind='stable'); c = c[o]
        i = np.sort(c[:league]); i = i[np.isfinite(R[t, i])]
        if len(i) > 10:
            s = _rank(R[t, i]) / (len(i) - 1); e = np.exp(E[i]); E[i] += k_ * (s - (e[:, None] / (e[:, None] + e[None])).mean(1))
        i = np.sort(c[:pick])
        if len(i) >= 20:
            n = max(4, int(len(i) * share)); q = i[np.argsort(E[i], kind='stable')]; tr[t, q[-n:]] = SIDE / n; tr[t, q[:n]] = -SIDE / n
        W[t] = tr[max(0, t - hold + 1):t + 1].sum(0) / hold
    return out

if __name__ == '__main__':
    import sys; r = run(sys.argv[1] if len(sys.argv) > 1 else '../practice'); print(len(r), np.prod([1 + x for _, x in r]))
