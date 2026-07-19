"""Paper-trading runbook package.

Execution layer for the simplest complete quant loop: daily bars ->
MA crossover signal -> paper market order -> Thesis journal entry.
See ``runbooks/README.md`` for setup (including Alpaca registration).
"""

from runbooks.paper_trading.alpaca_broker import (
    AlpacaBroker,
    alpaca_keys_present,
)
from runbooks.paper_trading.broker import (
    AccountSnapshot,
    Bar,
    Broker,
    OrderFill,
    Position,
)
from runbooks.paper_trading.sim_broker import SimBroker
from runbooks.paper_trading.strategy import (
    SignalReport,
    ma_crossover_signal,
    size_order,
    sma,
)

__all__ = [
    "AccountSnapshot",
    "AlpacaBroker",
    "Bar",
    "Broker",
    "OrderFill",
    "Position",
    "SignalReport",
    "SimBroker",
    "alpaca_keys_present",
    "ma_crossover_signal",
    "size_order",
    "sma",
]
