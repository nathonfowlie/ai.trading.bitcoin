"""Cycle-4 item 2: volatility-regime sizing overlays on sma100_filter.

Ledger: results/search_space.json -> cycle4.items[vol_regime_sizing].
Hypothesis + falsifier pre-specified in the ledger BEFORE any run:

  Hypothesis: position sizing by volatility regime (not DD distance, not
  constant vol-target) captures crash protection sma100_filter lacks.
  Variants:
    (a) vol_bucket3 — 3-bucket 60d realized-vol percentile exposure
        {<33rd: 1.0, 33rd-67th: 0.75, >67th: 0.5}
    (b) invvol_clip — continuous inverse-vol scaling capped to [0.25, 1.0]
        (floor avoids the zero-exposure churn that fee-dragged combo #6)
    (c) volofvol_gate — exposure x0.5 when the 20d vol-of-vol percentile
        > 67th
  Expected: shallower 10y maxDD with bounded upside give-up.

  Falsifier (pre-specified): REJECT unless >=3/4 strict-tail OOS RA wins
  vs sma100_filter AND 10y maxDD improves vs sma100_filter (the
  hypothesis's target metric). Record upside give-up (10y final AUD).

  Trade-count guard (pre-specified, combo #6 lesson): >20% more trades
  than sma100_filter on the 10y span = automatic fail (fee drag).

DESIGN CHOICES FIXED BEFORE THE RUN (the ledger fixes the variants but
not every formula; these are the concrete causal implementations):
  * Signals unchanged: base = _pos_sma_filter(closes, 100); overlay only
    scales the weight: pos[i] = sig[i] * scale[i], scale in [0, 1].
    No forced exits at low exposure (combo #6 lesson).
  * rv60[i] = std dev of the last 60 daily close-to-close returns
    (population std, defined for i >= 60).
  * Causal percentile: pct[i] = fraction of strictly smaller values in
    the PAST series rv[j], j < i (expanding, no lookahead); neutral
    scale 1.0 until >= 120 past observations exist.
  * (a) buckets on pct: < 1/3 -> 1.0; 1/3..2/3 -> 0.75; > 2/3 -> 0.5.
  * (b) scale = clip(rv252[i] / rv60[i], 0.25, 1.0) where rv252 is the
    std of the last 252 daily returns (long-run reference vol). High
    current vol relative to the long-run reference de-risks; cap 1.0 =
    no leverage; floor 0.25 = no zero-exposure churn. Undefined
    (i < 252) or rv60 ~ 0 -> neutral 1.0. Windows 252/60 and the clip
    bounds are the pre-specified constants (no tuning).
  * (c) vv[i] = std dev of rv60 over the last 20 days (defined i >= 79);
    scale = 0.5 when vv's causal percentile (same expanding rule, >= 120
    past obs, else neutral) > 2/3, else 1.0.

Evaluation (frozen protocol: 0.5%/side fee, close fills, long-only,
10,000 AUD start) on the campaign-#4 dataset (3,653 bars, fetched
2026-12-20 22:00 AEDT — cycle-4 data_policy pins this dataset):
  * every variant on all four spans (10y/5y/3y/1y) + strict 10y tail
    (70/30 of the 10y span) + per-span OOS 70/30 tails
  * wiring check: the sma100_filter row must reproduce cycle-2 item-2
    window-100 (results/cycle2/winner_param_sensitivity.json) to the cent.

Writes results/cycle4/vol_regime_sizing.json. Pure stdlib.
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
TRADE_GUARD_MULT = 1.2          # >20% more 10y trades than baseline = auto fail
MIN_PAST_OBS = 120              # percentile neutral below this many past obs
RV_SHORT, RV_LONG = 60, 252     # pre-specified windows
VV_WINDOW = 20                  # pre-specified vol-of-vol window


def realized_vol(closes: list[float], window: int) -> list[float | None]:
    """Rolling population std of daily returns; None until defined."""
    n = len(closes)
    out: list[float | None] = [None] * n
    for i in range(window, n):
        rets = [closes[j] / closes[j - 1] - 1.0 for j in range(i - window + 1, i + 1)]
        mean = sum(rets) / window
        var = sum((r - mean) ** 2 for r in rets) / window
        out[i] = var ** 0.5
    return out


def causal_percentile(series: list[float | None]) -> list[float | None]:
    """pct[i] = fraction of strictly smaller values among past defined obs.

    Expanding window (j < i only — no lookahead). None until the series
    is defined at i; neutral handling is the caller's job.
    """
    n = len(series)
    out: list[float | None] = [None] * n
    past: list[float] = []
    for i in range(n):
        v = series[i]
        if v is None:
            continue
        if len(past) >= MIN_PAST_OBS:
            out[i] = sum(1 for x in past if x < v) / len(past)
        past.append(v)
    return out


def main() -> None:
    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days)
    sig = _pos_sma_filter(closes, 100)
    n = len(closes)

    rv60 = realized_vol(closes, RV_SHORT)
    rv252 = realized_vol(closes, RV_LONG)
    vv = [None] * n
    for i in range(RV_SHORT + VV_WINDOW, n):
        seg = rv60[i - VV_WINDOW + 1:i + 1]
        if any(x is None for x in seg):
            continue
        mean = sum(seg) / VV_WINDOW
        vv[i] = (sum((x - mean) ** 2 for x in seg) / VV_WINDOW) ** 0.5
    pct_vol = causal_percentile(rv60)
    pct_vv = causal_percentile(vv)

    def scaled(scale_fn):
        return [sig[i] * scale_fn(i) for i in range(n)]

    # (a) 3-bucket vol percentile
    def scale_bucket(i: int) -> float:
        p = pct_vol[i]
        if p is None:
            return 1.0
        return 1.0 if p < 1 / 3 else (0.75 if p <= 2 / 3 else 0.5)

    # (b) continuous inverse-vol, clipped [0.25, 1.0]
    def scale_invvol(i: int) -> float:
        if rv60[i] is None or rv252[i] is None or rv60[i] <= 1e-12:
            return 1.0
        return min(1.0, max(0.25, rv252[i] / rv60[i]))

    # (c) vol-of-vol gate x0.5
    def scale_vv(i: int) -> float:
        p = pct_vv[i]
        return 0.5 if (p is not None and p > 2 / 3) else 1.0

    res = {
        "item": "vol_regime_sizing",
        "model": {"fee_per_side": eng.FEE, "start_aud": eng.START,
                  "fill": "same-day close", "long_only": True},
        "data": {"range": [days[0], days[-1]], "bars": n,
                 "fetched_at": doc.get("fetched_at")},
        "design_fixed_before_run": {
            "signals": "base = sma100_filter signal; overlay scales weight only, never forces exits",
            "rv": f"rolling population std of daily returns, {RV_SHORT}d (and {RV_LONG}d for the reference)",
            "percentile": f"expanding causal percentile (past obs only, >= {MIN_PAST_OBS} obs else neutral 1.0)",
            "vol_bucket3": "pct < 1/3 -> 1.0; 1/3..2/3 -> 0.75; > 2/3 -> 0.5",
            "invvol_clip": "clip(rv252/rv60, 0.25, 1.0); neutral 1.0 while undefined",
            "volofvol_gate": f"vv = {VV_WINDOW}d std of rv60; scale 0.5 when pct > 2/3 else 1.0",
        },
        "variants": {},
    }

    res["variants"]["sma100_filter"] = eval_series(sig, closes, days, spans_idx)
    res["variants"]["vol_bucket3"] = eval_series(scaled(scale_bucket), closes, days, spans_idx)
    res["variants"]["invvol_clip"] = eval_series(scaled(scale_invvol), closes, days, spans_idx)
    res["variants"]["volofvol_gate"] = eval_series(scaled(scale_vv), closes, days, spans_idx)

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

    # ---- falsifier rule (pre-specified conjunction + trade guard) ----
    base = res["variants"]["sma100_filter"]
    base_trades_10y = base["spans"]["10y"]["trades"]
    base_dd_10y = base["spans"]["10y"]["max_dd_pct"]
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
        trades_10y = e["spans"]["10y"]["trades"]
        guard_fail = trades_10y > TRADE_GUARD_MULT * base_trades_10y
        dd_improved = e["spans"]["10y"]["max_dd_pct"] > base_dd_10y
        keep = (wins >= 3) and dd_improved and not guard_fail
        verdicts[name] = {
            "oos_ra_wins": f"{wins}/4",
            "oos_detail": detail,
            "strict_10y_tail_ra": e["strict_10y_tail"]["risk_adjusted"],
            "strict_10y_tail_ra_delta_vs_baseline": round(
                e["strict_10y_tail"]["risk_adjusted"]
                - base["strict_10y_tail"]["risk_adjusted"], 2),
            "trades_10y": trades_10y,
            "trade_guard": {"limit": f"{TRADE_GUARD_MULT} x {base_trades_10y}",
                            "failed": guard_fail},
            "maxdd_10y_improved": dd_improved,
            "upside_giveup_10y_final_aud": round(
                base["spans"]["10y"]["final_aud"] - e["spans"]["10y"]["final_aud"], 2),
            "verdict": "KEEP" if keep else "REJECT",
        }
    res["falsifier_rule"] = {
        "quote": ("REJECT unless >=3/4 strict-tail OOS RA wins vs sma100_filter "
                  "AND 10y maxDD improves vs sma100_filter (the hypothesis's "
                  "target metric). Trade-count guard: >20% more trades than "
                  "sma100_filter on the 10y span = automatic fail (fee drag)."),
        "nonvacuous_exposure_pct": NONVACUOUS_EXPOSURE_PCT,
        "verdicts": verdicts,
    }

    out_path = HERE / "results" / "cycle4" / "vol_regime_sizing.json"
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
              f"  trades {v['trades_10y']} (guard failed: {v['trade_guard']['failed']})"
              f"  10y maxDD improved: {v['maxdd_10y_improved']}"
              f"  -> {v['verdict']}")
        for span, d in v["oos_detail"].items():
            print(f"   {span}: RA {d['variant_ra']} vs base {d['baseline_ra']} "
                  f"win={d['win']} exp={d['exposure_pct']}% nonvac={d['non_vacuous']}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()