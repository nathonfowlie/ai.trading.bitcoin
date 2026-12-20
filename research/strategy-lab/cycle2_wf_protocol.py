"""Cycle-2 item 4: winner walk-forward protocol robustness (pre-specified variants).

Ledger: results/search_space.json -> cycle2.items[winner_wf_protocol_robustness].

Pre-specified variants (fixed BEFORE any run):
  V1 "monthly":    train 365d -> trade next 30d  (monthly windows)
  V2 "longtrain":  train 730d -> trade next 90d

Pool: the same pre-specified FINAL pool (ledger
phases.final_identification.candidate_pool_prespecification, committed
2026-12-20 19:23 +11:00): sma100_filter, macd_17_21_12, st_20_4.0.

Pre-specified robustness rule (applied as written, no post-hoc reading):
  Nomination survives iff sma100_filter remains the riskadj rule's unique
  plurality AND the top strict-tail RA candidate under BOTH variants;
  otherwise flag protocol-sensitive.
  Context recorded, not reinterpreted: under the cycle-1 frozen protocol
  (365/90, cycle-1 dataset) the riskadj plurality was st_20_4.0 (18/36;
  REPORT.md section 12.4) - sma100_filter was nominated under the mission's
  primary criteria (cross-span consistency + OOS survival), with the
  divergence flagged. This item tests whether the riskadj selection lens
  independently supports the nomination under the two protocol variants.

Everything else is identical to the frozen protocol of
research/strategies-experiment/walkforward.py and walkforward_final.py:
fresh 10k per training window, 0.5%/side fee, close fills, long-only;
riskadj score = training return - 0.5*|training maxDD|; tie-breaks higher
training return, then lower training maxDD, then alphabetical; one
continuous 10k portfolio spliced across windows (switches rebalance at the
close and pay the fee).

Runs on the refreshed dataset (cycle-2 convention; 3,653 bars, fetched
2026-12-20 22:00 AEDT). The frozen (365, 90) protocol is re-run as a
wiring-reproduction check against results/walkforward_final.json (cycle-1
dataset); any divergence is reported, not hidden.

Also records the four campaign spans (10y/5y/3y/1y) for every candidate on
the refreshed data (span-coverage rule). Item 4 adds no new strategy, so
those numbers are context, not new claims; the pool's headline per-span
metrics live in REPORT.md sections 1/2/12 and are unchanged.

Writes results/cycle2/winner_wf_protocol_robustness.json. Pure stdlib.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parent / "strategies-experiment"
OUT = HERE / "results" / "cycle2" / "winner_wf_protocol_robustness.json"
WF_FINAL = HERE / "results" / "walkforward_final.json"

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

NOMINEE = "sma100_filter"
# pre-specified FINAL pool; builders identical to walkforward_final.py
CANDIDATES: dict[str, object] = {
    "sma100_filter": reg.GRID["sma100_filter"]["build"],
    "macd_17_21_12": lambda c, a: pos_macd_cross(c, 17, 21, 12),
    "st_20_4.0": lambda c, a: pos_supertrend(c, 20, 4.0),
}
VARIANTS = [
    {"id": "monthly_365_30", "train": 365, "step": 30,
     "label": "monthly windows: train 365d -> trade 30d"},
    {"id": "longtrain_730_90", "train": 730, "step": 90,
     "label": "train 730d -> trade 90d"},
]
RULE = ("Nomination survives iff sma100_filter remains the riskadj rule's "
        "unique plurality AND the top strict-tail RA candidate under BOTH "
        "variants; otherwise flag protocol-sensitive.")


def run_variant(days, closes, series, bh_series, n, train, step, vid):
    """Run one WF protocol variant over the pool; return the full result block."""
    names = list(series)
    windows = []
    t = train
    while t + step <= n:
        windows.append({"start": t, "end": t + step, "train_start": t - train})
        t += step
    span = (windows[0]["start"], windows[-1]["end"])

    # ---- score every candidate on every training window (frozen protocol) --
    per_window = []
    for w in windows:
        a, b, ta = w["start"], w["end"], w["train_start"]
        train_scores = {}
        for name in names:
            sim = eng.simulate_bounded(series[name], closes, ta, a)
            train_scores[name] = {
                "return_pct": round((sim["final"] / START - 1) * 100, 2),
                "max_dd_pct": round(max_drawdown(sim["curve"]), 2),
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

    def pick_riskadj(i: int) -> str:
        sc = per_window[i]["train"]
        score = {c: sc[c]["return_pct"] - 0.5 * abs(sc[c]["max_dd_pct"])
                 for c in names}
        return min(names, key=lambda c: (-score[c], c))

    def pick_naive(i: int) -> str:
        sc = per_window[i]["train"]
        order = sorted(names,
                       key=lambda c: (-sc[c]["return_pct"], sc[c]["max_dd_pct"], c))
        return order[0]

    sel_risk = [pick_riskadj(i) for i in range(len(windows))]
    sel_naive = [pick_naive(i) for i in range(len(windows))]
    sel_oracle = [max(names, key=lambda c: (per_window[i]["oos"][c], c))
                  for i in range(len(windows))]
    counts_risk = {c: sel_risk.count(c) for c in names}
    counts_naive = {c: sel_naive.count(c) for c in names}
    # deterministic tie-break: alphabetical first among equal counts
    static_best = max(sorted(set(sel_risk)), key=sel_risk.count)

    def run_spliced(selected: list[str]) -> dict:
        positions = [0.0] * n
        for w, strat in zip(windows, selected):
            positions[w["start"]:w["end"]] = series[strat][w["start"]:w["end"]]
        sim = eng.simulate_bounded(positions, closes, span[0], span[1])
        return {
            "final_aud": round(sim["final"], 2),
            "return_pct": round((sim["final"] / START - 1) * 100, 2),
            "max_dd_pct": round(max_drawdown(sim["curve"]), 2),
            "trades": sim["trades"],
            "fees_aud": round(sim["fees"], 2),
            "switches": sum(1 for i in range(1, len(selected))
                            if selected[i] != selected[i - 1]),
            "selection_counts": {s: selected.count(s) for s in sorted(set(selected))},
            "selection_sequence": selected,
        }

    results = {
        "wf_riskadj": run_spliced(sel_risk),
        "wf_naive": run_spliced(sel_naive),
        "benchmark_oracle": run_spliced(sel_oracle),
        "benchmark_static_best_riskadj": run_spliced([static_best] * len(windows)),
    }
    bh_sim = eng.simulate_bounded(bh_series, closes, span[0], span[1])
    results["benchmark_buy_hold"] = {
        "final_aud": round(bh_sim["final"], 2),
        "return_pct": round((bh_sim["final"] / START - 1) * 100, 2),
        "max_dd_pct": round(max_drawdown(bh_sim["curve"]), 2),
    }
    results["benchmark_cash"] = {"final_aud": START, "return_pct": 0.0,
                                 "max_dd_pct": 0.0}

    per_candidate = {}
    for name in names:
        m = eng.evaluate(series[name], closes, span[0], span[1])
        oos_list = [w["oos"][name] for w in per_window]
        bh_list = [w["bh_oos"] for w in per_window]
        per_candidate[name] = {
            "static_wf_span": m,
            "selected_riskadj_windows": sel_risk.count(name),
            "selected_naive_windows": sel_naive.count(name),
            "oos_window_returns_pct": oos_list,
            "oos_positive_windows": sum(1 for r in oos_list if r > 0),
            "oos_beat_bh_windows": sum(1 for r, b in zip(oos_list, bh_list) if r > b),
            "oos_min_pct": min(oos_list),
            "oos_median_pct": round(sorted(oos_list)[len(oos_list) // 2], 2),
            "oos_max_pct": max(oos_list),
        }

    nominee_count = counts_risk[NOMINEE]
    others_max = max(v for c, v in counts_risk.items() if c != NOMINEE)
    unique_plurality = nominee_count > others_max

    return {
        "variant_id": vid,
        "training_window_days": train,
        "oos_window_days": step,
        "windows": len(windows),
        "span": [days[span[0]], days[span[1] - 1]],
        "selection_counts_riskadj": counts_risk,
        "selection_counts_naive": counts_naive,
        "nominee_unique_plurality_riskadj": unique_plurality,
        "static_best_riskadj": static_best,
        "results": results,
        "per_candidate": per_candidate,
        "per_window": per_window,
    }


def main() -> None:
    days, closes, doc = eng.load_data()
    n = len(closes)
    names = list(CANDIDATES)
    series = {name: CANDIDATES[name](closes, 0) for name in names}
    bh_series = pos_buy_hold(n)
    spans_idx = eng.span_indices(days)

    # ---- four-span context per candidate (span-coverage rule) --------------
    span_metrics = {name: {} for name in names}
    for name in names:
        for span_name, (a, b) in spans_idx.items():
            m = eng.evaluate(series[name], closes, a, b)
            span_metrics[name][span_name] = {
                "final_aud": m["final_aud"], "return_pct": m["return_pct"],
                "max_dd_pct": m["max_dd_pct"], "exposure_pct": m["exposure_pct"],
                "trades": m["trades"],
            }
    bh_span = {}
    for span_name, (a, b) in spans_idx.items():
        m = eng.evaluate(bh_series, closes, a, b)
        bh_span[span_name] = {"final_aud": m["final_aud"],
                              "return_pct": m["return_pct"],
                              "max_dd_pct": m["max_dd_pct"]}

    # ---- strict 10y tail grounding (static; protocol-independent) ----------
    a10, b10 = spans_idx["10y"]
    split = a10 + int((b10 - a10) * 0.7)
    tail = {}
    for name in names:
        m = eng.evaluate(series[name], closes, split, b10)
        tail[name] = {
            "return_pct": m["return_pct"], "max_dd_pct": m["max_dd_pct"],
            "risk_adjusted": round(eng.risk_adjusted(m), 2),
            "exposure_pct": m["exposure_pct"], "trades": m["trades"],
            "final_aud": m["final_aud"],
        }
    bh_tail = eng.evaluate(bh_series, closes, split, b10)
    tail_top = max(names, key=lambda c: tail[c]["risk_adjusted"])

    # ---- pre-specified variants --------------------------------------------
    variants = {}
    for v in VARIANTS:
        variants[v["id"]] = run_variant(days, closes, series, bh_series, n,
                                        v["train"], v["step"], v["id"])

    # ---- wiring reproduction check: frozen (365, 90) vs cycle-1 file -------
    repro = run_variant(days, closes, series, bh_series, n, 365, 90,
                        "frozen_365_90_repro")
    wf1 = json.loads(WF_FINAL.read_text(encoding="utf-8"))
    c1_risk_counts = wf1["results"]["wf_riskadj"]["selection_counts"]
    c1_naive_counts = wf1["results"]["wf_naive"]["selection_counts"]
    reproduction = {
        "note": ("frozen (365, 90) protocol re-run on the refreshed dataset; "
                 "compared against results/walkforward_final.json "
                 "(cycle-1 dataset, 3,652 bars) as a wiring check"),
        "cycle1_riskadj_counts": c1_risk_counts,
        "refreshed_riskadj_counts": repro["selection_counts_riskadj"],
        "cycle1_naive_counts": c1_naive_counts,
        "refreshed_naive_counts": repro["selection_counts_naive"],
        "riskadj_counts_match": repro["selection_counts_riskadj"] == c1_risk_counts,
        "naive_counts_match": repro["selection_counts_naive"] == c1_naive_counts,
        "cycle1_riskadj_final_aud": wf1["results"]["wf_riskadj"]["final_aud"],
        "refreshed_riskadj_final_aud": repro["results"]["wf_riskadj"]["final_aud"],
        "cycle1_windows": wf1["protocol"]["windows"],
        "refreshed_windows": repro["windows"],
    }

    # ---- apply the pre-specified rule ---------------------------------------
    v1_ok = variants["monthly_365_30"]["nominee_unique_plurality_riskadj"]
    v2_ok = variants["longtrain_730_90"]["nominee_unique_plurality_riskadj"]
    tail_ok = tail_top == NOMINEE
    survives = bool(v1_ok and v2_ok and tail_ok)
    verdict = ("survives (protocol-robust)" if survives
               else "PROTOCOL-SENSITIVE (flagged)")

    out = {
        "item": "winner_wf_protocol_robustness",
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data": {"range": [days[0], days[-1]], "bars": n,
                 "fetched_at": doc.get("fetched_at")},
        "model": {"fee_per_side": FEE, "start_aud": START,
                  "fill": "same-day close", "long_only": True},
        "pool_prespecified": names,
        "variants_prespecified": [v["label"] for v in VARIANTS],
        "robustness_rule_prespecified": RULE,
        "strict_10y_tail": {
            "split_date": days[split],
            "tail_window": [days[split], days[b10 - 1]],
            "candidates": tail,
            "buy_hold": {"return_pct": bh_tail["return_pct"],
                         "max_dd_pct": bh_tail["max_dd_pct"],
                         "risk_adjusted": round(eng.risk_adjusted(bh_tail), 2)},
            "top_risk_adjusted_candidate": tail_top,
        },
        "variants": variants,
        "frozen_protocol_reproduction_check": reproduction,
        "four_span_context": {
            "note": ("context only - item 4 adds no new strategy; the pool's "
                     "headline per-span metrics are REPORT.md sections 1/2/12 "
                     "(campaign #4) and are unchanged by this run"),
            "candidates": span_metrics,
            "buy_hold": bh_span,
        },
        "rule_evaluation": {
            "nominee": NOMINEE,
            "unique_plurality_riskadj": {
                "monthly_365_30": v1_ok, "longtrain_730_90": v2_ok},
            "top_strict_tail_ra": tail_ok,
            "cycle1_frozen_protocol_plurality":
                "st_20_4.0 (18/36 riskadj picks; REPORT.md section 12.4 - "
                "sma100_filter nominated under mission primary criteria)",
            "survives": survives,
            "verdict": verdict,
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

    # ---- console summary -----------------------------------------------------
    print(f"data: {days[0]} .. {days[-1]} ({n} bars, fetched {doc.get('fetched_at')})")
    print(f"strict 10y tail (split {days[split]}):")
    for name in names:
        t_ = tail[name]
        print(f"  {name:<16} ret {t_['return_pct']:>7.2f}%  maxDD {t_['max_dd_pct']:>7.2f}%  "
              f"RA {t_['risk_adjusted']:>6.2f}  exposure {t_['exposure_pct']:>5.1f}%")
    print(f"  buy & hold       ret {bh_tail['return_pct']:>7.2f}%  maxDD {bh_tail['max_dd_pct']:>7.2f}%  "
          f"RA {round(eng.risk_adjusted(bh_tail), 2):>6.2f}")
    print(f"  top strict-tail RA candidate: {tail_top}")
    for vid in ("monthly_365_30", "longtrain_730_90"):
        v = variants[vid]
        r = v["results"]["wf_riskadj"]
        print(f"\nvariant {vid}: {v['windows']} windows, span {v['span'][0]} .. {v['span'][1]}")
        print(f"  riskadj counts: {v['selection_counts_riskadj']}  "
              f"unique plurality (nominee): {v['nominee_unique_plurality_riskadj']}")
        print(f"  naive counts:   {v['selection_counts_naive']}")
        print(f"  riskadj meta: {r['final_aud']:>12.2f} AUD ({r['return_pct']:>8.2f}%, "
              f"DD {r['max_dd_pct']:>7.2f}%, {r['switches']} switches)")
        bh = v["results"]["benchmark_buy_hold"]
        print(f"  buy & hold:   {bh['final_aud']:>12.2f} AUD ({bh['return_pct']:>8.2f}%, "
              f"DD {bh['max_dd_pct']:>7.2f}%)")
        for name in names:
            pc = v["per_candidate"][name]
            print(f"    {name:<16} static-WF {pc['static_wf_span']['final_aud']:>10.2f} AUD "
                  f"({pc['static_wf_span']['return_pct']:>8.2f}%) | riskadj-sel "
                  f"{pc['selected_riskadj_windows']}/{v['windows']} | OOS>0 "
                  f"{pc['oos_positive_windows']}/{v['windows']} beatB&H "
                  f"{pc['oos_beat_bh_windows']}/{v['windows']}")
    rep = reproduction
    print(f"\nreproduction check (frozen 365/90 on refreshed data vs cycle-1 file):")
    print(f"  riskadj counts {rep['refreshed_riskadj_counts']} vs cycle-1 "
          f"{rep['cycle1_riskadj_counts']} -> match: {rep['riskadj_counts_match']}")
    print(f"  riskadj final {rep['refreshed_riskadj_final_aud']} vs cycle-1 "
          f"{rep['cycle1_riskadj_final_aud']}")
    print(f"\nRULE: {RULE}")
    print(f"  unique plurality: monthly={v1_ok}, longtrain={v2_ok}; "
          f"top strict-tail RA: {tail_ok}")
    print(f"  VERDICT: {verdict}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()