"""DCA-variant experiment — does HOW you dollar-cost-average matter?

"DCA" is a design space, not one strategy. This tests pre-specified
allocation rules against each other on the same 10 years of daily BTC-AUD
(2016-12-20 .. 2026-12-20), same 0.5%/side fee model, long-only spot.

FAIR-COMPARISON FRAMEWORK (the whole point):
  Each variant is a daily weight w(t) >= 0. Actual daily spend is
      amount(t) = BUDGET * w(t) / sum(w)
  so weight-based variants deploy exactly BUDGET (10,000 AUD) and differ ONLY
  in the SHAPE of deployment (when/how much they buy). This isolates the
  allocation rule from the funding schedule.
  Exception: dip_reserve holds a cash reserve and may not fully deploy; its
  final value includes the leftover cash.

Variants (textbook, parameters fixed BEFORE running — no tuning):
  1. fixed          w = 1                       (the bot's rule)
  2. lump_sum       w = 1 on day 0 only         (== buy & hold)
  3. value_avg      w = 1 / price               (spend more AUD when cheap)
  4. dip_sma200     w = 1, or 2 when close < SMA200
  5. dip_drawdown   w = 1 + 2*|drawdown from running ATH|
  6. trend_filter   w = 1 when close > SMA200 else 0
  7. dip_reserve    80% spread evenly + 20% released in 5 equal chunks at
                    -20/-30/-40/-50/-60% drawdown-from-ATH steps

Benchmarks over the identical span: buy & hold, cash.
Reference: the bot's literal config (13 AUD/day until cash runs out).

Start-date robustness: re-runs the weight variants from several representative
start dates and counts how often each beats plain fixed DCA (the walk-forward
showed start date dominates results, so one span is not enough).
"""
from __future__ import annotations

import json
from pathlib import Path

from experiment import FEE, max_drawdown, sma

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "btc-aud-daily-10y.json"
OUT = HERE / "dca-variants"
BUDGET = 10_000.0
BOT_DAILY = 13.0
RESERVE_FRAC = 0.20
RESERVE_STEPS = (-0.20, -0.30, -0.40, -0.50, -0.60)


def load():
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    return doc["days"], doc["closes"]


def running_ath(closes):
    """All-time-high up to (and including) each day."""
    ath, out = 0.0, []
    for c in closes:
        ath = max(ath, c)
        out.append(ath)
    return out


# ---- weight functions: return one weight per day in span [a, b) -----------
def w_fixed(closes, a, b):
    return [1.0] * (b - a)


def w_lump(closes, a, b):
    w = [0.0] * (b - a)
    w[0] = 1.0
    return w


def w_value(closes, a, b):
    return [1.0 / closes[i] for i in range(a, b)]


def w_dip_sma(closes, sma200, a, b):
    return [1.0 + (1.0 if (sma200[i] is not None and closes[i] < sma200[i]) else 0.0)
            for i in range(a, b)]


def w_dip_dd(closes, ath, a, b):
    return [1.0 + 2.0 * ((ath[i] - closes[i]) / ath[i] if ath[i] > 0 else 0.0)
            for i in range(a, b)]


def w_trend(closes, sma200, a, b):
    return [1.0 if (sma200[i] is not None and closes[i] > sma200[i]) else 0.0
            for i in range(a, b)]

# ---- runners ---------------------------------------------------------------
def _buy(cash, btc, spend, price):
    """Spend `spend` AUD at `price`; fee is inside the spend. Returns (cash, btc, fee)."""
    fee = spend * FEE / (1 + FEE)
    gross = spend - fee
    return cash - spend, btc + gross / price, fee


def run_weighted(w, closes, a, b):
    """Normalize weights so total spend == BUDGET exactly; deploy evenly-shaped."""
    total_w = sum(w)
    curve, fees, trades = [], 0.0, 0
    cash, btc = BUDGET, 0.0
    for k, wi in enumerate(w):
        i = a + k
        price = closes[i]
        if wi > 0 and total_w > 0:
            spend = min(BUDGET * wi / total_w, cash)
            if spend > 0:
                cash, btc, fee = _buy(cash, btc, spend, price)
                fees += fee
                trades += 1
        curve.append(cash + btc * price)
    final = cash + btc * closes[b - 1]
    return {"final_aud": round(final, 2), "return_pct": round((final / BUDGET - 1) * 100, 2),
            "max_dd_pct": round(max_drawdown(curve), 2), "deployed": round(BUDGET - cash, 2),
            "trades": trades, "fees_aud": round(fees, 2)}


def run_dip_reserve(closes, ath, a, b):
    """80% spread evenly; 20% held back, released in 5 chunks as drawdown deepens."""
    n = b - a
    base_spend = BUDGET * (1.0 - RESERVE_FRAC) / n
    chunk = BUDGET * RESERVE_FRAC / len(RESERVE_STEPS)
    cash, btc, fees, trades = BUDGET, 0.0, 0.0, 0
    curve = []
    released = [False] * len(RESERVE_STEPS)
    for k in range(n):
        i = a + k
        price = closes[i]
        spend = base_spend
        dd = (ath[i] - price) / ath[i] if ath[i] > 0 else 0.0
        for s, milestone in enumerate(RESERVE_STEPS):
            if not released[s] and dd <= milestone:
                released[s] = True
                spend += chunk
        spend = min(spend, cash)
        if spend > 0:
            cash, btc, fee = _buy(cash, btc, spend, price)
            fees += fee
            trades += 1
        curve.append(cash + btc * price)
    final = cash + btc * closes[b - 1]
    return {"final_aud": round(final, 2), "return_pct": round((final / BUDGET - 1) * 100, 2),
            "max_dd_pct": round(max_drawdown(curve), 2), "deployed": round(BUDGET - cash, 2),
            "trades": trades, "fees_aud": round(fees, 2),
            "reserve_chunks_released": sum(released)}


def run_bot_dca(closes, a, b):
    """The bot's literal config: 13 AUD/day until cash runs out (NOT normalized)."""
    cash, btc, fees, trades = BUDGET, 0.0, 0.0, 0
    curve = []
    for i in range(a, b):
        price = closes[i]
        spend = min(BOT_DAILY, cash)
        if spend > 0:
            cash, btc, fee = _buy(cash, btc, spend, price)
            fees += fee
            trades += 1
        curve.append(cash + btc * price)
    final = cash + btc * closes[b - 1]
    return {"final_aud": round(final, 2), "return_pct": round((final / BUDGET - 1) * 100, 2),
            "max_dd_pct": round(max_drawdown(curve), 2), "deployed": round(BUDGET - cash, 2),
            "trades": trades, "fees_aud": round(fees, 2)}


def run_buy_hold(closes, a, b):
    """Buy everything on day a (== lump_sum), explicit benchmark."""
    cash, btc, fee = _buy(BUDGET, 0.0, BUDGET, closes[a])
    curve = [btc * closes[i] for i in range(a, b)]
    final = btc * closes[b - 1]
    return {"final_aud": round(final, 2), "return_pct": round((final / BUDGET - 1) * 100, 2),
            "max_dd_pct": round(max_drawdown(curve), 2),
            "deployed": round(BUDGET - cash, 2), "trades": 1, "fees_aud": round(fee, 2)}


def run_cash():
    return {"final_aud": BUDGET, "return_pct": 0.0, "max_dd_pct": 0.0,
            "deployed": 0.0, "trades": 0, "fees_aud": 0.0}

def weights_for(name, closes, sma200, ath, a, b):
    if name == "fixed":
        return w_fixed(closes, a, b)
    if name == "lump_sum":
        return w_lump(closes, a, b)
    if name == "value_avg":
        return w_value(closes, a, b)
    if name == "dip_sma200":
        return w_dip_sma(closes, sma200, a, b)
    if name == "dip_drawdown":
        return w_dip_dd(closes, ath, a, b)
    if name == "trend_filter":
        return w_trend(closes, sma200, a, b)
    raise KeyError(name)


WEIGHT_NAMES = ["fixed", "lump_sum", "value_avg", "dip_sma200", "dip_drawdown", "trend_filter"]


def first_index_on_or_after(days, date_str):
    for i, d in enumerate(days):
        if d >= date_str:
            return i
    return None


START_DATES = ["2017-01-01", "2017-12-01", "2018-07-01", "2019-07-01", "2020-03-20",
               "2021-04-15", "2021-11-10", "2022-06-20", "2023-01-10", "2024-01-10",
               "2025-01-10"]


def robustness(days, closes, sma200, ath):
    """Re-run the weight variants from several start dates; count wins vs fixed DCA."""
    n = len(closes)
    wins_fixed = {name: 0 for name in WEIGHT_NAMES}
    wins_bh = {name: 0 for name in WEIGHT_NAMES}
    rows = []
    for sd in START_DATES:
        ai = first_index_on_or_after(days, sd)
        if ai is None or ai >= n - 30:
            continue
        finals = {}
        for name in WEIGHT_NAMES:
            w = weights_for(name, closes, sma200, ath, ai, n)
            finals[name] = run_weighted(w, closes, ai, n)["final_aud"]
        bh = run_buy_hold(closes, ai, n)["final_aud"]
        for name in WEIGHT_NAMES:
            if name != "fixed" and finals[name] > finals["fixed"]:
                wins_fixed[name] += 1
            if name != "lump_sum" and finals[name] > bh:
                wins_bh[name] += 1
        rows.append({"start": days[ai],
                     "returns_pct": {name: round((finals[name] / BUDGET - 1) * 100, 2)
                                     for name in WEIGHT_NAMES},
                     "buy_hold_return_pct": round((bh / BUDGET - 1) * 100, 2)})
    return {"rows": rows, "windows": len(rows),
            "wins_vs_fixed_dca": wins_fixed, "wins_vs_buy_hold": wins_bh}

def main():
    days, closes = load()
    n = len(closes)
    sma200 = sma(closes, 200)
    ath = running_ath(closes)
    a, b = 0, n  # full span: every regime, no cherry-picked window

    variants = {name: run_weighted(weights_for(name, closes, sma200, ath, a, b), closes, a, b)
                for name in WEIGHT_NAMES}
    variants["dip_reserve"] = run_dip_reserve(closes, ath, a, b)
    benchmarks = {
        "buy_hold": run_buy_hold(closes, a, b),
        "bot_dca_13_day": run_bot_dca(closes, a, b),
        "cash": run_cash(),
    }

    rob = robustness(days, closes, sma200, ath)

    print(f"data: {days[0]} .. {days[-1]} ({n} days)   span = FULL 10y, budget {BUDGET:,.0f} AUD\n")
    hdr = f"{'variant':<14} {'final AUD':>12} {'return':>9} {'maxDD':>8} {'deployed':>10} {'trades':>7} {'fees':>8}"
    print(hdr)
    print("-" * len(hdr))
    for name, r in sorted(variants.items(), key=lambda kv: -kv[1]["final_aud"]):
        print(f"{name:<14} {r['final_aud']:>12,.2f} {r['return_pct']:>8.2f}% {r['max_dd_pct']:>7.2f}% "
              f"{r['deployed']:>10,.2f} {r['trades']:>7} {r['fees_aud']:>8,.2f}")
    print("-" * len(hdr))
    for name, r in benchmarks.items():
        print(f"{name:<14} {r['final_aud']:>12,.2f} {r['return_pct']:>8.2f}% {r['max_dd_pct']:>7.2f}% "
              f"{r['deployed']:>10,.2f} {r['trades']:>7} {r['fees_aud']:>8,.2f}")

    print(f"\nstart-date robustness ({rob['windows']} windows):")
    print(f"  wins vs plain fixed DCA: {rob['wins_vs_fixed_dca']}")
    print(f"  wins vs buy & hold:      {rob['wins_vs_buy_hold']}")

    OUT.mkdir(exist_ok=True)
    (OUT / "results.json").write_text(json.dumps({
        "span": {"start": days[a], "end": days[b - 1], "days": b - a},
        "budget_aud": BUDGET, "fee_rate": FEE,
        "variants": variants, "benchmarks": benchmarks, "robustness": rob,
    }, indent=2), encoding="utf-8")
    print(f"\nwrote {OUT / 'results.json'}")


if __name__ == "__main__":
    main()
