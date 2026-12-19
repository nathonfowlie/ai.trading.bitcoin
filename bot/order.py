"""The order model shared by strategies, the risk manager and the paper broker.

Strategies emit :class:`Order` intents.  An order is denominated either in
AUD (``amount_aud`` — what the owner wants to spend/receive) or in BTC
(``quantity_btc`` — an exact quantity, e.g. "sell everything").  The paper
broker converts to a fill against the current market price.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

Side = Literal["buy", "sell"]

SIDES = ("buy", "sell")


@dataclass(frozen=True)
class Order:
    """A proposed (not yet risk-checked, not yet filled) order.

    Exactly one of ``amount_aud`` / ``quantity_btc`` should be set.  For a
    buy, ``amount_aud`` is an *all-in* budget: fees are paid out of it.
    """

    side: Side
    amount_aud: float | None = None
    quantity_btc: float | None = None
    reason: str = ""
    strategy: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def __post_init__(self) -> None:
        if self.side not in SIDES:
            raise ValueError(f"order side must be one of {SIDES}, got {self.side!r}")
        if (self.amount_aud is None) == (self.quantity_btc is None):
            raise ValueError("order must set exactly one of amount_aud / quantity_btc")
        if self.amount_aud is not None and self.amount_aud <= 0:
            raise ValueError("amount_aud must be positive")
        if self.quantity_btc is not None and self.quantity_btc <= 0:
            raise ValueError("quantity_btc must be positive")

    def notional_aud(self, price: float) -> float:
        """Approximate AUD value of the order at ``price``.

        For buys denominated in AUD this is the budget itself; for BTC-
        denominated orders it is ``quantity * price``.
        """
        if self.amount_aud is not None:
            return self.amount_aud
        assert self.quantity_btc is not None
        return self.quantity_btc * price

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "side": self.side,
            "amount_aud": self.amount_aud,
            "quantity_btc": self.quantity_btc,
            "reason": self.reason,
            "strategy": self.strategy,
        }