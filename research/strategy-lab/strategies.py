"""Strategy registry — canonical families, the sub-strategy grid, DCA weights,
and auto-discovery of agent-invented strategies from `custom/`.

DISCIPLINE
----------
Every entry here is PRE-SPECIFIED: the full grid was fixed in this file
before any campaign ran. The grid is a search space, not a tuning exercise —
but scoring dozens of variants across four spans IS a multiple-comparisons
problem, which is why campaign.py carries an out-of-sample (--validate)
guard and the REPORT must always read results with their selection caveat.

Signal strategies are `build(closes, a) -> position series` over the FULL
history (causal, warm-up included); the engine only trades [a, b). `a` is
passed because a few strategies (trailing stops) are stateful from the
window start.

Custom (invented) strategies live in `custom/<name>.py` and must expose:
    build(closes, a) -> list[float]   # position series, 0.0..1.0 per day
optionally:
    NAME = "..."                      # display name (default: filename)
    HYPOTHESIS = "..."                # or just use the module docstring
    PARAMS = {...}                    # recorded with the result
The campaign discovers them automatically; no registration needed.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parent / "strategies-experiment"
CUSTOM_DIR = HERE / "custom"

if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from experiment import (  # noqa: E402
    pos_bollinger_rev,
    pos_buy_hold,
    pos_const_mix,
    pos_donchian,
    pos_kama_filter,
    pos_macd_cross,
    pos_rsi_meanrev,
    pos_sma_cross,
    pos_supertrend,
    pos_trailing_stop,
    pos_tsmom,
    pos_vol_target,
    sma,
)
from dca_variants import (  # noqa: E402
    running_ath,
    w_dip_dd,
    w_dip_sma,
    w_fixed,
    w_lump,
    w_trend,
    w_value,
)

# --------------------------------------------------------------------------
# canonical families (textbook parameters — the reviewed set from
# experiment.py / expanded_eval.py). build(closes, a) -> position series.
# --------------------------------------------------------------------------
CANONICAL: dict[str, dict] = {
    "buy_hold":            {"family": "benchmark", "build": lambda c, a: pos_buy_hold(len(c))},
    "sma200_filter":       {"family": "trend_filter", "build": lambda c, a: _pos_sma_filter(c, 200)},
    "tsmom_252":           {"family": "time_series_momentum", "build": lambda c, a: pos_tsmom(c, 252)},
    "donchian_55_20":      {"family": "donchian_breakout", "build": lambda c, a: pos_donchian(c, 55, 20)},
    "sma_cross_10_30":     {"family": "sma_crossover", "build": lambda c, a: pos_sma_cross(c, 10, 30)},
    "golden_cross_50_200": {"family": "sma_crossover", "build": lambda c, a: pos_sma_cross(c, 50, 200)},
    "rsi_meanrev_14":      {"family": "rsi_meanrev", "build": lambda c, a: pos_rsi_meanrev(c, 14, 30.0, 50.0)},
    "bollinger_rev_20_2":  {"family": "bollinger_reversion", "build": lambda c, a: pos_bollinger_rev(c, 20, 2.0)},
    "macd_cross_12_26_9":  {"family": "macd_crossover", "build": lambda c, a: pos_macd_cross(c, 12, 26, 9)},
    "trailing_stop_20":    {"family": "trailing_stop", "build": lambda c, a: pos_trailing_stop(c, a, 0.20)},
    "const_mix_50":        {"family": "constant_mix", "build": lambda c, a: pos_const_mix(len(c), 0.5)},
    "vol_target_20":       {"family": "volatility_target", "build": lambda c, a: pos_vol_target(c, 20, 0.04)},
    "supertrend_10_3":     {"family": "supertrend", "build": lambda c, a: pos_supertrend(c, 10, 3.0)},
    "kama_filter_10":      {"family": "kama_filter", "build": lambda c, a: pos_kama_filter(c, 10)},
}


def _pos_sma_filter(closes, window):
    s = sma(closes, window)
    return [1.0 if (sv is not None and c > sv) else 0.0 for c, sv in zip(closes, s)]


# --------------------------------------------------------------------------
# sub-strategy grid — pre-specified parameter variants of each family.
# Chosen as reasonable neighbours of the canonical setting (faster/slower,
# looser/tighter) BEFORE running; not tuned on outcomes.
# --------------------------------------------------------------------------
GRID: dict[str, dict] = {
    # Donchian breakout: faster and slower channel pairs
    "donchian_20_10":   {"family": "donchian_breakout", "build": lambda c, a: pos_donchian(c, 20, 10)},
    "donchian_100_50":  {"family": "donchian_breakout", "build": lambda c, a: pos_donchian(c, 100, 50)},
    # SMA crossovers: fast pair and medium pair
    "sma_cross_5_20":   {"family": "sma_crossover", "build": lambda c, a: pos_sma_cross(c, 5, 20)},
    "sma_cross_20_60":  {"family": "sma_crossover", "build": lambda c, a: pos_sma_cross(c, 20, 60)},
    # Trend filters / momentum at other horizons
    "sma100_filter":    {"family": "trend_filter", "build": lambda c, a: _pos_sma_filter(c, 100)},
    "tsmom_126":        {"family": "time_series_momentum", "build": lambda c, a: pos_tsmom(c, 126)},
    # RSI mean reversion: faster oscillator
    "rsi_meanrev_7":    {"family": "rsi_meanrev", "build": lambda c, a: pos_rsi_meanrev(c, 7, 30.0, 50.0)},
    # Bollinger reversion: wider band and shorter window
    "bollinger_rev_20_25": {"family": "bollinger_reversion", "build": lambda c, a: pos_bollinger_rev(c, 20, 2.5)},
    "bollinger_rev_10_2":  {"family": "bollinger_reversion", "build": lambda c, a: pos_bollinger_rev(c, 10, 2.0)},
    # SuperTrend: tighter multiplier, longer period
    "supertrend_10_2":  {"family": "supertrend", "build": lambda c, a: pos_supertrend(c, 10, 2.0)},
    "supertrend_20_3":  {"family": "supertrend", "build": lambda c, a: pos_supertrend(c, 20, 3.0)},
    # Volatility target at 2% and 6% daily (canonical 4%)
    "vol_target_20_2pct": {"family": "volatility_target", "build": lambda c, a: pos_vol_target(c, 20, 0.02)},
    "vol_target_20_6pct": {"family": "volatility_target", "build": lambda c, a: pos_vol_target(c, 20, 0.06)},
    # Trailing stops at 10% and 30% (canonical 20%)
    "trailing_stop_10": {"family": "trailing_stop", "build": lambda c, a: pos_trailing_stop(c, a, 0.10)},
    "trailing_stop_30": {"family": "trailing_stop", "build": lambda c, a: pos_trailing_stop(c, a, 0.30)},
    # Constant-mix at 25% and 75% BTC (canonical 50%)
    "const_mix_25":     {"family": "constant_mix", "build": lambda c, a: pos_const_mix(len(c), 0.25)},
    "const_mix_75":     {"family": "constant_mix", "build": lambda c, a: pos_const_mix(len(c), 0.75)},
    # KAMA filter at 20 days (canonical 10)
    "kama_filter_20":   {"family": "kama_filter", "build": lambda c, a: pos_kama_filter(c, 20)},
}

# Stop-loss overlay grid applied to canonical signal families (campaign.py
# --stops). All five trip levels: fixed stops from entry, trailing from peak.
STOP_GRID = {
    "fixed10": {"fixed_stop": 0.10},
    "fixed15": {"fixed_stop": 0.15},
    "fixed20": {"fixed_stop": 0.20},
    "trail15": {"trail_stop": 0.15},
    "trail20": {"trail_stop": 0.20},
    "trail25": {"trail_stop": 0.25},
}

# Families that get stop overlays (buy & hold is itself the no-stop baseline;
# const_mix / vol_target are sizing policies, not entry/exit signals — stops
# on them are still computed but flagged; keep them out to stay focused).
STOP_EXCLUDED_FAMILIES = {"benchmark", "constant_mix", "volatility_target"}


# --------------------------------------------------------------------------
# DCA weight variants — "how often / how much to buy" as a design space.
# Each returns a daily weight vector over [a, b); the engine deploys exactly
# the 10,000 AUD budget proportional to the weights (dca_variants framework).
# --------------------------------------------------------------------------
def dca_weights(name: str, closes: list[float], a: int, b: int,
                sma200: list | None = None, ath: list | None = None) -> list[float]:
    if sma200 is None:
        sma200 = sma(closes, 200)
    if ath is None:
        ath = running_ath(closes)
    n = b - a
    if name == "dca_fixed_daily":
        return w_fixed(closes, a, b)
    if name == "dca_lump_sum":
        return w_lump(closes, a, b)
    if name == "dca_value_avg":
        return w_value(closes, a, b)
    if name == "dca_dip_sma200":
        return w_dip_sma(closes, sma200, a, b)
    if name == "dca_dip_drawdown":
        return w_dip_dd(closes, ath, a, b)
    if name == "dca_trend_filter":
        return w_trend(closes, sma200, a, b)
    if name == "dca_weekly_fixed":
        return [1.0 if k % 7 == 0 else 0.0 for k in range(n)]
    if name == "dca_monthly_fixed":
        return [1.0 if k % 30 == 0 else 0.0 for k in range(n)]
    raise KeyError(name)


DCA_NAMES = [
    "dca_fixed_daily", "dca_lump_sum", "dca_value_avg", "dca_dip_sma200",
    "dca_dip_drawdown", "dca_trend_filter", "dca_weekly_fixed", "dca_monthly_fixed",
]


# --------------------------------------------------------------------------
# custom (agent-invented) strategy discovery
# --------------------------------------------------------------------------
def load_custom() -> dict[str, dict]:
    """Discover custom/<name>.py modules exposing build(closes, a).

    Files starting with '_' are skipped (templates/notes). Import failures
    are collected and reported, never silently swallowed.
    """
    out: dict[str, dict] = {}
    errors: list[str] = []
    if not CUSTOM_DIR.is_dir():
        return out
    for path in sorted(CUSTOM_DIR.glob("*.py")):
        if path.name.startswith("_"):
            continue
        name = path.stem
        try:
            spec = importlib.util.spec_from_file_location(f"lab_custom_{name}", path)
            if spec is None or spec.loader is None:
                raise ImportError("could not build module spec")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if not hasattr(mod, "build"):
                raise AttributeError("custom strategy module must define build(closes, a)")
            out[name] = {
                "family": getattr(mod, "FAMILY", "custom"),
                "build": mod.build,
                "origin": "custom",
                "hypothesis": (getattr(mod, "HYPOTHESIS", None) or (mod.__doc__ or "").strip()).split("\n")[0],
                "params": getattr(mod, "PARAMS", {}),
            }
        except Exception as exc:  # noqa: BLE001 — report, don't crash the campaign
            errors.append(f"{path.name}: {exc}")
    if errors:
        out["__errors__"] = {"family": "_errors", "build": None, "origin": "custom",
                             "hypothesis": "; ".join(errors), "params": {}}
    return out


def all_signal_strategies(include_custom: bool = True) -> dict[str, dict]:
    """Canonical + grid (+ custom) signal strategies, tagged with origin."""
    reg = {}
    for name, spec in CANONICAL.items():
        reg[name] = {**spec, "origin": "canonical"}
    for name, spec in GRID.items():
        reg[name] = {**spec, "origin": "grid"}
    if include_custom:
        for name, spec in load_custom().items():
            reg[name] = spec
    return reg