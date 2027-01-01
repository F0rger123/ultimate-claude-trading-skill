"""The improved whole: three books that share the money each day.
  A  the same five strategies, but shorts get half the bet
  B  one trend book: 8 look-backs (5 to 83 days) vote, coins sized by their combined risk, shorts half
  C  market-neutral: long the strongest and short the weakest of the 20 most traded coins (2 to 4 weeks strength)
Standard library and numpy only; baseline.py must sit next to this file."""
import os
import re
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import baseline as B

D, H4 = 86400, 14400
SHARE = {"A": 0.4, "B": 0.4, "C": 0.2}
SHORT = 0.5                                       # size of a short next to a long
LOOKBACKS = (30, 45, 68, 100, 150, 225, 340, 500)  # 4-hour candles
AGREE, TARGET, BUFFER = 0.25, 0.28, 0.05
STRENGTH, TOP = (14, 21, 28), 20
STABLE = set("USDC TUSD BUSD PAX USDP USDS USDSB FDUSD DAI UST USTC SUSD EUR GBP AUD AEUR EURI XUSD USD1 WBTC WBETH BETH BNSOL "
             "PAXG WSTETH STETH TRY BRL RUB BIDR IDRT BVND NGN UAH ZAR BKRW VAI USDD USDE GYEN RLUSD BFUSD".split())


def fade(x, hl):
    """running average with a half-life; holes are skipped"""
    a = 1 - .5 ** (1 / hl)
    o, e = np.full(x.shape, np.nan), np.full(x.shape[1], np.nan)
    for i in range(len(x)):
        v = x[i]
        e = np.where(np.isnan(e), v, np.where(np.isnan(v), e, e + a * (v - e)))
        o[i] = e
    return o


def book(T, O, C, W, fee, buf, g, hold=B.HOLD_D, lev=1.5):
    """W[i] is decided at the close of bar i and traded at the open of bar i+1. Daily returns, marked at closes."""
    n, k = W.shape
    W = np.nan_to_num(W)
    W = W * np.minimum(1, lev / np.maximum(np.abs(W).sum(1), 1e-9))[:, None]
    gap, move = np.zeros((n, k)), np.zeros((n, k))
    gap[1:] = np.nan_to_num(O[1:] / C[:-1] - 1)
    move[:] = np.nan_to_num(C / O - 1)
    w, r = np.zeros(k), np.zeros(n)
    for i in range(1, n):
        x = (w * gap[i]).sum()
        w = w * (1 + gap[i]) / (1 + x)
        t = W[i - 1]
        d = np.where((np.abs(t - w) > buf) | ((t == 0) & (w != 0)), t - w, 0)
        w = w + d
        y = (w * move[i]).sum() - (np.abs(d) * fee).sum() - np.maximum(w, 0).sum() * hold * g / D
        r[i] = (1 + x) * (1 + y) - 1
        w = w * (1 + move[i]) / (1 + y)
    u, ix = np.unique((T // D).astype(np.int64), return_inverse=True)
    return u * D, np.exp(np.bincount(ix, np.log1p(r))) - 1


def grid4h(data_dir, coins):
    A = [np.load(os.path.join(data_dir, "hourly", c + ".npy"))[:, :5] for c in coins]
    T = np.arange(min(a[0, 0] for a in A) // H4, max(a[-1, 0] for a in A) // H4 + 1) * H4
    out = np.full((4, len(T), len(coins)), np.nan)
    for k, a in enumerate(A):
        b = (a[:, 0] // H4).astype(np.int64)
        st = np.flatnonzero(np.r_[True, np.diff(b) != 0])
        en = np.r_[st[1:], len(a)]
        r = b[st] - int(T[0] // H4)
        out[:, r, k] = (a[st, 1], np.maximum.reduceat(a[:, 2], st), np.minimum.reduceat(a[:, 3], st), a[en - 1, 4])
        c = out[3, :, k]                          # exchange outages: flat candles
        last = np.maximum.accumulate(np.where(np.isfinite(c), np.arange(len(T)), -1))
        m = ~np.isfinite(c) & (last >= 0) & (np.arange(len(T)) <= r[-1])
        out[:, m, k] = c[last[m]]
    return T, out


def channel(H, L, C, n):
    """+1 after a close above the last n candles, -1 after one below; back to 0 at the middle of the range"""
    sw = np.lib.stride_tricks.sliding_window_view
    s, cur = np.zeros(C.shape), np.zeros(C.shape[1])
    hi, lo = np.full(C.shape, np.nan), np.full(C.shape, np.nan)
    hi[n:], lo[n:] = sw(H, n, axis=0)[:-1].max(-1), sw(L, n, axis=0)[:-1].min(-1)
    mid = (hi + lo) / 2
    for i in range(n, len(C)):
        c = C[i]
        cur = np.where(c > hi[i], 1, np.where(c < lo[i], -1, np.where((cur > 0) & (c < mid[i]) | (cur < 0) & (c > mid[i]), 0, cur)))
        s[i] = cur
    return s


def trend_weights(C, vote, short=SHORT, hl=180, agree=AGREE, target=TARGET):
    d = np.sign(vote) * (np.abs(vote) > agree)
    d = np.where(d < 0, d * short, d)
    r = np.diff(np.log(C), axis=0, prepend=np.nan)
    v = np.sqrt(fade(r * r, hl) * 365.25 * 6)
    v[np.cumsum(np.isfinite(r), 0) < 60] = np.inf
    w = d / v
    r, k = np.nan_to_num(r), C.shape[1]
    cov, a = np.zeros((k, k)), 1 - .5 ** (1 / hl)
    size = np.zeros(len(C))
    for i in range(len(C)):
        cov += a * (np.outer(r[i], r[i]) - cov)
        risk = np.sqrt(max(w[i] @ cov @ w[i], 0) * 365.25 * 6)
        size[i] = target * np.abs(d[i]).mean() / risk if risk > 1e-6 else 0
    return w * size[:, None]


def trend_book(data_dir, coins=B.COINS, fee=B.FEE, **k):
    T, (O, H, L, C) = grid4h(data_dir, coins)
    vote = np.mean([channel(H, L, C, n) for n in LOOKBACKS], 0)
    return book(T, O, C, trend_weights(C, vote, **k), fee, BUFFER, H4)


def neutral_book(data_dir, mult=1.0, shuffle=None):
    z = np.load(os.path.join(data_dir, "daily.npz"))
    lever = re.compile(r"(UP|DOWN|BULL|BEAR)$")
    names = [c for c in z.files if c not in STABLE and (c in ("JUP", "SYRUP") or not lever.search(c))]
    A = [z[c] for c in names]
    T = np.arange(min(a[0, 0] for a in A) // D, max(a[-1, 0] for a in A) // D + 1) * D
    n, K = len(T), len(A)
    O, C, V = np.full((n, K), np.nan), np.full((n, K), np.nan), np.zeros((n, K))
    for k, a in enumerate(A):
        r = ((a[:, 0] - T[0]) // D).astype(int)
        O[r, k], C[r, k], V[r, k] = a[:, 1], a[:, 4], a[:, 5]
    age, g = np.zeros((n, K)), np.zeros(K)
    for i in range(n):
        g = np.where(np.isfinite(C[i]), g + 1, 0)  # a coin that stops trading starts again from zero
        age[i] = g
    lr = np.log(C)
    r = np.diff(lr, axis=0, prepend=np.nan)
    v = np.sqrt(np.maximum(fade(r * r, 30), 1e-6) * 365.25)
    ok = (age > 30) & (v > .25)
    rank = np.argsort(np.argsort(-np.where(ok, fade(V, 15), 0), 1, kind="stable"), 1, kind="stable")
    day, W = (T // D).astype(int), np.zeros((n, K))
    for lb in STRENGTH:
        q = np.full((n, K), np.nan)
        q[lb:] = (lr[lb:] - lr[:-lb]) / v[lb:]
        q[age <= lb] = np.nan
        if shuffle is not None:
            q = np.where(np.isfinite(q), shuffle.random(q.shape), np.nan)
        m = (rank < TOP) & ok & np.isfinite(q)
        cnt = m.sum(1, keepdims=True)
        p = np.argsort(np.argsort(np.where(m, q, np.inf), 1, kind="stable"), 1, kind="stable")
        p = np.where(m & (cnt >= 8), p / np.maximum(cnt - 1, 1) - .5, 0)
        w = p / np.where(np.isfinite(v), v, np.inf)
        up, dn = np.maximum(w, 0), np.minimum(w, 0)
        w = .5 * up / np.maximum(up.sum(1, keepdims=True), 1e-9) + .5 * dn / np.maximum(-dn.sum(1, keepdims=True), 1e-9)
        for o in range(7):                        # a seventh of the book is renewed each day of the week
            new = np.r_[True, np.diff((day - o) // 7) != 0]
            W += w[np.maximum.accumulate(np.where(new, np.arange(n), 0))] / 7 / len(STRENGTH)
    W[~np.isfinite(C)] = 0
    fee = np.array([.001 if c in B.COINS else .0015 for c in names]) * mult
    return book(T, O, C, W, fee, .005, D)


def parts(data_dir, mult=1.0, short=SHORT):
    bars = [B.load(data_dir, c) for c in B.COINS]
    a = [B.daily(*B.account(bars, [f(b) for b in bars], fee=B.FEE * mult, short=short)) for f in B.FIVE.values()]
    t = a[0][0]
    out = {"A": np.mean([x[1] for x in a], 0)}
    for k, (u, r) in (("B", trend_book(data_dir, fee=B.FEE * mult, short=short)), ("C", neutral_book(data_dir, mult))):
        m = dict(zip(u.tolist(), r.tolist()))
        out[k] = np.array([m.get(x, 0.0) for x in t.tolist()])
    return t, out


def run(data_dir):
    B.lower_priority()
    t, p = parts(data_dir)
    return [(int(a), float(b)) for a, b in zip(t, sum(SHARE[k] * p[k] for k in SHARE))]
