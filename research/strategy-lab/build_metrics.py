#!/usr/bin/env python3
"""Consolidate lab research metrics into results/metrics.json.

Durable, machine-readable snapshot of research state. Survives restarts by
construction: every input is committed to git (dataset files, results/*.json,
the search_space.json ledger, history.jsonl). Regenerate after every campaign
or cycle run:

    python research/strategy-lab/build_metrics.py

Deterministic apart from `generated_at`. When a previous snapshot exists,
prints a drift report so a data refresh surfaces as an explicit diff instead
of a silent number change.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
RESULTS = HERE / "results"
DAILY = REPO / "research" / "strategies-experiment" / "data" / "btc-aud-daily-10y.json"
INTRADAY = HERE / "data" / "btc-aud-15m.json"
LEDGER = RESULTS / "search_space.json"
HISTORY = RESULTS / "history.jsonl"
CAMPAIGN = RESULTS / "campaign.json"
CAMPAIGN_TAX = RESULTS / "campaign_tax.json"
WALKFORWARD = RESULTS / "walkforward_final.json"
OUT = RESULTS / "metrics.json"

SPAN_ORDER = ["10y", "5y", "3y", "1y"]
BENCHMARKS = {"buy_hold", "cash", "lump_sum"}


def load(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sydney_now() -> tuple[datetime, str]:
    """Current time in the system's local timezone (this host is Australia/Sydney),
    plus its AEDT/AEST label. Avoids the tzdata dependency (not installed for this
    host's Python); DST transitions are handled by the OS."""
    local = datetime.now(timezone.utc).astimezone()
    off = local.utcoffset().total_seconds() / 3600
    label = {11.0: "AEDT", 10.0: "AEST"}.get(off, f"UTC{off:+g}")
    return local, label


def day_of(ts) -> str:
    """UTC date (YYYY-MM-DD) from a Unix timestamp (s or ms) or ISO string."""
    if isinstance(ts, str):
        return ts[:10]
    ts = float(ts)
    if ts > 1e11:  # milliseconds
        ts /= 1000.0
    return datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()


def daily_fingerprint() -> dict:
    d = load(DAILY)
    closes = d["closes"]
    days = d.get("days") or []

    def price_at(i):
        v = closes[i]
        return v[1] if isinstance(v, (list, tuple)) else v

    def date_at(i):
        if i < len(days):
            v = days[i]
            if isinstance(v, (int, float)):
                return day_of(v)
            return str(v)
        return None

    return {
        "file": str(DAILY.relative_to(REPO)).replace("\\", "/"),
        "source": d.get("source"),
        "fetched_at_utc": d.get("fetched_at"),
        "bars": len(closes),
        "first_date": date_at(0),
        "last_date": date_at(len(closes) - 1),
        "first_close": price_at(0),
        "last_close": price_at(len(closes) - 1),
    }


def intraday_fingerprint() -> dict:
    d = load(INTRADAY)
    ts = d["ts"]
    closes = d["closes"]
    return {
        "file": str(INTRADAY.relative_to(REPO)).replace("\\", "/"),
        "source": d.get("source"),
        "interval": d.get("interval"),
        "fetched_at_utc": d.get("fetched_at"),
        "bars": len(closes),
        "first_ts_utc": day_of(ts[0]),
        "last_ts_utc": day_of(ts[-1]),
        "note": "rolling 60-day window merged forward; Yahoo caps 15m history at ~60 days",
    }


def leaderboard_top(campaign: dict, span: str, n: int = 5) -> list[dict]:
    rows = campaign["spans"][span]
    ranked = sorted(rows.items(), key=lambda kv: kv[1]["final_aud"], reverse=True)
    out = []
    for name, m in ranked[:n]:
        out.append({
            "strategy": name,
            "final_aud": m["final_aud"],
            "return_pct": m["return_pct"],
            "max_dd_pct": m["max_dd_pct"],
            "trades": m["trades"],
        })
    return out


def consistency_ranks(campaign: dict, names: list[str]) -> dict:
    """Ordinal rank by final_aud per span (1 = best); mean across spans.
    Names absent from the registry (e.g. sweep-only configs) get null ranks."""
    ranks = {}
    for name in names:
        per_span = []
        for span in SPAN_ORDER:
            rows = campaign["spans"][span]
            order = sorted(rows.items(), key=lambda kv: kv[1]["final_aud"], reverse=True)
            per_span.append(next((i + 1 for i, (n, _) in enumerate(order) if n == name), None))
        present = [r for r in per_span if r is not None]
        ranks[name] = {
            "per_span": per_span,
            "mean": round(sum(present) / len(present), 2) if present else None,
            "note": None if len(present) == len(per_span)
                    else "absent from the campaign registry for some spans (sweep-only config)",
        }
    return ranks


def strict_tail(w: dict) -> dict:
    st = w.get("strict_10y_tail", {})
    cands = st.get("candidates") or st.get("per_candidate") or {}
    if not cands:
        # fall back: any dict-of-dicts value inside strict_10y_tail
        for v in st.values():
            if isinstance(v, dict) and v and all(isinstance(x, dict) for x in v.values()):
                cands = v
                break
    out = {"tail_window": st.get("tail_window"),
           "buy_hold_return_pct": st.get("buy_hold_return_pct"),
           "buy_hold_max_dd_pct": st.get("buy_hold_max_dd_pct")}
    simple = {}
    for name, v in (cands or {}).items():
        if isinstance(v, dict):
            ra = v.get("risk_adjusted") or v.get("ra") or v.get("risk_adjusted_return")
            simple[name] = {"risk_adjusted": ra, **{k: v[k] for k in ("return_pct", "max_dd_pct") if k in v}}
        else:
            simple[name] = v
    out["candidates"] = simple
    return out


def after_tax(campaign_tax: dict) -> dict:
    span = campaign_tax["spans"]["10y"]
    key = "final_aud_after_tax_realised"
    ranked = sorted(span.items(), key=lambda kv: kv[1].get(key) or kv[1]["final_aud"],
                    reverse=True)
    top = ranked[0]
    best_trader = next(((n, m) for n, m in ranked if n not in BENCHMARKS), None)
    def row(nm, m):
        return {"strategy": nm,
                "final_aud_pretax": m["final_aud"],
                "final_aud_after_tax": m.get(key),
                "return_pct_after_tax": m.get("return_pct_after_tax_realised"),
                "tax_paid_aud": m.get("total_tax_aud"),
                "tax_drag_on_profit_pct": m.get("tax_drag_on_profit_pct"),
                "trades": m.get("trades_after_tax", m.get("trades"))}
    meta = campaign_tax.get("meta", {})
    out = {"basis": "AU CGT 47% top bracket incl. Medicare, no CGT discount, FIFO, AU financial years",
           "leader_10y": row(*top),
           "data_range": meta.get("data_range"), "n_days": meta.get("n_days")}
    if best_trader:
        out["best_trader_10y"] = row(*best_trader)
    return out


def verdicts_from_ledger(ledger: dict) -> dict:
    prog = ledger["program"]

    def item_verdict(it):
        res = it.get("result")
        if isinstance(res, dict) and res.get("verdict"):
            return res["verdict"]
        return it.get("verdict") or it.get("status")

    customs = {}
    for it in prog.get("custom_queue", []):
        name = it.get("filled_by") or it.get("id")
        customs[name] = {"status": it.get("status"), "verdict": item_verdict(it)}

    cycles = {}
    for cyc in ("cycle2", "cycle3", "cycle4"):
        block = prog.get(cyc, {})
        cycles[cyc] = {it["id"]: {"status": it.get("status"), "verdict": item_verdict(it)}
                       for it in block.get("items", [])}

    gate = {}
    for it in prog.get("cycle3", {}).get("items", []):
        if it["id"] == "data_refresh_revalidation":
            gate = {"item": it["id"], "status": it.get("status"),
                    "earliest_useful_fetch": "2026-12-22 AEDT",
                    "note": (it.get("note") or "")[:400],
                    "gate_check": (it.get("gate_check") or "")[:400]}
    return {"customs": customs, "cycles": cycles, "data_gate": gate}


def runs_history() -> dict:
    if not HISTORY.exists():
        return {"records": 0}
    lines = [ln for ln in HISTORY.read_text(encoding="utf-8").splitlines() if ln.strip()]
    last = json.loads(lines[-1]) if lines else {}
    return {"file": "results/history.jsonl", "records": len(lines),
            "last_run_at_utc": last.get("run_at"),
            "last_n_strategies": last.get("n_strategies"),
            "last_winners": {s: w.get("strategy") for s, w in
                             (last.get("winners_by_final_aud") or {}).items()}}


def drift_report(old: dict | None, new: dict) -> list[str]:
    if not old:
        return []
    diffs = []

    def cmp(path, a, b):
        if a != b:
            diffs.append(f"  {path}: {a!r} -> {b!r}")

    cmp("dataset.bars", old.get("dataset", {}).get("bars"), new["dataset"]["bars"])
    cmp("dataset.last_close", old.get("dataset", {}).get("last_close"), new["dataset"]["last_close"])
    cmp("intraday.bars", old.get("intraday", {}).get("bars"), new["intraday"]["bars"])
    cmp("pool_size", old.get("pool_size"), new["pool_size"])
    for span in SPAN_ORDER:
        o = (old.get("leaderboard_top5", {}).get(span) or [{}])[0].get("strategy")
        n = new["leaderboard_top5"][span][0]["strategy"]
        cmp(f"leader_top1[{span}]", o, n)
    cmp("winner.name", old.get("winner", {}).get("name"), new["winner"]["name"])
    return diffs


def main() -> int:
    campaign = load(CAMPAIGN)
    campaign_tax = load(CAMPAIGN_TAX)
    walkforward = load(WALKFORWARD)
    ledger = load(LEDGER)

    fi = ledger["program"]["phases"]["final_identification"]
    winner_name = fi["result"]["winner"]
    winner_spans = {}
    for span in SPAN_ORDER:
        m = campaign["spans"][span].get(winner_name)
        if m:
            winner_spans[span] = {k: m[k] for k in
                                  ("final_aud", "return_pct", "max_dd_pct", "trades", "fees_aud")
                                  if k in m}

    named = [winner_name, "buy_hold", "asymmetric_trend_exit", "donchian_100_50",
             "supertrend_20_3", "donchian_55_20", "trailing_stop_30", "st_20_4.0"]

    snap = {
        "schema": 1,
        "snapshot_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generated_at_local": (lambda l, lab: f"{l.isoformat(timespec='seconds')} {lab}")(*sydney_now()),
        "generator": "research/strategy-lab/build_metrics.py",
        "model": {
            "start_aud": 10000, "fee_per_side": 0.005, "fills": "same-day close",
            "direction": "long_only", "leverage": False,
            "slippage_spread_modelled": False, "mode": "paper_only",
            "note": "frozen evaluation model; deviations must be labelled separately",
        },
        "dataset": daily_fingerprint(),
        "intraday": intraday_fingerprint(),
        "pool_size": len(campaign["spans"]["10y"]),
        "winner": {
            "name": winner_name,
            "status": "stands (nominated 2026-12-20; not displaced by cycle 2-4 evidence)",
            "rule": "long when close > 100-day SMA, else cash",
            "documented_alternative": fi["result"].get("documented_alternative"),
            "nominated_at_utc": fi["result"].get("evaluated_at"),
            "results_file": fi["result"].get("results_file"),
            "spans": winner_spans,
            "consistency_ranks": consistency_ranks(campaign, named),
            "strict_tail": strict_tail(walkforward),
        },
        "leaderboard_top5": {s: leaderboard_top(campaign, s) for s in SPAN_ORDER},
        "after_tax": after_tax(campaign_tax),
        "research": verdicts_from_ledger(ledger),
        "runs_history": runs_history(),
    }

    old = None
    if OUT.exists():
        try:
            old = load(OUT)
        except Exception:
            old = None

    diffs = drift_report(old, snap)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(snap, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"wrote {OUT}")
    print(f"  pool_size={snap['pool_size']} winner={winner_name}")
    print(f"  dataset: {snap['dataset']['bars']} bars {snap['dataset']['first_date']}..{snap['dataset']['last_date']} last={snap['dataset']['last_close']}")
    print(f"  intraday: {snap['intraday']['bars']} bars {snap['intraday']['first_ts_utc']}..{snap['intraday']['last_ts_utc']}")
    w = snap["winner"]
    print(f"  winner 10y: {w['spans'].get('10y', {})}")
    print(f"  consistency sma100_filter: {w['consistency_ranks'].get(winner_name)}")
    print(f"  strict_tail: {json.dumps(w['strict_tail'])[:300]}")
    print(f"  after_tax leader: {snap['after_tax']['leader_10y']}")
    print(f"  runs_history: {snap['runs_history'].get('records')} records")
    if diffs:
        print("DRIFT vs previous snapshot:")
        print("\n".join(diffs))
    else:
        print("no drift (or first snapshot)")
    return 0


if __name__ == "__main__":
    sys.exit(main())