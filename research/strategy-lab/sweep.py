"""Systematic parameter sweeps — the "exhaust all settings" engine.

Runs the pre-specified parameter grid for every strategy family across all
four spans (10y/5y/3y/1y), with an incremental **search-space ledger** so
the work is resumable across short cron ticks (3-minute hard interrupt):

    python research/strategy-lab/sweep.py --list            # ledger summary
    python research/strategy-lab/sweep.py --next            # next pending batch
    python research/strategy-lab/sweep.py --family donchian_breakout
    python research/strategy-lab/sweep.py --all             # pending, soft time cap
    python research/strategy-lab/sweep.py --validate        # OOS guard on family winners

Outputs:
    results/sweep/<family>.json   — every config × span, full metrics
    results/search_space.json     — the ledger (source of truth for "what's left")

DISCIPLINE: the grids below were fixed BEFORE any sweep result existed
(textbook neighbourhoods of each family's canonical setting). Selecting the
best of ~223 configs is still a multiple-comparisons problem — that is what
`--validate` is for: it picks each family's in-sample winner and scores it on
the untouched 30% tail of every span, and records whether the pick survived.
The final "most performant" claim must come from validate + cross-span
consistency, never from a raw in-sample leaderboard.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import lab_engine as eng
import strategies as reg
from experiment import (
    pos_bollinger_rev,
    pos_const_mix,
    pos_donchian,
    pos_kama_filter,
    pos_macd_cross,
    pos_rsi_meanrev,
    pos_sma_cross,
    pos_sma_filter,
    pos_supertrend,
    pos_trailing_stop,
    pos_tsmom,
    pos_vol_target,
)

HERE = Path(__file__).resolve().parent
SWEEP_DIR = HERE / "results" / "sweep"
LEDGER = HERE / "results" / "search_space.json"
SPANS_YEARS = (10, 5, 3, 1)
SPANS = tuple(f"{y}y" for y in SPANS_YEARS)
SOFT_BUDGET_S = 100.0  # leave room for the agent to interpret within a tick


# --------------------------------------------------------------------------
# the grid — pre-specified before any results existed
# --------------------------------------------------------------------------
def _donchian_configs():
    out = []
    for entry in (10, 20, 30, 40, 55, 80, 100, 150, 200):
        for exit_ in (5, 10, 15, 20, 30, 50, 100):
            if exit_ < entry:
                out.append((f"donchian_{entry}_{exit_}", entry, exit_))
    return out


def _sma_cross_configs():
    out = []
    for fast in (3, 5, 10, 15, 20, 30, 50):
        for slow in (10, 20, 30, 50, 100, 150, 200):
            if fast < slow:
                out.append((f"sma_cross_{fast}_{slow}", fast, slow))
    return out


def _rsi_configs():
    out = []
    for period in (5, 7, 10, 14, 21):
        for buy in (20.0, 25.0, 30.0, 35.0, 40.0):
            out.append((f"rsi_{period}_{int(buy)}", period, buy, 50.0))
    return out


def _bollinger_configs():
    return [(f"boll_{w}_{k}", w, k)
            for w in (10, 15, 20, 30) for k in (1.5, 2.0, 2.5, 3.0)]


def _macd_configs():
    out = []
    for fast in (8, 12, 17):
        for slow in (21, 26, 35):
            if fast < slow:
                for sig in (5, 9, 12):
                    out.append((f"macd_{fast}_{slow}_{sig}", fast, slow, sig))
    return out


def _supertrend_configs():
    return [(f"st_{p}_{m}", p, m)
            for p in (7, 10, 14, 20, 30) for m in (1.5, 2.0, 2.5, 3.0, 3.5, 4.0)]


def _vol_target_configs():
    return [(f"vt_{w}_{int(t*100)}", w, t)
            for w in (10, 20, 40) for t in (0.02, 0.03, 0.04, 0.06, 0.08)]


# family -> (config list of (label, *params), builder(closes, a, *params))
FAMILIES: dict[str, dict] = {
    "donchian_breakout": {
        "configs": _donchian_configs(),
        "build": lambda c, a, e, x: pos_donchian(c, e, x),
    },
    "sma_crossover": {
        "configs": _sma_cross_configs(),
        "build": lambda c, a, f, s: pos_sma_cross(c, f, s),
    },
    "trend_filter": {
        "configs": [(f"sma{w}_filter", w) for w in (20, 50, 100, 150, 200, 300)],
        "build": lambda c, a, w: pos_sma_filter(c, w),
    },
    "time_series_momentum": {
        "configs": [(f"tsmom_{L}", L) for L in (21, 63, 126, 189, 252, 315, 378)],
        "build": lambda c, a, L: pos_tsmom(c, L),
    },
    "rsi_meanrev": {
        "configs": _rsi_configs(),
        "build": lambda c, a, p, b, s: pos_rsi_meanrev(c, p, b, s),
    },
    "bollinger_reversion": {
        "configs": _bollinger_configs(),
        "build": lambda c, a, w, k: pos_bollinger_rev(c, w, k),
    },
    "macd_crossover": {
        "configs": _macd_configs(),
        "build": lambda c, a, f, s, g: pos_macd_cross(c, f, s, g),
    },
    "supertrend": {
        "configs": _supertrend_configs(),
        "build": lambda c, a, p, m: pos_supertrend(c, p, m),
    },
    "volatility_target": {
        "configs": _vol_target_configs(),
        "build": lambda c, a, w, t: pos_vol_target(c, w, t),
    },
    "constant_mix": {
        "configs": [(f"mix_{int(w*100)}", w) for w in (0.10, 0.25, 0.50, 0.75, 0.90)],
        "build": lambda c, a, w: pos_const_mix(len(c), w),
    },
    "trailing_stop": {
        "configs": [(f"trail_{int(p*100)}", p) for p in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)],
        "build": lambda c, a, p: pos_trailing_stop(c, a, p),
    },
    "kama_filter": {
        "configs": [(f"kama_{w}", w) for w in (5, 10, 15, 20, 30, 40)],
        "build": lambda c, a, w: pos_kama_filter(c, w),
    },
}


# --------------------------------------------------------------------------
# ledger
# --------------------------------------------------------------------------
def load_ledger() -> dict:
    if LEDGER.exists():
        return json.loads(LEDGER.read_text(encoding="utf-8"))
    ledger = {
        "updated_at": None,
        "spans": list(SPANS),
        "families": {},
        "global_best_by_span": {},
    }
    for fam, spec in FAMILIES.items():
        ledger["families"][fam] = {
            "status": "pending",
            "total": len(spec["configs"]),
            "done": 0,
            "best_by_span": {},
        }
    return ledger


def save_ledger(ledger: dict) -> None:
    ledger["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(ledger, indent=2), encoding="utf-8")


def ledger_exhausted(ledger: dict) -> bool:
    return all(f["status"] == "done" for f in ledger["families"].values())


# --------------------------------------------------------------------------
# sweep execution
# --------------------------------------------------------------------------
def run_family(family: str, days, closes, spans_idx, ledger) -> dict:
    """Run every config of one family across all spans; write results + ledger."""
    spec = FAMILIES[family]
    fam_ledger = ledger["families"][family]
    out_path = SWEEP_DIR / f"{family}.json"
    existing = {}
    if out_path.exists():  # resume: keep already-computed configs
        existing = {r["label"]: r for r in json.loads(out_path.read_text(encoding="utf-8"))["configs"]}

    configs_out = []
    for label, *params in spec["configs"]:
        if label in existing:
            configs_out.append(existing[label])
            continue
        pos = spec["build"](closes, spans_idx["10y"][0], *params)
        row = {"label": label, "params": params, "spans": {}}
        for span_name, (a, b) in spans_idx.items():
            row["spans"][span_name] = eng.evaluate(pos, closes, a, b)
        configs_out.append(row)

    SWEEP_DIR.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"family": family, "configs": configs_out}, indent=2),
                        encoding="utf-8")

    fam_ledger["status"] = "done"
    fam_ledger["done"] = len(configs_out)
    for span_name in SPANS:
        best = max(configs_out, key=lambda r: r["spans"][span_name]["final_aud"])
        m = best["spans"][span_name]
        fam_ledger["best_by_span"][span_name] = {
            "label": best["label"], "final_aud": m["final_aud"],
            "return_pct": m["return_pct"], "max_dd_pct": m["max_dd_pct"],
            "trades": m["trades"],
        }
        cur = ledger["global_best_by_span"].get(span_name)
        if cur is None or m["final_aud"] > cur["final_aud"]:
            ledger["global_best_by_span"][span_name] = {
                "family": family, **fam_ledger["best_by_span"][span_name],
            }
    save_ledger(ledger)
    return {"family": family, "configs": len(configs_out),
            "best": fam_ledger["best_by_span"]}


def run_batch(next_only: bool, family: str | None, soft_budget: bool,
              days, closes, spans_idx) -> dict | None:
    ledger = load_ledger()
    t0 = time.monotonic()
    if family:
        targets = [family]
    elif next_only:
        pending = [f for f in FAMILIES if ledger["families"][f]["status"] != "done"]
        targets = pending[:1]  # one family per tick
    else:
        targets = list(FAMILIES)
    done_any = False
    for fam in targets:
        if fam not in FAMILIES:
            print(f"unknown family: {fam}", file=sys.stderr)
            continue
        if ledger["families"][fam]["status"] == "done" and not family:
            continue
        res = run_family(fam, days, closes, spans_idx, ledger)
        done_any = True
        print(f"[sweep] {fam}: {res['configs']} configs done "
              f"({time.monotonic() - t0:.0f}s)")
        for span, b in res["best"].items():
            print(f"   best {span}: {b['label']} -> {b['final_aud']:,.0f} AUD "
                  f"({b['return_pct']:+,.1f}%, maxDD {b['max_dd_pct']}%, {b['trades']} trades)")
        if soft_budget and time.monotonic() - t0 > SOFT_BUDGET_S:
            print(f"[sweep] soft budget reached; ledger saved, resume with --next")
            break
    if not done_any:
        print("[sweep] nothing pending — search space exhausted"
              if ledger_exhausted(ledger) else "[sweep] nothing to do")
    return ledger


# --------------------------------------------------------------------------
# OOS validation of family winners
# --------------------------------------------------------------------------
def validate_family_winners(days, closes, spans_idx) -> dict:
    """For each family: pick the in-sample winner per span (70% head),
    score it on the untouched 30% tail vs buy & hold on the same tail.
    Writes results/sweep/validation.json."""
    ledger = load_ledger()
    out = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "note": "in-sample winner per family/span, scored on untouched 30% tail",
           "families": {}}
    for family in FAMILIES:
        fam_file = SWEEP_DIR / f"{family}.json"
        if not fam_file.exists():
            continue
        configs = json.loads(fam_file.read_text(encoding="utf-8"))["configs"]
        fam_out = {}
        for span_name, (a, b) in spans_idx.items():
            split = a + int((b - a) * 0.7)
            if split - a < 60 or b - split < 30:
                continue
            # in-sample ranking over the 70% head
            scored = []
            for row in configs:
                pos = FAMILIES[family]["build"](closes, a, *row["params"])
                m_is = eng.evaluate(pos, closes, a, split)
                scored.append((row["label"], m_is, pos))
            scored.sort(key=lambda t: -t[1]["final_aud"])
            label, m_is, pos = scored[0]
            m_oos = eng.evaluate(pos, closes, split, b)
            bh = eng.evaluate(reg.pos_buy_hold(len(closes)), closes, split, b)
            fam_out[span_name] = {
                "winner": label,
                "in_sample_return_pct": m_is["return_pct"],
                "oos_return_pct": m_oos["return_pct"],
                "oos_final_aud": m_oos["final_aud"],
                "oos_max_dd_pct": m_oos["max_dd_pct"],
                "buy_hold_oos_return_pct": bh["return_pct"],
                "beat_buy_hold_oos": m_oos["return_pct"] > bh["return_pct"],
            }
        out["families"][family] = fam_out
    SWEEP_DIR.mkdir(parents=True, exist_ok=True)
    (SWEEP_DIR / "validation.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


# --------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Systematic parameter sweeps")
    ap.add_argument("--list", action="store_true", help="print ledger summary")
    ap.add_argument("--next", action="store_true", help="process next pending family")
    ap.add_argument("--family", help="process one named family")
    ap.add_argument("--all", action="store_true",
                    help="process all pending families (soft time cap)")
    ap.add_argument("--validate", action="store_true",
                    help="OOS-guard every family winner (needs sweep results)")
    args = ap.parse_args()

    days, closes, _doc = eng.load_data()
    spans_idx = eng.span_indices(days, SPANS_YEARS)

    if args.list or not (args.next or args.family or args.all or args.validate):
        ledger = load_ledger()
        total = sum(f["total"] for f in ledger["families"].values())
        done = sum(f["done"] for f in ledger["families"].values())
        print(f"search space: {done}/{total} configs done"
              f" ({'EXHAUSTED' if ledger_exhausted(ledger) else 'in progress'})")
        for fam, f in ledger["families"].items():
            best = ", ".join(f"{s}:{b['label']}" for s, b in f["best_by_span"].items())
            print(f"  {fam:<22} {f['status']:<8} {f['done']:>3}/{f['total']:<3} {best}")
        if ledger["global_best_by_span"]:
            print("global best by span:")
            for span, g in ledger["global_best_by_span"].items():
                print(f"  {span}: {g['family']}/{g['label']} -> {g['final_aud']:,.0f} AUD")
        return

    if args.validate:
        out = validate_family_winners(days, closes, spans_idx)
        n_ok = sum(1 for fam in out["families"].values() for s in fam.values()
                   if s["beat_buy_hold_oos"])
        n_tot = sum(len(fam) for fam in out["families"].values())
        print(f"[sweep] validation: {n_ok}/{n_tot} family winners beat buy&hold OOS")
        print(f"[sweep] wrote {SWEEP_DIR / 'validation.json'}")
        return

    run_batch(next_only=args.next or bool(args.family), family=args.family,
              soft_budget=args.all, days=days, closes=closes, spans_idx=spans_idx)


if __name__ == "__main__":
    main()