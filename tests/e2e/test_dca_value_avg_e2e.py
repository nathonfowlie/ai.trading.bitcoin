"""E2E scenario 2 — DCA in ``value_avg`` mode.

``value_avg`` scales each buy by ``w / mean(w)`` with ``w = 1/price`` over
the prices seen since the first buy: the first buy spends exactly
``amount_aud`` (weight 1.00x) and every later buy spends more AUD when the
price is low.  Runs through the real pipeline on the bundled 600-tick sample
feed (interval 3600s -> one buy per feed hour -> 10 buys).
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
type = "dca"

[strategy.params]
amount_aud = 100.0
interval_seconds = 3600
mode = "value_avg"

[paper]
initial_cash_aud = 10000.0
"""

EXPECTED_BUY_COUNT = 10
EXPECTED_FIRST_SPEND_AUD = 100.0  # weight 1.00x — exact by construction
EXPECTED_OPEN_QTY_BTC = 0.0139227  # never sells; holds everything it bought


@given("a config with value-averaging DCA")
def _write_config(ctx):
    cfg = ctx["base"] / "config.toml"
    cfg.write_text(CONFIG, encoding="utf-8")
    ctx["config"] = cfg


@when("I replay the bundled sample feed and export ATO records")
def _replay_and_export(ctx):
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


@then(r"the journal records (?P<count>\d+) buys and no sells")
def _buys_only(ctx, count):
    assert len(ctx["fills"]) == int(count)
    assert [e for e in ctx["events"] if e["event"] == "order_rejected"] == []
    assert {f["order"]["strategy"] for f in ctx["fills"]} == {"dca"}
    for f in ctx["fills"]:
        assert f["fill"]["side"] == "buy"


@then("the first buy spends exactly 100.00 AUD at weight 1.00x")
def _first_buy_exact(ctx):
    first = ctx["fills"][0]
    fill = first["fill"]
    spend = fill["gross_aud"] + fill["fee_aud"]  # buys spend gross + fee
    assert spend == pytest.approx(EXPECTED_FIRST_SPEND_AUD, abs=0.005)
    # The strategy journals its weight explicitly — 1.00x on the first buy
    # (the mean of one weight is that weight).
    assert "weight 1.00x mean" in first["order"]["reason"]


@then("cheaper ticks buy more AUD than dearer ticks")
def _spend_inverse_to_price(ctx):
    buys = [
        (f["fill"]["price_aud"], f["fill"]["gross_aud"] + f["fill"]["fee_aud"])
        for f in ctx["fills"]
    ]
    prices = sorted(p for p, _ in buys)
    median = (prices[len(prices) // 2 - 1] + prices[len(prices) // 2]) / 2
    cheap_spend = [s for p, s in buys if p < median]
    dear_spend = [s for p, s in buys if p >= median]
    assert sum(cheap_spend) / len(cheap_spend) > sum(dear_spend) / len(dear_spend)


@then("the ATO export shows the open position and zero realised P&L")
def _open_position_zero_pnl(ctx):
    summary = ctx["summary"]
    assert summary["trade_count"] == EXPECTED_BUY_COUNT
    assert summary["total_realised_gain_aud"] == pytest.approx(0.0, abs=1e-9)
    assert summary["total_sell_proceeds_aud"] == pytest.approx(0.0, abs=1e-9)
    open_pos = summary["open_position"]
    assert open_pos["quantity_btc"] == pytest.approx(EXPECTED_OPEN_QTY_BTC, abs=1e-6)
    # Nothing sold: the open cost basis is exactly what the buys cost.
    assert open_pos["cost_basis_aud"] == pytest.approx(summary["total_buys_aud"], abs=0.005)


def test_dca_value_avg_builds_open_position(tmp_path):
    run_scenario(
        """
        Scenario: value-averaging DCA spends more when price is low and never sells
            Given a config with value-averaging DCA
            When I replay the bundled sample feed and export ATO records
            Then the journal records 10 buys and no sells
            And the first buy spends exactly 100.00 AUD at weight 1.00x
            And cheaper ticks buy more AUD than dearer ticks
            And the ATO export shows the open position and zero realised P&L
        """,
        base=tmp_path,
    )
