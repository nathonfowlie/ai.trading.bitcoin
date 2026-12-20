"""Combo: sma100 entry gate x drawdown-scaled sizing (cycle-2 item 5).

Hypothesis (pre-specified in results/search_space.json -> cycle2.items
[combo_filter_x_ddscaling] BEFORE any run): combining sma100_filter's
entry gate with drawdown_scaled_sizing's sizing (orthogonal: entry
filter x position size) preserves the strict-tail RA while reducing
maxDD. Rationale: the two KEEP customs from cycle 1 act on different
knobs — sma100_filter decides WHETHER to be exposed (binary trend
gate), drawdown_scaled_sizing decides HOW MUCH to hold when exposed
(vol-target x distance-from-ATH scaling). Gating a DD-scaled size should
therefore cut the deep-drawdown legs of the trend strategy (size shrinks
as the portfolio falls from ATH) without touching the entry/exit logic
that earned the strict-tail RA in the first place.

Falsifier (pre-specified, quoted from the ledger): REJECT if combo
strict-tail RA < 0.8 * 50.4 (= 40.3) or combo maxDD does not improve
vs sma100_filter alone. KEEP per custom protocol (OOS RA wins >= 3/4
tails) proceeds to a cycle-2 walk-forward comparison.

Interpretation fixed BEFORE running (recorded here so the rule cannot
be re-picked after the fact):
- "strict-tail RA" = RA on the untouched 30% tail of the 10y span
  (70/30 split, sweep convention), the program's only strict alpha test.
- "maxDD does not improve vs sma100_filter alone" = the 10y FULL-span
  max drawdown, per program convention for DD targets (custom #3's
  falsifier named the 10y full span). All-span maxDD is reported too;
  if the full-span and tail maxDD comparisons disagree, both are
  reported and neither is silently discarded.
- The OOS 3/4-tails rule compares against sma100_filter (the component
  being improved), the same convention as custom #2/#3 (compare against
  the leg being augmented).

Design notes:
- Gate leg: identical to sma100_filter (_pos_sma_filter, window 100) —
  long-eligible when close > trailing 100-day SMA (window INCLUDES day
  i); flat otherwise. Binds from day 99.
- Sizing leg: identical to drawdown_scaled_sizing — vt = min(1,
  4% / realized 20d vol) x dd_scale = max(0, 1 - dd), dd = 1 -
  close/running-ATH over the full causal history. Both legs causal.
- Combo weight = gate * vt * dd_scale: the DD-scaled vol-target size is
  held ONLY while the trend gate is open. Product of [0,1] legs, so
  weights stay in [0,1] (no leverage). Long-only, no state, no
  hysteresis, no lookahead (day i uses closes[0..i] only).
"""
from __future__ import annotations

NAME = "combo_filter_x_ddscaling"
FAMILY = "combo_filter_x_ddscaling"
HYPOTHESIS = (__doc__ or "").splitlines()[0]
PARAMS = {"sma_window": 100, "vol_window": 20, "target_vol": 0.04}


def build(closes: list[float], a: int) -> list[float]:
    """Position series over the FULL history; causal; long-only."""
    n = len(closes)
    sw = int(PARAMS["sma_window"])
    vw = int(PARAMS["vol_window"])
    tv = PARAMS["target_vol"]

    out = [0.0] * n
    ath = 0.0
    for i in range(n):
        c = closes[i]
        if c > ath:
            ath = c
        # gate leg (sma100_filter): close above trailing sw-day SMA, incl. day i
        if i < sw - 1:
            continue
        s = sum(closes[i - sw + 1 : i + 1]) / sw
        if c <= s:
            continue
        # sizing leg (drawdown_scaled_sizing): vt * dd_scale
        if i < vw:
            continue  # vol leg not defined yet (matches drawdown_scaled_sizing)
        rets = [closes[j] / closes[j - 1] - 1.0 for j in range(i - vw + 1, i + 1)]
        mean = sum(rets) / vw
        var = sum((r - mean) ** 2 for r in rets) / vw
        rv = var ** 0.5
        vt = min(1.0, tv / rv) if rv > 1e-12 else 1.0
        dd = 1.0 - (c / ath if ath > 0 else 1.0)
        scale = max(0.0, 1.0 - dd)
        out[i] = vt * scale
    return out