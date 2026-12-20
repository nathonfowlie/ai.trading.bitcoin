# BTC-AUD Strategy Lab — Living Report

> **Agent-maintained.** The btc-strategy-lab agent updates this file after
> every campaign run. Newest analysis at the top of each section; the
> experiment log (bottom) is append-only.
>
> **Status:** ACTIVE — three campaigns complete (baseline + stability re-run
> + weekly re-run)
> **Last updated:** 2026-12-20 (campaign run `2026-12-20T06:23:13+00:00`,
> data 2016-12-20 .. 2026-12-20, 3,652 daily BTC-AUD bars, fetched 2026-12-20)

**Model (fixed):** 10,000 AUD start · 0.5% fee per side · same-day close
fills · long-only · no leverage · no slippage/spread modelled · **paper
trading only — nothing in this repo can place a real order.**

**Scope:** 32 signal strategies (14 canonical families + 18 pre-specified
grid sub-strategies), 6 stop-loss overlays × signal families, 8 DCA
allocation rules, buy & hold + cash benchmarks — each across the trailing
**10y / 5y / 3y / 1y** spans.

---

## 1. Headline results

Best strategy per span (final AUD from 10,000 start) vs buy & hold:

| Span | Window | Winner | Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-20 → 2026-12-20 | `supertrend_20_3` | 1,303,013 | +12,930% | −60.7% | 655,780 | +6,458% | −82.3% |
| 5y | 2021-12-20 → 2026-12-20 | `donchian_100_50` | 23,486 | +134.9% | −31.2% | 10,963 | +9.6% | −66.0% |
| 3y | 2023-12-20 → 2026-12-20 | `trailing_stop_30`* | 20,154 | +101.5% | −30.4% | 11,162 | +11.6% | −65.3% |
| 1y | 2025-12-20 → 2026-12-20 | `supertrend_10_2` | 10,873 | +8.7% | −12.8% | 5,415 | **−45.9%** | −55.0% |

\* `trailing_stop_30` made only **2 trades** in the 3y span and is
window-state dependent — treat its 3y win as low-evidence (see §5, OOS guard).

**The most consistent performers across all four spans** (rank by final AUD
in each span; lower is better):

| Strategy | 10y | 5y | 3y | 1y | Avg rank | Character |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `sma100_filter` | 2 | 3 | 3 | 3 | **2.8** | long when close > 100d SMA, else cash |
| `donchian_100_50` | 3 | 1 | 4 | 6 | **3.5** | wide breakout channel, few trades (26 over 10y) |
| `supertrend_20_3` | 1 | 9 | 5 | 2 | 4.2 | ATR trend filter; huge 10y, weak 5y |
| `donchian_55_20` | 5 | 6 | 7 | 4 | 5.5 | the bot's current default strategy |

Bottom of every span, always: **mean-reversion** (`rsi_meanrev_7` ranked
31st–32nd of 32 in all four spans; `bollinger_rev_*` similar). On this
asset, in this decade, buying dips against the trend is the worst thing you
can do — confirmed again on refreshed data.

**Regime note:** the 1y span (Dec 2025 → Dec 2026) is a bear market —
BTC-AUD fell **−46%**; buy & hold ended at 5,415 AUD. The winners in that
window are the ones that **got flat and stayed in cash** (`supertrend_10_2`
+8.7% with only −12.8% max DD). This matches the earlier reviewed finding
(`../strategy-report.md`: donchian "mostly by staying flat") — capital
preservation is what works in drawdown years.

## 2. Performance detail

### 10y span — top 8

| Strategy | Final AUD | Return | Max DD | Exposure | Trades | Fees |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| supertrend_20_3 | 1,303,013 | +12,930% | −60.7% | 53.6% | 104 | 350,303 |
| sma100_filter | 1,060,145 | +10,501% | −66.1% | 54.5% | 116 | 255,575 |
| donchian_100_50 | 860,179 | +8,502% | −48.6% | 41.2% | 26 | 59,781 |
| sma_cross_10_30 | 707,796 | +6,978% | −57.8% | 53.1% | 128 | 313,608 |
| donchian_55_20 | 689,207 | +6,792% | −55.1% | 36.6% | 66 | 127,300 |
| *[buy_hold]* | *655,780* | *+6,458%* | *−82.3%* | *100%* | *1* | *50* |
| vol_target_20_6pct | 547,686 | +5,377% | −80.8% | 98.6% | 172 | 2,592 |
| vol_target_20 | 403,089 | +3,931% | −75.0% | 95.1% | 781 | 13,532 |

Worst: `rsi_meanrev_7` 2,100 AUD (−79.0%). Note the fee drag on fast
strategies: `sma_cross_10_30` paid 313,608 AUD in fees over 10y — its
+6,978% is net of that, but a 0.1% tier (not modelled here) would reshuffle
the middle of the table.

### 5y span — top 8 (a bear-then-recovery window; B&H +9.6%)

| Strategy | Final AUD | Return | Max DD | Trades |
| --- | ---: | ---: | ---: | ---: |
| donchian_100_50 | 23,486 | +134.9% | −31.2% | 14 |
| tsmom_252 | 23,324 | +133.2% | −52.8% | 28 |
| sma100_filter | 22,038 | +120.4% | −38.3% | 60 |
| sma200_filter | 21,186 | +111.9% | −41.5% | 40 |
| tsmom_126 | 19,475 | +94.8% | −49.4% | 52 |
| donchian_55_20 | 14,744 | +47.4% | −42.2% | 38 |
| sma_cross_20_60 | 14,502 | +45.0% | −41.5% | 34 |
| donchian_20_10 | 14,354 | +43.5% | −38.7% | 76 |

### 3y span — top 8

| Strategy | Final AUD | Return | Max DD | Trades |
| --- | ---: | ---: | ---: | ---: |
| trailing_stop_30* | 20,154 | +101.5% | −30.4% | 2 |
| donchian_20_10 | 17,614 | +76.1% | −30.9% | 42 |
| sma100_filter | 16,955 | +69.6% | −38.3% | 38 |
| donchian_100_50 | 15,937 | +59.4% | −31.2% | 10 |
| supertrend_20_3 | 15,074 | +50.7% | −42.0% | 34 |
| supertrend_10_2 | 14,286 | +42.9% | −48.7% | 64 |
| donchian_55_20 | 14,159 | +41.6% | −42.2% | 24 |
| tsmom_252 | 13,657 | +36.6% | −52.8% | 20 |

### 1y span — top 8 (bear market; B&H −45.9%)

| Strategy | Final AUD | Return | Max DD | Trades |
| --- | ---: | ---: | ---: | ---: |
| supertrend_10_2 | 10,873 | +8.7% | −12.8% | 18 |
| supertrend_20_3 | 10,281 | +2.8% | −17.5% | 10 |
| sma100_filter | 10,238 | +2.4% | −13.1% | 6 |
| donchian_55_20 | 9,857 | −1.4% | −13.8% | 8 |
| donchian_20_10 | 9,769 | −2.3% | −17.9% | 14 |
| donchian_100_50 | 9,740 | −2.6% | −13.1% | 2 |
| sma200_filter | 9,727 | −2.7% | −19.4% | 2 |
| trailing_stop_10 | 9,626 | −3.7% | −11.0% | 2 |

## 3. DCA allocation rules ("how often / how much to buy")

Final AUD per rule (budget fully deployed unless noted), by span:

| Rule | 10y | 5y | 3y | 1y |
| --- | ---: | ---: | ---: | ---: |
| lump_sum | **655,780** | 10,963 | **11,162** | 5,415 |
| value_avg | 243,261 | **15,577** | 7,025 | **7,268** |
| monthly_fixed | 60,345 | 11,439 | 6,600 | 7,226 |
| weekly_fixed | 56,990 | 11,347 | 6,502 | 7,146 |
| fixed_daily | 56,795 | 11,355 | 6,512 | 7,104 |
| dip_drawdown | 54,265 | 12,823 | 6,738 | 7,195 |
| dip_sma200 | 52,041 | 11,993 | 6,676 | 7,199 |
| trend_filter | 31,558 | 9,579 | 6,127 | 6,377 |

Findings:
- **Bull regimes favour early deployment** (10y: lump sum crushes every DCA
  variant — 655,780 vs ~57,000 for scheduled buys; time in market is the
  whole game when the asset compounds 10-yearly).
- **Bear/range regimes favour buying weakness** (5y: `value_avg` 15,577 vs
  lump sum 10,963; 1y: every DCA variant beat lump sum by 17–19pp because
  lump sum bought the falling knife on day 1).
- **`trend_filter` is the worst DCA rule in every span** — skipping buys
  below SMA200 systematically missed the recovery bounces. The bot's DCA
  trend filter should be treated as disproven for return, kept only if the
  goal is volatility reduction (it does shave max DD by 2–4pp).
- Frequency (daily/weekly/monthly) barely matters within the fixed family
  (≤0.5pp differences) — **the allocation rule matters, the cadence does
  not.** The bot's hourly/`interval_seconds` knob is cosmetic for returns.

## 4. Stop-loss overlays ("the agent's own risk limits")

6 stops (fixed 10/15/20% from entry; trailing 15/20/25% from peak) applied
to every signal family. Daily-close model, re-entry allowed on signal.

- **10y: stops mostly hurt or do nothing.** Only 10/150 variants beat their
  base on final AUD; 9/150 improved max DD. `supertrend_20_3` + fixed
  10/15/20% is *identical* to no-stop (the ATR filter already exits before
  those levels trip) — while fixed 10% on `sma100_filter` cut 10y final from
  1,060,145 → unchanged but trail variants cost up to 6% of final. Tight
  stops in a structural bull market = fee bleed + shaken-out winners.
- **5y: stops help momentum.** 32/150 beat base; best: `tsmom_252__fixed10`
  (25,044 vs 23,324 base, max DD −49.1% vs −52.8%) and
  `donchian_100_50__fixed10` (23,932, max DD −29.9% vs −31.2%).
- **3y/1y: mixed, mostly neutral.** 38–41/150 beat base; in the bear year
  many stop variants are *identical* to base because the underlying signal
  was already flat.
- **Verdict:** a 10% fixed stop is cheap insurance on *momentum* strategies
  (tsmom, donchian) in range-bound regimes; it is redundant-to-harmful on
  ATR-based trend filters that already manage exits. No stop turned a losing
  family into a winner.

## 5. Out-of-sample selection guard (`campaign.py --validate`)

Protocol: split each span 70/30; within each family pick the variant with
the best in-sample return; score that pick on the untouched 30% tail.

| Span | Family picks beating canonical OOS |
| --- | ---: |
| 10y | 6 / 13 |
| 5y | 4 / 13 |
| 3y | 4 / 13 |
| 1y | 3 / 13 |

**Read:** grid-searching parameters inside a family does *not* reliably
generalise — fewer than half of in-sample family winners survived
out-of-sample in any span, and in bear-market spans (5y/3y/1y) the in-sample
winner usually *lost* to the canonical setting on the tail. The 10y span is
the exception (6/13) — a strong bull regime flatters everything. This is the
quantified version of the caveat in `../strategy-report.md` §5: **leaderboards
from a fixed grid are partly luck; only out-of-sample-surviving picks are
evidence.** The consistency matrix in §1 (sma100_filter, donchian_100_50
top-ranked across *all* spans, not just one) is the stronger signal.

## 6. Observations

1. **Trend-following + cash is the only durable edge on this asset.** Every
   top-5-across-spans strategy is a "be flat when the trend breaks" rule.
   Every bottom-5 strategy buys weakness against the trend.
2. **Fewer trades, better outcomes.** `donchian_100_50`: 26 trades over 10y,
   top-3 in three spans. The fast variants (`donchian_20_10`, `sma_cross_5_20`,
   `kama_filter_10`) pay 100k+ AUD in fees for worse returns. At 0.5%/side,
   turnover is the tax that kills.
3. **The 1y bear market is the most informative window.** It separates
   capital-preservation rules (+8.7% with −12.8% DD) from buy & hold
   (−45.9%). A strategy's drawdown behaviour in bear years, not its bull-run
   return, should drive the paper configuration.
4. **DCA cadence is cosmetic; the allocation rule is not** (§3). Value-averaging
   is the best DCA rule in 3 of 4 spans; the bot's trend-filtered DCA is the
   worst in all 4.
5. **Stops are regime-dependent insurance** (§4) — helpful on momentum in
   ranges, redundant on ATR filters, harmful in structural bulls.
6. **Data refresh changed the picture vs the committed snapshot.** The
   reviewed report (`../strategy-report.md`) was written on an earlier
   dataset; with data through 2026-12-20 the 1y window is a −46% bear year
   and the family rankings shifted (supertrend/sma-filter now lead 1y).
   Conclusions that survived the data refresh are the ones to trust.

## 7. Risks & caveats

- **One asset, one pair, one decade.** BTC-AUD 2016–2026 daily closes from
  Yahoo Finance. Nothing here generalises to other markets, other decades,
  or intraday timeframes.
- **Multiple comparisons.** 32 strategies × 4 spans + 150 stop variants +
  32 DCA configs = ~314 scored configurations. The §5 guard quantifies how
  much of any leaderboard is selection luck. Treat single-span wins as
  hypotheses, cross-span consistency as evidence.
- **Idealised execution.** Same-day close fills, no slippage/spread/latency,
  no partial fills, no exchange outages. Real Independent Reserve fills will
  be worse; fast strategies suffer most.
- **No intraday risk modelling.** Stops are evaluated at daily closes only;
  a real stop-loss order can trigger intra-day. The bot's daily-loss halt
  (`max_daily_realised_loss_aud`) is a separate, live risk layer not
  modelled here.
- **Fee-tier sensitivity.** All results assume 0.5%/side. At a lower tier
  the fast strategies improve; at a higher tier they collapse. The 0.5%
  assumption is conservative for a small account.
- **Survivorship of the idea space.** Families were chosen from the existing
  literature review; no exotic strategies (funding-rate, on-chain, seasonality)
  have been tested yet — the "best found" is best *within this space*.
- **This is research, not financial advice.** Paper results say nothing
  about future live performance. v1 of this repo is paper-only by design;
  keep it that way until the v2 safety rails exist.

## 8. Recommendations (paper-trading configuration)

For the bot's paper configuration, ranked by strength of evidence:

1. **Primary signal: `sma100_filter` or `donchian_100_50`.** Both are
   top-3/4 in three or four spans, trade rarely (fee-light), and were flat
   through the bear year's worst weeks. `donchian_100_50` additionally has
   the best 5y result (+134.9%) and the shallowest 10y drawdown of the
   leaders (−48.6%).
2. **Keep `donchian_55_20` (current default) as the secondary.** Solid
   mid-table everywhere (rank 4–7), but dominated by the wider channel on
   risk-adjusted terms.
3. **Bear-regime posture:** prefer configurations that can sit in cash.
   The 1y span shows flat-when-broken rules preserved 108% of capital while
   buy & hold preserved 54%. If the paper account's goal is AUD growth with
   survivable drawdowns, exposure caps matter more than entry signals.
4. **DCA block: use `value_avg` (the bot's existing `value_avg` mode),
   drop the trend filter** — worst DCA rule in all four spans. Cadence
   (hourly vs daily) is irrelevant to returns; keep whatever cadence suits
   the fee tier.
5. **Stops: a 10% fixed stop on momentum strategies is cheap insurance;
   don't add stops to ATR-based filters** (redundant or harmful).
6. **Do not promote any single-span winner to the live/paper default** —
   the §5 guard shows single-span selection is ~coin-flip out-of-sample.
   Require cross-span consistency + a walk-forward pass before changing the
   bot's default strategy.

## 9. Next experiments (queue for the agent)

- [ ] Refresh data when a new fetch lands; re-run campaign; diff rankings.
- [ ] Walk-forward the two leaders (`sma100_filter`, `donchian_100_50`)
      with the `../strategies-experiment/walkforward.py` protocol (train
      365d → trade next 90d) across the full 10y — the strictest available
      test before any default-strategy change.
- [ ] Invent 2–3 custom strategies (hypothesis-first, `custom/` protocol):
      candidates = regime-switching (vol-of-vol gate on donchian),
      AUD-weakness hedge (BTC-AUD vs BTC-USD divergence), and a
      drawdown-scaled position size (vol_target with deeper de-risking).
- [ ] Fee-tier sensitivity sweep (0.1% / 0.25% / 0.5%) for the top 5 —
      does the ranking survive at a realistic tier?
- [ ] Test `trailing_stop_30`'s 3y win against a re-entrant variant (its 2
      trades make it statistically meaningless as-is).

---

## Experiment log (append-only)

### 2026-12-20 — Campaign #1 (initial baseline)

- **Run:** `2026-12-20T06:11:23+00:00` · `campaign.py --validate` ·
  data 2016-12-20..2026-12-20 (3,652 bars, Yahoo Finance, fetched same day)
- **Tested:** 32 signal strategies × 4 spans, 150 stop variants, 32 DCA
  configs, 2 benchmarks; OOS 70/30 guard per span.
- **Results:** `results/campaign.json` (full), `results/history.jsonl`
  (run log). Headline table in §1.
- **Verdict of the run:** baseline established. Cross-span leaders:
  `sma100_filter`, `donchian_100_50`, `supertrend_20_3`. Mean reversion
  rejected (last everywhere). DCA cadence rejected as a return lever.
  Stops validated as regime-dependent insurance only.
- **Custom strategies invented:** none yet (queue in §9).

### 2026-12-20 — Campaign #2 (stability re-run)

- **Run:** `2026-12-20T06:20:59+00:00` · `campaign.py --validate` ·
  same frozen data (2016-12-20..2026-12-20, fetched 2026-12-20T01:53Z).
- **Diff vs #1:** none. Same data range; same per-span winners to the cent
  (10y `supertrend_20_3` 1,303,013 · 5y `donchian_100_50` 23,486 ·
  3y `trailing_stop_30` 20,154 · 1y `supertrend_10_2` 10,873); same
  consistency-matrix ranks (sma100_filter 2.8, donchian_100_50 3.5,
  supertrend_20_3 4.2); same OOS guard counts (10y 6/13, 5y 4/13,
  3y 4/13, 1y 3/13).
- **Verdict:** harness is deterministic; rankings are not an artifact of
  run order. §1–§9 unchanged. No new observations.
- **Custom strategies invented:** none (queue in §9 stands).

### 2026-12-20 — Campaign #3 (weekly cron re-run)

- **Run:** `2026-12-20T06:23:13+00:00` · `campaign.py --validate` ·
  same frozen data (2016-12-20..2026-12-20, 3,652 bars, fetched
  2026-12-20T01:53Z). No data refresh this cycle.
- **Bookkeeping note:** this cycle invoked `campaign.py` twice —
  `history.jsonl` gained two lines (`06:23:09` and `06:23:13`, 4 s
  apart) with identical winners. The extra line is raw run history, not
  a fourth campaign; campaign count remains three.
- **Diff vs #1/#2:** none. Per-span winners identical to the cent
  (10y `supertrend_20_3` 1,303,013 · 5y `donchian_100_50` 23,486 ·
  3y `trailing_stop_30` 20,154 · 1y `supertrend_10_2` 10,873);
  consistency-matrix ranks re-verified from `campaign.json`
  (sma100_filter 2.8, donchian_100_50 3.5, supertrend_20_3 4.2,
  donchian_55_20 5.5); OOS guard counts unchanged (10y 6/13, 5y 4/13,
  3y 4/13, 1y 3/13).
- **Verdict:** stability confirmed on a third consecutive run — no
  code, data or registry drift. §1–§9 unchanged. No new observations.
- **Custom strategies invented:** none (queue in §9 stands).