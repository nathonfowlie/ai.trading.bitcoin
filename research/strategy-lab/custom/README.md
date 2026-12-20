# Custom (invented) strategies

This directory is where the strategy-lab agent records strategies it
**invents itself**. The campaign discovers every `*.py` file here
automatically — no registration needed. Files starting with `_` are
skipped (templates, notes).

## Contract

Each module must define:

```python
def build(closes: list[float], a: int) -> list[float]:
    """Return a position series over the FULL history: 0.0 (cash) .. 1.0 (all-in).

    `closes` is the full daily BTC-AUD close series; `a` is the evaluation
    window start (some strategies — trailing stops — track state from `a`).
    Only [a, end) is ever traded, but the series must be defined everywhere.
    Signals must be CAUSAL: day i may use closes[0..i] only.
    """
```

Optional module-level attributes (recorded with the result):

```python
NAME = "my_strategy"        # display name (default: filename)
HYPOTHESIS = "..."          # or just put it in the module docstring — first line is used
FAMILY = "my_family"        # grouping for the OOS validation (default: "custom")
PARAMS = {...}              # any tunables, recorded for reproducibility
```

## Protocol (hypothesis first — this is the discipline that matters)

1. **Write the hypothesis BEFORE running anything.** Why should this edge
   exist? What regime does it exploit? What would falsify it? One paragraph
   in the module docstring. A strategy without a hypothesis is curve-fitting
   with extra steps.
2. Implement `build()`, keep it causal, keep it long-only (no shorting, no
   leverage — personal spot bot).
3. Run the campaign: `python research/strategy-lab/campaign.py --validate`
4. **Judge it out-of-sample, not in-sample.** The `--validate` guard picks
   each family's best variant on a 70% head and scores it on the untouched
   30% tail. An invented strategy that only wins in-sample is rejected.
5. Record the verdict in `REPORT.md` (experiment log): hypothesis, result,
   verdict (keep / reject / needs work), and why.

## Guardrails

- Position weights must stay in `[0.0, 1.0]` — the simulator scales to
  afford, but out-of-range weights distort the metrics.
- No lookahead: nothing computed from data after day i may influence day i's
  weight (the engine cannot catch this; the author must).
- Fees are 0.5%/side and fills are same-day close — a strategy that only
  works with finer timing will not survive the model.
- Never edit `../strategies-experiment/` (the reviewed replication files) or
  `bot/` from here; the lab adds, it does not rewrite history.