"""Buy and sell markers on the phone's signal chart (2026-12-05)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tradedesk import livechart as LC  # noqa: E402

NOW = 1_800_000_000 - 1_800_000_000 % 300


def fake_candles(sym, gran, start, end, max_age=20.0):
    return [(t, 100.0, 101.0, 99.0, 100.5, 1.0) for t in range(start - start % gran, end, gran)]


BOOK = {"name": "Test", "open": [{"sym": "BTC", "side": 1, "t0": NOW - 600, "entry": 100.0, "stop": 98.0,
                                   "unrealized": 3.0}],
        "trades": [{"sym": "BTC", "side": -1, "t0": NOW - 3000, "t1": NOW - 1200, "entry": 101.0, "exit": 99.0,
                    "why": "target", "pnl": 5.0, "stop": 103.0, "target": 99.0},
                   {"sym": "BTC", "side": 1, "t0": NOW - 900000, "t1": NOW - 890000, "entry": 1, "exit": 2,
                    "why": "stop", "pnl": 1.0, "stop": 0.5},
                   {"sym": "ETH", "side": 1, "t0": NOW - 600, "t1": NOW - 300, "entry": 1, "exit": 2, "why": "stop",
                    "pnl": 1.0, "stop": 0.5}]}


class Signals(unittest.TestCase):
    def run_chart(self, account="pb_x", gran=300):
        with mock.patch.object(LC, "candles", fake_candles), \
                mock.patch.object(LC, "price", lambda s: 100.7), \
                mock.patch.object(LC.PA, "load_book", lambda d, b: BOOK if b == "pb_x" else None), \
                mock.patch.object(LC.PA, "roster", lambda d: [{"id": "pb_x"}, {"id": "pb_gone"}]), \
                mock.patch.object(LC.PA, "names", lambda d: {"pb_x": "Test"}):
            return LC.signal_chart("unused", account, "BTC", gran, now=NOW)

    def test_marks_in_window_only(self):
        r = self.run_chart()
        self.assertEqual(len(r["candles"]), LC.SIGNAL_BARS)
        self.assertEqual([(m["side"], m["open"]) for m in r["marks"]], [(-1, False), (1, True)])
        self.assertEqual(r["marks"][0]["why"], "target")
        self.assertTrue(r["latest"])

    def test_all_accounts_and_checks(self):
        self.assertEqual(len(self.run_chart("all")["marks"]), 2)
        with self.assertRaises(ValueError):
            self.run_chart(gran=60)
        with self.assertRaises(ValueError):
            self.run_chart("pb_gone")


if __name__ == "__main__":
    unittest.main()
