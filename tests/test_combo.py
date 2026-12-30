import json
import os
import tempfile
import unittest

from tradedesk import paper as PA


def trade(sym, t0, t1, pnl, qty=1.0, stop=90.0, exit_=110.0):
    return {"sym": sym, "side": 1, "t0": t0, "t1": t1, "entry": 100.0, "exit": exit_, "stop": stop, "qty": qty, "gross": pnl + 1.0,
            "fees": 1.0, "funding": 0.0, "pnl": pnl, "R": pnl / 10.0, "risk_usd": 10.0, "hours": 1.0, "why": "signal"}


def book(i, trades, curve, start=1000.0):
    return {"id": i, "name": i, "mode": "perp", "cadence": "slow", "start": 1794207600, "start_equity": start, "equity": curve[-1][1],
            "pnl": curve[-1][1] - start, "updated": 1794300000, "closed": len(trades), "open": [], "stale": [], "curve": curve,
            "trades": trades, "note": ""}


class ComboTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        os.makedirs(os.path.join(self.dir, "paper", "retired"))
        t = 1794207600
        self.t = t
        a = book("pb_a", [trade("BTC", t, t + 3600, 100.0), trade("ETH", t, t + 7200, 50.0)], [[t, 1000.0], [t + 3600, 1100.0], [t + 7200, 1150.0]])
        b = book("pb_b", [trade("BTC", t, t + 3600, 200.0, qty=2.0)], [[t, 2000.0], [t + 3600, 2200.0]], 2000.0)
        for x in (a, b):
            self.write(x["id"] + ".json", x)
        self.write("roster.json", [{"id": i, "name": i, "mode": "perp", "equity": 10000.0, "cadence": "slow", "cls": "mtf_quick"} for i in ("pb_a", "pb_b")])
        self.write("combos.json", [{"id": "pb_best", "name": "Best", "equity": 50000, "parts": ["pb_a", "pb_b"], "note": "n"}])

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, x):
        with open(os.path.join(self.dir, "paper", name), "w", encoding="utf-8") as f:
            json.dump(x, f)

    def test_budget_is_split_evenly_and_adds_up(self):
        c = PA.load_book(self.dir, "pb_best")
        self.assertAlmostEqual(c["equity"], 25000 * 1.15 + 25000 * 1.10)  # +15% and +10%
        self.assertAlmostEqual(c["curve"][0][1], 50000)
        self.assertAlmostEqual(c["curve"][-1][1], c["equity"])
        self.assertAlmostEqual(sum(x["pnl"] for x in c["trades"]), c["pnl"])

    def test_same_trade_is_shown_once(self):
        c = PA.load_book(self.dir, "pb_best")
        self.assertEqual(len(c["trades"]), 2)
        btc = next(x for x in c["trades"] if x["sym"] == "BTC")
        self.assertAlmostEqual(btc["qty"], 25 + 25)
        self.assertAlmostEqual(btc["pnl"], 2500 + 2500)

    def test_never_counted_in_the_desk_total(self):
        self.assertEqual([a["id"] for a in PA.accounts(self.dir)], ["pb_a", "pb_b"])
        only = PA.accounts(self.dir, PA.CB.specs(self.dir))
        self.assertEqual([a["id"] for a in only], ["pb_best"])

    def test_main_number(self):
        from tradedesk import alerts as AL
        self.assertIsNone(PA.CB.main_id(self.dir))
        self.assertNotIn("main", AL.week_report(self.dir, self.t - 86400, self.t + 86400, self.t + 86400))
        self.write("combos.json", [{"id": "pb_x", "name": "X", "equity": 50000, "parts": ["pb_a"]},
                                   {"id": "pb_best", "name": "Best", "equity": 50000, "parts": ["pb_a", "pb_b"], "main": True}])
        self.assertEqual(PA.CB.main_id(self.dir), "pb_best")
        self.assertEqual([a["main"] for a in PA.accounts(self.dir, PA.CB.specs(self.dir))], [False, True])
        self.assertFalse(any(a["main"] for a in PA.accounts(self.dir)))
        r = AL.week_report(self.dir, self.t - 86400, self.t + 86400, self.t + 86400)
        self.assertAlmostEqual(r["main"]["change"], 6250.0)  # +15% and +10% of $25,000 each
        self.assertEqual((r["main"]["trades"], r["accounts"]), (2, 2))  # watch-only totals stay as they were
        self.assertEqual(PA.account_summary(PA.load_book(self.dir, "pb_best"), False)["strategies_running"], 2)

    def test_detail_page_and_retired_part(self):
        d = PA.account_detail(self.dir, "pb_best")
        self.assertEqual(d["stats"]["closed"], 2)
        before = PA.load_book(self.dir, "pb_best")["equity"]
        PA.retire(self.dir, "pb_b", "test")
        self.assertAlmostEqual(PA.load_book(self.dir, "pb_best")["equity"], before)

    def test_no_setup_file(self):
        os.remove(os.path.join(self.dir, "paper", "combos.json"))
        self.assertIsNone(PA.load_book(self.dir, "pb_best"))
        self.assertEqual(PA.CB.specs(self.dir), [])


if __name__ == "__main__":
    unittest.main()
