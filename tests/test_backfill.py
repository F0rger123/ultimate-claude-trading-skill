import json
import os
import tempfile
import unittest

from tradedesk import paper as PA


class Backfill(unittest.TestCase):
    def test_accounts_start_at_desk_start(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "start.json"), "w") as f:
            json.dump({"start": 1000 * 3600, "books": {"a": 1000 * 3600, "b": 1200 * 3600}}, f)
        active = [{"id": "a", "cadence": "slow"}, {"id": "b", "cadence": "fast"}, {"id": "c", "cadence": "fast"}]
        st = PA._state(d, 1500 * 3600, {}, active)
        self.assertEqual(st["books"], {"a": 1000 * 3600, "b": 1000 * 3600, "c": 1000 * 3600})
        self.assertEqual(st["live"], {"b": 1200 * 3600, "c": 1500 * 3600})
        st = PA._state(d, 1600 * 3600, {}, active[:2])  # c retired; migration does not run twice
        self.assertEqual(st["books"], {"a": 1000 * 3600, "b": 1000 * 3600})
        self.assertEqual(st["live"], {"b": 1200 * 3600})


if __name__ == "__main__":
    unittest.main()
