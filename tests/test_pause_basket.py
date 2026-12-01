"""Sideways pause (stop streak) and the basket account (2026-12-01)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tradedesk import basket as BK  # noqa: E402
from tradedesk import paper as PA  # noqa: E402
from tradedesk import portfolio as P  # noqa: E402
from tradedesk.market import Market  # noqa: E402
from tests.test_portfolio import ZERO, Script, bars  # noqa: E402

H = 3600


def stopped_market():
    # a long that fills at 100 is stopped every time price drops to 90
    return Market(bars([100, 100, 100, 90, 100, 100, 90, 100, 100, 90, 100, 100]), "BTC", H)


def plan():
    return {i: {"side": 1, "stop": 95.0, "target": None} for i in (1, 4, 7)}


class StopStreak(unittest.TestCase):
    def run_it(self, **kw):
        m = stopped_market()
        cfg = P.Config("perp", equity=1000, risk=0.01, pos_lev=5, gross_lev=5, costs=ZERO, contracts={}, **kw)
        return P.run({"BTC": m}, {"BTC": [Script(m, plan())]}, cfg)

    def test_off_by_default(self):
        self.assertEqual(len(self.run_it()["trades"]), 3)

    def test_pauses_after_streak(self):
        r = self.run_it(stop_streak=2, streak_pause_s=10 * H)
        self.assertEqual(len(r["trades"]), 2)  # the third entry falls inside the pause
        self.assertTrue(any(e[1] == "pause" for e in r["events"]))
        self.assertTrue(any("paused after 2 stops" in e[3] for e in r["events"] if e[1] == "skip"))

    def test_pause_expires(self):
        self.assertEqual(len(self.run_it(stop_streak=2, streak_pause_s=1 * H)["trades"]), 3)

    def test_paper_cfg_reads_book(self):
        cfg = PA._cfg({"mode": "perp", "equity": 1000.0, "stop_streak": 3, "streak_pause_h": 12})
        self.assertEqual((cfg.stop_streak, cfg.streak_pause_s), (3, 12 * H))
        self.assertIsNone(PA._cfg({"mode": "perp", "equity": 1000.0}).stop_streak)


class A(Script):
    id = "t_a"


class B(Script):
    id = "t_b"


class BasketTest(unittest.TestCase):
    def test_first_signal_opens_and_its_exit_closes(self):
        m = Market(bars([100] * 12), "BTC", H)
        reg = dict(PA.REGISTRY, t_a=A, t_b=B)
        sig = {"side": 1, "stop": 90.0, "target": None}
        members = [["t_a", {"plan": {1: sig}, "exits": [4]}], ["t_b", {"plan": {1: sig, 6: sig}, "exits": [8]}]]
        with mock.patch.object(PA, "REGISTRY", reg):
            bk = BK.Basket(m, members=members)
        cfg = P.Config("perp", equity=1000, risk=0.01, pos_lev=5, gross_lev=5, costs=ZERO, contracts={})
        r = P.run({"BTC": m}, {"BTC": [bk]}, cfg)
        self.assertEqual(len(r["trades"]), 2)
        self.assertEqual([t["feat"]["member"] for t in r["trades"]], [0, 1])
        self.assertEqual(r["trades"][0]["t1"], m.b.t[5])  # member A's exit at bar 4 fills at bar 5's open

    def test_basket_is_registered(self):
        self.assertIs(PA.REGISTRY["basket"], BK.Basket)


if __name__ == "__main__":
    unittest.main()
