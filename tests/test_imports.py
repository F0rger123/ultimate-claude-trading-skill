"""Imported strategies: rule parsing, checks, the S&P bar and the owner-only start (2026-12-03)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tradedesk import imports as IM  # noqa: E402
from tradedesk import paper as PA  # noqa: E402
from tradedesk import portfolio as P  # noqa: E402
from tradedesk import rules as RU  # noqa: E402
from tradedesk.market import Market  # noqa: E402
from tests.test_portfolio import ZERO, bars  # noqa: E402

H = 3600
RULES = {"tf": "1h", "long": ["close crosses_above sma(3)"], "exit_long": ["close < sma(3)"], "stop_atr": 2}


class Parse(unittest.TestCase):
    def test_values(self):
        v = RU.parse_value("ema(50)@4h[1]*1.02")
        self.assertEqual((v["name"], v["args"], v["tf"], v["shift"], v["mult"]), ("ema", (50,), 14400, 1, 1.02))
        self.assertEqual(RU.parse_value("30"), 30.0)
        self.assertEqual(RU.parse_value("macd_hist")["args"], (12, 26, 9))

    def test_bad_inputs_say_why(self):
        for bad in ("foo(3)", "ema(0)", "ema(50)@3h", "__import__('os')"):
            with self.assertRaises(ValueError):
                RU.parse_value(bad)
        with self.assertRaises(ValueError):
            RU.parse_cond("rsi(14) is high")

    def test_stop_is_required(self):
        with self.assertRaises(ValueError):
            RU.validate({"tf": "1h", "long": ["close > ema(20)"]}, 3600)

    def test_fast_timeframe_needs_fast_cadence(self):
        with self.assertRaises(ValueError):
            RU.validate(dict(RULES, tf="5m"), 3600)


class Trades(unittest.TestCase):
    def test_rule_strategy_enters_and_exits(self):
        closes = [110 - k for k in range(20)] + [95, 100, 104, 108, 112, 105, 100, 96, 95, 94]
        m = Market(bars(closes), "BTC", H)
        st = RU.RuleStrategy(m, rules=RU.validate(RULES, 3600))
        cfg = P.Config("perp", equity=1000, risk=0.01, pos_lev=5, gross_lev=5, costs=ZERO, contracts={})
        r = P.run({"BTC": m}, {"BTC": [st]}, cfg, close_at_end=True)
        self.assertGreaterEqual(len(r["trades"]), 1)
        self.assertEqual(r["trades"][0]["side"], 1)
        self.assertEqual((r["trades"][0]["entry"], r["trades"][0]["why"]), (100.0, "signal"))  # exit rule, not the stop


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "paper"))
        PA.save_roster(self.dir, [])

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_submit_checks_each_spec(self):
        out = IM.submit(self.dir, {"strategies": [
            {"name": "RSI dip", "cadence": "slow", "rules": RULES},
            {"name": "No stop", "rules": {"tf": "1h", "long": ["close > ema(20)"]}},
            {"name": "Tuned donchian", "base": "donchian_4h", "params": {"n": 55}, "filters": {"adx_min": 25}},
            {"name": "Bad base", "base": "nope"},
        ]}, spawn=False)
        self.assertEqual([a["name"] for a in out["added"]], ["RSI dip", "Tuned donchian"])
        self.assertEqual(len(out["refused"]), 2)
        self.assertIn("stop", out["refused"][0]["error"])

    def test_only_a_passed_import_starts_and_it_joins_the_roster(self):
        iid = IM.submit(self.dir, {"name": "RSI dip", "cadence": "slow", "rules": RULES}, spawn=False)["added"][0]["id"]
        with self.assertRaises(ValueError):
            IM.start(self.dir, iid)  # not tested yet
        rec = IM.load(self.dir, iid)
        rec.update(status="failed", result={"y1": {"ret": 12}, "y0": {"ret": 8}, "yearly": 9.9, "passed": False})
        IM._save(self.dir, rec)
        with self.assertRaises(ValueError):
            IM.start(self.dir, iid)  # below the S&P bar
        rec.update(status="passed", result={"y1": {"ret": 40}, "y0": {"ret": 20}, "yearly": 28.5, "passed": True})
        IM._save(self.dir, rec)
        out = IM.start(self.dir, iid)
        ro = PA.roster(self.dir)
        self.assertEqual([b["id"] for b in ro], [out["account"]])
        self.assertEqual(ro[0]["category"], "Imported")
        self.assertIn("Long when", ro[0]["explain"]["entry"])
        with self.assertRaises(ValueError):
            IM.start(self.dir, iid)  # already started

    def test_bar_is_the_sp_bar(self):
        c = IM.check({"name": "x", "cadence": "slow", "rules": RULES})
        m = {"BTC": Market(bars([100 + (k % 7) for k in range(300)]), "BTC", H)}
        res = IM.test_one(c, m, m["BTC"].b.t[-1] + H)
        self.assertEqual(res["bar"], 15.0)
        self.assertEqual(res["passed"], res["yearly"] >= 15.0)

    def test_catalog_lists_engine_strategies(self):
        cat = IM.catalog()
        ids = {s["id"] for s in cat["strategies"]}
        self.assertIn("donchian_4h", ids)
        self.assertNotIn("rules", ids)
        json.dumps(cat)


if __name__ == "__main__":
    unittest.main()
