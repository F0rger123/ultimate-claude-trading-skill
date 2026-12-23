import unittest

from tradedesk.lab import ideas, phrase
from tradedesk.market import Market
from tradedesk.strategies import MTFQuick


class RangeBreak(unittest.TestCase):
    def gates(self, last):
        """12 flat days between 99 and 101, then half a day at `last`."""
        bars = [(i * 300, 100.0, 101.0, 99.0, 100.0, 1.0) for i in range(12 * 288)]
        bars += [((12 * 288 + i) * 300, last, last + 1, last - 1, last, 1.0) for i in range(144)]
        s = MTFQuick(Market(bars), range_break_d=10)
        i = len(bars) - 1
        return s.gates_ok(i, 1, 3600), s.gates_ok(i, -1, 3600), s.gates_ok(5 * 288, 1, 3600)

    def test_only_trades_outside_the_range_of_closed_days(self):
        self.assertEqual(self.gates(100.0), (False, False, False))
        self.assertEqual(self.gates(105.0), (True, False, False))  # today's own high does not block it
        self.assertEqual(self.gates(95.0), (False, True, False))

    def test_the_lab_can_try_it_by_itself(self):
        self.assertIn(("range_break_d", 10), ideas({"cls": MTFQuick}, {}))
        self.assertIn("last 10 days", phrase("range_break_d", 10))


if __name__ == "__main__":
    unittest.main()
