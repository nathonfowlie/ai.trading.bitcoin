"""Cycle-3 item 2: data refresh revalidation (pre-specified in the ledger).

Hypothesis (pre-specified): rankings and the winner's strict-tail lead are
stable under one additional bar, as in the cycle-2 refresh.

Steps (all on the refreshed dataset, fetched 2026-12-22 10:00 AEDT):
  1. wiring check: sma100_filter (window 100) reproduces campaign.json
     sma100_filter to the cent on all 4 spans + strict tail.
  2. recompute the pre-specified FINAL pool's strict 10y-tail RAs
     (sma100_filter, macd_17_21_12, st_20_4.0 + pool members donchian_100_50,
     momentum_trend_hybrid, drawdown_scaled_sizing) and the B&H tail.
  3. re-rank the full pool per span from the NEW campaign.json and diff vs
     the campaign #4 snapshot (rank moves per span).
  4. verdict: winner holds iff sma100_filter remains top-3 strict-tail RA of
     the FINAL pool AND no rank displacement of the winner's consistency
     standing; any change flagged explicitly.

Writes results/cycle3/data_refresh_revalidation.json. Pure stdlib.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab_engine as eng
from strategies import _pos_sma_filter
from experiment import pos_donchian, pos_macd_cross, pos_supertrend

CUSTOM = HERE / "custom"
POOL = ["sma100_filter", "macd_17_21_12", "st_20_4.0",
        "donchian_100_50", "momentum_trend_hybrid", "drawdown_scaled_sizing"]


def _load_custom(name):
    path = CUSTOM / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"lab_custom_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.build


def build_positions(name, closes):
    if name == "sma100_filter":
        return _pos_sma_filter(closes, 100)
    if name == "macd_17_21_12":
        return pos_macd_cross(closes, 17, 21, 12)
    if name == "st_20_4.0":
        return pos_supertrend(closes, 20, 4.0)
    if name == "donchian_100_50":
        return pos_donchian(closes, 100, 50)
    return _load_custom(name)(closes, 0)


def main() -> None:
    days, closes, doc = eng.load_data()
    n = len(closes)
    spans_idx = eng.span_indices(days)
    a10, b10 = spans_idx["10y"]
    split = a10 + int((b10 - a10) * 0.7)

    new = json.loads((HERE / "results" / "campaign.json").read_text(encoding="utf-8"))
    old = json.loads((HERE / "results" / "snapshots" / "cycle3" / "campaign.json")
                     .read_text(encoding="utf-8"))

    # gap scan: calendar-day holes in the fetched daily series (computed,
    # not hardcoded - the 2026-12-21 bar was absent from the feed across
    # three fetches on 2026-12-22, the same close=None defect that held
    # the 2026-12-20 row for ~13h on 2026-12-21 before recovering).
    from datetime import date as _date

    def _d(s):
        y, m, dd = s.split("-")
        return _date(int(y), int(m), int(dd))

    gaps = []
    for i in range(n - 1):
        delta = (_d(days[i + 1]) - _d(days[i])).days
        if delta > 1:
            gaps.append([days[i], days[i + 1], delta - 1])

    out = {
        "item": "data_refresh_revalidation",
        "data": {"range": [days[0], days[-1]], "bars": n,
                 "fetched_at": doc.get("fetched_at")},
        "gap_check": {
            "has_2026_12_20": "2026-12-20" in days,
            "close_2026_12_20": closes[days.index("2026-12-20")]
            if "2026-12-20" in days else None,
            "has_2026_12_21": "2026-12-21" in days,
            "gaps": gaps,
            "note": "Computed at run time from the fetched series. Any gap is "
                    "disclosed per the span-coverage rule; the dataset is not "
                    "treated as gap-free while gaps remain.",
        },
        "pool_tail": {},
        "wiring_check": {},
        "rank_diff": {},
    }

    # ---- 1+2: FINAL pool strict tails + wiring check ----
    for name in POOL:
        pos = build_positions(name, closes)
        spans_m = {}
        for span_name, (a, b) in spans_idx.items():
            m = eng.evaluate(pos, closes, a, b)
            spans_m[span_name] = {
                "final_aud": m["final_aud"], "return_pct": m["return_pct"],
                "max_dd_pct": m["max_dd_pct"], "exposure_pct": m["exposure_pct"],
                "trades": m["trades"],
            }
        tail = eng.evaluate(pos, closes, split, b10)
        out["pool_tail"][name] = {
            "spans": spans_m,
            "strict_10y_tail": {
                "split_date": days[split],
                "return_pct": tail["return_pct"],
                "max_dd_pct": tail["max_dd_pct"],
                "risk_adjusted": round(eng.risk_adjusted(tail), 2),
                "exposure_pct": tail["exposure_pct"],
                "trades": tail["trades"],
            },
        }
    # B&H tail
    bh_pos = [1.0] * n
    bh_tail = eng.evaluate(bh_pos, closes, split, b10)
    out["pool_tail"]["buy_hold"] = {
        "strict_10y_tail": {
            "return_pct": bh_tail["return_pct"],
            "max_dd_pct": bh_tail["max_dd_pct"],
            "risk_adjusted": round(eng.risk_adjusted(bh_tail), 2),
            "exposure_pct": bh_tail["exposure_pct"],
        }
    }
    # wiring check vs campaign.json (new)
    ok = True
    for span_name in ("10y", "5y", "3y", "1y"):
        cm = new["spans"][span_name]["sma100_filter"]
        sm = out["pool_tail"]["sma100_filter"]["spans"][span_name]
        for k in ("final_aud", "return_pct", "max_dd_pct", "trades"):
            if abs(cm[k] - sm[k]) > 1e-9:
                ok = False
                out["wiring_check"][f"{span_name}.{k}"] = [cm[k], sm[k]]
    out["wiring_check"]["sma100_reproduces_campaign_json"] = ok

    # ---- 3: rank diff across the full pool ----
    for span_name in ("10y", "5y", "3y", "1y"):
        def ranks(doc_):
            entries = doc_["spans"][span_name]
            order = sorted(entries.items(),
                           key=lambda kv: kv[1]["final_aud"], reverse=True)
            return {name: i + 1 for i, (name, _) in enumerate(order)}
        rn, ro = ranks(new), ranks(old)
        moves = []
        for name in sorted(set(rn) | set(ro)):
            a_rank = ro.get(name)
            b_rank = rn.get(name)
            if a_rank is None:
                moves.append({"name": name, "old": None, "new": b_rank,
                              "note": "new to pool"})
            elif a_rank != b_rank:
                moves.append({"name": name, "old": a_rank, "new": b_rank})
        out["rank_diff"][span_name] = {
            "pool_size_new": len(rn), "pool_size_old": len(ro),
            "moves": moves,
            "top5_new": [k for k, v in sorted(rn.items(), key=lambda kv: kv[1])[:5]],
        }

    # ---- 4: verdict inputs ----
    tails = {k: v["strict_10y_tail"]["risk_adjusted"]
             for k, v in out["pool_tail"].items() if k != "buy_hold"}
    ranked = sorted(tails.items(), key=lambda kv: kv[1], reverse=True)
    out["pool_tail_ranking"] = ranked
    out["winner_holds"] = tails.get("sma100_filter") == max(tails.values())

    out_dir = HERE / "results" / "cycle3"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "data_refresh_revalidation.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"data: {days[0]}..{days[-1]} ({n} bars) fetched {doc.get('fetched_at')}")
    print(f"12-20 bar present: {out['gap_check']['has_2026_12_20']} "
          f"close {out['gap_check']['close_2026_12_20']}")
    print(f"wiring check (sma100 vs campaign.json): {ok}")
    print("\nFINAL pool strict 10y-tail RAs (new data):")
    for k, v in ranked:
        t = out["pool_tail"][k]["strict_10y_tail"]
        print(f"  {k:<26} RA {v:>7.2f}  tail {t['return_pct']:>7.1f}%  "
              f"DD {t['max_dd_pct']:>6.1f}%  exp {t['exposure_pct']:>5.1f}%")
    bt = out["pool_tail"]["buy_hold"]["strict_10y_tail"]
    print(f"  {'buy_hold':<26} RA {bt['risk_adjusted']:>7.2f}  tail {bt['return_pct']:>7.1f}%")
    print("\nRank diffs vs campaign #4:")
    for span_name in ("10y", "5y", "3y", "1y"):
        rd = out["rank_diff"][span_name]
        print(f"  [{span_name}] pool {rd['pool_size_old']} -> {rd['pool_size_new']}; "
              f"moves: {rd['moves'] if rd['moves'] else 'none'}")
        print(f"      top5: {rd['top5_new']}")
    print(f"\nwinner strict-tail lead holds: {out['winner_holds']}")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()