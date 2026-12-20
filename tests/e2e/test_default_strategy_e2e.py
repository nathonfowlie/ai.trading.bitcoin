"""E2E scenario 1 — an empty ``[strategy]`` section builds the donchian default.

Runs the real pipeline end to end on the bundled 600-tick sample feed:
config -> feed -> strategy -> engine -> journal -> ATO export, through the
``bot backtest`` command with ``--export``.  Each scenario runs in its own
isolated temp base dir (pytest ``tmp_path``), so nothing leaks between them.
"""

from __future__ import annotations

import json

import pytest

from bot.cli import main
from tests.e2e.bdd import given, run_scenario, then, when

CONFIG = """\
[feed]
source = "sample"

[strategy]
# (intentionally empty — the default strategy must apply)

[paper]
initial_cash_aud = 10000.0
"""

EXPECTED_TICKS = 600  # the whole bundled fixture
EXPECTED_SIDES = "BSBSBSBSBS"  # breakout / breakdown alternating, starts long
EXPECTED_REALISED_AUD = 12.26  # donchian 55/20 @ 250 AUD on the bundled fixture


@given("a config with an empty strategy section")
def _write_config(ctx):
    cfg = ctx["base"] / "config.toml"
    cfg.write_text(CONFIG, encoding="utf-8")
    ctx["config"] = cfg


@when("I backtest the whole sample feed with an ATO export")
def _backtest(ctx):
    out = ctx["base"] / "reports"
    code = main(["backtest", "--config", str(ctx["config"]), "--export", str(out)])
    assert code == 0
    ctx["out_dir"] = out
    events = [
        json.loads(line)
        for line in (ctx["base"] / "backtest" / "journal.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    ctx["events"] = events
    ctx["fills"] = [e for e in events if e["event"] == "order_filled"]
    ctx["summary"] = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    trades_doc = json.loads((out / "trades.json").read_text(encoding="utf-8"))
    ctx["trades"] = trades_doc["trades"]


@then("the backtest runs the donchian strategy by default")
def _strategy_default(ctx):
    starts = [e for e in ctx["events"] if e["event"] == "backtest_start"]
    assert len(starts) == 1
    assert starts[0]["strategy"] == "donchian"
    assert starts[0]["ticks"] == EXPECTED_TICKS


@then(r"the journal records (?P<count>\d+) fills alternating (?P<sides>[BS]+)")
def _fills_alternate(ctx, count, sides):
    assert len(ctx["fills"]) == int(count)
    actual = "".join("B" if f["fill"]["side"] == "buy" else "S" for f in ctx["fills"])
    assert actual == sides


@then("every fill comes from the donchian strategy")
def _fill_strategy(ctx):
    assert {f["order"]["strategy"] for f in ctx["fills"]} == {"donchian"}
    # The 55/20 default windows show up in the signal reasons.
    assert "breakout" in ctx["fills"][0]["order"]["reason"]
    assert "55-day high" in ctx["fills"][0]["order"]["reason"]
    assert "breakdown" in ctx["fills"][-1]["order"]["reason"]
    assert "20-day low" in ctx["fills"][-1]["order"]["reason"]


@then("no order is rejected")
def _no_rejections(ctx):
    assert [e for e in ctx["events"] if e["event"] == "order_rejected"] == []


@then(r"the bot ends flat with (?P<realised>[\d.]+) AUD realised")
def _ends_flat(ctx, realised):
    summary = ctx["summary"]
    assert summary["open_position"]["quantity_btc"] == pytest.approx(0.0, abs=1e-9)
    assert summary["total_realised_gain_aud"] == pytest.approx(float(realised), abs=0.005)
    # Closed round trips: sell proceeds minus buy spend equals realised gain.
    assert summary["total_sell_proceeds_aud"] - summary["total_buys_aud"] == pytest.approx(
        summary["total_realised_gain_aud"], abs=0.005
    )


@then("the ATO export reconciles with the journal")
def _export_reconciles(ctx):
    summary, trades = ctx["summary"], ctx["trades"]
    assert summary["trade_count"] == len(ctx["fills"]) == len(trades)
    assert summary["total_fees_aud"] == pytest.approx(
        sum(t["fee_aud"] for t in trades), abs=0.005
    )
    assert summary["total_realised_gain_aud"] == pytest.approx(
        sum(t["realised_gain_aud"] or 0.0 for t in trades), abs=0.005
    )
    # Every record carries both timestamps (UTC + Australia/Sydney).
    assert all(t["ts_utc"] and t["ts_sydney"] for t in trades)


def test_empty_strategy_section_builds_donchian_default(tmp_path):
    run_scenario(
        """
        Scenario: an empty [strategy] section builds the donchian 55/20 default end to end
            Given a config with an empty strategy section
            When I backtest the whole sample feed with an ATO export
            Then the backtest runs the donchian strategy by default
            And the journal records 10 fills alternating BSBSBSBSBS
            And every fill comes from the donchian strategy
            And no order is rejected
            And the bot ends flat with 12.26 AUD realised
            And the ATO export reconciles with the journal
        """,
        base=tmp_path,
    )
