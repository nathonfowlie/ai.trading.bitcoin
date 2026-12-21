"""Strategy-lab campaign runner — the agent's main experiment loop.

Runs every registered signal strategy (canonical + grid + any agent-invented
`custom/` strategies), the stop-loss overlay grid, the DCA allocation rules,
and the buy&hold / cash benchmarks across the trailing 10y / 5y / 3y / 1y
spans, all on the frozen 10y BTC-AUD daily dataset with the canonical model
(0.5%/side fee, same-day close fills, long-only, 10,000 AUD start).

Usage:
    python research/strategy-lab/campaign.py                # full campaign
    python research/strategy-lab/campaign.py --no-stops     # skip stop grid
    python research/strategy-lab/campaign.py --validate     # + OOS guard
    python research/strategy-lab/campaign.py --spans 10,5 --out my.json

Writes a results JSON (default research/strategy-lab/results/campaign.json),
appends a one-line summary to results/history.jsonl, and prints a per-span
leaderboard. Read the output WITH its selection caveat: scoring dozens of
variants over four spans is a multiple-comparisons problem (REPORT.md and
strategy-report.md §5).
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import lab_engine as eng
import strategies as reg

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "results" / "campaign.json"
HISTORY = HERE / "results" / "history.jsonl"


# --------------------------------------------------------------------------
# DCA: budget-deploy simulation (the dca_variants framework, unified metrics)
# --------------------------------------------------------------------------
def run_dca_budget(w, closes, a, b, budget=eng.START, fee=eng.FEE):
    """Deploy `budget` AUD proportional to daily weights `w` over [a, b).

    Mirrors dca_variants.run_weighted exactly (fee inside the spend). Returns
    the lab's unified metric keys; `exposure_pct` here is the share of days
    the portfolio actually holds BTC.
    """
    total_w = sum(w)
    cash, btc = budget, 0.0
    fees, trades, curve = 0.0, 0, []
    days_holding = 0
    for k, wi in enumerate(w):
        i = a + k
        price = closes[i]
        if wi > 0 and total_w > 0:
            spend = min(budget * wi / total_w, cash)
            if spend > 0:
                f = spend * fee / (1 + fee)
                btc += (spend - f) / price
                cash -= spend
                fees += f
                trades += 1
        if btc > 0:
            days_holding += 1
        curve.append(cash + btc * price)
    final = cash + btc * closes[b - 1]
    return {
        "final_aud": round(final, 2),
        "profit_aud": round(final - budget, 2),
        "return_pct": round((final / budget - 1) * 100, 2),
        "max_dd_pct": round(eng.max_drawdown(curve), 2),
        "exposure_pct": round(100.0 * days_holding / max(1, len(curve)), 1),
        "deployed_aud": round(budget - cash, 2),
        "trades": trades,
        "fees_aud": round(fees, 2),
    }


# --------------------------------------------------------------------------
# campaign
# --------------------------------------------------------------------------
def run_campaign(closes, days, spans_idx, strategies, use_stops=True):
    results = {"spans": {}, "stops": {}, "dca": {}, "bench": {}}
    sma200 = reg.sma(closes, 200)
    ath = reg.running_ath(closes)

    for span_name, (a, b) in spans_idx.items():
        # --- signal strategies ---
        span_res = {}
        for name, spec in strategies.items():
            if spec.get("build") is None:  # custom-import error sentinel
                continue
            span_res[name] = eng.evaluate(spec["build"](closes, a), closes, a, b)
        results["spans"][span_name] = span_res

        # --- stop-loss overlays on signal families ---
        if use_stops:
            stop_res = {}
            for name, spec in strategies.items():
                if spec.get("build") is None or spec["family"] in reg.STOP_EXCLUDED_FAMILIES:
                    continue
                pos = spec["build"](closes, a)
                for stop_name, stop_kw in reg.STOP_GRID.items():
                    stop_res[f"{name}__{stop_name}"] = eng.evaluate(pos, closes, a, b, **stop_kw)
            results["stops"][span_name] = stop_res

        # --- DCA allocation rules ---
        results["dca"][span_name] = {
            dname: run_dca_budget(reg.dca_weights(dname, closes, a, b, sma200=sma200, ath=ath),
                                  closes, a, b)
            for dname in reg.DCA_NAMES
        }

        # --- benchmarks ---
        results["bench"][span_name] = {
            "buy_hold": eng.evaluate(reg.pos_buy_hold(len(closes)), closes, a, b),
            "cash": {"final_aud": eng.START, "profit_aud": 0.0, "return_pct": 0.0,
                     "max_dd_pct": 0.0, "exposure_pct": 0.0, "trades": 0,
                     "fees_aud": 0.0},
        }
    return results


def validate_oos(closes, spans_idx, strategies):
    """Out-of-sample selection guard: does 'pick the best in-sample' generalise?

    For each span, split 70% in-sample head / 30% out-of-sample tail. Within
    each family, pick the variant with the best in-sample return (fresh 10k,
    same model), then score that PICK on the untouched tail — against the
    family's canonical variant and buy & hold on the same tail. If picks
    routinely lose to canonical out-of-sample, the grid is overfitting.
    """
    out = {}
    for span_name, (a, b) in spans_idx.items():
        split = a + int((b - a) * 0.7)
        if split - a < 60 or b - split < 30:
            continue
        fams: dict[str, list[str]] = {}
        for name, spec in strategies.items():
            if spec.get("build") is not None:
                fams.setdefault(spec["family"], []).append(name)

        span_out = {}
        bh = eng.evaluate(reg.pos_buy_hold(len(closes)), closes, split, b)
        for fam, members in fams.items():
            scored = sorted(
                ((name, eng.evaluate(strategies[name]["build"](closes, a), closes, a, split))
                 for name in members),
                key=lambda kv: -kv[1]["final_aud"],
            )
            picked, picked_is = scored[0]
            m_pick_oos = eng.evaluate(strategies[picked]["build"](closes, a), closes, split, b)
            canonical = next((m for m in members if m in reg.CANONICAL), members[0])
            m_can_oos = eng.evaluate(strategies[canonical]["build"](closes, a), closes, split, b)
            span_out[fam] = {
                "n_variants": len(members),
                "picked_in_sample": picked,
                "picked_in_sample_return_pct": picked_is["return_pct"],
                "picked_oos_return_pct": m_pick_oos["return_pct"],
                "picked_oos_final_aud": m_pick_oos["final_aud"],
                "canonical": canonical,
                "canonical_oos_return_pct": m_can_oos["return_pct"],
                "picked_beats_canonical_oos": m_pick_oos["return_pct"] > m_can_oos["return_pct"],
            }
        span_out["_buy_hold_oos_return_pct"] = bh["return_pct"]
        out[span_name] = span_out
    return out


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------
def _family_of(name):
    allstrat = {**reg.CANONICAL, **reg.GRID}
    return allstrat[name]["family"] if name in allstrat else name.rsplit("_", 1)[0]


def print_report(results, days, spans_idx):
    meta = results["meta"]
    print(f"data: {meta['data_range'][0]} .. {meta['data_range'][1]} ({meta['n_days']} days) | "
          f"{meta['n_strategies']} strategies | start {meta['model']['start_aud']:,.0f} AUD, "
          f"fee {meta['model']['fee_per_side'] * 100:.2f}%/side, close fills, long-only\n")

    for span_name, (a, b) in spans_idx.items():
        print(f"=== SPAN {span_name}: {days[a]} .. {days[b - 1]} ({b - a} days) ===")
        span, bench = results["spans"][span_name], results["bench"][span_name]
        hdr = (f"{'strategy':<24} {'final AUD':>12} {'profit':>11} {'ret':>9} "
               f"{'maxDD':>8} {'expo':>6} {'trades':>7} {'fees':>9}")
        print(hdr)
        print("-" * len(hdr))
        for name, r in sorted(span.items(), key=lambda kv: -kv[1]["final_aud"]):
            print(f"{name:<24} {r['final_aud']:>12,.2f} {r['profit_aud']:>11,.2f} "
                  f"{r['return_pct']:>8.2f}% {r['max_dd_pct']:>7.2f}% {r['exposure_pct']:>5.1f}% "
                  f"{r['trades']:>7} {r['fees_aud']:>9,.2f}")
        bh = bench["buy_hold"]
        print(f"{'[bench] buy_hold':<24} {bh['final_aud']:>12,.2f} {bh['profit_aud']:>11,.2f} "
              f"{bh['return_pct']:>8.2f}% {bh['max_dd_pct']:>7.2f}% {bh['exposure_pct']:>5.1f}% "
              f"{bh['trades']:>7} {bh['fees_aud']:>9,.2f}")
        print()

    first = next(iter(spans_idx))
    print(f"=== DCA allocation rules ({first} span; budget fully deployed unless noted) ===")
    dhdr = (f"{'rule':<22} {'final AUD':>12} {'ret':>9} {'maxDD':>8} {'deployed':>11} {'trades':>7}")
    print(dhdr)
    print("-" * len(dhdr))
    for name, r in sorted(results["dca"][first].items(), key=lambda kv: -kv[1]["final_aud"]):
        print(f"{name:<22} {r['final_aud']:>12,.2f} {r['return_pct']:>8.2f}% "
              f"{r['max_dd_pct']:>7.2f}% {r.get('deployed_aud', 0):>11,.2f} {r['trades']:>7}")
    print()

    if results["stops"].get(first):
        print(f"=== stop-loss overlays ({first} span): best stop variant per family ===")
        best: dict[str, tuple[str, dict]] = {}
        for key, r in results["stops"][first].items():
            base_name = key.split("__")[0]
            fam = _family_of(base_name)
            if fam not in best or r["final_aud"] > best[fam][1]["final_aud"]:
                best[fam] = (key, r)
        for fam, (key, r) in sorted(best.items()):
            print(f"  {fam:<22} best={key:<34} final={r['final_aud']:>12,.2f} "
                  f"ret={r['return_pct']:>8.2f}% maxDD={r['max_dd_pct']:>7.2f}%")
        print()

    if "validation" in results:
        print("=== out-of-sample selection guard (70/30 split) ===")
        for span_name, fams in results["validation"].items():
            print(f"  [{span_name}]")
            for fam, v in fams.items():
                if fam.startswith("_"):
                    continue
                flag = "OK " if v["picked_beats_canonical_oos"] else "FAIL"
                print(f"    {flag} {fam:<22} picked={v['picked_in_sample']:<22} "
                      f"IS={v['picked_in_sample_return_pct']:>9.2f}%  "
                      f"OOS={v['picked_oos_return_pct']:>9.2f}%  "
                      f"(canonical OOS={v['canonical_oos_return_pct']:>9.2f}%)")
            bh_key = "_buy_hold_oos_return_pct"
            if bh_key in fams:
                print(f"    buy&hold OOS on same tail: {fams[bh_key]:.2f}%")
        print()


def append_history(results):
    meta = results["meta"]
    winners = {}
    detail = {}
    for span_name, span in results["spans"].items():
        top = max(span.items(), key=lambda kv: kv[1]["final_aud"])
        winners[span_name] = {"strategy": top[0], "final_aud": top[1]["final_aud"],
                              "return_pct": top[1]["return_pct"]}
        # schema v2 (2026-12-22, issue #3): winner risk/turnover detail
        detail[span_name] = {"max_dd_pct": top[1].get("max_dd_pct"),
                             "trades": top[1].get("trades"),
                             "fees_aud": top[1].get("fees_aud"),
                             "n_entries": len(span)}
    row = {
        "run_at": meta["run_at"],
        "data_range": meta["data_range"],
        "n_strategies": meta["n_strategies"],
        "winners_by_final_aud": winners,
        # --- schema v2 additions (2026-12-22, issue #3): additive; v1 rows
        # keep their shape and readers of the v1 keys are unaffected ---
        "history_schema": 2,
        "dataset": {"n_days": meta.get("n_days"),
                    "data_fetched_at": meta.get("data_fetched_at"),
                    "data_source": meta.get("data_source")},
        "model": meta.get("model"),
        "winner_detail": detail,
    }
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with HISTORY.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Strategy-lab campaign runner")
    ap.add_argument("--spans", default="10,5,3,1", help="comma-separated trailing years")
    ap.add_argument("--no-stops", action="store_true", help="skip the stop-loss grid")
    ap.add_argument("--validate", action="store_true", help="run the OOS selection guard")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="results JSON path")
    ap.add_argument("--no-custom", action="store_true", help="ignore custom/ strategies")
    args = ap.parse_args()

    spans_years = tuple(int(s) for s in args.spans.split(",") if s.strip())
    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days, spans_years)
    strategies = reg.all_signal_strategies(include_custom=not args.no_custom)

    results = {
        "meta": {
            "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "data_source": doc.get("source"),
            "data_fetched_at": doc.get("fetched_at"),
            "data_range": [days[0], days[-1]],
            "n_days": len(closes),
            "model": {
                "fee_per_side": eng.FEE,
                "fill": "same-day close",
                "start_aud": eng.START,
                "long_only": True,
                "sizing": "target-weight rebalancing (signals); budget-deploy (DCA)",
            },
            "spans": {k: [days[a], days[b - 1], b - a] for k, (a, b) in spans_idx.items()},
            "n_strategies": len([s for s in strategies.values() if s.get("build")]),
        },
    }

    results.update(run_campaign(closes, days, spans_idx, strategies,
                                use_stops=not args.no_stops))

    err = strategies.get("__errors__")
    if err:
        results["custom_errors"] = err["hypothesis"]

    if args.validate:
        results["validation"] = validate_oos(closes, spans_idx, strategies)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    append_history(results)

    print_report(results, days, spans_idx)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()