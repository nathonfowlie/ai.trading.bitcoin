"""Cycle-4 item 1: weekday gating + daily-bar-shape filters on sma100_filter.

Ledger: results/search_space.json -> cycle4.items[weekday_bar_shape].
Hypotheses + falsifier pre-specified in the ledger BEFORE any run:

  H4a: skip entries on historically weak weekdays improves strict-tail RA
       vs ungated sma100_filter. Gate rule (pre-specified, no grid): skip
       entries on weekday W only if W's mean daily return is negative in
       >= 3/4 spans; if no weekday qualifies, H4a is a recorded NULL result.
  H4b: daily-bar-shape filters on sma100_filter entries (CLV >= 0.5 on the
       entry bar; skip entries after |overnight gap| > 2%), no tuning.

  Falsifier (pre-specified): variant REJECT unless it wins >= 3/4
  strict-tail OOS RA comparisons vs sma100_filter on the same dataset.
  Single-span wins are leaderboard facts, not evidence. Record trade
  counts + fee drag.

DATA CONSTRAINTS (frozen dataset has days + closes ONLY — no OHLC):
  * CLV = ((close-low)-(high-close))/(high-low) needs high/low ->
    NOT COMPUTABLE on the frozen dataset. Recorded, not faked.
  * True overnight gap needs the day's open -> NOT COMPUTABLE. The
    closest causal proxy is the close-to-close daily return; the gap
    variant is evaluated as |close-to-close return| > 2% entry skip and
    labelled a PROXY (explicit deviation from the hypothesis wording,
    forced by the frozen data; the frozen model itself is unchanged).

GATE SEMANTICS (documented before the run): deferred entry. While flat,
enter on the first day where the raw sma100 signal is 1 AND the gate
passes; while long, hold (gates apply to entries only, never force
exits); signal off -> exit. Day 0 (no prior close) passes the gap proxy
(cannot be computed).

Evaluation (frozen protocol: 0.5%/side fee, close fills, long-only,
10,000 AUD start) on the campaign-#4 dataset (3,653 bars, fetched
2026-12-20 22:00 AEDT — cycle-4 data_policy pins this dataset):
  * every variant on all four spans (10y/5y/3y/1y) + strict 10y tail
    (70/30 of the 10y span) + per-span OOS 70/30 tails
  * wiring check: the sma100_filter row must reproduce cycle-2 item-2
    window-100 (results/cycle2/winner_param_sensitivity.json) to the cent.

Writes results/cycle4/weekday_bar_shape.json. Pure stdlib.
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
GAP_THRESHOLD = 0.02          # pre-specified single threshold, no tuning
WEAK_SPAN_QUORUM = 3          # negative mean in >= 3/4 spans -> weak weekday
NONVACUOUS_EXPOSURE_PCT = 5.0  # flat-position wins do not count (pitfalls)


def _parse(ds: str) -> date:
    y, m, d = (int(p) for p in ds.split("-"))
    return date(y, m, d)


def weekday_stats(days, closes, spans_idx):
    """Mean daily close-to-close return by weekday (0=Mon..6=Sun), per span."""
    wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    out = {}
    for span in SPAN_NAMES:
        a, b = spans_idx[span]
        sums = [0.0] * 7
        cnts = [0] * 7
        for i in range(a + 1, b):
            r = closes[i] / closes[i - 1] - 1.0
            w = _parse(days[i]).weekday()
            sums[w] += r
            cnts[w] += 1
        out[span] = {
            wd_names[w]: {
                "mean_daily_return_pct": round(100 * sums[w] / cnts[w], 4) if cnts[w] else None,
                "n": cnts[w],
            } for w in range(7)
        }
    return out, wd_names


def gated_positions(sig, closes, gate_ok):
    """Deferred-entry gating: enter only on gate-pass days while flat."""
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
            "final_aud": t["final_aud"],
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

    res = {
        "item": "weekday_bar_shape",
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": len(closes),
                 "fetched_at": doc.get("fetched_at")},
        "gate_semantics": ("deferred entry: while flat, enter on the first "
                           "day where the raw sma100 signal is 1 AND the gate "
                           "passes; gates apply to entries only, never force "
                           "exits; signal off -> exit"),
        "variants": {},
    }

    # ---- H4a descriptive: mean daily return by weekday, all 4 spans ----
    wd_stats, wd_names = weekday_stats(days, closes, spans_idx)
    res["h4a_weekday_descriptives"] = wd_stats
    weak = []
    for w in range(7):
        neg = sum(1 for s in SPAN_NAMES
                  if wd_stats[s][wd_names[w]]["mean_daily_return_pct"] < 0)
        if neg >= WEAK_SPAN_QUORUM:
            weak.append(wd_names[w])
    res["h4a_weak_weekdays"] = weak
    res["h4a_rule"] = (f"skip entries on weekday W iff W's mean daily return "
                       f"is negative in >= {WEAK_SPAN_QUORUM}/4 spans")
    res["h4a_multiplicity_caveat"] = ("7 weekdays x 4 spans of descriptive "
                                      "stats; no multiplicity correction — "
                                      "a descriptive screen, not a tuned edge")

    # ---- H4b computability record (frozen dataset: days + closes only) ----
    res["h4b_computability"] = {
        "clv_ge_0.5": ("NOT COMPUTABLE — CLV needs high/low; the frozen "
                       "dataset carries days + closes only. Recorded, not "
                       "faked; no substitute invented."),
        "overnight_gap_2pct": ("PROXY — true overnight gap needs the day's "
                               "open (absent). Evaluated as close-to-close "
                               "|daily return| > 2% entry skip; labelled a "
                               "proxy deviation forced by the frozen data. "
                               "Day 0 passes (no prior close)."),
    }

    # ---- build + evaluate variants ----
    res["variants"]["sma100_filter"] = eval_series(sig, closes, days, spans_idx)

    if weak:
        weak_idx = {wd_names.index(w) for w in weak}
        g_wd = gated_positions(sig, closes, lambda i: _parse(days[i]).weekday() not in weak_idx)
        res["variants"]["h4a_weekday_gate"] = eval_series(g_wd, closes, days, spans_idx)
        res["variants"]["h4a_weekday_gate"]["gated_weekdays"] = weak
    else:
        res["h4a_result"] = ("NULL — no weekday has a negative mean daily "
                             "return in >= 3/4 spans; H4a gate does not bind "
                             "(recorded null result, no variant run)")

    g_gap = gated_positions(sig, closes, lambda i: i == 0 or
                            abs(closes[i] / closes[i - 1] - 1.0) <= GAP_THRESHOLD)
    res["variants"]["h4b_gap2pct_proxy"] = eval_series(g_gap, closes, days, spans_idx)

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

    # ---- falsifier rule (pre-specified): >= 3/4 non-vacuous OOS RA wins ----
    base = res["variants"]["sma100_filter"]
    verdicts: dict[str, dict] = {}
    for name, e in res["variants"].items():
        if name == "sma100_filter":
            continue
        wins, detail = 0, {}
        for span in SPAN_NAMES:
            cr = e["oos_tails"][span]["risk_adjusted"]
            br = base["oos_tails"][span]["risk_adjusted"]
            exp = e["oos_tails"][span]["exposure_pct"]
            win = cr > br
            nonvac = exp >= NONVACUOUS_EXPOSURE_PCT
            detail[span] = {"variant_ra": cr, "baseline_ra": br, "win": win,
                            "exposure_pct": exp, "non_vacuous": nonvac}
            if win and nonvac:
                wins += 1
        st_delta = round(e["strict_10y_tail"]["risk_adjusted"]
                         - base["strict_10y_tail"]["risk_adjusted"], 2)
        verdicts[name] = {
            "oos_ra_wins": f"{wins}/4",
            "oos_detail": detail,
            "strict_10y_tail_ra": e["strict_10y_tail"]["risk_adjusted"],
            "strict_10y_tail_ra_delta_vs_baseline": st_delta,
            "verdict": "KEEP" if wins >= 3 else "REJECT",
        }
    res["falsifier_rule"] = {
        "quote": ("Variant REJECT unless it wins >= 3/4 strict-tail OOS RA "
                  "comparisons vs sma100_filter on the same dataset."),
        "interpretation": ("the four comparisons are the four per-span OOS "
                           "70/30 tails (program convention); the strict 10y "
                           "tail RA delta is reported alongside"),
        "nonvacuous_exposure_pct": NONVACUOUS_EXPOSURE_PCT,
        "verdicts": verdicts,
    }

    out_path = HERE / "results" / "cycle4" / "weekday_bar_shape.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")

    # ---- compact console report ----
    print(f"data: {days[0]}..{days[-1]} ({len(closes)} bars)  fetched {doc.get('fetched_at')}")
    print(f"wiring check vs item-2 window-100: {'OK' if wiring_ok else 'MISMATCH'}\n")
    print("H4a descriptives — mean daily return by weekday (%):")
    hdr = "span   " + "".join(f"{w:>9}" for w in wd_names)
    print(hdr)
    for s in SPAN_NAMES:
        row = f"{s:<6} " + "".join(f"{wd_stats[s][w]['mean_daily_return_pct']:>9.3f}" for w in wd_names)
        print(row)
    print(f"weak weekdays (negative mean in >=3/4 spans): {weak or 'NONE -> H4a null'}\n")
    hdr2 = (f"{'variant':<22} {'10y_ret':>9} {'5y_ret':>8} {'3y_ret':>8} {'1y_ret':>7} "
            f"{'10y_DD':>7} {'tail_RA':>8} {'tail_ret':>9} {'tail_exp':>8} {'10y_fees':>10}")
    print(hdr2)
    print("-" * len(hdr2))
    for name, e in res["variants"].items():
        s, t = e["spans"], e["strict_10y_tail"]
        print(f"{name:<22} {s['10y']['return_pct']:>8.1f}% {s['5y']['return_pct']:>7.1f}% "
              f"{s['3y']['return_pct']:>7.1f}% {s['1y']['return_pct']:>6.1f}% "
              f"{s['10y']['max_dd_pct']:>6.1f}% {t['risk_adjusted']:>8.2f} "
              f"{t['return_pct']:>8.1f}% {t['exposure_pct']:>7.1f}% "
              f"{s['10y']['fees_aud']:>10.0f}")
    print()
    for name, v in verdicts.items():
        print(f"{name}: OOS RA wins {v['oos_ra_wins']}  strict-tail RA "
              f"{v['strict_10y_tail_ra']} (delta {v['strict_10y_tail_ra_delta_vs_baseline']:+.2f})"
              f"  -> {v['verdict']}")
        for span, d in v["oos_detail"].items():
            print(f"   {span}: RA {d['variant_ra']} vs base {d['baseline_ra']} "
                  f"win={d['win']} exp={d['exposure_pct']}% nonvac={d['non_vacuous']}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()