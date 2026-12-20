"""Regression tests — defect 2: the order-size cap must never block an exit.

Fixed in 8482838 ("fix: backtests run on feed time; order-size cap spares
closing sells"), pinned by 2caec09.  The observed year-backtest failure:
golden-cross buys grew the position past the 500 AUD order cap, then every
death-cross full-balance sell (522 / 914 / 1617 / 2279 AUD) was rejected —
the bot was pinned holding a position it was never allowed to sell.  The cap
limits exposure-increasing orders only; a tripped daily-loss halt still
rejects everything, closing sells included.
"""

from __future__ import annotations

from datetime import date

import pytest

from bot.config import Config, FeedConfig, PaperConfig, RiskConfig, StrategyConfig
from bot.engine import BotEngine
from bot.feed import SampleFeed
from bot.journal import EVENT_ORDER_FILLED, Journal
from bot.order import Order
from bot.paper import Lot, PaperBroker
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


def make_config(tmp_path) -> Config:
    """Minimal engine config for the end-to-end exit test.  Mirrors the
    unit-test helper — duplicated so this regression file stays
    self-contained."""
    config = Config(
        feed=FeedConfig(source="auto"),
        strategy=StrategyConfig(type="dca", params={"amount_aud": 100.0, "interval_seconds": 3600.0}),
        risk=RiskConfig(),
        paper=PaperConfig(initial_cash_aud=10_000.0, state_file=str(tmp_path / "state.json")),
        journal=Config().journal,
        config_path=tmp_path / "config.toml",
    )
    config.journal.file = str(tmp_path / "journal.jsonl")
    return config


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


def test_full_balance_sell_above_order_cap_fills(tmp_path):
    """Defect 2: the bot must always be able to exit.

    The observed year-backtest failure: golden-cross buys grew the position
    past the 500 AUD order cap, then every death-cross full-balance sell
    (522 / 914 / 1617 / 2279 AUD) was rejected — pinned holding a position
    it was never allowed to sell.  The cap limits exposure-increasing orders
    only; a closing sell above it must fill.
    """
    config = make_config(tmp_path)
    journal = Journal(config.journal_file)
    broker = PaperBroker(state_path=config.state_file)
    # Seed a position worth well over the 500 AUD single-order cap.
    broker.lots.append(Lot(quantity_btc=0.02, cost_aud=1_000.0))

    class ExitAll:
        name = "exit_all"

        def on_tick(self, market, portfolio, now):
            if portfolio.btc_balance <= 0:
                return []
            return [
                Order(side="sell", quantity_btc=portfolio.btc_balance,
                      reason="death cross: sell full balance", strategy=self.name)
            ]

    engine = BotEngine(
        config,
        journal=journal,
        feed=SampleFeed(),
        broker=broker,
        strategy=ExitAll(),
        risk=RiskManager(RiskLimits()),  # 500 AUD order-size cap
    )
    result = engine.run_once()
    assert result["filled"] == 1
    assert result["rejected"] == 0
    assert result["btc_balance"] == pytest.approx(0.0)

    fills = list(journal.events(EVENT_ORDER_FILLED))
    assert len(fills) == 1
    assert fills[0]["fill"]["side"] == "sell"
    # The exit's notional really was above the cap (fixture tick ~74k AUD).
    assert fills[0]["fill"]["gross_aud"] > RiskLimits().max_order_size_aud
