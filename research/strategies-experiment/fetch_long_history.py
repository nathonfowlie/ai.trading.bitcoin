"""Fetch ~2 years of daily BTC-AUD closes for indicator warm-up.

Tries, in order:
  a. CoinGecko market_chart days=max & interval=daily (full history)
  b. CoinGecko two windows: recent 365d + a 365d window ending ~2025-12-25
     (end_date is dd-mm-yyyy and must be within the past 366 days)
  c. Yahoo Finance chart API (BTC-AUD, range=2y, interval=1d)

Output: data/btc-aud-daily-2y.json — days + closes arrays.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "btc-aud-daily-2y.json"
UA = {"User-Agent": "Mozilla/5.0 (personal-research; bitcoin-trading-bot experiment)"}
MIN_DAYS = 620  # 252 (TSMOM warm-up) + 365 (evaluation) + buffer


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def cg_url(**params: str) -> str:
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    return f"https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?{qs}"


def from_coingecko_max():
    raw = get_json(cg_url(vs_currency="aud", days="max", interval="daily"))
    prices = raw.get("prices") or []
    _require_span(prices)
    return prices, "CoinGecko market_chart (aud, daily, max)"


def from_coingecko_windows():
    recent = get_json(cg_url(vs_currency="aud", days="365", interval="daily")).get("prices") or []
    older = get_json(
        cg_url(vs_currency="aud", days="365", interval="daily", end_date="25-12-2025")
    ).get("prices") or []
    prices = older + recent
    _require_span(prices)  # end_date is IGNORED on the free tier — validate
    return prices, "CoinGecko market_chart (aud, daily, two 365d windows)"


def _require_span(prices: list) -> None:
    """Reject results whose oldest point is <600 days before the newest."""
    if not prices:
        raise RuntimeError("no points")
    span_days = (prices[-1][0] - prices[0][0]) / 86_400_000
    if span_days < 600:
        raise RuntimeError(f"span only {span_days:.0f} days (need >=600)")


def from_yahoo():
    raw = get_json(
        "https://query1.finance.yahoo.com/v8/finance/chart/BTC-AUD?range=2y&interval=1d"
    )
    result = raw["chart"]["result"][0]
    ts_list = result.get("timestamp") or []
    closes_raw = result["indicators"]["quote"][0].get("close") or []
    prices = [
        [ts * 1000, c] for ts, c in zip(ts_list, closes_raw) if c is not None
    ]
    if len(prices) < MIN_DAYS:
        raise RuntimeError(f"yahoo returned {len(prices)} points")
    return prices, "Yahoo Finance chart API (BTC-AUD, range=2y, interval=1d)"


def main() -> int:
    errors = []
    prices = source = None
    for attempt in (from_yahoo, from_coingecko_max, from_coingecko_windows):
        try:
            prices, source = attempt()
            break
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{attempt.__name__}: {exc}")
    if prices is None:
        print("ALL SOURCES FAILED:", file=sys.stderr)
        for e in errors:
            print(" -", e, file=sys.stderr)
        return 1

    by_day: dict[str, float] = {}
    for ts_ms, price in prices:
        day = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).date().isoformat()
        if day not in by_day:
            by_day[day] = float(price)
    ordered = sorted(by_day.items())

    doc = {
        "note": (
            "REAL daily BTC-AUD market data (~2 years) for the strategy "
            f"comparison experiment. Source: {source}. Fetched "
            f"{datetime.now(timezone.utc).isoformat()}. Only the last 365 "
            "days are the evaluation window; earlier data is indicator "
            "warm-up. Not a record of Independent Reserve trades."
        ),
        "source": source,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "days": [d for d, _ in ordered],
        "closes": [round(p, 2) for _, p in ordered],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"source: {source}")
    print(f"points: {len(ordered)}  first: {ordered[0][0]} @ {ordered[0][1]:.2f}")
    print(f"                        last: {ordered[-1][0]} @ {ordered[-1][1]:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
