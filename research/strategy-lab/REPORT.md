# BTC-AUD Strategy Lab — Report

> **Timezone:** all timestamps in this report are Australia/Sydney local time (AEDT, UTC+11 in daylight saving; AEST, UTC+10 in winter).

## 1. Model & scope

**Model:**

- 10,000 AUD start
- 0.5% fee per side
- same-day close fills
- long-only
- no leverage
- no slippage/spread modelled
- **paper trading only — nothing in this repo can place a real order.**

**Scope:**

- 32 signal strategies (14 canonical families + 18 pre-specified grid sub-strategies)
- 6 stop-loss overlays × signal families
- 8 DCA allocation rules
- buy & hold + cash benchmarks

Each is tested across the trailing **10y / 5y / 3y / 1y** spans.

## 2. Status board

- **Winner: `sma100_filter`** — go long when the close is above the 100-day SMA, otherwise hold cash. Over 10 years it turned 10,000 AUD into 1,082,524 (+10,725%), with a worst drawdown of −66.1%. Its risk-adjusted return on the strict 10-year tail test is 50.56. It ranks #2 of 38 on consistency (average rank 3.25; per-span ranks 2/4/4/3). The only strategy that ranks higher is `asymmetric_trend_exit` (3.00), which failed the out-of-sample gate (§7.3). There has been no winner switch at any point in cycles 2–4.
- **Cycles 2–4 are complete.** They covered 17 pre-specified items: four confirmed and robust, one robust to costs, two flagged, the data-refresh revalidation passed (winner holds), and nine rejected. The full census is in §4.
- **Cycle 3 is complete** (2026-12-22 16:55 AEDT). Item 1 (WF-lens diagnostic) was dismissed on 2026-12-21; item 2 (data-refresh revalidation) confirmed the winner on 2026-12-22. Per the pre-specified completion criteria the winner stands and the research cron job is paused; re-enabling `continuous-strategy-research` resumes the loop.
- **Data gate:** cycle-3 item 2 is 🟢 done (2026-12-22 12:05 AEDT). The refresh fetched 3,652 daily bars (2016-12-22 → 2026-12-22); the 2026-12-21 bar was absent from the feed across three fetches and is disclosed as a 1-day gap, not backfilled. The 2026-12-20 close reconciled to the finalised 71,785.67 (+0.11% vs the frozen partial 71,709.30). Campaign #6 revalidation: the winner holds — `sma100_filter` strict-tail RA 50.56, 10y rank #2 of 38, top-4 in every span.
- **Dataset:** 3,652 daily BTC-AUD bars, 2016-12-22 → 2026-12-22 (fetched 2026-12-22 12:03 AEDT). There is also an intraday set: 5,754 × 15-minute bars, 2026-10-23 → 2026-12-22 (`data/btc-aud-15m.json`, a rolling 60-day merge — Yahoo caps 15-minute history). The intraday set is not usable under the frozen daily-close model without a separate labelled harness.
- **Metrics persisted:** `results/metrics.json` can be rebuilt at any time by `build_metrics.py` from committed inputs; it prints a drift report against the previous snapshot. `results/history.jsonl` is at schema v2, which adds a dataset fingerprint and winner risk/turnover detail. The change is additive; v1 rows are unchanged.
- **Last updated:** 2026-12-22 16:55 AEDT — cycle-3 item 2 bookkeeping complete: ledger marked done; stale status-board, §3, §5 and census values refreshed from campaign #6; tables finalised against the refreshed dataset.

## 3. Headline results

### TLDR — the top 10 results overall

The ten best paper-trading results in the study. Every strategy is
ranked in every window together, by after-tax final AUD from the
10,000 start. Table membership is the pre-tax top 10.

The ranking pool now has 38 entries, including the six invented
strategies (§7.3). **Buy & hold is in the pool** — and it
takes the #1 spot after tax (it was #8 pre-tax).

The 10-year window compounds for the longest, so it fills the whole
overall list. The per-window top 10s are in §7.1; the most consistent
performers are in §4.

Legend:
- $\color{#2dba4e}+N$ = gain vs the 10,000 start
- $\color{#f85149}-N$ = loss vs the 10,000 start

The sign marks direction vs the 10,000 start. The final-value column
shows pre-tax / after-tax (realised CGT, §8); the return column is pre-tax.
Drawdowns follow the same convention; unsigned figures (fees, exposure, tax rates) stay plain.

| # | Strategy | Span | Final value (AUD) | Return | Worst fall from peak | Trades |
| --- | --- | --- | --- | --- | ---: | ---: |
| 1 | `buy_hold` *(benchmark)* | 10 years | $\color{#2dba4e}+574,350$ / $\color{#2dba4e}+310,455$ | $\color{#2dba4e}+5,644\%$ | $\color{#f85149}-82.3\%$ | 1 |
| 2 | `sma100_filter` | 10 years | $\color{#2dba4e}+1,082,524$ / $\color{#2dba4e}+222,270$ | $\color{#2dba4e}+10,725\%$ | $\color{#f85149}-66.1\%$ | 114 |
| 3 | `supertrend_20_3` | 10 years | $\color{#2dba4e}+1,303,013$ / $\color{#2dba4e}+220,829$ | $\color{#2dba4e}+12,930\%$ | $\color{#f85149}-60.7\%$ | 104 |
| 4 | `vol_target_20_6pct` | 10 years | $\color{#2dba4e}+612,227$ / $\color{#2dba4e}+194,101$ | $\color{#2dba4e}+6,022\%$ | $\color{#f85149}-80.8\%$ | 172 |
| 5 | `donchian_100_50` | 10 years | $\color{#2dba4e}+860,179$ / $\color{#2dba4e}+176,419$ | $\color{#2dba4e}+8,502\%$ | $\color{#f85149}-48.6\%$ | 26 |
| 6 | `asymmetric_trend_exit` *(custom — OOS REJECT, §7.3)* | 10 years | $\color{#2dba4e}+710,742$ / $\color{#2dba4e}+151,193$ | $\color{#2dba4e}+7,007\%$ | $\color{#f85149}-64.6\%$ | 74 |
| 7 | `sma_cross_10_30` | 10 years | $\color{#2dba4e}+707,796$ / $\color{#2dba4e}+142,306$ | $\color{#2dba4e}+6,978\%$ | $\color{#f85149}-57.8\%$ | 128 |
| 8 | `donchian_55_20` | 10 years | $\color{#2dba4e}+689,207$ / $\color{#2dba4e}+136,779$ | $\color{#2dba4e}+6,792\%$ | $\color{#f85149}-55.1\%$ | 66 |
| 9 | `vol_target_20` | 10 years | $\color{#2dba4e}+439,923$ / $\color{#2dba4e}+115,558$ | $\color{#2dba4e}+4,299\%$ | $\color{#f85149}-75.0\%$ | 781 |
| 10 | `sma_cross_20_60` | 10 years | $\color{#2dba4e}+362,357$ / $\color{#2dba4e}+97,407$ | $\color{#2dba4e}+3,524\%$ | $\color{#f85149}-67.2\%$ | 70 |

Buy & hold's other ranks: #22 of 38 over 5 years, #26 over 3 years,
#35 over 1 year. It only reaches an overall top 10 through the
10-year window.

**After tax (added 2026-12-21, §8):** Australian CGT at the top bracket
(47%, no discount — owner direction) flips the 10-year leaderboard.
Buy & hold takes #1 overall at 310,455 AUD after tax, ahead of the best
trader (222,270). Pre-tax, the best trader was 2.27× buy & hold; after
tax, buy & hold is 1.40× the best trader, because it pays tax once
instead of every year. In the 5y/3y/1y windows the trend strategies
still lead after tax; buy & hold's own raw return is too weak there.
Model, assumptions and per-span tables: §8.

## 4. Consistency & verdicts


Best strategy per span (final AUD from 10,000 start) vs buy & hold:

| Span | Window | Winner | Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-22 → 2026-12-22 | `supertrend_20_3` | $\color{#2dba4e}+1,303,013$ | $\color{#2dba4e}+12930.1\%$ | $\color{#f85149}-60.7\%$ | $\color{#2dba4e}+574,350$ | $\color{#2dba4e}+5643.5\%$ | $\color{#f85149}-82.3\%$ |
| 5y | 2021-12-22 → 2026-12-22 | `asymmetric_trend_exit`† | $\color{#2dba4e}+27,191$ | $\color{#2dba4e}+171.9\%$ | $\color{#f85149}-28.4\%$ | $\color{#2dba4e}+10,201$ | $\color{#2dba4e}+2.0\%$ | $\color{#f85149}-66.0\%$ |
| 3y | 2023-12-22 → 2026-12-22 | `trailing_stop_30`* | $\color{#2dba4e}+20,171$ | $\color{#2dba4e}+101.7\%$ | $\color{#f85149}-30.4\%$ | $\color{#2dba4e}+10,629$ | $\color{#2dba4e}+6.3\%$ | $\color{#f85149}-65.3\%$ |
| 1y | 2025-12-22 → 2026-12-22 | `supertrend_10_2` | $\color{#2dba4e}+10,873$ | $\color{#2dba4e}+8.7\%$ | $\color{#f85149}-12.8\%$ | $\color{#f85149}-5,175$ | **$\color{#f85149}-48.2\%$** | $\color{#f85149}-55.0\%$ |

\* `trailing_stop_30` made only **2 trades** in the 3y span, and its
result depends on the window state. Treat its 3y win as low-evidence
(see §7.6, OOS guard).

† `asymmetric_trend_exit` is an invented strategy with an **OOS REJECT
verdict** (2/4 tails, §7.3). Its 5y campaign win is an in-sample
leaderboard fact, not evidence. The mission's criteria require OOS
survival, so the most consistent surviving candidate remains
`sma100_filter` (§5).

**The most consistent performers across all four spans.** Rank is by
final AUD in each span; lower is better. The pool is all 38 entries of
campaign #6: 31 signal strategies + 6 invented strategies + buy & hold.
Re-verified 2026-12-22.

| Strategy | 10y | 5y | 3y | 1y | Avg rank | Character |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `asymmetric_trend_exit` † | 4 | 1 | 2 | 5 | **3.00** | early 20d-high entries, slow SMA100 exit — OOS REJECT (§7.3); in-sample consistency only |
| `sma100_filter` | 2 | 4 | 4 | 3 | **3.25** | long when close > 100d SMA, else cash — the FINAL winner (§5) |
| `donchian_100_50` | 3 | 2 | 5 | 9 | **4.75** | wide breakout channel, few trades (26 over 10y) |
| `supertrend_20_3` | 1 | 14 | 7 | 2 | **6.00** | ATR trend filter; huge 10y, weak 5y |
| `combo_filter_x_ddscaling` | 11 | 9 | 9 | 4 | **8.25** | SMA100 gate × drawdown-scaled sizing — the cycle-2 combo hypothesis (REJECT, §6) |

† This tops the campaign-consistency table but **fails the OOS gate**
(2/4 tails, §7.3). The mission's criteria require OOS survival, so this
does not displace `sma100_filter`. The leaderboard is not evidence.

Buy & hold, for comparison, ranks 8 / 22 / 26 / 35 across 10y / 5y /
3y / 1y (average 22.75). It is a fine long-run hold, but an inconsistent
one.

Bottom of every span, always: **mean-reversion**. `rsi_meanrev_7`
ranked 37th–38th of 38 in all four spans, and `bollinger_rev_*` is
similar. On this asset, in this decade, buying dips against the trend
is the worst thing you can do. Refreshed data confirmed this again.

**Invented strategies (custom #1–#6):** evaluated 2026-12-20. Two are
KEEP (`momentum_trend_hybrid`, `drawdown_scaled_sizing`, both 4/4 OOS
vs baseline) and four are REJECT. Full metrics are in **§7.3**; the
KEEPS feed the final walk-forward identification. All six now rank
inside the campaign #6 pool (§3/§7.1 tables, tagged *(custom)*).

**FINAL identification (walk-forward):** complete 2026-12-20. The
nominated winner is **`sma100_filter`**: the most cross-span consistent,
top-4 in every span, with the best strict 10y-tail OOS RA (50.6 on the refreshed dataset; 50.4 on the frozen one).
`st_20_4.0` is the documented alternative under a walk-forward
selection-frequency reading. Full evidence, the flagged judgment call,
and caveats are in **§5**.

**Regime note:** the 1y span (Dec 2025 → Dec 2026) is a bear market.
BTC-AUD fell **−48%**, and buy & hold ended at 5,175 AUD. The winners
in that window are the ones that **got flat and stayed in cash**
(`supertrend_10_2`: +8.7% with only −12.8% max DD). This matches the
earlier reviewed finding (`../strategy-report.md`: donchian "mostly by
staying flat"). Capital preservation is what works in drawdown years.

**Verdict census**, from the search-space ledger `result.verdict` plus
§7.3/§6 records:

- 🟢 keep/robust
- 🟡 flagged/sensitive/diagnostic
- 🔴 reject
- ⚪ pending

| Phase | Verdicts |
| --- | --- |
| Invented #1–#5 (§7.3) | 🟢 ×2 (`momentum_trend_hybrid`, `drawdown_scaled_sizing`) · 🔴 ×3 |
| Custom #6 combo filter (§6) | 🔴 REJECT |
| Cycle 2 robustness (§6) | 🟢 `data_refresh_campaign_diff` · 🟢 `winner_param_sensitivity` · 🟢 `winner_cost_sensitivity` · 🟡 `winner_wf_protocol_robustness` · 🔴 `combo_filter_x_ddscaling` |
| Cycle 3 (§6) | 🟡 `wf_lens_diagnostic` · 🟢 `data_refresh_revalidation` |
| Cycle 4 (§6) | 🟡 `weekday_bar_shape` · 🔴 `vol_regime_sizing` · 🔴 `reentry_recovery` · 🔴 `weekly_confirmation` |

---

### Item-level census (cycles 2–4 + invented strategies)

| Item | Hypothesis (one line) | Verdict | Key number |
| --- | --- | --- | --- |
| Invented #1 `regime_gated_donchian` | ATR-percentile regime gate on Donchian breakouts improves tails | 🔴 REJECT (1/4) | Highest 10y custom (306,649 AUD) yet rejected; gate blocked 197/346 breakouts |
| Invented #2 `momentum_trend_hybrid` | Momentum + trend agreement beats either alone | 🟢 KEEP (4/4) | 4/4 strict-tail OOS wins vs `tsmom_252` |
| Invented #3 `drawdown_scaled_sizing` | Scaling size down in drawdown cuts DD without killing return | 🟢 KEEP (4/4) | 10y maxDD $\color{#f85149}-75.0\%$ → $\color{#f85149}-55.1\%$ |
| Invented #4 `calendar_seasonality` | Month-of-year effects are tradable | 🔴 REJECT (0/4, null) | 0/4 tails |
| Invented #5 `asymmetric_trend_exit` | Asymmetric exit beats symmetric | 🔴 REJECT (2/4) | Widest 10y-tail win ($\color{#2dba4e}+99.3\%$ vs $\color{#2dba4e}+41.6\%$; RA 85.05 vs 20.49) yet 2/4 < 3/4 |
| Custom #6 `combo_filter_x_ddscaling` | Filter (whether) × sizing (how much) combine | 🔴 REJECT | Tail RA 30.15 < 40.3 falsifier; maxDD clause passed ($\color{#f85149}-37.1\%$ vs $\color{#f85149}-66.1\%$) |
| C2-1 `data_refresh_campaign_diff` | Campaign-4 rankings survive the data refresh | 🟢 CONFIRMED | Refresh-surviving conclusions are the trustworthy ones |
| C2-2 `winner_param_sensitivity` | SMA window 100 is not a knife-edge | 🟢 ROBUST | Neighbour RAs 43.80/49.04/56.39/26.15, mean 43.84 ≥ 25.2 |
| C2-3 `winner_cost_sensitivity` | Winner survives higher fees | 🟢 COST-ROBUST | Holds at 1.0%/side (labelled deviation) |
| C2-4 `winner_wf_protocol_robustness` | Winner choice is WF-protocol invariant | 🟡 PROTOCOL-SENSITIVE | Monthly / train-730d protocol shifts the pick |
| C2-5 `combo_filter_x_ddscaling` | (same item as custom #6, run under cycle 2) | 🔴 REJECT | See custom #6 row |
| C3-1 `wf_lens_diagnostic` | WF selection-frequency lens is diagnostic, not a bug | 🟡 LENS-DISMISSIVE | Harness reproduces argmax-train-RA in 36/36 windows |
| C3-2 `data_refresh_revalidation` | Winner holds on refreshed data | 🟢 CONFIRMED | Winner holds: strict-tail RA 50.56, 10y rank #2 of 38, top-4 every span; 1-day gap (12-21) disclosed |
| C4-1 `weekday_bar_shape` | Weekday-of-week entry gate | 🟡 KEEP-FLAGGED → **NOT PROMOTED** | 3/4 tail wins; follow-up validation closed promotion (`1d55fbb`) |
| C4-2 `vol_regime_sizing` | Vol-regime sizing beats baseline | 🔴 REJECT | Trades 895/846/503 vs guard 139.2; give-up 463,472.69 AUD |
| C4-3 `reentry_recovery` | Re-entry rules recover skipped winners for free | 🔴 REJECT | 30 skipped baseline entries net $\color{#2dba4e}+473.74\%$; give-up 271,679 AUD |
| C4-4 `weekly_confirmation` | Weekly trend gate improves consistency | 🔴 REJECT | 0/4 tail wins, both variants; deferred entries were net winners |

**No winner switch occurred at any point.** The phase-level census above records the search-space ledger's own `result.verdict` values. The item-level table below adds detail.

## 5. Winner evidence

**`sma100_filter`** — go long when the close is above the 100-day SMA, otherwise hold cash. It was identified by walk-forward over 36 quarterly windows (2017-12-20 → 2026-11-02): each window trains on 365 days, trades the next 90, and starts fresh with 10,000 AUD. The run executed on 2026-12-20 19:33 AEDT, on 3,652 bars (fetched 12:53 AEDT). The candidate pool was committed to the ledger at 19:23 AEDT, **before** the run, so the top-3 narrowing cannot be post-hoc. The discretionary swap clause was not exercised. Note: the campaign and tax dataset was refreshed on 2026-12-22 (3,652 bars, 2016-12-22 → 2026-12-22, fetched 12:03 AEDT; the 2026-12-21 bar is absent from the feed and disclosed as a gap). The walk-forward run above used the frozen dataset; the revalidation below used the refreshed one.

Per-span results vs buy & hold:

| Span | Window | `sma100_filter` Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-22 → 2026-12-22 | 1,082,524 | $\color{#2dba4e}+10725.2\%$ | $\color{#f85149}-66.1\%$ | 574,350 | $\color{#2dba4e}+5643.5\%$ | $\color{#f85149}-82.3\%$ |
| 5y | 2021-12-22 → 2026-12-22 | 22,038 | $\color{#2dba4e}+120.4\%$ | $\color{#f85149}-38.2\%$ | 10,201 | $\color{#2dba4e}+2.0\%$ | $\color{#f85149}-66.0\%$ |
| 3y | 2023-12-22 → 2026-12-22 | 16,969 | $\color{#2dba4e}+69.7\%$ | $\color{#f85149}-38.2\%$ | 10,629 | $\color{#2dba4e}+6.3\%$ | $\color{#f85149}-65.3\%$ |
| 1y | 2025-12-22 → 2026-12-22 | 10,238 | $\color{#2dba4e}+2.4\%$ | $\color{#f85149}-13.1\%$ | 5,175 | **$\color{#f85149}-48.2\%$** | $\color{#f85149}-55.0\%$ |

Walk-forward selection lenses (risk-adjusted meta vs static best vs naive):

| Run | Final AUD | Return | Max DD | Notes |
| --- | ---: | ---: | ---: | --- |
| WF risk-adjusted meta | 162,576 | $\color{#2dba4e}+1,526\%$ | $\color{#f85149}-50.6\%$ | 8 switches; picks sma100×10, st×18, macd×8 |
| Static best (`st_20_4.0` held) | 153,501 | $\color{#2dba4e}+1,435\%$ | $\color{#f85149}-55.1\%$ | no selection skill |
| WF naive meta | 135,381 | $\color{#2dba4e}+1,254\%$ | $\color{#f85149}-52.3\%$ | picks by training return |
| Oracle (hindsight bound) | 2,332,917 | $\color{#2dba4e}+23,229\%$ | $\color{#f85149}-43.9\%$ | not achievable live |
| Buy & hold | 50,289 | $\color{#2dba4e}+403\%$ | $\color{#f85149}-79.8\%$ | |
| Cash | 10,000 | 0% | 0% | |

Pre-specified candidate pool (strict-tail RAs, fixed before the run):

| Candidate | Strict 10y-tail RA | Sweep mean rank (of 226) | WF riskadj picks | WF static return | Cross-span character |
| --- | ---: | ---: | ---: | ---: | --- |
| `sma100_filter` | **50.4** | **15.5** | 10/36 | $\color{#2dba4e}+838\%$ | top-30 every span; campaign rank #2 of 38 |
| `macd_17_21_12` | 42.0 | 70.5 | 8/36 | $\color{#2dba4e}+593\%$ | dominated (5y sweep rank 156) |
| `st_20_4.0` | 31.1 | 28.5 | **18/36** | **$\color{#2dba4e}+1,435\%$** | 10y sweep rank 2 but **5y rank 58** |

Robustness checks are in cycle 2 (§6). Parameter sensitivity is **ROBUST**, and the winner stays cost-robust up to 1.0% fees per side. It is sensitive to the walk-forward protocol, which is flagged: a monthly rebalance or a 730-day training window shifts the pick. The strict-tail lens does not shift it. `st_20_4.0` is the documented alternative — a selection-frequency reading of the walk-forward would name it (§6, cycle 3).

## 6. Research cycles 2–4

Every item in cycles 2–4 was pre-specified: no re-tuning, and each falsifier was fixed before its run. Verdicts are collected in §4.

### Cycle 2 — winner robustness (complete)

Parameter sensitivity: the SMA window was varied over {70, 85, 100, 115, 130}. Verdict: **ROBUST**.

| Window | 10y Final AUD | 10y Ret | 10y Max DD | 5y Final AUD | 5y Ret | 5y Max DD | 3y Final AUD | 3y Ret | 3y Max DD | 1y Final AUD | 1y Ret | 1y Max DD | Strict-tail RA |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 70 | 521,272 | $\color{#2dba4e}+5,112.7\%$ | $\color{#f85149}-65.6\%$ | 16,594 | $\color{#2dba4e}+65.9\%$ | $\color{#f85149}-48.3\%$ | 16,387 | $\color{#2dba4e}+63.9\%$ | $\color{#f85149}-41.2\%$ | 10,186 | $\color{#2dba4e}+1.9\%$ | $\color{#f85149}-16.3\%$ | 43.80 |
| 85 | 607,305 | $\color{#2dba4e}+5,973.1\%$ | $\color{#f85149}-62.3\%$ | 22,716 | $\color{#2dba4e}+127.2\%$ | $\color{#f85149}-37.5\%$ | 16,721 | $\color{#2dba4e}+67.2\%$ | $\color{#f85149}-37.5\%$ | 9,853 | $\color{#f85149}-1.5\%$ | $\color{#f85149}-19.1\%$ | 49.04 |
| **100 (base)** | **1,060,145** | **$\color{#2dba4e}+10,501.5\%$** | **$\color{#f85149}-66.1\%$** | **22,038** | **$\color{#2dba4e}+120.4\%$** | **$\color{#f85149}-38.3\%$** | **16,955** | **$\color{#2dba4e}+69.5\%$** | **$\color{#f85149}-38.3\%$** | **10,238** | **$\color{#2dba4e}+2.4\%$** | **$\color{#f85149}-13.1\%$** | **51.00** |
| 115 | 1,177,217 | $\color{#2dba4e}+11,672.2\%$ | $\color{#f85149}-68.0\%$ | 23,417 | $\color{#2dba4e}+134.2\%$ | $\color{#f85149}-34.6\%$ | 17,312 | $\color{#2dba4e}+73.1\%$ | $\color{#f85149}-34.6\%$ | 8,866 | $\color{#f85149}-11.3\%$ | $\color{#f85149}-17.6\%$ | 56.39 |
| 130 | 1,164,966 | $\color{#2dba4e}+11,549.7\%$ | $\color{#f85149}-68.9\%$ | 22,815 | $\color{#2dba4e}+128.2\%$ | $\color{#f85149}-39.1\%$ | 14,521 | $\color{#2dba4e}+45.2\%$ | $\color{#f85149}-39.1\%$ | 8,985 | $\color{#f85149}-10.2\%$ | $\color{#f85149}-16.2\%$ | 26.15 |
| Buy & hold (ref) | 574,350 | $\color{#2dba4e}+6,372.6\%$ | $\color{#f85149}-82.3\%$ | 10,821 | $\color{#2dba4e}+8.2\%$ | $\color{#f85149}-66.0\%$ | 11,017 | $\color{#2dba4e}+10.2\%$ | $\color{#f85149}-65.3\%$ | 5,175 | $\color{#f85149}-46.6\%$ | $\color{#f85149}-55.0\%$ | −22.13 |

Cost sensitivity: fees were varied over 0.3% / 0.5% / 1.0% per side. The 0.3% and 1.0% tiers are a **labelled deviation** from the frozen 0.5%. Verdict: **COST-ROBUST**.

| Fee/side | 10y Final AUD | 10y Ret | 10y Max DD | 5y Final AUD | 5y Ret | 5y Max DD | 3y Final AUD | 3y Ret | 3y Max DD | 1y Final AUD | 1y Ret | 1y Max DD | Strict-tail RA |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.3% | 1,336,974 | $\color{#2dba4e}+13,269.7\%$ | $\color{#f85149}-64.7\%$ | 24,848 | $\color{#2dba4e}+148.5\%$ | $\color{#f85149}-36.2\%$ | 18,294 | $\color{#2dba4e}+82.9\%$ | $\color{#f85149}-36.2\%$ | 10,361 | $\color{#2dba4e}+3.6\%$ | $\color{#f85149}-13.0\%$ | 65.43 |
| **0.5% (frozen)** | **1,060,145** | **$\color{#2dba4e}+10,501.5\%$** | **$\color{#f85149}-66.1\%$** | **22,038** | **$\color{#2dba4e}+120.4\%$** | **$\color{#f85149}-38.3\%$** | **16,955** | **$\color{#2dba4e}+69.5\%$** | **$\color{#f85149}-38.3\%$** | **10,238** | **$\color{#2dba4e}+2.4\%$** | **$\color{#f85149}-13.1\%$** | **51.00** |
| 1.0% | 593,553 | $\color{#2dba4e}+5,835.5\%$ | $\color{#f85149}-69.3\%$ | 16,326 | $\color{#2dba4e}+63.3\%$ | $\color{#f85149}-43.0\%$ | 14,021 | $\color{#2dba4e}+40.2\%$ | $\color{#f85149}-43.0\%$ | 9,935 | $\color{#f85149}-0.7\%$ | $\color{#f85149}-13.6\%$ | 19.18 |
| Buy & hold 0.5% (ref) | 574,350 | $\color{#2dba4e}+6,372.6\%$ | $\color{#f85149}-82.3\%$ | 10,821 | $\color{#2dba4e}+8.2\%$ | $\color{#f85149}-66.0\%$ | 11,017 | $\color{#2dba4e}+10.2\%$ | $\color{#f85149}-65.3\%$ | 5,175 | $\color{#f85149}-46.6\%$ | $\color{#f85149}-55.0\%$ | −22.13 |

Walk-forward protocol robustness: monthly rebalance with a 730-day training window. Verdict: **PROTOCOL-SENSITIVE (flagged)**.

| Variant | Windows | WF span | riskadj meta Final AUD | Return | Max DD | B&H Final AUD | B&H ret | B&H max DD | riskadj picks (sma / macd / st) | Unique plurality? |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| V1 monthly 365→30 | 109 | 2017-12-20 → 2026-12-02 | 171,176 | $\color{#2dba4e}+1,611.8\%$ | $\color{#f85149}-50.6\%$ | 40,727 | $\color{#2dba4e}+307.3\%$ | $\color{#f85149}-79.8\%$ | 35 / 28 / **46** | no — st_20_4.0 |
| V2 long-train 730→90 | 32 | 2018-12-20 → 2026-11-07 | 182,999 | $\color{#2dba4e}+1,730.0\%$ | $\color{#f85149}-53.9\%$ | 188,912 | $\color{#2dba4e}+1,789.1\%$ | $\color{#f85149}-73.8\%$ | 13 / 6 / 13 | no — sma/st tie |
| Frozen 365→90 (cycle-1; reproduced) | 36 | 2017-12-20 → 2026-11-02 | 162,576 | $\color{#2dba4e}+1,525.8\%$ | $\color{#f85149}-50.6\%$ | 50,289 | $\color{#2dba4e}+402.9\%$ | $\color{#f85149}-79.8\%$ | 10 / 8 / **18** | no — st_20_4.0 |

| Candidate | Strict 10y-tail return | Max DD | RA | Exposure |
| --- | ---: | ---: | ---: | ---: |
| **`sma100_filter`** | **$\color{#2dba4e}+70.1\%$** | $\color{#f85149}-38.3\%$ | **51.00** | 54.3% |
| `macd_17_21_12` | $\color{#2dba4e}+53.8\%$ | $\color{#f85149}-27.6\%$ | 39.95 | 47.8% |
| `st_20_4.0` | $\color{#2dba4e}+52.1\%$ | $\color{#f85149}-41.1\%$ | 31.57 | 53.1% |
| Buy & hold | $\color{#2dba4e}+10.5\%$ | $\color{#f85149}-65.3\%$ | −22.13 | — |

The combo hypothesis `combo_filter_x_ddscaling` (custom #6) was rejected. Full-span results:

| Span | Window | Strategy | Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-22 → 2026-12-22 | `combo_filter_x_ddscaling` | 354,140 | $\color{#2dba4e}+3,441\%$ | $\color{#f85149}-37.1\%$ | 574,350 | $\color{#2dba4e}+5,644\%$ | $\color{#f85149}-82.3\%$ |
| 5y | 2021-12-22 → 2026-12-22 | `combo_filter_x_ddscaling` | 16,814 | $\color{#2dba4e}+68.1\%$ | $\color{#f85149}-37.0\%$ | 10,821 | $\color{#2dba4e}+8.2\%$ | $\color{#f85149}-66.0\%$ |
| 3y | 2023-12-22 → 2026-12-22 | `combo_filter_x_ddscaling` | 14,831 | $\color{#2dba4e}+48.3\%$ | $\color{#f85149}-37.0\%$ | 11,017 | $\color{#2dba4e}+10.2\%$ | $\color{#f85149}-65.3\%$ |
| 1y | 2025-12-22 → 2026-12-22 | `combo_filter_x_ddscaling` | 10,024 | $\color{#2dba4e}+0.2\%$ | $\color{#f85149}-8.5\%$ | 5,175 | $\color{#f85149}-48.2\%$ | $\color{#f85149}-55.0\%$ |

Out-of-sample tail results:

| Span | Combo tail return | Combo tail RA | Baseline tail RA | Win | Combo tail exposure |
| --- | ---: | ---: | ---: | :---: | ---: |
| 10y (strict, split 2023-12-21) | $\color{#2dba4e}+48.7\%$ | 30.15 | 51.00 | no | 46.1% |
| 5y | $\color{#f85149}-10.3\%$ | −23.62 | −23.48 | no (marginal loss) | 29.0% |
| 3y | $\color{#2dba4e}+0.2\%$ | −4.03 | −4.19 | yes (marginal, +0.16) | 21.5% |
| 1y | $\color{#f85149}-0.8\%$ | −5.04 | −6.94 | yes (marginal, +1.90) | 37.1% |

Falsifier check: reject if the tail RA is below 40.3 (0.8 × 50.4); the max DD must improve on −66.1%:

| Test | Combo | Threshold / baseline | Result |
| --- | ---: | --- | --- |
| Strict 10y-tail RA | 30.15 | ≥ 40.3 (literal) / ≥ 40.8 (recomputed) | **FAIL** (both floors) |
| 10y full-span maxDD | $\color{#f85149}-37.1\%$ | improve vs $\color{#f85149}-66.1\%$ (`sma100_filter`) | pass |
| OOS tail RA wins vs baseline | 2/4 (marginal bear-tail deltas) | ≥ 3/4 for KEEP | **FAIL** |

Cycle-2 conclusion:

| # | Item | Verdict |
| --- | --- | --- |
| 1 | Data refresh + campaign #4 + ranking diff | CONFIRMED (rankings stable; one-bar drift) |
| 2 | Winner parameter sensitivity ({70, 85, 100, 115, 130}) | ROBUST |
| 3 | Winner cost sensitivity ({0.3%, 0.5%, 1.0%}/side; labelled deviation) | COST-ROBUST |
| 4 | Winner WF-protocol robustness (monthly; train-730d) | PROTOCOL-SENSITIVE (flagged) |
| 5 | Combo hypothesis (sma100 gate × DD-scaled sizing) | REJECT |

### Cycle 3 — WF lens + data gate

The walk-forward selection-frequency diagnostic is **LENS-DISMISSIVE**: there is no harness bug. The harness reproduces argmax(train RA) in 36/36 windows. The `st_20_4.0` picks cluster into 3 blocks [12, 5, 1]; the top two blocks are 94.4% of picks, with lag-1 autocorrelation 0.77. The out-of-sample hit rate is 14/36 = 0.389, against 0.333 by chance (within noise). The selected mean OOS return (+11.98%) is below `st_20_4.0`'s own pool mean (+12.33%). Details:

| Check | Result |
| --- | --- |
| Harness reproduction | selection = argmax(train RA) in 36/36 windows — no harness bug |
| `st_20_4.0` pick structure | 18 picks = 3 blocks [12, 5, 1]; top-2 blocks = 94.4% of picks; lag-1 autocorrelation 0.77 |
| OOS predictive skill | hit rate 14/36 = 0.389 vs 0.333 chance (within noise); selected mean OOS $\color{#2dba4e}+11.98\%$ < `st_20_4.0` own pool mean $\color{#2dba4e}+12.33\%$ |
| Regime split | `st_20_4.0` took 13/22 bull windows (its 12-block spans the 2020–22 train period); `sma100_filter` took 6/14 bear windows |

The data-refresh revalidation is 🟢 **DONE** (2026-12-22 12:05 AEDT). The gate: the earliest useful fetch is 2026-12-22 AEDT (§11).

### Cycle 4 — new hypotheses (complete; none promoted)

Item 1, weekday bar-shape gate: 🟡 KEEP-FLAGGED (3/4 tail wins), then **NOT PROMOTED** after the clean head/tail follow-up (`1d55fbb`). Results:

| Span | Strategy | Final AUD | Return | Max DD | Trades | Fees (AUD) |
| --- | --- | --- | --- | --- | --- | --- |
| 10y | sma100_filter (baseline) | 1,060,144.59 | $\color{#2dba4e}+10,501.5\%$ | $\color{#f85149}-66.1\%$ | 116 | 255,575 |
| 10y | h4a_weekday_gate | 1,155,845.06 | $\color{#2dba4e}+11,458.5\%$ | $\color{#f85149}-62.6\%$ | 88 | 204,853 |
| 10y | h4b_gap2pct_proxy | 864,317.90 | $\color{#2dba4e}+8,543.2\%$ | $\color{#f85149}-63.8\%$ | 96 | 185,755 |
| 5y | sma100_filter | 22,038.35 | $\color{#2dba4e}+120.4\%$ | $\color{#f85149}-38.3\%$ | 60 | 4,631 |
| 5y | h4a_weekday_gate | 21,589.02 | $\color{#2dba4e}+115.9\%$ | $\color{#f85149}-38.3\%$ | 44 | 3,252 |
| 5y | h4b_gap2pct_proxy | 23,036.64 | $\color{#2dba4e}+130.4\%$ | $\color{#f85149}-34.1\%$ | 46 | 4,228 |
| 3y | sma100_filter | 16,954.86 | $\color{#2dba4e}+69.5\%$ | $\color{#f85149}-38.3\%$ | 38 | 2,848 |
| 3y | h4a_weekday_gate | 17,987.93 | $\color{#2dba4e}+79.9\%$ | $\color{#f85149}-38.3\%$ | 30 | 2,242 |
| 3y | h4b_gap2pct_proxy | 16,348.37 | $\color{#2dba4e}+63.5\%$ | $\color{#f85149}-34.1\%$ | 32 | 2,553 |
| 1y | sma100_filter | 10,237.68 | $\color{#2dba4e}+2.4\%$ | $\color{#f85149}-13.1\%$ | 6 | 291 |
| 1y | h4a_weekday_gate | 10,284.81 | $\color{#2dba4e}+2.9\%$ | $\color{#f85149}-13.1\%$ | 4 | 194 |
| 1y | h4b_gap2pct_proxy | 9,522.71 | $\color{#f85149}-4.8\%$ | $\color{#f85149}-13.1\%$ | 4 | 193 |

Item 2, vol-regime sizing: 🔴 REJECT. The trade-count guard was 1.2 × 116 = 139.2; the variants ran 895, 846 and 503 trades. Upside give-up: 463,472.69 AUD.

| Span | Strategy | Final AUD | Return | Max DD | Trades | Fees (AUD) |
| --- | --- | --- | --- | --- | --- | --- |
| 10y | sma100_filter (baseline) | 1,060,144.59 | $\color{#2dba4e}+10,501.5\%$ | $\color{#f85149}-66.1\%$ | 116 | 255,575 |
| 10y | vol_bucket3 | 596,671.90 | $\color{#2dba4e}+5,866.7\%$ | $\color{#f85149}-49.2\%$ | 895 | 157,499 |
| 10y | invvol_clip | 877,095.20 | $\color{#2dba4e}+8,671.0\%$ | $\color{#f85149}-60.8\%$ | 846 | 229,440 |
| 10y | volofvol_gate | 906,999.97 | $\color{#2dba4e}+8,970.0\%$ | $\color{#f85149}-58.9\%$ | 503 | 283,429 |
| 5y | sma100_filter | 22,038.35 | $\color{#2dba4e}+120.4\%$ | $\color{#f85149}-38.3\%$ | 60 | 4,631 |
| 5y | vol_bucket3 | 22,407.21 | $\color{#2dba4e}+124.1\%$ | $\color{#f85149}-33.9\%$ | 204 | 4,878 |
| 5y | invvol_clip | 20,816.65 | $\color{#2dba4e}+108.2\%$ | $\color{#f85149}-35.3\%$ | 406 | 4,585 |
| 5y | volofvol_gate | 17,297.48 | $\color{#2dba4e}+73.0\%$ | $\color{#f85149}-35.5\%$ | 190 | 4,551 |
| 3y | sma100_filter | 16,954.86 | $\color{#2dba4e}+69.5\%$ | $\color{#f85149}-38.3\%$ | 38 | 2,848 |
| 3y | vol_bucket3 | 17,310.10 | $\color{#2dba4e}+73.1\%$ | $\color{#f85149}-33.9\%$ | 155 | 3,053 |
| 3y | invvol_clip | 16,758.85 | $\color{#2dba4e}+67.6\%$ | $\color{#f85149}-34.4\%$ | 270 | 2,897 |
| 3y | volofvol_gate | 14,539.91 | $\color{#2dba4e}+45.4\%$ | $\color{#f85149}-34.9\%$ | 139 | 3,022 |
| 1y | sma100_filter | 10,237.68 | $\color{#2dba4e}+2.4\%$ | $\color{#f85149}-13.1\%$ | 6 | 291 |
| 1y | vol_bucket3 | 10,237.68 | $\color{#2dba4e}+2.4\%$ | $\color{#f85149}-13.1\%$ | 6 | 291 |
| 1y | invvol_clip | 10,231.59 | $\color{#2dba4e}+2.3\%$ | $\color{#f85149}-13.2\%$ | 12 | 304 |
| 1y | volofvol_gate | 10,325.07 | $\color{#2dba4e}+3.2\%$ | $\color{#f85149}-11.5\%$ | 34 | 353 |

Item 3, re-entry/recovery: 🔴 REJECT. Re-entry gates are tail-shaping devices, not free alpha. The 30 skipped baseline entries were net winners (+473.74%; give-up 271,679 AUD: 788,465 vs 1,060,145). `newhigh20` raised the strict-tail RA (85.72 vs 51.00) but gave up 297,578 AUD over the full span.

| Span | Strategy | Final AUD | Return | Max DD | Trades | Fees (AUD) |
| --- | --- | --- | --- | --- | --- | --- |
| 10y | sma100_filter (baseline) | 1,060,144.59 | $\color{#2dba4e}+10,501.5\%$ | $\color{#f85149}-66.1\%$ | 116 | 255,575 |
| 10y | cooldown10 | 788,465.32 | $\color{#2dba4e}+7,784.6\%$ | $\color{#f85149}-64.1\%$ | 82 | 120,419 |
| 10y | price_2pct | 276,240.34 | $\color{#2dba4e}+2,662.4\%$ | $\color{#f85149}-65.3\%$ | 52 | 34,580 |
| 10y | newhigh20 | 762,566.24 | $\color{#2dba4e}+7,525.7\%$ | $\color{#f85149}-64.6\%$ | 76 | 103,678 |
| 5y | sma100_filter | 22,038.35 | $\color{#2dba4e}+120.4\%$ | $\color{#f85149}-38.3\%$ | 60 | 4,631 |
| 5y | cooldown10 | 24,823.36 | $\color{#2dba4e}+148.2\%$ | $\color{#f85149}-34.9\%$ | 40 | 3,139 |
| 5y | price_2pct | 14,719.29 | $\color{#2dba4e}+47.2\%$ | $\color{#f85149}-35.1\%$ | 20 | 1,256 |
| 5y | newhigh20 | 28,782.72 | $\color{#2dba4e}+187.8\%$ | $\color{#f85149}-28.4\%$ | 36 | 3,311 |
| 3y | sma100_filter | 16,954.86 | $\color{#2dba4e}+69.5\%$ | $\color{#f85149}-38.3\%$ | 38 | 2,848 |
| 3y | cooldown10 | 19,305.79 | $\color{#2dba4e}+93.1\%$ | $\color{#f85149}-34.9\%$ | 24 | 1,899 |
| 3y | price_2pct | 14,719.29 | $\color{#2dba4e}+47.2\%$ | $\color{#f85149}-35.1\%$ | 20 | 1,256 |
| 3y | newhigh20 | 19,927.00 | $\color{#2dba4e}+99.3\%$ | $\color{#f85149}-28.4\%$ | 22 | 1,853 |
| 1y | sma100_filter | 10,237.68 | $\color{#2dba4e}+2.4\%$ | $\color{#f85149}-13.1\%$ | 6 | 291 |
| 1y | cooldown10 | 10,275.56 | $\color{#2dba4e}+2.8\%$ | $\color{#f85149}-13.1\%$ | 6 | 292 |
| 1y | price_2pct | 10,000.00 | 0.0% | 0.0% | 0 | 0 |
| 1y | newhigh20 | 9,997.35 | $\color{#f85149}-0.0\%$ | $\color{#f85149}-13.1\%$ | 6 | 288 |

Item 4, weekly trend confirmation: 🔴 REJECT (0/4 tail wins in both variants; ~45% of the 10-year final given up). The deferred baseline entries were net winners: 37 skipped, mean +8.52%; 33 skipped, mean +9.70%.

| Variant | 10y ret | 5y ret | 3y ret | 1y ret | 10y max DD | 10y final AUD | 10y trades | 10y fees | Strict-tail RA (Δ) |
|---|---|---|---|---|---|---|---|---|---|
| `sma100_filter` (baseline) | $\color{#2dba4e}+10,501.5\%$ | $\color{#2dba4e}+120.4\%$ | $\color{#2dba4e}+69.5\%$ | $\color{#2dba4e}+2.4\%$ | $\color{#f85149}-66.1\%$ | 1,060,145 | 116 | 255,575 | 51.00 (—) |
| `wk_sma20` | $\color{#2dba4e}+5,709.3\%$ | $\color{#2dba4e}+76.2\%$ | $\color{#2dba4e}+35.3\%$ | $\color{#f85149}-11.2\%$ | $\color{#f85149}-54.9\%$ | 580,927 | 76 | 127,231 | 17.25 (**−33.75**) |
| `wk_sma30` | $\color{#2dba4e}+5,703.9\%$ | $\color{#2dba4e}+157.2\%$ | $\color{#2dba4e}+58.1\%$ | $\color{#f85149}-0.8\%$ | $\color{#f85149}-50.4\%$ | 580,390 | 70 | 105,213 | 40.83 (**−10.17**) |

## 7. Evidence base

Supporting tables, carried over verbatim. Selection-bias note: the study scored ~540 configurations (32 strategies × 4 spans, 150 stop variants, 32 DCA configs, 226 sweep configs). A single-span win is a hypothesis. Only cross-span, OOS-surviving results count as evidence.

### 7.1 Per-span top 10 (campaign #6, 38-entry pool)

Ordered by after-tax gain (realised CGT, §8); membership = pre-tax top 10; each final value marked $\color{#2dba4e}+N$ / $\color{#f85149}-N$ vs the 10,000 start.

| # | Strategy | Final AUD | Return | Max DD | Exposure | Trades | Fees |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | **buy_hold** *(benchmark)* | $\color{#2dba4e}+574,350$ / $\color{#2dba4e}+310,455$ | $\color{#2dba4e}+5,644\%$ | $\color{#f85149}-82.3\%$ | 100.0% | 1 | 50 |
| 2 | sma100_filter | $\color{#2dba4e}+1,082,524$ / $\color{#2dba4e}+222,270$ | $\color{#2dba4e}+10,725\%$ | $\color{#f85149}-66.1\%$ | 54.4% | 114 | 260,869 |
| 3 | supertrend_20_3 | $\color{#2dba4e}+1,303,013$ / $\color{#2dba4e}+220,829$ | $\color{#2dba4e}+12,930\%$ | $\color{#f85149}-60.7\%$ | 53.6% | 104 | 350,303 |
| 4 | vol_target_20_6pct | $\color{#2dba4e}+612,227$ / $\color{#2dba4e}+194,101$ | $\color{#2dba4e}+6,022\%$ | $\color{#f85149}-80.8\%$ | 98.6% | 172 | 3,036 |
| 5 | donchian_100_50 | $\color{#2dba4e}+860,179$ / $\color{#2dba4e}+176,419$ | $\color{#2dba4e}+8,502\%$ | $\color{#f85149}-48.6\%$ | 41.2% | 26 | 59,781 |
| 6 | asymmetric_trend_exit *(custom — OOS REJECT, §7.3)* | $\color{#2dba4e}+710,742$ / $\color{#2dba4e}+151,193$ | $\color{#2dba4e}+7,007\%$ | $\color{#f85149}-64.6\%$ | 51.4% | 74 | 98,145 |
| 7 | sma_cross_10_30 | $\color{#2dba4e}+707,796$ / $\color{#2dba4e}+142,306$ | $\color{#2dba4e}+6,978\%$ | $\color{#f85149}-57.8\%$ | 53.1% | 128 | 313,608 |
| 8 | donchian_55_20 | $\color{#2dba4e}+689,207$ / $\color{#2dba4e}+136,779$ | $\color{#2dba4e}+6,792\%$ | $\color{#f85149}-55.1\%$ | 36.6% | 66 | 127,300 |
| 9 | vol_target_20 | $\color{#2dba4e}+439,923$ / $\color{#2dba4e}+115,558$ | $\color{#2dba4e}+4,299\%$ | $\color{#f85149}-75.0\%$ | 95.1% | 781 | 15,382 |
| 10 | sma_cross_20_60 | $\color{#2dba4e}+362,357$ / $\color{#2dba4e}+97,407$ | $\color{#2dba4e}+3,524\%$ | $\color{#f85149}-67.2\%$ | 52.8% | 70 | 67,651 |
| — | *buy & hold — #8 of 38 (benchmark)* | *$\color{#2dba4e}+574,350$ / $\color{#2dba4e}+310,455$* | *$\color{#2dba4e}+5,644\%$* | *$\color{#f85149}-82.3\%$* | *100.0%* | *1* | *50* |

| # | Strategy | Final AUD | Return | Max DD | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | asymmetric_trend_exit *(custom — OOS REJECT, §7.3)* | $\color{#2dba4e}+27,191$ / $\color{#2dba4e}+18,053$ | $\color{#2dba4e}+171.9\%$ | $\color{#f85149}-28.4\%$ | 36 |
| 2 | tsmom_252 | $\color{#2dba4e}+23,324$ / $\color{#2dba4e}+16,035$ | $\color{#2dba4e}+133.2\%$ | $\color{#f85149}-52.8\%$ | 28 |
| 3 | sma100_filter | $\color{#2dba4e}+22,038$ / $\color{#2dba4e}+15,913$ | $\color{#2dba4e}+120.4\%$ | $\color{#f85149}-38.2\%$ | 60 |
| 4 | sma200_filter | $\color{#2dba4e}+20,718$ / $\color{#2dba4e}+15,761$ | $\color{#2dba4e}+107.2\%$ | $\color{#f85149}-41.5\%$ | 40 |
| 5 | calendar_seasonality *(custom — OOS REJECT, §7.3)* | $\color{#2dba4e}+21,967$ / $\color{#2dba4e}+15,701$ | $\color{#2dba4e}+119.7\%$ | $\color{#f85149}-51.4\%$ | 803 |
| 6 | donchian_100_50 | $\color{#2dba4e}+23,486$ / $\color{#2dba4e}+15,147$ | $\color{#2dba4e}+134.9\%$ | $\color{#f85149}-31.2\%$ | 14 |
| 7 | momentum_trend_hybrid *(custom — KEEP, §7.3)* | $\color{#2dba4e}+20,917$ / $\color{#2dba4e}+14,736$ | $\color{#2dba4e}+109.2\%$ | $\color{#f85149}-38.2\%$ | 46 |
| 8 | tsmom_126 | $\color{#2dba4e}+19,044$ / $\color{#2dba4e}+13,382$ | $\color{#2dba4e}+90.4\%$ | $\color{#f85149}-49.4\%$ | 52 |
| 9 | combo_filter_x_ddscaling *(custom — REJECT, §7.3)* | $\color{#2dba4e}+16,814$ / $\color{#2dba4e}+13,086$ | $\color{#2dba4e}+68.1\%$ | $\color{#f85149}-37.0\%$ | 924 |
| 10 | donchian_55_20 | $\color{#2dba4e}+14,744$ / $\color{#2dba4e}+11,210$ | $\color{#2dba4e}+47.4\%$ | $\color{#f85149}-42.2\%$ | 38 |
| — | *buy & hold — #22 of 38 (benchmark)* | *$\color{#2dba4e}+10,201$ / $\color{#2dba4e}+10,130$* | *$\color{#2dba4e}+2.0\%$* | *$\color{#f85149}-66.0\%$* | *1* |

| # | Strategy | Final AUD | Return | Max DD | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | trailing_stop_30 | $\color{#2dba4e}+20,171$ / $\color{#2dba4e}+15,391$ | $\color{#2dba4e}+101.7\%$ | $\color{#f85149}-30.4\%$ | 2 |
| 2 | asymmetric_trend_exit *(custom — OOS REJECT, §7.3)* | $\color{#2dba4e}+19,943$ / $\color{#2dba4e}+14,878$ | $\color{#2dba4e}+99.4\%$ | $\color{#f85149}-28.4\%$ | 22 |
| 3 | sma100_filter | $\color{#2dba4e}+16,969$ / $\color{#2dba4e}+13,561$ | $\color{#2dba4e}+69.7\%$ | $\color{#f85149}-38.2\%$ | 38 |
| 4 | donchian_20_10 | $\color{#2dba4e}+17,614$ / $\color{#2dba4e}+13,187$ | $\color{#2dba4e}+76.1\%$ | $\color{#f85149}-30.9\%$ | 42 |
| 5 | combo_filter_x_ddscaling *(custom — REJECT, §7.3)* | $\color{#2dba4e}+14,840$ / $\color{#2dba4e}+12,175$ | $\color{#2dba4e}+48.4\%$ | $\color{#f85149}-37.0\%$ | 600 |
| 6 | supertrend_20_3 | $\color{#2dba4e}+15,086$ / $\color{#2dba4e}+12,022$ | $\color{#2dba4e}+50.9\%$ | $\color{#f85149}-42.0\%$ | 34 |
| 7 | donchian_100_50 | $\color{#2dba4e}+15,950$ / $\color{#2dba4e}+12,012$ | $\color{#2dba4e}+59.5\%$ | $\color{#f85149}-31.2\%$ | 10 |
| 8 | momentum_trend_hybrid *(custom — KEEP, §7.3)* | $\color{#2dba4e}+15,010$ / $\color{#2dba4e}+11,995$ | $\color{#2dba4e}+50.1\%$ | $\color{#f85149}-38.2\%$ | 34 |
| 9 | supertrend_10_2 | $\color{#2dba4e}+14,286$ / $\color{#2dba4e}+11,854$ | $\color{#2dba4e}+42.9\%$ | $\color{#f85149}-48.7\%$ | 64 |
| 10 | regime_gated_donchian *(custom — OOS REJECT, §7.3)* | $\color{#2dba4e}+15,424$ / $\color{#2dba4e}+11,555$ | $\color{#2dba4e}+54.2\%$ | $\color{#f85149}-38.6\%$ | 22 |
| — | *buy & hold — #26 of 38 (benchmark)* | *$\color{#2dba4e}+10,629$ / $\color{#2dba4e}+10,358$* | *$\color{#2dba4e}+6.3\%$* | *$\color{#f85149}-65.3\%$* | *1* |

| # | Strategy | Final AUD | Return | Max DD | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | supertrend_10_2 | $\color{#2dba4e}+10,873$ / $\color{#2dba4e}+10,463$ | $\color{#2dba4e}+8.7\%$ | $\color{#f85149}-12.8\%$ | 18 |
| 2 | supertrend_20_3 | $\color{#2dba4e}+10,281$ / $\color{#2dba4e}+10,149$ | $\color{#2dba4e}+2.8\%$ | $\color{#f85149}-17.5\%$ | 10 |
| 3 | sma100_filter | $\color{#2dba4e}+10,238$ / $\color{#2dba4e}+10,126$ | $\color{#2dba4e}+2.4\%$ | $\color{#f85149}-13.1\%$ | 6 |
| 4 | combo_filter_x_ddscaling *(custom — REJECT, §7.3)* | $\color{#2dba4e}+10,024$ / $\color{#2dba4e}+10,013$ | $\color{#2dba4e}+0.2\%$ | $\color{#f85149}-8.5\%$ | 122 |
| 5 | asymmetric_trend_exit *(custom — OOS REJECT, §7.3)* | $\color{#f85149}-9,997$ / $\color{#f85149}-9,997$ | $\color{#f85149}-0.0\%$ | $\color{#f85149}-13.1\%$ | 6 |
| 6 | regime_gated_donchian *(custom — OOS REJECT, §7.3)* | $\color{#f85149}-9,857$ / $\color{#f85149}-9,857$ | $\color{#f85149}-1.4\%$ | $\color{#f85149}-13.8\%$ | 8 |
| 7 | donchian_55_20 | $\color{#f85149}-9,857$ / $\color{#f85149}-9,857$ | $\color{#f85149}-1.4\%$ | $\color{#f85149}-13.8\%$ | 8 |
| 8 | donchian_20_10 | $\color{#f85149}-9,769$ / $\color{#f85149}-9,769$ | $\color{#f85149}-2.3\%$ | $\color{#f85149}-17.9\%$ | 14 |
| 9 | donchian_100_50 | $\color{#f85149}-9,740$ / $\color{#f85149}-9,740$ | $\color{#f85149}-2.6\%$ | $\color{#f85149}-13.1\%$ | 2 |
| 10 | sma200_filter | $\color{#f85149}-9,727$ / $\color{#f85149}-9,727$ | $\color{#f85149}-2.7\%$ | $\color{#f85149}-19.4\%$ | 2 |
| — | *buy & hold — #35 of 38 (benchmark)* | *$\color{#f85149}-5,175$ / $\color{#f85149}-5,175$* | *$\color{#f85149}-48.2\%$* | *$\color{#f85149}-55.0\%$* | *1* |

### 7.2 Systematic sweep (226 configs × 12 families; `sweep.py`, commit `21cfae6`)

In-sample full-span leaders. These are selection-biased: hypotheses only. The 5-year pool #1 is the OOS-rejected `asymmetric_trend_exit` — a leaderboard fact, not evidence. The 1-year leader `rsi_21_20` has only 3 trades, and its family fails the OOS test.

| Span | Config | Final AUD | Return | Max DD | Trades | Campaign registry winner (non-custom) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 10y | `st_14_4.0` | 1,579,509 | $\color{#2dba4e}+15,695\%$ | $\color{#f85149}-60.7\%$ | 94 | `supertrend_20_3` 1,303,013 |
| 5y | `sma_cross_3_100` | 25,363 | $\color{#2dba4e}+153.6\%$ | $\color{#f85149}-37.6\%$ | 38 | `donchian_100_50` 23,486 |
| 3y | `macd_17_35_12` | 22,128 | $\color{#2dba4e}+121.3\%$ | $\color{#f85149}-21.1\%$ | 43 | `trailing_stop_30` 20,154 |
| 1y | `rsi_21_20` | 11,907 | $\color{#2dba4e}+19.1\%$ | $\color{#f85149}-10.0\%$ | 3 | `supertrend_10_2` 10,873 |

Out-of-sample validation: rank each family on the 70% head, then score it on the untouched 30% tail. The strict test is the 10-year tail, where buy & hold returned +11.6%. Six of twelve families beat it. The best survivor is `sma100_filter` (+69.5%, max DD −38.3%). Bear-tail "wins" are mostly capital preservation. The `trailing_stop` ones are vacuous: zero exposure days, and `oos_final_aud` is exactly 10,000.0.

| Family winner | OOS return | OOS max DD | Verdict |
| --- | ---: | ---: | --- |
| `sma100_filter` (trend_filter) | **$\color{#2dba4e}+69.5\%$** | $\color{#f85149}-38.3\%$ | beat — best survivor |
| `macd_17_21_12` (macd) | $\color{#2dba4e}+55.8\%$ | $\color{#f85149}-27.6\%$ | beat — best DD-adjusted |
| `st_20_4.0` (supertrend) | $\color{#2dba4e}+51.6\%$ | $\color{#f85149}-41.1\%$ | beat |
| `donchian_30_20` (donchian) | $\color{#2dba4e}+24.4\%$ | $\color{#f85149}-40.4\%$ | beat |
| `sma_cross_3_30` (sma_cross) | $\color{#2dba4e}+20.1\%$ | $\color{#f85149}-39.4\%$ | beat |
| `mix_90` (constant_mix) | $\color{#2dba4e}+12.7\%$ | $\color{#f85149}-61.2\%$ | beat — marginal (+1.1pp) |
| `vt_40_6` (vol_target) | $\color{#2dba4e}+11.6\%$ | $\color{#f85149}-65.3\%$ | miss — ≈ B&H, worse DD |
| `tsmom_21` (tsmom) | $\color{#2dba4e}+0.9\%$ | $\color{#f85149}-48.6\%$ | miss |
| `trail_5` (trailing_stop) | $\color{#2dba4e}+0.0\%$ | 0.0% | miss — flat all tail |
| `kama_40` (kama) | $\color{#f85149}-11.1\%$ | $\color{#f85149}-52.5\%$ | miss |
| `boll_20_3.0` (bollinger) | $\color{#f85149}-12.5\%$ | $\color{#f85149}-32.2\%$ | miss |
| `rsi_7_20` (rsi) | $\color{#f85149}-35.3\%$ | $\color{#f85149}-55.0\%$ | miss |

### 7.3 Invented strategies (custom #1–#6) and custom #6

Verdicts (falsifiers pre-specified; ≥3/4 strict-tail OOS wins to keep):

| # | Strategy | Hypothesis | Baseline | OOS wins | Verdict |
|---|----------|------------|----------|---------:|---------|
| 1 | `regime_gated_donchian` | ATR-percentile regime gate improves Donchian breakouts in chop | `donchian_55_20` | 1/4 | **REJECT** |
| 2 | `momentum_trend_hybrid` | 252d momentum + 100d SMA trend filter | `tsmom_252` | 4/4 | **KEEP** |
| 3 | `drawdown_scaled_sizing` | Scale exposure down as drawdown deepens | `vol_target_20` | 4/4 | **KEEP** |
| 4 | `calendar_seasonality` | Calendar tilt on time-series momentum | `tsmom_252` | 0/4 | **REJECT** (null) |
| 5 | `asymmetric_trend_exit` | Fast 20d-high entry + slow SMA100 exit (hysteresis) | `donchian_55_20` | 2/4 | **REJECT** |
| 6 | `combo_filter_x_ddscaling` | sma100 entry gate × DD-scaled vol-target sizing (cycle-2 item 5) | `sma100_filter` | 2/4 | **REJECT** |

Full-span results:

| Strategy | 10y | 5y | 3y | 1y | 10y max DD |
|----------|----:|---:|---:|---:|-----------:|
| `asymmetric_trend_exit` | 710,742 ($\color{#2dba4e}+7,007\%$) | 27,191 ($\color{#2dba4e}+172\%$) | 19,927 ($\color{#2dba4e}+99\%$) | 9,997 ($\color{#f85149}-0\%$) | $\color{#f85149}-64.6\%$ |
| `regime_gated_donchian` | 306,649 ($\color{#2dba4e}+2,966\%$) | 14,494 ($\color{#2dba4e}+45\%$) | 15,411 ($\color{#2dba4e}+54\%$) | 9,857 ($\color{#f85149}-1\%$) | $\color{#f85149}-55.1\%$ |
| `drawdown_scaled_sizing` | 230,563 ($\color{#2dba4e}+2,206\%$) | 10,821 ($\color{#2dba4e}+8\%$) | 11,795 ($\color{#2dba4e}+18\%$) | 6,975 ($\color{#f85149}-30\%$) | **$\color{#f85149}-55.1\%$** |
| `calendar_seasonality` | 167,359 ($\color{#2dba4e}+1,574\%$) | 21,967 ($\color{#2dba4e}+120\%$) | 13,019 ($\color{#2dba4e}+30\%$) | 7,673 ($\color{#f85149}-23\%$) | $\color{#f85149}-66.8\%$ |
| `momentum_trend_hybrid` | 124,771 ($\color{#2dba4e}+1,148\%$) | 20,917 ($\color{#2dba4e}+109\%$) | 14,998 ($\color{#2dba4e}+50\%$) | 9,056 ($\color{#f85149}-9\%$) | $\color{#f85149}-65.7\%$ |
| *buy & hold (reference)* | *574,350 ($\color{#2dba4e}+5,644\%$)* | *10,821 ($\color{#2dba4e}+8\%$)* | *11,017 ($\color{#2dba4e}+10\%$)* | *5,175 ($\color{#f85149}-46\%$)* | *$\color{#f85149}-82.3\%$* |

OOS tails:

| Strategy | 10y | 5y | 3y | 1y | Beats baseline OOS (risk-adj.) |
|----------|----:|---:|---:|---:|:------------------------------ |
| `asymmetric_trend_exit` | $\color{#2dba4e}+99.3\%$ | $\color{#f85149}-1.6\%$ | $\color{#f85149}-0.03\%$ | $\color{#f85149}-0.8\%$ | 2/4 |
| `regime_gated_donchian` | $\color{#2dba4e}+54.1\%$ | $\color{#f85149}-22.1\%$ | $\color{#2dba4e}+8.3\%$ | $\color{#f85149}-0.2\%$ | 1/4 |
| `momentum_trend_hybrid` | $\color{#2dba4e}+50.0\%$ | $\color{#f85149}-19.1\%$ | $\color{#f85149}-9.4\%$ | $\color{#f85149}-9.4\%$ | **4/4** |
| `drawdown_scaled_sizing` | $\color{#2dba4e}+17.9\%$ | $\color{#f85149}-40.6\%$ | $\color{#f85149}-26.8\%$ | $\color{#f85149}-18.5\%$ | **4/4** |
| `calendar_seasonality` | $\color{#2dba4e}+30.2\%$ | $\color{#f85149}-45.8\%$ | $\color{#f85149}-21.9\%$ | $\color{#f85149}-21.9\%$ | 0/4 |

Best custom per span:

| Span | Window | Winner | Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-22 → 2026-12-22 | `asymmetric_trend_exit` † | 710,742 | $\color{#2dba4e}+7,007\%$ | $\color{#f85149}-64.6\%$ | 574,350 | $\color{#2dba4e}+5,644\%$ | $\color{#f85149}-82.3\%$ |
| 5y | 2021-12-22 → 2026-12-22 | `asymmetric_trend_exit` † | 27,191 | $\color{#2dba4e}+172\%$ | $\color{#f85149}-28.4\%$ | 10,821 | $\color{#2dba4e}+8.2\%$ | $\color{#f85149}-66.0\%$ |
| 3y | 2023-12-22 → 2026-12-22 | `asymmetric_trend_exit` † | 19,927 | $\color{#2dba4e}+99\%$ | $\color{#f85149}-28.4\%$ | 11,017 | $\color{#2dba4e}+10.2\%$ | $\color{#f85149}-65.3\%$ |
| 1y | 2025-12-22 → 2026-12-22 | `asymmetric_trend_exit` † | 9,997 | $\color{#f85149}-0\%$ | $\color{#f85149}-13.1\%$ | 5,175 | **$\color{#f85149}-48.2\%$** | $\color{#f85149}-55.0\%$ |

Takeaway: the leaderboard is not evidence. `regime_gated_donchian` posted the highest 10-year absolute return of any custom strategy (306,649 AUD) and was still rejected: its ATR-percentile gate blocked 197 of 346 breakouts. `asymmetric_trend_exit` is the sharpest near-miss — the widest 10-year-tail win and the best raw 10-year figure (710,742 AUD) — but it was rejected 2/4 against a 3/4 bar. The two KEEPs (`momentum_trend_hybrid`, `drawdown_scaled_sizing`) feed the final identification phase. For `drawdown_scaled_sizing`, the campaign #4 registry values govern (229,604 / 10,776 / 11,746 / 6,946); its own custom run quoted 230,563-era figures.

### 7.4 DCA allocation rules

| Rule | 10y | 5y | 3y | 1y |
| --- | ---: | ---: | ---: | ---: |
| lump_sum | **574,350** | 10,821 | **11,017** | 5,175 |
| value_avg | 240,089 | **15,372** | 6,938 | **7,184** |
| monthly_fixed | 59,561 | 11,291 | 6,514 | 7,132 |
| weekly_fixed | 56,250 | 11,200 | 6,418 | 7,053 |
| fixed_daily | 56,045 | 11,207 | 6,430 | 7,019 |
| dip_drawdown | 53,544 | 12,654 | 6,655 | 7,111 |
| dip_sma200 | 51,349 | 11,836 | 6,593 | 7,115 |
| trend_filter | 31,148 | 9,454 | 6,048 | 6,295 |

Bull regimes favour early deployment; bear and range regimes favour buying weakness. In the 1-year span, every DCA variant beat lump sum by 9.5–18.4pp. `trend_filter` is the worst DCA rule in every span. Cadence barely matters: 1-year finals are within 1.6% and 10-year finals within 6.3%. **The allocation rule matters; the cadence does not.**

### 7.5 Stop-loss overlays (180 variants: 6 stops × 30 signal families)

- **10y:** only 14 of 180 variants beat the base on final AUD, and 12 of 180 improved max DD. `supertrend_20_3` with a fixed 15% or 20% stop is *identical* to no stop; its fixed 10% stop costs 14.7% (1,110,997 vs 1,303,013). Fixed stops on `sma100_filter` never trip — all three are identical to the base (1,060,145). Trailing variants range from +3.4% (25%) to −41.9% (15%).
- **5y:** 38 of 180 beat the base. The best signal overlays are `tsmom_252__fixed10` (25,044 vs 23,324 base; DD −49.1 vs −52.8) and `donchian_100_50__fixed10` (23,932; DD −29.9 vs −31.2).
- **3y/1y:** 46–48/180 beat base.
- **Verdict:** a 10% fixed stop is cheap insurance on *momentum* strategies in range-bound regimes, and redundant-to-harmful on ATR-based trend filters. Exactly one stop turned a losing family positive: 1-year `sma200_filter__trail15`, −2.7% → +1.2%.

### 7.6 Out-of-sample selection guard (70/30 per span)

Best in-sample per family scored on the untouched 30% tail:

| Span | Family picks beating canonical OOS |
| --- | ---: |
| 10y | 6 / 12 |
| 5y | 4 / 12 |
| 3y | 4 / 12 |
| 1y | 3 / 12 |

Leaderboards from a fixed grid are partly luck. Only OOS-surviving picks are evidence.

## 8. After-tax results

Basis: Australian CGT at **47% flat** (45% top marginal rate + 2% Medicare levy), with **no CGT discount**, per owner direction. Disclosure: the 50% discount for assets held over 12 months remains law until 1 July 2027. The Treasury Laws Amendment (Tax Reform No. 1) Act 2026 then replaces it with cost-base indexation plus a 30% minimum tax, including a **deemed sale on 30 June 2027** (first return affected 2027–28; no crypto carve-out). Applying 0% across 2016–2026 is therefore conservative.

Mechanics: each sale is a taxable event. The cost base is **FIFO** (ATO default). Buy fees join the cost base; sell fees reduce proceeds. Gains fall in **Australian financial years** (1 Jul – 30 Jun). Losses net and carry forward indefinitely. Tax is paid out of cash at each FY-end; if cash is short, BTC is sold and that gain is taxed the same year, solved to a fixed point. The position is **deemed sold** at window end. There are **no Bitcoin network fees** (0.0001 BTC ≈ 7 AUD would only arise on withdrawal, which this lab never does). This is a record-keeping aid, **not tax advice**.

10y leaderboard flip (pre-tax → after tax):

| # | Strategy | Final, pre-tax (AUD) | Final, after tax (AUD) | Tax paid (AUD) | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | **buy_hold** (benchmark) | 574,350 | 310,455 | 263,895 | 1 |
| 2 | sma100_filter | 1,082,524 | 222,270 | 188,943 | 114 |
| 3 | supertrend_20_3 | 1,303,013 | 220,829 | 209,144 | 104 |
| 4 | vol_target_20_6pct | 612,227 | 194,101 | 161,899 | 172 |
| 5 | donchian_100_50 | 860,179 | 176,419 | 180,083 | 26 |
| 6 | asymmetric_trend_exit | 710,742 | 151,193 | 125,209 | 74 |
| 7 | sma_cross_10_30 | 707,796 | 142,306 | 157,230 | 128 |
| 8 | donchian_55_20 | 689,207 | 136,779 | 146,945 | 66 |
| 9 | vol_target_20 | 439,923 | 115,558 | 93,148 | 781 |
| 10 | sma_cross_20_60 | 362,357 | 97,407 | 100,630 | 70 |

- Buy & hold moves from #8 pre-tax to #1 after tax: 310,455 vs 222,270 for the best trader. `sma100_filter` moves from #2 pre-tax to #2 after tax; `supertrend_20_3` moves from #1 pre-tax to #3 after tax.
- The gap flips sign. Pre-tax, the best trader beat buy & hold by 2.27×. After tax, buy & hold beats the best trader by 1.40×.
- Turnover is the tax-efficiency variable. `donchian_100_50` (26 trades) keeps 176,419 of its 860,179 pre-tax final. `vol_target_20` (781 trades) keeps 115,558 of 439,923.

Shorter windows (B&H raw returns: 5y +2.0%, 3y +6.3%, 1y −48.2%):

| Span | After-tax winner | Winner, after tax (AUD) | Buy & hold, after tax (AUD) | Buy & hold rank (pre-tax → after tax) |
| --- | --- | ---: | ---: | --- |
| 5y | asymmetric_trend_exit | 18,053 | 10,130 | #22 → #17 |
| 3y | trailing_stop_30 | 15,391 | 10,358 | #26 → #19 |
| 1y | supertrend_10_2 | 10,463 | 5,175 | #35 → #35 |

Verification: at 0% tax the overlay is equivalent to the canonical engine. The buy & hold 10-year figure hand-computes as `574,350 − 0.47 × (574,350 × 0.995 − 10,000) = 310,455.22 AUD`. A double-counting bug in `tax_engine.py` was found and fixed on 2026-12-21, and **148 runs were recomputed** (largest unpaid liability: 0.03 AUD). Findings: deferral beats rate shopping; loss harvesting works; buy & hold is structurally the most tax-efficient. The 2027 regime (indexation + 30% minimum tax + deemed sale) is **not modelled**.

## 9. Risks & caveats

- **One asset, one pair, one decade.** Everything comes from a single BTC-AUD series. No regime outside it is represented.
- **Multiple comparisons.** The study scored ≈540 configurations, so the 10-year full-span leaderboard is selection-biased by construction. Only cross-span-consistent, OOS-surviving results are treated as evidence here.
- **Idealised execution.** Fills happen at the same-day close, with no slippage or spread and no intraday risk modelling. The 15-minute intraday set exists, but it cannot feed the frozen daily-close model without a separate labelled harness.
- **Walk-forward lens caveat.** The selection-frequency diagnostic rules out a harness bug (36/36 reproduction), but a frequency reading would name `st_20_4.0` instead of the winner (§5). The strict-tail RA lens does not.
- **The strict tail is one ~3-year window** (2023-12-22 → 2026-12-22). Beating a −33% to −55% benchmark in a bear tail is mostly capital preservation, not alpha.
- **Fee-tier sensitivity.** Beyond the tested 0.3–1.0% per side, sensitivity is unmodelled. The winner is cost-robust within the tested range.
- **Survivorship of the idea space.** Failed families were dropped from the pool. The pool was pre-specified, but the space around it was not exhaustively enumerated.
- **Research only — not financial advice.** `bot/live.py` stays a stub, so nothing here can place a real order. The default-strategy question is the owner's call.

## 10. Recommendation

1. **Primary signal: `sma100_filter` or `donchian_100_50`.** `donchian_100_50` has the best 5-year result (+134.9%) and the shallowest 10-year drawdown of the leaders (−48.6%). The sweep reinforces `sma100_filter` (+69.7% strict-tail, max DD −38.2%).
2. **Keep `donchian_55_20` (current default) as the secondary.**
3. **Bear-regime posture:** prefer configurations that can sit in cash. Flat-when-broken rules preserved 108% of capital in the 1-year span, vs 52% for buy & hold.
4. **DCA block: use `value_avg`, drop the trend filter.**
5. **Stops: 10% fixed on momentum is cheap insurance; don't add stops to ATR-based filters.**
6. **Do not promote any single-span winner to the live/paper default.** Require cross-span consistency and a walk-forward pass first. No single-span winner was promoted in cycles 2–4; the weekday gate was flagged, then NOT PROMOTED.

## 11. Open items

- [x] **Data-refresh gate (cycle-3 item 2) — DONE 2026-12-22 12:05 AEDT.** Fetched daily (3,652 bars) and 15-minute intraday data (5,754 bars); snapshot taken per the cycle-2 data policy; `campaign.py` re-run exactly once (campaign #6, 38-entry pool); tax overlay recomputed; revalidation confirmed the winner holds (strict-tail RA 50.56, 10y rank #2 of 38, top-4 every span); 2026-12-20 reconciled to the finalised **71,785.67** (+0.11% vs the frozen partial 71,709.30). The 2026-12-21 daily bar was absent from the feed across three fetches — disclosed as a 1-day gap, not backfilled.
- [ ] Fee-tier sensitivity sweep (0.1% / 0.25% / 0.5%) for the top 5.
- [ ] Test `trailing_stop_30`'s 3y win against a re-entrant variant.
- [x] Exhaustive parameter sweep (226 configs × 12 families) — done 2026-12-20 (§7.2).
- [x] Invented custom strategies — 6/6 evaluated; `program.custom_queue` exhausted (§7.3).
- [x] Walk-forward identification of the winner — done 2026-12-20 (§5).

## 12. Experiment log

One line per research run: date (AEDT), what ran, verdict, commit. Process entries (tooling, dashboards, health checks) were omitted during the restructure; they remain in git history. The full narrative record is the pre-restructure report (`git show d891b76:research/strategy-lab/REPORT.md`). **Future ticks: append exactly one line here.**

- 2026-12-20 — Campaign #1 (initial baseline) — `7d7cd72`
- 2026-12-20 — Campaign #2 (stability re-run) — `9143e3b`
- 2026-12-20 — Campaign #3 (weekly cron re-run) — `6d660b7`
- 2026-12-20 — Sweep S1 (systematic parameter sweep + OOS validation) — `21cfae6`
- 2026-12-20 — Custom #1: regime_gated_donchian (invented, REJECT) — `ab39834`
- 2026-12-20 — Custom #2: momentum_trend_hybrid (invented, KEEP) — `daa4d39`
- 2026-12-20 — Custom #3: drawdown_scaled_sizing (invented, KEEP) — `415a478`
- 2026-12-20 — Custom #4: calendar_seasonality (invented, REJECT — null) — `005f5a9`
- 2026-12-20 — Custom #5: asymmetric_trend_exit (invented, REJECT) — `a058331`
- 2026-12-20 — FINAL: walk-forward identification (winner named; job paused) — `a1ef05a`
- Campaign #4 + data refresh + ranking diff — run 2026-12-20 22:01 AEDT — `6bfd263`
- **2026-12-21 02:28** — Tax overlay: after-tax campaign (owner direction: top bracket, no CGT discount) — `f22a2c3`
- **2026-12-21 02:53** — Cycle 2 item 2: winner parameter sensitivity (verdict ROBUST) + tax-file gap closed — `5547d6e`
- **2026-12-21 03:05** — Cycle 2 item 3: winner cost sensitivity (verdict COST-ROBUST) — `10e627f`
- **2026-12-21 03:22** — Cycle 2 item 4: winner WF-protocol robustness (verdict PROTOCOL-SENSITIVE — flagged) — `728dd98`
- **2026-12-21 03:32** — Cycle 2 item 5: combo hypothesis (verdict REJECT) — cycle 2 complete; cron paused — `69a5581`
- **2026-12-21 08:10** — Cycle 3 seeded on "resume research"; item 1 WF-lens diagnostic (verdict LENS-DISMISSIVE) — `53d059b`
- **2026-12-21 11:15** — Cycle 3 item-2 gate check: refresh deferred; live-feed gap found — `d785e67`
- **2026-12-21 19:40** — Tick: cycle-4 item 1 evaluated (weekday gate + bar-shape filters); h4a KEEP-FLAGGED, h4b REJECT — `b231078`
- **2026-12-21 20:15** — Tick: cycle-4 item 2 evaluated (vol-regime sizing); all three variants REJECT — `5a4603f`
- **2026-12-21 21:07** — Tick: cycle-4 item 3 evaluated (re-entry / recovery rules); all three variants REJECT — `a2f7dc5`
- **2026-12-21 21:47** — Tick: cycle-4 item 4 evaluated (weekly trend confirmation); both variants REJECT; cycle 4 declared complete — `de14a2f`
- **2026-12-21 23:05** — Tick: cycle-4 item-1 follow-up — clean head/tail weekday validation → NOT PROMOTED (flag closed) — `1d55fbb`
- **2026-12-21 23:34** — Live-section dashboard mentions removed; 15-min intraday fetch added to the refresh workflow (refs #1) — `ccf964f`
- **2026-12-21 23:58** — cycle-3 item-2 gate rechecked (still not met); 12-20 feed close recovered — `d891b76`
- **2026-12-22 01:50** — cycle-3 item-2 gate rechecked (still not met); metrics/report tooling landed (refs #1, #3) — `d891b76`
- **2026-12-22 03:30** — cycle-3 item-2 gate rechecked (6th; still not met); pre-gate cadence recorded — `d891b76`
- **2026-12-22 09:22 AEDT** — Report restructured to the 12-section layout (issue #3); metrics persisted to `results/metrics.json` — see git log
- **2026-12-22 12:05 AEDT** — Cycle-3 item 2: data refresh (3,652 daily bars, 2016-12-22 → 2026-12-22; the 2026-12-21 daily bar is absent from the feed across three fetches — disclosed, not backfilled; 2026-12-20 close reconciled to the finalised 71,785.67, +0.11% vs the frozen partial 71,709.30) + 5,754 intraday bars; campaign #6 (38-entry pool) run exactly once + tax overlay + revalidation: winner holds (sma100_filter strict-tail RA 50.6, 10y rank #2 of 38, top-4 every span); tables regenerated — see git log.
- 2026-12-22 16:55 AEDT — Cycle-3 item 2 bookkeeping completed (recovery of the interrupted 12:05 tick): stale status-board, §3, §5 and census values refreshed from campaign #6; consistency table recomputed — the top-5 now includes `combo_filter_x_ddscaling` (mean rank 8.25), displacing `donchian_55_20` (8.50); both census rows flipped to confirmed; ledger marked done. Committed with this entry.