"""Regenerate the bundled sample market-data fixture.

The fixture is **synthetic** — it is not a record of actual Independent
Reserve trades.  It exists so the bot can run, be demoed and be tested with
no network access at all.  Run:

    python scripts/make_sample_feed.py

The output is deterministic (fixed seed), so the file is stable across runs
and safe to commit.
"""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 42
TICKS = 600
INTERVAL_SECONDS = 60
START = datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc)
BASE_PRICE = 72_000.0  # roughly in the ballpark of XBT-AUD; purely illustrative

OUTPUT = Path(__file__).resolve().parent.parent / "bot" / "data" / "sample_feed.json"


def generate() -> dict:
    rng = random.Random(SEED)
    ticks = []
    noise = 0.0  # AR(1) random-walk component
    for i in range(TICKS):
        t = i
        # A few sine waves of different periods guarantee SMA(5/20) crossovers
        # at interesting points; the AR(1) noise keeps it from looking clean.
        noise = 0.98 * noise + rng.gauss(0.0, 0.0012)
        log_price = (
            math.log(BASE_PRICE)
            + 0.055 * math.sin(2 * math.pi * t / 210.0)
            + 0.028 * math.sin(2 * math.pi * t / 71.0 + 1.3)
            + 0.010 * math.sin(2 * math.pi * t / 23.0 + 0.4)
            + noise
        )
        last = round(math.exp(log_price), 2)
        spread = last * rng.uniform(0.0001, 0.0004)
        ticks.append(
            {
                "timestamp": (START + timedelta(seconds=INTERVAL_SECONDS * i)).isoformat(),
                "primary": "Xbt",
                "secondary": "Aud",
                "last_price": last,
                "bid": round(last - spread, 2),
                "ask": round(last + spread, 2),
                "volume_24h": round(rng.uniform(14.0, 26.0), 2),
            }
        )
    return {
        "note": (
            "Synthetic sample market data for offline runs, backtests and tests. "
            "NOT a record of real Independent Reserve trades. Regenerate with "
            "scripts/make_sample_feed.py (deterministic, seed 42)."
        ),
        "generated_by": "scripts/make_sample_feed.py",
        "primary": "Xbt",
        "secondary": "Aud",
        "tick_interval_seconds": INTERVAL_SECONDS,
        "ticks": ticks,
    }


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    data = generate()
    OUTPUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(data['ticks'])} ticks -> {OUTPUT}")


if __name__ == "__main__":
    main()