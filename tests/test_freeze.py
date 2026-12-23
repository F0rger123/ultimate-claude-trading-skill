import json
import os
import tempfile
import unittest

from tradedesk import freeze as FZ
from tradedesk import paper as PA


class Freeze(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "paper"))
        base = {"cls": "mtf_quick", "mode": "perp", "equity": 10000.0, "cadence": "fast"}
        self.books = [dict(base, id="pb_a", name="A", params={"adx_min": 30}),
                      dict(base, id="pb_b", name="B", params={"adx_min": 20}, stop_streak=2)]
        PA.save_roster(self.d, self.books)
        FZ.freeze(self.d, "pb_a", now=1000000)

    def test_settings_are_locked_but_accounts_can_retire_or_join(self):
        PA.save_roster(self.d, PA.roster(self.d))
        PA.save_roster(self.d, self.books[:1] + [dict(self.books[0], id="pb_new", params={"adx_min": 5})])
        for bad in (dict(self.books[0], params={"adx_min": 25}), dict(self.books[1], stop_streak=3)):
            with self.assertRaises(ValueError):
                PA.save_roster(self.d, [bad])
        self.assertEqual(len(PA.roster(self.d)), 2)

    def test_freeze_is_written_once(self):
        with self.assertRaises(ValueError):
            FZ.freeze(self.d, "pb_b")
        with open(FZ.path(self.d), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["main"], "pb_a")

    def test_later_accounts_get_their_own_freeze(self):
        new = dict(self.books[0], id="pb_c", name="C", params={"side_only": -1})
        PA.save_roster(self.d, self.books + [new])
        FZ.freeze(self.d, "pb_c", now=2000000, tag="shorts", ids={"pb_c"})
        self.assertEqual(FZ.tags(self.d), ["shorts", ""])
        self.assertEqual(list(FZ.load(self.d, "shorts")["books"]), ["pb_c"])
        self.assertEqual(FZ.load(self.d)["main"], "pb_a")
        for bad in (dict(new, params={}), dict(self.books[0], params={})):  # both freezes still hold
            with self.assertRaises(ValueError):
                PA.save_roster(self.d, [bad])


if __name__ == "__main__":
    unittest.main()
