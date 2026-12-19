"""Tests for the JSONL journal."""

from __future__ import annotations

import json

from bot.journal import Journal


def test_log_and_read_roundtrip(tmp_path):
    journal = Journal(tmp_path / "events.jsonl")
    journal.log("run_start", bot_version="1.0.0")
    journal.log("order_filled", side="buy", qty=0.01)

    records = list(journal.read())
    assert len(records) == 2
    assert records[0]["event"] == "run_start"
    assert records[0]["bot_version"] == "1.0.0"
    assert "ts_utc" in records[0]
    assert records[1]["event"] == "order_filled"
    assert records[1]["qty"] == 0.01


def test_each_line_is_valid_json(tmp_path):
    path = tmp_path / "events.jsonl"
    journal = Journal(path)
    journal.log("a", x=1)
    journal.log("b", x=2)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    for line in lines:
        json.loads(line)  # must not raise


def test_events_filter(tmp_path):
    journal = Journal(tmp_path / "events.jsonl")
    journal.log("order_filled", n=1)
    journal.log("order_rejected", n=2)
    journal.log("order_filled", n=3)
    filled = list(journal.events("order_filled"))
    assert [r["n"] for r in filled] == [1, 3]


def test_malformed_lines_are_skipped(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text(
        '{"event":"a"}\nnot-json\n{"event":"b"}\n',
        encoding="utf-8",
    )
    journal = Journal(path)
    events = [r["event"] for r in journal.read()]
    assert events == ["a", "b"]


def test_len(tmp_path):
    journal = Journal(tmp_path / "events.jsonl")
    assert len(journal) == 0
    journal.log("x")
    journal.log("y")
    assert len(journal) == 2


def test_read_missing_file_is_empty(tmp_path):
    journal = Journal(tmp_path / "nope.jsonl")
    assert list(journal.read()) == []