"""Command-line interface.

    python -m bot run --config config.toml [--once] [--max-ticks N]
    python -m bot export --config config.toml --out reports/ [--journal PATH]
    python -m bot backtest --config config.toml [--ticks N] [--export DIR]

``run`` executes live ticks against Independent Reserve public market data,
falling back to the bundled sample feed when the network is unavailable (and
journaling the switch).  ``export`` produces ATO-ready ``trades.csv``,
``trades.json`` and a FIFO ``summary.json`` from the journal.  ``backtest``
replays the bundled sample feed through the same engine with a fresh,
isolated portfolio — it never touches the live feed or the real state/journal
files.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from . import ato
from .config import load_config
from .engine import BotEngine
from .errors import BotError, ConfigError, FeedError
from .feed import SampleFeed
from .journal import Journal
from .paper import PaperBroker
from .risk import RiskLimits, RiskManager
from .strategy import build_strategy

log = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_CONFIG = 2
EXIT_FEED = 3


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bot",
        description=(
            "Australian-compliant bitcoin paper-trading bot (v1, paper only). "
            "Simulated orders against Independent Reserve public market data; "
            "no real orders, no API keys."
        ),
    )
    parser.add_argument("--version", action="version", version=f"bitcoin-trading-bot {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="run the bot (live feed with sample fallback)")
    run_p.add_argument("--config", required=True, help="path to the TOML config file")
    run_p.add_argument("--once", action="store_true", help="run a single tick and exit")
    run_p.add_argument("--max-ticks", type=int, default=None, help="stop after N ticks (demo aid)")

    export_p = sub.add_parser("export", help="export ATO-ready records from the journal")
    export_p.add_argument("--config", required=True, help="path to the TOML config file")
    export_p.add_argument("--out", required=True, help="output directory for trades.csv/json + summary.json")
    export_p.add_argument("--journal", default=None, help="override the journal path from the config")

    backtest_p = sub.add_parser("backtest", help="replay the bundled sample feed (isolated portfolio)")
    backtest_p.add_argument("--config", required=True, help="path to the TOML config file")
    backtest_p.add_argument("--ticks", type=int, default=None, help="number of ticks (default: whole fixture)")
    backtest_p.add_argument("--export", default=None, help="also write ATO export files to this directory")

    return parser


def _cmd_run(args) -> int:
    config = load_config(args.config)
    engine = BotEngine(config)
    if args.once:
        engine.start()
        try:
            result = engine.run_once()
            _print_result(result)
        finally:
            engine.finish(reason="cli-exit")
    else:
        if args.max_ticks is None:
            print(
                f"Running {config.strategy.type} strategy on {config.feed.primary}-"
                f"{config.feed.secondary} every {config.run.interval_s:g}s. "
                "Press Ctrl+C to stop."
            )
        # run_forever journals run_start/feed_ready and run_end itself.
        engine.run_forever(max_ticks=args.max_ticks)
    return EXIT_OK


def _print_result(result: dict) -> None:
    print(
        f"[{result['timestamp']}] {result['symbol']} last={result['last_price']:.2f} AUD "
        f"(feed={result['feed']}) | orders={result['orders']} filled={result['filled']} "
        f"rejected={result['rejected']} | cash={result['cash_aud']:.2f} AUD "
        f"btc={result['btc_balance']:.8f}"
    )


def _cmd_export(args) -> int:
    config = load_config(args.config)
    journal_path = Path(args.journal) if args.journal else config.journal_file
    if not Path(journal_path).exists():
        print(f"error: journal not found: {journal_path}", file=sys.stderr)
        return EXIT_ERROR
    summary = ato.export(journal_path, args.out, source_label=str(config.config_path or "config"))
    print(f"Exported {summary['trade_count']} trades to {args.out}")
    print(f"  total buys:          {summary['total_buys_aud']:>12.2f} AUD")
    print(f"  total sell proceeds: {summary['total_sell_proceeds_aud']:>12.2f} AUD")
    print(f"  total fees:          {summary['total_fees_aud']:>12.2f} AUD")
    print(f"  realised gain (FIFO):{summary['total_realised_gain_aud']:>12.2f} AUD")
    for year, figures in summary["by_financial_year"].items():
        print(f"  {year}: realised {figures['realised_gain_aud']:.2f} AUD "
              f"({figures['disposals']} disposals)")
    open_pos = summary["open_position"]
    print(f"  open position:       {open_pos['quantity_btc']:.8f} BTC "
          f"(cost basis {open_pos['cost_basis_aud']:.2f} AUD)")
    print("NOTE: record-keeping aid, not tax advice — the owner remains responsible for ATO reporting.")
    return EXIT_OK


def _cmd_backtest(args) -> int:
    config = load_config(args.config)
    base_dir = config.base_dir / "backtest"
    journal = Journal(base_dir / "journal.jsonl")
    broker = PaperBroker(
        initial_cash_aud=config.paper.initial_cash_aud,
        fee_rate=config.paper.fee_rate,
        fill_price=config.paper.fill_price,
        state_path=base_dir / "portfolio.json",
    )
    feed = SampleFeed(config.sample_feed_path)
    risk = RiskManager(
        RiskLimits(
            max_order_size_aud=config.risk.max_order_size_aud,
            max_total_position_aud=config.risk.max_total_position_aud,
            max_daily_realised_loss_aud=config.risk.max_daily_realised_loss_aud,
            max_open_orders=config.risk.max_open_orders,
        )
    )
    engine = BotEngine(
        config,
        journal=journal,
        feed=feed,
        broker=broker,
        strategy=build_strategy(config.strategy),
        risk=risk,
    )

    ticks = args.ticks
    if ticks is None:
        # Replay the whole fixture once through it.
        probe = SampleFeed(config.sample_feed_path)
        ticks = 0
        try:
            while not probe.exhausted:
                probe.get_market_data()
                ticks += 1
        except FeedError:
            pass
    journal.log("backtest_start", ticks=ticks, strategy=config.strategy.type)

    engine.start()
    filled = 0
    for i in range(ticks):
        result = engine.run_once()
        filled += result["filled"]
        if (i + 1) % 100 == 0:
            log.info("backtest tick %d/%d", i + 1, ticks)
    engine.finish(reason="backtest-complete")
    journal.log("backtest_end", ticks=ticks, filled=filled)

    print(f"Backtest complete: {ticks} ticks, {filled} fills.")
    print(f"  final cash: {broker.cash_aud:.2f} AUD | btc: {broker.btc_balance:.8f} | "
          f"realised P&L: {broker.realised_gain_aud:.2f} AUD")
    print(f"  journal: {journal.path}")

    if args.export:
        summary = ato.export(journal.path, args.export, source_label="backtest")
        print(f"  ATO export written to {args.export} "
              f"(realised gain {summary['total_realised_gain_aud']:.2f} AUD)")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(name)s: %(message)s")
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "run":
            return _cmd_run(args)
        if args.command == "export":
            return _cmd_export(args)
        if args.command == "backtest":
            return _cmd_backtest(args)
        print(f"error: unknown command {args.command!r}", file=sys.stderr)
        return EXIT_ERROR
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    except FeedError as exc:
        print(f"feed error: {exc}", file=sys.stderr)
        return EXIT_FEED
    except BotError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())