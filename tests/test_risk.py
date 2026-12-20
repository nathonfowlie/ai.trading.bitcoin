"""Tests for the risk manager — every limit must demonstrably block orders."""

from __future__ import annotations

from datetime import date

import pytest

from bot.order import Order
from bot.risk import RiskLimits, RiskManager, RiskState

TODAY = date(2026, 12, 20)


def make_state(**overrides) -> RiskState:
    base = dict(
        current_price=50_000.0,
        position_value_aud=0.0,
        cash_aud=10_000.0,
        realised_loss_today_aud=0.0,
        open_orders=0,
        today=TODAY,
    )
    base.update(overrides)
    return RiskState(**base)


@pytest.fixture
def risk():
    return RiskManager(RiskLimits())  # 500 / 5000 / 500 / 10 defaults


def test_under_limits_is_allowed(risk):
    decision = risk.check(Order(side="buy", amount_aud=400.0), make_state())
    assert decision.allowed


def test_order_size_limit_blocks(risk):
    decision = risk.check(Order(side="buy", amount_aud=600.0), make_state())
    assert not decision.allowed
    assert "max order size" in decision.reason


def test_order_size_limit_uses_quantity_notional(risk):
    # 0.2 BTC * 50,000 = 10,000 AUD -> over the 500 AUD single-order cap
    decision = risk.check(Order(side="buy", quantity_btc=0.2), make_state())
    assert not decision.allowed
    assert "max order size" in decision.reason


def test_position_limit_blocks_growing_buy(risk):
    state = make_state(position_value_aud=4_800.0)
    decision = risk.check(Order(side="buy", amount_aud=300.0), state)
    assert not decision.allowed
    assert "max total position" in decision.reason


def test_position_limit_allows_sell(risk):
    state = make_state(position_value_aud=4_900.0)
    decision = risk.check(Order(side="sell", quantity_btc=0.01), state)
    assert decision.allowed


def test_order_size_cap_does_not_block_exits(risk):
    # Regression (defect 2): max_order_size_aud caps exposure-increasing
    # orders only.  0.02 BTC * 50,000 = 1,000 AUD — double the 500 AUD cap —
    # must still be allowed, or the bot can never exit a position that grew
    # past the cap (the observed death-cross lockup).
    decision = risk.check(Order(side="sell", quantity_btc=0.02), make_state())
    assert decision.allowed


def test_halt_rejects_sells_too(risk):
    # The daily-loss halt rejects *everything* once tripped — closing sells
    # included (they are only exempt from the order-size cap, not the halt).
    state = make_state(realised_loss_today_aud=999.0)
    decision = risk.check(Order(side="sell", quantity_btc=0.02), state)
    assert not decision.allowed
    assert "halted" in decision.reason


def test_open_orders_cap_blocks(risk):
    state = make_state(open_orders=10)
    decision = risk.check(Order(side="buy", amount_aud=100.0), state)
    assert not decision.allowed
    assert "open order cap" in decision.reason


def test_daily_loss_limit_halts_and_sticks(risk):
    state = make_state(realised_loss_today_aud=500.0)
    decision = risk.check(Order(side="buy", amount_aud=100.0), state)
    assert not decision.allowed
    assert decision.halted
    assert "halted" in decision.reason

    # Even with zero further losses, the halt sticks for the same Sydney day.
    decision2 = risk.check(Order(side="buy", amount_aud=100.0), make_state())
    assert not decision2.allowed
    assert "halted" in decision2.reason
    assert not decision2.halted  # only the tripping check reports halted=True


def test_halt_resets_next_day(risk):
    risk.check(Order(side="buy", amount_aud=100.0), make_state(realised_loss_today_aud=999.0))
    assert risk.halted_today
    tomorrow = date(2026, 12, 21)
    decision = risk.check(
        Order(side="buy", amount_aud=100.0),
        make_state(today=tomorrow, realised_loss_today_aud=0.0),
    )
    assert decision.allowed


def test_invalid_price_rejected(risk):
    decision = risk.check(Order(side="buy", amount_aud=100.0), make_state(current_price=0.0))
    assert not decision.allowed


def test_limits_must_be_positive():
    with pytest.raises(ValueError):
        RiskLimits(max_order_size_aud=0)
    with pytest.raises(ValueError):
        RiskLimits(max_open_orders=-1)