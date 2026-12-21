"""Cycle-4 item 4: weekly-timeframe confirmation on sma100_filter entries.

Ledger: results/search_space.json -> cycle4.items[weekly_confirmation].
Hypothesis + falsifier pre-specified in the ledger BEFORE any run:

  Hypothesis: gating sma100_filter daily entries with a weekly trend
  filter (long only when weekly close > weekly SMA) reduces chop/bear
  losses and improves cross-span consistency (the mission's primary
  criterion). Variants: weekly SMA 20 and 30 on completed weeks only
  (no partial-week lookahead).

  Design (ledger): aggregate daily closes to completed weekly bars;
  entry allowed only when the latest completed weekly close > weekly
  SMA_k, k in {20, 30}. Expect later entries in fast bull runs
  (recorded) and fewer bear-market trades.

  Falsifier (ledger): REJECT unless >=3/4 strict-tail OOS RA wins vs
  sma100_filter. Winner-switch claims additionally require cross-span
  consistency (mission criteria); single-span wins are leaderboard
  facts.

DESIGN CHOICES FIXED BEFORE THE RUN (the ledger fixes the variants but
not every formula; these are the concrete causal implementations):
  * Base signal unchanged: sig = _pos_sma_filter(closes, 100) (close >
    SMA100 -> 1.0). The weekly gate is an ENTRY-PERMISSION gate applied
    to ALL entries (first entry and re-entries alike — ledger wording
    "long only when ... / entry allowed only when ..."). Exits stay
    signal-driven (sig 0 -> exit at that day's close); the gate never
    forces an exit (cycle-4 convention: item-1/item-3 precedent —
    gates are entry devices, forced exits caused the combo #6 churn).
  * Weekly bars: ISO calendar weeks (Mon-Sun) on the dataset's date
    strings. Weekly close for a week = the close of the last day of
    that week present in the data.
  * "Latest completed weekly close" at day i: the latest week whose
    last day index <= i. A week ending exactly at day i counts as
    completed at i (its close is closes[i], known at the decision
    close). Partial weeks are never used (no lookahead).
  * Weekly SMA_k at day i: mean of the latest k completed weekly
    closes. If fewer than k completed weeks exist, the gate BLOCKS
    (conservative; only affects series warm-up — weekly SMA30 needs
    ~30 weeks, i.e. mid-2017, and the SMA100 signal cannot fire before
    i=100 anyway).
  * Gate test: latest completed weekly close > weekly SMA_k (strict).
  * State machine runs over the FULL series causally; spans slice the
    resulting position series, so per-span evaluation carries no
    lookahead.

Design recording obligations (ledger): later entries in fast bull runs
are recorded — skipped/deferred baseline entries on the 10y span with
their baseline close-to-close returns (item-3 harness reused); trade
counts + fee drag per span recorded for baseline and variants.

Evaluation (frozen protocol: 0.5%/side fee, close fills, long-only,
10,000 AUD start) on the campaign-#4 dataset (3,653 bars, fetched
2026-12-20 22:00 AEDT — cycle-4 data_policy pins this dataset):
  * every variant on all four spans (10y/5y/3y/1y) + strict 10y tail
    (70/30 of the 10y span) + per-span OOS 70/30 tails
  * wiring check: the sma100_filter row must reproduce cycle-2 item-2
    window-100 (results/cycle2/winner_param_sensitivity.json) to the cent.

Writes results/cycle4/weekly_confirmation.json. Pure stdlib.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab_engine as eng
from cycle4_weekday_bar_shape import SPAN_NAMES, eval_series
from cycle4_reentry_recovery import (NONVACUOUS_EXPOSURE_PCT,
                                     skipped_entry_analysis)
from strategies import _pos_sma_filter

VARIANTS = {"wk_sma20": 20, "wk_sma30": 30}   # pre-specified grid, no tuning


def weekly_gate_series(closes, days, k):
    """Causal entry-permission gate: latest completed weekly close > SMA_k.

    Returns a 0/1 list over the full series. Completed weeks only; a week
    ending exactly at day i counts as completed at i (its close is known
    at the decision close). Fewer than k completed weeks -> gate blocks.
    """
    n = len(closes)
    # ISO week key per day; last day index of each week
    week_keys = []
    for d in days:
        y, w, _ = date.fromisoformat(d).isocalendar()
        week_keys.append((y, w))
    week_last = {}
    for i, key in enumerate(week_keys):
        week_last[key] = i  # ascending i -> final day of each week
    gate = [0.0] * n
    weekly_closes = []          # closes of COMPLETED weeks, in order
    current_week_sum = 0.0
    current_week_len = 0
    for i in range(n):
        key = week_keys[i]
        current_week_sum += closes[i]
        current_week_len += 1
        if i == week_last[key]:
            weekly_closes.append(current_week_sum / current_week_len)
            current_week_sum = 0.0
            current_week_len = 0
        if len(weekly_closes) >= k:
            sma = sum(weekly_closes[-k:]) / k
            if weekly_closes[-1] > sma:
                gate[i] = 1.0
    return gate


def weekly_gated_positions(sig, gate):
    """Entry-permission gating: enter only when sig==1 AND gate==1.

    While flat, enter on the first day both are 1. While in position,
    hold while sig==1; sig==0 exits at that day's close. The gate never
    forces an exit.
    """
    n = len(sig)
    pos = [0.0] * n
    in_pos = False
    for i in range(n):
        if sig[i] > 0:
            if in_pos:
                pos[i] = 1.0
            elif gate[i] > 0:
                pos[i] = 1.0
                in_pos = True
            # else: deferred entry — stay flat
        else:
            pos[i] = 0.0
            in_pos = False
    return pos


def main() -> None:
    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days)
    sig = _pos_sma_filter(closes, 100)
    n = len(closes)

    res = {
        "item": "weekly_confirmation",
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": n,
                 "fetched_at": doc.get("fetched_at")},
        "gate_semantics": ("entry-permission gate on ALL entries (first and "
                           "re-entries): enter only when sma100 signal is 1 "
                           "AND latest COMPLETED weekly close (ISO week, no "
                           "partial-week lookahead) > weekly SMA_k; exits "
                           "stay signal-driven, the gate never forces an "
                           "exit; <k completed weeks -> gate blocks"),
        "variants": {},
    }

    base_pos = list(sig)
    res["variants"]["sma100_filter"] = eval_series(base_pos, closes, days, spans_idx)
    gated = {}
    for name, k in VARIANTS.items():
        gate = weekly_gate_series(closes, days, k)
        vp = weekly_gated_positions(sig, gate)
        gated[name] = (gate, vp)
        res["variants"][name] = eval_series(vp, closes, days, spans_idx)

    # ---- design recording: deferred entries on the 10y span ----
    a10, b10 = spans_idx["10y"]
    res["deferred_entry_analysis_10y"] = {
        name: skipped_entry_analysis(base_pos, vp, closes, a10, b10)
        for name, (_gate, vp) in gated.items()
    }
    # gate bind statistics (how often the gate was the binding constraint)
    res["gate_bind_stats"] = {}
    for name, (gate, _vp) in gated.items():
        blocked = sum(1 for i in range(n) if sig[i] > 0 and gate[i] <= 0)
        res["gate_bind_stats"][name] = {
            "signal_days": sum(1 for s in sig if s > 0),
            "signal_days_blocked_by_gate": blocked,
            "blocked_pct_of_signal_days": round(100.0 * blocked / n, 2),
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
    for name in VARIANTS:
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
        # cross-span consistency lens (mission criterion, for the flag):
        # per-span final AUD vs baseline
        span_cmp = {span: {"variant_final_aud": e["spans"][span]["final_aud"],
                           "baseline_final_aud": base["spans"][span]["final_aud"],
                           "beats_baseline": e["spans"][span]["final_aud"]
                           > base["spans"][span]["final_aud"]}
                    for span in SPAN_NAMES}
        deferred = res["deferred_entry_analysis_10y"][name]
        verdicts[name] = {
            "oos_ra_wins": f"{wins}/4",
            "oos_detail": detail,
            "strict_10y_tail_ra": e["strict_10y_tail"]["risk_adjusted"],
            "strict_10y_tail_ra_delta_vs_baseline": st_delta,
            "trades_10y": e["spans"]["10y"]["trades"],
            "fees_10y_aud": e["spans"]["10y"]["fees_aud"],
            "span_final_aud_vs_baseline": span_cmp,
            "deferred_entries_10y": {
                "baseline_entries": deferred["baseline_entries"],
                "skipped_entries": deferred["skipped_entries"],
                "skipped_mean_ret_pct": deferred["skipped_mean_ret_pct"],
                "skipped_total_ret_pct": deferred["skipped_total_ret_pct"],
            },
            "gate_bind": res["gate_bind_stats"][name],
            "verdict": "KEEP" if wins >= 3 else "REJECT",
        }
    res["falsifier_rule"] = {
        "quote": ("REJECT unless >=3/4 strict-tail OOS RA wins vs "
                  "sma100_filter. Winner-switch claims additionally "
                  "require cross-span consistency (mission criteria); "
                  "single-span wins are leaderboard facts."),
        "interpretation": ("the four comparisons are the four per-span OOS "
                           "70/30 tails (program convention, item-1/item-3 "
                           "precedent); the strict 10y tail RA delta is "
                           "reported alongside; a mechanical KEEP is "
                           "flagged for owner decision only if it also "
                           "beats the baseline cross-span (cycle-4 "
                           "completion criterion 4)"),
        "nonvacuous_exposure_pct": NONVACUOUS_EXPOSURE_PCT,
        "verdicts": verdicts,
    }

    out_path = HERE / "results" / "cycle4" / "weekly_confirmation.json"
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
              f"  deferred {v['deferred_entries_10y']['skipped_entries']}"
              f" (mean {v['deferred_entries_10y']['skipped_mean_ret_pct']}%)"
              f"  gate-blocked {v['gate_bind']['signal_days_blocked_by_gate']}"
              f"/{v['gate_bind']['signal_days']} signal days"
              f"  -> {v['verdict']}")
        for span, d in v["oos_detail"].items():
            print(f"   {span}: RA {d['variant_ra']} vs base {d['baseline_ra']} "
                  f"win={d['win']} exp={d['exposure_pct']}% nonvac={d['non_vacuous']}")
        sc = v["span_final_aud_vs_baseline"]
        beats = sum(1 for span in SPAN_NAMES if sc[span]["beats_baseline"])
        print(f"   cross-span: beats baseline final AUD on {beats}/4 spans")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()