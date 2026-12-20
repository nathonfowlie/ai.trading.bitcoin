"""Asymmetric trend entry/exit (invented strategy #5, agent_open slot).

Hypothesis (pre-specified in results/search_space.json custom_queue BEFORE
any run): the symmetric channel Donchian (donchian_55_20: enter on a 55-day
high breakout, exit on a 20-day low breakdown) gives back profits in chop —
the fast 20-day-low exit fires on noise inside an intact uptrend, and the
0.5%/side fee model charges ~1% round-trip for every false turn. An
ASYMMETRIC design should do better: enter EARLY on a fast 20-day-high
breakout (catch turns sooner than the 55-day channel) but exit LATE, only
when the slow trend itself breaks (close < SMA100). Expectation: fewer
trades, less fee drag, shallower whipsaw losses, and comparable bull-market
upside because sustained trends keep price above SMA100 anyway.

Design decisions (all pre-specified):
- Entry: close[i] > max(closes[i-20 .. i-1]) (20-day-high breakout) AND
  close[i] >= SMA100(i) — no entering into a broken slow trend, which would
  otherwise cause an immediate next-day exit (fee round-trip).
- Exit: close[i] < SMA100(i) (trailing 100 closes INCLUDING day i).
- Hysteresis: stateful — flat until entry, then held through pullbacks
  until the slow exit fires. Weights in {0.0, 1.0}, long-only, causal
  (day i uses closes[0..i] only). Warm-up: both legs evaluable from
  day 99 (SMA100); the 20-day entry leg binds from day 20.

Falsification rule (pre-specified, same convention as strategies #1/#2):
baseline = donchian_55_20, the canonical symmetric channel rule this design
directly modifies (same baseline as custom #1). If the strategy does not
beat the baseline on the OOS risk-adjusted score
(return_pct - 0.5*|max_dd_pct|) over the untouched 30% tail in at least 3
of the 4 spans, the hypothesis is rejected. In-sample-only wins are not
evidence. An OOS "win" with near-zero exposure days on the tail does not
count (flat-position wins are vacuous — see REPORT.md pitfalls).
"""
from __future__ import annotations

NAME = "asymmetric_trend_exit"
FAMILY = "asymmetric_trend_exit"
HYPOTHESIS = (__doc__ or "").splitlines()[0]
PARAMS = {"entry_lb": 20, "sma_window": 100, "entry_requires_sma": True}


def build(closes: list[float], a: int) -> list[float]:
    """Position series over the FULL history; causal; long-only."""
    n = len(closes)
    e = PARAMS["entry_lb"]
    sw = PARAMS["sma_window"]
    warm = max(e, sw)  # both legs evaluable only after this many bars

    out = [0.0] * n
    pos = 0.0
    for i in range(n):
        if i < warm - 1:
            continue  # warm-up: stay flat
        hi = max(closes[i - e : i])
        s = sum(closes[i - sw + 1 : i + 1]) / sw
        entry_ok = closes[i] > hi and closes[i] >= s
        exit_ok = closes[i] < s
        if pos == 0.0:
            pos = 1.0 if entry_ok else 0.0
        else:
            pos = 0.0 if exit_ok else 1.0
        out[i] = pos
    return out