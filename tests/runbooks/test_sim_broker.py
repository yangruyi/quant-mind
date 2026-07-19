import tempfile
import unittest
from datetime import date
from pathlib import Path

from runbooks.paper_trading.broker import Broker
from runbooks.paper_trading.sim_broker import SimBroker

FIXED_DAY = date(2026, 7, 17)


class TestSimBroker(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.broker = SimBroker(state_dir=Path(self._tmp.name), today=FIXED_DAY)

    def test_satisfies_broker_protocol(self):
        self.assertIsInstance(self.broker, Broker)

    def test_bars_are_deterministic(self):
        other = SimBroker(state_dir=Path(self._tmp.name), today=FIXED_DAY)
        self.assertEqual(
            self.broker.get_daily_bars("SPY", 30),
            other.get_daily_bars("SPY", 30),
        )

    def test_bars_ordered_and_limited(self):
        bars = self.broker.get_daily_bars("SPY", 30)
        self.assertEqual(len(bars), 30)
        timestamps = [b.ts for b in bars]
        self.assertEqual(timestamps, sorted(timestamps))
        for b in bars:
            self.assertLessEqual(b.low, min(b.open, b.close))
            self.assertGreaterEqual(b.high, max(b.open, b.close))

    def test_different_symbols_differ(self):
        spy = self.broker.get_daily_bars("SPY", 5)
        qqq = self.broker.get_daily_bars("QQQ", 5)
        self.assertNotEqual([b.close for b in spy], [b.close for b in qqq])

    def test_buy_then_position_then_sell(self):
        self.assertIsNone(self.broker.get_position("SPY"))
        last_close = self.broker.get_daily_bars("SPY", 1)[-1].close

        fill = self.broker.submit_market_order("SPY", "buy", 10)
        self.assertEqual(fill.filled_price, last_close)

        pos = self.broker.get_position("SPY")
        self.assertIsNotNone(pos)
        self.assertEqual(pos.qty, 10)
        self.assertEqual(pos.avg_entry_price, last_close)

        account = self.broker.get_account()
        self.assertAlmostEqual(
            account.cash, 100_000.0 - 10 * last_close, places=4
        )
        self.assertAlmostEqual(account.equity, 100_000.0, places=4)

        self.broker.submit_market_order("SPY", "sell", 10)
        self.assertIsNone(self.broker.get_position("SPY"))
        self.assertAlmostEqual(
            self.broker.get_account().cash, 100_000.0, places=4
        )

    def test_state_persists_across_instances(self):
        self.broker.submit_market_order("SPY", "buy", 5)
        reloaded = SimBroker(state_dir=Path(self._tmp.name), today=FIXED_DAY)
        pos = reloaded.get_position("SPY")
        self.assertIsNotNone(pos)
        self.assertEqual(pos.qty, 5)

    def test_rejects_insufficient_cash(self):
        with self.assertRaises(ValueError):
            self.broker.submit_market_order("SPY", "buy", 10_000_000)

    def test_rejects_oversell(self):
        with self.assertRaises(ValueError):
            self.broker.submit_market_order("SPY", "sell", 1)

    def test_rejects_nonpositive_qty(self):
        with self.assertRaises(ValueError):
            self.broker.submit_market_order("SPY", "buy", 0)


if __name__ == "__main__":
    unittest.main()
