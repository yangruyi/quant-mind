"""SimBroker — fully local paper broker, zero registration required.

Serves a *deterministic* synthetic daily price series (seeded random
walk anchored to a fixed epoch, so the history for a given calendar day
is always identical across runs) and fills market orders at the latest
close. Account state (cash + positions) persists as a JSON file so
consecutive daily runs form a continuous simulated account.

This is the default execution layer until Alpaca API keys are
configured; the runbook code is identical for both brokers.
"""

import json
import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from runbooks.paper_trading.broker import (
    AccountSnapshot,
    Bar,
    OrderFill,
    Position,
    Side,
)

_EPOCH = date(2024, 1, 1)
_DEFAULT_START_CASH = 100_000.0


def _synthetic_closes(
    symbol: str, until: date, *, seed: int
) -> list[tuple[date, float]]:
    """Deterministic daily close series for ``symbol`` from epoch to ``until``.

    A geometric random walk with a mild upward drift and an additive
    seasonal swing — the swing guarantees the fast/slow MAs actually
    cross a few times a year, so the strategy produces real trades.
    """
    days = (until - _EPOCH).days
    if days < 0:
        raise ValueError(f"until must be on/after {_EPOCH}, got {until}")
    rng = random.Random(f"{symbol}:{seed}")
    price = 100.0
    out: list[tuple[date, float]] = []
    for i in range(days + 1):
        d = _EPOCH + timedelta(days=i)
        if d.weekday() >= 5:  # markets closed on weekends
            continue
        drift = 0.0003
        shock = rng.gauss(0.0, 0.01)
        price *= 1.0 + drift + shock
        swing = 6.0 * (0.5 - ((i % 60) / 60.0 - 0.5) ** 2)
        out.append((d, round(price + swing, 4)))
    return out


@dataclass
class SimBroker:
    """Local deterministic paper broker (implements the Broker Protocol)."""

    state_dir: Path
    seed: int = 42
    start_cash: float = _DEFAULT_START_CASH
    today: date = field(
        default_factory=lambda: datetime.now(timezone.utc).date()
    )

    def __post_init__(self) -> None:
        self.state_dir = Path(self.state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)

    # ── Broker Protocol ────────────────────────────────────────────────

    def get_daily_bars(self, symbol: str, limit: int) -> list[Bar]:
        closes = _synthetic_closes(symbol, self.today, seed=self.seed)
        bars: list[Bar] = []
        prev_close: float | None = None
        for d, close in closes[-limit:]:
            open_ = prev_close if prev_close is not None else close
            bars.append(
                Bar(
                    ts=datetime.combine(d, time(21, 0), tzinfo=timezone.utc),
                    open=open_,
                    high=max(open_, close) * 1.005,
                    low=min(open_, close) * 0.995,
                    close=close,
                    volume=1_000_000.0,
                )
            )
            prev_close = close
        return bars

    def get_position(self, symbol: str) -> Position | None:
        state = self._load_state()
        pos = state["positions"].get(symbol)
        if pos is None or pos["qty"] == 0:
            return None
        return Position(
            symbol=symbol,
            qty=pos["qty"],
            avg_entry_price=pos["avg_entry_price"],
        )

    def submit_market_order(
        self, symbol: str, side: Side, qty: float
    ) -> OrderFill:
        if qty <= 0:
            raise ValueError(f"qty must be positive, got {qty}")
        state = self._load_state()
        price = self.get_daily_bars(symbol, limit=1)[-1].close
        pos = state["positions"].setdefault(
            symbol, {"qty": 0.0, "avg_entry_price": 0.0}
        )
        if side == "buy":
            cost = qty * price
            if cost > state["cash"]:
                raise ValueError(
                    f"insufficient cash: need {cost:.2f}, "
                    f"have {state['cash']:.2f}"
                )
            new_qty = pos["qty"] + qty
            pos["avg_entry_price"] = (
                pos["qty"] * pos["avg_entry_price"] + cost
            ) / new_qty
            pos["qty"] = new_qty
            state["cash"] -= cost
        else:
            if qty > pos["qty"]:
                raise ValueError(
                    f"cannot sell {qty} {symbol}: position is {pos['qty']}"
                )
            pos["qty"] -= qty
            state["cash"] += qty * price
            if pos["qty"] == 0:
                pos["avg_entry_price"] = 0.0
        self._save_state(state)
        return OrderFill(
            order_id=str(uuid4()),
            symbol=symbol,
            side=side,
            qty=qty,
            filled_price=price,
            submitted_at=datetime.now(timezone.utc),
        )

    def get_account(self) -> AccountSnapshot:
        state = self._load_state()
        equity = state["cash"]
        for symbol, pos in state["positions"].items():
            if pos["qty"]:
                last = self.get_daily_bars(symbol, limit=1)[-1].close
                equity += pos["qty"] * last
        return AccountSnapshot(cash=state["cash"], equity=equity)

    # ── State persistence ──────────────────────────────────────────────

    @property
    def _state_path(self) -> Path:
        return self.state_dir / "sim_account.json"

    def _load_state(self) -> dict:
        if self._state_path.exists():
            return json.loads(self._state_path.read_text())
        return {"cash": self.start_cash, "positions": {}}

    def _save_state(self, state: dict) -> None:
        self._state_path.write_text(json.dumps(state, indent=2))
