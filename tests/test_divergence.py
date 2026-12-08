import math
import unittest

from hidden_bullish.divergence import Settings, find_setup, rsi


def build():
    """Synthetic series: drop, bounce, lower price low with higher RSI low."""
    closes = [100.0]
    for _ in range(40):
        closes.append(closes[-1] * 0.99)        # long fall -> low RSI
    # (shape is tuned by search below in the test; see test_scan_history)
    return closes


class RsiTest(unittest.TestCase):
    def test_rsi_bounds_and_trend(self):
        up = [float(i) for i in range(1, 40)]
        self.assertEqual(rsi(up)[-1], 100.0)
        down = [float(i) for i in range(40, 1, -1)]
        self.assertAlmostEqual(rsi(down)[-1], 0.0)

    def test_rsi_warmup_none(self):
        self.assertTrue(all(v is None for v in rsi([1.0] * 10)[:14]))


class SetupTest(unittest.TestCase):
    def test_finds_hidden_bullish_in_synthetic_data(self):
        # Sweep random-ish but deterministic paths; at least one must produce a valid setup,
        # and every reported setup must satisfy the rules.
        found = 0
        for seed in range(300):
            x = seed * 7919 % 10007
            closes, price = [], 100.0
            for i in range(160):
                x = (x * 1103515245 + 12345) % 2**31
                price *= 1 + math.sin(i / 5.0 + seed) * 0.004 + ((x / 2**31) - 0.5) * 0.01
                closes.append(price)
            lows = [c * 0.998 for c in closes]
            for end in range(40, 160):
                s = find_setup(lows[:end + 1], closes[:end + 1], Settings())
                if s:
                    found += 1
                    self.assertGreater(s.rsi_b, s.rsi_a)
                    self.assertLess(s.price_b, s.price_a)
                    self.assertTrue(30 <= s.rsi_a <= 40 and 30 <= s.rsi_b <= 40)
        self.assertGreater(found, 0)

    def test_no_setup_in_flat_market(self):
        closes = [100.0] * 100
        self.assertIsNone(find_setup(closes, closes))


if __name__ == "__main__":
    unittest.main()
