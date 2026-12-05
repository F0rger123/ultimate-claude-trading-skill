"""The owner's own paper trades and the exit-management options (2026-12-05)."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tradedesk import manual as MAN  # noqa: E402
from tradedesk import paper as PA  # noqa: E402
from tradedesk import portfolio as P  # noqa: E402
from tradedesk.market import Market  # noqa: E402
from tests.test_portfolio import T0, ZERO, Script, bars  # noqa: E402

H = 3600


def cfg(**kw):
    return P.Config("perp", equity=1000, risk=0.01, pos_lev=1.5, gross_lev=1.5, costs=ZERO, contracts={}, **kw)


class ManualClose(unittest.TestCase):
    def test_owner_close_uses_the_price_they_saw(self):
        m = Market(bars([100, 100, 110, 120, 130, 140]), "BTC", H)
        s = Script(m, {0: {"side": 1, "stop": 90.0, "target": None}})
        c = cfg(manual_exits={"BTC": [(T0 + 2 * H + 600, 115.0)]})
        r = P.run({"BTC": m}, {"BTC": [s]}, c)
        x = r["trades"][0]
        self.assertEqual(x["why"], "manual")
        self.assertEqual(x["exit"], 115.0)
        self.assertEqual(x["t1"], T0 + 3 * H)  # booked on the first bar after the tap

    def test_close_never_touches_a_later_trade(self):
        m = Market(bars([100] * 8), "BTC", H)
        s = Script(m, {4: {"side": 1, "stop": 90.0, "target": None}})
        r = P.run({"BTC": m}, {"BTC": [s]}, cfg(manual_exits={"BTC": [(T0 + H, 100.0)]}), close_at_end=False)
        self.assertEqual(len(r["open"]), 1)  # the request came before this trade opened


class ManualOrders(unittest.TestCase):
    def test_order_fills_at_the_tap_price_with_its_stop(self):
        m = Market(bars([100, 101, 101, 101, 101]), "ETH", H)
        o = {"id": "x", "sym": "ETH", "side": -1, "stop_pct": 2.0, "target_pct": None, "t": T0 + H + 60, "px": 101.5}
        s = MAN.ManualStrategy(m, orders=[o])
        r = P.run({"ETH": m}, {"ETH": [s]}, cfg(), close_at_end=False)
        p = r["open"][0]
        self.assertEqual((p["side"], p["entry"], p["t0"]), (-1, 101.5, T0 + 2 * H))
        self.assertAlmostEqual(p["stop"], 101.5 * 1.02)

    def test_store_and_checks(self):
        d = tempfile.mkdtemp()
        try:
            with self.assertRaises(ValueError):
                MAN.add_order(d, "DOGE", 1, 2, None, 1.0)
            with self.assertRaises(ValueError):
                MAN.add_order(d, "BTC", 1, 0.1, None, 1.0)  # stop too tight
            MAN.add_order(d, "BTC", 1, 2, 6, 100.0, now=T0)
            MAN.add_close(d, "pb_x", "SOL", 20.0, now=T0)
            self.assertEqual(len(MAN.load(d)["orders"]), 1)
            self.assertEqual(MAN.exits_for(d, "pb_x"), {"SOL": [(T0, 20.0)]})
            os.makedirs(os.path.join(d, "paper"), exist_ok=True)
            self.assertTrue(PA.ensure_manual(d, T0))
            self.assertFalse(PA.ensure_manual(d, T0))
            b = [x for x in PA.roster(d) if x["id"] == MAN.MANUAL][0]
            self.assertTrue(b["protected"])
        finally:
            shutil.rmtree(d)


class ExitManagement(unittest.TestCase):
    def run_path(self, px, **params):
        """px: closes; each bar opens at the previous close and wicks to both, so stops fill inside the bar."""
        rows, prev = [], px[0]
        for k, c in enumerate(px):
            rows.append((T0 + k * H, prev, max(prev, c), min(prev, c), c, 10.0))
            prev = c
        m = Market(rows, "BTC", H)
        s = Script(m, {0: {"side": 1, "stop": 90.0, "target": None}}, **params)
        return P.run({"BTC": m}, {"BTC": [s]}, cfg())["trades"][0]

    def test_off_by_default(self):
        x = self.run_path([100, 100, 125, 101, 100])
        self.assertEqual(x["why"], "end")

    def test_break_even(self):
        x = self.run_path([100, 100, 112, 99, 95], be_r=1.0)  # up 1.2x the risk, then back below entry
        self.assertEqual(x["why"], "trail")
        self.assertAlmostEqual(x["exit"], 100.2)

    def test_trailing_stop(self):
        x = self.run_path([100, 100, 130, 125, 110], trail_r=1.0, trail_from_r=1.0)
        self.assertEqual(x["why"], "trail")
        self.assertAlmostEqual(x["exit"], 120.0)  # best 130 minus 1x the starting risk (10)

    def test_giveback(self):
        x = self.run_path([100, 100, 130, 113, 112], giveback=0.5)
        self.assertEqual(x["why"], "giveback")
        self.assertEqual(x["exit"], 113)  # next open after the close gave back over half


if __name__ == "__main__":
    unittest.main()
