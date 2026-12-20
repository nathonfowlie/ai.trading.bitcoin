"""Diagnostic: is the regime gate actually binding? Counts entries and
gate-blocked days for regime_gated_donchian vs plain donchian_55_20 per span.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import lab_engine as eng
import strategies as reg

HERE = Path(__file__).resolve().parent


def load_module(path):
    spec = importlib.util.spec_from_file_location("diag_target", path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def entries(pos):
    return sum(1 for i in range(1, len(pos)) if pos[i] > 0 and pos[i - 1] == 0)


def main():
    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days)
    mod = load_module(HERE / "custom" / "regime_gated_donchian.py")

    # rebuild the gate internally to count blocked entries
    P = mod.PARAMS
    atr_w, gate_lb = P["atr_window"], P["gate_lookback"]
    n = len(closes)
    absret = [0.0] * n
    for i in range(1, n):
        prev = closes[i - 1]
        absret[i] = abs(closes[i] / prev - 1.0) if prev > 0 else 0.0
    atrpct = [None] * n
    for i in range(atr_w - 1, n):
        atrpct[i] = sum(absret[i - atr_w + 1 : i + 1]) / atr_w

    def gate_open(i):
        if i < gate_lb + atr_w - 1:
            return False
        win = [v for v in atrpct[i - gate_lb + 1 : i + 1] if v is not None]
        today = atrpct[i]
        if today is None or len(win) != gate_lb:
            return False
        return today <= mod._median(win)

    plain = reg.CANONICAL["donchian_55_20"]["build"](closes, 0)
    gated = mod.build(closes, 0)

    # count raw donchian breakout signals (closes[i] > prior 55d high) and
    # whether the gate was open on that day, per span
    print(f"{'span':<5} {'plain_ent':>9} {'gated_ent':>9} {'breakouts':>9} "
          f"{'gate_closed_on_breakout':>24} {'gate_open_days%':>15}")
    print("-" * 80)
    for span, (a, b) in spans_idx.items():
        breakouts = 0
        blocked = 0
        open_days = 0
        elig = 0
        for i in range(max(a, 55), b):
            hi = max(closes[i - 55 : i])
            if closes[i] > hi:
                breakouts += 1
                elig += 1
                if gate_open(i):
                    open_days += 1
                else:
                    blocked += 1
        # overall gate-open fraction over the span (for eligible days only)
        pct = 100.0 * open_days / elig if elig else float("nan")
        print(f"{span:<5} {entries(plain[a:b]):>9} {entries(gated[a:b]):>9} "
              f"{breakouts:>9} {blocked:>24} {pct:>14.1f}%")


if __name__ == "__main__":
    main()