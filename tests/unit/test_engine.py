"""Engine unit tests — full cycles with fakes, no network.

Covers: a normal tick, the graceful feed fallback (and its journal event),
risk rejections end to end, and the live-only source failing loudly.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from bot.config import Config, FeedConfig, PaperConfig, RiskConfig, StrategyConfig
from bot.engine import BotEngine
from bot.errors import FeedError
from bot.feed import SampleFeed
from bot.journal import (
    EVENT_FEED_SWITCH,
    EVENT_ORDER_FILLED,
    EVENT_ORDER_REJECTED,
    EVENT_RISK_HALT,
    Journal,
)
from bot.order import Order
from bot.paper import PaperBroker
from bot.risk import RiskLimits, RiskManager
from bot.strategy import DcaStrategy


class FailingFeed:
    """A feed that always fails — simulates an unreachable network."""

    name = "broken_live"

    def get_market_data(self):
        raise FeedError("simulated network outage")

    def close(self):
        pass


def make_config(tmp_path, **overrides) -> Config:
    config = Config(
        feed=FeedConfig(source="auto"),
        strategy=StrategyConfig(type="dca", params={"amount_aud": 100.0, "interval_seconds": 3600.0}),
        risk=RiskConfig(),
        paper=PaperConfig(initial_cash_aud=10_000.0, state_file=str(tmp_path / "state.json")),
        journal=Config().journal,
        config_path=tmp_path / "config.toml",
    )
    config.journal.file = str(tmp_path / "journal.jsonl")
    for key, value in overrides.items():
        setattr(config, key, value)
    return config


def make_engine(tmp_path, feed=None, **config_overrides) -> BotEngine:
    config = make_config(tmp_path, **config_overrides)
    journal = Journal(config.journal_file)
    broker = PaperBroker(
        initial_cash_aud=config.paper.initial_cash_aud,
        fee_rate=config.paper.fee_rate,
        state_path=config.state_file,
    )
    strategy = DcaStrategy(amount_aud=100.0, interval_seconds=3600.0)
    return BotEngine(
        config,
        journal=journal,
        feed=feed if feed is not None else SampleFeed(),
        broker=broker,
        strategy=strategy,
        risk=RiskManager(RiskLimits()),
    )


class FrozenClock:
    def __init__(self, start: datetime):
        self.now = start

    def __call__(self) -> datetime:
        return self.now


def test_run_once_fills_dca_order_and_persists(tmp_path):
    engine = make_engine(tmp_path)
    engine.now_fn = FrozenClock(datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
    result = engine.run_once()

    assert result["orders"] == 1
    assert result["filled"] == 1
    assert result["cash_aud"] == pytest.approx(9_900.0)
    assert result["btc_balance"] > 0

    # State persisted.
    assert engine.broker.state_path.exists()

    # Journal has the full trail.
    events = [r["event"] for r in engine.journal.read()]
    assert EVENT_ORDER_FILLED in events


def test_feed_failure_falls_back_to_sample_and_journals(tmp_path):
    engine = make_engine(tmp_path, feed=FailingFeed())
    engine.now_fn = FrozenClock(datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
    result = engine.run_once()

    # Fell back to the bundled sample feed and still completed the tick.
    assert result["feed"] == "sample"
    assert result["filled"] == 1

    switches = list(engine.journal.events(EVENT_FEED_SWITCH))
    assert len(switches) == 1
    assert switches[0]["from"] == "broken_live"
    assert switches[0]["to"] == "sample"


def test_risk_rejection_is_journaled_end_to_end(tmp_path):
    # A 600 AUD order exceeds the 500 AUD default limit.
    config = make_config(tmp_path)
    journal = Journal(config.journal_file)
    broker = PaperBroker(state_path=config.state_file)

    class BigDca:
        name = "big_dca"

        def on_tick(self, market, portfolio, now):
            return [Order(side="buy", amount_aud=600.0, reason="over limit", strategy="big_dca")]

    engine = BotEngine(
        config,
        journal=journal,
        feed=SampleFeed(),
        broker=broker,
        strategy=BigDca(),
        risk=RiskManager(RiskLimits()),
    )
    result = engine.run_once()
    assert result["filled"] == 0
    assert result["rejected"] == 1

    rejections = list(journal.events(EVENT_ORDER_REJECTED))
    assert len(rejections) == 1
    assert rejections[0]["stage"] == "risk"
    assert "max order size" in rejections[0]["reason"]
    # Cash untouched by a rejected order.
    assert broker.cash_aud == pytest.approx(10_000.0)


def test_live_only_source_fails_loudly_without_fallback(tmp_path):
    config = make_config(tmp_path)
    config.feed.source = "independent_reserve"
    engine = BotEngine(
        config,
        journal=Journal(config.journal_file),
        feed=FailingFeed(),
        broker=PaperBroker(state_path=config.state_file),
        strategy=DcaStrategy(),
        risk=RiskManager(RiskLimits()),
    )
    with pytest.raises(FeedError):
        engine.run_once()
    # No feed_switch journaled: the user pinned live, so we must not silently
    # trade on sample data.
    assert list(engine.journal.events(EVENT_FEED_SWITCH)) == []


def test_daily_loss_halt_blocks_subsequent_orders(tmp_path):
    config = make_config(tmp_path)
    journal = Journal(config.journal_file)
    broker = PaperBroker(state_path=config.state_file)
    # Pre-seed a big realised loss for the *feed's* Sydney date — the engine
    # drives daily-loss state off the market timestamp, not wall time (so a
    # backtest replay keys correctly on the replayed day).
    from bot.timeutil import sydney_today

    feed = SampleFeed()
    first_tick = feed.get_market_data()  # peek at the date the engine will use
    broker.daily_realised[sydney_today(first_tick.timestamp).isoformat()] = -999.0

    engine = BotEngine(
        config,
        journal=journal,
        feed=SampleFeed(),
        broker=broker,
        strategy=DcaStrategy(amount_aud=100.0, interval_seconds=3600.0),
        risk=RiskManager(RiskLimits(max_daily_realised_loss_aud=500.0)),
    )
    result = engine.run_once()
    assert result["filled"] == 0
    assert result["rejected"] == 1
    assert list(journal.events(EVENT_RISK_HALT))  # halt event journaled


# ---------------------------------------------------------------------------
