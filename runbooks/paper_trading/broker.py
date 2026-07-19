"""Broker abstraction for the paper-trading runbook.

A broker is anything that can serve daily bars, report the current
position, and fill market orders against a **paper** (simulated) account.
Two implementations exist:

- ``SimBroker`` (sim_broker.py): fully local, deterministic, zero
  registration — lets the whole runbook loop run end-to-end today.
- ``AlpacaBroker`` (alpaca_broker.py): Alpaca's free paper-trading API,
  activated automatically once API keys are present in the environment.

Per project convention this is a ``Protocol``, not an ABC, and the value
types are frozen dataclasses (internal data, not LLM-facing).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, runtime_checkable

Side = Literal["buy", "sell"]


@dataclass(frozen=True)
class Bar:
    """One daily OHLCV bar."""

    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class Position:
    """An open long position in a single symbol."""

    symbol: str
    qty: float
    avg_entry_price: float


@dataclass(frozen=True)
class OrderFill:
    """The result of a filled (or submitted) market order."""

    order_id: str
    symbol: str
    side: Side
    qty: float
    filled_price: float | None
    submitted_at: datetime


@dataclass(frozen=True)
class AccountSnapshot:
    """Cash + equity of the paper account at a point in time."""

    cash: float
    equity: float


@runtime_checkable
class Broker(Protocol):
    """Minimal execution interface the runbook needs.

    All methods are synchronous: the runbook is a once-a-day batch
    script, not a latency-sensitive loop.
    """

    def get_daily_bars(self, symbol: str, limit: int) -> list[Bar]:
        """Return up to ``limit`` most recent daily bars, oldest first."""
        ...

    def get_position(self, symbol: str) -> Position | None:
        """Return the open position for ``symbol``, or None if flat."""
        ...

    def submit_market_order(
        self, symbol: str, side: Side, qty: float
    ) -> OrderFill:
        """Submit a market order against the paper account."""
        ...

    def get_account(self) -> AccountSnapshot:
        """Return current cash and equity of the paper account."""
        ...
