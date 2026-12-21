"""Cycle-4 item 1 FOLLOW-UP: clean head/tail weekday validation (pre-specified).

Ledger: results/search_space.json -> cycle4.items[weekday_bar_shape].
result.followup_prespecified (fixed BEFORE this run):

  "clean head/tail weekday selection: weak-weekday set from the 10y span's
   first 70% only, then evaluate on the untouched 30% tail vs sma100_filter;
   promote only if the same weekdays qualify AND the tail RA lead holds"

Motive: item 1's h4a_weekday_gate KEEP-FLAGGED owner-decision flag exists
because the weak-weekday set {Tue, Thu, Fri, Sat} was selected on FULL-SAMPLE
descriptives whose spans all include the tested OOS tails (in-sample gate
selection). This follow-up removes that concern: the gate rule is rebuilt
from head data only, then judged on the untouched tail.

PRE-SPECIFIED INTERPRETATION (documented before the run):
  * Head = first 70% of the 10y span: indices [a10, a10 + int(0.7*(b10-a10))).
  * Head weak-weekday rule: weekday W qualifies as weak iff W's POOLED mean
    daily close-to-close return over head bars only is negative. (The original
    rule needed 4 spans; head-only selection has one pooled sample - the
    direct reading of "weak-weekday set from the 10y span's first 70% only".)
  * Gate semantics: identical to item 1 (deferred entry; gates apply to
    entries only, never force exits; signal off -> exit).
  * Promotion rule (pre-specified): PROMOTE only if
      (a) the head-derived weak set EQUALS the full-sample set
          {Tue, Thu, Fri, Sat}, AND
      (b) the head-gate's strict 10y-tail RA > sma100_filter's strict-tail RA
          on the SAME untouched 30% tail (the tail RA lead holds).
    Otherwise record the outcome; the owner-decision flag resolves to
    NOT PROMOTED (evidence, no silent winner switch).
  * Span coverage: both series evaluated on all four spans (10y/5y/3y/1y)
    plus the strict 10y tail and per-span OOS tails (context, not judgment).
  * Wiring check: the sma100_filter baseline must reproduce cycle-2 item-2
    window-100 (results/cycle2/winner_param_sensitivity.json) to the cent.

Frozen model: 0.5%/side fee, close fills, long-only, 10,000 AUD start.
Dataset: campaign #4 (fetched 2026-12-20 22:00 AEDT, 3,653 bars) - pinned by
cycle-4 data_policy. Writes results/cycle4/weekday_followup.json. Stdlib only.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab_engine as eng
from strategies import _pos_sma_filter

SPAN_NAMES = ["10y", "5y", "3y", "1y"]
FULL_SAMPLE_WEAK = ["Tue", "Thu", "Fri", "Sat"]  # item-1 selection, on record


def _parse(ds: str) -> date:
    y, m, d = (int(p) for p in ds.split("-"))
    return date(y, m, d)


def gated_positions(sig, closes, gate_ok):
    """Deferred-entry gating (identical semantics to cycle-4 item 1)."""
    pos = [0.0] * len(closes)
    long = False
    for i in range(len(closes)):
        if sig[i] > 0 and (long or gate_ok(i)):
            pos[i] = 1.0
            long = True
        else:
            pos[i] = 0.0
            long = False
    return pos


def eval_series(pos, closes, days, spans_idx):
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
            "fees_aud": m["fees_aud"],
        }
        split = a + int((b - a) * 0.7)
        t = eng.evaluate(pos, closes, split, b)
        out["oos_tails"][name] = {
            "split_date": days[split],
            "return_pct": t["return_pct"],
            "max_dd_pct": t["max_dd_pct"],
            "risk_adjusted": round(eng.risk_adjusted(t), 2),
            "exposure_pct": t["exposure_pct"],
            "trades": t["trades"],
        }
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
    sig = _pos_sma_filter(closes, 100)

    a10, b10 = spans_idx["10y"]
    head_end = a10 + int((b10 - a10) * 0.7)  # first 70% of the 10y span
    tail_split = head_end                    # untouched tail = same split

    res = {
        "item": "weekday_bar_shape / followup clean head-tail",
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": len(closes),
                 "fetched_at": doc.get("fetched_at")},
        "prespecified": {
            "head": f"indices [{a10}, {head_end}) = first 70% of 10y span "
                    f"({days[a10]}..{days[head_end - 1]}); untouched tail "
                    f"[{head_end}, {b10}) from {days[head_end]}",
            "head_rule": "weekday weak iff pooled mean daily close-to-close "
                         "return over head bars only is negative",
            "promotion_rule": "PROMOTE iff head weak set == {Tue, Thu, Fri, "
                              "Sat} AND head-gate strict 10y-tail RA > "
                              "baseline strict-tail RA on the same tail",
        },
    }

    # ---- head-only weekday descriptives + weak set ----
    wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    sums = [0.0] * 7
    cnts = [0] * 7
    for i in range(a10 + 1, head_end):
        r = closes[i] / closes[i - 1] - 1.0
        w = _parse(days[i]).weekday()
        sums[w] += r
        cnts[w] += 1
    head_means = {wd_names[w]: round(100 * sums[w] / cnts[w], 4)
                  for w in range(7)}
    head_weak = [wd_names[w] for w in range(7)
                 if sums[w] / cnts[w] < 0]
    res["head_weekday_mean_pct"] = head_means
    res["head_n_per_weekday"] = {wd_names[w]: cnts[w] for w in range(7)}
    res["head_weak_weekdays"] = head_weak
    res["full_sample_weak_weekdays"] = FULL_SAMPLE_WEAK
    same_set = sorted(head_weak) == sorted(FULL_SAMPLE_WEAK)
    res["condition_a_same_set"] = same_set

    # ---- baseline + head-gate evaluation (all 4 spans + tails) ----
    res["variants"] = {"sma100_filter": eval_series(sig, closes, days, spans_idx)}
    weak_idx = {wd_names.index(w) for w in head_weak}
    g = gated_positions(sig, closes,
                        lambda i: _parse(days[i]).weekday() not in weak_idx)
    res["variants"]["h4a_head_gate"] = eval_series(g, closes, days, spans_idx)
    res["variants"]["h4a_head_gate"]["gated_weekdays"] = head_weak

    # ---- wiring check vs cycle-2 item-2 window-100 (must match to the cent) ----
    item2 = json.loads((HERE / "results" / "cycle2" / "winner_param_sensitivity.json")
                       .read_text(encoding="utf-8"))
    wiring_ok = True
    for span in SPAN_NAMES:
        x = res["variants"]["sma100_filter"]["spans"][span]
        y = item2["windows"]["100"]["spans"][span]
        for k in ("final_aud", "return_pct", "max_dd_pct"):
            if abs(x[k] - y[k]) > 1e-9:
                wiring_ok = False
    st_x = res["variants"]["sma100_filter"]["strict_10y_tail"]
    st_y = item2["windows"]["100"]["strict_10y_tail"]
    for k in ("return_pct", "max_dd_pct", "risk_adjusted"):
        if abs(st_x[k] - st_y[k]) > 1e-9:
            wiring_ok = False
    res["wiring_check_vs_item2_window100"] = wiring_ok

    # ---- promotion rule (pre-specified) ----
    base_ra = res["variants"]["sma100_filter"]["strict_10y_tail"]["risk_adjusted"]
    gate_ra = res["variants"]["h4a_head_gate"]["strict_10y_tail"]["risk_adjusted"]
    cond_b = gate_ra > base_ra
    promoted = same_set and cond_b
    res["promotion"] = {
        "condition_a_same_set": same_set,
        "condition_b_tail_ra_lead_holds": cond_b,
        "baseline_strict_tail_ra": base_ra,
        "head_gate_strict_tail_ra": gate_ra,
        "ra_delta": round(gate_ra - base_ra, 2),
        "promoted": promoted,
        "outcome": ("PROMOTED" if promoted else
                    "NOT PROMOTED - owner-decision flag resolves against "
                    "promotion on clean head/tail evidence"),
    }

    out_path = HERE / "results" / "cycle4" / "weekday_followup.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")

    # ---- console report ----
    print(f"data: {days[0]}..{days[-1]} ({len(closes)} bars)  "
          f"fetched {doc.get('fetched_at')}")
    print(f"head = {days[a10]}..{days[head_end - 1]} "
          f"({head_end - a10} bars); tail split {days[tail_split]}")
    print(f"wiring check vs item-2 window-100: {'OK' if wiring_ok else 'MISMATCH'}\n")
    print("head-only weekday mean daily return (%):")
    for w in wd_names:
        mark = " WEAK" if w in head_weak else ""
        print(f"  {w}: {head_means[w]:+.3f}  (n={res['head_n_per_weekday'][w]}){mark}")
    print(f"head weak set: {head_weak}  vs full-sample {FULL_SAMPLE_WEAK}  "
          f"-> same set: {same_set}\n")
    hdr = (f"{'variant':<16} {'10y_ret':>9} {'10y_DD':>7} {'tail_RA':>8} "
           f"{'tail_ret':>9} {'tail_exp':>8} {'tail_tr':>7}")
    print(hdr)
    print("-" * len(hdr))
    for name, e in res["variants"].items():
        s, t = e["spans"]["10y"], e["strict_10y_tail"]
        print(f"{name:<16} {s['return_pct']:>8.1f}% {s['max_dd_pct']:>6.1f}% "
              f"{t['risk_adjusted']:>8.2f} {t['return_pct']:>8.1f}% "
              f"{t['exposure_pct']:>7.1f}% {t['trades']:>7}")
    print(f"\npromotion: cond_a(same set)={same_set}  "
          f"cond_b(tail RA {gate_ra} > {base_ra})={cond_b}  -> "
          f"{'PROMOTED' if promoted else 'NOT PROMOTED'}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()