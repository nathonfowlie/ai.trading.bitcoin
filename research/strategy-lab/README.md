# Strategy lab — continuous strategy research for the BTC-AUD bot

The workspace for the **btc-strategy-lab** Hermes agent: it tests every
registered trading strategy, sub-strategy, and self-invented strategy to find
what returns the most **AUD profit** from a **10,000 AUD** start over the
**10y / 5y / 3y / 1y** trailing spans — **paper trading only**.

Built on the discipline of `../strategies-experiment/` (same frozen data,
same fee/fill model, same 10k start) and adds what continuous research needs:
trailing spans, stop-loss overlays, a sub-strategy grid, DCA frequency
variants, custom-strategy discovery, and an out-of-sample selection guard.

## Files

| Path | What it is |
| --- | --- |
| `lab_engine.py` | Spans, bounded simulator, stop-loss overlays, unified metrics |
| `strategies.py` | Registry: 14 canonical families, 18 grid sub-strategies, 6-stop grid, 8 DCA rules, `custom/` discovery |
| `campaign.py` | The runner: everything × every span → `results/campaign.json` + `results/history.jsonl` |
| `custom/` | Agent-invented strategies (auto-discovered; see `custom/README.md`) |
| `results/` | Campaign outputs (committed — they are the research record) |
| `REPORT.md` | **The living report**: performance, observations, risks, recommendations. The agent maintains it. |

## Running

Python 3.11+, pure stdlib, no network needed (frozen data):

```powershell
python research/strategy-lab/campaign.py               # full campaign (all spans, stops, DCA)
python research/strategy-lab/campaign.py --validate    # + out-of-sample selection guard
python research/strategy-lab/campaign.py --spans 5,1   # subset
python research/strategy-lab/campaign.py --no-stops --no-custom   # quick core pass
```

Runtime: seconds (pure-Python loops over ~3,650 daily bars).

## Model (fixed — do not drift from `../strategies-experiment/`)

- **Start: 10,000 AUD**, every run, every span. Never changed.
- Fee **0.5%/side** (Independent Reserve base tier), fills at the day's
  **close**, no slippage/spread/latency, long-only, never borrow.
- Spans are **trailing calendar windows** anchored to the dataset's last day
  (10y = full dataset). Position series are causal over the full history, so
  indicators are warm at every span start.
- **Paper only.** No exchange credentials exist anywhere in this repo (v1
  design); nothing here can place a real order.

## The honest-caveats rules (read `../strategy-report.md` §5 too)

1. One asset, one decade, one pair (BTC-AUD 2016–2026, Yahoo Finance daily
   closes). Nothing generalises to other markets or decades.
2. Scoring ~40 variants × 4 spans is a **multiple-comparisons problem** —
   the top of any leaderboard is partly luck. That is why `--validate`
   exists and why REPORT.md quotes out-of-sample numbers next to in-sample
   ones.
3. Daily closes only: no intraday stops, no spread, idealised execution.
4. Span selection flatters different families (the 10y window starts at the
   2016 bottom). Always read a result with its span.
5. Past performance is not future results. This is research, **not financial
   advice**.