import unittest

from tradedesk import paper as PA


class Merge(unittest.TestCase):
    def test_fresh_candles_replace_cached_ones(self):
        bars = [(0, 1, 1, 1, 1, 1), (300, 2, 2, 2, 2, 0.5), (600, 3, 3, 3, 3, 0.1)]
        PA._merge(bars, [(300, 2, 2.5, 1.9, 2.2, 9), (600, 3, 3.1, 2.9, 3.0, 7), (900, 4, 4, 4, 4, 1)])
        self.assertEqual([b[0] for b in bars], [0, 300, 600, 900])
        self.assertEqual(bars[1], (300, 2, 2.5, 1.9, 2.2, 9))
        self.assertEqual(bars[2][5], 7)
        self.assertEqual(bars[0], (0, 1, 1, 1, 1, 1))


if __name__ == "__main__":
    unittest.main()
