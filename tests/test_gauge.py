import json
import os
import tempfile
import unittest

from tradedesk import gauge as G, paper as PA
from tradedesk.market import Market

DAY = 86400
T0 = 1794207600 - 1794207600 % DAY - 60 * DAY


def market(sym, daily):
    return Market([(T0 + d * DAY + h * 3600, p, p * 1.001, p * 0.999, p, 1.0) for d, p in enumerate(daily) for h in range(24)], sym, 3600)


class Always:
    max_bars = None

    def __init__(self, m, side):
        self.m, self.side = m, side

    def entry(self, i):
        return {"side": self.side, "stop": 1.0, "target": None}

    def exit(self, i, pos):
        return False


class GaugeTest(unittest.TestCase):
    def setUp(self):
        up, down = [100 + d for d in range(40)], [140 - d for d in range(20)]
        self.ms = {s: market(s, up + down) for s in ("BTC", "ETH", "SOL")}

    def test_reading_is_used_only_the_next_day(self):
        r = G.readings(self.ms, 5)
        d0 = T0 // DAY
        self.assertNotIn(d0 + 5, r)  # the first full reading is made from day 5 and used on day 6
        self.assertEqual(r[d0 + 6], 1)
        self.assertEqual(r[d0 + 59], -1)
        cut = {s: Market([b for b in zip(m.b.t, m.b.o, m.b.h, m.b.l, m.b.c, m.b.v) if b[0] < T0 + 45 * DAY], s, 3600) for s, m in self.ms.items()}
        early = G.readings(cut, 5)
        self.assertEqual(early, {k: r[k] for k in early})  # later prices never change an earlier reading

    def test_blocks_only_trades_against_the_market(self):
        r, m = G.readings(self.ms, 5), self.ms["BTC"]
        i, j = 20 * 24, 58 * 24
        self.assertIsNotNone(G.WithMarket(Always(m, 1), r).entry(i))
        self.assertIsNone(G.WithMarket(Always(m, -1), r).entry(i))
        self.assertIsNone(G.WithMarket(Always(m, 1), r).entry(j))
        self.assertIsNotNone(G.WithMarket(Always(m, 1), {}).entry(i))

    def test_copies_stay_off_the_desk(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "paper"))
            for n, x in (("roster.json", [{"id": "pb_a", "name": "a", "mode": "perp", "equity": 1e4, "cadence": "slow", "cls": "lib_4h_atr_trail"}]),
                         ("combos.json", [{"id": "pb_c", "name": "c", "equity": 5e4, "parts": ["pb_a"], "market_days": 30}])):
                with open(os.path.join(d, "paper", n), "w", encoding="utf-8") as f:
                    json.dump(x, f)
            c = PA.CB.copies(d, PA.roster(d))
            self.assertEqual([(x["id"], x["copy_of"], x["market_days"]) for x in c], [("pb_a_mkt30", "pb_a", 30)])
            self.assertEqual([b["id"] for b in PA.roster(d)], ["pb_a"])


if __name__ == "__main__":
    unittest.main()
