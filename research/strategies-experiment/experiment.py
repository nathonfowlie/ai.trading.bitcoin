"""Strategy comparison experiment — canonical families, pre-specified parameters.

DISCIPLINE (the point of this file):
  * Parameters are textbook defaults, chosen BEFORE looking at results. No
    tuning, no iteration on outcomes. If a strategy loses, it loses as
    specified.
  * Same data, fees and execution model as the bot's own backtests:
    - fills at the day's close (like fill_price = "last")
    - 0.5% fee per side (Independent Reserve base tier)
    - long-only, cash otherwise (a personal spot bot does not short)
    - 10,000 AUD start
  * Evaluation window: the LAST 365 days only (2025-12-21 .. 2026-12-20).
    Earlier data is indicator warm-up and is never traded on.

Position sizing for signal strategies: all-in / all-cash (canonical for these
families). This differs from the bot's capped demo runs (500 AUD orders) —
here we measure the STRATEGY, not the risk-limit configuration. DCA keeps its
fixed 13 AUD/day.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "btc-aud-daily-2y.json"

FEE = 0.005
START = 10_000.0
EVAL_DAYS = 365


# --------------------------------------------------------------------------
# indicator helpers
# --------------------------------------------------------------------------
def sma(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = []
    for i in range(len(values)):
        if i + 1 < window:
            out.append(None)
        else:
            out.append(sum(values[i + 1 - window : i + 1]) / window)
    return out


def rsi_wilder(closes: list[float], period: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    if len(closes) <= period:
        return out
    gains, losses = 0.0, 0.0
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0.0)
        losses += max(-d, 0.0)
    avg_gain, avg_loss = gains / period, losses / period
    out[period] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
    for i in range(period + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        avg_gain = (avg_gain * (period - 1) + max(d, 0.0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-d, 0.0)) / period
        out[i] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
    return out


def _ema(values: list[float], window: int) -> list[float | None]:
    """Standard EMA seeded with the SMA of the first `window` values.

    Aligned to `values`; None during warm-up (the first window-1 entries).
    """
    out: list[float | None] = [None] * len(values)
    if len(values) < window:
        return out
    k = 2.0 / (window + 1)
    prev = sum(values[:window]) / window
    out[window - 1] = prev
    for i in range(window, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


# --------------------------------------------------------------------------
# strategies: each returns a position series (0.0 or 1.0) over the FULL data,
# indexed like the input; only the evaluation slice is ever traded.
# --------------------------------------------------------------------------
def pos_buy_hold(n):
    return [1.0] * n


def pos_sma_filter(closes, window=200):
    s = sma(closes, window)
    return [1.0 if (sv is not None and c > sv) else 0.0 for c, sv in zip(closes, s)]


def pos_tsmom(closes, lookback=252):
    out = [0.0] * len(closes)
    for i in range(lookback, len(closes)):
        out[i] = 1.0 if closes[i] > closes[i - lookback] else 0.0
    return out


def pos_donchian(closes, entry=55, exit_=20):
    out = [0.0] * len(closes)
    position = 0.0
    for i in range(len(closes)):
        if i >= entry:
            hi = max(closes[i - entry : i])
            if position == 0 and closes[i] > hi:
                position = 1.0
        if i >= exit_ and position == 1.0:
            lo = min(closes[i - exit_ : i])
            if closes[i] < lo:
                position = 0.0
        out[i] = position
    return out


def pos_sma_cross(closes, fast=10, slow=30):
    out = [0.0] * len(closes)
    sf, ss = sma(closes, fast), sma(closes, slow)
    position = 0.0
    prev_above = None
    for i in range(len(closes)):
        if sf[i] is not None and ss[i] is not None:
            above = sf[i] > ss[i]
            if prev_above is not None and above != prev_above:
                position = 1.0 if above else 0.0
            prev_above = above
        out[i] = position
    return out


def pos_rsi_meanrev(closes, period=14, buy_under=30.0, sell_over=50.0):
    out = [0.0] * len(closes)
    r = rsi_wilder(closes, period)
    position = 0.0
    for i in range(len(closes)):
        if r[i] is not None:
            if position == 0.0 and r[i] < buy_under:
                position = 1.0
            elif position == 1.0 and r[i] > sell_over:
                position = 0.0
        out[i] = position
    return out


def pos_trailing_stop(closes, start_idx: int, stop=0.20):
    """Buy & hold from the evaluation start, with a 20% trailing stop.

    The stop is measured from the peak reached since the evaluation window
    begins (a strategy evaluated on a window must not carry pre-window
    state — otherwise an earlier peak silently disqualifies it from the
    whole window).
    """
    out = [0.0] * len(closes)
    position, peak = 0.0, None
    for i in range(start_idx, len(closes)):
        if position == 0.0 and peak is None:
            position, peak = 1.0, closes[i]  # enter at evaluation start
        peak = max(peak, closes[i])
        if position == 1.0 and closes[i] <= peak * (1 - stop):
            position = 0.0  # once hit, flat for the rest of the window
        out[i] = position
    return out


def pos_bollinger_rev(closes, window=20, num_std=2.0):
    """Bollinger-band mean reversion (textbook 20d, 2 sigma).

    Enter when the close prints BELOW the lower band; exit when it reverts to
    the middle band (the 20d SMA). Long-only, all-in while in position.
    """
    out = [0.0] * len(closes)
    position = 0.0
    for i in range(len(closes)):
        if i + 1 >= window:
            win = closes[i + 1 - window : i + 1]
            mid = sum(win) / window
            std = (sum((c - mid) ** 2 for c in win) / window) ** 0.5
            lower = mid - num_std * std
            if position == 0.0 and closes[i] < lower:
                position = 1.0
            elif position == 1.0 and closes[i] >= mid:
                position = 0.0
        out[i] = position
    return out


def pos_macd_cross(closes, fast=12, slow=26, signal=9):
    """MACD (12/26/9) signal-line crossover.

    MACD line = EMA12 - EMA26; signal = EMA9 of the MACD line. Long while the
    MACD line is above its signal line, flat while below; positions only change
    on the tick the relationship flips (same convention as pos_sma_cross).
    """
    ef, es = _ema(closes, fast), _ema(closes, slow)
    start = slow - 1
    macd = [None] * len(closes)
    for i in range(start, len(closes)):
        macd[i] = ef[i] - es[i]
    sig = _ema([macd[i] for i in range(start, len(closes))], signal)
    out = [0.0] * len(closes)
    position, prev_above = 0.0, None
    for j, i in enumerate(range(start, len(closes))):
        if sig[j] is not None:
            above = macd[i] > sig[j]
            if prev_above is not None and above != prev_above:
                position = 1.0 if above else 0.0
            prev_above = above
        out[i] = position
    return out


def pos_const_mix(n, target=0.5):
    """Constant-mix portfolio: hold a fixed `target` weight in BTC.

    Not a timing signal — simulate() rebalances back to `target` every day, so
    the strategy mechanically buys as price falls and sells as it rises (the
    classic anti-momentum / rebalancing-premium portfolio).
    """
    return [target] * n


def pos_vol_target(closes, window=20, target_vol=0.04):
    """Volatility-managed position sizing (Moreira-Muir style, long-only).

    Weight = min(1, target_vol / realized_vol), realized_vol being the std-dev
    of daily returns over the trailing `window` days. De-risks (less BTC) when
    the market is volatile, re-risks when calm; capped at 1.0 because a personal
    spot bot never borrows. target_vol = 4%/day is a fixed prior for "normal"
    BTC daily vol, chosen before running — not tuned.
    """
    out = [0.0] * len(closes)
    n = len(closes)
    for i in range(window, n):
        rets = [closes[j] / closes[j - 1] - 1.0 for j in range(i - window + 1, i + 1)]
        mean = sum(rets) / window
        var = sum((r - mean) ** 2 for r in rets) / window
        rv = var ** 0.5
        out[i] = min(1.0, target_vol / rv) if rv > 1e-12 else 1.0
    return out


def pos_supertrend(closes, period=10, multiplier=3.0):
    """SuperTrend-style ATR channel trailing trend (long/flat).

    Close-based approximation: the dataset is daily closes only, so true range
    is approximated by the |close-to-close| change and the channel midpoint by
    the rolling highest/lowest close. Long while the close holds above the
    (upward-ratcheted) upper band; flat while it trades below the lower band.
    Textbook 10-period, 3x-ATR defaults.
    """
    n = len(closes)
    out = [0.0] * n
    if n <= period + 1:
        return out
    trend = 0
    final_upper = final_lower = None
    for i in range(period, n):
        tr = [abs(closes[j] - closes[j - 1]) for j in range(i - period + 1, i + 1)]
        atr = sum(tr) / period
        win = closes[i - period + 1 : i + 1]
        mid = (max(win) + min(win)) / 2.0
        ub = mid + multiplier * atr
        lb = mid - multiplier * atr
        if final_upper is None:
            final_upper, final_lower = ub, lb
        else:  # ratchet: upper only falls, lower only rises
            final_upper = ub if (ub < final_upper or closes[i - 1] > final_upper) else final_upper
            final_lower = lb if (lb > final_lower or closes[i - 1] < final_lower) else final_lower
        if closes[i] > final_upper:
            trend = 1
        elif closes[i] < final_lower:
            trend = 0
        out[i] = 1.0 if trend == 1 else 0.0
    return out


def pos_kama_filter(closes, window=10):
    """Kaufman Adaptive Moving Average filter (long while close > KAMA).

    The Efficiency Ratio over `window` days (net change / sum of one-day
    changes) measures how trend-like price is; the KAMA smoothing constant
    slides between a fast (2-day) and slow (30-day) EMA with the ER, so it
    tracks trends quickly and barely moves in chop. Long while the close is
    above the KAMA line.
    """
    n = len(closes)
    out = [0.0] * n
    fast, slow = 2.0 / 3.0, 2.0 / 31.0  # 2/(2+1), 2/(30+1)
    kama_prev = None
    for i in range(window, n):
        direction = abs(closes[i] - closes[i - window])
        volatility = sum(abs(closes[j] - closes[j - 1]) for j in range(i - window + 1, i + 1))
        er = direction / volatility if volatility > 1e-12 else 0.0
        sc = (er * (fast - slow) + slow) ** 2
        kama_prev = closes[i] if kama_prev is None else kama_prev + sc * (closes[i] - kama_prev)
        out[i] = 1.0 if closes[i] > kama_prev else 0.0
    return out


# --------------------------------------------------------------------------
# simulator
# --------------------------------------------------------------------------
def simulate(positions: list[float], closes: list[float], start_idx: int):
    """Trade the position series from start_idx (inclusive) at each close."""
    cash, shares = START, 0.0
    equity_curve, fees_paid, trades = [], 0.0, 0
    prev_pos = 0.0
    days_in_market = 0
    for i in range(start_idx, len(closes)):
        price = closes[i]
        equity = cash + shares * price
        target = positions[i]
        if target > 0:
            days_in_market += 1
        target_shares = (target * equity) / price
        delta_value = (target_shares - shares) * price
        if delta_value > 1e-9:  # buy
            cost = delta_value * (1 + FEE)
            if cost > cash:  # never borrow; scale to what we can afford
                cost = cash
                delta_value = cost / (1 + FEE)
                target_shares = shares + delta_value / price
            fee = cost - delta_value
            fees_paid += fee
            shares = target_shares
            cash -= cost
            trades += 1
        elif delta_value < -1e-9:  # sell
            sell_value = -delta_value
            proceeds = sell_value * (1 - FEE)
            fee = sell_value - proceeds
            fees_paid += fee
            shares = target_shares
            cash += proceeds
            trades += 1
        prev_pos = target
        equity_curve.append(cash + shares * closes[i])
    return {
        "final": cash + shares * closes[-1],
        "curve": equity_curve,
        "fees": fees_paid,
        "trades": trades,
        "time_in_market_pct": 100 * days_in_market / len(equity_curve),
    }


def simulate_dca(closes: list[float], start_idx: int, amount: float = 13.0):
    """The bot's DCA: spend `amount` AUD per day (fee inside the amount)."""
    cash, shares = START, 0.0
    fees_paid, curve = 0.0, []
    for i in range(start_idx, len(closes)):
        price = closes[i]
        spend = min(amount, cash)
        fee = spend * FEE / (1 + FEE)
        gross = spend - fee
        shares += gross / price
        cash -= spend
        fees_paid += fee
        curve.append(cash + shares * price)
    return {
        "final": cash + shares * closes[-1],
        "curve": curve,
        "fees": fees_paid,
        "trades": len(curve),
        "time_in_market_pct": 100.0,
    }


def max_drawdown(curve: list[float]) -> float:
    peak, mdd = curve[0], 0.0
    for v in curve:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    return mdd * 100


def main():
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    days, closes = doc["days"], doc["closes"]
    n = len(closes)
    start_idx = n - EVAL_DAYS  # evaluation window = last 365 days
    print(f"data: {days[0]} .. {days[-1]} ({n} days)")
    print(f"evaluation: {days[start_idx]} .. {days[-1]} ({EVAL_DAYS} days)\n")

    strategies = {
        "Buy & hold": pos_buy_hold(n),
        "SMA200 filter": pos_sma_filter(closes, 200),
        "TSMOM 252d": pos_tsmom(closes, 252),
        "Donchian 55/20": pos_donchian(closes, 55, 20),
        "SMA cross 10/30": pos_sma_cross(closes, 10, 30),
        "RSI(14) mean-revert": pos_rsi_meanrev(closes, 14, 30.0, 50.0),
        "Trailing stop 20%": pos_trailing_stop(closes, start_idx, 0.20),
    }

    results = {}
    header = f"{'strategy':<22} {'final AUD':>10} {'return':>8} {'maxDD':>8} {'trades':>7} {'fees':>8} {'in mkt':>7}"
    print(header)
    print("-" * len(header))
    for name, positions in strategies.items():
        r = simulate(positions, closes, start_idx)
        ret = (r["final"] / START - 1) * 100
        mdd = max_drawdown(r["curve"])
        results[name] = {
            "final_aud": round(r["final"], 2),
            "return_pct": round(ret, 2),
            "max_drawdown_pct": round(mdd, 2),
            "trades": r["trades"],
            "fees_aud": round(r["fees"], 2),
            "time_in_market_pct": round(r["time_in_market_pct"], 1),
        }
        print(
            f"{name:<22} {r['final']:>10.2f} {ret:>7.2f}% {mdd:>7.2f}% "
            f"{r['trades']:>7} {r['fees']:>8.2f} {r['time_in_market_pct']:>6.1f}%"
        )

    # DCA (fixed AUD schedule, like the bot)
    r = simulate_dca(closes, start_idx, 13.0)
    ret = (r["final"] / START - 1) * 100
    mdd = max_drawdown(r["curve"])
    results["DCA 13 AUD/day"] = {
        "final_aud": round(r["final"], 2),
        "return_pct": round(ret, 2),
        "max_drawdown_pct": round(mdd, 2),
        "trades": r["trades"],
        "fees_aud": round(r["fees"], 2),
        "time_in_market_pct": 100.0,
    }
    print(
        f"{'DCA 13 AUD/day':<22} {r['final']:>10.2f} {ret:>7.2f}% {mdd:>7.2f}% "
        f"{r['trades']:>7} {r['fees']:>8.2f} {100.0:>6.1f}%"
    )

    out = {
        "data_source": doc["source"],
        "fetched_at": doc["fetched_at"],
        "evaluation_window": [days[start_idx], days[-1]],
        "model": {
            "fee_per_side": FEE,
            "fill": "same-day close",
            "sizing": "all-in/all-cash for signals; DCA fixed 13 AUD/day",
            "start_aud": START,
            "long_only": True,
        },
        "results": results,
    }
    (HERE / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"\nwrote {HERE / 'results.json'}")


if __name__ == "__main__":
    main()
