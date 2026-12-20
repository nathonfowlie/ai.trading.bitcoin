"""Where exactly do gated and plain donchian positions differ? Per span:
count differing days on the full span and on the 70/30 OOS tail, and list the
first few differing dates. Explains why some OOS tails come out identical.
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


def main():
    days, closes, doc = eng.load_data()
    spans_idx = eng.span_indices(days)
    mod = load_module(HERE / "custom" / "regime_gated_donchian.py")
    plain = reg.CANONICAL["donchian_55_20"]["build"](closes, 0)
    gated = mod.build(closes, 0)

    print(f"{'span':<5} {'split':<11} {'full_diff_days':>14} {'tail_diff_days':>14} "
          f"{'first_diff_in_tail':<16}")
    print("-" * 75)
    for span, (a, b) in spans_idx.items():
        split = a + int((b - a) * 0.7)
        full_diff = sum(1 for i in range(a, b) if gated[i] != plain[i])
        tail_diff = sum(1 for i in range(split, b) if gated[i] != plain[i])
        first_tail = ""
        for i in range(split, b):
            if gated[i] != plain[i]:
                first_tail = f"{days[i]} (g={gated[i]},p={plain[i]})"
                break
        print(f"{span:<5} {days[split]:<11} {full_diff:>14} {tail_diff:>14} "
              f"{first_tail:<16}")


if __name__ == "__main__":
    main()