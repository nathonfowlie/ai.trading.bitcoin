"""Expanded full-period evaluation — old + new canonical strategy families.

Evaluates every strategy (the original 7 families plus 4 newly added ones) over
three spans — the FULL 10 years of daily BTC-AUD, the last 365 days, and the
walk-forward span (2017-12-20 .. 2026-11-02) — with the same all-in sizing,
0.5%/side fee model and close-fills as experiment.py. The walk-forward span is
held CONTINUOUSLY (no switching) so it can be compared against the walk-forward
*selection* result on identical dates.

New families added here (textbook parameters, fixed before running):
  * bollinger_rev_20_2   Bollinger-band mean reversion (20d, 2 sigma)
  * macd_cross_12_26_9   MACD signal-line crossover
  * golden_cross_50_200  SMA 50/200 golden/death cross (long-term regime)
  * const_mix_50         constant-mix 50% portfolio, daily-rebalanced
  * vol_target_20        volatility-managed sizing (min(1, 4%/realized vol))
  * supertrend_10_3      SuperTrend ATR channel trailing trend (close-based)
  * kama_filter_10       Kaufman Adaptive MA filter (long while close > KAMA)

Answers the question: do the newly added families change the picture?
"""
from __future__ import annotations

import json
from pathlib import Path

from experiment import (
    START,
    max_drawdown,
    pos_bollinger_rev,
    pos_buy_hold,
    pos_const_mix,
    pos_donchian,
    pos_kama_filter,
    pos_macd_cross,
    pos_rsi_meanrev,
    pos_sma_cross,
    pos_sma_filter,
    pos_supertrend,
    pos_trailing_stop,
    pos_tsmom,
    pos_vol_target,
    simulate,
)

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "btc-aud-daily-10y.json"
OUT = HERE / "expanded-eval" / "results.json"


def build_series(closes, n, start_idx):
    """Position series for every candidate. Only the trailing stop depends on
    the window start (its peak is tracked from there); the rest are full-history
    causal series. `start_idx` is where the evaluation window begins."""
    return {
        "buy_hold": pos_buy_hold(n),
        "sma200_filter": pos_sma_filter(closes, 200),
        "tsmom_252": pos_tsmom(closes, 252),
        "donchian_55_20": pos_donchian(closes, 55, 20),
        "sma_cross_10_30": pos_sma_cross(closes, 10, 30),
        "golden_cross_50_200": pos_sma_cross(closes, 50, 200),
        "rsi_meanrev_14": pos_rsi_meanrev(closes, 14, 30.0, 50.0),
        "bollinger_rev_20_2": pos_bollinger_rev(closes, 20, 2.0),
        "macd_cross_12_26_9": pos_macd_cross(closes, 12, 26, 9),
        "trailing_stop_20": pos_trailing_stop(closes, start_idx),
        "const_mix_50": pos_const_mix(n, 0.5),
        "vol_target_20": pos_vol_target(closes, 20, 0.04),
        "supertrend_10_3": pos_supertrend(closes, 10, 3.0),
        "kama_filter_10": pos_kama_filter(closes, 10),
    }


def evaluate(series, closes, start_idx, end_idx=None):
    r = simulate(series, closes, start_idx)
    curve = r["curve"]
    if end_idx is not None:  # trim to a bounded span (e.g. the walk-forward span)
        curve = curve[: end_idx - start_idx]
    final = curve[-1]
    pos_slice = series[start_idx:] if end_idx is None else series[start_idx:end_idx]
    exposure = 100.0 * sum(pos_slice) / len(pos_slice)
    return {
        "final_aud": round(final, 2),
        "return_pct": round((final / START - 1) * 100, 2),
        "max_dd_pct": round(max_drawdown(curve), 2),
        "exposure_pct": round(exposure, 1),
        "trades": r["trades"],
        "fees_aud": round(r["fees"], 2),
    }


# The walk-forward's forced span (365d of training before the first rebalance):
# 2017-12-20 .. 2026-11-02. Running the strategies held CONTINUOUSLY over this
# exact span reconciles the walk-forward result (about switching/selection) with
# the full-period trend-follower numbers.
WF_START, WF_END = 365, 3605


def main():
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    days, closes = doc["days"], doc["closes"]
    n = len(closes)
    yr_start = n - 365

    full = build_series(closes, n, 0)
    year = build_series(closes, n, yr_start)
    wf = build_series(closes, n, WF_START)

    results = {
        "span": {"full": [days[0], days[-1]],
                 "last_365d": [days[yr_start], days[-1]],
                 "walkforward": [days[WF_START], days[WF_END - 1]]},
        "full_10y": {name: evaluate(s, closes, 0) for name, s in full.items()},
        "last_365d": {name: evaluate(s, closes, yr_start) for name, s in year.items()},
        "walkforward_span": {name: evaluate(s, closes, WF_START, WF_END)
                             for name, s in wf.items()},
    }

    tables = [("FULL 10Y", "full", results["full_10y"]),
              ("LAST 365D", "last_365d", results["last_365d"]),
              ("WALK-FORWARD SPAN", "walkforward", results["walkforward_span"])]

    print(f"data: {days[0]} .. {days[-1]} ({n} days)\n")
    hdr = (f"{'strategy':<22} {'final AUD':>12} {'return':>9} {'maxDD':>8} "
           f"{'exposure':>9} {'trades':>7} {'fees':>9}")
    for label, key, res in tables:
        print(f"=== {label} ({results['span'][key][0]} .. {results['span'][key][1]}) ===")
        print(hdr)
        print("-" * len(hdr))
        for name, r in sorted(res.items(), key=lambda kv: -kv[1]["final_aud"]):
            print(f"{name:<22} {r['final_aud']:>12,.2f} {r['return_pct']:>8.2f}% "
                  f"{r['max_dd_pct']:>7.2f}% {r['exposure_pct']:>8.1f}% "
                  f"{r['trades']:>7} {r['fees_aud']:>9,.2f}")
        print()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
