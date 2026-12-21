"""Fetch 15-minute intraday BTC-AUD bars (Yahoo Finance) for future intraday research.

Owner instruction 2026-12-21: dataset refreshes also collect intraday data.
Yahoo's chart API caps 15m bars at range=60d, so deep history is not
backfillable; each fetch pulls the trailing 60 days and MERGES into
data/btc-aud-15m.json (dedupe by timestamp, newest fetch wins), so the
file accumulates forward from the first fetch (2026-12-21).

Output: research/strategy-lab/data/btc-aud-15m.json
  {note, source, interval, fetched_at, ts: [UTC ISO-8601...], closes: [...]}
Timestamps are UTC ISO-8601 (machine format; human-facing docs localise).
Host fallback: query1 then query2 (query1 has shown transient DNS failures
on this host; see REPORT.md experiment log 2026-12-21 22:54 AEDT).
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "btc-aud-15m.json"
UA = {"User-Agent": "Mozilla/5.0 (personal-research; bitcoin-trading-bot experiment)"}
HOSTS = [
    "https://query1.finance.yahoo.com/v8/finance/chart/BTC-AUD?range=60d&interval=15m",
    "https://query2.finance.yahoo.com/v8/finance/chart/BTC-AUD?range=60d&interval=15m",
]


def fetch() -> list[tuple[int, float]]:
    """Return [(ts_ms, close)] from the first host that answers; raise if none do."""
    last_exc: Exception | str = "no hosts tried"
    for url in HOSTS:
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = json.loads(resp.read().decode())
            result = raw["chart"]["result"][0]
            ts_list = result.get("timestamp") or []
            closes = result["indicators"]["quote"][0].get("close") or []
            pts = [(int(ts) * 1000, float(c))
                   for ts, c in zip(ts_list, closes) if c is not None]
            if pts:
                return pts
            last_exc = RuntimeError("empty result")
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            print(f"{url.split('/')[2]} failed: {exc!r}", file=sys.stderr)
    raise RuntimeError(f"all hosts failed: {last_exc!r}")


def main() -> int:
    try:
        pts = fetch()
    except RuntimeError as exc:
        print(f"intraday fetch failed: {exc}", file=sys.stderr)
        return 1
    if len(pts) < 1000:
        print(f"too few points: {len(pts)}", file=sys.stderr)
        return 1

    # merge with existing file: dedupe by ts, new fetch wins
    merged: dict[int, float] = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            for ts_iso, c in zip(old.get("ts", []), old.get("closes", [])):
                merged[int(datetime.fromisoformat(ts_iso).timestamp() * 1000)] = float(c)
        except Exception as exc:  # noqa: BLE001
            print(f"existing file unreadable, starting fresh: {exc!r}", file=sys.stderr)
    new_count = sum(1 for ts_ms, _ in pts if ts_ms not in merged)
    for ts_ms, price in pts:
        merged[ts_ms] = price
    ordered = sorted(merged.items())
    vals = dict(ordered)

    def iso(ts_ms: int) -> str:
        return datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).isoformat()

    doc = {
        "note": (
            "REAL 15-minute intraday BTC-AUD market data for future intraday "
            "research (owner instruction 2026-12-21). Source: Yahoo Finance "
            "chart API (BTC-AUD, range=60d, interval=15m — Yahoo's maximum "
            "for 15m bars). Each fetch merges the trailing 60 days into this "
            "file (dedupe by timestamp, newest fetch wins), so depth "
            "accumulates forward from the first fetch. The trailing bar may "
            "be in progress. UTC ISO-8601 timestamps. Not a record of "
            "Independent Reserve trades."
        ),
        "source": "Yahoo Finance chart API (BTC-AUD, range=60d, interval=15m)",
        "interval": "15m",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "ts": [iso(ts_ms) for ts_ms, _ in ordered],
        "closes": [round(vals[ts_ms], 2) for ts_ms, _ in ordered],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"points: {len(ordered)} (new this fetch: {new_count})")
    print(f"first: {iso(ordered[0][0])} @ {vals[ordered[0][0]]:.2f}")
    print(f"last:  {iso(ordered[-1][0])} @ {vals[ordered[-1][0]]:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())