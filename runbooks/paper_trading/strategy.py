"""Dual moving-average crossover — the simplest complete strategy.

Pure functions over a close-price series; no broker or I/O in this
module so the signal logic is trivially testable.

Rules (classic MA5/MA20 trend following):

- golden cross (fast MA crosses above slow MA)  -> ``"buy"``
- death cross  (fast MA crosses below slow MA)  -> ``"sell"``
- otherwise                                     -> ``"hold"``
"""

import math
from dataclasses import dataclass
from typing import Literal, Sequence

Signal = Literal["buy", "sell", "hold"]


@dataclass(frozen=True)
class SignalReport:
    """Signal plus the indicator values that produced it."""

    signal: Signal
    fast_ma: float
    slow_ma: float
    prev_fast_ma: float
    prev_slow_ma: float
    last_close: float

    def reason(self) -> str:
        crossed_up = (
            self.prev_fast_ma <= self.prev_slow_ma
            and self.fast_ma > self.slow_ma
        )
        crossed_down = (
            self.prev_fast_ma >= self.prev_slow_ma
            and self.fast_ma < self.slow_ma
        )
        if crossed_up:
            relation = "crossed above"
        elif crossed_down:
            relation = "crossed below"
        elif self.fast_ma > self.slow_ma:
            relation = "remains above"
        else:
            relation = "remains at-or-below"
        return (
            f"fast MA {self.fast_ma:.2f} {relation} "
            f"slow MA {self.slow_ma:.2f} "
            f"(prev {self.prev_fast_ma:.2f} vs {self.prev_slow_ma:.2f}); "
            f"last close {self.last_close:.2f}"
        )


def sma(values: Sequence[float], window: int) -> float:
    """Simple moving average of the trailing ``window`` values."""
    if window <= 0:
        raise ValueError(f"window must be positive, got {window}")
    if len(values) < window:
        raise ValueError(
            f"need at least {window} values for SMA, got {len(values)}"
        )
    return math.fsum(values[-window:]) / window


def ma_crossover_signal(
    closes: Sequence[float], *, fast: int = 5, slow: int = 20
) -> SignalReport:
    """Compute the dual-MA crossover signal from a close series.

    ``closes`` must be ordered oldest -> newest and contain at least
    ``slow + 1`` points (one extra so yesterday's MAs are computable and
    a *cross* — not merely a level — can be detected).
    """
    if fast >= slow:
        raise ValueError(f"fast ({fast}) must be < slow ({slow})")
    if len(closes) < slow + 1:
        raise ValueError(f"need at least {slow + 1} closes, got {len(closes)}")

    fast_ma = sma(closes, fast)
    slow_ma = sma(closes, slow)
    prev_fast_ma = sma(closes[:-1], fast)
    prev_slow_ma = sma(closes[:-1], slow)

    signal: Signal = "hold"
    if prev_fast_ma <= prev_slow_ma and fast_ma > slow_ma:
        signal = "buy"
    elif prev_fast_ma >= prev_slow_ma and fast_ma < slow_ma:
        signal = "sell"

    return SignalReport(
        signal=signal,
        fast_ma=fast_ma,
        slow_ma=slow_ma,
        prev_fast_ma=prev_fast_ma,
        prev_slow_ma=prev_slow_ma,
        last_close=float(closes[-1]),
    )


def size_order(notional: float, price: float) -> int:
    """Whole-share quantity a fixed dollar ``notional`` buys at ``price``."""
    if notional <= 0:
        raise ValueError(f"notional must be positive, got {notional}")
    if price <= 0:
        raise ValueError(f"price must be positive, got {price}")
    return int(notional // price)
