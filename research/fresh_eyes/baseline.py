"""The five running strategies as they are: each has its own fifth of the money, 1% risk a trade, at most 1.5x.
Own numpy/list version, checked against engine/tradedesk/portfolio.py (see check_engine.py)."""
import os
import numpy as np

COINS = ("BTC", "ETH", "SOL")
FEE, HOLD_D = 0.001, 0.0003
RISK, LEV = 0.01, 1.5
D = 86400


def lower_priority():
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x40)
    except Exception:
        pass


def resample(a, g):
    """complete g-second bars only, from hourly rows (t o h l c v)"""
    need = g // 3600
    k = (a[:, 0] // g).astype(np.int64)
    st = np.flatnonzero(np.r_[True, np.diff(k) != 0])
    en = np.r_[st[1:], len(a)]
    out = np.column_stack([k[st] * g, a[st, 1], np.maximum.reduceat(a[:, 2], st), np.minimum.reduceat(a[:, 3], st),
                           a[en - 1, 4], np.add.reduceat(a[:, 5], st)])
    return out[(en - st) == need]


def ema(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    k, e = 2.0 / (n + 1), float(np.mean(x[:n]))
    out[n - 1] = e
    for i, v in enumerate(x[n:].tolist(), n):
        e = v * k + e * (1 - k)
        out[i] = e
    return out


def sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = np.lib.stride_tricks.sliding_window_view(x, n).mean(1)
    return out


def wilder(x, n, a0):
    """a0 is the value at index n-1; then Wilder smoothing"""
    out = np.full(len(x), np.nan)
    a = a0
    out[n - 1] = a
    for i, v in enumerate(x[n:].tolist(), n):
        a = (a * (n - 1) + v) / n
        out[i] = a
    return out


def tr_(f):
    h, l, c = f[:, 2], f[:, 3], f[:, 4]
    p = np.r_[np.nan, c[:-1]]
    return np.fmax(h - l, np.fmax(abs(h - p), abs(l - p)))


def atr(f, n=14):
    t = tr_(f)
    return wilder(t, n, float(t[:n].mean()))


def adx(f, n=14):
    h, l = f[:, 2], f[:, 3]
    up, dn = np.r_[0, np.diff(h)], np.r_[0, -np.diff(l)]
    pdm, mdm = np.where(up > dn, np.maximum(up, 0), 0), np.where(dn > up, np.maximum(dn, 0), 0)

    def s(x):                              # Wilder average (scale drops out of the DI ratio)
        o = np.full(len(x), np.nan)
        o[1:] = wilder(x[1:], n, float(x[1:n + 1].mean()))
        return o
    t, p, m = s(tr_(f)), s(pdm), s(mdm)
    p, m = p / t, m / t
    dx = np.where(p + m == 0, 0, 100 * abs(p - m) / np.where(p + m == 0, 1, p + m))
    out = np.full(len(f), np.nan)
    a = float(dx[n:2 * n].mean())
    out[2 * n - 1] = a
    for i in range(2 * n, len(f)):
        a = (a * (n - 1) + dx[i]) / n
        out[i] = a
    return out


def prior(x, n, fn):
    """max or min of the n values before this one"""
    out = np.full(len(x), np.nan)
    if len(x) > n:
        out[n:] = fn(np.lib.stride_tricks.sliding_window_view(x, n)[:-1], axis=1)
    return out


def lag(x, n=1):
    return np.r_[np.full(n, np.nan), x[:-n]]


def weekday_ok(close_t):
    wd, h = (close_t // D + 3) % 7, (close_t % D) / 3600.0
    return ((wd == 0) & (h >= 5)) | ((wd >= 1) & (wd <= 3)) | ((wd == 4) & (h < 21))


class Sig:
    """per hourly bar i: side wanted (acts next open), stop distance, and what the exit rule needs"""


def load(data_dir, coin):
    a = np.load(os.path.join(data_dir, "hourly", coin + ".npy"))[:, :6].copy()
    a[:, 5] /= a[:, 4]                     # dollars -> coins, as the engine has it
    return a


def to_hours(a, f, g):
    """index of the last closed g bar at each hourly close, and whether a g bar ends here"""
    j = np.searchsorted(f[:, 0] + g, a[:, 0] + 3600, side="right") - 1
    return j, (a[:, 0] + 3600) % g == 0


def volume_breakout(a):
    f = resample(a, 14400)
    c, v = f[:, 4], f[:, 5]
    e50, e200 = ema(c, 50), ema(c, 200)
    ok = v > 1.5 * sma(v, 20)
    s = np.where(ok & (c > prior(f[:, 2], 30, np.max)) & (e50 > e200), 1,
                 np.where(ok & (c < prior(f[:, 3], 30, np.min)) & (e50 <= e200), -1, 0))
    s[:199] = 0
    r = Sig()
    r.exL, r.exS = c < prior(f[:, 3], 10, np.min), c > prior(f[:, 2], 10, np.max)
    return pack(a, f, 14400, r, s, 2.8 * atr(f), 21 * 24)


def atr_trail(a, n=10, k=3.0, wk=False):
    f = resample(a, 14400)
    c = f[:, 4]
    e, at = ema(c, 100), atr(f)
    hc, lc = prior(c, n, np.max), prior(c, n, np.min)
    s = np.where((c > e) & (e > lag(e, 6)) & (c > hc) & (lag(c) <= lag(hc)), 1,
                 np.where((c < e) & (e < lag(e, 6)) & (c < lc) & (lag(c) >= lag(lc)), -1, 0))
    r = Sig()
    r.exL, r.exS = c < e, c > e
    r.trail = k * at
    return pack(a, f, 14400, r, s, k * at, 30 * 24, wk)


def quiet_break(a):
    f = a
    c, at = f[:, 4], atr(a)
    g = resample(a, 14400)
    j4, _ = to_hours(a, g, 14400)
    e200 = ema(g[:, 4], 200)
    e4 = np.where(j4 >= 1, e200[np.maximum(j4 - 1, 0)], np.nan)
    e30 = ema(c, 30)
    q = (at / c < 0.015) & (adx(a) >= 22)
    s = np.where(q & (c > prior(f[:, 2], 48, np.max)) & (c > e4), 1, np.where(q & (c < prior(f[:, 3], 48, np.min)) & (c < e4), -1, 0))
    r = Sig()
    r.exL, r.exS = (c < e30) & (lag(c) >= lag(e30)), (c > e30) & (lag(c) <= lag(e30))
    return pack(a, f, 3600, r, s, 3.5 * at, 240, True)


def pack(a, f, g, r, s, dist, maxh, wk=False):
    j, end = to_hours(a, f, g)
    use = end & (j >= 1)
    jj = np.maximum(j, 0)
    s = np.where(use, s[jj], 0)
    if wk:
        s = np.where(weekday_ok(a[:, 0] + 3600), s, 0)
    r.side = np.where(np.isfinite(dist[jj]), s, 0).tolist()
    r.dist = dist[jj].tolist()
    r.ref = f[jj, 4].tolist()
    r.exL, r.exS = (use & r.exL[jj]).tolist(), (use & r.exS[jj]).tolist()
    r.tr = None
    if hasattr(r, "trail"):
        r.tr, r.j, r.use = r.trail[jj].tolist(), j.tolist(), use.tolist()
        r.fh, r.fl = f[:, 2].tolist(), f[:, 3].tolist()
        r.c = f[jj, 4].tolist()
    r.maxh = maxh
    return r


FIVE = {"volume_breakout": volume_breakout, "quiet_break": quiet_break, "trend": atr_trail,
        "trend_weekdays": lambda a: atr_trail(a, wk=True), "trend_slow": lambda a: atr_trail(a, 16, 3.5)}


def account(bars, sigs, fee=FEE, hold=HOLD_D, risk=RISK, lev=LEV, trades=None, short=1.0):
    """One account, several coins, hourly mark to market. Returns (hour times, equity)."""
    clock = np.unique(np.concatenate([b[:, 0] for b in bars]))
    N, nc = len(clock), len(bars)
    at = []
    for b in bars:
        x = np.full(N, -1, np.int64)
        x[np.searchsorted(clock, b[:, 0])] = np.arange(len(b))
        at.append(x.tolist())
    P = [[b[:, k].tolist() for k in (1, 2, 3, 4)] for b in bars]
    cash, pos, pend, px = 1.0, [None] * nc, [None] * nc, [0.0] * nc
    outp = [False] * nc
    eq = np.empty(N)
    hh = hold / 24
    clk = clock.tolist()

    def close(k, p, x, t):
        nonlocal cash
        cash += p[0] * p[1] * (x - p[2]) - p[1] * x * fee
        if trades is not None:
            trades.append((k, p[0], p[4], t, p[2], x))
        pos[k] = None
    for n in range(N):
        t = clk[n]
        for k in range(nc):
            i = at[k][n]
            if i >= 0:
                if outp[k] and pos[k]:
                    close(k, pos[k], P[k][0][i], t)
                outp[k] = False
        for k in range(nc):
            i = at[k][n]
            if i < 0 or pend[k] is None:
                continue
            s, stop = pend[k]
            pend[k] = None
            o = P[k][0][i]
            if (o - stop) * s <= 0:
                continue
            e = cash + sum(p[0] * p[1] * (px[q] - p[2]) for q, p in enumerate(pos) if p)
            gross = sum(p[1] * px[q] for q, p in enumerate(pos) if p)
            q = min((risk if s > 0 else risk * short) * e / abs(o - stop), lev * e / o, max(0.0, lev * e - gross) / o)
            if q * o <= 1e-4 * e:
                continue
            cash -= q * o * fee
            pos[k] = [s, q, o, stop, t, i]
            px[k] = o
        for k in range(nc):
            p, i = pos[k], at[k][n]
            if i < 0:
                continue
            if p:
                o, h, l = P[k][0][i], P[k][1][i], P[k][2][i]
                if p[0] == 1 and l <= p[3]:
                    close(k, p, min(o, p[3]), t)
                elif p[0] == -1 and h >= p[3]:
                    close(k, p, max(o, p[3]), t)
            px[k] = P[k][3][i]
        for k in range(nc):
            p, i = pos[k], at[k][n]
            if p and p[0] == 1:
                cash -= p[1] * px[k] * hh
            if i < 0:
                continue
            r = sigs[k]
            if p:
                x = (r.exL if p[0] == 1 else r.exS)[i] or (t - p[4]) // 3600 >= r.maxh
                if not x and r.tr and r.use[i]:
                    j, j0 = r.j[i], max(r.j[max(0, i - int(t - p[4]) // 3600)], 0)
                    x = r.c[i] < max(r.fh[j0:j + 1]) - r.tr[i] if p[0] == 1 else r.c[i] > min(r.fl[j0:j + 1]) + r.tr[i]
                outp[k] = bool(x)
            elif r.side[i]:
                pend[k] = (r.side[i], r.ref[i] - r.side[i] * r.dist[i])
        eq[n] = cash + sum(p[0] * p[1] * (px[q] - p[2]) for q, p in enumerate(pos) if p)
    return clock, eq


def daily(clock, eq):
    d = (clock // D).astype(np.int64)
    last = np.flatnonzero(np.r_[np.diff(d) != 0, True])
    e = np.r_[1.0, eq[last]]
    return d[last] * D, e[1:] / e[:-1] - 1


def five(data_dir, fee=FEE, hold=HOLD_D):
    bars = [load(data_dir, c) for c in COINS]
    out = {}
    for name, fn in FIVE.items():
        t, e = account(bars, [fn(b) for b in bars], fee, hold)
        out[name] = daily(t, e)
    return out


def run(data_dir):
    """Money shared equally over the five each day."""
    lower_priority()
    r = five(data_dir)
    t = next(iter(r.values()))[0]
    m = np.mean([x[1] for x in r.values()], axis=0)
    return [(int(a), float(b)) for a, b in zip(t, m)]
