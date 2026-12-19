"""Rule-based strategies that emit order intents.

Two built-ins:

* :class:`DcaStrategy` — buy a fixed AUD amount on a time schedule.
* :class:`SmaCrossStrategy` — short/long simple-moving-average crossover
  (the demo strategy): buy on a golden cross, sell everything on a death
  cross.

Strategies are pure functions of (market tick, portfolio view, current time):
they never touch the network, the clock or the broker directly, which keeps
them trivially testable.
"""

from __future__ import annotations

import logging
from collections import deque
from datetime import datetime
from typing import Protocol, runtime_checkable

from .order import Order

log = logging.getLogger(__name__)


@runtime_checkable
class PortfolioView(Protocol):
    """Read-only portfolio slice a strategy is allowed to see."""

    @property
    def btc_balance(self) -> float: ...

    @property
    def cash_aud(self) -> float: ...


@runtime_checkable
class Strategy(Protocol):
    """Strategy interface.

    ``on_tick`` is called once per market tick with the current time injected
    (never read from the wall clock), so strategies are deterministic under
    test and in backtests.
    """

    name: str

    def on_tick(self, market, portfolio: PortfolioView, now: datetime) -> list[Order]:
        """Return zero or more order intents for this tick."""
        ...


# ---------------------------------------------------------------------------
# DCA
# ---------------------------------------------------------------------------


class DcaStrategy:
    """Buy a fixed AUD amount every ``interval_seconds``.

    The first tick after start (re)buys immediately; subsequent buys happen
    once the interval has elapsed.  ``now`` is injected by the engine.
    """

    name = "dca"

    def __init__(self, amount_aud: float = 100.0, interval_seconds: float = 3600.0) -> None:
        if amount_aud <= 0:
            raise ValueError("dca amount_aud must be positive")
        if interval_seconds <= 0:
            raise ValueError("dca interval_seconds must be positive")
        self.amount_aud = float(amount_aud)
        self.interval_seconds = float(interval_seconds)
        self._last_buy: datetime | None = None

    def on_tick(self, market, portfolio: PortfolioView, now: datetime) -> list[Order]:
        if self._last_buy is not None and (now - self._last_buy).total_seconds() < self.interval_seconds:
            return []
        self._last_buy = now
        return [
            Order(
                side="buy",
                amount_aud=self.amount_aud,
                reason=f"DCA: buy {self.amount_aud:.2f} AUD (interval {self.interval_seconds:.0f}s)",
                strategy=self.name,
            )
        ]


# ---------------------------------------------------------------------------
# SMA crossover
# ---------------------------------------------------------------------------


class SmaCrossStrategy:
    """Short/long SMA crossover.

    * Golden cross (fast SMA crosses **above** slow SMA) -> buy
      ``order_size_aud`` worth of BTC.
    * Death cross (fast SMA crosses **below** slow SMA) -> sell the entire
      BTC balance.

    Signals fire only on the tick where the cross happens (not every tick
    while the condition holds), and only after enough history has accrued
    (``slow + 1`` observations, since a cross needs a previous pair).
    """

    name = "sma_cross"

    def __init__(
        self,
        fast: int = 5,
        slow: int = 20,
        order_size_aud: float = 250.0,
    ) -> None:
        if fast < 1 or slow < 2:
            raise ValueError("sma_cross requires fast >= 1 and slow >= 2")
        if fast >= slow:
            raise ValueError("sma_cross requires fast < slow")
        if order_size_aud <= 0:
            raise ValueError("sma_cross order_size_aud must be positive")
        self.fast = fast
        self.slow = slow
        self.order_size_aud = float(order_size_aud)
        self._prices: deque[float] = deque(maxlen=slow)
        self._prev_fast: float | None = None
        self._prev_slow: float | None = None

    @staticmethod
    def _sma(prices: list[float]) -> float:
        return sum(prices) / len(prices)

    def on_tick(self, market, portfolio: PortfolioView, now: datetime) -> list[Order]:
        self._prices.append(float(market.last_price))
        if len(self._prices) < self.slow:
            return []  # warm-up

        fast_sma = self._sma(list(self._prices)[-self.fast :])
        slow_sma = self._sma(list(self._prices))
        orders: list[Order] = []

        if self._prev_fast is not None and self._prev_slow is not None:
            crossed_up = self._prev_fast <= self._prev_slow and fast_sma > slow_sma
            crossed_down = self._prev_fast >= self._prev_slow and fast_sma < slow_sma
            if crossed_up:
                orders.append(
                    Order(
                        side="buy",
                        amount_aud=self.order_size_aud,
                        reason=(
                            f"SMA golden cross: fast({self.fast})={fast_sma:.2f} crossed above "
                            f"slow({self.slow})={slow_sma:.2f}"
                        ),
                        strategy=self.name,
                    )
                )
            elif crossed_down:
                balance = float(portfolio.btc_balance)
                if balance > 0:
                    orders.append(
                        Order(
                            side="sell",
                            quantity_btc=balance,
                            reason=(
                                f"SMA death cross: fast({self.fast})={fast_sma:.2f} crossed below "
                                f"slow({self.slow})={slow_sma:.2f}; sell full balance"
                            ),
                            strategy=self.name,
                        )
                    )
                else:
                    log.debug("death cross with no BTC balance; nothing to sell")

        self._prev_fast, self._prev_slow = fast_sma, slow_sma
        return orders


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def build_strategy(config) -> Strategy:
    """Build a strategy from its ``[strategy]`` config section.

    ``config`` is a mapping-ish object with ``type`` and ``params`` keys
    (see :mod:`bot.config`).
    """
    strategy_type = str(getattr(config, "type", "") or "").lower()
    params = dict(getattr(config, "params", {}) or {})

    if strategy_type == "dca":
        return DcaStrategy(
            amount_aud=float(params.get("amount_aud", 100.0)),
            interval_seconds=float(params.get("interval_seconds", 3600.0)),
        )
    if strategy_type == "sma_cross":
        return SmaCrossStrategy(
            fast=int(params.get("fast", 5)),
            slow=int(params.get("slow", 20)),
            order_size_aud=float(params.get("order_size_aud", 250.0)),
        )
    raise ValueError(
        f"unknown strategy type {strategy_type!r} (expected 'dca' or 'sma_cross')"
    )