"""Engine wiring integration test — config factory + feed + engine + journal.

Moved out of the unit engine tests: this exercises the ``build_strategy``
factory wiring, the sample feed and the journal through a full engine
replay — several units wired together, which is what integration means
here.
"""

from __future__ import annotations

import pytest

from bot.config import Config, FeedConfig, PaperConfig, RiskConfig, StrategyConfig
from bot.engine import BotEngine
from bot.feed import SampleFeed
from bot.journal import EVENT_ORDER_FILLED, Journal
from bot.paper import PaperBroker
from bot.risk import RiskLimits, RiskManager
from bot.strategy import DonchianChannelStrategy, build_strategy


def make_config(tmp_path) -> Config:
    """Minimal engine config for the replay.  Mirrors the unit-test helper —
    duplicated so this integration file stays self-contained."""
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


def test_donchian_engine_replays_breakout_and_breakdown(tmp_path, make_daily_feed):
    """Engine-level: a donchian config over a synthetic daily feed journals its trades.

    entry_window=10 / exit_window=5 over a 16-day series: ten flat days
    build the channel, day 11 closes above the 10-day high (breakout buy),
    four flat days follow, then a close below the 5-day low (breakdown —
    full-balance sell).  Built through ``build_strategy`` so the factory
    wiring is covered too.
    """
    prices = [100.0] * 10 + [110.0] + [100.0] * 4 + [90.0]
    feed_path = make_daily_feed(prices)
    config = make_config(tmp_path)
    strategy = build_strategy(
        StrategyConfig(type="donchian", params={"entry_window": 10, "exit_window": 5})
    )
    assert isinstance(strategy, DonchianChannelStrategy)

    engine = BotEngine(
        config,
        journal=Journal(config.journal_file),
        feed=SampleFeed(feed_path),
        broker=PaperBroker(state_path=config.state_file),
        strategy=strategy,
        risk=RiskManager(RiskLimits()),
    )
    for _ in range(len(prices)):
        engine.run_once()

    events = list(engine.journal.events(EVENT_ORDER_FILLED))
    assert len(events) == 2  # exactly the breakout buy and the breakdown sell
    buy, sell = events
    assert buy["fill"]["side"] == "buy"
    assert buy["order"]["strategy"] == "donchian"
    assert "breakout" in buy["order"]["reason"]
    assert sell["fill"]["side"] == "sell"
    assert sell["order"]["strategy"] == "donchian"
    assert "breakdown" in sell["order"]["reason"]
    assert engine.broker.btc_balance == pytest.approx(0.0)  # full balance exited
