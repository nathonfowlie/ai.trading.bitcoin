"""OOS evaluator for one custom (invented) strategy vs a canonical baseline.

Protocol (custom/README.md): judge invented strategies out-of-sample, not on
in-sample wins. For each trailing span we split 70% in-sample head / 30%
untouched out-of-sample tail, then score the custom strategy and the baseline
on the full span, the IS head, and the OOS tail, plus buy & hold for context.

The falsification rule is whatever the strategy's docstring pre-specifies;
this script reports the raw numbers and the per-span OOS risk-adjusted
comparison (return_pct - 0.5*|max_dd_pct|) so the verdict can be recorded.

Usage:
    python eval_custom.py custom/regime_gated_donchian.py donchian_55_20

Writes results/custom/<stem>.json and prints a compact report.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import lab_engine as eng
import strategies as reg

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "results" / "custom"


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location("eval_custom_target", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    custom_path = Path(sys.argv[1])
    baseline_name = sys.argv[2] if len(sys.argv) > 2 else None

    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days)
    mod = load_module(custom_path)
    custom_build = mod.build
    custom_name = getattr(mod, "NAME", custom_path.stem)

    baseline = None
    if baseline_name:
        if baseline_name not in reg.CANONICAL:
            print(f"ERROR: baseline '{baseline_name}' not in CANONICAL registry")
            sys.exit(2)
        baseline = reg.CANONICAL[baseline_name]["build"]

    bh_build = reg.CANONICAL["buy_hold"]["build"]

    report: dict = {
        "strategy": custom_name,
        "custom_path": str(custom_path),
        "params": getattr(mod, "PARAMS", {}),
        "family": getattr(mod, "FAMILY", "custom"),
        "hypothesis": getattr(mod, "HYPOTHESIS", (mod.__doc__ or "").splitlines()[0]),
        "baseline": baseline_name,
        "data_range": [days[0], days[-1]],
        "data_fetched_at": doc.get("fetched_at"),
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "spans": {},
    }

    oos_ra_wins = 0
    oos_span_count = 0
    for span_name, (a, b) in spans_idx.items():
        split = a + int((b - a) * 0.7)
        if split - a < 60 or b - split < 30:
            report["spans"][span_name] = {"skipped": "span too short for 70/30 split"}
            continue
        pos = custom_build(closes, a)
        full = eng.evaluate(pos, closes, a, b)
        is_head = eng.evaluate(pos, closes, a, split)
        oos_tail = eng.evaluate(pos, closes, split, b)

        entry = {
            "full": full,
            "is_head": is_head,
            "oos_tail": oos_tail,
            "oos_risk_adjusted": round(eng.risk_adjusted(oos_tail), 2),
        }

        if baseline is not None:
            bpos = baseline(closes, a)
            entry["baseline_full"] = eng.evaluate(bpos, closes, a, b)
            entry["baseline_oos"] = eng.evaluate(bpos, closes, split, b)
            entry["baseline_oos_risk_adjusted"] = round(
                eng.risk_adjusted(entry["baseline_oos"]), 2)
            entry["custom_beats_baseline_oos_ra"] = (
                entry["oos_risk_adjusted"] > entry["baseline_oos_risk_adjusted"])
            oos_span_count += 1
            if entry["custom_beats_baseline_oos_ra"]:
                oos_ra_wins += 1

        bh = eng.evaluate(bh_build(closes, a), closes, split, b)
        entry["buy_hold_oos"] = bh
        report["spans"][span_name] = entry

    report["oos_summary"] = {
        "spans_compared": oos_span_count,
        "custom_beats_baseline_oos_risk_adjusted": oos_ra_wins,
        "note": ("pre-specified falsification rule lives in the strategy docstring; "
                 "this is the raw OOS evidence, not the verdict"),
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{custom_path.stem}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # ---- compact console report ----
    print(f"strategy: {custom_name}  baseline: {baseline_name}")
    print(f"data: {days[0]}..{days[-1]} ({len(closes)} bars)  "
          f"fetched {doc.get('fetched_at')}\n")
    hdr = (f"{'span':<5} {'split':<11} {'full_ret':>9} {'IS_ret':>9} "
           f"{'OOS_ret':>9} {'OOS_maxDD':>9} {'OOS_RA':>8} "
           f"{'base_OOS_RA':>11} {'beat':>5}")
    print(hdr)
    print("-" * len(hdr))
    for span_name, e in report["spans"].items():
        if "skipped" in e:
            print(f"{span_name:<5} skipped ({e['skipped']})")
            continue
        # recompute split date label
        a, b = spans_idx[span_name]
        sp = a + int((b - a) * 0.7)
        split_label = days[sp]
        beat = ""
        if "custom_beats_baseline_oos_ra" in e:
            beat = "YES" if e["custom_beats_baseline_oos_ra"] else "no"
        base_ra = e.get("baseline_oos_risk_adjusted", float("nan"))
        print(f"{span_name:<5} {split_label:<11} "
              f"{e['full']['return_pct']:>8.2f}% {e['is_head']['return_pct']:>8.2f}% "
              f"{e['oos_tail']['return_pct']:>8.2f}% {e['oos_tail']['max_dd_pct']:>8.2f}% "
              f"{e['oos_risk_adjusted']:>8.2f} {base_ra:>11.2f} {beat:>5}")
    print()
    s = report["oos_summary"]
    print(f"OOS risk-adjusted wins vs baseline: "
          f"{s['custom_beats_baseline_oos_risk_adjusted']}/{s['spans_compared']}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()