import tempfile
import unittest
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from runbooks.paper_trading.broker import (
    AccountSnapshot,
    Bar,
    OrderFill,
    Position,
)
from runbooks.paper_trading.journal import read_journal
from runbooks.paper_trading.run import run_once
from runbooks.paper_trading.sim_broker import SimBroker


def bars_from_closes(closes):
    start = datetime(2026, 6, 1, tzinfo=timezone.utc)
    return [
        Bar(
            ts=start + timedelta(days=i),
            open=c,
            high=c,
            low=c,
            close=c,
            volume=1.0,
        )
        for i, c in enumerate(closes)
    ]


@dataclass
class ScriptedBroker:
    """Broker double serving a fixed close series, recording orders."""

    closes: list
    position: Position | None = None
    orders: list = field(default_factory=list)

    def get_daily_bars(self, symbol, limit):
        return bars_from_closes(self.closes)[-limit:]

    def get_position(self, symbol):
        return self.position

    def submit_market_order(self, symbol, side, qty):
        self.orders.append((symbol, side, qty))
        return OrderFill(
            order_id="scripted-1",
            symbol=symbol,
            side=side,
            qty=qty,
            filled_price=self.closes[-1],
            submitted_at=datetime.now(timezone.utc),
        )

    def get_account(self):
        return AccountSnapshot(cash=1.0, equity=2.0)


class TestRunOnce(unittest.TestCase):
    def _run(self, broker, state_dir):
        return run_once(
            symbol="SPY",
            broker=broker,
            broker_name="scripted",
            notional=10_000.0,
            state_dir=Path(state_dir),
        )

    def test_golden_cross_places_buy(self):
        broker = ScriptedBroker(closes=[100.0] * 25 + [130.0])
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(broker, tmp)
            self.assertEqual(result.report.signal, "buy")
            self.assertEqual(broker.orders, [("SPY", "buy", 76)])
            self.assertIsNotNone(result.fill)
            cards = read_journal(result.journal_path)
            self.assertEqual(len(cards), 1)
            self.assertIn("buy 76 SPY", cards[0].claim)

    def test_buy_signal_with_open_position_holds(self):
        broker = ScriptedBroker(
            closes=[100.0] * 25 + [130.0],
            position=Position(symbol="SPY", qty=76, avg_entry_price=100.0),
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(broker, tmp)
            self.assertEqual(result.report.signal, "buy")
            self.assertEqual(broker.orders, [])
            self.assertIsNone(result.fill)

    def test_death_cross_flattens_position(self):
        broker = ScriptedBroker(
            closes=[100.0] * 25 + [70.0],
            position=Position(symbol="SPY", qty=76, avg_entry_price=100.0),
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(broker, tmp)
            self.assertEqual(result.report.signal, "sell")
            self.assertEqual(broker.orders, [("SPY", "sell", 76)])

    def test_sell_signal_when_flat_does_nothing(self):
        broker = ScriptedBroker(closes=[100.0] * 25 + [70.0])
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(broker, tmp)
            self.assertEqual(result.report.signal, "sell")
            self.assertEqual(broker.orders, [])

    def test_summary_is_printable(self):
        broker = ScriptedBroker(closes=[100.0] * 26)
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(broker, tmp)
            text = result.summary()
            self.assertIn("signal       : hold", text)
            self.assertIn("order        : none", text)

    def test_end_to_end_with_sim_broker(self):
        with tempfile.TemporaryDirectory() as tmp:
            broker = SimBroker(state_dir=Path(tmp), today=date(2026, 7, 17))
            result = run_once(
                symbol="SPY",
                broker=broker,
                broker_name="sim",
                state_dir=Path(tmp),
            )
            self.assertIn(result.report.signal, ("buy", "sell", "hold"))
            self.assertTrue(result.journal_path.exists())
            self.assertEqual(len(read_journal(result.journal_path)), 1)


if __name__ == "__main__":
    unittest.main()
