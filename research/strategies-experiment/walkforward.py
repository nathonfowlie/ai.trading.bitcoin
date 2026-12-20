"""Walk-forward strategy-selection test over 10 years of daily BTC-AUD.

PROTOCOL (fixed before running; no parameter tuning anywhere):

  * Candidates: the same pre-specified families as the one-year experiment —
    buy & hold, SMA200 filter, TSMOM 252d, Donchian 55/20, SMA cross 10/30,
    RSI(14) mean-revert, 20% trailing stop. (DCA is a savings schedule, not a
    selectable signal, so it appears only as a benchmark.)
  * Training window: the 365 days immediately before each rebalance.
  * Out-of-sample window: the next 90 days (quarterly rebalancing).
  * At each rebalance, score every candidate on its training-window return
    (fresh 10k, same fee model), pick the winner, and hold it for the next
    90 days. Tie-breaks: higher training return, then lower training max
    drawdown, then alphabetical.
  * Two selection rules, run separately:
      - naive:  pick the highest training return
      - riskadj: pick the highest training return minus 0.5 * |training maxDD|
  * A single continuous 10k portfolio is spliced across windows: switching
    strategies at a boundary rebalances to the new strategy's target at that
    day's close and pays the fee.
  * Benchmarks over the identical span: buy & hold, cash, fixed DCA
    (13 AUD/day — the bot's actual config; cash runs out ~2019 and it holds),
    oracle (best candidate per window with hindsight = upper bound of
    selection skill), static-best (the candidate the naive rule picked most
    often, held throughout).
  * The trailing stop is the one stateful-since-entry strategy: its position
    series is computed with entry at the walk-forward span start (peak tracked
    from there), so it is well defined on the full series.

All signals are causal (past prices only); selection at a rebalance uses only
data before that rebalance. Fees 0.5%/side, fills at the day's close,
long-only — identical model to experiment.py.
"""
from __future__ import annotations

import json
from pathlib import Path

from experiment import (
    FEE,
    START,
    max_drawdown,
    pos_buy_hold,
    pos_donchian,
    pos_rsi_meanrev,
    pos_sma_cross,
    pos_sma_filter,
    pos_tsmom,
    simulate,
    simulate_dca,
)

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "btc-aud-daily-10y.json"
OUT = HERE / "walkforward" / "results.json"

TRAIN = 365       # training window (days)
STEP = 90         # out-of-sample window / rebalance step (days)
FIRST = 365       # first rebalance index: a full year of training data exists


def pos_trailing_full(closes: list[float], start_idx: int, stop: float = 0.20):
    """Trailing stop with entry at `start_idx`, peak tracked from there.

    Once the stop trips the strategy stays flat for the rest of the series.
    """
    out = [0.0] * len(closes)
    position, peak = 1.0, closes[start_idx]
    for i in range(start_idx, len(closes)):
        peak = max(peak, closes[i])
        if position == 1.0 and closes[i] <= peak * (1 - stop):
            position = 0.0
        out[i] = position
    return out


def simulate_window(positions: list[float], closes: list[float], a: int, b: int):
    """Simulate `positions` over the bounded window [a, b) with fresh 10k.

    Returns (final_equity, max_drawdown_pct). Same fee/execution model as
    experiment.simulate, but bounded so training windows can be scored
    without touching data after the window.
    """
    cash, shares = START, 0.0
    curve = []
    for i in range(a, b):
        price = closes[i]
        equity = cash + shares * price
        target = positions[i]
        target_shares = (target * equity) / price
        delta_value = (target_shares - shares) * price
        if delta_value > 1e-9:
            cost = delta_value * (1 + FEE)
            if cost > cash:
                cost = cash
                delta_value = cost / (1 + FEE)
                target_shares = shares + delta_value / price
            shares = target_shares
            cash -= cost
        elif delta_value < -1e-9:
            proceeds = -delta_value * (1 - FEE)
            shares = target_shares
            cash += proceeds
        curve.append(cash + shares * price)
    final = cash + shares * closes[b - 1]
    return final, max_drawdown(curve)


def run_variant(name: str, selected: list[str], windows: list[dict],
                closes: list[float], span: tuple[int, int]) -> dict:
    """Splice the per-window selections into one position series and simulate."""
    positions = [0.0] * len(closes)
    for w, strat in zip(windows, selected):
        a, b = w["start"], w["end"]
        series = CANDIDATE_SERIES[strat]
        positions[a:b] = series[a:b]
    # hold the final target after the span ends so simulate() makes no
    # spurious closing trades past span[1] (fees/trades then reflect the span)
    if span[1] < len(closes):
        positions[span[1]:] = [positions[span[1] - 1]] * (len(closes) - span[1])
    r = simulate(positions, closes, span[0])
    # simulate() runs to the end of data; trim the curve to the span
    curve = r["curve"][: span[1] - span[0]]
    ret = (curve[-1] / START - 1) * 100
    return {
        "variant": name,
        "final_aud": round(curve[-1], 2),
        "return_pct": round(ret, 2),
        "max_drawdown_pct": round(max_drawdown(curve), 2),
        "trades": r["trades"],
        "fees_aud": round(r["fees"], 2),
        "switches": sum(1 for i in range(1, len(selected)) if selected[i] != selected[i - 1]),
        "selection_counts": {s: selected.count(s) for s in sorted(set(selected))},
        "selection_sequence": selected,
    }


def main():
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    days, closes = doc["days"], doc["closes"]
    n = len(closes)

    # ---- candidate position series (causal, full-history) -----------------
    global CANDIDATE_SERIES
    CANDIDATE_SERIES = {
        "buy_hold": pos_buy_hold(n),
        "sma200_filter": pos_sma_filter(closes, 200),
        "tsmom_252": pos_tsmom(closes, 252),
        "donchian_55_20": pos_donchian(closes, 55, 20),
        "sma_cross_10_30": pos_sma_cross(closes, 10, 30),
        "rsi_meanrev_14": pos_rsi_meanrev(closes, 14, 30.0, 50.0),
        "trailing_stop_20": pos_trailing_full(closes, FIRST),
    }
    candidates = list(CANDIDATE_SERIES)

    # ---- windows -----------------------------------------------------------
    windows = []
    t = FIRST
    while t + STEP <= n:
        windows.append({"start": t, "end": t + STEP, "train_start": t - TRAIN})
        t += STEP
    span = (windows[0]["start"], windows[-1]["end"])
    print(f"data: {days[0]} .. {days[-1]} ({n} days)")
    print(f"walk-forward span: {days[span[0]]} .. {days[span[1] - 1]} "
          f"({len(windows)} windows of {STEP}d, training on the prior {TRAIN}d)\n")

    # ---- score every candidate on every training window -------------------
    per_window = []
    for w in windows:
        a, b, ta = w["start"], w["end"], w["train_start"]
        train_scores = {}
        for c in candidates:
            final, mdd = simulate_window(CANDIDATE_SERIES[c], closes, ta, a)
            train_scores[c] = {"return_pct": round((final / START - 1) * 100, 2),
                               "max_dd_pct": round(mdd, 2)}
        oos_scores = {}
        for c in candidates:
            final, _ = simulate_window(CANDIDATE_SERIES[c], closes, a, b)
            oos_scores[c] = round((final / START - 1) * 100, 2)
        per_window.append({
            "start": days[a], "end": days[b - 1],
            "train": train_scores, "oos": oos_scores,
        })

    def pick(w_scores, rule):
        if rule == "naive":
            # tie-breaks: higher training return, then lower training maxDD, then name
            order = sorted(candidates, key=lambda c: (-w_scores[c]["return_pct"],
                                                      w_scores[c]["max_dd_pct"], c))
            return order[0]
        # riskadj: return - 0.5*|dd|
        score = {c: w_scores[c]["return_pct"] - 0.5 * abs(w_scores[c]["max_dd_pct"])
                 for c in candidates}
        return min(candidates, key=lambda c: (-score[c], c))

    sel_naive = [pick(w["train"], "naive") for w in per_window]
    sel_risk = [pick(w["train"], "riskadj") for w in per_window]
    sel_oracle = [max(candidates, key=lambda c: (w["oos"][c], c)) for w in per_window]
    static_best = max(set(sel_naive), key=sel_naive.count)

    # ---- variants + benchmarks over the identical span --------------------
    results = {
        "wf_naive": run_variant("walk-forward (naive: best training return)",
                                sel_naive, windows, closes, span),
        "wf_riskadj": run_variant("walk-forward (risk-adjusted: return - 0.5*|DD|)",
                                  sel_risk, windows, closes, span),
    }

    # benchmarks
    bh = simulate(CANDIDATE_SERIES["buy_hold"], closes, span[0])
    bh_curve = bh["curve"][: span[1] - span[0]]
    results["benchmark_buy_hold"] = {
        "final_aud": round(bh_curve[-1], 2),
        "return_pct": round((bh_curve[-1] / START - 1) * 100, 2),
        "max_drawdown_pct": round(max_drawdown(bh_curve), 2),
    }
    results["benchmark_cash"] = {"final_aud": START, "return_pct": 0.0, "max_drawdown_pct": 0.0}

    dca = simulate_dca(closes, span[0], 13.0)
    dca_curve = dca["curve"][: span[1] - span[0]]
    results["benchmark_dca_13_day"] = {
        "final_aud": round(dca_curve[-1], 2),
        "return_pct": round((dca_curve[-1] / START - 1) * 100, 2),
        "max_drawdown_pct": round(max_drawdown(dca_curve), 2),
        "note": "13 AUD/day until cash runs out (~2019), then holds",
    }

    results["benchmark_oracle"] = run_variant(
        "oracle (best candidate per window, hindsight)",
        sel_oracle, windows, closes, span)
    results["benchmark_static_best"] = run_variant(
        f"static best (always {static_best})",
        [static_best] * len(windows), windows, closes, span)

    # ---- print -------------------------------------------------------------
    hdr = (f"{'run':<46} {'final AUD':>10} {'return':>8} {'maxDD':>8} {'switches':>8}")
    print(hdr)
    print("-" * len(hdr))
    for key in ("wf_naive", "wf_riskadj", "benchmark_oracle", "benchmark_static_best",
                "benchmark_buy_hold", "benchmark_dca_13_day", "benchmark_cash"):
        r = results[key]
        sw = r.get("switches", "-")
        print(f"{r.get('variant', key):<46} {r['final_aud']:>10.2f} "
              f"{r['return_pct']:>7.2f}% {r['max_drawdown_pct']:>7.2f}% {str(sw):>8}")

    print("\nnaive selections per window:")
    for w, s in zip(per_window, sel_naive):
        print(f"  {w['start']} .. {w['end']}: {s:<18} train {w['train'][s]['return_pct']:>7.2f}%  "
              f"oos {w['oos'][s]:>7.2f}%")

    out = {
        "data_source": doc["source"],
        "fetched_at": doc["fetched_at"],
        "protocol": {
            "training_window_days": TRAIN,
            "oos_window_days": STEP,
            "windows": len(windows),
            "span": [days[span[0]], days[span[1] - 1]],
            "fee_per_side": FEE,
            "start_aud": START,
            "candidates": candidates,
            "notes": [
                "Selection at each rebalance uses only the prior 365 days.",
                "DCA excluded from selection (savings schedule, not a signal); benchmark only.",
                "Trailing stop enters at the span start; peak tracked from there.",
                "Strategy switches at window boundaries rebalance at the close and pay the fee.",
                "Oracle = upper bound of selection skill (uses hindsight); not achievable live.",
            ],
        },
        "results": results,
        "per_window": per_window,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
