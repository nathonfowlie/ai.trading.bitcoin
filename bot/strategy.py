"""Rule-based strategies that emit order intents.

Three built-ins:

* :class:`DcaStrategy` — buy on a schedule: a fixed AUD amount (``fixed``,
  the default) or value-averaged (``value_avg``: weight ``1/price`` — spend
  more AUD when price is low).
* :class:`SmaCrossStrategy` — short/long simple-moving-average crossover
  (the demo strategy): buy on a golden cross, sell everything on a death
  cross.
* :class:`DonchianChannelStrategy` — Donchian channel breakout (the default
  strategy): buy a close above the prior N-day high, sell on a close below
  the prior M-day low (long-only, cash otherwise).  The best-performing
  family of the cross-strategy experiment over the last year, mostly by
  staying flat.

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
    """Buy on a schedule: a fixed AUD amount, or value-averaged.

    The first tick after start (re)buys immediately; subsequent buys happen
    once the interval has elapsed.  ``now`` is injected by the engine.

    ``mode`` selects the allocation rule:

    * ``"fixed"`` (default) — every buy is ``amount_aud``.
    * ``"value_avg"`` — each buy is scaled by the current price's weight
      relative to the mean weight since the first buy, ``w = 1/price``::

          spend = amount_aud * w / mean(w)

      so more AUD is spent when price is low and less when high (the
      DCA-variant experiment's winner: it beat fixed DCA in 11 of 11
      start-date windows over ten years).  The first buy is exactly
      ``amount_aud`` (the mean of one weight is that weight) and a constant
      price reproduces fixed mode exactly.

    The strategy only scales ``amount_aud`` — fees stay with the paper
    engine, and the risk caps still apply to every buy.
    """

    name = "dca"

    def __init__(
        self,
        amount_aud: float = 100.0,
        interval_seconds: float = 3600.0,
        mode: str = "fixed",
    ) -> None:
        if amount_aud <= 0:
            raise ValueError("dca amount_aud must be positive")
        if interval_seconds <= 0:
            raise ValueError("dca interval_seconds must be positive")
        if mode not in ("fixed", "value_avg"):
            raise ValueError("dca mode must be 'fixed' or 'value_avg'")
        self.amount_aud = float(amount_aud)
        self.interval_seconds = float(interval_seconds)
        self.mode = mode
        self._last_buy: datetime | None = None
        # value_avg state: running sum of weights (1/price) and buy-tick count.
        self._weight_sum: float = 0.0
        self._buy_count: int = 0

    def on_tick(self, market, portfolio: PortfolioView, now: datetime) -> list[Order]:
        if self._last_buy is not None and (now - self._last_buy).total_seconds() < self.interval_seconds:
            return []
        self._last_buy = now
        if self.mode == "fixed":
            return [
                Order(
                    side="buy",
                    amount_aud=self.amount_aud,
                    reason=f"DCA: buy {self.amount_aud:.2f} AUD (interval {self.interval_seconds:.0f}s)",
                    strategy=self.name,
                )
            ]
        return self._value_avg_buy(market)

    def _value_avg_buy(self, market) -> list[Order]:
        """One value-averaged buy: spend scaled by ``w / mean(w)``, ``w = 1/price``."""
        price = float(market.last_price)
        if price <= 0:
            log.debug("value_avg DCA: non-positive price %.2f; skipping buy", price)
            return []
        weight = 1.0 / price
        self._weight_sum += weight
        self._buy_count += 1  # the current tick counts towards the mean
        mean_weight = self._weight_sum / self._buy_count
        ratio = weight / mean_weight
        spend = round(self.amount_aud * ratio, 2)
        if spend <= 0.0:
            log.debug(
                "value_avg DCA: buy rounds to 0.00 AUD (weight %.6g vs mean %.6g); skipping",
                weight,
                mean_weight,
            )
            return []
        return [
            Order(
                side="buy",
                amount_aud=spend,
                reason=(
                    f"DCA (value_avg): buy {spend:.2f} AUD at {price:.2f} "
                    f"(weight {ratio:.2f}x mean)"
                ),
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
# Donchian channel breakout
# ---------------------------------------------------------------------------


class DonchianChannelStrategy:
    """Donchian channel breakout — buy N-day highs, sell M-day lows.

    Ported from the reference ``pos_donchian`` of the cross-strategy
    experiment (pre-specified 55/20 parameters, textbook Donchian):

    * **Entry**: the close breaks strictly ABOVE the highest close of the
      previous ``entry_window`` ticks while flat -> buy ``order_size_aud``.
    * **Exit**: the close breaks strictly BELOW the lowest close of the
      previous ``exit_window`` ticks while in position -> sell the full BTC
      balance (like the death cross above).

    Long-only: cash otherwise.  The channel excludes the current tick
    (``closes[i-window:i]`` in the reference), signals fire only on the tick
    where the breakout/breakdown happens — never every tick while the
    condition holds — and the strategy warms up until ``entry_window``
    observations have accrued.
    """

    name = "donchian"

    def __init__(
        self,
        entry_window: int = 55,
        exit_window: int = 20,
        order_size_aud: float = 250.0,
    ) -> None:
        if entry_window < 2 or exit_window < 2:
            raise ValueError("donchian requires entry_window >= 2 and exit_window >= 2")
        if order_size_aud <= 0:
            raise ValueError("donchian order_size_aud must be positive")
        self.entry_window = int(entry_window)
        self.exit_window = int(exit_window)
        self.order_size_aud = float(order_size_aud)
        #: Recent closes, the tick's last price IS the series (as sma_cross).
        self._prices: deque[float] = deque(maxlen=max(self.entry_window, self.exit_window))
        self._in_position: bool = False

    def on_tick(self, market, portfolio: PortfolioView, now: datetime) -> list[Order]:
        price = float(market.last_price)
        # Channel = observations BEFORE the current tick, so evaluate against
        # the deque before appending today's close (the reference's
        # closes[i-window:i] slice is exclusive of the current bar).
        history = list(self._prices)
        orders: list[Order] = []

        # Entry: strictly above the prior entry_window high, while flat.
        if not self._in_position and len(history) >= self.entry_window:
            channel_high = max(history[-self.entry_window :])
            if price > channel_high:
                self._in_position = True
                orders.append(
                    Order(
                        side="buy",
                        amount_aud=self.order_size_aud,
                        reason=(
                            f"Donchian breakout: {price:.2f} above "
                            f"{self.entry_window}-day high {channel_high:.2f}"
                        ),
                        strategy=self.name,
                    )
                )

        # Exit: strictly below the prior exit_window low, while in position.
        # Checked after entry, matching the reference's same-tick order.
        if self._in_position and len(history) >= self.exit_window:
            channel_low = min(history[-self.exit_window :])
            if price < channel_low:
                self._in_position = False
                balance = float(portfolio.btc_balance)
                if balance > 0:
                    orders.append(
                        Order(
                            side="sell",
                            quantity_btc=balance,
                            reason=(
                                f"Donchian breakdown: {price:.2f} below "
                                f"{self.exit_window}-day low {channel_low:.2f}; sell full balance"
                            ),
                            strategy=self.name,
                        )
                    )
                else:
                    log.debug("donchian breakdown with no BTC balance; nothing to sell")

        self._prices.append(price)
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
            mode=str(params.get("mode", "fixed")),
        )
    if strategy_type == "sma_cross":
        return SmaCrossStrategy(
            fast=int(params.get("fast", 5)),
            slow=int(params.get("slow", 20)),
            order_size_aud=float(params.get("order_size_aud", 250.0)),
        )
    if strategy_type == "donchian":
        return DonchianChannelStrategy(
            entry_window=int(params.get("entry_window", 55)),
            exit_window=int(params.get("exit_window", 20)),
            order_size_aud=float(params.get("order_size_aud", 250.0)),
        )
    raise ValueError(
        f"unknown strategy type {strategy_type!r} (expected 'dca', 'sma_cross' or 'donchian')"
    )