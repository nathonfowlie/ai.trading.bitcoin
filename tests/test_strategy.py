"""Tests for strategies: DCA scheduling, SMA crossover and Donchian signals.

All times are injected — no wall-clock reads, no network.
"""

from __future__ import annotations

import logging
import random
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from bot.strategy import DonchianChannelStrategy, DcaStrategy, SmaCrossStrategy, build_strategy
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
    with pytest.raises(ValueError, match="dca mode"):
        DcaStrategy(mode="yolo")


# -- DCA value_avg mode (w = 1/price) ------------------------------------------------


def test_dca_value_avg_first_buy_is_exactly_amount_aud():
    # The mean of one weight is that weight, so the first buy is unscaled.
    strategy = DcaStrategy(amount_aud=250.0, interval_seconds=60.0, mode="value_avg")
    orders, _ = feed_prices(strategy, [45_000.0], FakePortfolio())
    assert len(orders) == 1
    assert orders[0].amount_aud == pytest.approx(250.0)
    assert orders[0].side == "buy"
    assert orders[0].strategy == "dca"


def test_dca_value_avg_constant_price_reproduces_fixed_mode():
    prices = [70_000.0] * 4
    value = DcaStrategy(amount_aud=100.0, interval_seconds=60.0, mode="value_avg")
    fixed = DcaStrategy(amount_aud=100.0, interval_seconds=60.0)
    v_orders, _ = feed_prices(value, prices, FakePortfolio())
    f_orders, _ = feed_prices(fixed, prices, FakePortfolio())
    assert [o.amount_aud for o in v_orders] == [o.amount_aud for o in f_orders]
    assert [o.amount_aud for o in v_orders] == [100.0] * 4


def test_dca_value_avg_spend_scales_with_weight():
    # spend = amount_aud * w / mean(w), w = 1/price, mean over buys so far:
    #   p=50  -> w=0.02  mean=0.02      ratio=1.000  spend=100.00
    #   p=50  -> w=0.02  mean=0.02      ratio=1.000  spend=100.00
    #   p=100 -> w=0.01  mean=0.05/3    ratio=0.600  spend=60.00  (richer: less)
    #   p=25  -> w=0.04  mean=0.09/4    ratio=1.778  spend=177.78 (cheaper: more)
    strategy = DcaStrategy(amount_aud=100.0, interval_seconds=60.0, mode="value_avg")
    orders, _ = feed_prices(strategy, [50.0, 50.0, 100.0, 25.0], FakePortfolio())
    amounts = [o.amount_aud for o in orders]
    assert amounts == pytest.approx([100.0, 100.0, 60.0, 177.78])
    assert amounts[3] > 100.0 > amounts[2]  # cheap -> more, rich -> less
    assert orders[2].reason.startswith("DCA (value_avg): buy 60.00 AUD at 100.00")
    assert "weight 0.60x mean" in orders[2].reason


def test_dca_value_avg_rounds_to_cents(caplog):
    # Second buy's weight is ~200x smaller than the mean -> spend rounds to
    # 0.00 AUD: no order is emitted, and the reason is debug-logged.
    strategy = DcaStrategy(amount_aud=1.0, interval_seconds=60.0, mode="value_avg")
    with caplog.at_level(logging.DEBUG, logger="bot.strategy"):
        orders, _ = feed_prices(strategy, [10.0, 100_000.0], FakePortfolio())
    assert len(orders) == 1  # only the first (1.00 AUD) buy
    assert orders[0].amount_aud == pytest.approx(1.0)
    assert all(o.amount_aud == round(o.amount_aud, 2) for o in orders)
    assert any("rounds to 0.00" in r.getMessage() for r in caplog.records)


def test_dca_value_avg_nonpositive_price_skips_buy(caplog):
    # Defensive: 1/price must never divide by zero in a long-running bot.
    strategy = DcaStrategy(amount_aud=100.0, interval_seconds=60.0, mode="value_avg")
    with caplog.at_level(logging.DEBUG, logger="bot.strategy"):
        orders, _ = feed_prices(strategy, [0.0], FakePortfolio())
    assert orders == []
    assert any("non-positive price" in r.getMessage() for r in caplog.records)


def test_dca_value_avg_schedule_unchanged():
    # Scheduling is identical to fixed mode: buy now, then on the interval.
    strategy = DcaStrategy(amount_aud=100.0, interval_seconds=3600.0, mode="value_avg")
    market = make_market(50_000.0)
    portfolio = FakePortfolio()
    assert len(strategy.on_tick(market, portfolio, T0)) == 1
    assert strategy.on_tick(market, portfolio, T0 + timedelta(seconds=3599)) == []
    assert len(strategy.on_tick(market, portfolio, T0 + timedelta(seconds=3600))) == 1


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


# -- Donchian channel -------------------------------------------------------------


def test_donchian_defaults():
    strategy = DonchianChannelStrategy()
    assert strategy.name == "donchian"
    assert strategy.entry_window == 55
    assert strategy.exit_window == 20
    assert strategy.order_size_aud == 250.0


def test_donchian_breakout_buy_above_prior_high():
    strategy = DonchianChannelStrategy(entry_window=5, exit_window=3, order_size_aud=250.0)
    portfolio = FakePortfolio()
    # Five flat days build the channel; the next close above the prior high breaks out.
    orders, _ = feed_prices(strategy, [100.0] * 5 + [110.0], portfolio)
    assert len(orders) == 1
    assert orders[0].side == "buy"
    assert orders[0].amount_aud == 250.0
    assert orders[0].strategy == "donchian"
    assert "breakout" in orders[0].reason


def test_donchian_no_second_buy_while_in_position():
    strategy = DonchianChannelStrategy(entry_window=5, exit_window=3)
    portfolio = FakePortfolio()
    # Breakout on tick 6, then new highs every tick — still exactly one buy.
    orders, _ = feed_prices(strategy, [100.0] * 5 + [110.0, 120.0, 130.0], portfolio)
    assert sum(1 for o in orders if o.side == "buy") == 1
    assert sum(1 for o in orders if o.side == "sell") == 0


def test_donchian_breakdown_sells_full_balance():
    strategy = DonchianChannelStrategy(entry_window=5, exit_window=3, order_size_aud=250.0)
    portfolio = FakePortfolio(btc_balance=0.5)
    orders, _ = feed_prices(
        strategy, [100.0] * 5 + [110.0, 105.0, 100.0, 90.0], portfolio
    )
    sells = [o for o in orders if o.side == "sell"]
    assert len(sells) == 1
    assert sells[0].quantity_btc == pytest.approx(0.5)  # full balance
    assert sells[0].strategy == "donchian"
    assert "breakdown" in sells[0].reason


def test_donchian_no_sell_signal_when_flat():
    strategy = DonchianChannelStrategy(entry_window=5, exit_window=3)
    portfolio = FakePortfolio(btc_balance=0.0)
    # Prices keep sliding below the rolling low while flat: no position, no sell.
    orders, _ = feed_prices(strategy, [100.0] * 5 + [90.0, 80.0, 70.0], portfolio)
    assert orders == []


def test_donchian_warmup_no_signals():
    strategy = DonchianChannelStrategy(entry_window=5, exit_window=3)
    portfolio = FakePortfolio(btc_balance=0.5)
    # Only 4 observations (< entry_window): even a huge spike signals nothing.
    orders, _ = feed_prices(strategy, [100.0] * 4 + [500.0], portfolio)
    assert orders == []


def test_donchian_channel_excludes_current_tick():
    portfolio = FakePortfolio()
    # A close EQUAL to the prior high is not a breakout (strictly greater required).
    equal = DonchianChannelStrategy(entry_window=5, exit_window=3)
    orders, _ = feed_prices(equal, [100.0] * 6, portfolio)
    assert orders == []
    # A close strictly above the prior high is — even by a cent.
    above = DonchianChannelStrategy(entry_window=5, exit_window=3)
    orders, _ = feed_prices(above, [100.0] * 5 + [100.01], portfolio)
    assert len(orders) == 1
    assert orders[0].side == "buy"


def test_donchian_no_repeated_signals_while_condition_persists():
    strategy = DonchianChannelStrategy(entry_window=5, exit_window=3)
    portfolio = FakePortfolio()
    # One breakout tick, then a long run of continued new highs: one buy total.
    orders, _ = feed_prices(strategy, [100.0] * 5 + [110.0] + [120.0] * 10, portfolio)
    assert sum(1 for o in orders if o.side == "buy") == 1
    assert sum(1 for o in orders if o.side == "sell") == 0


def test_donchian_rejects_bad_params():
    with pytest.raises(ValueError):
        DonchianChannelStrategy(entry_window=1)
    with pytest.raises(ValueError):
        DonchianChannelStrategy(exit_window=1)
    with pytest.raises(ValueError):
        DonchianChannelStrategy(order_size_aud=0)
    with pytest.raises(ValueError):
        DonchianChannelStrategy(order_size_aud=-5)


def _ref_pos_donchian(closes, entry, exit_):
    """Verbatim copy of the experiment's ``pos_donchian`` — the signal oracle."""
    out = [0.0] * len(closes)
    position = 0.0
    for i in range(len(closes)):
        if i >= entry:
            hi = max(closes[i - entry : i])
            if position == 0 and closes[i] > hi:
                position = 1.0
        if i >= exit_ and position == 1.0:
            lo = min(closes[i - exit_ : i])
            if closes[i] < lo:
                position = 0.0
        out[i] = position
    return out


def test_donchian_matches_reference_pos_algorithm():
    """The port must reproduce the experiment's signal exactly.

    A deterministic random-walk close series is replayed through both the
    reference ``pos_donchian`` position path and the strategy; every
    position transition must correspond 1:1 to a buy/sell order on the
    same tick.
    """
    rng = random.Random(42)
    closes = [100.0]
    for _ in range(400):
        closes.append(round(closes[-1] * (1 + rng.uniform(-0.03, 0.03)), 2))

    entry, exit_ = 10, 4
    positions = _ref_pos_donchian(closes, entry, exit_)
    expected = []
    for i in range(1, len(positions)):
        if positions[i] > positions[i - 1]:
            expected.append((i, "buy"))
        elif positions[i] < positions[i - 1]:
            expected.append((i, "sell"))
    # Guard against a vacuous pass: the series must exercise both signals.
    assert any(side == "buy" for _, side in expected)
    assert any(side == "sell" for _, side in expected)

    strategy = DonchianChannelStrategy(entry_window=entry, exit_window=exit_)
    balance = 0.0
    actual = []
    for i, price in enumerate(closes):
        portfolio = SimpleNamespace(btc_balance=balance, cash_aud=0.0)
        for order in strategy.on_tick(make_market(price), portfolio, T0 + timedelta(minutes=i)):
            actual.append((i, order.side))
            if order.side == "buy":
                balance += order.amount_aud / price
            else:
                balance = 0.0  # full-balance exit, all-in/all-out like the experiment
    assert actual == expected


# -- factory --------------------------------------------------------------------


class _Section:
    def __init__(self, type_, params):
        self.type = type_
        self.params = params


def test_build_strategy_factory():
    assert isinstance(build_strategy(_Section("dca", {"amount_aud": 50})), DcaStrategy)
    assert isinstance(build_strategy(_Section("sma_cross", {})), SmaCrossStrategy)
    assert isinstance(
        build_strategy(_Section("donchian", {"entry_window": 30})), DonchianChannelStrategy
    )
    with pytest.raises(ValueError, match="dca.*sma_cross.*donchian"):
        build_strategy(_Section("moon_strategy", {}))