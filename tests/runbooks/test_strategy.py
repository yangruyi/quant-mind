import unittest

from runbooks.paper_trading.strategy import (
    ma_crossover_signal,
    size_order,
    sma,
)


def flat_series(n, value=100.0):
    return [value] * n


class TestSma(unittest.TestCase):
    def test_basic_average(self):
        self.assertEqual(sma([1.0, 2.0, 3.0, 4.0], 2), 3.5)

    def test_uses_trailing_window(self):
        self.assertEqual(sma([10.0, 1.0, 1.0], 2), 1.0)

    def test_rejects_short_series(self):
        with self.assertRaises(ValueError):
            sma([1.0], 2)

    def test_rejects_nonpositive_window(self):
        with self.assertRaises(ValueError):
            sma([1.0, 2.0], 0)


class TestMaCrossoverSignal(unittest.TestCase):
    def test_golden_cross_buys(self):
        # 20 flat closes, then a jump: fast MA crosses above slow MA.
        closes = flat_series(20) + [130.0]
        report = ma_crossover_signal(closes, fast=5, slow=20)
        self.assertEqual(report.signal, "buy")
        self.assertGreater(report.fast_ma, report.slow_ma)

    def test_death_cross_sells(self):
        closes = flat_series(20) + [70.0]
        report = ma_crossover_signal(closes, fast=5, slow=20)
        self.assertEqual(report.signal, "sell")

    def test_no_cross_holds(self):
        closes = flat_series(25)
        report = ma_crossover_signal(closes, fast=5, slow=20)
        self.assertEqual(report.signal, "hold")

    def test_already_above_holds(self):
        # Two consecutive jumps: the cross happened yesterday, so today
        # fast stays above slow -> hold, not a fresh buy.
        closes = flat_series(20) + [130.0, 131.0]
        report = ma_crossover_signal(closes, fast=5, slow=20)
        self.assertEqual(report.signal, "hold")
        self.assertGreater(report.fast_ma, report.slow_ma)

    def test_reason_mentions_direction(self):
        closes = flat_series(20) + [130.0]
        report = ma_crossover_signal(closes, fast=5, slow=20)
        self.assertIn("crossed above", report.reason())

    def test_rejects_short_series(self):
        with self.assertRaises(ValueError):
            ma_crossover_signal(flat_series(20), fast=5, slow=20)

    def test_rejects_fast_ge_slow(self):
        with self.assertRaises(ValueError):
            ma_crossover_signal(flat_series(30), fast=20, slow=20)


class TestSizeOrder(unittest.TestCase):
    def test_whole_shares(self):
        self.assertEqual(size_order(10_000.0, 450.0), 22)

    def test_zero_when_price_exceeds_notional(self):
        self.assertEqual(size_order(100.0, 450.0), 0)

    def test_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            size_order(0, 100.0)
        with self.assertRaises(ValueError):
            size_order(100.0, 0)


if __name__ == "__main__":
    unittest.main()
