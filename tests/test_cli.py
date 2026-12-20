"""CLI end-to-end tests (in-process, sample feed only — no network)."""

from __future__ import annotations

import json

import pytest

from bot.cli import main

SAMPLE_CONFIG = """
[feed]
source = "sample"

[strategy]
type = "dca"

[strategy.params]
amount_aud = 100.0
interval_seconds = 3600

[paper]
initial_cash_aud = 1000.0
state_file = "state/portfolio.json"

[journal]
file = "journal/events.jsonl"
"""


@pytest.fixture
def workdir(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text(SAMPLE_CONFIG, encoding="utf-8")
    return tmp_path


def test_run_once_produces_journal_and_state(workdir, capsys):
    code = main(["run", "--config", str(workdir / "config.toml"), "--once"])
    assert code == 0

    journal = workdir / "journal" / "events.jsonl"
    state = workdir / "state" / "portfolio.json"
    assert journal.exists()
    assert state.exists()

    events = [json.loads(line)["event"] for line in journal.read_text(encoding="utf-8").splitlines()]
    assert "run_start" in events
    assert "config_loaded" in events
    assert "feed_ready" in events
    assert "order_filled" in events  # DCA buys on the first tick

    portfolio = json.loads(state.read_text(encoding="utf-8"))
    assert portfolio["cash_aud"] == pytest.approx(900.0)
    assert portfolio["lots"]

    out = capsys.readouterr().out
    assert "orders=1 filled=1" in out


def test_export_command_writes_reports(workdir, capsys):
    assert main(["run", "--config", str(workdir / "config.toml"), "--once"]) == 0
    out_dir = workdir / "reports"
    code = main(["export", "--config", str(workdir / "config.toml"), "--out", str(out_dir)])
    assert code == 0
    assert (out_dir / "trades.csv").exists()
    assert (out_dir / "trades.json").exists()
    assert (out_dir / "summary.json").exists()

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["trade_count"] == 1
    assert summary["open_position"]["quantity_btc"] > 0
    assert "not tax advice" in summary["disclaimer"].lower()


def test_export_missing_journal_errors(workdir, capsys):
    code = main(["export", "--config", str(workdir / "config.toml"), "--out", str(workdir / "r")])
    assert code == 1
    assert "journal not found" in capsys.readouterr().err


def test_backtest_replays_fixture_offline(workdir, capsys):
    code = main(["backtest", "--config", str(workdir / "config.toml"), "--ticks", "25"])
    assert code == 0
    # Backtest state is isolated from the real state/journal paths.
    assert (workdir / "backtest" / "journal.jsonl").exists()
    assert (workdir / "backtest" / "portfolio.json").exists()
    assert not (workdir / "journal").exists()
    assert not (workdir / "state").exists()


def test_backtest_daily_feed_dca_buys_once_per_day(workdir, make_daily_feed, capsys):
    """Defect 1 acceptance: a daily-timestamp backtest yields one DCA buy/day.

    Feeds 30 daily candles through ``bot backtest`` with a DCA strategy on an
    86400s interval; the backtest journal must show exactly 30 fills, one per
    feed day (not the single fill the old wall-clock behaviour produced).
    """
    days = 30
    feed_path = make_daily_feed([70_000.0] * days)

    config = workdir / "daily.toml"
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
        for line in (workdir / "backtest" / "journal.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    fills = [e for e in events if e["event"] == "order_filled"]
    assert len(fills) == days  # one buy per feed day
    fill_days = {f["fill"]["timestamp"][:10] for f in fills}
    assert len(fill_days) == days  # distinct days, not one day repeated


def test_bad_config_exits_with_config_error(workdir, capsys):
    bad = workdir / "bad.toml"
    bad.write_text("[feed]\nsource = \"nope\"\n", encoding="utf-8")
    code = main(["run", "--config", str(bad), "--once"])
    assert code == 2
    assert "config error" in capsys.readouterr().err