"""The paper-trading runbook: one decision cycle per invocation.

Data -> signal -> (paper) order -> journal, for a single symbol.
Run it once per trading day (cron, launchd, GitHub Actions, ...)::

    python -m runbooks.paper_trading.run

Configuration is via environment variables (no CLI by design):

- ``QM_SYMBOL``    symbol to trade         (default: ``SPY``)
- ``QM_NOTIONAL``  dollar size per entry   (default: ``10000``)
- ``QM_FAST``      fast MA window          (default: ``5``)
- ``QM_SLOW``      slow MA window          (default: ``20``)
- ``QM_STATE_DIR`` state + journal dir     (default: ``.qm_paper_trading``)
- ``ALPACA_API_KEY`` / ``ALPACA_SECRET_KEY``  when set, trades hit
  Alpaca's paper account; otherwise the local ``SimBroker`` is used.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from runbooks.paper_trading.alpaca_broker import (
    AlpacaBroker,
    alpaca_keys_present,
)
from runbooks.paper_trading.broker import AccountSnapshot, Broker, OrderFill
from runbooks.paper_trading.journal import (
    append_to_journal,
    build_decision_card,
)
from runbooks.paper_trading.sim_broker import SimBroker
from runbooks.paper_trading.strategy import (
    SignalReport,
    ma_crossover_signal,
    size_order,
)


@dataclass(frozen=True)
class DecisionResult:
    """Everything one runbook cycle decided and did."""

    symbol: str
    broker_name: str
    report: SignalReport
    fill: OrderFill | None
    account: AccountSnapshot
    journal_path: Path

    def summary(self) -> str:
        lines = [
            f"symbol       : {self.symbol}",
            f"broker       : {self.broker_name}",
            f"signal       : {self.report.signal}",
            f"basis        : {self.report.reason()}",
        ]
        if self.fill is None:
            lines.append("order        : none")
        else:
            price = (
                f"{self.fill.filled_price:.2f}"
                if self.fill.filled_price is not None
                else "market (pending fill)"
            )
            lines.append(
                f"order        : {self.fill.side} {self.fill.qty:g} "
                f"@ {price} (id {self.fill.order_id})"
            )
        lines.append(
            f"account      : cash {self.account.cash:,.2f} / "
            f"equity {self.account.equity:,.2f}"
        )
        lines.append(f"journal      : {self.journal_path}")
        return "\n".join(lines)


def run_once(
    *,
    symbol: str = "SPY",
    broker: Broker | None = None,
    broker_name: str | None = None,
    notional: float = 10_000.0,
    fast: int = 5,
    slow: int = 20,
    state_dir: Path | None = None,
) -> DecisionResult:
    """Execute one data -> signal -> order -> journal cycle.

    When ``broker`` is None, picks ``AlpacaBroker`` if credentials are
    in the environment, else falls back to the local ``SimBroker``.
    """
    state_dir = Path(state_dir or ".qm_paper_trading")
    if broker is None:
        if alpaca_keys_present():
            broker = AlpacaBroker()
            broker_name = broker_name or "alpaca-paper"
        else:
            broker = SimBroker(state_dir=state_dir)
            broker_name = broker_name or "sim"
    broker_name = broker_name or type(broker).__name__

    bars = broker.get_daily_bars(symbol, limit=slow + 10)
    closes = [b.close for b in bars]
    report = ma_crossover_signal(closes, fast=fast, slow=slow)
    position = broker.get_position(symbol)

    fill: OrderFill | None = None
    if report.signal == "buy" and position is None:
        qty = size_order(notional, report.last_close)
        if qty > 0:
            fill = broker.submit_market_order(symbol, "buy", qty)
    elif report.signal == "sell" and position is not None:
        fill = broker.submit_market_order(symbol, "sell", position.qty)

    card = build_decision_card(
        symbol=symbol, report=report, fill=fill, broker_name=broker_name
    )
    journal_path = append_to_journal(card, state_dir / "journal.jsonl")

    return DecisionResult(
        symbol=symbol,
        broker_name=broker_name,
        report=report,
        fill=fill,
        account=broker.get_account(),
        journal_path=journal_path,
    )


def main() -> None:
    """Entry point: read env config, run one cycle, print the summary."""
    result = run_once(
        symbol=os.environ.get("QM_SYMBOL", "SPY"),
        notional=float(os.environ.get("QM_NOTIONAL", "10000")),
        fast=int(os.environ.get("QM_FAST", "5")),
        slow=int(os.environ.get("QM_SLOW", "20")),
        state_dir=Path(os.environ.get("QM_STATE_DIR", ".qm_paper_trading")),
    )
    print(result.summary())


if __name__ == "__main__":
    main()
