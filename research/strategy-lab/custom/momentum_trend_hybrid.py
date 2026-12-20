"""Momentum + trend-filter hybrid (invented strategy #2).

Hypothesis (pre-specified in results/search_space.json custom_queue BEFORE
any run): time-series momentum (tsmom_252: long when close > close 252 days
ago) whipsaws in range-bound markets — in a chop, the 12-month momentum flip
fires on noise and the 0.5%/side fee model punishes every false turn. Gating
entries with a slower trend filter (close must ALSO be above its own 100-day
SMA) should cut whipsaw trades and reduce drawdowns without giving up
bull-market exposure, because in sustained uptrends both conditions agree.

Falsification rule (pre-specified, same convention as strategy #1): if the
hybrid does not beat plain tsmom_252 on the OOS risk-adjusted score
(return_pct - 0.5*|max_dd_pct|) over the untouched 30% tail in at least 3 of
the 4 spans, the hypothesis is rejected. In-sample-only wins are not
evidence. Additionally, an OOS "win" with near-zero exposure days on the
tail does not count (flat-position wins are vacuous — see REPORT.md
pitfalls).

Design notes:
- Base signal: canonical pos_tsmom(closes, 252) — identical logic to
  experiment.pos_tsmom so the comparison is clean.
- Gate: close[i] > SMA100(i) (simple moving average of the trailing 100
  closes INCLUDING day i; causal — uses closes[0..i] only). The gate binds
  only from day 99; the momentum leg from day 252.
- Both legs must agree to be long; flat otherwise. No state, no hysteresis.
- Long-only, weights in {0.0, 1.0}.
"""
from __future__ import annotations

NAME = "momentum_trend_hybrid"
FAMILY = "momentum_trend_hybrid"
HYPOTHESIS = (__doc__ or "").splitlines()[0]
PARAMS = {"lookback": 252, "sma_window": 100}


def build(closes: list[float], a: int) -> list[float]:
    """Position series over the FULL history; causal; long-only."""
    n = len(closes)
    lb = PARAMS["lookback"]
    sw = PARAMS["sma_window"]

    out = [0.0] * n
    for i in range(n):
        # momentum leg: close above its level lb days ago (causal)
        mom_ok = i >= lb and closes[i] > closes[i - lb]
        # trend-filter leg: close above its own trailing sw-day SMA
        trend_ok = False
        if i >= sw - 1:
            s = sum(closes[i - sw + 1 : i + 1]) / sw
            trend_ok = closes[i] > s
        out[i] = 1.0 if (mom_ok and trend_ok) else 0.0
    return out