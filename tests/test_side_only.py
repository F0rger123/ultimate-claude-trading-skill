import unittest

from tradedesk.lab import phrase
from tradedesk.market import Market
from tradedesk.strategies import MTFQuick


class SideOnly(unittest.TestCase):
    def test_gate_blocks_only_the_other_side(self):
        m = Market([(i * 300, 100.0, 101.0, 99.0, 100.0, 1.0) for i in range(600)])
        for only, want in ((None, (True, True)), (1, (True, False)), (-1, (False, True))):
            s = MTFQuick(m, **({"side_only": only} if only else {}))
            self.assertEqual((s.gates_ok(500, 1, 3600), s.gates_ok(500, -1, 3600)), want)
        self.assertIn("only shorts", phrase("side_only", -1))


if __name__ == "__main__":
    unittest.main()
