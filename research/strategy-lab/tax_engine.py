"""Tax overlay for the strategy lab — Australian CGT on trading profits.

Additive to `lab_engine`: the SAME execution model (target-weight
rebalancing, 0.5%/side fee, same-day close fills, long-only, fresh
10,000 AUD start), plus a tax layer:

  * realised P&L tracked per disposal with a FIFO cost base; acquisition
    fees enter the cost base, disposal fees reduce proceeds (the
    ATO-consistent treatment for CGT assets)
  * gains/losses bucketed by Australian financial year (1 Jul - 30 Jun,
    keyed by the year its 30 June falls in); capital losses carry
    forward indefinitely and offset future gains (FY netting)
  * flat marginal rate, default 47% (45% top bracket + 2% Medicare
    levy) with NO CGT discount, per the owner's direction (2026-12-21).
    Law note: current law still grants the 50% discount on assets held
    >= 12 months until 1 July 2027; most trades in these strategies
    hold < 12 months, for which no discount applies anyway, so the
    no-discount assumption is conservative and uniform across strategies.
    The 30% minimum tax / indexation regime starts 1 Jul 2027 — after
    this dataset ends, so it is not modelled.
  * tax is settled on the last trading day of each financial year that
    completes inside the window, paid from cash; if cash is short, BTC
    is force-sold at that day's close to raise it (the forced sale's own
    gain joins that year's P&L; a fixed-point iteration resolves the
    gross-up; any residual is carried as an unpaid liability and
    subtracted at the end — tax is never silently forgiven)
  * at window end the remaining position is deemed closed at the final
    close ("fully realised" basis) so strategies ending in BTC compare
    fairly with strategies ending flat; the final (partial) financial
    year's realised P&L is taxed together with the deemed exit
  * two after-tax values are reported:
      final_aud_after_tax          cash + BTC at the final close, with
        all in-window tax already paid out of cash, open position untaxed
      final_aud_after_tax_realised the same, minus unpaid liabilities and
        the deemed-exit tax — the "close everything out today" figure
        used to rank strategies after tax

Pure standard library. Python 3.11+.
"""
from __future__ import annotations

import sys
from collections import deque
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import lab_engine as eng  # noqa: E402

FEE = eng.FEE
START = eng.START
#: 45% top marginal + 2% Medicare levy. No CGT discount (owner direction).
TAX_RATE = 0.47


def _parse(ds: str) -> date:
    y, m, d = (int(p) for p in ds.split("-"))
    return date(y, m, d)


def fy_ending_year(d: date) -> int:
    """Australian FY key: the calendar year its 30 June falls in.

    2016-12-21 -> 2017 (FY2017 = 2016-07-01 .. 2017-06-30).
    """
    return d.year + 1 if d.month >= 7 else d.year


def _pop_fifo(lots: deque, units: float) -> float:
    """Remove `units` FIFO from the lot queue; return their cost base."""
    cost = 0.0
    left = units
    while left > 1e-12 and lots:
        u, bas = lots[0]
        take = min(u, left)
        frac = take / u if u > 0 else 1.0
        cost += bas * frac
        if take >= u - 1e-12:
            lots.popleft()
        else:
            lots[0][0] = u - take
            lots[0][1] = bas * (1.0 - frac)
        left -= take
    return cost


def simulate_taxed(positions: list[float], closes: list[float], days: list[str],
                   a: int, b: int, fee: float = FEE, start: float = START,
                   tax_rate: float = TAX_RATE) -> dict:
    """Simulate `positions` over [a, b) with the tax overlay.

    With `tax_rate=0` this reproduces `lab_engine.simulate_bounded`
    exactly (same fills, same path) — used as the equivalence test.
    """
    cash, shares = start, 0.0
    lots: deque = deque()          # FIFO cost-basis lots: [units, cost_base]
    open_basis = 0.0               # running total cost base of held units
    curve, fees_paid, trades = [], 0.0, 0
    days_in_market = 0
    tax_paid = 0.0
    unpaid = 0.0
    tax_by_fy: dict[str, float] = {}
    fy_pnl = 0.0                   # realised P&L of the unsettled FY
    loss_cf = 0.0                  # carried-forward capital losses

    # last trading day of each FY that completes inside the window
    fy_end = set()
    for i in range(a, b - 1):
        if fy_ending_year(_parse(days[i])) != fy_ending_year(_parse(days[i + 1])):
            fy_end.add(i)

    def sell_units(units: float, price: float) -> float:
        """Sell `units` BTC at `price`; returns realised P&L of the sale."""
        nonlocal cash, shares, trades, fees_paid, fy_pnl, open_basis
        units = min(units, shares)
        if units <= 1e-12:
            return 0.0
        gross = units * price
        net = gross * (1 - fee)
        cost = _pop_fifo(lots, units)
        shares -= units
        open_basis -= cost
        cash += net
        fees_paid += gross - net
        trades += 1
        realised = net - cost
        fy_pnl += realised
        return realised

    for i in range(a, b):
        price = closes[i]
        equity = cash + shares * price
        target = positions[i]
        if target > 0:
            days_in_market += 1
        target_shares = (target * equity) / price
        delta_value = (target_shares - shares) * price
        if delta_value > 1e-9:  # buy (identical path to lab_engine)
            cost = delta_value * (1 + fee)
            if cost > cash:  # never borrow; scale to what we can afford
                cost = cash
                delta_value = cost / (1 + fee)
                target_shares = shares + delta_value / price
            fees_paid += cost - delta_value
            units_bought = target_shares - shares
            shares = target_shares
            cash -= cost
            trades += 1
            lots.append([units_bought, cost])  # cost base = all cash spent
            open_basis += cost
        elif delta_value < -1e-9:  # sell
            sell_units(shares - target_shares, price)
        curve.append(cash + shares * price)

        if i in fy_end:  # settle this FY's tax on its last trading day
            fy = fy_ending_year(_parse(days[i]))
            taxable = fy_pnl - min(loss_cf, max(0.0, fy_pnl))
            tax_due = tax_rate * max(0.0, taxable)
            for _ in range(30):  # force-sales gross-up (contraction ~0.47/iter)
                shortfall = tax_due - cash
                if shortfall <= 1e-6 * max(1.0, tax_due) or shares <= 1e-12:
                    break
                sell_units(shortfall / (1 - fee) / price, price)
                taxable = fy_pnl - min(loss_cf, max(0.0, fy_pnl))
                tax_due = tax_rate * max(0.0, taxable)
            pay = min(tax_due, max(0.0, cash))
            cash -= pay
            tax_paid += pay
            if tax_due > pay + 1e-9:
                unpaid += tax_due - pay
            tax_by_fy[str(fy)] = round(tax_by_fy.get(str(fy), 0.0) + pay, 2)
            if fy_pnl > 0:
                loss_cf = max(0.0, loss_cf - fy_pnl)
            else:
                loss_cf += -fy_pnl
            fy_pnl = 0.0

    # ---- window end: deemed exit + final partial-FY tax ----
    last_price = closes[b - 1]
    proceeds = shares * last_price * (1 - fee)
    deemed_gain = proceeds - open_basis
    taxable_final = fy_pnl + deemed_gain
    usable = min(loss_cf, max(0.0, taxable_final))
    tax_final_fy = tax_rate * max(0.0, taxable_final - usable)
    # NB: tax_paid already left `cash` at each FY settlement; the final
    # figure subtracts only the unpaid liability and the deemed-exit tax
    final_realised = cash + shares * last_price - unpaid - tax_final_fy
    return {
        "final": cash + shares * last_price,   # in-window tax paid; open pos pre-tax
        "curve": curve,
        "fees": fees_paid,
        "trades": trades,
        "time_in_market_pct": 100 * days_in_market / max(1, len(curve)),
        "tax_paid_in_window": tax_paid,
        "unpaid_tax": unpaid,
        "final_fy_tax": tax_final_fy,
        "final_realised": final_realised,
        "deemed_gain": deemed_gain,
        "tax_by_fy": tax_by_fy,
        "open_shares": shares,
        "open_basis": open_basis,
        "loss_carryforward_left": loss_cf,
    }


def taxed_metrics(sim: dict, positions_slice: list[float], pre: dict,
                  start: float = START) -> dict:
    """Tax metric block joined onto the pre-tax metrics of one run."""
    total_tax = sim["tax_paid_in_window"] + sim["unpaid_tax"] + sim["final_fy_tax"]
    profit = pre.get("profit_aud", 0.0)
    return {
        "final_aud_after_tax": round(sim["final"], 2),
        "final_aud_after_tax_realised": round(sim["final_realised"], 2),
        "return_pct_after_tax_realised": round((sim["final_realised"] / start - 1) * 100, 2),
        "max_dd_pct_after_tax": round(eng.max_drawdown(sim["curve"]), 2),
        "tax_paid_in_window_aud": round(sim["tax_paid_in_window"], 2),
        "unpaid_tax_aud": round(sim["unpaid_tax"], 2),
        "final_fy_tax_aud": round(sim["final_fy_tax"], 2),
        "total_tax_aud": round(total_tax, 2),
        "tax_drag_on_profit_pct": round(100 * total_tax / profit, 1) if profit > 0 else None,
        "fees_aud_after_tax": round(sim["fees"], 2),
        "trades_after_tax": sim["trades"],
        "tax_by_fy": sim["tax_by_fy"],
        "ends_in_position": sim["open_shares"] > 1e-9,
    }
