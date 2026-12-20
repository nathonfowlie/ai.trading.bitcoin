"""Fetch 10 years of daily BTC-AUD closes (Yahoo Finance) for the walk-forward test.

Output: data/btc-aud-daily-10y.json — same shape as btc-aud-daily-2y.json
(days + closes arrays, source note). Yahoo's BTC-AUD daily history reaches
back to 2016-12-20 via range=10y (range=max downsamples to ~monthly).
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "btc-aud-daily-10y.json"
UA = {"User-Agent": "Mozilla/5.0 (personal-research; bitcoin-trading-bot experiment)"}


def main() -> int:
    url = "https://query1.finance.yahoo.com/v8/finance/chart/BTC-AUD?range=10y&interval=1d"
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = json.loads(resp.read().decode())
        result = raw["chart"]["result"][0]
        ts_list = result.get("timestamp") or []
        closes_raw = result["indicators"]["quote"][0].get("close") or []
        prices = [[ts * 1000, c] for ts, c in zip(ts_list, closes_raw) if c is not None]
    except Exception as exc:  # noqa: BLE001
        print(f"yahoo failed: {exc!r}", file=sys.stderr)
        return 1

    if len(prices) < 3000:
        print(f"too few points: {len(prices)}", file=sys.stderr)
        return 1

    by_day: dict[str, float] = {}
    for ts_ms, price in prices:
        day = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).date().isoformat()
        if day not in by_day:
            by_day[day] = float(price)
    ordered = sorted(by_day.items())

    doc = {
        "note": (
            "REAL daily BTC-AUD market data (10 years) for the walk-forward "
            "strategy-selection experiment. Source: Yahoo Finance chart API "
            "(BTC-AUD, range=10y, interval=1d). Fetched "
            f"{datetime.now(timezone.utc).isoformat()}. First point is used "
            "as indicator/selection warm-up only. Not a record of "
            "Independent Reserve trades."
        ),
        "source": "Yahoo Finance chart API (BTC-AUD, range=10y, interval=1d)",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "days": [d for d, _ in ordered],
        "closes": [round(p, 2) for _, p in ordered],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"points: {len(ordered)}  first: {ordered[0][0]} @ {ordered[0][1]:.2f}")
    print(f"                        last: {ordered[-1][0]} @ {ordered[-1][1]:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
