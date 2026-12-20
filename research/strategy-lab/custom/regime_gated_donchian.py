"""Regime-gated Donchian breakout (invented strategy #1).

Hypothesis (pre-specified in results/search_space.json custom_queue BEFORE
any run): Donchian breakouts fail in high-volatility chop — breakouts that
fire while daily volatility is elevated are disproportionately false breaks,
and the 0.5%/side fee model punishes the resulting whipsaws. Gating NEW
entries by a causal volatility-regime filter (only enter when the 20-day
ATR% proxy is at or below its own trailing 252-day median) should cut
whipsaw trades and improve risk-adjusted return vs plain donchian_55_20.

Falsification rule (pre-specified): if the gated variant does not beat
plain donchian_55_20 on the OOS risk-adjusted score
(return_pct - 0.5*|max_dd_pct|) over the untouched 30% tail in at least 3
of the 4 spans, the hypothesis is rejected. In-sample-only wins are not
evidence.

Design notes:
- Base signal: canonical donchian (entry 55, exit 20) — identical logic to
  experiment.pos_donchian so the comparison is clean.
- ATR% proxy: mean(|close_i/close_{i-1} - 1|) over the trailing 20 days
  (close-based; the dataset is daily closes only — the same approximation
  the reviewed supertrend implementation uses).
- Regime gate: a new entry is allowed only when today's ATR% proxy is at or
  below the median of the trailing 252-day ATR% window (window includes
  today's value; causal — uses closes[0..i] only). Adaptive: no fixed vol
  threshold fitted to this dataset. The window is only evaluated once it is
  fully past warm-up, so it never contains an undefined value.
- Exits are NEVER gated: once long, the donchian exit channel governs.
  (Gating exits would convert the strategy into something else entirely.)
- Long-only, weights in {0.0, 1.0}.
"""
from __future__ import annotations

NAME = "regime_gated_donchian"
FAMILY = "regime_gated_donchian"
HYPOTHESIS = (__doc__ or "").splitlines()[0]
PARAMS = {"entry": 55, "exit_": 20, "atr_window": 20, "gate_lookback": 252}


def _median(xs: list[float]) -> float:
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else 0.5 * (s[m - 1] + s[m])


def build(closes: list[float], a: int) -> list[float]:
    """Position series over the FULL history; causal; long-only."""
    n = len(closes)
    entry_w = PARAMS["entry"]
    exit_w = PARAMS["exit_"]
    atr_w = PARAMS["atr_window"]
    gate_lb = PARAMS["gate_lookback"]

    # daily absolute returns (causal)
    absret = [0.0] * n
    for i in range(1, n):
        prev = closes[i - 1]
        absret[i] = abs(closes[i] / prev - 1.0) if prev > 0 else 0.0

    # rolling ATR% proxy; None during warm-up (first atr_w-1 days)
    atrpct: list[float | None] = [None] * n
    for i in range(atr_w - 1, n):
        atrpct[i] = sum(absret[i - atr_w + 1 : i + 1]) / atr_w

    out = [0.0] * n
    position = 0.0
    for i in range(n):
        # Regime gate: allow a new entry only when today's ATR% is at/below
        # the median of the trailing gate_lb-day ATR% window. The index bound
        # (+ atr_w - 1) keeps the window entirely past warm-up so it can
        # never contain an undefined value.
        gate_open = False
        if i >= gate_lb + atr_w - 1:
            window = atrpct[i - gate_lb + 1 : i + 1]
            today = atrpct[i]
            if today is not None and all(v is not None for v in window):
                win: list[float] = [float(v) for v in window if v is not None]
                gate_open = today <= _median(win)

        # base donchian entry (gated)
        if i >= entry_w and position == 0.0:
            hi = max(closes[i - entry_w : i])
            if closes[i] > hi and gate_open:
                position = 1.0
        # base donchian exit (never gated)
        if i >= exit_w and position == 1.0:
            lo = min(closes[i - exit_w : i])
            if closes[i] < lo:
                position = 0.0
        out[i] = position
    return out