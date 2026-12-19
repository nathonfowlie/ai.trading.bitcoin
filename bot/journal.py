"""Structured JSONL event journal — the durable record of everything.

One JSON object per line: ``{"ts_utc": ..., "event": ..., ...payload}``.
Every order, fill, rejection, halt, config load and feed switch is journaled;
the ATO export (:mod:`bot.ato`) replays ``order_filled`` events from here, so
the journal is the compliance-critical artefact.  It is append-only and
exportable; the owner remains responsible for ATO reporting — these records
are inputs to it, not a lodgment.

Lines are written with ``encoding="utf-8"`` and an explicit ``\\n`` so the
file is identical on Windows and Unix.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Iterator

from .timeutil import utc_now

log = logging.getLogger(__name__)

#: Canonical event types (other strings are allowed but these are the ones
#: the export/CLI know about).
EVENT_RUN_START = "run_start"
EVENT_RUN_END = "run_end"
EVENT_CONFIG_LOADED = "config_loaded"
EVENT_FEED_READY = "feed_ready"
EVENT_FEED_ERROR = "feed_error"
EVENT_FEED_SWITCH = "feed_switch"
EVENT_ORDER_SUBMITTED = "order_submitted"
EVENT_ORDER_FILLED = "order_filled"
EVENT_ORDER_REJECTED = "order_rejected"
EVENT_RISK_HALT = "risk_halt"
EVENT_TICK = "tick"
EVENT_EXPORT = "export"
EVENT_BACKTEST_START = "backtest_start"
EVENT_BACKTEST_END = "backtest_end"


class Journal:
    """Append-only JSONL event log."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event: str, **payload) -> dict:
        """Append one event; returns the record that was written."""
        record = {"ts_utc": utc_now().isoformat(timespec="milliseconds"), "event": event}
        record.update(payload)
        line = json.dumps(record, ensure_ascii=False, separators=(",", ":"), default=str)
        with open(self.path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(line + "\n")
        return record

    def read(self, skip_malformed: bool = True) -> Iterator[dict]:
        """Yield every well-formed record, in file order.

        Malformed lines are skipped (with a warning) rather than blowing up
        an export — one corrupt line must not destroy the audit trail.
        """
        if not self.path.exists():
            return
        with open(self.path, "r", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    if not skip_malformed:
                        raise
                    log.warning("skipping malformed journal line %d in %s", lineno, self.path)

    def events(self, event_type: str) -> Iterator[dict]:
        """Yield records whose ``event`` matches ``event_type``."""
        for record in self.read():
            if record.get("event") == event_type:
                yield record

    def __len__(self) -> int:
        return sum(1 for _ in self.read())