"""Cycle-4 item 3: re-entry recovery rules on sma100_filter.

Ledger: results/search_space.json -> cycle4.items[reentry_recovery].
Hypothesis + falsifier pre-specified in the ledger BEFORE any run:

  Hypothesis: sma100_filter re-enters on signal recross and can whipsaw
  after stop-outs. Pre-specified re-entry rules reduce whipsaw losses:
    (a) cooldown10    — 10-bar cooldown after exit
    (b) price_2pct    — re-entry requires close >= exit_price x 1.02
    (c) newhigh20     — re-entry requires a new 20-day high after exit
  Expected: fewer trades, higher strict-tail RA.

  Falsifier (pre-specified): REJECT unless >=3/4 strict-tail OOS RA wins
  vs sma100_filter. If a variant wins, the skipped-trade analysis must
  show whipsaw avoidance, not luck in one window.

DESIGN CHOICES FIXED BEFORE THE RUN (the ledger fixes the variants but
not every formula; these are the concrete causal implementations):
  * Base signal unchanged: sig = _pos_sma_filter(closes, 100) (close >
    SMA100 -> 1.0). The overlay gates ENTRIES ONLY; it never forces
    exits. Semantics (item-1 precedent): while flat, enter on the first
    day the raw signal is 1 AND the re-entry gate passes; signal off ->
    exit at that day's close.
  * "Exit" for sma100_filter is signal-driven (no stop-loss exists in
    the base strategy): the exit day e is the day the position goes
    flat (sig 1 -> 0); exit price = closes[e] (close fills).
  * Gates apply to RE-entries only — the first entry of the series is
    ungated (the hypothesis targets post-exit whipsaw).
  * (a) cooldown10: the 10 bars immediately following the exit day
    (e+1 .. e+10) are blocked; earliest re-entry e+11, i.e. entry
    allowed iff (i - e) > 10. A 10-bar cooldown period, fixed value.
  * (b) price_2pct: re-entry allowed iff closes[i] >= closes[e] * 1.02
    on the entry day (price must recover 2% above the exit price).
    Fixed value, no tuning.
  * (c) newhigh20: re-entry allowed iff closes[i] is a new 20-day
    closing high — closes[i] >= max(closes[i-19 .. i]) (ties count;
    window includes today). Undefined for i < 19 -> blocked (never
    binds in practice: exits require the SMA100 signal, i >= 100).
  * State machine runs over the FULL series causally (past-only state:
    last exit day/price); spans slice the resulting position series,
    so per-span evaluation carries no lookahead.

Whipsaw mechanism check (pre-specified, required for any winner):
  * Trade-segment analysis on the 10y span: for every baseline entry
    day the variant was flat (skipped/deferred entry), record the
    baseline segment's close-to-close return (entry close -> exit-day
    close, or series end if still held). Mechanism confirmed iff the
    skipped segments are net negative on average (whipsaws avoided).
  * Trade counts + fee drag per span recorded for baseline and variants.

Evaluation (frozen protocol: 0.5%/side fee, close fills, long-only,
10,000 AUD start) on the campaign-#4 dataset (3,653 bars, fetched
2026-12-20 22:00 AEDT — cycle-4 data_policy pins this dataset):
  * every variant on all four spans (10y/5y/3y/1y) + strict 10y tail
    (70/30 of the 10y span) + per-span OOS 70/30 tails
  * wiring check: the sma100_filter row must reproduce cycle-2 item-2
    window-100 (results/cycle2/winner_param_sensitivity.json) to the cent.

Writes results/cycle4/reentry_recovery.json. Pure stdlib.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab_engine as eng
from cycle4_weekday_bar_shape import SPAN_NAMES, eval_series
from strategies import _pos_sma_filter

NONVACUOUS_EXPOSURE_PCT = 5.0   # flat-position wins do not count (pitfalls)
COOLDOWN_BARS = 10              # pre-specified: block e+1..e+10, entry at e+11
PRICE_RECOVERY = 0.02           # pre-specified: close >= exit_price * 1.02
NEWHIGH_WINDOW = 20             # pre-specified: new 20-day closing high


def reentry_gated(sig, closes, rule):
    """Stateful deferred-entry gating: re-entry only when the rule passes.

    Causal state machine over the full series. Gates apply to re-entries
    (after at least one exit); the first entry is ungated. Exits are
    signal-driven and never gated.
    """
    n = len(closes)
    pos = [0.0] * n
    in_pos = False
    last_exit_i = None
    last_exit_px = None
    for i in range(n):
        if sig[i] > 0:
            if in_pos:
                pos[i] = 1.0
                continue
            gate = True  # first entry: ungated
            if last_exit_i is not None:
                if rule == "cooldown10":
                    gate = (i - last_exit_i) > COOLDOWN_BARS
                elif rule == "price_2pct":
                    gate = closes[i] >= last_exit_px * (1.0 + PRICE_RECOVERY)
                elif rule == "newhigh20":
                    if i >= NEWHIGH_WINDOW - 1:
                        gate = closes[i] >= max(
                            closes[i - NEWHIGH_WINDOW + 1:i + 1])
                    else:
                        gate = False
                else:
                    raise ValueError(rule)
            if gate:
                pos[i] = 1.0
                in_pos = True
            else:
                pos[i] = 0.0
        else:
            if in_pos:
                last_exit_i = i
                last_exit_px = closes[i]
            pos[i] = 0.0
            in_pos = False
    return pos


def held_segments(pos, a, b):
    """Held segments within [a, b): list of (entry_i, exit_day_or_None).

    entry_i = first day the position is 1 (bought at that close);
    exit_day = first later day the position is 0 (sold at that close),
    or None if still held at b-1.
    """
    segs = []
    i = a
    while i < b:
        if pos[i] > 0:
            j = i + 1
            while j < b and pos[j] > 0:
                j += 1
            exit_day = j if j < b else None
            segs.append((i, exit_day))
            i = j
        else:
            i += 1
    return segs


def skipped_entry_analysis(base_pos, var_pos, closes, a, b):
    """Baseline entries the variant missed, with their baseline returns.

    A baseline entry day e is 'skipped' when the variant is flat on e.
    Return = closes[exit]/closes[e] - 1 (exit-day close; series end if
    the baseline still holds at b-1). Positive = the variant dodged a
    gain (mechanism against the hypothesis); negative = whipsaw avoided.
    """
    skipped = []
    for e, x in held_segments(base_pos, a, b):
        if var_pos[e] <= 0:
            end = x if x is not None else b - 1
            skipped.append({
                "entry_day": e,
                "held_days": end - e + (0 if x is not None else 1),
                "ret_pct": round((closes[end] / closes[e] - 1.0) * 100, 2),
            })
    rets = [s["ret_pct"] for s in skipped]
    return {
        "baseline_entries": len(held_segments(base_pos, a, b)),
        "skipped_entries": len(skipped),
        "skipped_mean_ret_pct": round(sum(rets) / len(rets), 2) if rets else None,
        "skipped_total_ret_pct": round(sum(rets), 2) if rets else None,
        "skipped_negative_count": sum(1 for r in rets if r < 0),
        "whipsaw_avoidance_confirmed": bool(rets) and sum(rets) < 0,
        "skipped_segments": skipped,
    }


def main() -> None:
    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days)
    sig = _pos_sma_filter(closes, 100)
    n = len(closes)

    res = {
        "item": "reentry_recovery",
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": n,
                 "fetched_at": doc.get("fetched_at")},
        "gate_semantics": ("deferred re-entry: while flat, enter on the "
                           "first day the raw sma100 signal is 1 AND the "
                           "re-entry gate passes; gates apply to re-entries "
                           "only (first entry ungated), never force exits; "
                           "exit = signal off at that day's close; exit "
                           "price = that close"),
        "variants": {},
    }

    base_pos = list(sig)
    res["variants"]["sma100_filter"] = eval_series(base_pos, closes, days, spans_idx)
    variants = {}
    for rule in ("cooldown10", "price_2pct", "newhigh20"):
        vp = reentry_gated(sig, closes, rule)
        variants[rule] = vp
        res["variants"][rule] = eval_series(vp, closes, days, spans_idx)

    # ---- whipsaw mechanism check on the 10y span (full dataset) ----
    a10, b10 = spans_idx["10y"]
    res["whipsaw_analysis_10y"] = {
        rule: skipped_entry_analysis(base_pos, vp, closes, a10, b10)
        for rule, vp in variants.items()
    }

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
    for name in ("cooldown10", "price_2pct", "newhigh20"):
        e = res["variants"][name]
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
        mech = res["whipsaw_analysis_10y"][name]
        verdicts[name] = {
            "oos_ra_wins": f"{wins}/4",
            "oos_detail": detail,
            "strict_10y_tail_ra": e["strict_10y_tail"]["risk_adjusted"],
            "strict_10y_tail_ra_delta_vs_baseline": st_delta,
            "trades_10y": e["spans"]["10y"]["trades"],
            "fees_10y_aud": e["spans"]["10y"]["fees_aud"],
            "whipsaw_mechanism": {
                "skipped_entries": mech["skipped_entries"],
                "skipped_mean_ret_pct": mech["skipped_mean_ret_pct"],
                "whipsaw_avoidance_confirmed": mech["whipsaw_avoidance_confirmed"],
            },
            "verdict": "KEEP" if wins >= 3 else "REJECT",
        }
    # A mechanical winner still needs the mechanism check (pre-specified).
    for name, v in verdicts.items():
        if v["verdict"] == "KEEP" and not v["whipsaw_mechanism"]["whipsaw_avoidance_confirmed"]:
            v["verdict"] = "REJECT"
            v["note"] = ("won >=3/4 OOS RA but skipped-trade analysis does "
                         "not confirm whipsaw avoidance (pre-specified)")
    res["falsifier_rule"] = {
        "quote": ("REJECT unless >=3/4 strict-tail OOS RA wins vs "
                  "sma100_filter. If a variant wins, the skipped-trade "
                  "analysis must show whipsaw avoidance, not luck in one "
                  "window."),
        "interpretation": ("the four comparisons are the four per-span OOS "
                           "70/30 tails (program convention, item-1 "
                           "precedent); the strict 10y tail RA delta is "
                           "reported alongside"),
        "nonvacuous_exposure_pct": NONVACUOUS_EXPOSURE_PCT,
        "verdicts": verdicts,
    }

    out_path = HERE / "results" / "cycle4" / "reentry_recovery.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")

    # ---- compact console report ----
    print(f"data: {days[0]}..{days[-1]} ({n} bars)  fetched {doc.get('fetched_at')}")
    print(f"wiring check vs item-2 window-100: {'OK' if wiring_ok else 'MISMATCH'}\n")
    hdr = (f"{'variant':<16} {'10y_ret':>9} {'5y_ret':>8} {'3y_ret':>8} {'1y_ret':>7} "
           f"{'10y_DD':>7} {'tail_RA':>8} {'tail_ret':>9} {'tail_exp':>8} "
           f"{'10y_tr':>6} {'10y_fees':>10} {'10y_final':>12}")
    print(hdr)
    print("-" * len(hdr))
    for name, e in res["variants"].items():
        s, t = e["spans"], e["strict_10y_tail"]
        print(f"{name:<16} {s['10y']['return_pct']:>8.1f}% {s['5y']['return_pct']:>7.1f}% "
              f"{s['3y']['return_pct']:>7.1f}% {s['1y']['return_pct']:>6.1f}% "
              f"{s['10y']['max_dd_pct']:>6.1f}% {t['risk_adjusted']:>8.2f} "
              f"{t['return_pct']:>8.1f}% {t['exposure_pct']:>7.1f}% "
              f"{s['10y']['trades']:>6} {s['10y']['fees_aud']:>10.0f} "
              f"{s['10y']['final_aud']:>12.2f}")
    print()
    for name, v in verdicts.items():
        print(f"{name}: OOS RA wins {v['oos_ra_wins']}  strict-tail RA "
              f"{v['strict_10y_tail_ra']} (delta {v['strict_10y_tail_ra_delta_vs_baseline']:+.2f})"
              f"  trades {v['trades_10y']} (base 116)  fees {v['fees_10y_aud']:.0f}"
              f"  skipped {v['whipsaw_mechanism']['skipped_entries']}"
              f" (mean {v['whipsaw_mechanism']['skipped_mean_ret_pct']}%)"
              f"  -> {v['verdict']}")
        for span, d in v["oos_detail"].items():
            print(f"   {span}: RA {d['variant_ra']} vs base {d['baseline_ra']} "
                  f"win={d['win']} exp={d['exposure_pct']}% nonvac={d['non_vacuous']}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()