"""US buyers: is Bitcoin dearer on Coinbase (mostly US buyers) than on Binance (the rest of the world)? Paper research only.

One reading per UTC day, from that day's closing prices, in hundredths of a percent:
  premium = Coinbase BTC-USD x (stablecoin price in USDT) / Binance BTC-USDT - 1
The stablecoin (BUSD while it traded, else USDC, else TUSD) turns USDT back into dollars, so a
wobble in Tether does not look like US demand. All prices are public daily candles; no key is needed.
Kept in data/premium.csv.gz. Tested in research/new_ideas/.
"""
import gzip
import os
import time

from . import data as D
from .library import _Lib

DAY = 86400
FIRST = 1544832000  # 2018-12-15
BINANCE = "https://data-api.binance.vision/api/v3/klines?symbol=%s&interval=1d&limit=1000&startTime=%d&endTime=%d"
STABLES = ("BUSD", "USDC", "TUSD")
_MEM = {}


def path(root):
    return os.path.join(root, "premium.csv.gz")


def load(root):
    """{day number: premium in 0.01%}, reread when the file changes."""
    p = path(root)
    if not os.path.exists(p):
        return {}
    k = os.path.getmtime(p)
    if _MEM.get(p, (None,))[0] != k:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            _MEM[p] = k, {int(a): float(b) for a, b in (x.split(",") for x in f if x.strip())}
    return _MEM[p][1]


def _closes(sym, a, z):
    out = {}
    while a < z:
        rows = D._get(BINANCE % (sym, a * 1000, z * 1000 - 1))
        for r in rows:
            out[int(r[0]) // 1000 // DAY] = float(r[4])
        if len(rows) < 1000:
            break
        a = int(rows[-1][0]) // 1000 + DAY
    return out


def refresh(root, now=None):
    """Add the days that are over and not stored yet. Returns the number of days added."""
    now = int(now or time.time())
    have, z = dict(load(root)), now - now % DAY
    a = max(FIRST, (max(have) - 1) * DAY) if have else FIRST
    if have and max(have) >= z // DAY - 1:
        return 0
    us = {b[0] // DAY: b[4] for b in D.fetch_spot("BTC-USD", DAY, a, z)}
    world = _closes("BTCUSDT", a, z)
    dollars = {}
    for s in reversed(STABLES):  # the first one in the list wins
        dollars.update(_closes(s + "USDT", a, z))
    n = len(have)
    for d in range(a // DAY, z // DAY):
        if d in us and d in world and d in dollars:
            have[d] = round(1e4 * (us[d] * dollars[d] / world[d] - 1), 3)
    os.makedirs(root, exist_ok=True)
    tmp = path(root) + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        f.writelines("%d,%s\n" % (d, have[d]) for d in sorted(have))
    os.replace(tmp, path(root))
    return len(have) - n


def signals(root, short, long):
    """{day the signal may be used: True when the short average is above the long one}. Needs all but 3 of the days."""
    p, out = load(root), {}
    if not p:
        return out
    for d in range(min(p) + long, max(p) + 1):
        a = [p[x] for x in range(d - short + 1, d + 1) if x in p]
        b = [p[x] for x in range(d - long + 1, d + 1) if x in p]
        if len(a) == short and len(b) >= long - 3:
            out[d + 1] = sum(a) / len(a) > sum(b) / len(b)
    return out


class USPremium(_Lib):
    """Holds a coin while US buyers pay more than usual, compared with the last two months. Buys only."""
    id = "us_premium"
    name = "US buyers paying more (Coinbase premium)"
    family = "flow"
    source = "Desk research 2026-12-30, research/new_ideas"
    improve = None
    tf = DAY
    defaults = {"short_days": 3, "long_days": 60, "stop_atr": 1.5}
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

    def setup(self):
        self.on = signals(self.root, int(self.p["short_days"]), int(self.p["long_days"]))

    def _today(self, i):
        """The day's signal, looked at once a day, one hour after the day it was measured on ended."""
        t = self.m.b.t[i] + self.m.base
        return self.on.get(t // DAY) if t % DAY == 3600 else None

    def entry(self, i):
        j = self.m.maps[self.tf][i]
        a = self.a[j] if j >= 0 else None
        if not self._today(i) or not a:
            return None
        c = self.m.b.c[i]
        return {"side": 1, "stop": c - self.p["stop_atr"] * a, "target": None}

    def exit(self, i, pos):
        return self._today(i) is False
