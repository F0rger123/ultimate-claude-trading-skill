"""Phone alerts: big trades alert once, sister accounts merge, old trades never flood, weekly summary
leaves retired accounts out of the totals."""
import json
import os
import shutil
import tempfile
import unittest

from tradedesk import alerts as AL
from tradedesk import paper as PA
from tradedesk import rotation as R

DAY = 86400


class AlertsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "paper"))
        self.now = R.slot(1794700000) + 4 * 3600  # Monday, after the shake-up slot and the wait
        self.ids = [b["id"] for b in PA.BOOKS[:3]]
        for i in self.ids:
            self.book(i, trades=[], open_=[])

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def book(self, bid, trades, open_, start=None, eq=1000.0, curve=None):
        start = start or self.now - 20 * DAY
        bk = {"id": bid, "name": "Acct " + bid, "start": start, "start_equity": 1000.0, "equity": eq, "pnl": eq - 1000,
              "open": open_, "trades": trades, "curve": curve or [[start, 1000.0], [self.now - 60, eq]],
              "cadence": "slow", "mode": "perp"}
        with open(os.path.join(self.dir, "paper", bid + ".json"), "w") as f:
            json.dump(bk, f)

    @staticmethod
    def trade(pnl, t0, t1, sym="BTC", side=1, why="signal"):
        return {"sym": sym, "side": side, "t0": t0, "t1": t1, "entry": 100.0, "exit": 110.0, "stop": 95.0,
                "qty": 1.0, "pnl": pnl, "fees": 1.0, "why": why, "R": pnl / 10}

    def test_first_scan_only_remembers(self):
        self.book(self.ids[0], [self.trade(50, self.now - 7200, self.now - 600)], [])
        self.assertEqual(AL.scan(self.dir, self.now), [])
        self.assertEqual(AL.scan(self.dir, self.now + 60), [])

    def test_big_win_alerts_once_and_sisters_merge(self):
        AL.scan(self.dir, self.now)
        t = self.trade(40, self.now - 7200, self.now - 300)  # +4% of a $1,000 account
        self.book(self.ids[0], [t], [])
        self.book(self.ids[1], [dict(t, pnl=30)], [])
        self.book(self.ids[2], [self.trade(5, self.now - 7200, self.now - 300, sym="ETH")], [])  # small: no alert
        made = AL.scan(self.dir, self.now + 60)
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0]["kind"], "win")
        self.assertEqual(len(made[0]["accounts"]), 2)
        self.assertIn("sister account", made[0]["body"])
        self.assertEqual(AL.scan(self.dir, self.now + 120), [])
        self.assertEqual(AL.since(self.dir, 0)["latest"], made[0]["id"])

    def test_loss_running_and_old_trades(self):
        AL.scan(self.dir, self.now)
        old = self.trade(-50, self.now - 30 * 3600, self.now - 20 * 3600)  # closed 20 h ago: never alerts
        loss = self.trade(-15, self.now - 3600, self.now - 120, sym="SOL", why="stop_gap")
        run = {"sym": "ETH", "side": -1, "t0": self.now - 3600, "entry": 100.0, "stop": 104.0, "qty": 1.0,
               "unrealized": 30.0, "risk_usd": 10.0, "fees": 1.0}
        self.book(self.ids[0], [old, loss], [run])
        kinds = sorted(a["kind"] for a in AL.scan(self.dir, self.now + 60))
        self.assertEqual(kinds, ["loss", "running"])
        self.assertEqual(AL.scan(self.dir, self.now + 120), [])  # the running alert fires once per trade

    def test_weekly_excludes_retired_and_runs_once(self):
        wk0 = R.slot(self.now) - 7 * DAY
        self.book(self.ids[0], [self.trade(20, wk0 + 3600, wk0 + 7200)], [], eq=1020.0,
                  curve=[[wk0 - DAY, 1000.0], [wk0 + 7200, 1020.0]])
        d = os.path.join(self.dir, "paper", "retired")
        os.makedirs(d)
        with open(os.path.join(d, "pb_gone.json"), "w") as f:
            json.dump({"id": "pb_gone", "name": "Gone", "pnl": -300.0, "retired": wk0 + DAY, "retired_reason": "cut"}, f)
        rep = AL.maybe_weekly(self.dir, self.now)
        self.assertIsNotNone(rep)
        self.assertAlmostEqual(rep["change"], 20.0)  # the retired account's -$300 is not in the total
        self.assertEqual(rep["retired_this_week"][0]["name"], "Gone")
        self.assertEqual(rep["trades"], 1)
        self.assertIsNone(AL.maybe_weekly(self.dir, self.now + 600))
        self.assertEqual([a["kind"] for a in AL.load(self.dir)["items"]], ["weekly"])

    def test_weekly_waits_for_the_shakeup(self):
        self.assertIsNone(AL.maybe_weekly(self.dir, R.slot(self.now) + 600))


if __name__ == "__main__":
    unittest.main()
