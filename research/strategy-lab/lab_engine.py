"""Strategy-lab engine — spans, bounded simulation, stop-loss overlays, metrics.

Builds directly on the discipline of `research/strategies-experiment/` (same
fee model, same frozen data, same 10,000 AUD start) and adds what the lab
needs on top:

  * trailing evaluation spans — 10y / 5y / 3y / 1y anchored to the dataset's
    last date (calendar-anchored, like spans_eval.py)
  * bounded simulation over any [a, b) window with fresh START capital
  * stop-loss overlays (fixed % from entry, trailing % from peak) applicable
    to ANY position series
  * unified metrics (final AUD, profit AUD, return, max DD, exposure, trades,
    fees) so signal strategies and DCA weight variants rank on one table

Model (identical to the canonical harnesses — do not drift):
  * fee 0.5% per side (Independent Reserve base tier), charged on fills
  * fills at the day's close, no slippage/spread/latency, no partial fills
  * long-only, cash otherwise; never borrow
  * START = 10,000 AUD for every run, every span

Pure standard library. Python 3.11+.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parent / "strategies-experiment"
DATA = EXP_DIR / "data" / "btc-aud-daily-10y.json"

# Reuse the canonical constants/helpers so the lab can never drift from the
# reviewed harnesses. (experiment.py defines FEE, START, max_drawdown.)
sys.path.insert(0, str(EXP_DIR))
from experiment import FEE, START, max_drawdown  # noqa: E402

SPANS_YEARS = (10, 5, 3, 1)


# --------------------------------------------------------------------------
# data + spans
# --------------------------------------------------------------------------
def load_data(path: Path | None = None):
    """Return (days, closes) from the frozen 10y BTC-AUD daily dataset."""
    doc = json.loads((path or DATA).read_text(encoding="utf-8"))
    return doc["days"], doc["closes"], doc


def _parse(ds: str) -> date:
    y, m, d = (int(p) for p in ds.split("-"))
    return date(y, m, d)


def first_index_on_or_after(days: list[str], target: date) -> int:
    for i, ds in enumerate(days):
        if _parse(ds) >= target:
            return i
    return 0


def span_indices(days: list[str], spans_years=SPANS_YEARS) -> dict[str, tuple[int, int]]:
    """Trailing calendar-anchored spans: {name: (start_idx, end_idx_exclusive)}.

    The 10y span is the full dataset. An Ny span starts on the first day on
    or after (last_date - N years) and ends at the dataset's last day.
    """
    n = len(days)
    last = _parse(days[-1])
    out = {}
    for yrs in spans_years:
        if yrs >= 10:
            out[f"{yrs}y"] = (0, n)
        else:
            target = date(last.year - yrs, last.month, last.day)
            out[f"{yrs}y"] = (first_index_on_or_after(days, target), n)
    return out


# --------------------------------------------------------------------------
# simulation
# --------------------------------------------------------------------------
def simulate_bounded(positions: list[float], closes: list[float], a: int, b: int,
                     fee: float = FEE, start: float = START) -> dict:
    """Trade `positions` over the bounded window [a, b) at each close.

    Same execution model as experiment.simulate (target-weight rebalancing,
    fee on both sides, never borrow, scale-to-afford on buys) but with an
    explicit window end and fresh `start` capital at `a`.
    """
    cash, shares = start, 0.0
    curve, fees_paid, trades = [], 0.0, 0
    days_in_market = 0
    for i in range(a, b):
        price = closes[i]
        equity = cash + shares * price
        target = positions[i]
        if target > 0:
            days_in_market += 1
        target_shares = (target * equity) / price
        delta_value = (target_shares - shares) * price
        if delta_value > 1e-9:  # buy
            cost = delta_value * (1 + fee)
            if cost > cash:  # never borrow; scale to what we can afford
                cost = cash
                delta_value = cost / (1 + fee)
                target_shares = shares + delta_value / price
            fees_paid += cost - delta_value
            shares = target_shares
            cash -= cost
            trades += 1
        elif delta_value < -1e-9:  # sell
            sell_value = -delta_value
            proceeds = sell_value * (1 - fee)
            fees_paid += sell_value - proceeds
            shares = target_shares
            cash += proceeds
            trades += 1
        curve.append(cash + shares * price)
    return {
        "final": cash + shares * closes[b - 1],
        "curve": curve,
        "fees": fees_paid,
        "trades": trades,
        "time_in_market_pct": 100 * days_in_market / max(1, len(curve)),
    }


# --------------------------------------------------------------------------
# stop-loss overlays
# --------------------------------------------------------------------------
def apply_stop(positions: list[float], closes: list[float], a: int, b: int,
               fixed_stop: float | None = None, trail_stop: float | None = None
               ) -> list[float]:
    """Overlay stop-losses on a position series within [a, b).

    Semantics (daily closes only — documented, honest model):
      * entry price / peak are tracked from the day the position opens;
        no pre-window state is carried in
      * fixed_stop: force flat when close <= entry * (1 - fixed_stop)
      * trail_stop: force flat when close <= peak * (1 - trail_stop)
      * on the forced-flat day the position exits; if the underlying signal
        is still long the NEXT day, the position re-opens at that day's
        close (a fresh entry, with a fresh stop measured from it). Repeated
        triggering in a falling market therefore bleeds fees — that cost is
        real and shows up in the results.
    Returns a full-length copy of `positions` (only [a, b) is modified).
    """
    if fixed_stop is None and trail_stop is None:
        return list(positions)
    out = list(positions)
    entry: float | None = None
    peak: float | None = None
    for i in range(a, b):
        w = positions[i]
        if w > 0:
            if entry is None or peak is None:  # position opens (or re-opens) today
                entry = closes[i]
                peak = closes[i]
            else:
                peak = max(peak, closes[i])
            hit = False
            if fixed_stop is not None and closes[i] <= entry * (1 - fixed_stop):
                hit = True
            elif trail_stop is not None and closes[i] <= peak * (1 - trail_stop):
                hit = True
            if hit:
                out[i] = 0.0
                entry = None
                peak = None
        else:
            entry = None
            peak = None
    return out


# --------------------------------------------------------------------------
# metrics
# --------------------------------------------------------------------------
def metrics(sim: dict, positions_slice: list[float], start: float = START) -> dict:
    """Unified metric block shared by signal strategies and DCA variants."""
    final = sim["final"]
    return {
        "final_aud": round(final, 2),
        "profit_aud": round(final - start, 2),
        "return_pct": round((final / start - 1) * 100, 2),
        "max_dd_pct": round(max_drawdown(sim["curve"]), 2),
        "exposure_pct": round(100.0 * sum(positions_slice) / max(1, len(positions_slice)), 1),
        "trades": sim["trades"],
        "fees_aud": round(sim["fees"], 2),
        "time_in_market_pct": round(sim.get("time_in_market_pct", 0.0), 1),
    }


def evaluate(pos_series: list[float], closes: list[float], a: int, b: int,
             fixed_stop: float | None = None, trail_stop: float | None = None) -> dict:
    """Full evaluation of one position series over span [a, b), optional stops."""
    series = apply_stop(pos_series, closes, a, b, fixed_stop, trail_stop)
    sim = simulate_bounded(series, closes, a, b)
    m = metrics(sim, series[a:b])
    if fixed_stop is not None:
        m["fixed_stop_pct"] = round(fixed_stop * 100, 1)
    if trail_stop is not None:
        m["trail_stop_pct"] = round(trail_stop * 100, 1)
    return m


def risk_adjusted(m: dict) -> float:
    """The walk-forward harness's selection score: return - 0.5 * |maxDD|."""
    return m["return_pct"] - 0.5 * abs(m["max_dd_pct"])