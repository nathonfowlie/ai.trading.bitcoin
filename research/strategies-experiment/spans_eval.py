"""5y / 3y / 1y side-by-side comparison — same 14 strategy families + DCA.

Reuses the exact discipline of expanded_eval.py and dca_variants.py: identical
data (10y daily BTC-AUD closes), identical fee/fill model (0.5%/side, same-day
close fills, long-only, 10,000 AUD start), identical pre-specified textbook
parameters.

The only change is the evaluation span: instead of full-10y / last-365d /
walk-forward, this reports the trailing 5-year, 3-year and 1-year windows,
anchored to the calendar (last date minus N years), so each column is a clean
"N years of history" view. Position series stay causal over the full history,
so indicators are already warmed up at each span start.

Two tables per span:
  1. the 14 signal families (all-in/all-cash sizing, like expanded_eval)
  2. the DCA block — the bot's literal 13 AUD/day rule, the value-averaging
     rule (w = 1/price, normalized to deploy exactly the 10k budget), and the
     buy&hold / cash benchmarks (like dca_variants).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from expanded_eval import build_series, evaluate
from dca_variants import run_bot_dca, run_buy_hold, run_cash, run_weighted, w_value

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "btc-aud-daily-10y.json"
OUT = HERE / "spans-eval" / "results.json"

SPANS = (5, 3, 1)  # trailing years


def _parse(ds: str) -> date:
    y, m, d = (int(p) for p in ds.split("-"))
    return date(y, m, d)


def first_index_on_or_after(days: list[str], target: date) -> int:
    for i, ds in enumerate(days):
        if _parse(ds) >= target:
            return i
    return 0


def main():
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    days, closes = doc["days"], doc["closes"]
    n = len(closes)
    last = _parse(days[-1])

    span_idx = {}
    for yrs in SPANS:
        target = date(last.year - yrs, last.month, last.day)
        span_idx[f"{yrs}y"] = first_index_on_or_after(days, target)

    results = {
        "data_source": doc.get("source"),
        "fetched_at": doc.get("fetched_at"),
        "model": {
            "fee_per_side": 0.005,
            "fill": "same-day close",
            "sizing": "all-in/all-cash for signals; DCA per dca_variants",
            "start_aud": 10000.0,
            "long_only": True,
        },
        "spans": {k: [days[i], days[-1], n - i] for k, i in span_idx.items()},
    }

    for yrs in SPANS:
        key = f"{yrs}y"
        a = span_idx[key]
        b = n
        # --- signal families ---
        series = build_series(closes, n, a)
        results[key] = {name: evaluate(s, closes, a) for name, s in series.items()}
        # --- DCA block ---
        results[f"{key}_dca"] = {
            "bot_dca_13_day": run_bot_dca(closes, a, b),
            "value_avg": run_weighted(w_value(closes, a, b), closes, a, b),
            "buy_hold": run_buy_hold(closes, a, b),
            "cash": run_cash(),
        }

    # ---- table 1: side-by-side families ----
    names = list(results["5y"].keys())
    print(f"data: {days[0]} .. {days[-1]} ({n} days)\n")
    for yrs in SPANS:
        s = results["spans"][f"{yrs}y"]
        print(f"  {yrs}y span: {s[0]} .. {s[1]}  ({s[2]} trading days)")
    print()

    hdr = (f"{'strategy':<22} "
           f"{'5y ret':>9} {'5y DD':>8} "
           f"{'3y ret':>9} {'3y DD':>8} "
           f"{'1y ret':>9} {'1y DD':>8}")
    print("SIGNAL FAMILIES (all-in/all-cash, 0.5%/side, 10k start)")
    print(hdr)
    print("-" * len(hdr))
    order = sorted(names, key=lambda nm: -results["5y"][nm]["final_aud"])
    for nm in order:
        r5, r3, r1 = results["5y"][nm], results["3y"][nm], results["1y"][nm]
        print(f"{nm:<22} "
              f"{r5['return_pct']:>8.2f}% {r5['max_dd_pct']:>7.2f}% "
              f"{r3['return_pct']:>8.2f}% {r3['max_dd_pct']:>7.2f}% "
              f"{r1['return_pct']:>8.2f}% {r1['max_dd_pct']:>7.2f}%")

    # ---- table 2: DCA block ----
    print()
    dnames = ["bot_dca_13_day", "value_avg", "buy_hold", "cash"]
    dhdr = (f"{'DCA / benchmark':<18} "
            f"{'5y ret':>9} {'5y DD':>8} "
            f"{'3y ret':>9} {'3y DD':>8} "
            f"{'1y ret':>9} {'1y DD':>8}")
    print("DCA BLOCK (10k budget; bot rule 13 AUD/day until cash runs out)")
    print(dhdr)
    print("-" * len(dhdr))
    for nm in dnames:
        r5 = results["5y_dca"][nm]
        r3 = results["3y_dca"][nm]
        r1 = results["1y_dca"][nm]
        print(f"{nm:<18} "
              f"{r5['return_pct']:>8.2f}% {r5['max_dd_pct']:>7.2f}% "
              f"{r3['return_pct']:>8.2f}% {r3['max_dd_pct']:>7.2f}% "
              f"{r1['return_pct']:>8.2f}% {r1['max_dd_pct']:>7.2f}%")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
