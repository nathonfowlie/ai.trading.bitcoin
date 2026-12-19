"""Tests for the paper broker: fills, fees, FIFO cost basis, persistence."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from bot.errors import InsufficientFundsError
from bot.order import Order
from bot.paper import PaperBroker


def test_buy_reduces_cash_and_records_lot(broker, market):
    fill = broker.submit(Order(side="buy", amount_aud=500.0), market)
    # All-in budget: gross = 500 / 1.005, fee = gross * 0.005 (rounded to cents)
    assert fill.side == "buy"
    assert fill.quantity_btc == pytest.approx(500.0 / 1.005 / 50_000.0, rel=1e-6)
    assert fill.fee_aud == pytest.approx(round((500.0 / 1.005) * 0.005, 2), abs=1e-9)
    assert fill.net_aud == pytest.approx(-500.0, rel=1e-9)
    assert broker.cash_aud == pytest.approx(9_500.0, rel=1e-9)
    assert broker.btc_balance == pytest.approx(fill.quantity_btc)
    assert broker.position_cost_aud == pytest.approx(500.0, rel=1e-9)


def test_sell_fees_are_netted_from_proceeds(broker, market):
    broker.submit(Order(side="buy", quantity_btc=0.01), market)  # @ 50,000
    broker.cash_aud = 10_000.0  # isolate the sell arithmetic
    fill = broker.submit(Order(side="sell", quantity_btc=0.01), market)
    assert fill.gross_aud == pytest.approx(500.0)
    assert fill.fee_aud == pytest.approx(2.5)
    assert fill.net_aud == pytest.approx(497.5)
    assert broker.btc_balance == pytest.approx(0.0)


def test_fifo_cost_basis_and_realised_gain(broker, market):
    # Buy 0.01 @ 50,000 (cost 500 + fee), then price rises; sell at 60,000.
    broker.submit(Order(side="buy", quantity_btc=0.01), market)
    from bot.feed import MarketData

    high_market = MarketData(
        primary="Xbt", secondary="Aud",
        timestamp=datetime(2026, 12, 21, tzinfo=timezone.utc),
        last_price=60_000.0, source="test",
    )
    fill = broker.submit(Order(side="sell", quantity_btc=0.01), high_market)
    # Cost basis includes the 0.5% acquisition fee: 500 * 1.005 = 502.50
    expected_cost = 500.0 * 1.005
    proceeds = 600.0 * 0.995  # 60,000 * 0.01 less 0.5% fee
    assert fill.realised_gain_aud == pytest.approx(proceeds - expected_cost, rel=1e-6)
    assert fill.realised_gain_aud > 0


def test_fifo_consumes_oldest_lot_first(broker, market):
    from bot.feed import MarketData

    low = MarketData(primary="Xbt", secondary="Aud",
                     timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
                     last_price=40_000.0, source="test")
    high = MarketData(primary="Xbt", secondary="Aud",
                      timestamp=datetime(2026, 6, 1, tzinfo=timezone.utc),
                      last_price=60_000.0, source="test")
    broker.submit(Order(side="buy", quantity_btc=0.01), low)   # lot A @ 40k
    broker.submit(Order(side="buy", quantity_btc=0.01), high)  # lot B @ 60k
    # Sell 0.01 -> must consume lot A (the 40k lot), realising a big gain.
    sell_market = MarketData(primary="Xbt", secondary="Aud",
                             timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
                             last_price=70_000.0, source="test")
    fill = broker.submit(Order(side="sell", quantity_btc=0.01), sell_market)
    # Remaining lot should be the 60k one.
    assert broker.lots[0].quantity_btc == pytest.approx(0.01)
    # Gain measured against the 40k cost basis, not the 60k one.
    assert fill.realised_gain_aud > (70_000 * 0.01 * 0.995 - 60_000 * 0.01 * 1.005)


def test_buy_insufficient_cash_raises(broker, market):
    broker.cash_aud = 100.0
    with pytest.raises(InsufficientFundsError):
        broker.submit(Order(side="buy", amount_aud=500.0), market)


def test_sell_insufficient_btc_raises(broker, market):
    with pytest.raises(InsufficientFundsError):
        broker.submit(Order(side="sell", quantity_btc=1.0), market)


def test_fill_price_bid_and_ask(broker):
    from bot.feed import MarketData

    m = MarketData(primary="Xbt", secondary="Aud",
                   timestamp=datetime(2026, 12, 20, tzinfo=timezone.utc),
                   last_price=50_000.0, bid=49_000.0, ask=51_000.0, source="test")
    broker.fill_price = "ask"
    fill = broker.submit(Order(side="buy", quantity_btc=0.01), m)
    assert fill.price_aud == pytest.approx(51_000.0)
    broker.fill_price = "bid"
    fill = broker.submit(Order(side="sell", quantity_btc=0.01), m)
    assert fill.price_aud == pytest.approx(49_000.0)


def test_state_persistence_roundtrip(broker, market):
    broker.submit(Order(side="buy", amount_aud=500.0), market)
    broker.save()
    assert broker.state_path.exists()

    restored = PaperBroker(state_path=broker.state_path)
    assert restored.load() is True
    assert restored.cash_aud == pytest.approx(broker.cash_aud)
    assert restored.btc_balance == pytest.approx(broker.btc_balance)
    assert len(restored.lots) == 1


def test_save_is_atomic_no_tmp_leftover(broker, market):
    broker.submit(Order(side="buy", amount_aud=100.0), market)
    broker.save()
    tmp = broker.state_path.with_suffix(broker.state_path.suffix + ".tmp")
    assert not tmp.exists()  # os.replace consumed it
    # File is valid JSON.
    json.loads(broker.state_path.read_text(encoding="utf-8"))


def test_load_missing_state_returns_false(broker):
    assert broker.load() is False


def test_daily_realised_loss_tracks_sydney_day(broker, market):
    # A losing sell should register a positive "loss today" figure.
    broker.submit(Order(side="buy", quantity_btc=0.01), market)  # @ 50k
    from bot.feed import MarketData

    cheap = MarketData(primary="Xbt", secondary="Aud",
                       timestamp=datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc),
                       last_price=40_000.0, source="test")
    broker.submit(Order(side="sell", quantity_btc=0.01), cheap)
    assert broker.realised_gain_aud < 0
    assert broker.realised_loss_today_aud() > 0