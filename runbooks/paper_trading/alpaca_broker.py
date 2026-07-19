"""AlpacaBroker — real paper-trading execution via Alpaca's free API.

Alpaca (https://alpaca.markets) gives every account a **paper trading**
environment for free: simulated fills against real US-market prices,
no funding required. Sign-up steps are in ``runbooks/README.md``.

Credentials are read from the environment (either naming convention):

- ``ALPACA_API_KEY``  / ``ALPACA_SECRET_KEY``        (runbook style)
- ``APCA_API_KEY_ID`` / ``APCA_API_SECRET_KEY``      (alpaca-py style)

The ``alpaca-py`` SDK is an optional dependency::

    uv pip install -e ".[alpaca]"

Imports are deferred into the constructor so the rest of the runbook
(SimBroker path) works without the SDK installed. ``paper=True`` is
hard-coded — this module never touches a live trading account.
"""

import os
from datetime import datetime, timedelta, timezone

from runbooks.paper_trading.broker import (
    AccountSnapshot,
    Bar,
    OrderFill,
    Position,
    Side,
)

_INSTALL_HINT = (
    "alpaca-py is not installed. Install the optional extra with:\n"
    '    uv pip install -e ".[alpaca]"'
)


def alpaca_keys_present() -> bool:
    """True iff Alpaca credentials are configured in the environment."""
    return _read_keys() is not None


def _read_keys() -> tuple[str, str] | None:
    key = os.environ.get("ALPACA_API_KEY") or os.environ.get("APCA_API_KEY_ID")
    secret = os.environ.get("ALPACA_SECRET_KEY") or os.environ.get(
        "APCA_API_SECRET_KEY"
    )
    if key and secret:
        return key, secret
    return None


class AlpacaBroker:
    """Alpaca paper-trading client (implements the Broker Protocol)."""

    def __init__(
        self, api_key: str | None = None, secret_key: str | None = None
    ) -> None:
        if api_key is None or secret_key is None:
            keys = _read_keys()
            if keys is None:
                raise RuntimeError(
                    "Alpaca credentials not found. Set ALPACA_API_KEY and "
                    "ALPACA_SECRET_KEY (see runbooks/README.md for how to "
                    "register and generate paper-trading keys)."
                )
            api_key, secret_key = keys
        try:
            from alpaca.data.historical import StockHistoricalDataClient
            from alpaca.trading.client import TradingClient
        except ImportError as exc:  # pragma: no cover - env-dependent
            raise ImportError(_INSTALL_HINT) from exc

        # paper=True pins the client to https://paper-api.alpaca.markets;
        # this class must never place live orders.
        self._trading = TradingClient(api_key, secret_key, paper=True)
        self._data = StockHistoricalDataClient(api_key, secret_key)

    # ── Broker Protocol ────────────────────────────────────────────────

    def get_daily_bars(self, symbol: str, limit: int) -> list[Bar]:
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame

        # Ask for ~2x the trading days in calendar days, capped for safety.
        lookback = timedelta(days=max(limit * 2, 30))
        request = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame.Day,
            start=datetime.now(timezone.utc) - lookback,
        )
        response = self._data.get_stock_bars(request)
        raw = response.data.get(symbol, [])
        bars = [
            Bar(
                ts=b.timestamp,
                open=float(b.open),
                high=float(b.high),
                low=float(b.low),
                close=float(b.close),
                volume=float(b.volume),
            )
            for b in raw
        ]
        return bars[-limit:]

    def get_position(self, symbol: str) -> Position | None:
        from alpaca.common.exceptions import APIError

        try:
            pos = self._trading.get_open_position(symbol)
        except APIError:
            # Alpaca returns 404 ("position does not exist") when flat.
            return None
        return Position(
            symbol=symbol,
            qty=float(pos.qty),
            avg_entry_price=float(pos.avg_entry_price),
        )

    def submit_market_order(
        self, symbol: str, side: Side, qty: float
    ) -> OrderFill:
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import MarketOrderRequest

        order = self._trading.submit_order(
            MarketOrderRequest(
                symbol=symbol,
                qty=qty,
                side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
                time_in_force=TimeInForce.DAY,
            )
        )
        filled_price = (
            float(order.filled_avg_price)
            if order.filled_avg_price is not None
            else None
        )
        return OrderFill(
            order_id=str(order.id),
            symbol=symbol,
            side=side,
            qty=qty,
            filled_price=filled_price,
            submitted_at=order.submitted_at or datetime.now(timezone.utc),
        )

    def get_account(self) -> AccountSnapshot:
        account = self._trading.get_account()
        return AccountSnapshot(
            cash=float(account.cash or 0.0),
            equity=float(account.equity or 0.0),
        )
