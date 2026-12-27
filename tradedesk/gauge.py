"""Market direction: is the average of all coins up or down over the last N days? Used to skip trades against it.

One reading per UTC day, from that day's closes, used only from the next day on (no look-ahead). When a reading is
missing nothing is blocked. Tested in research/market_gauge_test.py ("last 30 days")."""
import math

DAY = 86400


def readings(markets, days):
    """{day number the reading applies to: +1 up, -1 down, 0 flat}, equal weight per coin."""
    closes = [dict(zip((t // DAY for t in m.frame(DAY).t), m.frame(DAY).c)) for m in markets.values()]
    if not closes:
        return {}
    common = sorted(set.intersection(*(set(c) for c in closes)))
    level = [sum(math.log(c[d]) for c in closes) / len(closes) for d in common]
    return {common[i] + 1: (level[i] > level[i - days]) - (level[i] < level[i - days]) for i in range(days, len(common))}


class WithMarket:
    """A strategy that skips entries against the market's direction. Exits and stops are untouched."""

    def __init__(self, inner, signs):
        self.inner, self.signs = inner, signs
        self.max_bars = inner.max_bars

    def entry(self, i):
        e = self.inner.entry(i)
        if e is None:
            return None
        m = self.inner.m
        return None if self.signs.get((m.b.t[i] + m.base) // DAY, 0) * e["side"] < 0 else e

    def exit(self, i, pos):
        return self.inner.exit(i, pos)

    def __getattr__(self, k):
        return getattr(self.inner, k)
