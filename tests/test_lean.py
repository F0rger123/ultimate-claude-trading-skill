import unittest

from tradedesk.lab import ideas, phrase
from tradedesk.market import Market
from tradedesk.strategies import MTFQuick


class Forced(MTFQuick):
    """Entry rules met on every bar, so only the size is tested."""
    side = 1

    def state(self, i, tfs=None):
        return self.side if i == len(self.m.b.t) - 1 else 0

    def gates_ok(self, i, side, tf):
        return True


def signal(slope, side, days=40, **p):
    bars = [(i * 300, *([100.0 + slope * i / 288] * 4), 1.0) for i in range(days * 288)]
    bars = [(t, o, h + 1, lo - 1, c, v) for t, o, h, lo, c, v in bars]
    s = Forced(Market(bars), **p)
    s.side = side
    return s.entry(len(bars) - 1)


class Lean(unittest.TestCase):
    def test_half_size_only_against_the_market(self):
        for slope, side, want in ((1, 1, None), (1, -1, 0.5), (-1, -1, None), (-1, 1, 0.5)):
            self.assertEqual(signal(slope, side, lean_days=30).get("size_mult"), want)

    def test_unknown_market_is_half_size_and_off_by_default(self):
        self.assertEqual(signal(1, 1, days=20, lean_days=30)["size_mult"], 0.5)
        self.assertNotIn("size_mult", signal(1, -1))

    def test_the_lab_can_try_it(self):
        self.assertIn(("lean_days", 30), ideas({"cls": MTFQuick}, {}))
        self.assertIn("30-day direction", phrase("lean_days", 30))


if __name__ == "__main__":
    unittest.main()
