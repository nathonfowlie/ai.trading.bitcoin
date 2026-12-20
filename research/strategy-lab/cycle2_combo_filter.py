"""Cycle-2 item 5: combo hypothesis — sma100 gate x DD-scaled sizing.

Ledger: results/search_space.json -> cycle2.items[combo_filter_x_ddscaling].
Hypothesis + falsifier pre-specified in the ledger AND in the custom
module docstring BEFORE any run (custom/ protocol):

  REJECT if combo strict-tail RA < 0.8 * 50.4 (= 40.3)  [literal,
  pre-specified] OR combo maxDD does not improve vs sma100_filter alone
  (10y FULL span, program convention for DD targets; all-span maxDD
  reported alongside).
  KEEP per custom protocol (OOS RA wins >= 3/4 tails vs sma100_filter,
  non-vacuous exposure) proceeds to a cycle-2 walk-forward comparison.

Evaluation (frozen protocol: 0.5%/side fee, close fills, long-only,
10,000 AUD start) on the refreshed dataset (3,653 bars):
  * combo vs its two components (sma100_filter, drawdown_scaled_sizing)
    on all four spans + strict 10y tail + per-span OOS 70/30 tails.
  * wiring check: the sma100_filter row must reproduce item-2 window-100
    (results/cycle2/winner_param_sensitivity.json) to the cent.

Writes results/cycle2/combo_filter_x_ddscaling.json. Pure stdlib.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab_engine as eng
from strategies import _pos_sma_filter

SPAN_NAMES = ["10y", "5y", "3y", "1y"]
CYCLE1_STRICT_TAIL_RA_QUOTED = 50.4          # ledger falsifier baseline
FALSIFIER_RA_THRESHOLD = round(0.8 * CYCLE1_STRICT_TAIL_RA_QUOTED, 1)  # 40.3
ITEM2_RECOMPUTED_BASELINE_RA = 51.0          # winner_param_sensitivity.json


def load_custom(rel: str):
    """Import a custom/*.py module by path (no package __init__ needed)."""
    path = HERE / "custom" / rel
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def eval_series(pos, closes, days, spans_idx):
    """Full-span metrics + strict 10y tail + per-span OOS 70/30 tails."""
    out = {"spans": {}, "oos_tails": {}}
    for name in SPAN_NAMES:
        a, b = spans_idx[name]
        m = eng.evaluate(pos, closes, a, b)
        out["spans"][name] = {
            "final_aud": m["final_aud"],
            "return_pct": m["return_pct"],
            "max_dd_pct": m["max_dd_pct"],
            "exposure_pct": m["exposure_pct"],
            "trades": m["trades"],
        }
        # per-span OOS tail (70/30 split, untouched tail)
        split = a + int((b - a) * 0.7)
        t = eng.evaluate(pos, closes, split, b)
        out["oos_tails"][name] = {
            "split_date": days[split],
            "return_pct": t["return_pct"],
            "max_dd_pct": t["max_dd_pct"],
            "risk_adjusted": round(eng.risk_adjusted(t), 2),
            "exposure_pct": t["exposure_pct"],
            "trades": t["trades"],
            "final_aud": t["final_aud"],
        }
    # strict 10y tail (sweep convention: 70/30 of the 10y span)
    a10, b10 = spans_idx["10y"]
    split = a10 + int((b10 - a10) * 0.7)
    t = eng.evaluate(pos, closes, split, b10)
    out["strict_10y_tail"] = {
        "split_date": days[split],
        "return_pct": t["return_pct"],
        "max_dd_pct": t["max_dd_pct"],
        "risk_adjusted": round(eng.risk_adjusted(t), 2),
        "exposure_pct": t["exposure_pct"],
        "trades": t["trades"],
        "final_aud": t["final_aud"],
    }
    return out


def main() -> None:
    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days)

    combo = load_custom("combo_filter_x_ddscaling.py").build(closes, 0)
    base_sma = _pos_sma_filter(closes, 100)
    base_dd = load_custom("drawdown_scaled_sizing.py").build(closes, 0)

    res = {
        "item": "combo_filter_x_ddscaling",
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": len(closes),
                 "fetched_at": doc.get("fetched_at")},
        "falsifier_prespecified": {
            "quote": ("REJECT if combo strict-tail RA < 0.8 * 50.4 (= 40.3) or "
                      "combo maxDD does not improve vs sma100_filter alone. "
                      "KEEP per custom protocol (OOS RA wins >= 3/4 tails) "
                      "proceeds to a cycle-2 walk-forward comparison."),
            "ra_threshold": FALSIFIER_RA_THRESHOLD,
            "maxdd_interpretation": ("10y FULL-span max drawdown vs sma100_filter "
                                     "alone (program convention; fixed before run)"),
        },
        "strategies": {},
    }
    res["strategies"]["combo_filter_x_ddscaling"] = eval_series(combo, closes, days, spans_idx)
    res["strategies"]["sma100_filter"] = eval_series(base_sma, closes, days, spans_idx)
    res["strategies"]["drawdown_scaled_sizing"] = eval_series(base_dd, closes, days, spans_idx)

    # ---- wiring check vs item-2 window-100 (must match to the cent) ----
    item2 = json.loads((HERE / "results" / "cycle2" / "winner_param_sensitivity.json")
                       .read_text(encoding="utf-8"))
    wiring_ok = True
    for span in SPAN_NAMES:
        a = res["strategies"]["sma100_filter"]["spans"][span]
        b = item2["windows"]["100"]["spans"][span]
        for k in ("final_aud", "return_pct", "max_dd_pct"):
            if abs(a[k] - b[k]) > 1e-9:
                wiring_ok = False
    st_a = res["strategies"]["sma100_filter"]["strict_10y_tail"]
    st_b = item2["windows"]["100"]["strict_10y_tail"]
    for k in ("return_pct", "max_dd_pct", "risk_adjusted"):
        if abs(st_a[k] - st_b[k]) > 1e-9:
            wiring_ok = False
    res["wiring_check_vs_item2_window100"] = wiring_ok

    # ---- falsifier rule (pre-specified) ----
    combo_t = res["strategies"]["combo_filter_x_ddscaling"]["strict_10y_tail"]
    base_t = res["strategies"]["sma100_filter"]["strict_10y_tail"]
    combo_10y_dd = res["strategies"]["combo_filter_x_ddscaling"]["spans"]["10y"]["max_dd_pct"]
    base_10y_dd = res["strategies"]["sma100_filter"]["spans"]["10y"]["max_dd_pct"]

    ra_pass_literal = combo_t["risk_adjusted"] >= FALSIFIER_RA_THRESHOLD
    ra_pass_recomputed = combo_t["risk_adjusted"] >= round(0.8 * ITEM2_RECOMPUTED_BASELINE_RA, 1)
    dd_improves = combo_10y_dd > base_10y_dd  # less negative = shallower
    verdict = "KEEP" if (ra_pass_literal and dd_improves) else "REJECT"

    # ---- custom protocol OOS rule: RA wins >= 3/4 tails vs sma100_filter ----
    oos_wins = 0
    oos_detail = {}
    for span in SPAN_NAMES:
        cr = res["strategies"]["combo_filter_x_ddscaling"]["oos_tails"][span]["risk_adjusted"]
        br = res["strategies"]["sma100_filter"]["oos_tails"][span]["risk_adjusted"]
        exp = res["strategies"]["combo_filter_x_ddscaling"]["oos_tails"][span]["exposure_pct"]
        win = cr > br
        nonvacuous = exp >= 5.0  # flat-position wins do not count (REPORT pitfalls)
        oos_detail[span] = {
            "combo_ra": cr, "baseline_ra": br, "win": win,
            "combo_exposure_pct": exp, "non_vacuous": nonvacuous,
        }
        if win and nonvacuous:
            oos_wins += 1
    oos_rule_pass = oos_wins >= 3

    res["falsifier_rule"] = {
        "combo_strict_tail_ra": combo_t["risk_adjusted"],
        "ra_threshold_literal_40_3": FALSIFIER_RA_THRESHOLD,
        "ra_pass_literal": ra_pass_literal,
        "ra_threshold_recomputed_40_8": round(0.8 * ITEM2_RECOMPUTED_BASELINE_RA, 1),
        "ra_pass_recomputed": ra_pass_recomputed,
        "baseline_strict_tail_ra": base_t["risk_adjusted"],
        "combo_10y_full_max_dd": combo_10y_dd,
        "baseline_10y_full_max_dd": base_10y_dd,
        "maxdd_improves_vs_sma100": dd_improves,
        "verdict": verdict,
        "oos_rule": {
            "wins_vs_sma100_filter": f"{oos_wins}/4",
            "nonvacuous_wins": oos_wins,
            "detail": oos_detail,
            "keep_to_wf_rule_ge_3_of_4": oos_rule_pass,
        },
    }

    out_path = HERE / "results" / "cycle2" / "combo_filter_x_ddscaling.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")

    # ---- compact console report ----
    print(f"data: {days[0]}..{days[-1]} ({len(closes)} bars)  fetched {doc.get('fetched_at')}")
    print(f"wiring check vs item-2 window-100: {'OK' if wiring_ok else 'MISMATCH'}\n")
    hdr = (f"{'strategy':<26} {'10y_ret':>9} {'5y_ret':>8} {'3y_ret':>8} {'1y_ret':>7} "
           f"{'10y_DD':>7} {'tail_RA':>8} {'tail_ret':>9} {'tail_DD':>8} {'tail_exp':>8}")
    print(hdr)
    print("-" * len(hdr))
    for name in ("combo_filter_x_ddscaling", "sma100_filter", "drawdown_scaled_sizing"):
        e = res["strategies"][name]
        s, t = e["spans"], e["strict_10y_tail"]
        print(f"{name:<26} {s['10y']['return_pct']:>8.1f}% {s['5y']['return_pct']:>7.1f}% "
              f"{s['3y']['return_pct']:>7.1f}% {s['1y']['return_pct']:>6.1f}% "
              f"{s['10y']['max_dd_pct']:>6.1f}% {t['risk_adjusted']:>8.2f} "
              f"{t['return_pct']:>8.1f}% {t['max_dd_pct']:>7.1f}% "
              f"{t['exposure_pct']:>7.1f}%")
    r = res["falsifier_rule"]
    print(f"\nfalsifier: combo strict-tail RA {r['combo_strict_tail_ra']} "
          f"vs threshold {FALSIFIER_RA_THRESHOLD} (literal) / "
          f"{r['ra_threshold_recomputed_40_8']} (recomputed) -> "
          f"{'PASS' if ra_pass_literal else 'FAIL'}")
    print(f"           10y full maxDD {combo_10y_dd} vs baseline {base_10y_dd} -> "
          f"{'IMPROVES' if dd_improves else 'NO IMPROVEMENT'}")
    print(f"OOS tails vs sma100_filter: {r['oos_rule']['wins_vs_sma100_filter']} wins "
          f"(>=3/4 KEEP-to-WF rule: {oos_rule_pass})")
    for span, d in oos_detail.items():
        print(f"  {span}: combo RA {d['combo_ra']} vs base {d['baseline_ra']} "
              f"win={d['win']} exp={d['combo_exposure_pct']}% nonvacuous={d['non_vacuous']}")
    print(f"VERDICT: {verdict}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()