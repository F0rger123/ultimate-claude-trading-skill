"""The phone kit: private folder, key, paper only, phone page, code for the phone, fair test (2026-12-30)."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tradedesk import fairtest as FT  # noqa: E402
from tradedesk import imports as IM  # noqa: E402
from tradedesk import kit as K  # noqa: E402
from tradedesk import paper as PA  # noqa: E402
from tradedesk import qr  # noqa: E402
from tradedesk import risk as RK  # noqa: E402
from tradedesk import rules as RU  # noqa: E402
from tradedesk.server import Api, make_handler  # noqa: E402

NOW = 1798600000


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.state = os.path.join(self.dir, "kit")
        K.setup(self.state, NOW)
        self.addCleanup(shutil.rmtree, self.dir, True)


class Setup(Base):
    def test_first_run_makes_a_private_paper_desk(self):
        self.assertGreaterEqual(len(K.token(self.state)), 32)
        r = RK.load_rules(os.path.join(self.state, "rules.json"))
        self.assertFalse(r["live_enabled"])
        self.assertEqual(r["risk_pct"], 0.01)
        ids = [b["id"] for b in PA.roster(self.state)]
        self.assertEqual(len(ids), 5)
        main = next(c for c in PA.CB.specs(self.state) if c.get("main"))
        self.assertEqual((main["id"], main["parts"]), (K.MAIN, ids))

    def test_second_run_changes_nothing(self):
        key = K.token(self.state)
        self.assertFalse(K.setup(self.state, NOW + 999))
        self.assertEqual(K.token(self.state), key)

    def test_two_kits_get_different_keys(self):
        other = os.path.join(self.dir, "other")
        K.setup(other, NOW)
        self.assertNotEqual(K.token(other), K.token(self.state))

    def test_a_folder_with_other_things_is_refused(self):
        d = os.path.join(self.dir, "photos")
        os.makedirs(d)
        open(os.path.join(d, "x.jpg"), "w").close()
        with self.assertRaises(SystemExit):
            K.setup(d, NOW)
        self.assertEqual(os.listdir(d), ["x.jpg"])

    def test_every_strategy_on_the_shelf_can_run(self):
        for b in K.library():
            self.assertIn(b["cls"], PA.REGISTRY)
            if b["cls"] == "rules":
                RU.validate(b["params"]["rules"], 3600)
            self.assertTrue(b.get("tests") or b.get("honest"))  # nothing is offered without its test results

    def test_the_kit_has_no_way_to_a_broker(self):
        with open(K.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("broker_coinbase", src)
        self.assertNotIn("import desk", src)

    def test_turning_strategies_on_and_off(self):
        with mock.patch.object(K, "_fast_ready", return_value=False):  # its 5-minute prices are not here yet
            self.assertTrue(K.add(self.state, "pb_mtf_st14", NOW)["waiting"])
        self.assertNotIn("pb_mtf_st14", [b["id"] for b in PA.roster(self.state)])
        self.assertEqual([b["id"] for b in K.shelf(self.state) if b["waiting"]], ["pb_mtf_st14"])
        K.stop(self.state, "pb_mtf_st14")
        self.assertFalse(any(b["waiting"] for b in K.shelf(self.state)))
        ready = mock.patch.object(K, "_fast_ready", return_value=True)
        ready.start()
        self.addCleanup(ready.stop)
        K.add(self.state, "pb_mtf_st14", NOW)
        self.assertIn("pb_mtf_st14", [b["id"] for b in PA.roster(self.state)])
        with self.assertRaises(ValueError):
            K.add(self.state, "pb_mtf_st14")
        K.stop(self.state, "pb_mtf_st14")
        self.assertNotIn("pb_mtf_st14", [b["id"] for b in PA.roster(self.state)])
        with self.assertRaises(ValueError):
            K.stop(self.state, "pb_4h_atr_trailing_trend")  # Best five needs it
        with self.assertRaises(ValueError):
            K.add(self.state, "../../etc")


class Web(Base):
    def setUp(self):
        Base.setUp(self)
        keeper = mock.Mock()
        keeper.status.return_value = {"busy": "", "error": None}
        self.api = Api(self.state, keeper)
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.api, K.token(self.state)))
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.api.j.db.close)
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)

    def call(self, path, key=True, body=None):
        q = urllib.request.Request("http://127.0.0.1:%d%s" % (self.http.server_port, path), data=None if body is None else json.dumps(body).encode(),
                                   headers={"Authorization": "Bearer " + K.token(self.state)} if key else {})
        try:
            with urllib.request.urlopen(q, timeout=10) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read(), e.headers

    def test_page_is_open_but_every_answer_needs_the_key(self):
        for p in ("/", "/app.js", "/app.css", "/icon.png", "/apple-touch-icon.png"):
            code, b, h = self.call(p, key=False)
            self.assertEqual(code, 200)
            self.assertNotIn(K.token(self.state).encode(), b)
            self.assertIn("default-src 'none'", h["Content-Security-Policy"])
        for p in ("/api/kit", "/api/phone", "/api/fair", "/api/accounts", "/api/imports", "/web/app.js", "/../kit.json"):
            self.assertEqual(self.call(p, key=False)[0], 401)
        self.assertEqual(self.call("/api/kit/add", key=False, body={"id": "pb_mtf_st14"})[0], 401)

    def test_live_trading_cannot_be_unlocked(self):
        code, _, _ = self.call("/api/rules", body={"rules": {"live_enabled": True}, "confirm": "I understand real money is at risk"})
        self.assertEqual(code, 400)
        self.assertFalse(RK.load_rules(os.path.join(self.state, "rules.json"))["live_enabled"])

    def test_phone_code_holds_the_link(self):
        self.assertIsNone(json.loads(self.call("/api/phone")[1])["link"])
        k = K.info(self.state)
        k["phone"] = "http://my-pc.tail1234.ts.net:8788"
        K._put(os.path.join(self.state, "kit.json"), k)
        d = json.loads(self.call("/api/phone")[1])
        self.assertEqual(d["link"], "http://my-pc.tail1234.ts.net:8788/#k=" + K.token(self.state))
        self.assertEqual(d["qr"], ["".join(map(str, r)) for r in qr.matrix(d["link"])])

    def test_a_normal_desk_has_no_kit_buttons(self):
        self.api.keeper = None
        self.assertEqual(json.loads(self.call("/api/kit")[1]), {"kit": False})
        self.assertEqual(self.call("/api/phone")[0], 404)
        self.assertEqual(self.call("/api/kit/add", body={"id": "pb_mtf_st14"})[0], 404)


class Phone(unittest.TestCase):
    def link(self, *answers):
        with mock.patch.object(K, "_tailscale", return_value="ts"), mock.patch.object(K, "_run", side_effect=answers) as run:
            return K.phone_link(8788), run

    def test_link_from_tailscale(self):
        me = json.dumps({"BackendState": "Running", "Self": {"DNSName": "my-pc.tail1234.ts.net."}})
        (url, _), run = self.link((0, me), (0, ""))
        self.assertEqual(url, "http://my-pc.tail1234.ts.net:8788")
        self.assertIn("serve", run.call_args[0][0])  # private to the owner's devices; never "funnel", which is public
        self.assertNotIn("funnel", run.call_args[0][0])

    def test_plain_help_when_something_is_missing(self):
        with mock.patch.object(K, "_tailscale", return_value=None):
            self.assertIn("Install Tailscale", K.phone_link(8788)[1])
        self.assertIn("not signed in", self.link((0, json.dumps({"BackendState": "NeedsLogin"})))[0][1])
        me = json.dumps({"BackendState": "Running", "Self": {"DNSName": "a.b."}})
        self.assertIn("https://login.tailscale.com/f/serve?x=1", self.link((0, me), (1, "To enable, visit:\n https://login.tailscale.com/f/serve?x=1\n"))[0][1])


class Codes(unittest.TestCase):
    def test_known_code(self):
        m = qr.matrix("http://a.b/#k=0123456789")
        self.assertEqual(len(m), 25)
        self.assertEqual("".join(map(str, m[0][:8])), "11111110")
        self.assertEqual("".join(map(str, m[6][:9])), "111111101"[:9])  # finder edge, then the timing line
        with self.assertRaises(ValueError):
            qr.matrix("x" * 231)

    def test_error_words(self):
        # worked example from the QR standard's tutorials: version 1-M "HELLO WORLD"
        d = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
        self.assertEqual(qr._ec(d, 10), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])


def result(**kw):
    s = {w: {"yearly": 20.0, "trades": 100, "beats_random": 99.0, "nudged": {"made_money": 20, "of": 20, "middle": 18.0}} for w in FT.SETS}
    for k, v in kw.items():
        w, f = k.split("_", 1)
        s[w] = dict(s[w], **{f: v})
    return FT.judge(s)


class Fair(unittest.TestCase):
    def test_verdicts(self):
        self.assertEqual(result()["verdict"], "strong")
        self.assertEqual(result(old_beats_random=80.0)["verdict"], "promising")
        self.assertEqual(result(other_yearly=-3.0)["verdict"], "failed")
        self.assertEqual(result(main_yearly=9.0)["verdict"], "failed")  # under the desk's 15% bar
        self.assertEqual(result(main_trades=12)["verdict"], "failed")

    def test_nudging_moves_numbers_and_keeps_the_rest(self):
        c = IM.check({"name": "x", "cadence": "slow", "filters": {"adx_min": 20, "weekday_only": 1}, "rules": {
            "tf": "1h", "long": ["close > ema(200)@4h[1]", "volume > volume_sma(20)*1.5", "supertrend(10,3) > 0"], "exit_long": ["rsi(14) > 70"], "stop_atr": 2}})
        p = FT.nudge(c, lambda: 1.25)["params"]
        self.assertEqual(p["rules"]["long"], ["close > ema(250)@4h[1]", "volume > volume_sma(25)*1.875", "supertrend(12,3.75) > 0"])
        self.assertEqual((p["rules"]["exit_long"], p["rules"]["stop_atr"], p["rules"]["tf"]), (["rsi(18) > 87.5"], 2.5, "1h"))
        self.assertEqual((p["adx_min"], p["weekday_only"]), (25, 1))
        RU.validate(p["rules"], 3600)
        same = FT.nudge(c, lambda: 1.0)["params"]["rules"]
        self.assertEqual(same["long"][0], c["params"]["rules"]["long"][0])

    def test_years_do_not_overlap(self):
        end = FT.month_end(NOW)
        w = [FT.window("old", y, end) for y in (3, 2, 1, 0)] + [FT.window("main", y, end) for y in (3, 2, 1, 0)]
        for a, b in zip(w, w[1:]):
            self.assertEqual(a[1], b[0])
        self.assertEqual(w[-1][1], end)

    def test_yearly_joins_the_years(self):
        self.assertEqual(FT.yearly([[1.0, 1.1], [0.55, 1.0]]), (4.9, 45.0))

    def test_luck_sees_skill_and_sees_none(self):
        """Trades placed on the exact days that rise beat random dates; the same trades a week off do not."""
        end, gran, h = 1796083200, 3600, 3600
        a, z = FT.window("main", 3, end)[0], FT.window("main", 0, end)[1]
        price, bars, jump = 100.0, [], 0
        for k, t in enumerate(range(a, z, h)):
            jump = k % 700
            price *= 1.002 if jump < 24 else 0.99993
            bars.append((t, price, price, price, price, 1.0))
        with mock.patch.object(FT, "bars", return_value=bars):
            good = [("BTC", 1, a + k * h, a + (k + 24) * h, 1.0, True) for k in range(700, 34000, 700)]
            bad = [("BTC", 1, a + (k + 200) * h, a + (k + 224) * h, 1.0, False) for k in range(700, 34000, 700)]
            self.assertGreater(FT.luck("main", end, gran, good, .0016, runs=200)[0], 95)
            self.assertLess(FT.luck("main", end, gran, bad, .0016, runs=200)[0], 60)

    def test_phone_can_only_ask_for_real_strategies(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        s = os.path.join(d, "k")
        K.setup(s, NOW)
        FT.ask(s, "pb_4h_atr_trailing_trend", spawn=False)
        self.assertEqual(FT.listing(s)["tests"][0]["status"], "queued")
        for bad in ("pb_nope", "../x", "imp_x", ""):
            with self.assertRaises(ValueError):
                FT.ask(s, bad, spawn=False)


if __name__ == "__main__":
    unittest.main()
