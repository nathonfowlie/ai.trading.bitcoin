"""Risk limits — the last gate before an order reaches the paper broker.

Every order is checked against four conservative limits (all configurable):

* ``max_order_size_aud``       — largest single **buy** (default 500 AUD).
  Caps exposure-increasing orders only: a position-closing sell whose
  notional exceeds the cap is never blocked by it (the bot must always be
  able to exit a position that grew past the cap), though such sells stay
  subject to every other limit below.
* ``max_total_position_aud``   — largest total BTC position value (default 5000 AUD)
* ``max_daily_realised_loss_aud`` — realised loss that halts trading for the
  rest of the (Australia/Sydney) day (default 500 AUD)
* ``max_open_orders``          — cap on open orders (default 10)

Every rejection carries a human-readable reason, and the engine journals it.
The daily-loss halt is sticky for the calendar day: once tripped, all further
orders are rejected until the Sydney date rolls over.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .order import Order


@dataclass(frozen=True)
class RiskLimits:
    """Configurable risk limits with conservative defaults."""

    max_order_size_aud: float = 500.0
    max_total_position_aud: float = 5000.0
    max_daily_realised_loss_aud: float = 500.0
    max_open_orders: int = 10

    def __post_init__(self) -> None:
        for name in (
            "max_order_size_aud",
            "max_total_position_aud",
            "max_daily_realised_loss_aud",
        ):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if self.max_open_orders < 0:
            raise ValueError("max_open_orders must be >= 0")


@dataclass(frozen=True)
class RiskState:
    """Snapshot of portfolio/market state the risk checks need.

    Built by the engine from the paper broker and the current market tick.
    ``today`` is the Australia/Sydney calendar date (the trading-day boundary
    for the daily-loss halt).
    """

    current_price: float
    position_value_aud: float
    cash_aud: float
    realised_loss_today_aud: float
    open_orders: int
    today: date


@dataclass(frozen=True)
class RiskDecision:
    """Outcome of a risk check.

    ``halted`` is True when this check is the one that tripped the daily-loss
    halt (the engine journals a ``risk_halt`` event in that case).
    """

    allowed: bool
    reason: str = ""
    halted: bool = False


class RiskManager:
    """Checks orders against :class:`RiskLimits`.

    Stateless apart from the daily-halt memory; safe to call once per order.
    """

    def __init__(self, limits: RiskLimits | None = None) -> None:
        self.limits = limits or RiskLimits()
        self._halt_date: date | None = None

    @property
    def halted_today(self) -> bool:
        return self._halt_date is not None

    def check(self, order: Order, state: RiskState) -> RiskDecision:
        """Run every limit against ``order`` and return the first rejection.

        Order of checks (cheapest / most fundamental first):

        1. sanity (positive notional at current price)
        2. daily-loss halt (sticky for the Sydney day)
        3. open-order cap
        4. max single order size (buys only — exits are never size-blocked)
        5. max total position value (buys only)
        """
        limits = self.limits

        # 1. Sanity ---------------------------------------------------------
        if state.current_price <= 0:
            return RiskDecision(False, "invalid market price (<= 0)")
        notional = order.notional_aud(state.current_price)
        if notional <= 0:
            return RiskDecision(False, "order notional must be positive")

        # 2. Daily realised-loss halt ---------------------------------------
        if self._halt_date == state.today:
            return RiskDecision(
                False,
                f"trading halted for {state.today.isoformat()}: daily realised loss "
                f"{state.realised_loss_today_aud:.2f} AUD >= limit "
                f"{limits.max_daily_realised_loss_aud:.2f} AUD",
            )
        if state.realised_loss_today_aud >= limits.max_daily_realised_loss_aud:
            self._halt_date = state.today
            return RiskDecision(
                False,
                f"daily realised loss {state.realised_loss_today_aud:.2f} AUD reached limit "
                f"{limits.max_daily_realised_loss_aud:.2f} AUD - trading halted for "
                f"{state.today.isoformat()}",
                halted=True,
            )

        # 3. Open orders ------------------------------------------------------
        if state.open_orders >= limits.max_open_orders:
            return RiskDecision(
                False,
                f"open order cap reached ({state.open_orders} >= {limits.max_open_orders})",
            )

        # 4. Max single order size (buys grow exposure; closing sells must
        #    never be size-blocked — the bot has to be able to exit a
        #    position that grew past the cap). -------------------------------
        if order.side == "buy" and notional > limits.max_order_size_aud:
            return RiskDecision(
                False,
                f"order size {notional:.2f} AUD exceeds max order size "
                f"{limits.max_order_size_aud:.2f} AUD",
            )

        # 5. Max total position value (buys grow the position) ----------------
        if order.side == "buy":
            projected = state.position_value_aud + notional
            if projected > limits.max_total_position_aud:
                return RiskDecision(
                    False,
                    f"buy would take total position to {projected:.2f} AUD, exceeding max "
                    f"total position {limits.max_total_position_aud:.2f} AUD",
                )

        return RiskDecision(True, "ok")