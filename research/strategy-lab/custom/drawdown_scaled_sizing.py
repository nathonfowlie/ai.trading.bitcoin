"""Drawdown-scaled sizing overlay (invented strategy #3).

Hypothesis (pre-specified in results/search_space.json custom_queue BEFORE
any run): vol-target sizing (vt_20: weight = min(1, 4%/realized 20d vol))
de-risks too slowly in crashes — realized vol spikes lag the price fall, so
the portfolio still carries heavy size while the drawdown is already deep.
A position size scaled by distance from the running all-time-high (deeper
de-risking as drawdown deepens) should improve max drawdown on the 10y span
without abandoning the vol-target policy's calm-market behaviour.

Falsification rule (pre-specified, same convention as strategies #1/#2):
if the overlay does not beat plain vol_target_20 on the OOS risk-adjusted
score (return_pct - 0.5*|max_dd_pct|) over the untouched 30% tail in at
least 3 of the 4 spans, the hypothesis is rejected. In-sample-only wins are
not evidence. The hypothesis names a specific target metric — the 10y FULL
span max drawdown must also improve vs the baseline, otherwise the overlay
failed at its stated job even if some OOS spans pass. Additionally, an OOS
"win" with near-zero exposure on the tail does not count (flat-position wins
are vacuous — see REPORT.md pitfalls).

Design notes:
- Base leg: identical vol-target sizing to experiment.pos_vol_target
  (window=20, target_vol=0.04), recomputed inline for self-containment.
- Overlay leg: running ATH over the FULL causal history, ath[i] =
  max(closes[0..i]); dd[i] = 1 - closes[i]/ath[i]; scale = max(0, 1 - dd).
  Linear in drawdown depth: at 50% below ATH hold half size, at 84% (the
  2018-class BTC bear) hold ~16%.
- Final weight = vt_weight * dd_scale, product of two [0,1] series, so
  weights stay in [0,1] (no leverage). Both legs are causal (closes[0..i]).
- Long-only, no state, no hysteresis. Days before the vol window (i < 20)
  are 0.0, matching the baseline.
"""
from __future__ import annotations

NAME = "drawdown_scaled_sizing"
FAMILY = "drawdown_scaled_sizing"
HYPOTHESIS = (__doc__ or "").splitlines()[0]
PARAMS = {"vol_window": 20, "target_vol": 0.04}


def build(closes: list[float], a: int) -> list[float]:
    """Position series over the FULL history; causal; long-only."""
    n = len(closes)
    vw = int(PARAMS["vol_window"])
    tv = PARAMS["target_vol"]

    out = [0.0] * n
    ath = 0.0
    for i in range(n):
        c = closes[i]
        if c > ath:
            ath = c
        if i < vw:
            continue  # vol leg not defined yet (matches baseline)
        # vol-target leg (identical to pos_vol_target)
        rets = [closes[j] / closes[j - 1] - 1.0 for j in range(i - vw + 1, i + 1)]
        mean = sum(rets) / vw
        var = sum((r - mean) ** 2 for r in rets) / vw
        rv = var ** 0.5
        vt = min(1.0, tv / rv) if rv > 1e-12 else 1.0
        # drawdown-scaled overlay: linear de-risking from the running ATH
        dd = 1.0 - (c / ath if ath > 0 else 1.0)
        scale = max(0.0, 1.0 - dd)
        out[i] = vt * scale
    return out