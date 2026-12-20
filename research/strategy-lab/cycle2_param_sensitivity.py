"""Cycle-2 item 2: winner parameter sensitivity (pre-specified grid).

Ledger: results/search_space.json -> cycle2.items[winner_param_sensitivity].
Grid fixed BEFORE any run: SMA filter windows {70, 85, 100, 115, 130};
baseline = 100 (the FINAL winner, sma100_filter).

Evaluation (frozen protocol: 0.5%/side fee, close fills, long-only,
10,000 AUD start):
  * each window on all four spans (10y/5y/3y/1y) - full-span metrics
  * strict 10y-tail OOS RA (70/30 split of the 10y span, untouched tail;
    RA = return_pct - 0.5*|max_dd_pct|), the program's only strict alpha test

Pre-specified robustness rule (fixed before any run):
  SMA100 is robust iff
    (a) mean strict-tail RA of the 4 neighbours >= 0.5 * baseline RA, and
    (b) no neighbour has a strictly negative strict-tail RA.
  If violated: flag the winner parameter-fragile (evidence only;
  no silent switch). The ledger quotes the cycle-1 baseline RA (50.4,
  computed on the cycle-1 frozen dataset); the rule is evaluated against
  the baseline recomputed on the current dataset (like-for-like) AND
  against 50.4 literally - both reported.

Writes results/cycle2/winner_param_sensitivity.json. Pure stdlib.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab_engine as eng
from strategies import _pos_sma_filter

WINDOWS = [70, 85, 100, 115, 130]  # pre-specified grid - fixed before any run
BASELINE = 100
CYCLE1_BASELINE_RA = 50.4  # quoted in the ledger (cycle-1 frozen dataset)


def main() -> None:
    days, closes, doc = eng.load_data()
    n = len(closes)
    spans_idx = eng.span_indices(days)

    out = {
        "item": "winner_param_sensitivity",
        "grid_prespecified": {"sma_windows": WINDOWS, "fixed_before_any_run": True},
        "baseline_window": BASELINE,
        "cycle1_baseline_strict_tail_ra": CYCLE1_BASELINE_RA,
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": n,
                 "fetched_at": doc.get("fetched_at")},
        "windows": {},
    }

    for w in WINDOWS:
        pos = _pos_sma_filter(closes, w)
        entry = {"spans": {}}
        for span_name, (a, b) in spans_idx.items():
            m = eng.evaluate(pos, closes, a, b)
            entry["spans"][span_name] = {
                "final_aud": m["final_aud"],
                "return_pct": m["return_pct"],
                "max_dd_pct": m["max_dd_pct"],
                "exposure_pct": m["exposure_pct"],
                "trades": m["trades"],
            }
        # strict 10y tail (70/30 split, sweep convention)
        a10, b10 = spans_idx["10y"]
        split = a10 + int((b10 - a10) * 0.7)
        tail = eng.evaluate(pos, closes, split, b10)
        entry["strict_10y_tail"] = {
            "split_date": days[split],
            "return_pct": tail["return_pct"],
            "max_dd_pct": tail["max_dd_pct"],
            "risk_adjusted": round(eng.risk_adjusted(tail), 2),
            "exposure_pct": tail["exposure_pct"],
            "trades": tail["trades"],
            "final_aud": tail["final_aud"],
        }
        out["windows"][str(w)] = entry

    # ---- robustness rule (pre-specified) ----
    base_ra = out["windows"][str(BASELINE)]["strict_10y_tail"]["risk_adjusted"]
    neigh = {w: out["windows"][str(w)]["strict_10y_tail"]["risk_adjusted"]
             for w in WINDOWS if w != BASELINE}
    mean_neigh = sum(neigh.values()) / len(neigh)
    rule_a_recomputed = mean_neigh >= 0.5 * base_ra
    rule_a_cycle1 = mean_neigh >= 0.5 * CYCLE1_BASELINE_RA
    rule_b = all(v >= 0.0 for v in neigh.values())
    robust = rule_a_recomputed and rule_b
    out["robustness_rule"] = {
        "baseline_strict_tail_ra_recomputed": base_ra,
        "baseline_strict_tail_ra_cycle1": CYCLE1_BASELINE_RA,
        "neighbour_strict_tail_ra": neigh,
        "mean_neighbour_ra": round(mean_neigh, 2),
        "rule_a_mean_ge_half_baseline": {
            "vs_recomputed_baseline": rule_a_recomputed,
            "vs_cycle1_50_4": rule_a_cycle1,
        },
        "rule_b_no_negative_neighbour_ra": rule_b,
        "verdict": "robust" if robust else "FRAGILE",
    }

    out_dir = HERE / "results" / "cycle2"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "winner_param_sensitivity.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    # ---- compact console report ----
    print(f"data: {days[0]}..{days[-1]} ({n} bars)  fetched {doc.get('fetched_at')}")
    print(f"grid (pre-specified): {WINDOWS}  baseline: {BASELINE}\n")
    hdr = (f"{'win':>4} {'10y_ret':>9} {'5y_ret':>8} {'3y_ret':>8} {'1y_ret':>8} "
           f"{'10y_maxDD':>9} {'tail_RA':>8} {'tail_ret':>9} {'tail_DD':>8} "
           f"{'tail_exp':>8}")
    print(hdr)
    print("-" * len(hdr))
    for w in WINDOWS:
        e = out["windows"][str(w)]
        s = e["spans"]
        t = e["strict_10y_tail"]
        print(f"{w:>4} {s['10y']['return_pct']:>8.1f}% {s['5y']['return_pct']:>7.1f}% "
              f"{s['3y']['return_pct']:>7.1f}% {s['1y']['return_pct']:>7.1f}% "
              f"{s['10y']['max_dd_pct']:>8.1f}% {t['risk_adjusted']:>8.2f} "
              f"{t['return_pct']:>8.1f}% {t['max_dd_pct']:>7.1f}% "
              f"{t['exposure_pct']:>7.1f}%")
    r = out["robustness_rule"]
    print(f"\nbaseline strict-tail RA: recomputed {r['baseline_strict_tail_ra_recomputed']} "
          f"(cycle-1 {r['baseline_strict_tail_ra_cycle1']})")
    print(f"neighbour strict-tail RA: {r['neighbour_strict_tail_ra']}")
    print(f"mean neighbour RA: {r['mean_neighbour_ra']}")
    print(f"rule (a) mean >= 0.5*baseline: vs recomputed "
          f"{r['rule_a_mean_ge_half_baseline']['vs_recomputed_baseline']}, "
          f"vs 50.4 {r['rule_a_mean_ge_half_baseline']['vs_cycle1_50_4']}")
    print(f"rule (b) no negative neighbour RA: {r['rule_b_no_negative_neighbour_ra']}")
    print(f"VERDICT: {r['verdict'].upper()}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()