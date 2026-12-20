"""Calendar-seasonality tilt on time-series momentum (invented strategy #4).

Hypothesis (pre-specified in results/search_space.json custom_queue BEFORE
any run): BTC shows Q4/January strength in some years (the widely-circulated
"Uptober" / January-rally narrative), with August-September the historically
weak months. If that seasonality is a persistent effect, tilting a trend
strategy's exposure by month-of-year — full size in strong months, reduced
size in neutral/weak months — should improve risk-adjusted return versus the
untitled trend signal, because exposure is concentrated where the (claimed)
edge is highest.

Falsification rule (pre-specified, same convention as strategies #1-#3): if
the tilted strategy does NOT beat plain tsmom_252 on the OOS risk-adjusted
score (return_pct - 0.5*|max_dd_pct|) over the untouched 30% tail in at
least 3 of the 4 spans, the hypothesis is rejected as a null result and
reported honestly. An OOS "win" with tail exposure below 10% does not count
(flat-position wins are vacuous — see REPORT.md pitfalls). In-sample-only
wins are not evidence.

Honesty caveats (stated before results):
- The strong/neutral/weak month assignment comes from popular BTC calendar
  lore, NOT fitted to this dataset — but that lore was itself formed from
  this same history, so residual selection bias in the month choice cannot
  be ruled out. The 70/30 OOS tail is a guard, not a proof.
- Calendar seasonality in BTC is at best weakly supported; a null result is
  the a-priori expected outcome. This test exists to measure, not confirm.
- The tilt can only REDUCE exposure (weights capped at 1.0 = the base
  signal's own all-in level), so in strong bull tails it necessarily gives
  up return vs the baseline; the hypothesis claims the risk-adjusted trade
  is still worth it, not that raw return improves everywhere.

Design:
- Base signal: canonical pos_tsmom(closes, 252) — identical logic to the
  tsmom_252 registry entry, so the comparison isolates the calendar leg.
- Month multiplier (pre-specified, applied to the base signal):
    strong months {10, 11, 12, 1}:  x1.00
    neutral months {2..7}:          x0.75
    weak months {8, 9}:             x0.50
- Month-of-year is read from the frozen dataset's date series (read-only
  access to strategies-experiment/data/, never modified). A calendar date is
  known on the day it occurs, so this is causal — no lookahead.
- Weights in [0.0, 1.0]; long-only; no leverage.
"""
from __future__ import annotations

import json
from pathlib import Path

NAME = "calendar_seasonality"
FAMILY = "calendar_seasonality"
HYPOTHESIS = (__doc__ or "").splitlines()[0]
PARAMS = {
    "base": "tsmom_252",
    "lookback": 252,
    "strong_months": (10, 11, 12, 1),
    "neutral_months": (2, 3, 4, 5, 6, 7),
    "weak_months": (8, 9),
    "mult_strong": 1.00,
    "mult_neutral": 0.75,
    "mult_weak": 0.50,
}

# Frozen dataset's date series, loaded lazily on first build() so module
# import never touches the filesystem (campaign catches import errors).
_DATA = (Path(__file__).resolve().parents[2]
         / "strategies-experiment" / "data" / "btc-aud-daily-10y.json")
_DAYS: list[str] | None = None


def _month_per_bar(n: int) -> list[int]:
    """Month-of-year for each bar index, from the frozen date series."""
    global _DAYS
    if _DAYS is None:
        _DAYS = json.loads(_DATA.read_text(encoding="utf-8"))["days"]
    if len(_DAYS) != n:
        raise ValueError(
            f"frozen date series length {len(_DAYS)} != closes length {n}; "
            "month mapping would be misaligned")
    return [int(ds[5:7]) for ds in _DAYS]


def build(closes: list[float], a: int) -> list[float]:
    """Position series over the FULL history; causal; long-only."""
    n = len(closes)
    lb = PARAMS["lookback"]
    months = _month_per_bar(n)
    strong = set(PARAMS["strong_months"])
    weak = set(PARAMS["weak_months"])
    m_s = PARAMS["mult_strong"]
    m_n = PARAMS["mult_neutral"]
    m_w = PARAMS["mult_weak"]

    out = [0.0] * n
    for i in range(n):
        # base leg: identical to experiment.pos_tsmom(closes, 252)
        if i < lb or closes[i] <= closes[i - lb]:
            continue  # flat
        m = months[i]
        out[i] = m_s if m in strong else (m_w if m in weak else m_n)
    return out