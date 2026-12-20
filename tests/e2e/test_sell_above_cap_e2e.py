"""E2E scenario 3 — a position-closing sell above the order cap still fills.

Pins defect 2's fix end to end (8482838): golden-cross sma_cross buys grow a
position past the 500 AUD ``max_order_size_aud``, then the death-cross
full-balance sell (~1,722 AUD gross on the fixture) must fill — not be
rejected.  Only ``bot run`` loads persisted broker state, so the position is
seeded as a state file — the honest reproduction of the original lockup.
The scenario replays the first 40 ticks of the bundled 600-tick sample feed
(the cross dynamics happen there); it ends with the position fully closed.
"""

from __future__ import annotations

import json

import pytest

from bot.cli import main
from tests.e2e.bdd import given, run_scenario, then, when

# A position that already grew past the cap (the observed lockup shape).
SEED_STATE = {
    "version": 1,
    "cash_aud": 10000.0,
    "lots": [{"quantity_btc": 0.02, "cost_aud": 1000.0}],
    "realised_gain_aud": 0.0,
    "daily_realised": {},
    "fee_rate": 0.005,
    "fill_price": "last",
    "created_utc": None,
    "updated_utc": None,
}

CONFIG = """\
[feed]
source = "sample"

[strategy]
type = "sma_cross"

[strategy.params]
fast = 5
slow = 20
order_size_aud = 250.0

[risk]
max_order_size_aud = 500.0

[paper]
initial_cash_aud = 10000.0
fee_rate = 0.005
fill_price = "last"
state_file = "state/portfolio.json"

[journal]
file = "journal/events.jsonl"

[run]
interval_s = 0.001
"""

EXPECTED_SELL_GROSS_AUD = 1722.09  # death-cross exit on the fixture — above the 500 cap
EXPECTED_PROCEEDS_AUD = 1713.48  # gross minus the 0.5% fee
EXPECTED_REALISED_AUD = 1463.48  # proceeds minus the journalled buy's cost
EXPECTED_FINAL_CASH_AUD = 11463.48


@given("a seeded 0.02 BTC position and an sma_cross config")
def _seed_position(ctx):
    base = ctx["base"]
    state_dir = base / "state"
    state_dir.mkdir()
    (state_dir / "portfolio.json").write_text(json.dumps(SEED_STATE), encoding="utf-8")
    cfg = base / "config.toml"
    cfg.write_text(CONFIG, encoding="utf-8")
    ctx["config"] = cfg


@when("I run 40 ticks of the sample feed")
def _run_ticks(ctx):
    code = main(["run", "--config", str(ctx["config"]), "--max-ticks", "40"])
    assert code == 0
    events = [
        json.loads(line)
        for line in (ctx["base"] / "journal" / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    ctx["events"] = events
    ctx["fills"] = [e for e in events if e["event"] == "order_filled"]


@then("the golden-cross buy fills at the configured order size")
def _golden_buy(ctx):
    assert len(ctx["fills"]) == 2
    buy_event = ctx["fills"][0]
    buy = buy_event["fill"]
    assert buy["side"] == "buy"
    assert buy["gross_aud"] + buy["fee_aud"] == pytest.approx(250.0, abs=0.005)
    assert buy_event["order"]["strategy"] == "sma_cross"
    assert "golden cross" in buy_event["order"]["reason"]


@then(r"the death-cross sell of (?P<gross>[\d.]+) AUD fills despite the 500 AUD cap")
def _death_cross_sell_fills(ctx, gross):
    sell_event = ctx["fills"][1]
    sell = sell_event["fill"]
    assert sell["side"] == "sell"
    assert sell["gross_aud"] == pytest.approx(float(gross), abs=0.01)
    # The point of the scenario: the notional is above the cap, and it filled.
    assert sell["gross_aud"] > 500.0
    assert "death cross" in sell_event["order"]["reason"]
    assert "full balance" in sell_event["order"]["reason"]


@then("nothing is rejected and the position is fully closed")
def _position_closed(ctx):
    assert [e for e in ctx["events"] if e["event"] == "order_rejected"] == []
    state = json.loads((ctx["base"] / "state" / "portfolio.json").read_text(encoding="utf-8"))
    btc = sum(lot["quantity_btc"] for lot in state["lots"])
    assert btc == pytest.approx(0.0, abs=1e-9)
    assert state["cash_aud"] == pytest.approx(EXPECTED_FINAL_CASH_AUD, abs=0.01)


@when("I export ATO records from the journal")
def _export(ctx):
    out = ctx["base"] / "reports"
    code = main(["export", "--config", str(ctx["config"]), "--out", str(out)])
    assert code == 0
    ctx["summary"] = json.loads((out / "summary.json").read_text(encoding="utf-8"))


@then(
    r"the export replays the journal: (?P<proceeds>[\d.]+) AUD proceeds, "
    r"(?P<realised>[\d.]+) AUD realised"
)
def _export_reconciles(ctx, proceeds, realised):
    summary = ctx["summary"]
    assert summary["trade_count"] == 2
    assert summary["total_buys_aud"] == pytest.approx(250.0, abs=0.005)
    assert summary["total_sell_proceeds_aud"] == pytest.approx(float(proceeds), abs=0.01)
    assert summary["total_realised_gain_aud"] == pytest.approx(float(realised), abs=0.01)
    # The export is a pure journal replay: the seeded lot predates the
    # journal, so FIFO sees only the journalled buy and the open position
    # goes negative by the seeded 0.02 BTC.  Documented v1 behaviour —
    # the journal, not the state file, is the source of truth.
    assert summary["open_position"]["quantity_btc"] == pytest.approx(-0.02, abs=1e-6)


def test_position_closing_sell_above_order_cap_fills(tmp_path):
    run_scenario(
        """
        Scenario: a full-balance sell above the order-size cap still fills
            Given a seeded 0.02 BTC position and an sma_cross config
            When I run 40 ticks of the sample feed
            Then the golden-cross buy fills at the configured order size
            And the death-cross sell of 1722.09 AUD fills despite the 500 AUD cap
            And nothing is rejected and the position is fully closed
            When I export ATO records from the journal
            Then the export replays the journal: 1713.48 AUD proceeds, 1463.48 AUD realised
        """,
        base=tmp_path,
    )
