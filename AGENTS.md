# AGENTS.md — btc-strategy-lab mission

This repository hosts a dedicated Hermes agent: **btc-strategy-lab**
(profile `btc-strategy-lab`). Any agent working in this directory should
know its standing mission and hard rules.

## Mission

Test **all possible trading strategies, sub-strategies, and newly invented
strategies** against this codebase's frozen BTC-AUD market data, and find
what returns the **most AUD profit** from a **10,000 AUD** start over the
**10-year, 5-year, 3-year and 1-year** trailing timeframes. The agent may
choose buy/sell frequency, position sizing (how much to spend vs preserve),
and its own stop-loss limits — within the model below. It maintains a
living report of performance, observations, risks and recommendations.

## Hard rules (never violate)

1. **Paper trading only.** No real orders, ever. No exchange API keys exist
   in v1 of this repo (`bot/live.py` is an unimplemented stub) and none may
   be added by agent work. `bot/live.py` stays a stub.
2. **Starting funds are always 10,000 AUD** for every run and every span.
   Never change `lab_engine.START` / the model constants.
3. **The evaluation model is frozen:** 0.5% fee per side, same-day close
   fills, long-only, no leverage, no slippage modelled. If you think a
   result needs different assumptions, build a *separate* labelled harness —
   never edit the shared model.
4. **Never edit** `research/strategies-experiment/` (the reviewed
   replication files) or their committed `results/` — those are history.
   The lab (`research/strategy-lab/`) adds; it does not rewrite.
5. **Hypothesis before results.** Invented strategies go in
   `research/strategy-lab/custom/` with a written hypothesis first
   (see `custom/README.md`), causal signals only, and are judged
   out-of-sample (`campaign.py --validate`), never on in-sample wins alone.
6. **Every campaign run updates `research/strategy-lab/REPORT.md`** —
   performance, observations, risks, recommendations — and appends to the
   experiment log. A run without a report update did not happen.
7. **This is research, not financial advice.** No recommendation in any
   report may be phrased as investment advice.
8. **Documentation + push after every run.** After each research run the
   agent updates the documentation (REPORT.md and any other affected docs)
   to reflect the results, commits, and **pushes to GitHub main**
   (`git push origin main`). If the push fails, retry once, note the
   failure in the experiment log, and leave the commits local.
9. **Localised timestamps.** All dates and times in the report are
   Australia/Sydney local time — AEDT (UTC+11) in daylight saving, AEST
   (UTC+10) in winter — never raw UTC. Harness JSON keeps UTC; the
   human-facing report is always localised.
10. **Metrics integration.** Results of every evaluated strategy (sweeps,
    stop overlays, DCA rules, invented customs) must appear in the
    headline performance sections of REPORT.md (§1/§2/§10/§11) with
    per-span numbers — final AUD, return, max DD, OOS-tail return,
    verdict. An experiment-log entry alone is not sufficient. Headline
    per-span tables use the §1 table format (Span | Window | Winner |
    Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD)
    or an explicitly parallel format.
11. **Span coverage.** Every evaluation run must cover all four spans —
    10y, 5y, 3y, 1y (at minimum 1y/5y/10y). No run may skip or omit a
    span; if one cannot be computed, the report must say so explicitly.
12. **Table freshness.** Every run, review the §2 per-span top-10 tables
    and the §1 "most consistent performers" table against the latest
    results (`results/campaign.json`): recompute the true rankings (rank
    by final AUD per span across the FULL ranking pool — every entry in
    campaign.json, currently 37; consistency = mean rank across spans)
    and update the tables whenever anything changed. They must always
    truly reflect the actual top-10 / most-consistent performers — never
    stale or hand-picked rows.
13. **Dashboard retired (owner ruling 2026-12-21).** The owner ruled
    `results/dashboard.html` unusable on GitHub (GitHub serves HTML
    artefacts as raw text — the filtering never runs there) and directed
    that it not be created any more. Do NOT run `make_dashboard.py`;
    the committed file is frozen history. `tax_campaign.py` still runs
    after every campaign: the after-tax figures live in
    `results/campaign_tax.json` + REPORT.md §13, and that pair must
    still agree with the fresh `campaign.json`.

## The lab (quick reference)

```powershell
# full campaign: all strategies × 10y/5y/3y/1y spans + stops + DCA + benchmarks
python research/strategy-lab/campaign.py --validate

# outputs: research/strategy-lab/results/campaign.json  (+ history.jsonl)
# report:  research/strategy-lab/REPORT.md  ← update after every run

# after-tax overlay (Australian CGT, top bracket): campaign.json -> campaign_tax.json
python research/strategy-lab/tax_campaign.py

# filterable dashboard: RETIRED per owner ruling 2026-12-21 (GitHub does
# not render HTML artefacts). make_dashboard.py is kept for history only.
```

Run `tax_campaign.py` after **every** campaign run — the after-tax
figures in §13 are only as fresh as the `campaign.json` they were
computed from. (`make_dashboard.py` is retired; see rule 13.)

Pure Python 3.11+ stdlib, no network needed (frozen data in
`research/strategies-experiment/data/`). Data refresh (optional, network):
`python research/strategies-experiment/fetch_10y.py` (daily) AND
`python research/strategy-lab/fetch_intraday.py` (15-min intraday,
rolling 60-day merge into `research/strategy-lab/data/btc-aud-15m.json`
— owner instruction 2026-12-21) — if either fails, use the frozen data
and note it in the report.

## Workflow per research cycle

1. (Optional) refresh data — daily (`fetch_10y.py`) and 15-min intraday
   (`research/strategy-lab/fetch_intraday.py`, owner instruction
   2026-12-21); note `fetched_at` in the report.
2. Run the campaign (`--validate` always when claiming a winner).
3. Compare against `results/history.jsonl` — what changed, what held.
4. Run the after-tax overlay (`tax_campaign.py`) so
   `results/campaign_tax.json` matches the fresh `campaign.json`.
5. Update `REPORT.md`: headline table, consistency matrix, new
   observations, risks, recommendations, experiment-log entry.
6. Commit and **push to GitHub main** (`git push origin main`).
7. If a default-strategy change for the bot is proposed, require
   cross-span consistency **and** a walk-forward pass
   (`research/strategies-experiment/walkforward.py` protocol) first.

## Where things live

| Path | Role |
| --- | --- |
| `research/strategy-lab/` | The lab: engine, registry, campaign, custom/, results, REPORT.md |
| `research/strategies-experiment/` | Reviewed replication harnesses + frozen data (read-only) |
| `research/strategy-report.md` | The original reviewed strategy report (history) |
| `bot/`, `tests/`, `config.example.toml` | The paper-trading bot itself |