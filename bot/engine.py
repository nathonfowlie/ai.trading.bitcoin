"""The bot engine — wires feed, strategy, risk manager, broker and journal.

One :meth:`BotEngine.run_once` performs a single full cycle:

1. fetch a market tick (with graceful fallback to the sample feed),
2. ask the strategy for order intents,
3. risk-check every intent (reject + journal anything over the limits),
4. fill what passes in the paper broker (fees, FIFO cost basis),
5. persist portfolio state and journal everything.

The engine is deliberately component-injected (``feed=``, ``broker=``,
``strategy=``, ``risk=``, ``journal=``, ``now_fn=``) so tests and the
backtest command can drive it with fakes and no network access.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from . import __version__
from .config import Config
from .errors import BrokerError, FeedError
from .feed import MarketData, SampleFeed, build_feed
from .journal import (
    EVENT_CONFIG_LOADED,
    EVENT_FEED_ERROR,
    EVENT_FEED_READY,
    EVENT_FEED_SWITCH,
    EVENT_ORDER_FILLED,
    EVENT_ORDER_REJECTED,
    EVENT_ORDER_SUBMITTED,
    EVENT_RISK_HALT,
    EVENT_RUN_END,
    EVENT_RUN_START,
    EVENT_TICK,
    Journal,
)
from .paper import PaperBroker
from .risk import RiskLimits, RiskManager, RiskState
from .strategy import Strategy, build_strategy
from .timeutil import sydney_today, utc_now

log = logging.getLogger(__name__)


class BotEngine:
    def __init__(
        self,
        config: Config,
        *,
        journal: Journal | None = None,
        feed=None,
        broker: PaperBroker | None = None,
        strategy: Strategy | None = None,
        risk: RiskManager | None = None,
        now_fn=utc_now,
    ) -> None:
        self.config = config
        self.journal = journal if journal is not None else Journal(config.journal_file)
        self.now_fn = now_fn

        self.feed = feed if feed is not None else build_feed(
            config.feed.source,
            sample_path=config.sample_feed_path,
            base_url=config.feed.base_url,
            primary=config.feed.primary,
            secondary=config.feed.secondary,
            timeout_s=config.feed.timeout_s,
            max_retries=config.feed.max_retries,
            backoff_s=config.feed.backoff_s,
            min_request_interval_s=config.feed.min_request_interval_s,
        )

        if broker is not None:
            self.broker = broker
        else:
            self.broker = PaperBroker(
                initial_cash_aud=config.paper.initial_cash_aud,
                fee_rate=config.paper.fee_rate,
                fill_price=config.paper.fill_price,
                state_path=config.state_file,
            )
            self.broker.load()  # no-op when the state file does not exist yet

        self.strategy = strategy if strategy is not None else build_strategy(config.strategy)

        if risk is not None:
            self.risk = risk
        else:
            self.risk = RiskManager(
                RiskLimits(
                    max_order_size_aud=config.risk.max_order_size_aud,
                    max_total_position_aud=config.risk.max_total_position_aud,
                    max_daily_realised_loss_aud=config.risk.max_daily_realised_loss_aud,
                    max_open_orders=config.risk.max_open_orders,
                )
            )

        self._allow_fallback = config.feed.source == "auto"
        self._halt_journaled_on = None

    # -- lifecycle -----------------------------------------------------------

    def start(self) -> None:
        """Journal run start, the effective config and the active feed."""
        self.journal.log(
            EVENT_RUN_START,
            bot_version=__version__,
            config_path=str(self.config.config_path) if self.config.config_path else None,
            feed_source=self.config.feed.source,
            strategy=self.config.strategy.type,
        )
        self.journal.log(
            EVENT_CONFIG_LOADED,
            feed={
                "source": self.config.feed.source,
                "primary": self.config.feed.primary,
                "secondary": self.config.feed.secondary,
            },
            strategy={"type": self.config.strategy.type, "params": self.config.strategy.params},
            risk={
                "max_order_size_aud": self.config.risk.max_order_size_aud,
                "max_total_position_aud": self.config.risk.max_total_position_aud,
                "max_daily_realised_loss_aud": self.config.risk.max_daily_realised_loss_aud,
                "max_open_orders": self.config.risk.max_open_orders,
            },
            paper={
                "initial_cash_aud": self.config.paper.initial_cash_aud,
                "fee_rate": self.config.paper.fee_rate,
                "fill_price": self.config.paper.fill_price,
                "state_file": str(self.config.state_file),
            },
            portfolio={
                "cash_aud": self.broker.cash_aud,
                "btc_balance": self.broker.btc_balance,
                "restored_from_state": self.broker.state_path is not None and self.broker.state_path.exists(),
            },
        )
        self.journal.log(EVENT_FEED_READY, feed=self.feed.name, symbol=f"{self.config.feed.primary}-{self.config.feed.secondary}")

    def finish(self, reason: str = "completed") -> None:
        self.journal.log(EVENT_RUN_END, reason=reason)
        try:
            self.feed.close()
        except Exception:  # pragma: no cover - best effort
            pass

    # -- market data with graceful fallback ------------------------------------

    def _get_market(self) -> MarketData:
        try:
            return self.feed.get_market_data()
        except FeedError as exc:
            self.journal.log(EVENT_FEED_ERROR, feed=self.feed.name, error=str(exc))
            if self._allow_fallback and self.feed.name != "sample":
                previous = self.feed.name
                sample = SampleFeed(self.config.sample_feed_path)
                self.journal.log(
                    EVENT_FEED_SWITCH,
                    **{"from": previous, "to": "sample", "reason": str(exc)},
                )
                log.warning("live feed failed (%s); fell back to the bundled sample feed", exc)
                try:
                    self.feed.close()
                except Exception:  # pragma: no cover
                    pass
                self.feed = sample
                return self.feed.get_market_data()
            raise

    # -- one full cycle ---------------------------------------------------------

    def _risk_state(self, market: MarketData, now: datetime) -> RiskState:
        return RiskState(
            current_price=market.last_price,
            position_value_aud=self.broker.position_value_aud(market.last_price),
            cash_aud=self.broker.cash_aud,
            realised_loss_today_aud=self.broker.realised_loss_today_aud(sydney_today(now)),
            open_orders=self.broker.open_orders,
            today=sydney_today(now),
        )

    def run_once(self) -> dict:
        """Run a single tick end to end.  Returns a summary dict.

        The *logic clock* (strategy scheduling and daily-loss risk state) is
        the feed's market timestamp when the feed provides one, falling back
        to :attr:`now_fn` (wall time) otherwise.  This is what makes
        backtests replay correctly on feed time: a year of daily candles
        compresses into seconds of wall time, and scheduling/state keyed on
        wall time would collapse it into a single day.  Journal ``ts_utc``
        stays real wall time — the events really happened then.
        """
        wall_now = self.now_fn()
        market = self._get_market()
        now = getattr(market, "timestamp", None) or wall_now
        if getattr(now, "tzinfo", None) is None:  # defensive: naive feed timestamps
            now = now.replace(tzinfo=timezone.utc)
        self.journal.log(EVENT_TICK, **market.as_dict())

        intents = self.strategy.on_tick(market, self.broker, now)
        result = {
            "timestamp": now.isoformat(),
            "symbol": market.symbol,
            "last_price": market.last_price,
            "feed": self.feed.name,
            "orders": 0,
            "filled": 0,
            "rejected": 0,
            "cash_aud": self.broker.cash_aud,
            "btc_balance": self.broker.btc_balance,
        }

        state = self._risk_state(market, now)
        for order in intents:
            result["orders"] += 1
            self.journal.log(EVENT_ORDER_SUBMITTED, order=order.as_dict())

            decision = self.risk.check(order, state)
            if not decision.allowed:
                result["rejected"] += 1
                self.journal.log(
                    EVENT_ORDER_REJECTED,
                    order=order.as_dict(),
                    reason=decision.reason,
                    stage="risk",
                )
                if decision.halted and self._halt_journaled_on != state.today:
                    self._halt_journaled_on = state.today
                    self.journal.log(
                        EVENT_RISK_HALT,
                        date=state.today.isoformat(),
                        reason=decision.reason,
                    )
                log.warning("order rejected by risk manager: %s", decision.reason)
                continue

            try:
                fill = self.broker.submit(order, market)
            except BrokerError as exc:
                result["rejected"] += 1
                self.journal.log(
                    EVENT_ORDER_REJECTED,
                    order=order.as_dict(),
                    reason=str(exc),
                    stage="broker",
                )
                log.warning("order rejected by paper broker: %s", exc)
                continue

            result["filled"] += 1
            self.journal.log(EVENT_ORDER_FILLED, order=order.as_dict(), fill=fill.as_dict())
            log.info(
                "FILL %s %.8f BTC @ %.2f AUD (fee %.2f) [%s]",
                fill.side, fill.quantity_btc, fill.price_aud, fill.fee_aud, order.id,
            )
            # Refresh position-dependent figures for subsequent orders.
            state = self._risk_state(market, now)

        self.broker.save()
        result["cash_aud"] = self.broker.cash_aud
        result["btc_balance"] = self.broker.btc_balance
        result["realised_gain_aud"] = self.broker.realised_gain_aud
        return result

    # -- loops -------------------------------------------------------------------

    def run_forever(self, max_ticks: int | None = None, stop_when: "callable | None" = None) -> None:
        """Run ticks on the configured interval until interrupted.

        ``max_ticks`` caps the number of ticks (used by demos/backtests);
        ``stop_when`` is an optional predicate checked between ticks.
        """
        self.start()
        ticks = 0
        interrupted = False
        try:
            while True:
                if max_ticks is not None and ticks >= max_ticks:
                    break
                if stop_when is not None and stop_when():
                    break
                result = self.run_once()
                ticks += 1
                log.info(
                    "tick %d: %s %.2f AUD | orders=%d filled=%d rejected=%d | cash=%.2f btc=%.8f",
                    ticks, result["symbol"], result["last_price"],
                    result["orders"], result["filled"], result["rejected"],
                    result["cash_aud"], result["btc_balance"],
                )
                if max_ticks is not None and ticks >= max_ticks:
                    break
                time.sleep(self.config.run.interval_s)
        except KeyboardInterrupt:
            interrupted = True
            log.info("interrupted by user")
        finally:
            self.finish(reason="interrupted" if interrupted else "completed")