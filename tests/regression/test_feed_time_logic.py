"""Regression tests — defect 1: the backtest logic clock is *feed* time.

Fixed in 8482838 ("fix: backtests run on feed time; order-size cap spares
closing sells"), pinned by 2caec09.  These tests keep the fixed behaviour
from silently regressing: a year of daily candles replays within seconds of
wall time, so on the old wall-clock logic the whole replay collapsed into a
single DCA buy (the observed 1-fill-instead-of-~365) and the daily-loss halt
keyed on the real date instead of the replayed feed date.
"""

from __future__ import annotations

import json

from bot.cli import main
from bot.config import Config, FeedConfig, PaperConfig, RiskConfig, StrategyConfig
from bot.engine import BotEngine
from bot.feed import SampleFeed
from bot.journal import EVENT_ORDER_FILLED, EVENT_RISK_HALT, Journal
from bot.order import Order
from bot.paper import PaperBroker
from bot.risk import RiskLimits, RiskManager
from bot.strategy import DcaStrategy


def make_config(tmp_path) -> Config:
    """Minimal engine config for replays.  Mirrors the unit-test helper —
    duplicated so this regression file stays self-contained."""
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


def test_backtest_daily_feed_dca_buys_once_per_day(tmp_path, make_daily_feed):
    """Defect 1 acceptance: a daily-timestamp backtest yields one DCA buy/day.

    Feeds 30 daily candles through ``bot backtest`` with a DCA strategy on an
    86400s interval; the backtest journal must show exactly 30 fills, one per
    feed day (not the single fill the old wall-clock behaviour produced).
    """
    days = 30
    feed_path = make_daily_feed([70_000.0] * days)

    config = tmp_path / "daily.toml"
    config.write_text(
        "\n".join(
            [
                "[feed]",
                'source = "sample"',
                f'sample_path = "{feed_path.as_posix()}"',
                "",
                "[strategy]",
                'type = "dca"',
                "",
                "[strategy.params]",
                "amount_aud = 100.0",
                "interval_seconds = 86400",
                "",
                "[paper]",
                "initial_cash_aud = 100000.0",
                'state_file = "state/portfolio.json"',
                "",
                "[journal]",
                'file = "journal/events.jsonl"',
                "",
            ]
        ),
        encoding="utf-8",
    )

    code = main(["backtest", "--config", str(config)])
    assert code == 0

    events = [
        json.loads(line)
        for line in (tmp_path / "backtest" / "journal.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    fills = [e for e in events if e["event"] == "order_filled"]
    assert len(fills) == days  # one buy per feed day
    fill_days = {f["fill"]["timestamp"][:10] for f in fills}
    assert len(fill_days) == days  # distinct days, not one day repeated
