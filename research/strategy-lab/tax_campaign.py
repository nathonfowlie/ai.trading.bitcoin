"""Taxed campaign pass — the ranking pool x spans under the tax overlay.

Additive to campaign.py: NEVER writes campaign.json or history.jsonl.
Writes results/campaign_tax.json. Pre-tax metrics are recomputed with the
canonical lab_engine.evaluate on the same frozen data (self-contained) and
cross-checked against results/campaign.json when the data fingerprint
matches (range + day count).

Usage:
    python research/strategy-lab/tax_campaign.py            # full pass
    python research/strategy-lab/tax_campaign.py --rate 0.47
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import lab_engine as eng          # noqa: E402
import strategies as reg          # noqa: E402
import tax_engine as tax          # noqa: E402

OUT = HERE / "results" / "campaign_tax.json"
CAMPAIGN = HERE / "results" / "campaign.json"


def main():
    ap = argparse.ArgumentParser(description="taxed campaign pass")
    ap.add_argument("--rate", type=float, default=tax.TAX_RATE,
                    help="marginal tax rate (default 0.47 = top bracket + Medicare)")
    ap.add_argument("--spans", default="10,5,3,1")
    args = ap.parse_args()

    days, closes, doc = eng.load_data()
    spans_years = tuple(int(s) for s in args.spans.split(",") if s.strip())
    spans_idx = eng.span_indices(days, spans_years)
    strat = reg.all_signal_strategies(include_custom=True)

    # pool = the campaign.json report pool (authoritative for ranking)
    pool, camp, fp_match = None, None, None
    if CAMPAIGN.exists():
        camp = json.loads(CAMPAIGN.read_text(encoding="utf-8"))
        d = camp.get("spans", {}).get(f"{max(spans_years)}y")
        if isinstance(d, dict):
            pool = sorted(d.keys())
        elif isinstance(d, list):
            pool = sorted(e["name"] for e in d)
        cm = camp.get("meta", {})
        fp_match = (cm.get("data_range") == [days[0], days[-1]]
                    and cm.get("n_days") == len(closes))
    if pool is None:
        pool = sorted(k for k, v in strat.items() if v.get("build"))

    results: dict = {"spans": {}}
    skipped = []
    for span_name, (a, b) in spans_idx.items():
        span_res = {}
        for name in pool:
            spec = strat.get(name)
            if spec is not None and spec.get("build") is not None:
                pos = spec["build"](closes, a)
            elif name == "buy_hold":
                pos = reg.pos_buy_hold(len(closes))
            else:
                skipped.append(f"{span_name}:{name}")
                continue
            pre = eng.evaluate(pos, closes, a, b)
            sim = tax.simulate_taxed(pos, closes, days, a, b, tax_rate=args.rate)
            tm = tax.taxed_metrics(sim, pos[a:b], pre)
            span_res[name] = {**pre, **tm}
        results["spans"][span_name] = span_res

    results["meta"] = {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_range": [days[0], days[-1]],
        "n_days": len(closes),
        "data_fetched_at": doc.get("fetched_at"),
        "pool_size": len(pool),
        "skipped": skipped,
        "campaign_fingerprint_match": fp_match,
        "tax_model": {
            "rate": args.rate,
            "rate_basis": "45% top marginal + 2% Medicare levy",
            "cgt_discount": ("none — owner direction 2026-12-21. Law note: the 50% "
                             "discount still applies to >=12-month holdings until "
                             "1 Jul 2027; trades here mostly hold <12 months, so "
                             "no discount applies anyway — conservative + uniform."),
            "losses": "capital losses offset gains; carried forward indefinitely; FY netting",
            "settlement": "last trading day of each completed FY; from cash; "
                          "forced BTC sale if short (gross-up iterated); residual = unpaid liability",
            "window_end": "open position deemed closed at final close; final partial FY taxed with it",
            "cost_base": "FIFO; acquisition fees enter cost base; disposal fees reduce proceeds",
            "not_modelled": "30% minimum tax / indexation (starts 1 Jul 2027, after dataset); "
                            "state-specific levies; tax deferral benefits of unrealised gains beyond the deemed exit",
        },
        "pretax_model": (camp or {}).get("meta", {}).get("model"),
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # ---- summary ----
    print(f"tax pass: rate {args.rate:.0%} | pool {len(pool)} | "
          f"data {days[0]}..{days[-1]} ({len(closes)} days) | "
          f"campaign fingerprint match: {fp_match}\n")
    for span_name in spans_idx:
        span = results["spans"][span_name]
        pre_rank = {n: i for i, (n, _) in enumerate(
            sorted(span.items(), key=lambda kv: -kv[1]["final_aud"]), 1)}
        post = sorted(span.items(), key=lambda kv: -kv[1]["final_aud_after_tax_realised"])
        print(f"=== {span_name}: top 10 by AFTER-TAX realised final AUD ===")
        for i, (n, r) in enumerate(post[:10], 1):
            delta = pre_rank[n] - i
            arrow = f"({'+' if delta > 0 else ''}{delta})" if delta else "(=)"
            bh = " [B&H]" if n == "buy_hold" else ""
            print(f"  {i:>2}. {n:<26} pre {r['final_aud']:>12,.0f} -> "
                  f"post {r['final_aud_after_tax_realised']:>12,.0f}  "
                  f"tax {r['total_tax_aud']:>10,.0f}  rank {arrow}{bh}")
        bh = span.get("buy_hold")
        if bh:
            print(f"  [B&H rank pre #{pre_rank['buy_hold']} -> "
                  f"post #{[n for n, _ in post].index('buy_hold') + 1}]  "
                  f"pre {bh['final_aud']:,.0f} -> post "
                  f"{bh['final_aud_after_tax_realised']:,.0f} "
                  f"(tax {bh['total_tax_aud']:,.0f})")
        print()
    if skipped:
        print("SKIPPED (not in strategy registry):", ", ".join(skipped[:10]))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
