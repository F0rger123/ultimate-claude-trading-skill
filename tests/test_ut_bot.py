import random
import unittest

from tradedesk import indicators as I


class UTBot(unittest.TestCase):
    def test_flips_only_when_close_crosses_the_trailing_stop(self):
        c = [100.0 + i for i in range(20)] + [118.5, 118.0, 110.0] + [109.0 - i for i in range(10)]
        h, l = [x + 0.5 for x in c], [x - 0.5 for x in c]
        d = I.ut_bot(h, l, c, 10, 2.0)
        self.assertIsNone(d[8])
        self.assertTrue(all(x == 1 for x in d[9:22]))  # small dips stay above the stop
        self.assertTrue(all(x == -1 for x in d[22:]))

    def test_no_look_ahead(self):
        rng = random.Random(3)
        c = [100.0]
        for _ in range(300):
            c.append(c[-1] + rng.gauss(0, 1))
        h, l = [x + 1 for x in c], [x - 1 for x in c]
        for o in (None, c):
            full = I.ut_bot(h, l, c, 10, 1.0, o)
            cut = I.ut_bot(h[:200], l[:200], c[:200], 10, 1.0, o and o[:200])
            self.assertEqual(full[:200], cut)


if __name__ == "__main__":
    unittest.main()
