# Strategy research — replication files

This directory makes the repo self-contained: it holds the **strategy research
report** that shaped the bot, plus **every file needed to replicate it** — the
experiment harnesses, the frozen market-data files, and the raw results of each
run. The bot itself lives in `bot/` at the repo root; nothing here is imported
by the bot or its tests (this is research material, kept separate by design).

## What is here

| Path | What it is |
| --- | --- |
| `strategy-report.md` | The reviewed strategy research report (copied verbatim from the research session). Sections: strategies evaluated → testing strategy → results → key insights → **§5 caveats** → risks → final recommendation. |
| `strategies-experiment/experiment.py` | Canonical 14-family cross-strategy comparison on the 2-year dataset; writes `results.json` (the top-level one). Pre-specified textbook parameters, no tuning. |
| `strategies-experiment/spans_eval.py` | 5y / 3y / 1y side-by-side comparison (14 families + DCA) on the 10-year dataset; writes `spans-eval/results.json`. |
| `strategies-experiment/walkforward.py` | Walk-forward *selection* test (train 365d → trade next 90d, quarterly rebalance); writes `walkforward/results.json`. |
| `strategies-experiment/dca_variants.py` | DCA allocation-rule variants (fixed, value-averaging `w = 1/price`, grid/martingale stress); writes `dca-variants/results.json`. The value-averaging rule here is what the bot's `dca` `mode = "value_avg"` ports. |
| `strategies-experiment/expanded_eval.py` | Expanded evaluation on the 10-year dataset; writes `expanded-eval/results.json`. |
| `strategies-experiment/grid_sim.py` | Grid / martingale-style averaging stress test (rejected — see report §3.5); writes `grid/results.json`. |
| `strategies-experiment/fetch_long_history.py` | Fetches the 2-year daily dataset → `data/btc-aud-daily-2y.json`. |
| `strategies-experiment/fetch_10y.py` | Fetches the 10-year daily dataset → `data/btc-aud-daily-10y.json`. |
| `strategies-experiment/data/*.json` | The **frozen** daily BTC-AUD close datasets (committed). |
| `strategies-experiment/results.json` + `spans-eval/`, `walkforward/`, `dca-variants/`, `expanded-eval/`, `grid/` | Raw results of each run, exactly as the harnesses wrote them. |

## Path note (important)

`strategy-report.md` references harness paths like `strategies-experiment/…`
and `strategies-experiment/data/…`. **In this repo those paths mean
`research/strategies-experiment/…`** — the report is reproduced verbatim (it is
the reviewed artefact), so its references were not rewritten; this note is the
mapping. Everything else in the report (numbers, tables, conclusions) is
unchanged.

## How to replicate

Requirements: **Python 3.11+**. No third-party packages are needed:

* the harnesses are pure standard library (no `requests`, no pandas/numpy);
* the two `fetch_*.py` scripts use `urllib.request` (stdlib) — and you do
  **not** need to run them at all: the datasets they download are committed
  under `strategies-experiment/data/`, so **results reproduce offline** from
  the frozen files.

Run each harness from the repo root (paths inside the harnesses resolve
relative to the harness file, so working directory does not matter):

```powershell
python research/strategies-experiment/experiment.py       # -> strategies-experiment/results.json
python research/strategies-experiment/spans_eval.py       # -> strategies-experiment/spans-eval/results.json
python research/strategies-experiment/walkforward.py      # -> strategies-experiment/walkforward/results.json
python research/strategies-experiment/dca_variants.py     # -> strategies-experiment/dca-variants/results.json
python research/strategies-experiment/expanded_eval.py    # -> strategies-experiment/expanded-eval/results.json
python research/strategies-experiment/grid_sim.py         # -> strategies-experiment/grid/results.json
```

Each re-run overwrites its `results.json` with freshly computed (identical,
deterministic) numbers. To refresh the market data from source instead of the
frozen files (needs network):

```powershell
python research/strategies-experiment/fetch_long_history.py   # data/btc-aud-daily-2y.json
python research/strategies-experiment/fetch_10y.py            # data/btc-aud-daily-10y.json
```

## Model assumptions (shared by every harness)

Identical across all experiments, and the same model the bot's backtests use:

* **Fee**: 0.5% per side (Independent Reserve base tier), charged on fills.
* **Execution**: fills at the day's **close** (same-day close), no slippage,
  no partial fills, no spread, no latency.
* **Start**: 10,000 AUD per run.
* **Long-only**: cash when not in a position; no shorting, no leverage
  (a personal spot bot does not short).
* **Pre-specified parameters**: textbook defaults chosen *before* looking at
  results — no tuning, no iteration on outcomes. If a strategy loses, it loses
  as specified.

## The report's §5 caveats, in brief

Read the report's §5 (and §6, risks) in full — but the headline caveats are:

* **One asset, one decade, one pair.** BTC-AUD daily 2016–2026; nothing
  generalises to other assets, markets or decades.
* **Span selection flatters some strategies.** The full-10y window starts at
  the 2016 bottom (flatters trend-followers / buy & hold); the walk-forward
  span flatters DCA and understates buy & hold. Always read a result with its
  span.
* **Daily closes only, idealised execution.** No intraday data, no order-book
  depth, no spread; the 0.5%/side fee is a base-tier assumption.
* **The 1y DCA row is not apples-to-apples** — the bot's 13 AUD/day schedule
  deploys only ≈4,745 AUD over a year.
* **Selection risk despite pre-specification.** Scoring 14 families across
  several spans is a multiple-comparisons problem; the "winner" is
  span-dependent for exactly this reason.
* **Past performance is not future results.**

This research is **not financial, legal or tax advice**; see the report and
the repo README for the full compliance framing (personal funds only, paper
trading only in v1).