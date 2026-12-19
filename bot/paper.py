"""Paper broker — simulated fills, fees, holdings and persisted state.

Fills execute **immediately** at the current market price (no order book
sim, no partial fills in v1 — everything fills against the tick that
triggered it).  Fees use a configurable taker model, defaulting to 0.5%
(Independent Reserve's base tier).

Cost basis is tracked **FIFO** with fees included in the acquisition cost
(and fees netted off sale proceeds), mirroring how incidental costs are
treated in ATO capital-gains record keeping.  Realised gains feed the daily
loss figure the risk manager uses, keyed by Australia/Sydney date.

State is persisted to JSON with an atomic write (temp file + ``os.replace``)
so a crash mid-save cannot corrupt the portfolio.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .errors import BrokerError, InsufficientFundsError
from .order import Order
from .timeutil import sydney_today, utc_now

log = logging.getLogger(__name__)

STATE_VERSION = 1
BTC_QUANTISATION = 8  # 8 decimal places, the exchange's BTC precision
AUD_QUANTISATION = 2  # cents


def _q_btc(x: float) -> float:
    return round(x, BTC_QUANTISATION)


def _q_aud(x: float) -> float:
    return round(x, AUD_QUANTISATION)


@dataclass
class Lot:
    """One FIFO cost-basis lot of BTC.

    ``cost_aud`` is the all-in acquisition cost (price * fees included), so
    the remaining-position cost basis is just the sum of lot costs.
    """

    quantity_btc: float
    cost_aud: float


@dataclass(frozen=True)
class Fill:
    """The result of a simulated execution."""

    timestamp: datetime  # aware UTC
    order_id: str
    side: str
    quantity_btc: float
    price_aud: float
    fee_aud: float
    gross_aud: float  # quantity * price, before fees
    net_aud: float  # buy: -(gross + fee); sell: +(gross - fee)
    realised_gain_aud: float | None  # sells only (FIFO, fees netted)
    cost_basis_remaining_aud: float  # total cost basis of remaining BTC after fill
    cash_aud: float  # cash after fill
    btc_balance: float  # balance after fill
    reason: str = ""

    def as_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "order_id": self.order_id,
            "side": self.side,
            "quantity_btc": self.quantity_btc,
            "price_aud": self.price_aud,
            "fee_aud": self.fee_aud,
            "gross_aud": self.gross_aud,
            "net_aud": self.net_aud,
            "realised_gain_aud": self.realised_gain_aud,
            "cost_basis_remaining_aud": self.cost_basis_remaining_aud,
            "cash_aud": self.cash_aud,
            "btc_balance": self.btc_balance,
            "reason": self.reason,
        }


class PaperBroker:
    """Simulated broker with persisted portfolio state.

    Parameters
    ----------
    initial_cash_aud:
        Starting cash when no state file exists yet.
    fee_rate:
        Taker fee fraction applied to every fill (default 0.005 = 0.5%).
    fill_price:
        Which market price fills execute at: ``"last"``, ``"bid"`` or
        ``"ask"`` (falls back to ``last`` when the tick lacks bid/ask).
    state_path:
        JSON file the portfolio state is persisted to (atomic writes).
    """

    def __init__(
        self,
        initial_cash_aud: float = 10_000.0,
        fee_rate: float = 0.005,
        fill_price: str = "last",
        state_path: Path | str | None = None,
    ) -> None:
        if initial_cash_aud < 0:
            raise ValueError("initial_cash_aud must not be negative")
        if not 0.0 <= fee_rate <= 0.05:
            raise ValueError("fee_rate must be between 0 and 0.05 (0-5%)")
        if fill_price not in ("last", "bid", "ask"):
            raise ValueError("fill_price must be one of last|bid|ask")
        self.initial_cash_aud = float(initial_cash_aud)
        self.fee_rate = float(fee_rate)
        self.fill_price = fill_price
        self.state_path = Path(state_path) if state_path else None

        self.cash_aud: float = float(initial_cash_aud)
        self.lots: list[Lot] = []
        self.realised_gain_aud: float = 0.0
        #: Australia/Sydney date (ISO string) -> net realised P&L that day.
        self.daily_realised: dict[str, float] = {}
        self.created_utc: datetime | None = None
        self.updated_utc: datetime | None = None

    # -- portfolio views (used by strategies and the risk manager) ----------

    @property
    def btc_balance(self) -> float:
        return _q_btc(sum(lot.quantity_btc for lot in self.lots))

    @property
    def position_cost_aud(self) -> float:
        """FIFO cost basis of the remaining position (fees included)."""
        return _q_aud(sum(lot.cost_aud for lot in self.lots))

    def position_value_aud(self, price: float) -> float:
        """Mark-to-market value of the BTC position at ``price``."""
        return _q_aud(self.btc_balance * price)

    @property
    def open_orders(self) -> int:
        """v1 fills immediately, so there are never open orders.

        The property exists so the risk manager's open-order cap is wired to
        a real portfolio signal and can be lifted unchanged when v2 adds
        resting orders.
        """
        return 0

    def realised_loss_today_aud(self, today=None) -> float:
        """Realised loss (positive number) for the given Sydney date."""
        today = today or sydney_today()
        net = self.daily_realised.get(today.isoformat(), 0.0)
        return _q_aud(max(0.0, -net))

    # -- order execution -----------------------------------------------------

    def _fill_price_for(self, market) -> float:
        price = getattr(market, self.fill_price, None)
        if price is None:
            price = market.last_price
        price = float(price)
        if price <= 0:
            raise BrokerError(f"market price must be positive, got {price}")
        return price

    def submit(self, order: Order, market) -> Fill:
        """Execute ``order`` immediately against ``market``.

        Raises :class:`BotError` subclasses when the order cannot be filled
        (insufficient cash/BTC, bad price).  The engine journals the outcome
        either way.
        """
        price = self._fill_price_for(market)
        timestamp = getattr(market, "timestamp", None)
        if timestamp is None:
            timestamp = utc_now()

        if order.side == "buy":
            fill = self._buy(order, price, timestamp)
        else:
            fill = self._sell(order, price, timestamp)

        self.updated_utc = timestamp
        return fill

    def _buy(self, order: Order, price: float, timestamp: datetime) -> Fill:
        if order.amount_aud is not None:
            # All-in budget: quantity + fee must fit within amount_aud.
            gross = order.amount_aud / (1.0 + self.fee_rate)
        else:
            gross = order.quantity_btc * price  # type: ignore[misc]
        fee = _q_aud(gross * self.fee_rate)
        total_cost = _q_aud(gross + fee)
        quantity = _q_btc(gross / price)
        if quantity <= 0:
            raise InsufficientFundsError("order quantity rounds to zero at current price")
        if total_cost > self.cash_aud + 1e-9:
            raise InsufficientFundsError(
                f"buy needs {total_cost:.2f} AUD but only {self.cash_aud:.2f} AUD cash available"
            )
        self.cash_aud = _q_aud(self.cash_aud - total_cost)
        self.lots.append(Lot(quantity_btc=quantity, cost_aud=total_cost))
        return Fill(
            timestamp=timestamp,
            order_id=order.id,
            side="buy",
            quantity_btc=quantity,
            price_aud=price,
            fee_aud=fee,
            gross_aud=_q_aud(gross),
            net_aud=-total_cost,
            realised_gain_aud=None,
            cost_basis_remaining_aud=self.position_cost_aud,
            cash_aud=self.cash_aud,
            btc_balance=self.btc_balance,
            reason=order.reason,
        )

    def _sell(self, order: Order, price: float, timestamp: datetime) -> Fill:
        quantity = order.quantity_btc
        if quantity is None:
            # AUD-denominated sell: spend the full balance's worth?  v1 only
            # supports exact-quantity sells; refuse rather than guess.
            raise BrokerError("sell orders must specify quantity_btc")
        quantity = _q_btc(quantity)
        if quantity > self.btc_balance + 1e-9:
            raise InsufficientFundsError(
                f"sell wants {quantity} BTC but balance is {self.btc_balance} BTC"
            )
        quantity = min(quantity, self.btc_balance)
        gross = _q_aud(quantity * price)
        fee = _q_aud(gross * self.fee_rate)
        proceeds = _q_aud(gross - fee)

        # FIFO consumption: cost basis taken includes acquisition fees.
        remaining = quantity
        cost_taken = 0.0
        while remaining > 1e-12 and self.lots:
            lot = self.lots[0]
            take = min(remaining, lot.quantity_btc)
            cost_taken += lot.cost_aud * (take / lot.quantity_btc)
            if take >= lot.quantity_btc - 1e-12:
                self.lots.pop(0)
            else:
                lot.quantity_btc = _q_btc(lot.quantity_btc - take)
                lot.cost_aud = _q_aud(lot.cost_aud * (lot.quantity_btc / (lot.quantity_btc + take)))
            remaining = _q_btc(remaining - take)

        cost_taken = _q_aud(cost_taken)
        realised = _q_aud(proceeds - cost_taken)
        self.cash_aud = _q_aud(self.cash_aud + proceeds)
        self.realised_gain_aud = _q_aud(self.realised_gain_aud + realised)

        day = sydney_today(timestamp).isoformat()
        self.daily_realised[day] = _q_aud(self.daily_realised.get(day, 0.0) + realised)

        return Fill(
            timestamp=timestamp,
            order_id=order.id,
            side="sell",
            quantity_btc=quantity,
            price_aud=price,
            fee_aud=fee,
            gross_aud=gross,
            net_aud=proceeds,
            realised_gain_aud=realised,
            cost_basis_remaining_aud=self.position_cost_aud,
            cash_aud=self.cash_aud,
            btc_balance=self.btc_balance,
            reason=order.reason,
        )

    # -- persistence ----------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "version": STATE_VERSION,
            "cash_aud": self.cash_aud,
            "lots": [{"quantity_btc": lot.quantity_btc, "cost_aud": lot.cost_aud} for lot in self.lots],
            "realised_gain_aud": self.realised_gain_aud,
            "daily_realised": self.daily_realised,
            "fee_rate": self.fee_rate,
            "fill_price": self.fill_price,
            "created_utc": self.created_utc.isoformat() if self.created_utc else None,
            "updated_utc": self.updated_utc.isoformat() if self.updated_utc else None,
        }

    @classmethod
    def from_dict(cls, data: dict, state_path: Path | str | None = None) -> "PaperBroker":
        version = data.get("version")
        if version != STATE_VERSION:
            raise BrokerError(f"unsupported portfolio state version {version!r}")
        broker = cls(
            # Cash may legitimately be 0 after spending; the positive-cash
            # rule is enforced at config level, not on state reload.
            initial_cash_aud=max(float(data.get("cash_aud", 0.0)), 0.0),
            fee_rate=float(data.get("fee_rate", 0.005)),
            fill_price=str(data.get("fill_price", "last")),
            state_path=state_path,
        )
        broker.cash_aud = float(data["cash_aud"])
        broker.lots = [
            Lot(quantity_btc=float(l["quantity_btc"]), cost_aud=float(l["cost_aud"]))
            for l in data.get("lots", [])
        ]
        broker.realised_gain_aud = float(data.get("realised_gain_aud", 0.0))
        broker.daily_realised = {str(k): float(v) for k, v in data.get("daily_realised", {}).items()}
        broker.created_utc = _parse_dt(data.get("created_utc"))
        broker.updated_utc = _parse_dt(data.get("updated_utc"))
        return broker

    def load(self) -> bool:
        """Load persisted state if the state file exists.

        Returns True when state was loaded, False when starting fresh.
        """
        if self.state_path is None or not self.state_path.exists():
            return False
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise BrokerError(f"cannot read portfolio state {self.state_path}: {exc}") from exc
        fresh = self.from_dict(data, state_path=self.state_path)
        self.cash_aud = fresh.cash_aud
        self.lots = fresh.lots
        self.realised_gain_aud = fresh.realised_gain_aud
        self.daily_realised = fresh.daily_realised
        self.created_utc = fresh.created_utc
        self.updated_utc = fresh.updated_utc
        log.info("loaded portfolio state from %s", self.state_path)
        return True

    def save(self) -> None:
        """Atomically persist the portfolio state (temp file + os.replace)."""
        if self.state_path is None:
            return
        if self.created_utc is None:
            self.created_utc = datetime.now(self.updated_utc.tzinfo if self.updated_utc else None)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        payload = json.dumps(self.to_dict(), indent=1) + "\n"
        tmp_path.write_text(payload, encoding="utf-8", newline="\n")
        os.replace(tmp_path, self.state_path)
        log.debug("saved portfolio state to %s", self.state_path)


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None