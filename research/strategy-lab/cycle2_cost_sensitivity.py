"""Cycle-2 item 3: winner cost sensitivity (LABELED DEVIATION STUDY).

Ledger: results/search_space.json -> cycle2.items[winner_cost_sensitivity].
Fees fixed BEFORE any run: {0.3%, 0.5%, 1.0%} per side.

DEVIATION LABEL: this study varies the fee assumption away from the frozen
model (0.5%/side, per mission rules). The frozen model stays canonical for
every claim in this report; the numbers below are explicitly a deviation
study and change nothing else.

Pre-specified robustness rule (fixed before any run):
  The winner (sma100_filter) is cost-robust iff its strict 10y-tail RA
  stays positive at 1.0%/side.
  (RA = return_pct - 0.5*|max_dd_pct| on the untouched 30% tail of the 10y
  span, 70/30 split at a10 + int((b10-a10)*0.7) - the program's only strict
  alpha test, identical convention to cycle2_param_sensitivity.py.)

Span coverage: all four spans (10y/5y/3y/1y) at every fee level, plus
buy & hold at every fee level as reference. The 0.5% row must reproduce
item 2's window-100 numbers exactly - a built-in harness consistency check.

Writes results/cycle2/winner_cost_sensitivity.json. Pure stdlib.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab_engine as eng
import strategies as reg
from strategies import _pos_sma_filter

FEES = [0.003, 0.005, 0.01]  # pre-specified - fixed before any run
FROZEN_FEE = 0.005
WINNER = "sma100_filter"


def block(pos, closes, spans_idx, days, fee):
    """Full-span + strict-tail evaluation of one position series at one fee."""
    out = {"spans": {}}
    for span_name, (a, b) in spans_idx.items():
        sim = eng.simulate_bounded(pos, closes, a, b, fee=fee)
        m = eng.metrics(sim, pos[a:b])
        out["spans"][span_name] = {
            "final_aud": m["final_aud"],
            "return_pct": m["return_pct"],
            "max_dd_pct": m["max_dd_pct"],
            "exposure_pct": m["exposure_pct"],
            "trades": m["trades"],
            "fees_aud": m["fees_aud"],
        }
    a10, b10 = spans_idx["10y"]
    split = a10 + int((b10 - a10) * 0.7)
    sim = eng.simulate_bounded(pos, closes, split, b10, fee=fee)
    t = eng.metrics(sim, pos[split:b10])
    out["strict_10y_tail"] = {
        "split_date": days[split],
        "return_pct": t["return_pct"],
        "max_dd_pct": t["max_dd_pct"],
        "risk_adjusted": round(eng.risk_adjusted(t), 2),
        "exposure_pct": t["exposure_pct"],
        "trades": t["trades"],
        "fees_aud": t["fees_aud"],
        "final_aud": t["final_aud"],
    }
    return out


def main() -> None:
    days, closes, doc = eng.load_data()
    n = len(closes)
    spans_idx = eng.span_indices(days)
    pos = _pos_sma_filter(closes, 100)
    bh = reg.pos_buy_hold(n)

    out = {
        "item": "winner_cost_sensitivity",
        "deviation_study": True,
        "note": ("LABELED DEVIATION STUDY - the frozen model (0.5%/side) "
                 "remains canonical for all claims; fee deviations are "
                 "reported explicitly per mission."),
        "fees_prespecified": FEES,
        "fixed_before_any_run": True,
        "winner": WINNER,
        "frozen_fee_per_side": FROZEN_FEE,
        "model": {"start_aud": eng.START, "fill": "same-day close",
                  "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": n,
                 "fetched_at": doc.get("fetched_at")},
        "winner_by_fee": {},
        "buy_and_hold_by_fee": {},
    }
    for fee in FEES:
        key = f"{fee:.3f}"
        out["winner_by_fee"][key] = block(pos, closes, spans_idx, days, fee)
        out["buy_and_hold_by_fee"][key] = block(bh, closes, spans_idx, days, fee)

    # ---- pre-specified robustness rule ----
    tail_ra = {f"{fee:.3f}": out["winner_by_fee"][f"{fee:.3f}"]
               ["strict_10y_tail"]["risk_adjusted"] for fee in FEES}
    verdict = "cost-robust" if tail_ra["0.010"] > 0.0 else "FRAGILE"
    out["robustness_rule"] = {
        "rule": ("winner is cost-robust iff its strict 10y-tail RA stays "
                 "positive at 1.0%/side"),
        "winner_strict_tail_ra_by_fee": tail_ra,
        "verdict": verdict,
    }

    out_dir = HERE / "results" / "cycle2"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "winner_cost_sensitivity.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    # ---- compact console report ----
    print(f"data: {days[0]}..{days[-1]} ({n} bars)  fetched {doc.get('fetched_at')}")
    print(f"fees (pre-specified): {FEES}  winner: {WINNER}\n")
    hdr = (f"{'fee':>6} {'10y_ret':>9} {'5y_ret':>8} {'3y_ret':>8} {'1y_ret':>8} "
           f"{'tail_ret':>9} {'tail_DD':>8} {'tail_RA':>8} {'tail_fees':>10}")
    print(hdr)
    print("-" * len(hdr))
    for fee in FEES:
        e = out["winner_by_fee"][f"{fee:.3f}"]
        s, t = e["spans"], e["strict_10y_tail"]
        print(f"{fee*100:>5.1f}% {s['10y']['return_pct']:>8.1f}% {s['5y']['return_pct']:>7.1f}% "
              f"{s['3y']['return_pct']:>7.1f}% {s['1y']['return_pct']:>7.1f}% "
              f"{t['return_pct']:>8.1f}% {t['max_dd_pct']:>7.1f}% "
              f"{t['risk_adjusted']:>8.2f} {t['fees_aud']:>10,.0f}")
    print("buy & hold reference:")
    for fee in FEES:
        e = out["buy_and_hold_by_fee"][f"{fee:.3f}"]
        t = e["strict_10y_tail"]
        print(f"  {fee*100:>4.1f}%  tail RA {t['risk_adjusted']:>7.2f}  "
              f"tail ret {t['return_pct']:>7.1f}%")
    print(f"\nrule: strict-tail RA positive at 1.0%/side -> "
          f"{out['robustness_rule']['winner_strict_tail_ra_by_fee']['0.010']}")
    print(f"VERDICT: {verdict.upper()}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()