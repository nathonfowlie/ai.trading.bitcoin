"""ATO export tests — FIFO correctness on hand-built trade streams."""

from __future__ import annotations

import csv
import json

import pytest

from bot.ato import build_summary, build_trade_records, export
from bot.journal import EVENT_ORDER_FILLED, Journal


def fill(ts, side, qty, price, fee, net, realised=None, reason=""):
    return {
        "timestamp": ts,
        "side": side,
        "quantity_btc": qty,
        "price_aud": price,
        "fee_aud": fee,
        "gross_aud": round(qty * price, 2),
        "net_aud": net,
        "realised_gain_aud": realised,
        "reason": reason,
    }


# Buy 0.1 @ 50k (fee 25) in FY2025-26, buy 0.1 @ 60k (fee 30) in FY2025-26,
# sell 0.15 @ 70k (fee 52.5) in FY2026-27.
FILLS = [
    fill("2025-08-01T00:00:00+00:00", "buy", 0.1, 50_000.0, 25.0, -5_025.0),
    fill("2026-01-15T00:00:00+00:00", "buy", 0.1, 60_000.0, 30.0, -6_030.0),
    fill("2026-07-15T00:00:00+00:00", "sell", 0.15, 70_000.0, 52.5, 10_447.5),
]


def test_fifo_realised_gain():
    records = build_trade_records(FILLS)
    sell = records[-1]
    # FIFO: first 0.1 from the 50k lot (cost 5025), then 0.05 from the 60k
    # lot (cost 3015) -> cost taken 8040; net proceeds 10447.5.
    assert sell.realised_gain_aud == pytest.approx(10_447.5 - 8_040.0, abs=0.01)


def test_running_cost_basis_after_each_trade():
    records = build_trade_records(FILLS)
    assert records[0].running_cost_basis_aud == pytest.approx(5_025.0)
    assert records[1].running_cost_basis_aud == pytest.approx(11_055.0)
    # After selling 0.15 FIFO: 0.05 of the 60k lot remains (cost 3015).
    assert records[2].running_cost_basis_aud == pytest.approx(3_015.0)


def test_timestamps_utc_and_sydney():
    records = build_trade_records(FILLS)
    assert records[0].ts_utc == "2025-08-01T00:00:00Z"
    # Sydney is UTC+10 in August (AEST): 10:00 local.
    assert records[0].ts_sydney.startswith("2025-08-01T10:00:00")
    assert "+10:00" in records[0].ts_sydney


def test_financial_year_grouping():
    records = build_trade_records(FILLS)
    assert records[0].financial_year == "FY2025-26"
    assert records[2].financial_year == "FY2026-27"
    summary = build_summary(records)
    assert "FY2026-27" in summary["by_financial_year"]
    assert summary["by_financial_year"]["FY2026-27"]["realised_gain_aud"] == pytest.approx(
        10_447.5 - 8_040.0, abs=0.01
    )
    assert summary["total_realised_gain_aud"] == pytest.approx(10_447.5 - 8_040.0, abs=0.01)


def test_open_position_after_partial_sell():
    summary = build_summary(build_trade_records(FILLS))
    assert summary["open_position"]["quantity_btc"] == pytest.approx(0.05)
    assert summary["open_position"]["cost_basis_aud"] == pytest.approx(3_015.0)


def test_unordered_input_is_sorted_by_timestamp():
    shuffled = [FILLS[2], FILLS[0], FILLS[1]]
    records = build_trade_records(shuffled)
    assert [r.side for r in records] == ["buy", "buy", "sell"]


def test_export_writes_csv_json_summary(tmp_path):
    journal = Journal(tmp_path / "journal" / "events.jsonl")
    for f in FILLS:
        journal.log(EVENT_ORDER_FILLED, order={}, fill=f)

    out_dir = tmp_path / "reports"
    summary = export(journal.path, out_dir)

    assert (out_dir / "trades.csv").exists()
    assert (out_dir / "trades.json").exists()
    assert (out_dir / "summary.json").exists()

    with open(out_dir / "trades.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 3
    assert rows[0]["side"] == "buy"
    assert rows[2]["side"] == "sell"
    assert float(rows[2]["realised_gain_aud"]) == pytest.approx(10_447.5 - 8_040.0, abs=0.01)

    trades_json = json.loads((out_dir / "trades.json").read_text(encoding="utf-8"))
    assert len(trades_json["trades"]) == 3
    assert "disclaimer" in trades_json

    summary_json = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary_json["total_realised_gain_aud"] == pytest.approx(
        summary["total_realised_gain_aud"]
    )
    assert "not tax advice" in summary_json["disclaimer"].lower()


def test_export_empty_journal(tmp_path):
    journal = Journal(tmp_path / "events.jsonl")
    summary = export(journal.path, tmp_path / "out")
    assert summary["trade_count"] == 0
    assert (tmp_path / "out" / "trades.csv").exists()