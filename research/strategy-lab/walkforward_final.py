"""FINAL walk-forward identification harness (strategy-lab).

Runs the FROZEN walk-forward protocol of
`research/strategies-experiment/walkforward.py` — train 365d -> trade next
90d, quarterly rebalance, fresh 10,000 AUD, 0.5%/side fee, close fills,
long-only — over the TOP 3 candidates of the pre-specified FINAL pool
(`results/search_space.json` -> `phases.final_identification.candidate_pool_prespecification`,
committed 2026-12-20 19:23 +11:00, BEFORE this run):

    sma100_filter   strict 10y-tail OOS RA 50.4  (pool rank 1)
    macd_17_21_12   strict 10y-tail OOS RA 42.0  (pool rank 2)
    st_20_4.0       strict 10y-tail OOS RA 31.1  (pool rank 3)

The discretionary swap option (st_20_4.0 -> momentum_trend_hybrid, 4th by
0.2 RA = noise) is NOT exercised: the mechanical RA ranking stands and
exercising discretion would defeat the purpose of pre-specification.

PROTOCOL (frozen — identical to walkforward.py; no parameter tuning anywhere):
  * training window: the 365 days immediately before each rebalance;
  * OOS window: the next 90 days (quarterly rebalancing);
  * at each rebalance, score every candidate on its training-window return
    (fresh 10k, same fee model), pick the winner, hold it for 90 days;
  * tie-breaks: higher training return, then lower training max drawdown,
    then alphabetical;
  * two selection rules, run separately:
      - naive:   pick the highest training return
      - riskadj: pick the highest training return - 0.5*|training maxDD|
  * one continuous 10k portfolio spliced across windows; switching at a
    boundary rebalances to the new strategy's target at that day's close
    and pays the fee;
  * benchmarks over the identical span: buy & hold, cash, oracle (best
    candidate per window with hindsight = upper bound of selection skill),
    static best (the candidate the naive rule picked most often, held
    throughout).

NOMINATION RULE (fixed BEFORE this run; recorded here and in the ledger):
  1. WF-CLEAR: the candidate must be the UNIQUE most-selected candidate
     under the riskadj rule across the quarterly windows — its edge must
     survive rolling quarterly risk-adjusted re-evaluation, not a single
     span (single-span results are not nominations).
  2. Among WF-clearing candidates, nominate the highest strict 10y-tail
     OOS RA (the program's only strict alpha test; the pre-specified
     ranking metric).
  3. Reported evidence (not extra gates): sweep-universe mean rank across
     the 4 spans (all 226 configs, rank by final AUD) and the per-window
     OOS return distribution.
  If no candidate is WF-CLEAR, the honest result is NO NOMINATION: report
  the negative result and the closest candidate with caveats.

Signals use the exact campaign/sweep builders (strategies.py /
experiment.py) — causal, full-history, warm-up included. Pure stdlib.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parent / "strategies-experiment"
SWEEP_DIR = HERE / "results" / "sweep"
OUT = HERE / "results" / "walkforward_final.json"

for p in (str(HERE), str(EXP_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import lab_engine as eng  # noqa: E402
import strategies as reg  # noqa: E402
from experiment import (  # noqa: E402
    FEE,
    START,
    max_drawdown,
    pos_buy_hold,
    pos_macd_cross,
    pos_supertrend,
)

TRAIN = 365       # training window (days) — frozen protocol constant
STEP = 90         # OOS window / rebalance step (days) — frozen constant
FIRST = 365       # first rebalance index — frozen protocol constant

# pre-specified pool top-3; builders identical to sweep.py/campaign usage
CANDIDATES: dict[str, object] = {
    "sma100_filter": reg.GRID["sma100_filter"]["build"],
    "macd_17_21_12": lambda c, a: pos_macd_cross(c, 17, 21, 12),
    "st_20_4.0": lambda c, a: pos_supertrend(c, 20, 4.0),
}


def main() -> None:
    days, closes, doc = eng.load_data()
    n = len(closes)
    names = list(CANDIDATES)

    # ---- candidate position series (causal, full history) ----------------
    series = {name: CANDIDATES[name](closes, 0) for name in names}
    bh_series = pos_buy_hold(n)

    # ---- grounding: strict 10y-tail stats (70/30 split, sweep convention)
    spans_idx = eng.span_indices(days)
    a10, b10 = spans_idx["10y"]
    split = a10 + int((b10 - a10) * 0.7)
    tail = {}
    for name in names:
        m = eng.evaluate(series[name], closes, split, b10)
        tail[name] = {
            "return_pct": m["return_pct"],
            "max_dd_pct": m["max_dd_pct"],
            "risk_adjusted": round(eng.risk_adjusted(m), 2),
            "exposure_pct": m["exposure_pct"],
            "trades": m["trades"],
            "final_aud": m["final_aud"],
        }
    bh_tail = eng.evaluate(bh_series, closes, split, b10)

    # ---- walk-forward windows (frozen protocol) ---------------------------
    windows = []
    t = FIRST
    while t + STEP <= n:
        windows.append({"start": t, "end": t + STEP, "train_start": t - TRAIN})
        t += STEP
    span = (windows[0]["start"], windows[-1]["end"])

    # ---- score every candidate on every training window -------------------
    per_window = []
    for w in windows:
        a, b, ta = w["start"], w["end"], w["train_start"]
        train_scores = {}
        for name in names:
            sim = eng.simulate_bounded(series[name], closes, ta, a)
            curve = sim["curve"]
            train_scores[name] = {
                "return_pct": round((sim["final"] / START - 1) * 100, 2),
                "max_dd_pct": round(max_drawdown(curve), 2),
            }
        oos_scores = {}
        for name in names:
            sim = eng.simulate_bounded(series[name], closes, a, b)
            oos_scores[name] = round((sim["final"] / START - 1) * 100, 2)
        bh_sim = eng.simulate_bounded(bh_series, closes, a, b)
        per_window.append({
            "start": days[a], "end": days[b - 1],
            "train": train_scores, "oos": oos_scores,
            "bh_oos": round((bh_sim["final"] / START - 1) * 100, 2),
        })

    # ---- selection rules ----------------------------------------------------
    def pick_naive(i: int) -> str:
        sc = per_window[i]["train"]
        order = sorted(names, key=lambda c: (-sc[c]["return_pct"], sc[c]["max_dd_pct"], c))
        return order[0]

    def pick_riskadj(i: int) -> str:
        sc = per_window[i]["train"]
        score = {c: sc[c]["return_pct"] - 0.5 * abs(sc[c]["max_dd_pct"]) for c in names}
        return min(names, key=lambda c: (-score[c], c))

    sel_naive = [pick_naive(i) for i in range(len(windows))]
    sel_risk = [pick_riskadj(i) for i in range(len(windows))]
    sel_oracle = [max(names, key=lambda c: (per_window[i]["oos"][c], c))
                  for i, w in enumerate(per_window)]
    static_best = max(set(sel_naive), key=sel_naive.count)

    # ---- splice + simulate one continuous portfolio -------------------------
    def run_spliced(selected: list[str]) -> dict:
        positions = [0.0] * n
        for w, strat in zip(windows, selected):
            positions[w["start"]:w["end"]] = series[strat][w["start"]:w["end"]]
        sim = eng.simulate_bounded(positions, closes, span[0], span[1])
        curve = sim["curve"]
        return {
            "final_aud": round(sim["final"], 2),
            "return_pct": round((sim["final"] / START - 1) * 100, 2),
            "max_dd_pct": round(max_drawdown(curve), 2),
            "trades": sim["trades"],
            "fees_aud": round(sim["fees"], 2),
            "switches": sum(1 for i in range(1, len(selected))
                            if selected[i] != selected[i - 1]),
            "selection_counts": {s: selected.count(s) for s in sorted(set(selected))},
            "selection_sequence": selected,
        }

    results = {
        "wf_naive": run_spliced(sel_naive),
        "wf_riskadj": run_spliced(sel_risk),
        "benchmark_oracle": run_spliced(sel_oracle),
        "benchmark_static_best": run_spliced([static_best] * len(windows)),
    }
    bh_sim = eng.simulate_bounded(bh_series, closes, span[0], span[1])
    results["benchmark_buy_hold"] = {
        "final_aud": round(bh_sim["final"], 2),
        "return_pct": round((bh_sim["final"] / START - 1) * 100, 2),
        "max_dd_pct": round(max_drawdown(bh_sim["curve"]), 2),
    }
    results["benchmark_cash"] = {"final_aud": START, "return_pct": 0.0,
                                 "max_dd_pct": 0.0}

    # ---- per-candidate: static WF-span performance + selection + OOS dist --
    per_candidate = {}
    for name in names:
        m = eng.evaluate(series[name], closes, span[0], span[1])
        oos_list = [w["oos"][name] for w in per_window]
        bh_list = [w["bh_oos"] for w in per_window]
        per_candidate[name] = {
            "static_wf_span": m,
            "selected_naive_windows": sel_naive.count(name),
            "selected_riskadj_windows": sel_risk.count(name),
            "oos_window_returns_pct": oos_list,
            "oos_positive_windows": sum(1 for r in oos_list if r > 0),
            "oos_beat_bh_windows": sum(1 for r, b in zip(oos_list, bh_list) if r > b),
            "oos_min_pct": min(oos_list),
            "oos_median_pct": round(sorted(oos_list)[len(oos_list) // 2], 2),
            "oos_max_pct": max(oos_list),
        }

    # ---- sweep-universe consistency (rank by final AUD across all configs) -
    all_rows = []
    for fam_file in sorted(SWEEP_DIR.glob("*.json")):
        if fam_file.name == "validation.json":
            continue
        for row in json.loads(fam_file.read_text(encoding="utf-8"))["configs"]:
            all_rows.append(row)
    consistency = {}
    for name in names:
        ranks = {}
        for span_name in ("10y", "5y", "3y", "1y"):
            ordered = sorted(all_rows, key=lambda r: (-r["spans"][span_name]["final_aud"],
                                                      r["label"]))
            rank = next(i + 1 for i, r in enumerate(ordered) if r["label"] == name)
            ranks[span_name] = rank
        consistency[name] = {
            "per_span_rank": ranks,
            "mean_rank": round(sum(ranks.values()) / len(ranks), 2),
            "universe_size": len(all_rows),
        }

    out = {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_source": doc["source"],
        "fetched_at": doc["fetched_at"],
        "data_range": [days[0], days[-1]],
        "protocol": {
            "training_window_days": TRAIN,
            "oos_window_days": STEP,
            "windows": len(windows),
            "span": [days[span[0]], days[span[1] - 1]],
            "fee_per_side": FEE,
            "start_aud": START,
            "candidates": names,
            "prespecification": ("results/search_space.json -> "
                                 "phases.final_identification.candidate_pool_prespecification "
                                 "(committed 2026-12-20 19:23 +11:00, before this run); "
                                 "top 3 by strict 10y-tail OOS RA; discretionary swap "
                                 "option NOT exercised"),
            "nomination_rule": ("WF-CLEAR = unique most-selected under the riskadj rule "
                                "across quarterly windows; rank among WF-clearing "
                                "candidates by strict 10y-tail OOS RA; no WF-clearing "
                                "candidate => no nomination"),
            "notes": [
                "Selection at each rebalance uses only the prior 365 days.",
                "Strategy switches at window boundaries rebalance at the close and pay the fee.",
                "Oracle = upper bound of selection skill (uses hindsight); not achievable live.",
                "Frozen protocol constants identical to research/strategies-experiment/walkforward.py.",
            ],
        },
        "strict_10y_tail": {
            "split_index": split,
            "tail_window": [days[split], days[b10 - 1]],
            "buy_hold_return_pct": bh_tail["return_pct"],
            "buy_hold_max_dd_pct": bh_tail["max_dd_pct"],
            "candidates": tail,
        },
        "results": results,
        "static_best_naive": static_best,
        "per_candidate": per_candidate,
        "consistency_sweep_universe": consistency,
        "per_window": per_window,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

    # ---- console summary ----------------------------------------------------
    print(f"data: {days[0]} .. {days[-1]} ({n} days)")
    print(f"wf span: {days[span[0]]} .. {days[span[1] - 1]} "
          f"({len(windows)} windows x {STEP}d, train {TRAIN}d)\n")
    print("strict 10y tail (grounding vs prespec):")
    for name in names:
        t_ = tail[name]
        print(f"  {name:<16} ret {t_['return_pct']:>7.2f}%  maxDD {t_['max_dd_pct']:>7.2f}%  "
              f"RA {t_['risk_adjusted']:>6.2f}  exposure {t_['exposure_pct']:>5.1f}%")
    print(f"  buy & hold       ret {bh_tail['return_pct']:>7.2f}%  maxDD {bh_tail['max_dd_pct']:>7.2f}%\n")
    hdr = f"{'run':<34} {'final AUD':>11} {'return':>9} {'maxDD':>8} {'switches':>8}"
    print(hdr)
    print("-" * len(hdr))
    for key in ("wf_naive", "wf_riskadj", "benchmark_oracle", "benchmark_static_best",
                "benchmark_buy_hold", "benchmark_cash"):
        r = results[key]
        sw = r.get("switches", "-")
        print(f"{key:<34} {r['final_aud']:>11.2f} {r['return_pct']:>8.2f}% "
              f"{r['max_dd_pct']:>7.2f}% {str(sw):>8}")
    print()
    for name in names:
        pc = per_candidate[name]
        cons = consistency[name]
        print(f"{name:<16} static-WF {pc['static_wf_span']['final_aud']:>10.2f} AUD "
              f"({pc['static_wf_span']['return_pct']:>8.2f}%, DD {pc['static_wf_span']['max_dd_pct']:>7.2f}%) | "
              f"riskadj-sel {pc['selected_riskadj_windows']}/{len(windows)} "
              f"naive-sel {pc['selected_naive_windows']}/{len(windows)} | "
              f"OOS>0 {pc['oos_positive_windows']}/{len(windows)} "
              f"beatB&H {pc['oos_beat_bh_windows']}/{len(windows)} | "
              f"sweep mean-rank {cons['mean_rank']} ({cons['per_span_rank']})")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()