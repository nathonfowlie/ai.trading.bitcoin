"""Tests for strategies: DCA scheduling and SMA crossover signals.

All times are injected — no wall-clock reads, no network.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from bot.strategy import DcaStrategy, SmaCrossStrategy, build_strategy
from tests.conftest import FakePortfolio, make_market

T0 = datetime(2026, 12, 20, 0, 0, 0, tzinfo=timezone.utc)


# -- DCA ----------------------------------------------------------------------


def test_dca_buys_immediately_then_on_schedule():
    strategy = DcaStrategy(amount_aud=100.0, interval_seconds=3600.0)
    market = make_market(50_000.0)
    portfolio = FakePortfolio()

    orders = strategy.on_tick(market, portfolio, T0)
    assert len(orders) == 1
    assert orders[0].side == "buy"
    assert orders[0].amount_aud == 100.0

    # One second before the interval elapses: nothing.
    assert strategy.on_tick(market, portfolio, T0 + timedelta(seconds=3599)) == []
    # Exactly at the interval: buy again.
    orders = strategy.on_tick(market, portfolio, T0 + timedelta(seconds=3600))
    assert len(orders) == 1


def test_dca_rejects_bad_params():
    with pytest.raises(ValueError):
        DcaStrategy(amount_aud=0)
    with pytest.raises(ValueError):
        DcaStrategy(interval_seconds=-5)


# -- SMA cross ------------------------------------------------------------------


def feed_prices(strategy, prices, portfolio=None, start=T0):
    """Run a price series through the strategy, collecting orders."""
    portfolio = portfolio or FakePortfolio()
    orders = []
    for i, price in enumerate(prices):
        now = start + timedelta(minutes=i)
        orders.extend(strategy.on_tick(make_market(price), portfolio, now))
    return orders, portfolio


def test_sma_cross_warmup_then_golden_cross():
    strategy = SmaCrossStrategy(fast=2, slow=4, order_size_aud=250.0)
    portfolio = FakePortfolio(btc_balance=0.0)

    # Flat prices: no cross (fast == slow throughout).
    orders, _ = feed_prices(strategy, [100.0] * 6, portfolio)
    assert orders == []

    # Jump up: fast SMA crosses above slow SMA -> exactly one buy.
    orders, _ = feed_prices(strategy, [100.0, 100.0, 100.0, 100.0, 200.0], portfolio)
    buys = [o for o in orders if o.side == "buy"]
    assert len(buys) == 1
    assert buys[0].amount_aud == 250.0
    assert "golden cross" in buys[0].reason


def test_sma_death_cross_sells_full_balance():
    strategy = SmaCrossStrategy(fast=2, slow=4, order_size_aud=250.0)
    portfolio = FakePortfolio(btc_balance=0.5)

    prices = [100.0] * 4        # warm-up
    prices += [200.0]           # golden cross (buy)
    prices += [200.0, 200.0]    # stay above
    prices += [50.0]            # crash -> death cross
    orders, _ = feed_prices(strategy, prices, portfolio)

    sells = [o for o in orders if o.side == "sell"]
    assert len(sells) == 1
    assert sells[0].quantity_btc == pytest.approx(0.5)  # full balance
    assert "death cross" in sells[0].reason


def test_sma_cross_no_duplicate_signals_while_above():
    strategy = SmaCrossStrategy(fast=2, slow=4, order_size_aud=250.0)
    portfolio = FakePortfolio(btc_balance=0.0)
    orders, _ = feed_prices(strategy, [100.0] * 4 + [200.0] * 6, portfolio)
    # One golden cross -> exactly one buy, not one per tick above.
    assert sum(1 for o in orders if o.side == "buy") == 1


def test_sma_death_cross_without_balance_is_noop():
    strategy = SmaCrossStrategy(fast=2, slow=4, order_size_aud=250.0)
    portfolio = FakePortfolio(btc_balance=0.0)
    # Golden cross on tick 5, then a crash sharp enough to cross back down.
    orders, _ = feed_prices(strategy, [100.0] * 4 + [200.0, 200.0, 50.0], portfolio)
    assert all(o.side != "sell" for o in orders)  # nothing to sell
    assert sum(1 for o in orders if o.side == "buy") == 1


def test_sma_rejects_bad_params():
    with pytest.raises(ValueError):
        SmaCrossStrategy(fast=10, slow=5)
    with pytest.raises(ValueError):
        SmaCrossStrategy(order_size_aud=0)


# -- factory --------------------------------------------------------------------


class _Section:
    def __init__(self, type_, params):
        self.type = type_
        self.params = params


def test_build_strategy_factory():
    assert isinstance(build_strategy(_Section("dca", {"amount_aud": 50})), DcaStrategy)
    assert isinstance(build_strategy(_Section("sma_cross", {})), SmaCrossStrategy)
    with pytest.raises(ValueError):
        build_strategy(_Section("moon_strategy", {}))