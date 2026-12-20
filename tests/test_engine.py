"""Engine integration tests — full cycles with fakes, no network.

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
from bot.paper import Lot, PaperBroker
from bot.risk import RiskLimits, RiskManager
from bot.strategy import DonchianChannelStrategy, DcaStrategy, build_strategy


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
# Regression tests for the one-year-backtest defects (2026-12-20 task)
# ---------------------------------------------------------------------------


def test_dca_replays_one_buy_per_feed_day(tmp_path, make_daily_feed):
    """Defect 1: backtests must run on *feed* time.

    A year of daily candles replays within seconds of wall time; on the old
    wall-clock logic the whole replay collapsed into a single DCA buy (the
    observed 1-fill-instead-of-~365).  With the feed's timestamp driving the
    logic clock, ``interval_seconds=86400`` buys exactly once per feed day.
    """
    days = 30
    feed_path = make_daily_feed([70_000.0] * days)
    config = make_config(tmp_path)
    engine = BotEngine(
        config,
        journal=Journal(config.journal_file),
        feed=SampleFeed(feed_path),
        broker=PaperBroker(
            initial_cash_aud=config.paper.initial_cash_aud,
            state_path=config.state_file,
        ),
        strategy=DcaStrategy(amount_aud=100.0, interval_seconds=86400.0),
        risk=RiskManager(RiskLimits()),
    )
    for _ in range(days):
        engine.run_once()

    fills = list(engine.journal.events(EVENT_ORDER_FILLED))
    assert len(fills) == days
    fill_days = {f["fill"]["timestamp"][:10] for f in fills}
    assert len(fill_days) == days  # distinct feed days, not one day repeated
    assert all(f["fill"]["side"] == "buy" for f in fills)


def test_daily_loss_halt_rolls_on_feed_date_not_wall_date(tmp_path, make_daily_feed):
    """Defect 1: the daily-loss state must key on the feed's Sydney date.

    All four feed days share a single wall-clock instant during the replay.
    A crash loss realised on feed day 3 (2026-01-07 Sydney) must halt that
    feed day — and lift on feed day 4 — instead of aggregating onto (or
    missing) the one real date the replay happens to run on.
    """
    feed_path = make_daily_feed([100_000.0, 100_000.0, 50_000.0, 50_000.0])

    class BuyCrashResume:
        name = "buy_crash_resume"

        def __init__(self):
            self.ticks = 0

        def on_tick(self, market, portfolio, now):
            self.ticks += 1
            if self.ticks == 1:  # feed day 1: seed a position
                return [Order(side="buy", amount_aud=400.0, reason="seed", strategy=self.name)]
            if self.ticks == 3:  # feed day 3: crash — sell all, then retry same day
                orders = []
                if portfolio.btc_balance > 0:
                    orders.append(
                        Order(side="sell", quantity_btc=portfolio.btc_balance,
                              reason="crash exit", strategy=self.name)
                    )
                orders.append(
                    Order(side="buy", amount_aud=100.0, reason="same-day retry", strategy=self.name)
                )
                return orders
            if self.ticks == 4:  # feed day 4: trading must resume
                return [Order(side="buy", amount_aud=100.0, reason="resume", strategy=self.name)]
            return []

    config = make_config(tmp_path)
    journal = Journal(config.journal_file)
    engine = BotEngine(
        config,
        journal=journal,
        feed=SampleFeed(feed_path),
        broker=PaperBroker(state_path=config.state_file),
        strategy=BuyCrashResume(),
        # Tight limit so the ~200 AUD crash loss trips it on feed day 3.
        risk=RiskManager(RiskLimits(max_daily_realised_loss_aud=10.0)),
    )
    results = [engine.run_once() for _ in range(4)]

    assert results[0]["filled"] == 1  # day 1 buy fills
    assert results[2]["filled"] == 1  # day 3 crash sell fills
    assert results[2]["rejected"] == 1  # ... and the halt trips the same-day buy
    assert results[3]["filled"] == 1  # day 4: halt lifted on the feed's new date

    halts = list(journal.events(EVENT_RISK_HALT))
    assert len(halts) == 1
    # Keyed to the feed's Sydney date, not the real wall-clock date.
    assert halts[0]["date"] == "2026-01-07"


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