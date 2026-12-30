import json
import math
import os
import tempfile
import unittest
from unittest import mock

from tradedesk import nearhigh as NH
from tradedesk import paper as PA
from tradedesk import premium as PR
from tradedesk.market import Market

DAY = 86400
D0 = 20000


def write_premium(root, vals):
    import gzip
    with gzip.open(PR.path(root), "wt", encoding="utf-8") as f:
        f.writelines("%d,%s\n" % (D0 + i, v) for i, v in enumerate(vals))


class PremiumTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_signal_is_used_from_the_next_day_only(self):
        write_premium(self.root, [0.0] * 62 + [5.0] * 3)
        s = PR.signals(self.root, 3, 60)
        self.assertFalse(s[D0 + 62])       # known after day 61, before the jump
        self.assertTrue(s[D0 + 63])        # the first day after the jump
        self.assertNotIn(D0 + 66, s)       # nothing beyond the last reading + 1

    def test_missing_days_give_no_signal(self):
        write_premium(self.root, [0.0] * 60 + [5.0] * 3)
        p = PR.load(self.root)
        del p[D0 + 61]
        with mock.patch.object(PR, "load", return_value=p):
            s = PR.signals(self.root, 3, 60)
        self.assertNotIn(D0 + 62, s)

    def test_buys_an_hour_after_the_day_and_leaves_when_it_fades(self):
        write_premium(self.root, [0.0] * 60 + [5.0] * 4 + [-9.0] * 6)
        bars = [((D0 + 40) * DAY + 3600 * k, 100.0, 101.0, 99.0, 100.0, 1.0) for k in range(24 * 30)]
        m = Market(bars, "BTC", 3600)
        with mock.patch.object(PR.USPremium, "root", self.root):
            s = PR.USPremium(m)
        ent = [m.b.t[i] for i in range(len(bars)) if s.entry(i)]
        self.assertTrue(ent)
        self.assertTrue(all((t + 3600) % DAY == 3600 for t in ent))
        self.assertEqual(ent[0], (D0 + 61) * DAY)
        out = [m.b.t[i] for i in range(len(bars)) if s.exit(i, {"side": 1, "i0": 0})]
        self.assertEqual(out[0], (D0 + 66) * DAY)
        e = s.entry(m.b.t.index(ent[0]))
        self.assertEqual(e["side"], 1)
        self.assertAlmostEqual(e["stop"], 100.0 - 1.5 * 2.0, places=6)

    def test_refresh_combines_the_three_prices(self):
        now = PR.FIRST + 5 * DAY + 7200
        days = range(PR.FIRST // DAY, now // DAY)
        with mock.patch.object(PR.D, "fetch_spot", return_value=[(d * DAY, 1, 1, 1, 101.0, 1) for d in days]), \
                mock.patch.object(PR, "_closes", side_effect=lambda s, a, z: {d: 100.0 if s == "BTCUSDT" else 1.0 for d in days}):
            self.assertEqual(PR.refresh(self.root, now), 5)
            self.assertEqual(PR.refresh(self.root, now), 0)
        self.assertAlmostEqual(PR.load(self.root)[PR.FIRST // DAY], 100.0)


def market(n_days=140, n=12, crash=None):
    """n coins; coin k drifts by k-dependent steps, so the last ones sit at their high and the first ones far below."""
    out = {}
    for k in range(n):
        rows, px = [], 100.0
        for i in range(n_days):
            o = px
            px *= 1 + (k - (n - 1) / 2) * .002 + .004 * math.sin(i * (k + 1))
            hi, lo = max(o, px) * 1.001, min(o, px) * .999
            if crash and (k, i) == crash:
                hi = o * 2
            rows.append((D0 + i, o, hi, lo, px, 1e6))
        out["C%dX" % k] = rows
    return out


class NearHighTest(unittest.TestCase):
    def run_it(self, data, days=139, **kw):
        start, now = (D0 + 100) * DAY + 18000, (D0 + days) * DAY + 3600
        months = {m: list(data) for m in range(NH.month_of(start), now + 1, NH.MONTH)}
        return NH.play(data, months, start, now, dict(NH.NearHigh.defaults, **kw.pop("p", {})), 10000.0, **kw)

    def test_buys_the_strong_and_shorts_the_weak_and_adds_up(self):
        r = self.run_it(market())
        side = {x["sym"]: x["side"] for x in r["open"]}
        self.assertEqual({s for s, v in side.items() if v == 1} & {"C%dX" % k for k in range(6)}, set())
        self.assertEqual({s for s, v in side.items() if v == -1}, {"C0X", "C1X", "C2X", "C3X"})
        self.assertEqual(sorted(side.values()), [-1] * 4 + [1] * 4)
        self.assertAlmostEqual(r["curve"][-1][1] - 10000.0, sum(x["pnl"] for x in r["trades"]) + sum(x["unrealized"] for x in r["open"]), places=6)
        first = [x for x in r["trades"] + r["open"] if x["t0"] == (D0 + 101) * DAY]
        self.assertLessEqual(sum(x["qty"] * x["entry"] for x in first), 7000.01)
        self.assertGreater(r["curve"][-1][1], 10000.0)

    def test_never_uses_later_prices(self):
        a, b = market(140), market(140)
        for rows in b.values():
            for i in range(121, 140):
                d, o, h, l, c, v = rows[i]
                rows[i] = (d, o * 3, h * 3, l * 3, c * 3, v)
        cut = (D0 + 121) * DAY
        x, y = self.run_it(a), self.run_it(b)
        self.assertEqual([p for p in x["curve"] if p[0] <= cut], [p for p in y["curve"] if p[0] <= cut])

    def test_stop_and_kill_switch(self):
        r = self.run_it(market(crash=(0, 110)))
        s = [x for x in r["trades"] if x["why"] == "stop"]
        self.assertEqual([x["sym"] for x in s], ["C0X"])
        self.assertAlmostEqual(s[0]["exit"], s[0]["entry"] * 1.35, places=6)
        k = self.run_it(market(), kill_at=(D0 + 120) * DAY)
        self.assertFalse(k["open"])
        self.assertTrue(all(x["t0"] < (D0 + 120) * DAY for x in k["trades"]))

    def test_a_coin_taken_off_the_exchange_is_closed(self):
        data = market()
        data["C11X"] = data["C11X"][:115]
        r = self.run_it(data)
        self.assertEqual([x["why"] for x in r["trades"] if x["sym"] == "C11X"][-1], "delisted")
        self.assertNotIn("C11X", {x["sym"] for x in r["open"]})

    def test_what_counts_as_a_coin(self):
        self.assertTrue(all(map(NH.is_coin, ("BTC", "PEPE", "1000SATS", "JUP"))))
        self.assertFalse(any(map(NH.is_coin, ("USDC", "BTCUP", "ETHBULL", "FDUSD", "\u5e01"))))
        self.assertTrue(NH.is_stock("NVDAB") and not NH.is_stock("SHIB") and not NH.is_stock("BNB"))

    def test_charts_use_binance_for_the_extra_coins_only(self):
        from tradedesk import livechart as LC
        got = []

        def get(url, timeout=6):
            got.append(url)
            return [[1700000000000, "1", "2", "0.5", "1.5", "9"]] if "klines" in url else {"price": "0.25"}
        with mock.patch.object(LC, "_get", side_effect=get), mock.patch.object(LC, "_PRICE", {}):
            self.assertEqual(LC._fetch("TRX", 3600, 1700000000, 1700003600), [(1700000000, 1.0, 2.0, 0.5, 1.5, 9.0)])
            self.assertEqual(LC.price("TRX"), 0.25)
            LC.price("BTC")
            self.assertRaises(ValueError, LC.price, "../x")
        self.assertIn("coinbase", got[-1])
        self.assertTrue(all("binance" in u for u in got[:-1]))

    def test_desk_runs_it_and_survives_when_binance_is_down(self):
        class J:
            rows = []

            def event(self, *a):
                self.rows.append(a)
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "paper"))
            spec = {"id": "pb_near", "name": "Near", "mode": "perp", "equity": 10000.0, "cadence": "slow", "cls": "near_high", "params": {}}
            with open(os.path.join(d, "paper", "roster.json"), "w") as f:
                json.dump([spec], f)
            now, j = (D0 + 139) * DAY + 3600, J()
            with open(os.path.join(d, "paper", "start.json"), "w") as f:
                json.dump({"start": (D0 + 100) * DAY, "books": {}, "backfill_v": 1}, f)
            r = self.run_it(market())
            with mock.patch.object(PA, "_markets", return_value=({}, [])), mock.patch.object(PA, "rebuild", return_value={}):
                with mock.patch.object(NH.NearHigh, "replay", side_effect=RuntimeError("down")):
                    PA.update(d, j, {}, now=now, fetch=True)
                self.assertIsNone(PA.load_book(d, "pb_near"))
                self.assertIn("not updated", j.rows[-1][1])
                with mock.patch.object(NH.NearHigh, "replay", return_value=r):
                    PA.update(d, j, {}, now=now, fetch=True)
            bk = PA.load_book(d, "pb_near")
            self.assertEqual(len(bk["open"]), 8)
            self.assertTrue(bk["own_rules_only"])


if __name__ == "__main__":
    unittest.main()
