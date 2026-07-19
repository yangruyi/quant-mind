import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from quantmind.knowledge import Thesis
from runbooks.paper_trading.broker import OrderFill
from runbooks.paper_trading.journal import (
    append_to_journal,
    build_decision_card,
    read_journal,
)
from runbooks.paper_trading.strategy import SignalReport

REPORT = SignalReport(
    signal="buy",
    fast_ma=106.0,
    slow_ma=101.5,
    prev_fast_ma=100.0,
    prev_slow_ma=100.0,
    last_close=130.0,
)

FILL = OrderFill(
    order_id="abc-123",
    symbol="SPY",
    side="buy",
    qty=76,
    filled_price=130.0,
    submitted_at=datetime(2026, 7, 17, 20, 5, tzinfo=timezone.utc),
)


class TestBuildDecisionCard(unittest.TestCase):
    def test_buy_card(self):
        card = build_decision_card(
            symbol="SPY", report=REPORT, fill=FILL, broker_name="sim"
        )
        self.assertIsInstance(card, Thesis)
        self.assertIn("buy 76 SPY @ 130.00", card.claim)
        self.assertIn("crossed above", card.claim)
        self.assertEqual(card.source.kind, "manual")
        self.assertEqual(card.source.uri, "runbook://paper_trading/sim/SPY")
        self.assertIn("paper-trading", card.tags)
        self.assertTrue(card.disclaimers)

    def test_hold_card_without_fill(self):
        card = build_decision_card(
            symbol="SPY", report=REPORT, fill=None, broker_name="sim"
        )
        self.assertIn("hold SPY (no order)", card.claim)

    def test_pending_fill_price(self):
        pending = OrderFill(
            order_id="x",
            symbol="SPY",
            side="buy",
            qty=1,
            filled_price=None,
            submitted_at=datetime.now(timezone.utc),
        )
        card = build_decision_card(
            symbol="SPY", report=REPORT, fill=pending, broker_name="alpaca"
        )
        self.assertIn("fill pending", card.claim)


class TestJournalRoundtrip(unittest.TestCase):
    def test_append_and_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "journal.jsonl"
            card1 = build_decision_card(
                symbol="SPY", report=REPORT, fill=FILL, broker_name="sim"
            )
            card2 = build_decision_card(
                symbol="SPY", report=REPORT, fill=None, broker_name="sim"
            )
            append_to_journal(card1, path)
            append_to_journal(card2, path)

            cards = read_journal(path)
            self.assertEqual(len(cards), 2)
            self.assertEqual(cards[0].id, card1.id)
            self.assertEqual(cards[1].claim, card2.claim)

    def test_read_missing_journal_is_empty(self):
        self.assertEqual(read_journal(Path("/nonexistent/journal.jsonl")), [])


if __name__ == "__main__":
    unittest.main()
