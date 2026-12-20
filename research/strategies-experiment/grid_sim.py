"""Grid-trading simulator — the one canonical family left untested.

Grid trading is a mechanical, range-bound strategy: place buy orders on a ladder
of prices BELOW the market and sell orders ABOVE it. Each time price dips one
grid step you buy a fixed quantity; each time it rises one step you sell that
quantity, pocketing the grid spacing minus fees. It harvests sideways chop and
is structurally mismatched with a strong one-way trend (it keeps selling into a
rally and keeps buying into a slide).

FAIR-COMPARISON DISCIPLINE (same as the other experiments):
  * Parameters are pre-specified textbook-style defaults, fixed BEFORE running:
      - geometric grid, 5% spacing per level
      - the grid is RE-ANCHORED every 90 days around the current close. This is
        how grid bots are actually run over long horizons: BTC moved 180x over
        this decade (1,044 -> 188,550 AUD), so a single fixed grid cannot span
        it. Re-anchoring is causal (uses only the current close), not lookahead.
      - band = +/- 12 levels around the anchor (a ~+80% / -44% geometric band)
      - each grid step trades a quantity worth STEP_AUD = budget/24 AUD valued
        at the anchor price, so a full 12-level decline deploys ~half the budget
      - fills at the LIMIT (grid level) price, faithful to how grid bots work;
        long-only spot, 0.5%/side fee, 10,000 AUD start (experiment.py model)
  * No tuning. If it loses, it loses as specified.

SIMULATOR CORRECTNESS (v2 — fixed after audit of the first run):
  The first version bought AND sold at the same grid level (a lot bought
  crossing level j downward was sold crossing level j upward), so every round
  trip was gross-flat and the grid only ever paid fees. Real grids pair each
  buy one level BELOW with a sell one level ABOVE: a lot bought crossing level
  j downward is only sellable when price crosses level j+1 UPWARD. This version
  tracks per-level lots ("holdings") and enforces that pairing. BTC held across
  a re-anchor joins a fungible carry pool, sellable at any upward-crossed level
  (paired lots are preferred when both exist). Audited invariants (single-account
  model — `btc` is always the true total holding; sum(paired lots) + carry == btc):
    bought_btc - sold_btc == final_btc         (BTC conservation)
    cash never negative, no inventory negative, every sell sourced from a
    paired lot or the carry pool (no naked sells).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from experiment import FEE, START, max_drawdown

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "btc-aud-daily-10y.json"
OUT = HERE / "grid" / "results.json"

# --- pre-specified parameters (fixed before running; no tuning) ---
SPACING = 0.05          # 5% geometric grid
REANCHOR_DAYS = 90      # re-center the grid every quarter
HALF_LEVELS = 12        # +/- 12 levels around the anchor
LEVELS_TOTAL = 2 * HALF_LEVELS          # 24 intervals, cells 0..24
STEP_AUD = START / LEVELS_TOTAL         # AUD per grid step at the anchor price


def load():
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    return doc["days"], doc["closes"]


def run_grid(closes, start_idx, end_idx=None, days=None):
    """Run the re-anchoring geometric grid from start_idx to end_idx (exclusive)."""
    n = len(closes)
    end = n if end_idx is None else min(end_idx, n)
    cash, btc = START, 0.0
    curve, trace = [], []
    buys = sells = paired_sells = carry_sells = 0
    fees = 0.0
    bought_btc = sold_btc = 0.0

    anchor = closes[start_idx]
    g = 1.0 + SPACING
    lg = math.log(g)
    idx = HALF_LEVELS                       # current price cell: levels[idx] <= close < levels[idx+1]
    step_qty = STEP_AUD / anchor            # BTC per grid step at this anchor
    holdings = {}                           # level j -> list of lot qtys bought at L(j); sellable at L(j+1)
    carry = 0.0                             # BTC carried across re-anchors; sellable at any crossed level

    def level_price(j):
        return anchor * (g ** (j - HALF_LEVELS))

    for i in range(start_idx, end):
        price = closes[i]
        # re-anchor: re-center the grid on today's close (keep cash & inventory)
        if i > start_idx and (i - start_idx) % REANCHOR_DAYS == 0:
            anchor = price
            idx = HALF_LEVELS
            step_qty = STEP_AUD / anchor
            # single-account model: btc is ALWAYS the true total holding; carry is
            # just the sub-ledger of BTC not tied to a paired lot.
            carry += sum(q for lst in holdings.values() for q in lst)
            holdings = {}                   # stale lots void; their BTC joins the carry pool

        # which cell does today's close fall in?
        idx_new = int(math.floor(HALF_LEVELS + math.log(price / anchor) / lg))
        idx_new = max(0, min(LEVELS_TOTAL, idx_new))

        if idx_new < idx:                    # price fell: buy at each crossed level
            for j in range(idx, idx_new, -1):
                lp = level_price(j)
                cost = step_qty * lp
                total = cost * (1 + FEE)
                if total > cash:             # never borrow; scale to what we can afford
                    total = cash
                    cost = total / (1 + FEE)
                if cost <= 0:
                    continue
                fee = total - cost
                qty = cost / lp
                cash -= total
                btc += qty
                bought_btc += qty
                holdings.setdefault(j, []).append(qty)
                buys += 1
                fees += fee
        elif idx_new > idx:                  # price rose: sell at each crossed level
            for j in range(idx + 1, idx_new + 1):
                lp = level_price(j)
                lot_list = holdings.get(j - 1)
                qty = 0.0
                if lot_list:                 # paired lot: bought at L(j-1), sell target L(j)
                    qty = sum(lot_list)
                    del holdings[j - 1]
                    paired_sells += 1
                elif carry > 1e-12:          # carried inventory: sell up to one step
                    qty = min(step_qty, carry)
                    carry -= qty
                    carry_sells += 1
                else:                       # nothing to sell: long-only, no naked sells
                    continue
                proceeds = qty * lp
                fee = proceeds * FEE
                cash += proceeds - fee
                btc -= qty
                sold_btc += qty
                sells += 1
                fees += fee
        idx = idx_new
        equity = cash + btc * price
        curve.append(equity)
        if (i - start_idx) % 365 == 0:
            trace.append({"day": i - start_idx, "date": days[i] if days else None,
                          "equity": round(equity, 2), "cash": round(cash, 2),
                          "btc": round(btc, 6)})

    final = curve[-1]
    # --- audited invariants (single-account model: sum(paired lots) + carry == btc) ---
    assert cash >= -1e-9, f"negative cash {cash}"
    assert btc >= -1e-9 and carry >= -1e-9, "negative inventory"
    assert abs((bought_btc - sold_btc) - btc) < 1e-9, "BTC conservation violated"
    return {
        "span_days": end - start_idx,
        "final_aud": round(final, 2),
        "return_pct": round((final / START - 1) * 100, 2),
        "max_dd_pct": round(max_drawdown(curve), 2),
        "buys": buys, "sells": sells,
        "paired_sells": paired_sells, "carry_sells": carry_sells,
        "fees_aud": round(fees, 2),
        "final_btc": round(btc, 6),
        "final_cash": round(cash, 2),
        "trace": trace,
    }


def run_buy_hold(closes, a, b):
    """Buy everything on day a (fee-adjusted), hold to day b-1."""
    qty = (START / (1 + FEE)) / closes[a]
    curve = [qty * closes[i] for i in range(a, b)]
    final = curve[-1]
    return {"final_aud": round(final, 2), "return_pct": round((final / START - 1) * 100, 2),
            "max_dd_pct": round(max_drawdown(curve), 2), "trades": 1}


WF_START, WF_END = 365, 3605  # the walk-forward span, for apples-to-apples comparison


def main():
    days, closes = load()
    n = len(closes)
    spans = [("FULL 10Y", 0, n), ("LAST 365D", n - 365, n), ("WALK-FORWARD SPAN", WF_START, WF_END)]

    print(f"data: {days[0]} .. {days[-1]} ({n} days)   grid: {SPACING:.0%} geometric, "
          f"+/-{HALF_LEVELS} levels, re-anchor {REANCHOR_DAYS}d\n")
    hdr = f"{'span':<20} {'strategy':<12} {'final AUD':>12} {'return':>9} {'maxDD':>8} {'buys':>6} {'sells':>6} {'fees':>9}"
    results = {}
    for label, a, b in spans:
        grid = run_grid(closes, a, b, days=days)
        bh = run_buy_hold(closes, a, b)
        results[label] = {"grid": grid, "buy_hold": bh, "span": [days[a], days[b - 1]]}
        print(f"=== {label} ({days[a]} .. {days[b - 1]}) ===")
        print(hdr)
        print("-" * len(hdr))
        print(f"{label:<20} {'grid':<12} {grid['final_aud']:>12,.2f} {grid['return_pct']:>8.2f}% "
              f"{grid['max_dd_pct']:>7.2f}% {grid['buys']:>6} {grid['sells']:>6} {grid['fees_aud']:>9,.2f}")
        print(f"{label:<20} {'buy_hold':<12} {bh['final_aud']:>12,.2f} {bh['return_pct']:>8.2f}% "
              f"{bh['max_dd_pct']:>7.2f}% {1:>6} {0:>6} {0.0:>9,.2f}")
        print(f"  grid breakdown: {grid['paired_sells']} paired sells (spread harvested) + "
              f"{grid['carry_sells']} carry sells; ends {grid['final_btc']} BTC + {grid['final_cash']:,.2f} AUD")
        print()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"params": {"spacing": SPACING, "reanchor_days": REANCHOR_DAYS,
                                          "half_levels": HALF_LEVELS, "step_aud": round(STEP_AUD, 2)},
                               "spans": results}, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()