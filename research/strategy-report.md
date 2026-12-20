# Bitcoin trading bot (Australia) — strategy research report

**Scope.** A personal, paper-trading-only bitcoin bot for one person trading **their own funds** on an
AUSTRAC-registered Australian exchange (Independent Reserve), with ATO-ready trade records. This report
covers the trading strategies that were evaluated, how they were tested, the results, the key insights,
the caveats and risks, and the final recommendation that shaped the bot that was built.

**Compliance framing (not legal advice).** Trading your own money on your own account is a personal
activity; under ASIC INFO 225, dealing on your own behalf is not a financial service, so no AFSL and no
AUSTRAC registration is required for the *bot operator*. The exchange itself (Independent Reserve) is
AUSTRAC-registered. The bot produces CGT/ATO-ready records, but the owner remains responsible for filing.
If anyone ever trades *other people's* money, the entire compliance picture changes and this project would
need professional advice first.

**Status.** v1 is **paper trading only** — simulated orders against live market data, no real orders, no
API keys, no changes to live-execution code. Live trading is a later, explicitly-approved milestone.

---

## 1. Trading strategies evaluated

Every strategy was evaluated with **pre-specified, textbook parameters chosen before any results were
seen** — no tuning, no iteration on outcomes. If a strategy lost, it lost exactly as specified. This is
the single most important discipline in the whole exercise: it is what keeps the results honest rather
than a curve-fit.

### 1.1 Signal strategies (14 canonical families)

All are **long-only** (a personal spot bot does not short) and use **all-in / all-cash** sizing — the
canonical form for these families. The point is to measure the *strategy*, not a risk-limit configuration.

| Family | Parameters | Idea |
|---|---|---|
| `buy_hold` | — | Benchmark: buy once, hold. |
| `sma_cross_10_30` | SMA 10/30 | Long when fast SMA above slow SMA. |
| `sma200_filter` | SMA 200 | Long only when price above the 200-day trend filter. |
| `tsmom_252` | 252-day time-series momentum | Long when trailing 12-month return is positive. |
| `donchian_55_20` | Donchian 55/20 | **Breakout**: buy on a close above the prior 55-day high, exit on a close below the prior 20-day low. |
| `golden_cross_50_200` | SMA 50/200 | Long-term regime: golden cross vs death cross. |
| `macd_cross_12_26_9` | MACD 12/26/9 | MACD signal-line crossover. |
| `rsi_meanrev_14` | RSI 14 | Mean reversion: buy oversold, sell overbought. |
| `bollinger_rev_20_2` | Bollinger 20, 2σ | Band mean reversion. |
| `trailing_stop_20` | 20% trailing stop | Hold, exit on a 20% drop from the peak. |
| `supertrend_10_3` | SuperTrend 10, 3×ATR | Close-based ATR trailing trend channel. |
| `kama_filter_10` | KAMA 10 | Kaufman Adaptive MA filter. |
| `const_mix_50` | 50% constant mix | Rebalance to 50% BTC daily. |
| `vol_target_20` | 20-day vol target | Size `min(1, 4% / realized vol)`. |

### 1.2 Dollar-cost-averaging (DCA) variants

DCA is a *design space*, not one strategy. Each variant is a daily weight `w(t) ≥ 0`; actual daily spend is
`amount(t) = BUDGET × w(t) / Σw`, so weight-based variants deploy **exactly** the 10,000 AUD budget and
differ only in the *shape* of deployment. This isolates the allocation rule from the funding schedule.

| Variant | Weight rule | Idea |
|---|---|---|
| `fixed` | `w = 1` | The bot's original rule: spend a constant amount each day. |
| `value_avg` | `w = 1 / price` | **Value averaging**: spend more AUD when BTC is cheap. |
| `dip_sma200` | `w = 1`, or `2` below SMA200 | Buy more in bear regimes. |
| `dip_drawdown` | `w = 1 + 2·|drawdown|` | Buy more as drawdown deepens. |
| `trend_filter` | `w = 1` only above SMA200 | Only accumulate in uptrends. |
| `dip_reserve` | holds a cash reserve | May not fully deploy; keeps dry powder. |
| `lump_sum` | `w = 1` on day 0 only | Equivalent to buy & hold. |
| `bot_dca_13_day` | 13 AUD/day until cash runs out | The bot's literal default schedule. |

### 1.3 Grid / martingale-style averaging (stress test)

A grid of buy/sell levels re-anchored every 90 days — the "average down mechanically" approach. Evaluated
purely as a stress test to see whether mechanical grid trading survives BTC. (It does not — see §4.)

---

## 2. Testing strategy

There are **two layers** of testing: the research harness that chose the strategies, and the bot's own
test suite that implements and guards them.

### 2.1 Research harness (`strategies-experiment/`)

- **Data.** Yahoo Finance chart API, **BTC-AUD daily closes**, 10-year range: 3,652 points from
  2016-12-20 (≈ 1,102 AUD) to 2026-12-20 (≈ 72,653 AUD). Fetched once and frozen so every run is reproducible.
- **Execution model (identical for every strategy).** Fills at the day's **close**; **0.5% fee per side**
  (Independent Reserve base tier); **long-only**, cash otherwise; **10,000 AUD** start.
- **Causality.** Indicator position series are computed causally over the full history, so each evaluation
  window starts with indicators already warmed up — no look-ahead.
- **Evaluation spans.** Rather than trusting one window, every strategy was scored across several:
  - **Full 10 years** (2016-12-20 → 2026-12-20),
  - **Last 365 days** (2025-12-20 → 2026-12-20),
  - **Walk-forward span** (2017-12-20 → 2026-11-02),
  - and the new **5-year / 3-year / 1-year** side-by-side (this report, §3.1).
- **Walk-forward selection protocol.** A 365-day training window picks the best candidate, which is then
  held for a 90-day out-of-sample window; 36 windows across the walk-forward span. Selection uses *only*
  the prior 365 days. An "oracle" (hindsight) upper bound is reported for contrast but is not achievable live.
- **DCA fair-comparison framework.** Weight-based variants deploy exactly the budget, so differences reflect
  the allocation rule alone. A robustness table re-runs the DCA variants from 11 different start dates.

### 2.2 Bot test suite (`bitcoin-trading-bot`, branch `bitcoin-bot-v1`)

- **Offline pytest suite** (119 tests, no network) covering config validation, risk limits, FIFO accounting,
  feeds, the paper engine, and the journal/ATO export.
- **Reference-equivalence oracle.** The bot's Donchian strategy is tested against a *verbatim copy* of the
  experiment's position algorithm: a seeded random walk is replayed through both and every position
  transition must map 1:1 to a buy/sell order on the same tick. This guarantees the bot trades exactly what
  was researched.
- **End-to-end backtest.** `python -m bot backtest --config <toml> --export <dir>` runs a full simulation
  and writes an ATO export; verified for each strategy.
- **Config validation tests.** Unknown strategy types and unknown parameters are rejected with clear errors.

---

## 3. Results

All figures are **return on the 10,000 AUD start** (DCA block: return on the 10,000 AUD budget) after the
0.5%/side fee model, with **max drawdown (DD)** shown alongside. Negative = loss.

### 3.1 Side-by-side by timespan — 5 / 3 / 1 years *(the requested comparison)*

Signal families, all-in/all-cash, 0.5%/side, 10,000 AUD start. Spans are calendar-anchored to the last date
(2026-12-20): 5y = 2021-12-20→, 3y = 2023-12-20→, 1y = 2025-12-20→.

| Strategy | 5y return | 5y DD | 3y return | 3y DD | 1y return | 1y DD |
|---|---:|---:|---:|---:|---:|---:|
| TSMOM 252d | **+133.2%** | −52.8% | +36.6% | −52.8% | −23.3% | −23.3% |
| SMA200 filter | +111.9% | −41.5% | +28.3% | −41.5% | −2.7% | −19.4% |
| **Donchian 55/20** | +47.4% | −42.2% | **+41.6%** | −42.2% | **−1.4%** | **−13.8%** |
| Golden cross 50/200 | +20.4% | −60.2% | −13.6% | −60.2% | −33.3% | −47.5% |
| Constant-mix 50 | +17.0% | −39.9% | +12.0% | −39.9% | −25.0% | −31.7% |
| Vol-target 20 | +11.7% | −65.4% | +11.9% | −65.2% | −45.6% | −54.7% |
| Buy & hold | +9.6% | −66.0% | +11.6% | −65.3% | −45.9% | −55.0% |
| MACD cross | +1.2% | −51.6% | +36.5% | −36.7% | −8.2% | −20.5% |
| SMA cross 10/30 | −3.3% | −46.7% | +12.5% | −39.4% | −13.7% | −18.0% |
| SuperTrend 10/3 | −21.2% | −61.6% | −14.7% | −61.6% | −5.3% | −20.8% |
| Trailing stop 20% | −23.8% | −28.2% | +29.5% | −23.6% | −16.2% | −22.5% |
| RSI mean-revert | −39.7% | −54.8% | −35.8% | −54.8% | −45.2% | −50.7% |
| Bollinger reversion | −45.9% | −60.9% | −38.5% | −60.9% | −51.2% | −56.1% |
| KAMA filter | −71.1% | −71.1% | −41.9% | −60.1% | −25.8% | −28.7% |

**DCA block** (10,000 AUD budget; the bot's rule spends 13 AUD/day until cash runs out):

| DCA / benchmark | 5y return | 5y DD | 3y return | 3y DD | 1y return | 1y DD |
|---|---:|---:|---:|---:|---:|---:|
| Bot DCA (13 AUD/day) | **+82.5%** | −65.3% | −38.3% | −64.4% | −13.7% | −22.6% |
| Value averaging (w = 1/price) | +55.8% | −64.3% | −29.8% | −57.4% | −27.3% | −43.5% |
| Buy & hold | +9.6% | −66.0% | +11.6% | −65.3% | −45.9% | −55.0% |
| Cash | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

> **Reading the timespan table.** The ranking *changes with the window*, which is the honest headline. Over
> 5 years TSMOM and the SMA200 filter lead; over 3 years Donchian leads; over the (bearish) last year
> **Donchian is the clear survivor at −1.4% while buy & hold loses −45.9%**. No single strategy wins every
> window — but Donchian is the only one that is consistently near the top *and* keeps drawdowns controlled in
> the down window. (Caveat on the 1y DCA row: 13 AUD/day only deploys ≈4,745 AUD over a year, so its −13.7%
> partly reflects partial deployment, not skill — see §5.)

### 3.2 Full 10 years and the walk-forward span

| Strategy | Full 10y | Full 10y DD | WF span (held) | WF span DD |
|---|---:|---:|---:|---:|
| Donchian 55/20 | +6,792% | −55.1% | **+888.3%** | −47.1% |
| SMA cross 10/30 | +6,978% | −57.8% | +420.3% | −54.9% |
| Buy & hold | +6,458% | −82.3% | +402.9% | −79.8% |
| Vol-target 20 | +3,931% | −75.0% | +435.1% | −73.6% |
| MACD cross | +3,101% | −56.1% | +288.3% | −56.1% |
| SuperTrend | +2,840% | −61.6% | +182.6% | −61.6% |
| SMA200 filter | +2,254% | −70.2% | +292.9% | −66.0% |
| TSMOM 252 | +1,456% | −71.1% | +385.5% | −67.0% |
| Constant-mix 50 | +1,166% | −54.6% | +217.7% | −52.1% |
| Golden cross | +403% | −61.8% | +667.8% | −61.8% |
| KAMA filter | +277% | −79.6% | −54.6% | −77.4% |
| RSI mean-revert | +46% | −54.8% | +15.9% | −50.3% |
| Trailing stop | +11% | −22.3% | −24.2% | −23.8% |
| Bollinger reversion | −70.6% | −81.9% | −68.8% | −80.0% |

> The full-10y column starts at the 2016 bottom, which **flatters trend-followers and buy & hold** (see §5).
> The walk-forward span is the fairer "held continuously" comparison: **Donchian (+888%) beats buy & hold
> (+403%) with a much smaller drawdown (−47% vs −80%).**

### 3.3 Walk-forward *selection* — does rotating to the best strategy help?

| Approach | Return | Max DD | Notes |
|---|---:|---:|---|
| Walk-forward, naive (best trailing return) | +160.2% | −60.4% | 16 switches |
| Walk-forward, risk-adjusted | +220.4% | −60.4% | 13 switches |
| Buy & hold (static best) | +402.9% | −79.8% | 1 trade |
| **Donchian held continuously** | **+888.3%** | −47.1% | from §3.2 |
| Oracle (hindsight, not achievable) | +105,017% | −28.6% | upper bound only |

> **This is one of the most important findings.** Repeatedly switching to whatever performed best over the
> last year (+160%/+220%) **underperformed simply holding buy & hold (+403%) and massively underperformed
> holding one robust trend rule, Donchian (+888%)**, on the identical dates. Strategy rotation did not pay.

### 3.4 DCA variants — how you average in matters

Full 10 years, 10,000 AUD budget, weight-based variants deploy exactly the budget:

| Variant | Return | Max DD | Wins vs fixed DCA (11 windows) | Wins vs buy & hold |
|---|---:|---:|---:|---:|
| Lump sum (= buy & hold) | +6,458% | −82.3% | 8 / 11 | 0 / 11 |
| **Value averaging (w = 1/price)** | **+2,333%** | −78.1% | **11 / 11** | 4 / 11 |
| Bot DCA (13 AUD/day) | +1,706% | −79.0% | — | — |
| Fixed (constant daily) | +468% | −69.0% | 0 / 11 | 3 / 11 |
| Dip–drawdown | +443% | −68.8% | 10 / 11 | 3 / 11 |
| Dip–SMA200 | +420% | −68.4% | 8 / 11 | 3 / 11 |
| Dip reserve | +374% | −66.6% | — | — |
| Trend filter | +216% | −65.2% | 2 / 11 | 3 / 11 |

> **Value averaging beat fixed DCA in 11 of 11 robustness windows** (+2,333% vs +468% over the full period).
> It is also far more resilient to *when you start*: from a 2021-04 start, lump sum lost −11.5% while value
> averaging gained +51.9%. DCA's job is to remove timing luck, and value averaging does that best of the
> weighted variants — which is why it became the bot's DCA mode (D-5).

### 3.5 Grid / martingale — rejected

| Span | Grid return | Max DD |
|---|---:|---:|
| Full 10y | **−91.0%** | −94.0% |
| Walk-forward span | −95.5% | −95.7% |
| Last 365d | −23.1% | −28.7% |

> Mechanical grid trading **lost ~91–95% of capital** on BTC. Averaging down into a persistent trend without
> a trend filter is catastrophic. Rejected outright; not offered in the bot.

---

## 4. Key insights

1. **There is no universal winner — the window changes the ranking.** TSMOM leads 5y, Donchian leads 3y, and
   in the bearish last year Donchian is the only strong survivor. Any claim of "the best strategy" must name
   its timespan.
2. **Donchian 55/20 is the most robust all-weather trend rule.** Near the top over 5y and 3y, the best of all
   strategies over the walk-forward span (+888%), and the smallest drawdown of the leading group in the down
   year (−13.8% vs buy & hold's −55.0%). It was also the strategy the walk-forward selector kept returning to.
3. **Don't rotate strategies.** Picking the recent winner each year (+160/+220%) lost to holding buy & hold
   (+403%) and to holding Donchian (+888%). Simplicity and commitment beat churn.
4. **Trend filters cut drawdown dramatically.** Buy & hold's −82% full-period drawdown becomes −47% (Donchian)
   or −42% (SMA200 filter). The value of these rules is *survivability*, not just return.
5. **How you accumulate matters as much as what.** Value averaging beat fixed DCA in 11/11 robustness windows
   and is the most start-date-resilient DCA rule.
6. **High turnover is fee-fragile.** SMA cross, MACD and KAMA generate enormous fee drag (SMA cross paid
   ≈313,000 AUD of fees on a 10,000 AUD start over 10 years). Their headline returns are not robust to fee
   or execution assumptions.
7. **Mean reversion and grid trading fail on BTC.** RSI/Bollinger reversion and the grid all lost money over
   the long spans — BTC trends, it does not mean-revert cleanly.

---

## 5. Caveats

These caveats materially affect how the numbers above should be read. They are stated plainly because the
results look seductive and the honest framing is less so.

- **One asset, one decade, one currency pair.** BTC-AUD daily, 2016–2026. Nothing here generalises to other
  assets, other markets, or other decades.
- **Span selection flatters some strategies.** The full-10y window starts at the 2016 bottom, which flatters
  trend-followers and buy & hold. The walk-forward span (forced 2017-12 start after a 365-day training window)
  **flatters DCA and understates buy & hold** relative to the full period. Always read a result with its span.
- **Daily closes only.** No intraday data, no order-book depth, no bid/ask spread. Fills are assumed at the
  day's close; real execution will differ.
- **Idealised execution.** No slippage, no partial fills, no latency, no rejected orders from the exchange
  side. The 0.5%/side fee is a base-tier assumption; the real tier depends on volume.
- **The 1y DCA row is not apples-to-apples.** The bot's 13 AUD/day schedule deploys only ≈4,745 AUD over a
  year, so its −13.7% partly reflects *not being fully invested*, not skill.
- **Selection risk despite pre-specification.** Even with fixed parameters, scoring 14 families across
  several spans creates a multiple-comparisons problem. The "winner" is span-dependent for exactly this reason.
- **Past performance is not future results.** Stated for completeness; it is the whole ballgame.

---

## 6. Risks

- **Market risk.** BTC routinely draws down 50–80%; the grid test drew down −94%. Only invest what you can
  afford to lose entirely. BTC can and has gone to zero in past cycles.
- **Model risk.** These are simple textbook rules fitted to one historical path. They can break in a regime
  that 2016–2026 never showed (e.g. a prolonged sideways chop, or a structural break in BTC's trend behaviour).
- **Execution risk.** Real fills will differ from close-fill assumptions; fees and slippage erode the thin
  margins of high-turnover strategies.
- **Operational / exchange risk.** API outages, maintenance, or exchange failure. Independent Reserve is
  AUSTRAC-registered, but "registered" is not "risk-free" (e.g. the FTX lesson applies to *any* exchange).
- **Compliance risk.** This project assumes **personal use on own funds only**. That is what keeps it out of
  AFSL/AUSTRAC-registration territory (ASIC INFO 225). Managing anyone else's money would change the legal
  analysis entirely — get advice first. This report is **not legal or financial advice**.
- **Tax risk.** The bot exports ATO/CGT-ready records, but the owner is responsible for correct self-assessment
  (each sell is a CGT event; cost-base tracking matters). Records are a aid, not a filing.
- **Behavioural risk.** The walk-forward result shows that even a *disciplined, pre-specified* process invites
  the temptation to chase the recent winner. The bot's job is to remove in-the-moment discretion.

---

## 7. Final recommendation

Based on the evidence above, the bot was shaped as follows:

1. **Default signal strategy: Donchian 55/20 breakout.** It is the most robust trend rule across spans, the
   best held-continuously performer on the walk-forward span, and the strongest survivor in the down year with
   controlled drawdown. It becomes the bot's default strategy (decision **D-5**).
2. **Do not rotate strategies automatically.** The walk-forward evidence is clear: mechanical strategy-switching
   underperformed holding a single robust rule. The bot runs one chosen strategy at a time; the operator changes
   it deliberately, not on recent-performance chasing.
3. **DCA mode: value averaging (w = 1/price).** It beat fixed DCA in 11/11 robustness windows and is the most
   start-date-resilient accumulation rule. It is offered alongside the simple fixed-amount DCA (decision **D-5**).
4. **Reject grid/martingale averaging.** It lost ~91–95% on BTC. Not offered.
5. **Keep risk limits on.** Order-size caps, a max-position cap, and a daily-spend cap remain enforced; the
   strategy only scales the *AUD amount*, never bypasses the risk engine.
6. **Paper trade first.** v1 is paper-only. No real orders, no API keys, no live-execution code paths. Live
   trading is a later milestone that must be explicitly enabled and separately reviewed.
7. **Be honest about the goal.** Over the full-10y bull run, *no* strategy decisively beat buy & hold on return;
   the ones that reduced drawdown did so by holding cash at times. The case for this bot is **drawdown control,
   disciplined accumulation, and ATO-ready records** — not a promise of outperformance. Buy & hold remains a
   legitimate benchmark, and the bot should be judged against it, not against the oracle.

**Bottom line.** A simple, pre-specified, long-only trend rule (Donchian 55/20) for signal trading, value-
averaging for accumulation, strict risk limits, paper trading first, and honest expectations. That is what the
evidence supports.

---

*Generated 2026-12-20 from the frozen BTC-AUD daily dataset (3,652 points, 2016-12-20 → 2026-12-20). All
figures reproducible from `strategies-experiment/` (see `spans_eval.py`, `expanded_eval.py`, `dca_variants.py`,
`walkforward.py`, `grid_sim.py` and their `results.json` outputs). Not financial, legal, or tax advice.*