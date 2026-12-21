# BTC-AUD Strategy Lab — Living Report

> **Agent-maintained.** The btc-strategy-lab agent updates this file after
> every campaign run. Newest analysis at the top of each section; the
> experiment log (bottom) is append-only.
>
> **Timezone:** all timestamps in this report are Australia/Sydney local time (AEDT, UTC+11 in daylight saving; AEST, UTC+10 in winter). Harness JSON keeps UTC.
>
> **Status (2026-12-21 23:05 AEDT):** ✅ **CYCLE 4 COMPLETE** (§16.5) —
> all 4 pre-specified items evaluated:
> 1 🔴 weekday gate KEEP-FLAGGED → **NOT PROMOTED** — clean head/tail
> follow-up closed the owner-decision flag (§16.1) ·
> 2 🔴 vol-regime sizing **REJECT** (§16.2) · 3 🔴 re-entry/recovery rules
> **REJECT** (§16.3) · 4 🔴 weekly confirmation **REJECT** (§16.4).
> No winner switch — **`sma100_filter` stands** (§12; `st_20_4.0`
> documented alternative). Earlier cycles complete: campaigns + 226-config
> sweep (§10), invented strategies (§11), after-tax overlay (§13),
> robustness battery (§14), WF-lens diagnostic (§15.1).
> **Data gate:** cycle-3 item 2 (refresh + re-validation) ⚪ pending —
> rechecked 2026-12-22 03:30 AEDT (6th): the 2026-12-21 daily bar is
> still in progress (completes 2026-12-22 11:00 AEDT); earliest useful
> fetch **2026-12-22 11:00 AEDT** (§15.2); pre-gate ticks stay silent
> per the ledger cadence note. **Pool:** 37 entries ·
> data 2016-12-20 .. 2026-12-20, 3,653 daily BTC-AUD bars (fetched
> 2026-12-20 22:00 AEDT).
> **Last updated:** 2026-12-22 03:30 AEDT — cycle-3 item-2 gate recheck,
> 6th (12-21 bar still in progress at 69,574.66; 12-20 close corroborated
> 71,785.67; refresh deferred to ≥11:00 AEDT; pre-gate tick cadence
> recorded in the ledger). No campaign/tax change (dataset unchanged); no
> leaderboard number, rank or winner changed.

**Model (fixed):** 10,000 AUD start · 0.5% fee per side · same-day close
fills · long-only · no leverage · no slippage/spread modelled · **paper
trading only — nothing in this repo can place a real order.**

**Scope:** 32 signal strategies (14 canonical families + 18 pre-specified
grid sub-strategies), 6 stop-loss overlays × signal families, 8 DCA
allocation rules, buy & hold + cash benchmarks — each across the trailing
**10y / 5y / 3y / 1y** spans.

---

## TLDR — the top 10 results overall

The ten best paper-trading results in the whole study: every strategy
ranked in every window together by final AUD from the 10,000 start.
**Buy & hold is in the ranking pool** — now 37 entries: campaign #4
auto-discovered the 5 invented strategies (§11) — and takes the #7 spot.
The 10-year window compounds for longest, so it fills the whole overall
list — the per-window top 10s are in §2, the most consistent performers
in §1.

Legend: 🟢 ▲ = gain · 🔴 ▼ = loss (final value vs the 10,000 start, and
return). Worst fall from peak is always a loss figure, so it stays
unmarked.

| # | Strategy | Span | Final value (AUD) | Return | Worst fall from peak | Trades |
| --- | --- | --- | --- | --- | ---: | ---: |
| 1 | `supertrend_20_3` | 10 years | 🟢 ▲ 1,303,013 | 🟢 ▲ +12,930% | −60.7% | 104 |
| 2 | `sma100_filter` | 10 years | 🟢 ▲ 1,060,145 | 🟢 ▲ +10,501% | −66.1% | 116 |
| 3 | `donchian_100_50` | 10 years | 🟢 ▲ 860,179 | 🟢 ▲ +8,502% | −48.6% | 26 |
| 4 | `asymmetric_trend_exit` *(custom — OOS REJECT, §11)* | 10 years | 🟢 ▲ 710,742 | 🟢 ▲ +7,007% | −64.6% | 74 |
| 5 | `sma_cross_10_30` | 10 years | 🟢 ▲ 707,796 | 🟢 ▲ +6,978% | −57.8% | 128 |
| 6 | `donchian_55_20` | 10 years | 🟢 ▲ 689,207 | 🟢 ▲ +6,792% | −55.1% | 66 |
| 7 | `buy_hold` *(benchmark)* | 10 years | 🟢 ▲ 647,259 | 🟢 ▲ +6,373% | −82.3% | 1 |
| 8 | `vol_target_20_6pct` | 10 years | 🟢 ▲ 540,570 | 🟢 ▲ +5,306% | −80.8% | 172 |
| 9 | `vol_target_20` | 10 years | 🟢 ▲ 398,749 | 🟢 ▲ +3,887% | −75.0% | 782 |
| 10 | `sma_cross_20_60` | 10 years | 🟢 ▲ 362,357 | 🟢 ▲ +3,524% | −67.2% | 70 |

Buy & hold's other ranks: #19 of 37 over 5 years, #24 over 3 years, #33
over 1 year — it only reaches an overall top 10 through the 10-year window.

**After tax (added 2026-12-21, §13):** Australian CGT at the top
bracket (47%, no discount — owner direction) flips the 10-year leaderboard:
buy & hold takes #1 overall at 349,268 AUD after tax, ahead of the best
trader (220,829). Pre-tax the best trader was 2.01× buy & hold; after tax
buy & hold is 1.58× the best trader — it pays tax once instead of every
year. In the 5y/3y/1y windows the trend strategies still lead after tax
(buy & hold's own raw return is too weak there). Model, assumptions and
per-span tables: §13.

### Visual scoreboard — campaign #4 (added 2026-12-21, refs #2)

Generated from `results/campaign.json` + the search-space ledger — no
hand-typed numbers; ranks cross-checked cell-for-cell against §1's
re-verified consistency table. Subject to the table-freshness rule:
regenerate whenever `results/campaign.json` changes.

**The program so far** (all dates AEDT):

```mermaid
timeline
    2026-12-20 : Campaigns 1-3 + sweep S1 (226 configs) : Invented strategies 1-5 : FINAL winner named
    2026-12-21 : After-tax overlay : Cycle 2 robustness battery : Cycle 3 WF-lens diagnostic : Cycle 4 complete, all items evaluated
```

**Magnitude by span** — top 5 by final AUD from the 10,000 start; bar
length ∝ √final (linear bars would hide every non-leader on long spans):

**10y** (bar ∝ √final, 24 blocks = span max)

| Strategy | Final AUD | |
| --- | ---: | ---: |
| `supertrend_20_3` | 1,303,013 | ████████████████████████ |
| `sma100_filter` | 1,060,145 | ██████████████████████ |
| `donchian_100_50` | 860,179 | ███████████████████ |
| `asymmetric_trend_exit` | 710,742 | ██████████████████ |
| `sma_cross_10_30` | 707,796 | ██████████████████ |
| `buy_hold` *(benchmark)* | 647,259 | █████████████████ |

**5y** (bar ∝ √final, 24 blocks = span max)

| Strategy | Final AUD | |
| --- | ---: | ---: |
| `asymmetric_trend_exit` | 27,191 | ████████████████████████ |
| `donchian_100_50` | 23,486 | ██████████████████████ |
| `tsmom_252` | 23,324 | ██████████████████████ |
| `sma100_filter` | 22,038 | ██████████████████████ |
| `calendar_seasonality` | 21,967 | ██████████████████████ |
| `buy_hold` *(benchmark)* | 10,821 | ███████████████ |

**3y** (bar ∝ √final, 24 blocks = span max)

| Strategy | Final AUD | |
| --- | ---: | ---: |
| `trailing_stop_30` † | 20,154 | ████████████████████████ |
| `asymmetric_trend_exit` | 19,927 | ████████████████████████ |
| `donchian_20_10` | 17,614 | ██████████████████████ |
| `sma100_filter` | 16,955 | ██████████████████████ |
| `donchian_100_50` | 15,937 | █████████████████████ |
| `buy_hold` *(benchmark)* | 11,017 | ██████████████████ |

† `trailing_stop_30` made only 2 trades in the 3y span and is
window-state dependent — low-evidence leader (§1); `asymmetric_trend_exit`
(the 5y leader) is OOS-REJECTED (§11) — see the matrix note below.

**1y** (bar ∝ √final, 24 blocks = span max)

| Strategy | Final AUD | |
| --- | ---: | ---: |
| `supertrend_10_2` | 10,873 | ████████████████████████ |
| `supertrend_20_3` | 10,281 | ███████████████████████ |
| `sma100_filter` | 10,238 | ███████████████████████ |
| `asymmetric_trend_exit` | 9,997 | ███████████████████████ |
| `donchian_55_20` | 9,857 | ███████████████████████ |
| `buy_hold` *(benchmark)* | 5,345 | █████████████████ |

**Consistency rank matrix** — rank by final AUD within each span across
the 37-entry pool (🟩 1–5 · 🟨 6–12 · 🟧 13–24 · 🟥 25–37); top 5 + benchmark,
same rows as §1's consistency table:

| Strategy | 10y | 5y | 3y | 1y | Avg rank |
| --- | :---: | :---: | :---: | :---: | ---: |
| `asymmetric_trend_exit` † | 🟩 4 | 🟩 1 | 🟩 2 | 🟩 4 | **2.75** |
| `sma100_filter` | 🟩 2 | 🟩 4 | 🟩 4 | 🟩 3 | **3.25** |
| `donchian_100_50` | 🟩 3 | 🟩 2 | 🟩 5 | 🟨 8 | **4.50** |
| `supertrend_20_3` | 🟩 1 | 🟧 13 | 🟨 7 | 🟩 2 | **5.75** |
| `donchian_55_20` | 🟨 6 | 🟨 9 | 🟨 10 | 🟩 5 | **7.50** |
| `buy_hold` *(benchmark)* | 🟨 7 | 🟧 19 | 🟧 24 | 🟥 33 | **20.75** |

† `asymmetric_trend_exit` tops the consistency table but is an OOS-REJECTED
invented strategy (§11) — leaderboard fact, not evidence. `sma100_filter` is
the FINAL winner (§12): consistency #2, strict-tail OOS-surviving,
walk-forward-validated. Buy & hold ranks 7 / 19 / 24 / 33 (avg 20.75):
a fine long-run hold, an inconsistent one.

**Verdict census** (search-space ledger `result.verdict` + §11/§14 records;
🟢 keep/robust · 🟡 flagged/sensitive/diagnostic · 🔴 reject · ⚪ pending):

| Phase | Verdicts |
| --- | --- |
| Invented #1–#5 (§11) | 🟢 ×2 (`momentum_trend_hybrid`, `drawdown_scaled_sizing`) · 🔴 ×3 |
| Custom #6 combo filter (§14.4) | 🔴 REJECT |
| Cycle 2 robustness (§14) | 🟢 `data_refresh_campaign_diff` · 🟢 `winner_param_sensitivity` · 🟢 `winner_cost_sensitivity` · 🟡 `winner_wf_protocol_robustness` · 🔴 `combo_filter_x_ddscaling` |
| Cycle 3 (§15) | 🟡 `wf_lens_diagnostic` · ⚪ `data_refresh_revalidation` |
| Cycle 4 (§16) | 🟡 `weekday_bar_shape` · 🔴 `vol_regime_sizing` · 🔴 `reentry_recovery` · 🔴 `weekly_confirmation` |

---

## 1. Headline results

Best strategy per span (final AUD from 10,000 start) vs buy & hold:

| Span | Window | Winner | Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-20 → 2026-12-20 | `supertrend_20_3` | 🟢 ▲ 1,303,013 | 🟢 ▲ +12,930% | −60.7% | 🟢 ▲ 647,259 | 🟢 ▲ +6,373% | −82.3% |
| 5y | 2021-12-20 → 2026-12-20 | `asymmetric_trend_exit`† | 🟢 ▲ 27,191 | 🟢 ▲ +171.9% | −28.4% | 🟢 ▲ 10,821 | 🟢 ▲ +8.2% | −66.0% |
| 3y | 2023-12-20 → 2026-12-20 | `trailing_stop_30`* | 🟢 ▲ 20,154 | 🟢 ▲ +101.5% | −30.4% | 🟢 ▲ 11,017 | 🟢 ▲ +10.2% | −65.3% |
| 1y | 2025-12-20 → 2026-12-20 | `supertrend_10_2` | 🟢 ▲ 10,873 | 🟢 ▲ +8.7% | −12.8% | 🔴 ▼ 5,345 | 🔴 ▼ **−46.5%** | −55.0% |

\* `trailing_stop_30` made only **2 trades** in the 3y span and is
window-state dependent — treat its 3y win as low-evidence (see §5, OOS guard).

† `asymmetric_trend_exit` is an invented strategy with an **OOS REJECT
verdict** (2/4 tails, §11) — its 5y campaign win is an in-sample
leaderboard fact, not evidence. The mission's criteria require OOS
survival, so the most consistent surviving candidate remains
`sma100_filter` (§12).

**The most consistent performers across all four spans** (rank by final AUD
in each span; lower is better; pool = all 37 entries of campaign #4 —
31 signal strategies + 5 invented strategies + buy & hold — re-verified
2026-12-21):

| Strategy | 10y | 5y | 3y | 1y | Avg rank | Character |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `asymmetric_trend_exit` † | 4 | 1 | 2 | 4 | **2.75** | early 20d-high entries, slow SMA100 exit — OOS REJECT (§11); in-sample consistency only |
| `sma100_filter` | 2 | 4 | 4 | 3 | **3.25** | long when close > 100d SMA, else cash — the FINAL winner (§12) |
| `donchian_100_50` | 3 | 2 | 5 | 8 | **4.50** | wide breakout channel, few trades (26 over 10y) |
| `supertrend_20_3` | 1 | 13 | 7 | 2 | **5.75** | ATR trend filter; huge 10y, weak 5y |
| `donchian_55_20` | 6 | 9 | 10 | 5 | **7.50** | the bot's current default strategy |

† Tops the campaign-consistency table but **fails the OOS gate** (2/4
tails, §11) — the mission's criteria require OOS survival, so this does
not displace `sma100_filter`. Leaderboard ≠ evidence.

Buy & hold, for comparison, ranks 7 / 19 / 24 / 33 across 10y / 5y / 3y / 1y
(average 20.75): a fine long-run hold, an inconsistent one.

Bottom of every span, always: **mean-reversion** (`rsi_meanrev_7` ranked
36th–37th of 37 in all four spans; `bollinger_rev_*` similar). On this
asset, in this decade, buying dips against the trend is the worst thing you
can do — confirmed again on refreshed data.

**Invented strategies (custom #1–#5):** evaluated 2026-12-20 — two KEEP
(`momentum_trend_hybrid`, `drawdown_scaled_sizing`, both 4/4 OOS vs
baseline), three REJECT. Full metrics in **§11**; the KEEPs feed the final
walk-forward identification. All five now rank inside the campaign #4 pool
(§1/§2 tables, tagged *(custom)*).

**FINAL identification (walk-forward):** complete 2026-12-20 — nominated
winner **`sma100_filter`** (most cross-span consistent: top-3 in every span,
best strict 10y-tail OOS RA 50.4); `st_20_4.0` is the documented alternative
under a walk-forward selection-frequency reading. Full evidence, the flagged
judgment call, and caveats in **§12**.

**Regime note:** the 1y span (Dec 2025 → Dec 2026) is a bear market —
BTC-AUD fell **−46%**; buy & hold ended at 5,345 AUD. The winners in that
window are the ones that **got flat and stayed in cash** (`supertrend_10_2`
+8.7% with only −12.8% max DD). This matches the earlier reviewed finding
(`../strategy-report.md`: donchian "mostly by staying flat") — capital
preservation is what works in drawdown years.

## 2. Performance detail

### 10y span — top 10

| # | Strategy | Final AUD | Return | Max DD | Exposure | Trades | Fees |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | supertrend_20_3 | 🟢 ▲ 1,303,013 | 🟢 ▲ +12,930% | −60.7% | 53.6% | 104 | 350,303 |
| 2 | sma100_filter | 🟢 ▲ 1,060,145 | 🟢 ▲ +10,501% | −66.1% | 54.4% | 116 | 255,575 |
| 3 | donchian_100_50 | 🟢 ▲ 860,179 | 🟢 ▲ +8,502% | −48.6% | 41.1% | 26 | 59,781 |
| 4 | asymmetric_trend_exit *(custom)* | 🟢 ▲ 710,742 | 🟢 ▲ +7,007% | −64.6% | 51.4% | 74 | 98,145 |
| 5 | sma_cross_10_30 | 🟢 ▲ 707,796 | 🟢 ▲ +6,978% | −57.8% | 53.1% | 128 | 313,608 |
| 6 | donchian_55_20 | 🟢 ▲ 689,207 | 🟢 ▲ +6,792% | −55.1% | 36.6% | 66 | 127,300 |
| 7 | **buy_hold** *(benchmark)* | 🟢 ▲ 647,259 | 🟢 ▲ +6,373% | −82.3% | 100.0% | 1 | 50 |
| 8 | vol_target_20_6pct | 🟢 ▲ 540,570 | 🟢 ▲ +5,306% | −80.8% | 98.6% | 172 | 2,592 |
| 9 | vol_target_20 | 🟢 ▲ 398,749 | 🟢 ▲ +3,887% | −75.0% | 95.1% | 782 | 13,540 |
| 10 | sma_cross_20_60 | 🟢 ▲ 362,357 | 🟢 ▲ +3,524% | −67.2% | 52.8% | 70 | 67,651 |

Buy & hold is ranked in the pool (owner instruction) and takes #7; with it
and the customs inside the table, `tsmom_126` (351,992 AUD) is the next
strategy outside the top 10 (`const_mix_75`, 319,498 AUD, is #12). Worst:
`rsi_meanrev_7` 2,104 AUD (−79.0%). Note the fee drag on fast strategies:
`sma_cross_10_30` paid 313,608 AUD in fees over 10y — its +6,978% is net
of that, but a 0.1% tier (not modelled here) would reshuffle the middle of
the table.

### 5y span — top 10 (a bear-then-recovery window; B&H +8.2%)

| # | Strategy | Final AUD | Return | Max DD | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | asymmetric_trend_exit *(custom — OOS REJECT, §11)* | 🟢 ▲ 27,191 | 🟢 ▲ +171.9% | −28.4% | 36 |
| 2 | donchian_100_50 | 🟢 ▲ 23,486 | 🟢 ▲ +134.9% | −31.2% | 14 |
| 3 | tsmom_252 | 🟢 ▲ 23,324 | 🟢 ▲ +133.2% | −52.8% | 28 |
| 4 | sma100_filter | 🟢 ▲ 22,038 | 🟢 ▲ +120.4% | −38.2% | 60 |
| 5 | calendar_seasonality *(custom — OOS REJECT, §11)* | 🟢 ▲ 21,967 | 🟢 ▲ +119.7% | −51.4% | 803 |
| 6 | sma200_filter | 🟢 ▲ 21,186 | 🟢 ▲ +111.9% | −41.5% | 40 |
| 7 | momentum_trend_hybrid *(custom — KEEP, §11)* | 🟢 ▲ 20,917 | 🟢 ▲ +109.2% | −38.2% | 46 |
| 8 | tsmom_126 | 🟢 ▲ 19,475 | 🟢 ▲ +94.8% | −49.4% | 52 |
| 9 | donchian_55_20 | 🟢 ▲ 14,744 | 🟢 ▲ +47.4% | −42.2% | 38 |
| 10 | sma_cross_20_60 | 🟢 ▲ 14,502 | 🟢 ▲ +45.0% | −41.5% | 34 |
| — | *buy & hold — #19 of 37 (benchmark)* | *🟢 ▲ 10,821* | *🟢 ▲ +8.2%* | *−66.0%* | *1* |

### 3y span — top 10

| # | Strategy | Final AUD | Return | Max DD | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | trailing_stop_30* | 🟢 ▲ 20,154 | 🟢 ▲ +101.5% | −30.4% | 2 |
| 2 | asymmetric_trend_exit *(custom — OOS REJECT, §11)* | 🟢 ▲ 19,927 | 🟢 ▲ +99.3% | −28.4% | 22 |
| 3 | donchian_20_10 | 🟢 ▲ 17,614 | 🟢 ▲ +76.1% | −30.9% | 42 |
| 4 | sma100_filter | 🟢 ▲ 16,955 | 🟢 ▲ +69.5% | −38.2% | 38 |
| 5 | donchian_100_50 | 🟢 ▲ 15,937 | 🟢 ▲ +59.4% | −31.2% | 10 |
| 6 | regime_gated_donchian *(custom — OOS REJECT, §11)* | 🟢 ▲ 15,411 | 🟢 ▲ +54.1% | −38.6% | 22 |
| 7 | supertrend_20_3 | 🟢 ▲ 15,074 | 🟢 ▲ +50.7% | −42.0% | 34 |
| 8 | momentum_trend_hybrid *(custom — KEEP, §11)* | 🟢 ▲ 14,998 | 🟢 ▲ +50.0% | −38.2% | 34 |
| 9 | supertrend_10_2 | 🟢 ▲ 14,286 | 🟢 ▲ +42.9% | −48.7% | 64 |
| 10 | donchian_55_20 | 🟢 ▲ 14,159 | 🟢 ▲ +41.6% | −42.2% | 24 |
| — | *buy & hold — #24 of 37 (benchmark)* | *🟢 ▲ 11,017* | *🟢 ▲ +10.2%* | *−65.3%* | *1* |

\* 2 trades only in this window — low-evidence win (see §1 footnote, §5).

### 1y span — top 10 (bear market; B&H −46.5%)

| # | Strategy | Final AUD | Return | Max DD | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | supertrend_10_2 | 🟢 ▲ 10,873 | 🟢 ▲ +8.7% | −12.8% | 18 |
| 2 | supertrend_20_3 | 🟢 ▲ 10,281 | 🟢 ▲ +2.8% | −17.5% | 10 |
| 3 | sma100_filter | 🟢 ▲ 10,238 | 🟢 ▲ +2.4% | −13.1% | 6 |
| 4 | asymmetric_trend_exit *(custom — OOS REJECT, §11)* | 🔴 ▼ 9,997 | 🔴 ▼ −0.0% | −13.1% | 6 |
| 5 | donchian_55_20 | 🔴 ▼ 9,857 | 🔴 ▼ −1.4% | −13.8% | 8 |
| 6 | regime_gated_donchian *(custom — OOS REJECT, §11)* | 🔴 ▼ 9,857 | 🔴 ▼ −1.4% | −13.8% | 8 |
| 7 | donchian_20_10 | 🔴 ▼ 9,769 | 🔴 ▼ −2.3% | −17.9% | 14 |
| 8 | donchian_100_50 | 🔴 ▼ 9,740 | 🔴 ▼ −2.6% | −13.1% | 2 |
| 9 | sma200_filter | 🔴 ▼ 9,727 | 🔴 ▼ −2.7% | −19.4% | 2 |
| 10 | trailing_stop_10 | 🔴 ▼ 9,626 | 🔴 ▼ −3.7% | −11.0% | 2 |
| — | *buy & hold — #33 of 37 (benchmark)* | *🔴 ▼ 5,345* | *🔴 ▼ −46.5%* | *−55.0%* | *1* |

**Ranking pool (all §2 tables):** all 37 entries per span — the 31 signal
strategies **plus the 5 invented strategies (tagged *(custom)*, verdicts
in §11) plus buy & hold**, ranked together by final AUD (owner
instruction 2026-12-20; the customs entered the pool when campaign #4
auto-discovered `custom/`, 2026-12-20 22:01 AEDT). Buy & hold makes the
10y top 10 at #7; in the 5y/3y/1y tables it sits outside the top 10
(#19/#24/#33) and is shown as a reference row. Recomputed from `results/campaign.json`. The 180
stop-overlay configs per span (`base__fixed/trail`) are a separate
experiment, ranked in §4: most reproduce their base strategy exactly
(non-binding stops), and binding stops usually cut returns
(`supertrend_20_3__trail25` 10y: 1,213,922 vs 1,303,013 base). The best signal-strategy
overlay is `tsmom_252__fixed10` (5y: 25,044 AUD, +6.6% over the
signal-strategy 5y leader); the best overlay overall is
`asymmetric_trend_exit__trail15` (5y: 28,545; 3y: 20,920 — topping both
tables), an OOS-REJECTED custom, a leaderboard fact, not evidence. (Overlay figures verified against campaign #4; spot-check:
`tsmom_252__fixed10` 5y reproduces at 25,044 AUD in campaign #4.)

## 3. DCA allocation rules ("how often / how much to buy")

Final AUD per rule (budget fully deployed unless noted), by span:

| Rule | 10y | 5y | 3y | 1y |
| --- | ---: | ---: | ---: | ---: |
| lump_sum | **647,259** | 10,821 | **11,017** | 5,345 |
| value_avg | 240,089 | **15,372** | 6,938 | **7,184** |
| monthly_fixed | 59,561 | 11,291 | 6,514 | 7,132 |
| weekly_fixed | 56,250 | 11,200 | 6,418 | 7,053 |
| fixed_daily | 56,045 | 11,207 | 6,430 | 7,019 |
| dip_drawdown | 53,544 | 12,654 | 6,655 | 7,111 |
| dip_sma200 | 51,349 | 11,836 | 6,593 | 7,115 |
| trend_filter | 31,148 | 9,454 | 6,048 | 6,295 |

Findings:
- **Bull regimes favour early deployment** (10y: lump sum crushes every DCA
  variant — 647,259 vs 56,045–59,561 for scheduled buys; time in market is the
  whole game when the asset compounds 10-yearly).
- **Bear/range regimes favour buying weakness** (5y: `value_avg` 15,372 vs
  lump sum 10,821; 1y: every DCA variant beat lump sum by 9.5–18.4pp — the
  trend-filter rule only 9.5pp — because lump sum bought the falling knife
  on day 1).
- **`trend_filter` is the worst DCA rule in every span** — skipping buys
  below SMA200 systematically missed the recovery bounces. The bot's DCA
  trend filter should be treated as disproven for return, kept only if the
  goal is volatility reduction (in the 10y span it shaves max DD 3–4pp vs the scheduled rules; in 5y/3y/1y it beats only lump sum on drawdown).
- Frequency (daily/weekly/monthly) barely matters within the fixed family
  (1y finals within 1.6%, 10y within 6.3%) — **the allocation rule matters, the cadence does
  not.** The bot's hourly/`interval_seconds` knob is cosmetic for returns.

## 4. Stop-loss overlays ("the agent's own risk limits")

6 stops (fixed 10/15/20% from entry; trailing 15/20/25% from peak) applied
to every signal family (30 families × 6 stops = 180 variants). Daily-close model, re-entry allowed on signal.

- **10y: stops mostly hurt or do nothing.** Only 14/180 variants beat their
  base on final AUD; 12/180 improved max DD. `supertrend_20_3` + fixed
  15/20% is *identical* to no-stop (the ATR filter already exits before
  those levels trip); its fixed 10% still costs 14.7% (1,110,997 vs
  1,303,013). Fixed stops on `sma100_filter` never trip (all three identical
  to base, 1,060,145); its trailing variants range from +3.4% (25%) to
  −41.9% (15%). Tight stops in a structural bull market = fee bleed +
  shaken-out winners.
- **5y: stops help momentum.** 38/180 beat base; best signal overlay: `tsmom_252__fixed10`
  (25,044 vs 23,324 base, max DD −49.1% vs −52.8%) and
  `donchian_100_50__fixed10` (23,932, max DD −29.9% vs −31.2%).
- **3y/1y: mixed, mostly neutral.** 46–48/180 beat base; in the bear year
  many stop variants are *identical* to base because the underlying signal
  was already flat.
- **Verdict:** a 10% fixed stop is cheap insurance on *momentum* strategies
  (tsmom, donchian) in range-bound regimes; it is redundant-to-harmful on
  ATR-based trend filters that already manage exits. Only one stop turned a losing family positive
  (1y `sma200_filter__trail15`: −2.7% → +1.2%).

## 5. Out-of-sample selection guard (`campaign.py --validate`)

Protocol: split each span 70/30; within each family pick the variant with
the best in-sample return; score that pick on the untouched 30% tail.

| Span | Family picks beating canonical OOS |
| --- | ---: |
| 10y | 6 / 12 |
| 5y | 4 / 12 |
| 3y | 4 / 12 |
| 1y | 3 / 12 |

**Read:** grid-searching parameters inside a family does *not* reliably
generalise — at most half of in-sample family winners survived
out-of-sample in any span, and in bear-market spans (5y/3y/1y) the in-sample
winner usually *lost* to the canonical setting on the tail. The 10y span is
the exception (6/12) — a strong bull regime flatters everything. This is the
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
  32 DCA configs + 226 sweep configs (§10) ≈ 540 scored configurations. The §5 guard quantifies how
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
   leaders (−48.6%). The §10 sweep reinforces `sma100_filter`: it is the
   best OOS survivor on the strict 10y tail (+69.5%, max DD −38.3%).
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

- [x] Exhaustive parameter sweep (226 configs × 12 families, §10) — done
      2026-12-20; OOS survivors feed the walk-forward item below.
- [ ] Refresh data when a new fetch lands; re-run campaign; diff rankings.
- [ ] Walk-forward the top 3 of the **pre-specified candidate pool** (fixed
      in the ledger before the FINAL run — `search_space.json` →
      `phases.final_identification.candidate_pool_prespecification`:
      `sma100_filter`, `macd_17_21_12`, `st_20_4.0`, with `momentum_trend_hybrid`
      4th by 0.2 tail RA and a recorded swap option; `donchian_100_50` and
      `drawdown_scaled_sizing` ineligible under the strict-tail RA rule)
      with the `../strategies-experiment/walkforward.py` protocol (train
      365d → trade next 90d) across the full 10y — the strictest available
      test before any default-strategy change.
- [x] Invent custom strategies (hypothesis-first, `custom/` protocol) —
      done 2026-12-20: 5/5 evaluated with OOS verdicts (§11):
      `regime_gated_donchian` (REJECT), `momentum_trend_hybrid` (KEEP),
      `drawdown_scaled_sizing` (KEEP), `calendar_seasonality` (REJECT —
      null, 0/4 OOS), `asymmetric_trend_exit` (REJECT, 2/4 OOS). The
      ledger queue (`results/search_space.json` → `program.custom_queue`)
      is exhausted; the ≥5-invented-strategies criterion is met.
- [ ] Fee-tier sensitivity sweep (0.1% / 0.25% / 0.5%) for the top 5 —
      does the ranking survive at a realistic tier?
- [ ] Test `trailing_stop_30`'s 3y win against a re-entrant variant (its 2
      trades make it statistically meaningless as-is).

## 10. Systematic parameter sweep (226 configs — added after campaign #3)

Tool: `sweep.py` (commit `695cf32`). Pre-specified grids for 12 families —
226 configs, each evaluated over all four spans; the grids were fixed before
any sweep result existed. Resumable ledger: `results/search_space.json`
(program phases + custom-strategy queue); raw outputs: `results/sweep/`.
Selecting the best of 226 is still a multiple-comparisons problem (§5, §7) —
the honest numbers are the `--validate` pass, not the leaderboard.

### In-sample full-span leaders (selection-biased — hypotheses only)

| Span | Config | Final AUD | Return | Max DD | Trades | Campaign registry winner (non-custom) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 10y | `st_14_4.0` | 1,579,509 | +15,695% | −60.7% | 94 | `supertrend_20_3` 1,303,013 |
| 5y | `sma_cross_3_100` | 25,363 | +153.6% | −37.6% | 38 | `donchian_100_50` 23,486 |
| 3y | `macd_17_35_12` | 22,128 | +121.3% | −21.1% | 43 | `trailing_stop_30` 20,154 |
| 1y | `rsi_21_20` | 11,907 | +19.1% | −10.0% | 3 | `supertrend_10_2` 10,873 |

*Registry-winner column = top non-custom pool entry. The 5y pool #1
overall is `asymmetric_trend_exit` (27,191 AUD) — an OOS-REJECTED custom
(see Verdicts), a leaderboard fact, not evidence.*

The grid reaches beyond the frozen 37-entry registry (`st_14_4.0` is not
a campaign strategy). These figures span the full window **including the
validation tail** — in-sample, never quote as evidence. Note the 1y leader
is a mean-reversion config with 3 trades: the bear year rewards sitting in
cash and `rsi_21_20` happened to sit still — its family fails the OOS test
below, so this is luck, not signal.

### OOS validation (`sweep.py --validate`, run 2026-12-20T17:29:14+11:00)

Per family and span: rank configs on the 70% head only, take the winner,
score it on the untouched 30% tail against buy & hold on the same tail.

**Strict test — 10y tail (B&H +11.6%): 6/12 families beat it**

| Family winner | OOS return | OOS max DD | Verdict |
| --- | ---: | ---: | --- |
| `sma100_filter` (trend_filter) | **+69.5%** | −38.3% | beat — best survivor |
| `macd_17_21_12` (macd) | +55.8% | −27.6% | beat — best DD-adjusted |
| `st_20_4.0` (supertrend) | +51.6% | −41.1% | beat |
| `donchian_30_20` (donchian) | +24.4% | −40.4% | beat |
| `sma_cross_3_30` (sma_cross) | +20.1% | −39.4% | beat |
| `mix_90` (constant_mix) | +12.7% | −61.2% | beat — marginal (+1.1pp) |
| `vt_40_6` (vol_target) | +11.6% | −65.3% | miss — ≈ B&H, worse DD |
| `tsmom_21` (tsmom) | +0.9% | −48.6% | miss |
| `trail_5` (trailing_stop) | +0.0% | 0.0% | miss — flat all tail |
| `kama_40` (kama) | −11.1% | −52.5% | miss |
| `boll_20_3.0` (bollinger) | −12.5% | −32.2% | miss |
| `rsi_7_20` (rsi) | −35.3% | −55.0% | miss |

**Bear tails (5y/3y/1y; B&H −54.7 / −42.3 / −33.3%):** excluding
trailing_stop, 9/11, 9/11 and 11/11 families "beat" B&H — but on those
tails, beating a −33% to −55% benchmark mostly means *losing less or
sitting in cash*. That is capital preservation, not alpha; do not count it
as evidence. The trailing_stop family's bear-tail "wins" are vacuous:
verified **zero exposure days in every tail** (`oos_final_aud` exactly
10,000.0) — flat beats any drawdown by definition.

**Read:**
1. `sma100_filter` is the convergent leader of the whole program so far:
   consistency-rank #1 in the campaign (§1, avg rank 2.8) **and** the best
   strict-tail OOS survivor here (+69.5%, DD −38.3%). Two independent
   selection procedures pick it.
2. Trend-following families (trend_filter, macd, supertrend, donchian,
   slow sma_cross) dominate the strict tail; mean reversion (rsi,
   bollinger) fails it again; fast variants and tight trailing stops add
   nothing.
3. Leaderboard ≠ evidence, concretely: the 10y full-span best is
   `st_14_4.0`, but the 10y-tail validation winner is `st_20_4.0` —
   different ranking windows pick different configs, and only the latter
   carries an OOS number.
4. Method note: the sweep's full-span figures build positions once from
   the 10y start (full-history convention), while `--validate` and the
   campaign rebuild per span — trailing_stop results therefore differ
   between the two passes of `sweep.py` itself. Cross-tool comparisons
   should use validation numbers only.

---

## 11. Invented strategies (custom #1–#6; #1–#5 evaluated 2026-12-20, #6 cycle-2 2026-12-21)

Six strategies invented under the `custom/` protocol (hypothesis-first,
frozen model, causal position series, full numbers in
`results/custom/*.json` and — for #6 — `results/cycle2/`). Every run
covers all four spans (10y / 5y / 3y / 1y). Verdict rule pre-specified
per strategy: **KEEP** only if it beats its named baseline on the
untouched OOS tail, risk-adjusted, in **all four spans**; otherwise
REJECT. Baselines are the closest existing family members — not
strawmen.

### Best invented strategy per span (same format as §1)

| Span | Window | Winner | Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-20 → 2026-12-20 | `asymmetric_trend_exit` † | 710,742 | +7,007% | −64.6% | 647,259 | +6,373% | −82.3% |
| 5y | 2021-12-20 → 2026-12-20 | `asymmetric_trend_exit` † | 27,191 | +172% | −28.4% | 10,821 | +8.2% | −66.0% |
| 3y | 2023-12-20 → 2026-12-20 | `asymmetric_trend_exit` † | 19,927 | +99% | −28.4% | 11,017 | +10.2% | −65.3% |
| 1y | 2025-12-20 → 2026-12-20 | `asymmetric_trend_exit` † | 9,997 | −0% | −13.1% | 5,345 | **−46.5%** | −55.0% |

† **Rejected** by the pre-specified OOS verdict rule (Verdicts below) —
the best raw invented performer per span did not clear the bar. The two
KEEP strategies (`momentum_trend_hybrid`, `drawdown_scaled_sizing`) beat
their baselines OOS in all four spans but trail the campaign winners in
absolute terms (§1). No invented strategy has beaten the non-custom §1
winners on any span — except `asymmetric_trend_exit` in 5y (27,191 vs
`donchian_100_50` 23,486), which is OOS-REJECTED and therefore a
leaderboard fact, not evidence.

### Verdicts

| # | Strategy | Hypothesis | Baseline | OOS wins | Verdict |
|---|----------|------------|----------|---------:|---------|
| 1 | `regime_gated_donchian` | ATR-percentile regime gate improves Donchian breakouts in chop | `donchian_55_20` | 1/4 | **REJECT** |
| 2 | `momentum_trend_hybrid` | 252d momentum + 100d SMA trend filter | `tsmom_252` | 4/4 | **KEEP** |
| 3 | `drawdown_scaled_sizing` | Scale exposure down as drawdown deepens | `vol_target_20` | 4/4 | **KEEP** |
| 4 | `calendar_seasonality` | Calendar tilt on time-series momentum | `tsmom_252` | 0/4 | **REJECT** (null) |
| 5 | `asymmetric_trend_exit` | Fast 20d-high entry + slow SMA100 exit (hysteresis) | `donchian_55_20` | 2/4 | **REJECT** |
| 6 | `combo_filter_x_ddscaling` | sma100 entry gate × DD-scaled vol-target sizing (cycle-2 item 5) | `sma100_filter` | 2/4 | **REJECT** |

### Full-span performance (10,000 AUD start, frozen model)

| Strategy | 10y | 5y | 3y | 1y | 10y max DD |
|----------|----:|---:|---:|---:|-----------:|
| `asymmetric_trend_exit` | 710,742 (+7,007%) | 27,191 (+172%) | 19,927 (+99%) | 9,997 (−0%) | −64.6% |
| `regime_gated_donchian` | 306,649 (+2,966%) | 14,494 (+45%) | 15,411 (+54%) | 9,857 (−1%) | −55.1% |
| `drawdown_scaled_sizing` | 230,563 (+2,206%) | 10,821 (+8%) | 11,795 (+18%) | 6,975 (−30%) | **−55.1%** |
| `calendar_seasonality` | 167,359 (+1,574%) | 21,967 (+120%) | 13,019 (+30%) | 7,673 (−23%) | −66.8% |
| `momentum_trend_hybrid` | 124,771 (+1,148%) | 20,917 (+109%) | 14,998 (+50%) | 9,056 (−9%) | −65.7% |
| *buy & hold (reference)* | *647,259 (+6,373%)* | *10,821 (+8%)* | *11,017 (+10%)* | *5,345 (−46%)* | *−82.3%* |

*Note: `drawdown_scaled_sizing` is quoted from its own custom run (fetched
2026-12-20T01:53Z); the campaign #4 registry (11:00Z fetch, same declared
range) lists 229,604 / 10,776 / 11,746 / 6,946 — registry values govern
elsewhere in this report.*

### OOS tail returns (untouched 30% of each span)

| Strategy | 10y | 5y | 3y | 1y | Beats baseline OOS (risk-adj.) |
|----------|----:|---:|---:|---:|:------------------------------ |
| `asymmetric_trend_exit` | +99.3% | −1.6% | −0.03% | −0.8% | 2/4 |
| `regime_gated_donchian` | +54.1% | −22.1% | +8.3% | −0.2% | 1/4 |
| `momentum_trend_hybrid` | +50.0% | −19.1% | −9.4% | −9.4% | **4/4** |
| `drawdown_scaled_sizing` | +17.9% | −40.6% | −26.8% | −18.5% | **4/4** |
| `calendar_seasonality` | +30.2% | −45.8% | −21.9% | −21.9% | 0/4 |

### What the verdicts show

1. **Leaderboard ≠ evidence, again:** `regime_gated_donchian` posted the
   highest 10y absolute return of any custom strategy (306,649 AUD) —
   and was rejected. Its edge was in-sample (the ATR-percentile gate
   blocked 197 of 346 10y breakouts) and did not survive the OOS tail in
   3 of 4 spans. This is the clearest illustration in the lab of why the
   OOS gate exists.
2. **Two KEEPs:** `momentum_trend_hybrid` and `drawdown_scaled_sizing`
   beat their baselines on the OOS tail, risk-adjusted, in all four
   spans — the first invented strategies to clear the pre-specified bar.
3. **Best risk improvement:** `drawdown_scaled_sizing` cut the 10y max
   drawdown from −75.0% (its `vol_target_20` baseline) to **−55.1%**
   while roughly doubling baseline-era returns — the standout risk
   finding of the invention phase so far.
4. **`calendar_seasonality` is null:** no OOS advantage in any span
   (0/4) — rejected exactly as pre-specified.
5. **Custom #5 `asymmetric_trend_exit` is the sharpest near-miss:** it
   posted the widest 10y-tail win of any custom strategy (+99.3% vs
   baseline +41.6%, RA 85.05 vs 20.49, 52.1% exposure — non-vacuous) and
   the best raw 10y figure of the whole invention phase (710,742 AUD) —
   and was still **rejected**: the slow SMA100 exit that preserves trends
   also holds through the 2026 grind lower, losing both the 3y and 1y
   tails (maxDD −13.1% vs baseline −7.8%/−6.5%). 2/4 < the pre-specified
   3/4 bar. The mechanism works in sustained trends, fails in recent chop.
6. The two KEEPs feed the **final identification phase**: they join the
   sweep survivors (`sma100_filter`, `macd_17_21_12`, `st_20_4.0`) for
   the walk-forward protocol before any "most performant" claim. The
   invented-strategies queue is now exhausted (5/5 with OOS verdicts).

### Custom #6 — `combo_filter_x_ddscaling` (cycle-2 item 5, evaluated 2026-12-21): **REJECT**

Hypothesis (pre-specified in the ledger and the module docstring before
any run): the two cycle-1 KEEPs act on different knobs — `sma100_filter`
decides WHETHER to be exposed, `drawdown_scaled_sizing` decides HOW MUCH
— so combining them (trend gate × DD-scaled vol-target size) should
preserve the strict-tail RA while cutting maxDD. Falsifier
(pre-specified): **REJECT** if strict-tail RA < 40.3 (= 0.8 × 50.4) or
the 10y full-span maxDD does not improve vs `sma100_filter` alone (the
DD-span interpretation was fixed before the run, in the module
docstring). Full-span table (refreshed data, 3,653 bars; buy & hold
reference = campaign #4):

| Span | Window | Strategy | Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-20 → 2026-12-20 | `combo_filter_x_ddscaling` | 354,140 | +3,441% | −37.1% | 647,259 | +6,373% | −82.3% |
| 5y | 2021-12-20 → 2026-12-20 | `combo_filter_x_ddscaling` | 16,814 | +68.1% | −37.0% | 10,821 | +8.2% | −66.0% |
| 3y | 2023-12-20 → 2026-12-20 | `combo_filter_x_ddscaling` | 14,831 | +48.3% | −37.0% | 11,017 | +10.2% | −65.3% |
| 1y | 2025-12-20 → 2026-12-20 | `combo_filter_x_ddscaling` | 10,024 | +0.2% | −8.5% | 5,345 | −46.5% | −55.0% |

OOS tails (untouched 30% of each span) vs the `sma100_filter` baseline:

| Span | Combo tail return | Combo tail RA | Baseline tail RA | Win | Combo tail exposure |
| --- | ---: | ---: | ---: | :---: | ---: |
| 10y (strict, split 2023-12-21) | +48.7% | 30.15 | 51.00 | no | 46.1% |
| 5y | −10.3% | −23.62 | −23.48 | no (marginal loss) | 29.0% |
| 3y | +0.2% | −4.03 | −4.19 | yes (marginal, +0.16) | 21.5% |
| 1y | −0.8% | −5.04 | −6.94 | yes (marginal, +1.90) | 37.1% |

**Verdict: REJECT.** The falsifier's RA clause fails (30.15 < 40.3; also
below the 40.8 recomputed-baseline floor); the maxDD clause passes
(−37.1% vs −66.1% on the 10y full span — a real, large improvement) but
the rule is a conjunction, so the hypothesis is falsified as written:
the combo did **not** preserve the strict-tail RA. The OOS 3/4 rule also
fails (2/4, and both wins are marginal bear-tail RA deltas — capital
preservation, not alpha), so no cycle-2 walk-forward comparison follows.
Honest reading: the sizing leg delivered exactly its design goal (shallower
DDs on every span) but gave up upside everywhere — 10y +3,441% vs baseline
+10,501% — with 1,985 trades vs 116 (continuous sizing re-trades
constantly; the fee model punishes that). `sma100_filter` alone remains
the stronger strategy on the program's strict alpha test. The custom file
stays registered in `custom/` (auto-discovered by any future full
campaign; no campaign re-run this tick).

---

## 12. FINAL identification — walk-forward winner (2026-12-20)

**Nominated winner: `sma100_filter`** — long when close > 100-day SMA, else
cash. Named under the mission's FINAL criterion: *cross-span consistency +
OOS survival; in-sample wins are not evidence.* One judgment call was
required and is flagged explicitly below (§12.4); nothing here is hidden.

**The selection funnel** (numbers from §5/§11/§12 and
`results/walkforward_final.json`):

```mermaid
flowchart TD
    P["37-entry pool: 31 signal strategies + 5 invented + buy and hold"] --> C["Campaign 4: four spans (10y / 5y / 3y / 1y), frozen model, 3,653 daily bars"]
    C --> G{"Strict-tail OOS guard: untouched 30% of each span"}
    G -->|"at most half of in-sample family winners survive (section 5)"| X["In-sample leaders: hypotheses, not evidence"]
    G --> S["Pre-specified top 3 by strict-tail RA: sma100_filter 50.4 / macd_17_21_12 42.0 / st_20_4.0 31.1"]
    S --> W["Walk-forward: 36 quarterly windows, 2017-12-20 to 2026-11-02, fresh 10k per window"]
    W --> F["Winner: sma100_filter - consistency #2 of 37, OOS-surviving, WF-validated"]
    K["Invented strategies 1-6"] --> KV["2 KEEP, 4 REJECT (sections 11 and 14.4)"]
    R["Cycle 2 robustness battery"] --> RV["ROBUST + COST-ROBUST; PROTOCOL-SENSITIVE flagged (section 14)"]
```

**Run:** `research/strategy-lab/walkforward_final.py`, executed
2026-12-20 19:33 AEDT. Frozen protocol: train 365d → trade next 90d,
quarterly rebalance, fresh 10k per window spliced into one portfolio,
0.5%/side fee, close fills, long-only. Frozen data (3,652 bars,
2016-12-20 .. 2026-12-20, fetched 2026-12-20 12:53 AEDT). WF span
2017-12-20 .. 2026-11-02 = **36 quarterly windows**. Pool = the
pre-specified top 3 (ledger `candidate_pool_prespecification`, committed
2026-12-20 19:23 AEDT, *before* this run): `sma100_filter`, `macd_17_21_12`,
`st_20_4.0`. The discretionary swap the pre-spec offered (st_20_4.0 →
momentum_trend_hybrid, available "if the FINAL phase prefers custom-KEEP
representation") was **not** exercised — the pool was kept as the mechanical
top 3 by strict-tail RA with no discretionary adjustment. Pre-spec
strict-tail numbers reproduced exactly
(tail RAs 50.4 / 42.0 / 31.1; B&H tail +11.6%) — harness fidelity confirmed.
Results: `results/walkforward_final.json`.

### 12.1 The winner across all four spans

`sma100_filter` per-span (campaign #4, frozen model) vs buy & hold — §1
parallel format:

| Span | Window | `sma100_filter` Final AUD | Return | Max DD | Buy & hold | B&H return | B&H max DD |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y | 2016-12-20 → 2026-12-20 | 1,060,145 | +10,501% | −66.1% | 647,259 | +6,373% | −82.3% |
| 5y | 2021-12-20 → 2026-12-20 | 22,038 | +120.4% | −38.3% | 10,821 | +8.2% | −66.0% |
| 3y | 2023-12-20 → 2026-12-20 | 16,955 | +69.6% | −38.3% | 11,017 | +10.2% | −65.3% |
| 1y | 2025-12-20 → 2026-12-20 | 10,238 | +2.4% | −13.1% | 5,345 | **−46.5%** | −55.0% |

Beats buy & hold on final AUD in **all four spans**. The 1y "win" (+2.4% vs
−46.5%) is capital preservation in a bear span, not alpha. Campaign
consistency rank **#2 of 37** (mean rank 3.25; per-span ranks 2/4/4/3 — §1 consistency table; #1 is the OOS-REJECTED `asymmetric_trend_exit`).

### 12.2 Walk-forward selection test (36 windows)

| Run | Final AUD | Return | Max DD | Notes |
| --- | ---: | ---: | ---: | --- |
| WF risk-adjusted meta | 162,576 | +1,526% | −50.6% | 8 switches; picks sma100×10, st×18, macd×8 |
| Static best (`st_20_4.0` held) | 153,501 | +1,435% | −55.1% | no selection skill |
| WF naive meta | 135,381 | +1,254% | −52.3% | picks by training return |
| Oracle (hindsight bound) | 2,332,917 | +23,229% | −43.9% | not achievable live |
| Buy & hold | 50,289 | +403% | −79.8% | |
| Cash | 10,000 | 0% | 0% | |

The risk-adjusted selector beats buy & hold by ~1,123pp over 9 years and
beats the static-best baseline by ~9,075 AUD — real but modest selection
value; the oracle bound (+23,229%) shows selection skill is the bottleneck,
not the candidate pool.

### 12.3 Three-candidate evidence

| Candidate | Strict 10y-tail RA | Sweep mean rank (of 226) | WF riskadj picks | WF static return | Cross-span character |
| --- | ---: | ---: | ---: | ---: | --- |
| `sma100_filter` | **50.4** | **15.5** | 10/36 | +838% | top-30 every span; campaign rank #2 of 37 |
| `macd_17_21_12` | 42.0 | 70.5 | 8/36 | +593% | dominated (5y sweep rank 156) |
| `st_20_4.0` | 31.1 | 28.5 | **18/36** | **+1,435%** | 10y sweep rank 2 but **5y rank 58** |

Strict 10y tail = 2023-12-20 .. 2026-12-20 — identical to the 3y span, the
program's strictest test (B&H made only +11.6% there). In the most recent
crash window (2025-11-08 .. 2026-02-05, B&H −42.8%): `sma100_filter` **0.00%**
(flat — the filter exited), `macd_17_21_12` −6.6%, `st_20_4.0` −7.1%.

### 12.4 The divergence — stated plainly (judgment call)

The walk-forward produced a genuine criteria divergence:

- **Selection-frequency lens → `st_20_4.0`.** The rolling quarterly
  risk-adjusted selector picked it most often (18/36) and it is the best
  static WF-span performer (+1,435%). The mechanical WF-CLEAR gate
  pre-specified in the harness docstring (unique most-selected under
  riskadj) therefore favours `st_20_4.0`.
- **Primary-criteria lens → `sma100_filter`.** The mission's FINAL criterion
  is cross-span consistency + OOS survival. `sma100_filter` wins **both**
  decisively: most consistent (top-3 in every campaign span; best sweep mean
  rank 15.5) and best strict-tail RA (50.4 vs 31.1).

**I nominate `sma100_filter`, overriding the mechanical WF-CLEAR output.**
Reasons, on the record: (1) the WF-CLEAR signal is weak — 18/36 is exactly
50%, a bare plurality, not a robust majority; (2) it contradicts the
mission's primary criteria, which `sma100_filter` wins outright; (3)
`st_20_4.0` is the *least* cross-span consistent of the three (5y sweep rank
58/226), so its WF-span strength does not generalise — precisely the
single-span result the mission says is not a nomination. `sma100_filter`
passes walk-forward where it matters: its risk-adjusted WF portfolio returns
+1,526% vs B&H +403%, its static WF performance beats B&H, and it went flat
through the 2025-26 crash. **Documented alternative:** a reader weighting WF
selection frequency above cross-span consistency would name `st_20_4.0`;
that reading is defensible on the WF span alone but not under the mission's
stated criteria. Both outputs are in `results/walkforward_final.json`.

### 12.5 Caveats

- **Selection bias is real and measured:** 226 configs × 4 spans searched;
  the pool itself was ranked by strict-tail RA. The nomination survives the
  program's guards but is not a clean out-of-sample result.
- **The strict tail is one ~3-year window** (the 3y span). One window, however
  strict, is still one window.
- **Bear-tail beats are capital preservation, not alpha** (5y/3y/1y tails:
  B&H lost 33–55%).
- **Model limits:** no slippage/spread/latency; close fills; 0.5%/side. Live
  execution would differ.
- **Window effects:** `sma100_filter`'s WF-span static (+838%) is below
  `st_20_4.0`'s (+1,435%) partly because the WF span starts 2017-12-20 and
  misses the 2017 bull run that dominates the full-10y figure (+10,501%).
- **`bot/live.py` stays a stub.** This is research, not financial advice;
  nothing here is a recommendation to trade. The bot's default-strategy
  question remains the user's call (see §9 recommendations).

---

## 13. After-tax results — Australian CGT at the top bracket (added 2026-12-21)

**Why this section exists.** The tables above are pre-tax. Australia taxes
realised capital gains every financial year, and tax paid mid-way stops
compounding — which flatters high-turnover strategies. The owner's direction
(2026-12-21): assume the **top tax bracket** and **no CGT discount**.

### 13.1 The tax model (every assumption stated, so it can be checked)

- **Rate: 47% flat** — 45% top marginal rate + 2% Medicare levy.
- **No CGT discount**, per owner direction. *Disclosure:* the 50% discount
  for assets held more than 12 months remains law until 1 July 2027; the
  Treasury Laws Amendment (Tax Reform No. 1) Act 2026 then replaces it with
  cost-base indexation plus a 30% minimum tax, with a deemed sale on
  30 June 2027 (first return affected: 2027–28; no crypto carve-out).
  Applying 0% across 2016–2026 is therefore conservative — it overstates
  tax on any position held over 12 months.
- **Taxable event: each sale.** Buys are not taxable; unrealised gains are
  not taxed until the position is sold (or the deemed exit below).
- **Cost base: FIFO** (the ATO's default treatment). Buy fees join the cost
  base; sell fees reduce proceeds.
- **Australian financial years** (1 July – 30 June) are the tax buckets.
  Capital losses net against gains and **carry forward indefinitely** —
  they cannot offset salary.
- **Tax is actually paid out of cash** at each financial year-end; if cash
  is short, BTC is sold to raise it, and that sale's own gain is taxed in
  the same year (solved to a fixed point). At window end the remaining
  position is **deemed sold** at the final close, so strategies ending in
  BTC compare fairly with strategies ending in cash.
- **No Bitcoin network fees:** trades happen on an exchange (the Independent
  Reserve model used throughout this lab), where on-chain fees do not apply.
  A network fee only arises on withdrawal — 0.0001 BTC (~7 AUD at the
  2026-12-20 feed price) — which this lab never does.
- Record-keeping aid, **not tax advice**.

### 13.2 The 10-year leaderboard flips

| # | Strategy | Final, pre-tax (AUD) | Final, after tax (AUD) | Tax paid (AUD) | Trades |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | **buy_hold** (benchmark) | 647,259 | 349,268 | 297,991 | 1 |
| 2 | supertrend_20_3 | 1,303,013 | 220,829 | 209,144 | 104 |
| 3 | sma100_filter | 1,060,145 | 218,298 | 185,408 | 116 |
| 4 | donchian_100_50 | 860,179 | 176,419 | 180,083 | 26 |
| 5 | vol_target_20_6pct | 540,570 | 173,246 | 143,544 | 172 |
| 6 | asymmetric_trend_exit | 710,742 | 151,193 | 125,209 | 74 |
| 7 | sma_cross_10_30 | 707,796 | 142,306 | 157,230 | 128 |
| 8 | donchian_55_20 | 689,207 | 136,779 | 146,945 | 66 |
| 9 | vol_target_20 | 398,749 | 107,270 | 85,823 | 782 |
| 10 | tsmom_126 | 351,992 | 97,478 | 113,061 | 114 |

- **Buy & hold: #7 pre-tax → #1 after tax** (647,259 →
  349,268 AUD). It trades once, so it pays tax once, at the
  deemed exit — nothing is withdrawn along the way, so the full 10 years
  compound.
- **supertrend_20_3: #1 pre-tax → #2 after tax** (1,303,013 →
  220,829). Its 104 trades meant tax in 8 of 10 financial
  years; every withdrawal shrinks the base that compounds.
- **The gap flips sign:** pre-tax the best trader beat buy & hold 2.01×;
  after tax, buy & hold beats the best trader 1.58×.
- **Turnover is the tax-efficiency variable.** donchian_100_50 (26 trades)
  keeps 176,419 of its
  860,179 pre-tax value; vol_target_20 (782 trades) keeps
  107,270 of 398,749. More round
  trips = more taxable events = more capital handed to the ATO before it can
  compound.

### 13.3 Shorter windows — trading still wins after tax

In the 5y/3y/1y windows buy & hold's own raw return is weak (+8.2% /
+11.6% / −45.9%), so even after tax the trend strategies lead.

| Span | After-tax winner | Winner, after tax (AUD) | Buy & hold, after tax (AUD) | Buy & hold rank (pre-tax → after tax) |
| --- | --- | ---: | ---: | --- |
| 5y | asymmetric_trend_exit | 18,053 | 10,461 | #19 → #15 |
| 3y | trailing_stop_30 | 15,382 | 10,565 | #24 → #16 |
| 1y | supertrend_10_2 | 10,463 | 5,345 | #33 → #33 |

In the 1-year bear span most of the pool realises losses, so tax is zero
for most entries (losses carry forward) and the after-tax ranking collapses
onto the pre-tax one.

### 13.4 Tax-efficiency levers (what the agent can act on)

1. **Deferral is worth more than rate shopping.** Every financial year with
   a taxable sale is a year the ATO takes 47 cents of each dollar before it
   can compound. Fewer realisations = more compounding.
2. **Loss harvesting works:** realised losses offset future gains
   indefinitely — in the 1-year bear span that made tax exactly zero for
   most of the pool.
3. **Buy & hold is structurally the most tax-efficient strategy in the
   study:** one taxable event, taxed once.
4. **Forward-looking flag:** from 1 July 2027 the indexation + 30% minimum
   tax regime applies, with a deemed sale on 30 June 2027 — that changes
   the calculus for long-held positions and is not modelled here (the
   dataset ends 2026-12-20).

### 13.5 Verification

- The overlay was proved **equivalent to the canonical engine at 0% tax**:
  runs across all four spans reproduce `results/campaign.json` to the cent.
- Buy & hold 10y was **hand-computed**: 647,259 − 0.47 × (647,259 × 0.995
  − 10,000) = 349,268.33 AUD — matches the engine to the cent.
- An **audit found and fixed a double-counting bug** before these numbers
  were published: the "fully realised" figure subtracted the in-window tax
  a second time (it had already left cash at each settlement). Fixed in
  `tax_engine.py` (2026-12-21); all 148 runs recomputed; the largest unpaid
  liability across the pool is 0.03 AUD.
- Files: `tax_engine.py` (overlay) · `tax_campaign.py` (runner — never
  touches `campaign.json`) · `results/campaign_tax.json` (all 148 taxed
  runs, machine-readable).

---

## 14. Cycle 2 — winner robustness checks (started 2026-12-21)

Cycle 2 (seeded 2026-12-20 21:40 AEDT on the user's "resume research"
instruction) stress-tests the FINAL winner `sma100_filter` against
pre-specified falsifiers recorded in `results/search_space.json` →
`cycle2` — every grid and rule was fixed before any run. Cycle-1 results
remain canonical on the cycle-1 frozen dataset (snapshot preserved);
cycle-2 items run on the refreshed dataset (fetched 2026-12-20 22:00
AEDT, 3,653 bars) and say so per item.

Item status: 4/5 done — item 1 (data refresh + campaign diff, see the
2026-12-21 01:25 log entry), item 2 (parameter sensitivity, §14.1),
item 3 (cost sensitivity, §14.2) and item 4 (WF-protocol robustness,
§14.3); item 5 queued (combo hypothesis).

### 14.1 Item 2 — winner parameter sensitivity: verdict **ROBUST**

**Pre-specified grid** (fixed before any run): SMA filter windows
{70, 85, 100, 115, 130}; baseline = 100 (the FINAL winner). Frozen
protocol: 0.5%/side fee, close fills, long-only, 10,000 AUD start.
Runner: `cycle2_param_sensitivity.py`; results:
`results/cycle2/winner_param_sensitivity.json`.

Table format is parallel to §1 (per-span Final AUD / Return / Max DD);
the last column is the strict 10y-tail OOS RA — the program's only strict
alpha test (70/30 split at 2023-12-21, untouched 1,096-bar tail).

| Window | 10y Final AUD | 10y Ret | 10y Max DD | 5y Final AUD | 5y Ret | 5y Max DD | 3y Final AUD | 3y Ret | 3y Max DD | 1y Final AUD | 1y Ret | 1y Max DD | Strict-tail RA |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 70 | 521,272 | +5,112.7% | −65.6% | 16,594 | +65.9% | −48.3% | 16,387 | +63.9% | −41.2% | 10,186 | +1.9% | −16.3% | 43.80 |
| 85 | 607,305 | +5,973.1% | −62.3% | 22,716 | +127.2% | −37.5% | 16,721 | +67.2% | −37.5% | 9,853 | −1.5% | −19.1% | 49.04 |
| **100 (base)** | **1,060,145** | **+10,501.5%** | **−66.1%** | **22,038** | **+120.4%** | **−38.3%** | **16,955** | **+69.5%** | **−38.3%** | **10,238** | **+2.4%** | **−13.1%** | **51.00** |
| 115 | 1,177,217 | +11,672.2% | −68.0% | 23,417 | +134.2% | −34.6% | 17,312 | +73.1% | −34.6% | 8,866 | −11.3% | −17.6% | 56.39 |
| 130 | 1,164,966 | +11,549.7% | −68.9% | 22,815 | +128.2% | −39.1% | 14,521 | +45.2% | −39.1% | 8,985 | −10.2% | −16.2% | 26.15 |
| Buy & hold (ref) | 647,259 | +6,372.6% | −82.3% | 10,821 | +8.2% | −66.0% | 11,017 | +10.2% | −65.3% | 5,345 | −46.6% | −55.0% | −22.13 |

**Pre-specified robustness rule:** SMA100 is robust iff (a) the mean
strict-tail RA of the four neighbours ≥ 0.5 × baseline RA and (b) no
neighbour has a strictly negative strict-tail RA.

- Baseline strict-tail RA recomputed on refreshed data: **51.00**
  (cycle-1 value 50.4; one-bar drift, as expected).
- Neighbour strict-tail RAs: 70 → 43.80 · 85 → 49.04 · 115 → 56.39 ·
  130 → 26.15. Mean **43.84** ≥ 25.2 (= 0.5 × 50.4; also ≥ 25.5 vs the
  recomputed baseline) — rule (a) **passes**.
- All neighbours non-negative — rule (b) **passes**.
- **Verdict: ROBUST.** The close>SMA filter mechanism is not knife-edge
  dependent on the exact window 100: every neighbour from 70 to 130 keeps
  a positive strict-tail RA (26–56) versus B&H's −22.1 on the same tail.

**Consistency check:** window-100 reproduces `campaign.json`'s
`sma100_filter` to the cent on all four spans (1,060,144.59 / 22,038.35 /
16,954.86 / 10,237.68 AUD).

**Observations (hypotheses only — not verdicts; no winner switch):**

- Window 115 posts the *highest* strict-tail RA (56.39) and the best 5y
  and 3y full-span returns, but is the worst window on the 1y bear span
  (−11.3% vs baseline +2.4%). Re-picking the window on the same tail used
  for judgment would be selection bias; the pre-specified rule tests
  neighbourhood robustness, not optimality. Recorded as a hypothesis for
  a future cycle only.
- Window 130 is the fragile edge of the grid: tail RA collapses to 26.15,
  3y return drops to +45.2%, and 1y is negative — the filter reacts too
  slowly in bear spans.
- The baseline window 100 is best-in-grid on the 1y span (+2.4%): the
  winning parameter is also the most bear-span-tolerant of the five.
- Exposure is stable across the grid (10y: 53–54%), so the verdict is not
  an exposure artefact; trade counts fall monotonically with window
  (162 → 90), fee drag with them.

### 14.2 Item 3 — winner cost sensitivity: verdict **COST-ROBUST**
**(labelled deviation study)**

**Pre-specified fees** (fixed before any run): 0.3% / 0.5% / 1.0% per
side. This is a **labelled deviation study**: the frozen model
(0.5%/side) remains canonical for every claim in this report; the fee
deviations below change nothing else. Runner:
`cycle2_cost_sensitivity.py`; results:
`results/cycle2/winner_cost_sensitivity.json`. Refreshed data (3,653
bars, fetched 2026-12-20 22:00 AEDT); all four spans at every fee level;
close fills, long-only, 10,000 AUD start.

Table format parallel to §14.1 (per-span Final AUD / Return / Max DD);
the last column is the strict 10y-tail OOS RA.

| Fee/side | 10y Final AUD | 10y Ret | 10y Max DD | 5y Final AUD | 5y Ret | 5y Max DD | 3y Final AUD | 3y Ret | 3y Max DD | 1y Final AUD | 1y Ret | 1y Max DD | Strict-tail RA |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.3% | 1,336,974 | +13,269.7% | −64.7% | 24,848 | +148.5% | −36.2% | 18,294 | +82.9% | −36.2% | 10,361 | +3.6% | −13.0% | 65.43 |
| **0.5% (frozen)** | **1,060,145** | **+10,501.5%** | **−66.1%** | **22,038** | **+120.4%** | **−38.3%** | **16,955** | **+69.5%** | **−38.3%** | **10,238** | **+2.4%** | **−13.1%** | **51.00** |
| 1.0% | 593,553 | +5,835.5% | −69.3% | 16,326 | +63.3% | −43.0% | 14,021 | +40.2% | −43.0% | 9,935 | −0.7% | −13.6% | 19.18 |
| Buy & hold 0.5% (ref) | 647,259 | +6,372.6% | −82.3% | 10,821 | +8.2% | −66.0% | 11,017 | +10.2% | −65.3% | 5,345 | −46.6% | −55.0% | −22.13 |

**Pre-specified rule:** the winner is cost-robust iff its strict-tail RA
stays positive at 1.0%/side.

- Strict-tail RA by fee: 0.3% → **65.43** · 0.5% → **51.00** · 1.0% →
  **19.18**. Positive at every fee level including the 2× stress fee —
  rule **passes**.
- Trade counts are identical at every fee (116 over 10y, 38 on the
  tail): the position series is fee-independent by construction, so fees
  act as pure drag, not a behaviour change. 10y fee drag scales roughly
  linearly: 182,077 / 255,575 / 336,077 AUD.
- The margin over buy & hold on the strict tail survives the stress: B&H
  tail RA is −21.91 / −22.13 / −22.68 at the three fees (a single entry
  fee, no trading), while the winner stays +19.2 even at 1.0%/side.
- At 1.0%/side the 1y span turns slightly negative (−0.7% vs +2.4% at
  the frozen fee) — the low-trade-count bear span is the most
  fee-sensitive; the pre-specified rule judges the strict 10y tail, which
  remains positive.
- **Consistency check:** the 0.5% row reproduces item 2's window-100
  numbers to the cent on all four spans and the tail (harness wiring
  verified before publishing).
- **Verdict: COST-ROBUST.** No winner change; the frozen 0.5%/side model
  remains canonical.

### 14.3 Item 4 — winner WF-protocol robustness: verdict **PROTOCOL-SENSITIVE** (flagged)

**Pre-specified variants** (fixed before any run): V1 monthly windows —
train 365d → trade the next 30d; V2 longer training — train 730d → trade
the next 90d. Pool: the same pre-specified FINAL pool (`sma100_filter`,
`macd_17_21_12`, `st_20_4.0`). Everything else identical to the frozen
protocol (fresh 10k per training window, 0.5%/side, close fills,
long-only; riskadj = training return − 0.5×|training max DD|; ties →
higher training return → lower training DD → alphabetical; one spliced
10k portfolio). Runner: `cycle2_wf_protocol.py`; results:
`results/cycle2/winner_wf_protocol_robustness.json`. Refreshed data
(3,653 bars, fetched 2026-12-20 22:00 AEDT).

**Pre-specified rule:** the nomination survives iff `sma100_filter`
remains the riskadj rule's **unique plurality** AND the **top strict-tail
RA** candidate under **both** variants; otherwise flag protocol-sensitive.

| Variant | Windows | WF span | riskadj meta Final AUD | Return | Max DD | B&H Final AUD | B&H ret | B&H max DD | riskadj picks (sma / macd / st) | Unique plurality? |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| V1 monthly 365→30 | 109 | 2017-12-20 → 2026-12-02 | 171,176 | +1,611.8% | −50.6% | 40,727 | +307.3% | −79.8% | 35 / 28 / **46** | no — st_20_4.0 |
| V2 long-train 730→90 | 32 | 2018-12-20 → 2026-11-07 | 182,999 | +1,730.0% | −53.9% | 188,912 | +1,789.1% | −73.8% | 13 / 6 / 13 | no — sma/st tie |
| Frozen 365→90 (cycle-1; reproduced) | 36 | 2017-12-20 → 2026-11-02 | 162,576 | +1,525.8% | −50.6% | 50,289 | +402.9% | −79.8% | 10 / 8 / **18** | no — st_20_4.0 |

Strict-tail grounding (static, protocol-independent; refreshed data,
split 2023-12-21):

| Candidate | Strict 10y-tail return | Max DD | RA | Exposure |
| --- | ---: | ---: | ---: | ---: |
| **`sma100_filter`** | **+70.1%** | −38.3% | **51.00** | 54.3% |
| `macd_17_21_12` | +53.8% | −27.6% | 39.95 | 47.8% |
| `st_20_4.0` | +52.1% | −41.1% | 31.57 | 53.1% |
| Buy & hold | +10.5% | −65.3% | −22.13 | — |

- **Unique plurality fails under both variants** (V1: st_20_4.0 46/109 vs
  sma100 35; V2: 13–13 tie, macd 6) → rule **not satisfied** →
  **verdict: PROTOCOL-SENSITIVE (flagged)**, applied as written, no
  post-hoc reinterpretation.
- **Top strict-tail RA holds:** `sma100_filter` 51.00 vs 39.95 / 31.57
  (B&H −22.13).
- **Reading, plainly:** the WF selection-frequency lens does not
  independently support the nomination under any protocol variant tested
  — this is the cycle-1 §12.4 divergence repeating (frozen protocol:
  st_20_4.0 plurality 18/36). The nomination continues to rest on the
  mission's primary criteria — cross-span consistency + OOS survival —
  which `sma100_filter` wins outright (§12.1, §12.3). **No winner
  switch** (forbidden mid-cycle; evidence flag only).
- **Why the lens keeps favouring `st_20_4.0`:** it tops the static WF
  span under both variants (+1,435% V1; +3,232% V2) — but it is the
  *least* cross-span consistent candidate (5y span +44.9% vs
  `sma100_filter` +120.4%; 5y sweep rank 58/226, §12.3). Single-span WF
  strength is exactly what the mission says is not a nomination.
- **Honest negative worth stating:** in V2 the riskadj meta (+1,730%)
  slightly *underperforms* buy & hold (+1,789%) over its span — the
  selection lens adds no value there; in V1 it adds a lot (+1,612% vs
  +307%). Selection value is protocol-dependent; the static strict-tail
  RA margin is not.
- **Wiring check:** the frozen (365, 90) protocol re-run on the refreshed
  data reproduces the cycle-1 selection counts (10/8/18) and riskadj meta
  162,575.54 AUD exactly — harness fidelity confirmed before publishing.
  The pool's four-span context in the results JSON matches campaign #4 to
  the cent (e.g. `sma100_filter` 1,060,144.59 / 22,038.35 / 16,954.86 /
  10,237.68 AUD); item 4 adds no new strategy, so the §1/§2 headline
  tables are unchanged.

### 14.4 Item 5 — combo hypothesis (`combo_filter_x_ddscaling`): verdict **REJECT**

The last cycle-2 item: combine the cycle-1 winner's entry gate with the
DD-scaled sizing leg (custom #6, hypothesis + falsifier pre-specified in
the ledger and in `custom/combo_filter_x_ddscaling.py` before any run).
Runner: `cycle2_combo_filter.py`; results:
`results/cycle2/combo_filter_x_ddscaling.json`; headline numbers: §11
custom #6. Refreshed data (3,653 bars, fetched 2026-12-20 22:00 AEDT);
frozen protocol (0.5%/side, close fills, long-only, 10k start).

**Pre-specified falsifier (quoted from the ledger):** REJECT if combo
strict-tail RA < 0.8 × 50.4 (= 40.3) or combo maxDD does not improve vs
`sma100_filter` alone. KEEP per the custom protocol (OOS RA wins ≥ 3/4
tails) would have proceeded to a cycle-2 walk-forward comparison. The
maxDD comparison span (10y full) was fixed before the run, in the module
docstring.

| Test | Combo | Threshold / baseline | Result |
| --- | ---: | --- | --- |
| Strict 10y-tail RA | 30.15 | ≥ 40.3 (literal) / ≥ 40.8 (recomputed) | **FAIL** (both floors) |
| 10y full-span maxDD | −37.1% | improve vs −66.1% (`sma100_filter`) | pass |
| OOS tail RA wins vs baseline | 2/4 (marginal bear-tail deltas) | ≥ 3/4 for KEEP | **FAIL** |

- **Verdict: REJECT**, applied as written. The DD half of the hypothesis
  was true — the combo cut the 10y full maxDD from −66.1% to −37.1% and
  shallowed every span — but the RA half failed badly: strict-tail RA
  30.15 vs the winner's 51.00, and the combo trailed `sma100_filter` on
  final AUD in all four spans (10y 354,140 vs 1,060,145; 5y 16,814 vs
  22,038; 3y 14,831 vs 16,955; 1y 10,024 vs 10,238). "Preserves the
  strict-tail RA while reducing maxDD" is falsified: the sizing leg buys
  shallower drawdowns with upside, at 1,985 trades vs 116 (continuous
  sizing re-trades constantly; fees are pure drag).
- **Wiring check:** the `sma100_filter` row reproduces item-2 window-100
  to the cent on all four spans and the strict tail — harness fidelity
  confirmed before publishing.
- **No winner impact.** The only cycle-2 challenger was rejected by its
  own pre-specified falsifier; `sma100_filter` stands unchallenged.

### 14.5 Cycle-2 conclusion — declared complete; cron paused

All five cycle-2 items are done with recorded verdicts:

| # | Item | Verdict |
| --- | --- | --- |
| 1 | Data refresh + campaign #4 + ranking diff | CONFIRMED (rankings stable; one-bar drift) |
| 2 | Winner parameter sensitivity ({70, 85, 100, 115, 130}) | ROBUST |
| 3 | Winner cost sensitivity ({0.3%, 0.5%, 1.0%}/side; labelled deviation) | COST-ROBUST |
| 4 | Winner WF-protocol robustness (monthly; train-730d) | PROTOCOL-SENSITIVE (flagged) |
| 5 | Combo hypothesis (sma100 gate × DD-scaled sizing) | REJECT |

**Winner: `sma100_filter` stands** (cycle-1 FINAL, §12; documented
alternative `st_20_4.0`, §12.4). No cycle-2 evidence displaces it: the
parameter grid and the 2× fee stress both hold, and the sole challenger
was rejected by its own falsifier. The item-4 flag stays on the record:
the walk-forward selection-frequency lens does not independently support
the nomination under any protocol variant tested — the nomination rests
on the mission's primary criteria (cross-span consistency + OOS
survival), which the winner wins outright. That is a documented caveat,
not a fragile verdict on the winner itself.

Per the ledger's completion criteria ("if winner robust: declare cycle 2
complete and pause cron"), cycle 2 is **complete** and cron job
`28754b4baed3` is paused. If research resumes (cycle 3), the open
questions on the record are: (a) why the WF selection-frequency lens
keeps favouring `st_20_4.0` despite its poor cross-span consistency;
(b) any user-directed direction. No silent winner switch occurred at any
point in cycle 2.

---

## 15. Cycle 3 — WF-lens anomaly resolved (started 2026-12-21)

Cycle 3 seeded 2026-12-21 08:10 AEDT on the user's "resume research"
instruction (08:00 AEDT; the same trigger that seeded cycle 2). Scope is
deliberately narrow: resolve the flagged WF-lens anomaly (cycle-2 open
question (a)) and re-validate on a fresh daily bar when one exists. The
cycle-1 exhaustion criteria are met; cycle 3 is not an open-ended search.

### 15.1 Item 1 — WF-lens diagnostic (verdict: LENS-DISMISSIVE)

Question (on the record since cycle-2 item 4): why does the WF
selection-frequency lens keep favouring `st_20_4.0` (18/36 picks)
despite its poor cross-span consistency? Analysis of the committed
walk-forward results — 36 quarterly windows, frozen protocol, no new
simulation. Hypothesis + falsifier pre-specified before the run in
`results/cycle3/wf_lens_diagnostic.json`.

| Check | Result |
| --- | --- |
| Harness reproduction | selection = argmax(train RA) in 36/36 windows — no harness bug |
| `st_20_4.0` pick structure | 18 picks = 3 blocks [12, 5, 1]; top-2 blocks = 94.4% of picks; lag-1 autocorrelation 0.77 |
| OOS predictive skill | hit rate 14/36 = 0.389 vs 0.333 chance (within noise); selected mean OOS +11.98% < `st_20_4.0` own pool mean +12.33% |
| Regime split | `st_20_4.0` took 13/22 bull windows (its 12-block spans the 2020–22 train period); `sma100_filter` took 6/14 bear windows |

**Answer to open question (a):** the "18/36 plurality" is two
consecutive trending-regime blocks, not 18 independent votes. The rule
picks whichever candidate's train window dominated most recently; it
shows no OOS predictive skill — its realised selected-window mean
(+11.98%) is *below* what statically holding `st_20_4.0` would have
returned (+12.33%) — so its preference for `st_20_4.0` is a statement
about train-window regime, not durable quality. The lens disagreement
with the nomination is explained and demoted: `sma100_filter` stands on
the mission's criteria, where it beats `st_20_4.0` outright (mean sweep
rank 15.5 vs 28.5; strict 10y-tail RA 50.42 vs 31.06, §12). The
cycle-2 item-4 PROTOCOL-SENSITIVE flag is thereby resolved: the
selection-frequency lens never carried independent weight under any
protocol variant.

Honest counter-evidence, on the record: in the windows where it was
selected, `st_20_4.0`'s OOS record is not bad (mean +18.88%, beat B&H
9/18) vs `sma100_filter`'s selected-window mean of −0.73% (beat B&H
3/10). That is consistent with `sma100_filter`'s defensive design — the
per-window OOS-return metric does not capture drawdown protection, and
`st_20_4.0` is a genuine trend-capture strategy whose weakness is
cross-span consistency (5y sweep rank 58/226), not window-level
performance. No winner change; the diagnostic neither promotes nor
demotes `st_20_4.0` beyond what §12 already recorded.

### 15.2 Item 2 — data refresh + re-validation (PENDING)

Last fetch 2026-12-20 22:00 AEDT (bars through 2026-12-20). A refresh
only adds a new daily bar after the 2026-12-21 bar completes — earliest
useful fetch 2026-12-22 AEDT. Pre-specified hypothesis: rankings and the
winner's strict-tail lead are stable under one additional bar, as in the
cycle-2 refresh. Then: snapshot per the data policy, fetch, one campaign
re-run, recompute the pre-specified FINAL pool's strict-tail RAs and
per-span rankings; confirm the winner holds or flag any change
explicitly.

**Gate check 2026-12-21 11:15 AEDT (tick):** deferred — gate not met.
Read-only probe (00:17 UTC) found no completed new daily bar (only the
in-progress 2026-12-21 row, ~15 min old, 71,496.20) AND the live feed's
2026-12-20 close is currently `None`: the dataset's 12-20 close
(71,709.30) is a mid-day snapshot from the 11:00 UTC fetch and is not
corroborated by the current feed (12-18/12-19 corroborate to the cent).
A fetch now would silently drop the 2026-12-20 bar (the fetch script
filters None closes) and append a partial bar — strictly worse. **Carried
to the 2026-12-22 fetch:** verify whether the 2026-12-20 bar returns; if
absent, record the one-day gap explicitly per the span-coverage rule.

---

## 16. Cycle 4 — in-scope unexplored territory (started 2026-12-21)

Cycle 4 seeded 2026-12-21 18:59 AEDT on user direction ("comprehensively
cover the in-scope unexplored territory"): day-of-week / daily-bar-shape
signals, volatility-regime sizing, re-entry/recovery rules, weekly
confirmation. All items are pre-specified in the ledger (hypothesis,
design, falsifier fixed before any run); evaluation is pinned to the
campaign-#4 dataset (3,653 bars, fetched 2026-12-20 22:00 AEDT) with
`sma100_filter` as baseline and the frozen model. Time-of-day effects
are not testable under the frozen daily-bar close-fill model (recorded
out of scope at seeding). Multiple comparisons: ~10 pre-specified
variants against the same winner on the same data — the ≥3/4 OOS rule
is the guard; selection bias is stated per item.

### 16.1 Item 1 — weekday gate + daily-bar-shape filters (2026-12-21; verdict: h4a KEEP-FLAGGED → follow-up **NOT PROMOTED**, h4b REJECT, CLV not computable)

**Hypotheses (pre-specified).** H4a: skipping entries on historically
weak weekdays improves strict-tail RA vs ungated `sma100_filter`; gate
rule fixed before the run — skip weekday W only if its mean daily return
is negative in ≥3/4 spans (no grid, no tuning; no qualifying weekday →
recorded null). H4b: daily-bar-shape filters on entry bars (require CLV
≥ 0.5; skip entries after |overnight gap| > 2%), single pre-specified
thresholds.

**Data constraints (recorded before the run).** The frozen dataset
carries days + closes only (no OHLC): CLV is **not computable** —
recorded, not faked; the true overnight gap is not computable — the gap
filter is evaluated as a close-to-close |daily return| > 2% entry skip
and labelled a **proxy** (deviation forced by the frozen data; the
frozen model itself is unchanged).

**H4a descriptive screen (full sample; multiplicity caveat).** Mean
daily close-to-close return by weekday (10y span): Mon +0.422%, Tue
+0.094%, Wed +0.373%, Thu −0.118%, Fri +0.152%, Sat +0.180%, Sun
+0.117%. Weak weekdays (negative mean in ≥3/4 spans): **Tue, Thu, Fri,
Sat** — driven by recent-window signs (5y/3y/1y are subsets of the 10y
span); on the full 10y sample only Thu is negative and no selected
weekday is statistically significant (Tue t=0.64, Thu t=−0.63, Fri
t=0.99, Sat t=1.61; Mon/Wed are significantly positive). Gate semantics:
deferred entry (while flat, enter on the first signal-on AND gate-pass
day; gates never force exits).

**Results (frozen model; all four spans + strict 10y tail; parallel
format to the §1 tables).**

| Span | Strategy | Final AUD | Return | Max DD | Trades | Fees (AUD) |
| --- | --- | --- | --- | --- | --- | --- |
| 10y | sma100_filter (baseline) | 1,060,144.59 | +10,501.5% | −66.1% | 116 | 255,575 |
| 10y | h4a_weekday_gate | 1,155,845.06 | +11,458.5% | −62.6% | 88 | 204,853 |
| 10y | h4b_gap2pct_proxy | 864,317.90 | +8,543.2% | −63.8% | 96 | 185,755 |
| 5y | sma100_filter | 22,038.35 | +120.4% | −38.3% | 60 | 4,631 |
| 5y | h4a_weekday_gate | 21,589.02 | +115.9% | −38.3% | 44 | 3,252 |
| 5y | h4b_gap2pct_proxy | 23,036.64 | +130.4% | −34.1% | 46 | 4,228 |
| 3y | sma100_filter | 16,954.86 | +69.5% | −38.3% | 38 | 2,848 |
| 3y | h4a_weekday_gate | 17,987.93 | +79.9% | −38.3% | 30 | 2,242 |
| 3y | h4b_gap2pct_proxy | 16,348.37 | +63.5% | −34.1% | 32 | 2,553 |
| 1y | sma100_filter | 10,237.68 | +2.4% | −13.1% | 6 | 291 |
| 1y | h4a_weekday_gate | 10,284.81 | +2.9% | −13.1% | 4 | 194 |
| 1y | h4b_gap2pct_proxy | 9,522.71 | −4.8% | −13.1% | 4 | 193 |

Strict 10y tail (split 2023-12-21; the program's only strict alpha test,
B&H +11.6%): baseline RA 51.00 (+70.1%, DD −38.3%, exposure 54.3%);
h4a RA **61.32** (+80.5%, DD −38.3%, exposure 52.9%); h4b RA 46.97
(+64.0%). Wiring check: the baseline row reproduces cycle-2 item-2
window-100 to the cent.

**OOS verdicts (pre-specified falsifier: ≥3/4 non-vacuous tail-RA wins
vs baseline).**

- `h4a_weekday_gate`: **3/4 → KEEP by the rule; FLAGGED, not evidence.**
  Wins: the strict 10y tail (the only strict alpha test); 5y tail
  (−14.15 vs −23.48) and 3y tail (−3.72 vs −4.19) — both capital
  preservation on bear tails (negative on both sides; 3y delta 0.47 is
  noise). 1y tail: exact tie (−6.94 vs −6.94; gate did not bind).
  Caveats: (a) the weak-weekday set was selected on full-sample
  descriptives — all four spans include the tested tails — so the wins
  are not clean OOS with respect to gate selection; (b) 2 of 3 wins are
  bear-tail capital preservation; (c) the weekday means are
  statistically weak (above); (d) multiplicity — 1 of 3 computable
  variants this item, ~10 cycle-4 variants overall on the same data.
- `h4b_gap2pct_proxy`: **0/4 → REJECT.** Strict-tail RA 46.97
  (Δ −4.03); 1y full span −4.8% vs +2.4%; skipping high-volatility
  entries removes good entries along with bad.
- CLV ≥ 0.5: **not computable** on the frozen dataset (no high/low).

**No winner switch.** `sma100_filter` remains the FINAL winner. Per
cycle-4 completion criterion 4, `h4a_weekday_gate` was flagged for owner
decision; the pre-specified clean head/tail follow-up below resolves the
flag.

**Follow-up — clean head/tail validation: NOT PROMOTED (2026-12-21 23:05
AEDT; `cycle4_weekday_followup.py` → `results/cycle4/weekday_followup.json`;
wiring check vs cycle-2 item-2 window-100 exact).** The promotion rule was
fixed before the run: promote only if the head-derived weak-weekday set
equals {Tue, Thu, Fri, Sat} AND the gate's strict-tail RA lead holds. Head
= first 70% of the 10y span (2016-12-20..2023-12-20, 2,557 bars);
head-only pooled weekday means are **all positive** (Mon +0.432, Tue
+0.261, Wed +0.350, Thu +0.012, Fri +0.219, Sat +0.274, Sun +0.081 %/d) →
the head weak-weekday set is **empty**. Condition (a) fails (∅ ≠
{Tue, Thu, Fri, Sat}); with no weak weekdays the deferred-entry gate
cannot bind, so the head-gate is identical to the baseline on all four
spans and the strict tail (RA 51.00 = 51.00, exact tie) — condition (b)
fails trivially. **Verdict: NOT PROMOTED.** Interpretation: the
full-sample weak set was an artifact of the recent window — the
2023-12..2026-12 tail drove the negative signs in the 5y/3y/1y subset
means (every span includes the tail); caveat (d) of this section is
confirmed by clean out-of-sample selection. `h4a_weekday_gate` remains a
leaderboard fact (3/4 OOS wins under full-sample selection), not a
candidate; the owner-decision flag is **resolved against promotion**.

### 16.2 Item 2 — volatility-regime sizing (2026-12-21; verdict: all three variants REJECT)

**Hypothesis (pre-specified).** Volatility-regime position sizing (not DD
distance, not constant vol-target) captures crash protection
`sma100_filter` lacks: (a) `vol_bucket3` — 3-bucket 60d realized-vol
percentile exposure {<33rd: 1.0, 33rd–67th: 0.75, >67th: 0.5}; (b)
`invvol_clip` — continuous inverse-vol scaling `clip(rv252/rv60, 0.25,
1.0)` (floor avoids the zero-exposure churn that fee-dragged combo #6);
(c) `volofvol_gate` — exposure ×0.5 when the 20d vol-of-vol percentile
> 67th. Signals unchanged (overlays scale the weight only, never force
exits); all percentile/vol formulas fixed in the script docstring before
the run. Falsifier: REJECT unless ≥3/4 strict-tail OOS RA wins vs
`sma100_filter` AND 10y maxDD improves; pre-specified trade-count guard:
>20% more 10y trades than the baseline (116) = automatic fail (combo #6
lesson).

**Results (frozen model; campaign-#4 dataset, 3,653 bars; parallel
format to §16.1).**

| Span | Strategy | Final AUD | Return | Max DD | Trades | Fees (AUD) |
| --- | --- | --- | --- | --- | --- | --- |
| 10y | sma100_filter (baseline) | 1,060,144.59 | +10,501.5% | −66.1% | 116 | 255,575 |
| 10y | vol_bucket3 | 596,671.90 | +5,866.7% | −49.2% | 895 | 157,499 |
| 10y | invvol_clip | 877,095.20 | +8,671.0% | −60.8% | 846 | 229,440 |
| 10y | volofvol_gate | 906,999.97 | +8,970.0% | −58.9% | 503 | 283,429 |
| 5y | sma100_filter | 22,038.35 | +120.4% | −38.3% | 60 | 4,631 |
| 5y | vol_bucket3 | 22,407.21 | +124.1% | −33.9% | 204 | 4,878 |
| 5y | invvol_clip | 20,816.65 | +108.2% | −35.3% | 406 | 4,585 |
| 5y | volofvol_gate | 17,297.48 | +73.0% | −35.5% | 190 | 4,551 |
| 3y | sma100_filter | 16,954.86 | +69.5% | −38.3% | 38 | 2,848 |
| 3y | vol_bucket3 | 17,310.10 | +73.1% | −33.9% | 155 | 3,053 |
| 3y | invvol_clip | 16,758.85 | +67.6% | −34.4% | 270 | 2,897 |
| 3y | volofvol_gate | 14,539.91 | +45.4% | −34.9% | 139 | 3,022 |
| 1y | sma100_filter | 10,237.68 | +2.4% | −13.1% | 6 | 291 |
| 1y | vol_bucket3 | 10,237.68 | +2.4% | −13.1% | 6 | 291 |
| 1y | invvol_clip | 10,231.59 | +2.3% | −13.2% | 12 | 304 |
| 1y | volofvol_gate | 10,325.07 | +3.2% | −11.5% | 34 | 353 |

Strict 10y tail (split 2023-12-21; B&H +11.6%): baseline RA 51.00
(+70.1%); vol_bucket3 RA **56.75** (+73.7%, the only strict-tail win of
the item); invvol_clip 50.83 (−0.17); volofvol_gate 28.44 (−22.56).
Wiring check: the baseline row reproduces cycle-2 item-2 window-100 to
the cent.

**Verdicts (pre-specified conjunction + trade guard).**

- Trade-count guard fails **all three** (limit 139 = 1.2 × 116): 895 /
  846 / 503 trades on the 10y span. Fractional sizing forces
  daily-rebalance churn the binary base signal never incurs — the combo
  #6 lesson repeating under a different overlay. Automatic fail.
- `vol_bucket3`: also fails the ≥3/4 rule (1/4 — the strict 10y tail
  win; 5y/3y/1y tails are exact ties, the bucket gate never binds in
  those windows). maxDD clause holds (−49.2% vs −66.1%) but upside
  give-up is 463,473 AUD (10y final 596,672 vs 1,060,145). **REJECT.**
- `invvol_clip`: 0/4 (strict tail −0.17; all tails marginally worse).
  **REJECT.**
- `volofvol_gate`: 3/4 OOS RA wins mechanically, but all three are
  capital preservation on bear tails (negative RAs both sides) and it
  loses the only strict alpha test badly (RA 28.44 vs 51.00; 5y full
  +73.0% vs +120.4%). **REJECT** (guard + strict tail).

**The hypothesis's maxDD clause holds on all three** (−49.2 / −60.8 /
−58.9% vs −66.1%) — vol-regime sizing does buy shallower drawdowns —
but the falsifier is a conjunction and the churn/fee cost outweighs the
benefit under the frozen model. Selection-bias note: 3 of ~10 cycle-4
variants run on the same data this item; no variant was re-tuned.
**No winner switch.** `sma100_filter` stands.

### 16.3 Item 3 — re-entry / recovery rules (2026-12-21; verdict: all three variants REJECT)

**Hypothesis (pre-specified).** `sma100_filter` re-enters on signal
recross and can whipsaw after stop-outs; pre-specified re-entry rules
reduce whipsaw losses: (a) `cooldown10` — 10-bar cooldown after an exit;
(b) `price_2pct` — re-entry requires close ≥ exit_price × 1.02; (c)
`newhigh20` — re-entry requires a new 20-day high after the exit. Gate
semantics (fixed in the script docstring before the run): **deferred
re-entry** — while flat, enter on the first day the raw SMA-100 signal is
1 AND the gate passes; gates apply to re-entries only (first entry
ungated) and never force exits. Falsifier: REJECT unless ≥3/4 strict-tail
OOS RA wins vs `sma100_filter`; if a variant wins, the skipped-trade
analysis must show whipsaw avoidance (net-negative skipped segments), not
luck in one window.

**Results (frozen model; campaign-#4 dataset, 3,653 bars; parallel
format to §16.1–16.2).**

| Span | Strategy | Final AUD | Return | Max DD | Trades | Fees (AUD) |
| --- | --- | --- | --- | --- | --- | --- |
| 10y | sma100_filter (baseline) | 1,060,144.59 | +10,501.5% | −66.1% | 116 | 255,575 |
| 10y | cooldown10 | 788,465.32 | +7,784.6% | −64.1% | 82 | 120,419 |
| 10y | price_2pct | 276,240.34 | +2,662.4% | −65.3% | 52 | 34,580 |
| 10y | newhigh20 | 762,566.24 | +7,525.7% | −64.6% | 76 | 103,678 |
| 5y | sma100_filter | 22,038.35 | +120.4% | −38.3% | 60 | 4,631 |
| 5y | cooldown10 | 24,823.36 | +148.2% | −34.9% | 40 | 3,139 |
| 5y | price_2pct | 14,719.29 | +47.2% | −35.1% | 20 | 1,256 |
| 5y | newhigh20 | 28,782.72 | +187.8% | −28.4% | 36 | 3,311 |
| 3y | sma100_filter | 16,954.86 | +69.5% | −38.3% | 38 | 2,848 |
| 3y | cooldown10 | 19,305.79 | +93.1% | −34.9% | 24 | 1,899 |
| 3y | price_2pct | 14,719.29 | +47.2% | −35.1% | 20 | 1,256 |
| 3y | newhigh20 | 19,927.00 | +99.3% | −28.4% | 22 | 1,853 |
| 1y | sma100_filter | 10,237.68 | +2.4% | −13.1% | 6 | 291 |
| 1y | cooldown10 | 10,275.56 | +2.8% | −13.1% | 6 | 292 |
| 1y | price_2pct | 10,000.00 | 0.0% | 0.0% | 0 | 0 |
| 1y | newhigh20 | 9,997.35 | −0.0% | −13.1% | 6 | 288 |

Strict 10y tail (split 2023-12-21; B&H +11.6%): baseline RA 51.00
(+70.1%); cooldown10 RA **76.26** (+25.26); price_2pct 29.64 (−21.36);
newhigh20 RA **85.72** (+34.72 — the item's largest strict-tail win).
Wiring check: the baseline row reproduces cycle-2 item-2 window-100 to
the cent. `price_2pct` is fully flat in 1y (0 trades) and its 5y/3y
full-span results are identical because the gate kept it flat from the
5y start until after the 3y start — a real consequence of the restrictive
gate, not a harness artifact.

**Verdicts (pre-specified ≥3/4 rule + mechanism clause).**

- `cooldown10`: mechanically **3/4** OOS RA wins (strict 10y tail +25.26;
  5y/3y tails are bear-tail preservation, negative both sides; 1y an exact
  tie) — but the pre-specified **mechanism clause fails**: the 30 skipped
  baseline entries were net **+473.74%** (mean +15.79%; 22 losers totalling
  −61.2% but 8 winners totalling +534.9%). The cooldown deferred winners
  along with the whipsaws, so it is not clean whipsaw avoidance. It also
  gives up 271,679 AUD on the 10y full span (788,465 vs 1,060,145).
  **REJECT** (mechanism clause — a conjunction requirement on winners).
- `price_2pct`: **1/4** non-vacuous wins (5y tail only; its 3y/1y "wins"
  are at 0% exposure — vacuous, not counted). Strict 10y-tail RA 29.64
  (−21.36); 10y full final 276,240 vs 1,060,145. **REJECT** (fails ≥3/4).
- `newhigh20`: **2/4** (strict 10y tail +34.72, the item's largest; 5y tail
  bear preservation; 3y tail −6.6 vs −4.19 loss; 1y tie). Mechanism also
  fails (32 skipped, net +794.08%); 10y full gives up 297,578 AUD (762,566).
  **REJECT** (fails ≥3/4 + mechanism).

**Cross-item observation.** Across cycle-4 items 1–3, re-entry/gating
overlays on `sma100_filter` tend to **improve tail RA while giving up
full-span AUD**, and the whipsaw-avoidance mechanism rarely holds on a
value basis (skipped entries net positive in all three item-3 variants).
Re-entry gates are tail-shaping devices, not free alpha. Selection-bias
note: the 8 computable variants of items 1–3 (of ~10 pre-specified
cycle-4 variants) ran on the same data; none was re-tuned. **No variant
beats `sma100_filter` on the OOS-surviving + cross-span-consistent basis,
so no owner-decision flag (criterion 4). No winner switch.**
`sma100_filter` stands.

### 16.4 Item 4 — weekly trend confirmation on entries (2026-12-21; verdict: both variants REJECT; cycle 4 declared complete)

**Hypothesis (pre-specified).** Gating `sma100_filter` daily entries with
a weekly trend filter (long only when weekly close > weekly SMA) reduces
chop/bear losses and improves cross-span consistency. Variants: weekly
SMA 20 and 30 on completed weeks only. Falsifier: REJECT unless ≥3/4
strict-tail OOS RA wins vs baseline; winner-switch claims additionally
require cross-span consistency.

**Design choices fixed before the run.** Base signal unchanged
(close > SMA100). The weekly gate is an **entry-permission gate applied
to ALL entries** (first entry and re-entries — ledger wording "long only
when / entry allowed only when"); exits stay signal-driven, the gate
never forces an exit (cycle-4 convention). Weekly bars = ISO calendar
weeks (Mon–Sun) on the dataset dates; weekly close = last daily close of
the week. At day i the gate uses the latest week whose last day ≤ i (a
week ending exactly at day i counts as completed at i — its close is
known at the decision close); partial weeks are never used (no
lookahead). Weekly SMA_k = mean of the latest k completed weekly closes;
fewer than k completed weeks → gate blocks (conservative warm-up). Gate
test: latest completed weekly close > weekly SMA_k (strict).
`cycle4_weekly_confirmation.py` · wiring check vs cycle-2 item-2
window-100 **exact** · campaign-#4 dataset (3,653 bars) · all 4 spans +
strict 10y tail + per-span OOS 70/30 tails.

**Results** (`results/cycle4/weekly_confirmation.json`):

| Variant | 10y ret | 5y ret | 3y ret | 1y ret | 10y max DD | 10y final AUD | 10y trades | 10y fees | Strict-tail RA (Δ) |
|---|---|---|---|---|---|---|---|---|---|
| `sma100_filter` (baseline) | +10,501.5% | +120.4% | +69.5% | +2.4% | −66.1% | 1,060,145 | 116 | 255,575 | 51.00 (—) |
| `wk_sma20` | +5,709.3% | +76.2% | +35.3% | −11.2% | −54.9% | 580,927 | 76 | 127,231 | 17.25 (**−33.75**) |
| `wk_sma30` | +5,703.9% | +157.2% | +58.1% | −0.8% | −50.4% | 580,390 | 70 | 105,213 | 40.83 (**−10.17**) |

Per-span OOS 70/30-tail RA wins vs baseline (non-vacuous, exposure ≥5%):
`wk_sma20` **0/4** (10y 17.25 vs 51.00; 5y −40.34 vs −23.48; 3y −17.80 vs
−4.19; 1y tie −6.94), `wk_sma30` **0/4** (10y 40.83 vs 51.00; 5y −24.35
vs −23.48; 3y −7.41 vs −4.19; 1y tie −6.94). Both fail the ≥3/4
falsifier → **REJECT**.

**Mechanism record (the design's "later entries in fast bull runs"
clause).** The gate cut trades ~40% (116 → 76/70) and fees ~50%, and did
cut drawdown (10y max DD −54.9%/−50.4% vs −66.1%) — but the deferred
baseline entries were **net winners** (37 skipped for `wk_sma20`, mean
+8.52%; 33 for `wk_sma30`, mean +9.70%): the weekly filter is too slow
to catch the recovery leg, so it deferred winners along with the chop.
This is the **opposite** of the items 1–3 pattern (which improved tail RA
while giving up full-span AUD): the weekly gate gives up full-span AUD
(~45% of 10y final) **and** fails to improve strict-tail RA — its
latency cost exceeds its drawdown benefit under the frozen model. The
1y tail is an exact tie for both variants (gate did not bind in that
window — identical positions, 60.9% exposure). `wk_sma30` beats baseline
final AUD on the 5y span only (+157.2% vs +120.4%) — a single-span
leaderboard fact, not evidence (it loses 0/4 OOS tails and 3/4 full
spans).

**Selection-bias note.** 10 pre-specified cycle-4 variants (items 1–4,
the 8 computable plus these 2) ran on the same dataset; none was re-tuned.
**No variant beats `sma100_filter` on the OOS-surviving +
cross-span-consistent basis → no owner-decision flag, no winner switch.**

### 16.5 Cycle-4 conclusion — declared complete (2026-12-21 21:47 AEDT)

All four pre-specified items are evaluated with recorded verdicts:
item 1 `h4a_weekday_gate` **KEEP-FLAGGED** (3/4 OOS wins; in-sample gate
selection concern recorded in §16.1) — **follow-up 2026-12-21 23:05 AEDT:
NOT PROMOTED** (clean head/tail validation; head weak-weekday set empty,
gate cannot bind; owner-decision flag closed, §16.1), `h4b`/CLV n/a,
items 2–4 **all REJECT**. Cycle-4 completion criteria met
(all items done, §16 written per-item in parallel format, variants via
the cycle-item-script registration precedent, no criterion-4 flag).
**`sma100_filter` stands as the winner; no open owner decisions remain.**
Program state: cycle-3 item 2 (data-refresh
re-validation) stays pending, gated until the 2026-12-22 bar completes
(earliest useful fetch 2026-12-22 AEDT per the ledger).

---

## Experiment log (append-only)

### 2026-12-20 — Campaign #1 (initial baseline)

- **Run:** `2026-12-20T17:11:23+11:00` · `campaign.py --validate` ·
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

- **Run:** `2026-12-20T17:20:59+11:00` · `campaign.py --validate` ·
  same frozen data (2016-12-20..2026-12-20, fetched 2026-12-20T12:53+11:00).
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

- **Run:** `2026-12-20T17:23:13+11:00` · `campaign.py --validate` ·
  same frozen data (2016-12-20..2026-12-20, 3,652 bars, fetched
  2026-12-20T12:53+11:00). No data refresh this cycle.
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

### 2026-12-20 — Sweep S1 (systematic parameter sweep + OOS validation)

- **Run:** family sweeps 06:27:26–06:27:39Z, validation
  `2026-12-20T17:29:14+11:00` · `sweep.py` · same frozen data
  (2016-12-20..2026-12-20, 3,652 bars). Provenance: the tool and its
  results landed in the repo **untracked during the campaign-#3 review
  window** (a second writer session; authorship not attributable from
  this side). Verified functional before acceptance — re-ran the donchian
  family (resume path, identical results) — then committed as `695cf32`.
  Report integration (§10 + this entry) completed after that commit.
- **Tested:** 226 pre-specified configs × 12 families × 4 spans (grids
  fixed before any result existed; the §5/§7 selection-bias caveat applies
  in full). Artifacts: `results/sweep/*.json`, ledger
  `results/search_space.json` (phases + custom queue), validation
  `results/sweep/validation.json`.
- **Results:** in-sample full-span leaders (hypotheses only): `st_14_4.0`
  10y 1,579,509 AUD · `sma_cross_3_100` 5y 25,363 · `macd_17_35_12` 3y
  22,128 · `rsi_21_20` 1y 11,907. OOS strict 10y tail: 6/12 families beat
  B&H — `sma100_filter` +69.5%, `macd_17_21_12` +55.8%, `st_20_4.0`
  +51.6%; mean reversion fails again. Bear-tail "wins" are mostly capital
  preservation, not alpha; trailing_stop's four are vacuous (verified
  flat: 0 exposure days, `oos_final_aud` = 10,000.0 exactly). Full
  tables: §10.
- **Verdict:** `sma100_filter` converges as program leader (campaign
  consistency rank 2.8 + best strict-tail OOS). No default change
  proposed — walk-forward on the survivors is the next gate (§9).
- **Custom strategies invented:** none — four candidates pre-hypothesised
  in the ledger queue (`program.custom_queue`).

### 2026-12-20 — Custom #1: regime_gated_donchian (invented, REJECT)

- **Run:** evaluated `2026-12-20T17:39:52+11:00` · `eval_custom.py`
  (direct `lab_engine`, 4 spans + 70/30 OOS split) · same frozen data
  (2016-12-20..2026-12-20, 3,652 bars, fetched 2026-12-20T12:53+11:00). No data
  refresh; no `campaign.py` re-run this tick (`history.jsonl` untouched —
  custom strategies are auto-discovered by the next full campaign).
- **Hypothesis (pre-specified in the ledger queue BEFORE running):**
  donchian breakouts fail in high-vol chop; gate NEW entries by an ATR%
  regime filter (enter only when 20d ATR% ≤ its trailing 252d median) and
  expect better risk-adjusted return than plain `donchian_55_20`.
  Falsifier (written before any result): reject unless the gate beats the
  baseline on OOS risk-adjusted score in ≥3 of the 4 spans.
- **Implementation:** `custom/regime_gated_donchian.py` (causal, long-only,
  weights {0,1}; exits never gated). Reusable OOS harness added:
  `eval_custom.py`; gate-binding diagnostics `diag_gate.py` +
  `diag_taildiff.py`. Full numbers: `results/custom/regime_gated_donchian.json`.
- **Results (OOS = untouched 30% tail, fresh 10k, same frozen model):** the
  gate binds in-sample (blocks 197/346 10y breakouts; 10y full 2,966% vs
  baseline 6,792% — it cuts the 2020-21 bull trades) but is NON-BINDING in
  3 of 4 OOS tails (0 position-diff days on 5y/3y/1y → identical to plain
  donchian there). Only the 10y tail improved: gated +54.1% (RA 34.8,
  maxDD −38.6%) vs baseline +41.6% (RA 20.5, maxDD −42.2%); B&H +11.6% on
  that tail. 5y/3y/1y tails: gated ≡ baseline (−22.2% / +8.3% / −0.2%).
  OOS risk-adjusted wins vs baseline: **1/4**.
- **Verdict:** **REJECT.** Fails the pre-specified ≥3/4 rule. The single
  10y-tail win is one span (a hypothesis, not evidence) and is outweighed by
  a large in-sample give-up. Mechanism: the vol-chop the gate targets sits in
  the in-sample head (2021-22); the recent (OOS) regime has little of it, so
  the gate has nothing left to filter. Not a default-strategy candidate.
  Ledger queue: 1/5 done.

### 2026-12-20 — Custom #2: momentum_trend_hybrid (invented, KEEP)

- **Run:** evaluated `2026-12-20T17:50+11:00` · `eval_custom.py` (4 spans +
  70/30 OOS split vs baseline `tsmom_252`) · same frozen data
  (2016-12-20..2026-12-20, 3,652 bars, fetched 2026-12-20T12:53+11:00). No data
  refresh; no `campaign.py` re-run this tick (`history.jsonl` untouched —
  the custom module is auto-discovered by the next full campaign).
- **Hypothesis (pre-specified in the ledger queue BEFORE running):**
  tsmom_252 whipsaws in range-bound markets; requiring close > SMA100 in
  addition to the 12-month momentum condition should cut whipsaw trades and
  drawdowns without giving up bull-market exposure. Falsifier (written
  before any result): reject unless the hybrid beats `tsmom_252` on OOS
  risk-adjusted score in ≥3 of the 4 spans; flat-position OOS "wins" don't
  count.
- **Implementation:** `custom/momentum_trend_hybrid.py` (causal, long-only,
  weights {0,1}; both legs must agree; no state). Full numbers:
  `results/custom/momentum_trend_hybrid.json`. Exposure verified on every
  OOS tail (46.2% / 22.1% / 8.8% / 26.4%) — no vacuous flat wins.
- **Results (OOS = untouched 30% tail, fresh 10k, same frozen model):**
  - 10y tail (strict test — B&H +11.6%): hybrid **+50.0%** (RA 30.9,
    maxDD −38.3%) vs baseline +36.6% (RA 10.2, maxDD −52.8%). Real
    outperformance, not just bear-tail preservation.
  - 5y tail: hybrid −19.1% (RA −34.6) vs baseline −44.6% (RA −71.0);
    B&H −54.7%. 3y tail: −9.4% (RA −14.4) vs −21.9% (RA −32.9); B&H
    −42.3%. 1y tail: −9.4% vs −21.9%; B&H −33.3%. These wins are capital
    preservation on bear tails, not alpha.
  - Full-span: the gate gives up upside (10y full +1,148% vs baseline
    +1,456%; 5y +109% vs +133%) for shallower drawdowns (10y maxDD −65.7%
    vs −71.1%; 5y −38.3% vs −52.8%).
  - OOS risk-adjusted wins vs baseline: **4/4**.
- **Verdict:** **KEEP** — passes the pre-specified ≥3/4 rule with
  non-vacuous exposure. First custom strategy to survive OOS; becomes a
  candidate for the final walk-forward phase. Caveats: only the 10y tail is
  a strict alpha test; the 3y-tail win leans on 8.8% exposure (mostly
  cash); selection across the 5-item queue is still in play — the walk-
  forward phase is the arbiter, not this verdict. Ledger queue: 2/5 done.
- **Push duty (AGENTS.md rule 8):** commit `15426d6` is local; `git push
  origin main` was blocked by the cron approval policy at 2026-12-20T17:55+11:00
  — push awaits user approval (not retried per policy).

### 2026-12-20 — Custom #3: drawdown_scaled_sizing (invented, KEEP)

- **Run:** evaluated `2026-12-20T18:01+11:00` · `eval_custom.py` (4 spans +
  70/30 OOS split vs baseline `vol_target_20`) · same frozen data
  (2016-12-20..2026-12-20, 3,652 bars, fetched 2026-12-20T12:53+11:00). No data
  refresh; no `campaign.py` re-run this tick (`history.jsonl` untouched —
  the custom module is auto-discovered by the next full campaign).
- **Hypothesis (pre-specified in the ledger queue BEFORE running):**
  vt_20 de-risks too slowly in crashes (realized-vol spikes lag the price
  fall); scaling position size by distance from the running ATH (deeper
  de-risking as drawdown deepens) should improve max DD on the 10y span.
  Falsifier (written before any result): reject unless the overlay beats
  `vol_target_20` on OOS risk-adjusted score in ≥3 of the 4 spans; the
  hypothesis also names a target metric — the 10y FULL-span max DD must
  improve vs baseline; flat-position OOS "wins" don't count.
- **Implementation:** `custom/drawdown_scaled_sizing.py` (causal, long-only,
  weights in [0,1]: vt_20 sizing × linear drawdown scale `max(0, 1−dd)`
  from the full-history running ATH; no state). Full numbers:
  `results/custom/drawdown_scaled_sizing.json`. Exposure verified on every
  OOS tail (76.8% / 66.2% / 52.9% / 54.3%) — no vacuous flat wins.
- **Results (OOS = untouched 30% tail, fresh 10k, same frozen model):**
  - Target metric MET: 10y full maxDD **−55.1%** vs baseline −75.0%
    (exposure 60.3% vs 95.1%).
  - 10y tail (strict test — B&H +11.6%): custom +17.9% (RA −7.4, maxDD
    −50.8%) vs baseline RA −20.7. Positive but modest; the tail is a
    choppy recovery window, not a clean bull.
  - 5y/3y/1y tails: custom −40.7% / −26.8% / −18.5% (RA −66.0 / −41.9 /
    −32.2) vs baseline RA −87.1 / −66.3 / −57.0. These are capital
    preservation on bear tails, not alpha (baseline and B&H lose far more).
  - Upside give-up is real: 10y full +2,206% vs baseline +3,931%.
  - OOS risk-adjusted wins vs baseline: **4/4**.
- **Verdict:** **KEEP** — passes the pre-specified ≥3/4 rule AND the
  hypothesis's own target metric, with non-vacuous exposure. Second custom
  strategy to survive OOS; candidate for the final walk-forward phase.
  Caveats: the 10y-tail win is small in absolute terms and the 5y/3y/1y
  wins are bear-tail preservation; the overlay's value is drawdown control,
  not return generation — consistent with its design intent. Selection
  across the 5-item queue is still in play; walk-forward is the arbiter.
  Ledger queue: 3/5 done.
- **Push duty:** this tick's commit stays local — push to origin remains
  blocked pending user approval (see the 2026-12-20T17:55+11:00 note above and
  commit `8ad02aa`). Not retried per the standing guardrail.

### 2026-12-20 — Custom #4: calendar_seasonality (invented, REJECT — null)

- **Run:** evaluated `2026-12-20T18:16+11:00` · `eval_custom.py` (4 spans +
  70/30 OOS split vs baseline `tsmom_252`) · same frozen data
  (2016-12-20..2026-12-20, 3,652 bars, fetched 2026-12-20T12:53+11:00). No data
  refresh; no `campaign.py` re-run this tick (`history.jsonl` untouched —
  the custom module is auto-discovered by the next full campaign).
- **Hypothesis (pre-specified in the ledger queue BEFORE running):** BTC
  shows Q4/January strength ("Uptober" lore) and Aug–Sep weakness; tilting
  `tsmom_252` exposure by month-of-year — strong {10,11,12,1} ×1.00,
  neutral {2..7} ×0.75, weak {8,9} ×0.50 — should improve OOS risk-adjusted
  return vs the untitled signal. Falsifier (written before any result):
  reject unless it beats `tsmom_252` on OOS RA in ≥3 of 4 spans;
  flat-position OOS wins (<10% tail exposure) don't count. The docstring
  also pre-stated the a-priori expectation: a null result is the likely
  outcome; calendar lore has weak support and was itself formed from this
  same history, so residual selection bias in the month choice cannot be
  ruled out even with the OOS guard.
- **Implementation:** `custom/calendar_seasonality.py` (causal, long-only,
  weights in [0,1]: `pos_tsmom(252)` × month multiplier; month read from
  the frozen dataset's date series — read-only, and a calendar date is
  known on the day it occurs, so no lookahead). Month mapping spot-checked
  on 6 random indices; weights verified in {0, 0.5, 0.75, 1.0}. Full
  numbers: `results/custom/calendar_seasonality.json`.
- **Results (OOS = untouched 30% tail, fresh 10k, same frozen model):**
  - OOS risk-adjusted wins vs baseline: **0/4** → fails the ≥3/4 rule.
  - 10y tail (strict test — B&H +11.6%): custom +30.2% (RA 4.5, maxDD
    −51.4%) vs baseline RA 10.2 (+36.6%). The tilt gave up 2024-rally
    upside (reduced exposure) without materially cutting the crash DD
    (−51.4% vs baseline −52.8%).
  - 5y tail: custom −45.8% (RA −71.4) vs baseline RA −71.0 — a wash-loss.
  - 3y/1y tails: identical numbers for custom and baseline (RA −32.94
    both). Verified NOT a bug: the strategy is flat from each tail's start
    until 2026-10-10, then makes the same October entry the baseline also
    makes (3y tail exposure 36/329 days ≈ 10.9%); flat-then-one-trade
    windows reproduce identically under fresh-10k bounded sim.
  - **In-sample/OOS divergence:** 10y FULL +1,573.6% beats the baseline's
    +1,456.1% — an in-sample win that died in every OOS tail. Exactly the
    pattern the 70/30 protocol exists to catch.
- **Verdict:** **REJECT (null result)** — reported honestly as the
  hypothesis anticipated. The calendar tilt neither added return nor
  reduced drawdown out-of-sample; the one in-sample edge (Q4 concentration
  fitting 2016–2023) did not persist. No candidate for walk-forward.
  Ledger queue: 4/5 done (`agent_open` remains).
- **Push duty:** this tick's commit stays local — push to origin remains
  blocked pending user approval (see the 2026-12-20T17:55+11:00 note and commit
  `8ad02aa`). Not retried per the standing guardrail.

### 2026-12-20 — Custom #5: asymmetric_trend_exit (invented, REJECT)

- **Run:** evaluated `2026-12-20T18:32+11:00` · `eval_custom.py` (4 spans +
  70/30 OOS split vs baseline `donchian_55_20`) · same frozen data
  (2016-12-20..2026-12-20, 3,652 bars, fetched 2026-12-20T12:53+11:00). No data
  refresh; no `campaign.py` re-run this tick (`history.jsonl` untouched —
  the custom module is auto-discovered by the next full campaign). Fills
  the ledger's last queued slot (`agent_open`).
- **Hypothesis (written in the module docstring BEFORE any run):**
  symmetric channel Donchian (55-in/20-out) gives back profits in chop —
  the fast 20d-low exit fires on noise inside an intact uptrend at ~1%
  round-trip fee cost. Asymmetric design: enter EARLY on a 20-day-high
  breakout (only when close ≥ SMA100, to avoid instant re-exits), exit
  LATE on a slow trend break (close < SMA100), hold through pullbacks.
  Falsifier (written before any result): reject unless it beats
  `donchian_55_20` on OOS RA in ≥3 of 4 spans; flat-position OOS wins
  don't count.
- **Implementation:** `custom/asymmetric_trend_exit.py` (causal, long-only,
  stateful hysteresis, weights {0,1}; warm-up day 99). Full numbers:
  `results/custom/asymmetric_trend_exit.json`. Exposure verified on every
  OOS tail (52.1% / 36.3% / 35.9% / 61.8%) — no vacuous flat wins.
- **Results (OOS = untouched 30% tail, fresh 10k, same frozen model):**
  - 10y tail (strict test — B&H +11.6%): custom **+99.3%** (RA 85.05,
    maxDD −28.4%, 22 trades) vs baseline +41.6% (RA 20.49). The widest
    10y-tail win of any custom strategy so far.
  - 5y tail: custom −1.6% (RA −13.9) vs baseline −22.2% (RA −39.0); B&H
    −54.7%. Capital preservation on a bear tail, not alpha.
  - 3y tail: custom −0.03% (RA −6.6, maxDD −13.1%) vs baseline +8.3%
    (RA +4.4, maxDD −7.8%) — LOSS. 1y tail: −0.8% (RA −7.3) vs −0.2%
    (RA −3.5) — LOSS. The slow SMA100 exit holds through the 2026 grind
    lower where the fast 20d-low exit would have cut earlier.
  - In-sample: 10y full +7,007% vs baseline +6,792% — only a marginal
    head win; the custom's real edge showed up in the OOS 10y tail.
  - OOS risk-adjusted wins vs baseline: **2/4**.
- **Verdict:** **REJECT** — fails the pre-specified ≥3/4 rule. The 10y-tail
  win is one span (a hypothesis, not evidence) and the two most recent
  tails veto the mechanism: slow exits give back more in grinding bears.
  It is also the highest raw 10y figure any invented strategy posted
  (710,742 AUD) — rejected anyway; leaderboard ≠ evidence, once more.
  Not a walk-forward candidate. Ledger queue: **5/5 done** —
  invented_strategies phase complete; the next tick moves to final
  identification (walk-forward on the OOS survivors).
- **Push duty:** this tick's commit stays local — push to origin remains
  blocked pending user approval (see the 2026-12-20T17:55+11:00 note and
  commit `8ad02aa`). Not retried per the standing guardrail.

### 2026-12-20 — FINAL: walk-forward identification (winner named; job paused)

- **Run:** `research/strategy-lab/walkforward_final.py` (new harness),
  executed 2026-12-20 19:33 AEDT. Frozen WF protocol (train 365d → trade
  next 90d, quarterly, fresh 10k spliced, 0.5%/side, close fills,
  long-only); frozen data (3,652 bars, 2016-12-20 .. 2026-12-20, fetched
  12:53 AEDT). Output `results/walkforward_final.json`. No campaign.py run
  (no new evaluations; history.jsonl unchanged — still three campaigns).
- **Pool:** pre-specified top 3 by strict 10y-tail OOS RA (ledger,
  committed 19:23 AEDT *before* this run): `sma100_filter`,
  `macd_17_21_12`, `st_20_4.0`. Discretionary swap not exercised (no
  custom-KEEP representation preferred; pool kept mechanical). Pre-spec tail
  RAs reproduced exactly (50.4 / 42.0 / 31.1;
  B&H tail +11.6%) — harness fidelity confirmed.
- **Results (36 windows, 2017-12-20 .. 2026-11-02):** riskadj meta
  162,576 AUD (+1,526%) vs B&H 50,289 (+403%); naive 135,381 (+1,254%);
  oracle 2,332,917 (+23,229%, bound). riskadj picks: st_20_4.0 18/36,
  sma100_filter 10/36, macd_17_21_12 8/36. Static WF: st +1,435%, sma100
  +838%, macd +593%. Strict-tail RA: sma100 50.4 > macd 42.0 > st 31.1.
  Sweep mean ranks: sma100 15.5 < st 28.5 < macd 70.5.
- **Winner: `sma100_filter`** (§12) under the mission's FINAL criteria
  (cross-span consistency + OOS survival). Explicit judgment call on the
  record: the mechanical WF-CLEAR gate favoured `st_20_4.0` (18/36 — exactly
  50%, a bare plurality), but `st_20_4.0` is the least cross-span consistent
  of the three (5y sweep rank 58/226), so it is documented as the
  alternative, not the winner. Full reasoning §12.4.
- **Table freshness:** §1/§2 tables re-verified against `campaign.json` —
  every row matches the recomputed rankings (unchanged since campaign #3);
  no table edits needed.
- **Ledger:** `final_identification` marked done; winner recorded. Queue
  5/5; all phases complete — **search space exhausted**.
- **Job:** cron `28754b4baed3` paused per the FINAL-phase protocol.
- **Push duty:** this tick's commit stays local — push remains blocked
  pending user approval (skill Guardrails); not attempted per the standing
  rule, regardless of the cron prompt's push-duty phrasing.

## 2026-12-20 21:40 AEDT — user approved push; research resumed (cycle 2)

- **Push (user-approved):** the user said "push" in chat. Pushed the 4 queued
  commits (`1e95847`, `70b91cc`, `df2cf50`, `ac4bd1d`); origin/main =
  `ac4bd1d`, verified (`git ls-remote` match, 0 ahead). The AGENTS.md rule 8 /
  cron-prompt push duty is now user-approved; the skill guardrail was updated
  from "pending decision" to approved.
- **Research resumed (user instruction):** cycle 2 seeded in the ledger
  (`program.cycle2`, 5 items — grids/falsifiers pre-specified before any run,
  per discipline): (1) data refresh + campaign diff (same-day note — most
  valuable >=1 day after the last fetch), (2) winner parameter sensitivity
  (SMA windows {70, 85, 100, 115, 130} fixed in the ledger before any run;
  robustness rule pre-specified), (3) cost sensitivity (0.3%/0.5%/1.0% per
  side — labeled deviation study; the frozen 0.5% model stays canonical),
  (4) walk-forward protocol robustness (monthly windows; train 730d — same
  pre-specified FINAL pool), (5) combo hypothesis `sma100_filter` gate x
  `drawdown_scaled_sizing` sizing (hypothesis-first, pre-specified falsifier:
  REJECT if strict-tail RA < 40.3 or maxDD does not improve).
- **Cron:** job `28754b4baed3` resumed (was paused at cycle-1 completion);
  skill loop updated to route cycle-2 items.
- **Cycle-2 completion:** all items done -> section 13 results; robust winner
  -> declare complete + pause cron; fragile winner -> evidence determines the
  next step, no silent winner switch.


## 2026-12-20 21:57 AEDT — presentation: TLDR top 10, filterable dashboard, lozenges, buy & hold ranked in the pool

- **TLDR section** added above §1: the top 10 results overall — every
  strategy ranked in every window together by final AUD. Buy & hold is in
  the pool and places #6 (10y: 655,780 AUD).
- **Filterable dashboard:** new `make_dashboard.py` generates
  `results/dashboard.html` — window/family/search filters, sortable
  columns, colour-coded status lozenges (green ▲ gain / red ▼ loss), buy &
  hold badged as benchmark. GitHub strips scripts from Markdown, so the
  interactive table ships as this self-contained file; the TLDR links to
  it. Regenerate with `python make_dashboard.py` whenever
  `results/campaign.json` changes.
- **Buy & hold ranked in the pool** (owner instruction): all ranking tables
  now use the 32-entry pool. §2 10y: buy & hold enters at #6,
  `const_mix_75` moves to #11 (outside the table). §1 consistency table
  recomputed over 32 entries: top-5 membership unchanged; `donchian_20_10`
  10y rank 13 -> 14 (avg 7.0 -> 7.25), `sma100_filter` avg 2.8 -> 2.75.
  Buy & hold's own consistency: 6/15/19/28, avg 17.0 (footnoted).
- **Lozenge styling:** 🟢 ▲ gains / 🔴 ▼ losses on final-value and return
  figures in the TLDR, §1 headline and §2 tables. Markdown has no colour,
  so the dashboard carries the full CSS styling; the report uses the
  emoji convention everywhere.
- Rules aligned (AGENTS.md #12, skill, cron prompt): ranking pool = 32
  entries including buy & hold; regenerate the dashboard with every
  campaign.json change.
- **2026-12-20 (late) — sensitive-info scrub + history rewrite (user-ordered).**
  Inventory across all 40 commits: the OS username appeared only in commit
  author/committer metadata (never in file content); a second committer
  identity (GitHub noreply) covered 19 commits; the GitHub owner name appeared
  in the README CI-badge URL (every commit) and one commit message. Verified
  absent from published content: real directory paths, hostnames, real IP
  addresses, credentials. Loopback IPs and generic path placeholders
  ($HOME, ~) are acceptable and were kept.
  Action: `git filter-branch` rewrite (filter-repo itself was blocked by a
  local process-launch policy) — all commit identities normalised to a
  neutral lab identity; badge/owner references removed; force-push to the
  public remote (forks=0, watchers=0: no fork exposure); local reflogs purged.
  Residual caveats: GitHub may still serve pre-rewrite commit SHAs from its
  cache until its own GC; the repo's own URL/ownership is inherent to its
  location and cannot be scrubbed by a rewrite.


---

### Campaign #4 + data refresh + ranking diff — run 2026-12-20 22:01 AEDT
(cycle-2 item 1 complete; bookkeeping finished 2026-12-21 01:25 AEDT)

- **Run:** campaign #4 executed 2026-12-20 22:01 AEDT on data fetched
  22:00 AEDT — a same-day refresh adding one bar (3,653 vs 3,652; range
  endpoints unchanged 2016-12-20 → 2026-12-20). The run was started by
  the 22:15 cron tick, which failed on a connection error at 22:50 AEDT;
  the 00:30 AEDT recovery session committed the results but left the
  report tables and ledger stale — this tick completes that bookkeeping.
- **Data policy honoured:** the cycle-1 frozen dataset and the campaign #3
  results were snapshotted to `results/snapshots/cycle1/` before the
  refresh; both files are committed here so the diff below stays
  reproducible.
- **Ranking diff (item-1 hypothesis — "rankings are stable across data
  refreshes"):** CONFIRMED. Re-ranking the identical 32-entry cycle-1
  pool on refreshed data: 10y zero rank moves; 5y/3y/1y two, two and
  three adjacent swaps, all mid/bottom of table. Values drift ≈1%
  (buy & hold 10y 655,780 → 647,259 AUD). No signal strategy entered or
  left the 10y top 3.
- **Pool change 32 → 37:** campaign #4 is the first campaign to
  auto-discover `custom/` — the 5 invented strategies now rank inside the
  pool (tagged *(custom)* in §1/§2; verdicts in §11).
  `asymmetric_trend_exit` (OOS REJECT, 2/4) enters at #1 (5y), #2 (3y),
  #4 (10y/1y) and tops the consistency table (avg 2.75 vs `sma100_filter`
  3.25). Per the mission criteria (consistency AND OOS survival) this
  does NOT displace `sma100_filter` as FINAL winner — it fails the OOS
  gate. Leaderboard ≠ evidence, again.
- **Tables refreshed** to campaign #4 on the 37-entry pool: TLDR top 10,
  §1 headline + consistency, §2 per-span top 10 ×4, ranking-pool note.
  The dashboard was regenerated with the 00:30 commit and matches
  campaign #4.
- **Ledger:** cycle-2 item `data_refresh_campaign_diff` → done (result
  recorded). Next item: `winner_param_sensitivity` (SMA windows
  {70, 85, 100, 115, 130}; grid fixed before the run).

### 2026-12-21 02:28 AEDT — Tax overlay: after-tax campaign (owner direction: top bracket, no CGT discount)

- **Request (owner, 2026-12-21):** consider tax when looking at net
  returns — "Australia doesn't do CGT discount anymore, and assume top tax
  bracket."
- **Built:** `tax_engine.py` (FIFO cost base, Australian financial-year
  buckets, indefinite loss carry-forward, tax paid from cash at each
  year-end with forced-sale gross-up, deemed exit at window end) +
  `tax_campaign.py` (runner; writes only `results/campaign_tax.json`, never
  `campaign.json`). 148 taxed runs = 37 entries × 4 spans; rate 47%
  (45% + 2% Medicare levy), 0% discount per direction.
- **Disclosure recorded in §13.1:** the 50% CGT discount for 12-month+
  assets remains law until 1 July 2027 (Treasury Laws Amendment (Tax Reform
  No. 1) Act 2026 replaces it with indexation + a 30% minimum tax from
  then); applying 0% across the window is conservative.
- **Verification:** rate-0 equivalence with the canonical engine reproduces
  `campaign.json` to the cent; buy & hold 10y hand-computed to the cent
  (349,268.33 AUD).
- **Bug found in audit and fixed before publishing:** the "fully realised"
  metric double-counted the in-window tax (already out of cash), showing
  impossible negative after-tax values for flat-ending strategies. Fixed in
  `tax_engine.py`; all runs recomputed.
- **Headline result (§13):** tax flips the 10-year leaderboard — buy & hold
  #7 pre-tax → #1 after tax (349,268 vs 220,829 for the best
  trader). In the 5y/3y/1y windows the trend strategies still lead after
  tax. The 1-year bear span realises losses for most of the pool → zero tax.
- **No change to the pre-tax tables, rankings or the FINAL winner** — the
  tax overlay is an additional lens, not a re-run of the campaign.

### 2026-12-21 02:53 AEDT — Cycle 2 item 2: winner parameter sensitivity (verdict ROBUST) + tax-file gap closed

- **Ledger step:** cycle-2 item 2 `winner_param_sensitivity` (first queued
  item; item 1 data refresh done 01:25).
- **Run:** `cycle2_param_sensitivity.py` — pre-specified grid
  {70, 85, 100, 115, 130} fixed before the run; refreshed data (3,653
  bars, fetched 2026-12-20 22:00 AEDT); frozen protocol (0.5%/side, close
  fills, long-only, 10k start); all four spans per window + strict 10y
  tail. Results: `results/cycle2/winner_param_sensitivity.json`;
  headline table: §14.1.
- **Pre-specified rule:** robust iff (a) mean neighbour strict-tail RA ≥
  0.5 × baseline RA and (b) no negative neighbour. Baseline recomputed
  51.0 (cycle-1 50.4); neighbours 43.80 / 49.04 / 56.39 / 26.15, mean
  43.84 → both rules pass → **ROBUST**. No winner switch: the rule tests
  robustness, not optimality; window 115's higher tail RA (56.39, but
  worst-in-grid on 1y) recorded as a hypothesis only.
- **Consistency check:** window-100 reproduces `campaign.json`
  `sma100_filter` to the cent on all four spans.
- **Also this tick:** closed the f22a2c3 gap — the §13 after-tax report
  section was committed and pushed but its supporting files
  (`tax_engine.py`, `tax_campaign.py`, `results/campaign_tax.json`) were
  left untracked. Verified by full recomputation before committing
  (every §13.2 row, §13.3 winners re-derived as true argmax, B&H
  hand-compute, 148 runs, fingerprint match — all checks pass), then
  committed as `chore: commit tax overlay scripts + results referenced by
  §13` (refs #1).
- **Tables:** `campaign.json` unchanged this tick (mtime 2026-12-20
  22:01); §1/§2 tables remain current — no regeneration needed.
- Cycle-2 progress: 2/5 items done. Next queued: `winner_cost_sensitivity`
  (labelled deviation study; the frozen 0.5% model stays canonical).

### 2026-12-21 03:05 AEDT — Cycle 2 item 3: winner cost sensitivity (verdict COST-ROBUST)

- **Ledger step:** cycle-2 item 3 `winner_cost_sensitivity` (first queued
  item; labelled deviation study — the frozen 0.5%/side model stays
  canonical for every claim).
- **Run:** `cycle2_cost_sensitivity.py` — pre-specified fees
  {0.3%, 0.5%, 1.0%}/side fixed before the run; refreshed data (3,653
  bars, fetched 2026-12-20 22:00 AEDT); all four spans per fee level +
  strict 10y tail; buy & hold at every fee as reference. Results:
  `results/cycle2/winner_cost_sensitivity.json`; headline table: §14.2.
- **Pre-specified rule:** cost-robust iff strict-tail RA stays positive
  at 1.0%/side. Tail RA by fee: 65.43 / 51.00 / 19.18 → **COST-ROBUST**.
  Trade counts fee-invariant (116 over 10y, 38 on the tail) — fees are
  pure drag, not a behaviour change; B&H tail RA ≈ −22 at every fee, so
  the winner's strict-tail margin survives the 2× fee stress. The 1y span
  turns −0.7% at 1.0%/side (the low-trade-count bear span is the most
  fee-sensitive); recorded, rule judged on the strict 10y tail.
- **Consistency check:** the 0.5% row reproduces item-2 window-100 to the
  cent on all four spans and the tail — harness wiring verified before
  publishing.
- **Tables:** `campaign.json` unchanged this tick (no campaign re-run);
  §1/§2 tables remain current — no regeneration needed.
- Cycle-2 progress: 3/5 items done. Next queued:
  `winner_wf_protocol_robustness` (monthly-window and train-730d
  variants on the same pre-specified FINAL pool).

### 2026-12-21 03:22 AEDT — Cycle 2 item 4: winner WF-protocol robustness (verdict PROTOCOL-SENSITIVE — flagged)

- **Ledger step:** cycle-2 item 4 `winner_wf_protocol_robustness` (first
  queued item; variants and robustness rule pre-specified in the ledger
  before the run).
- **Run:** `cycle2_wf_protocol.py` — pre-specified variants V1 monthly
  (train 365d → trade 30d, 109 windows) and V2 long-train (730d → 90d,
  32 windows) over the same pre-specified FINAL pool (`sma100_filter`,
  `macd_17_21_12`, `st_20_4.0`); refreshed data (3,653 bars, fetched
  2026-12-20 22:00 AEDT); frozen protocol otherwise (fresh 10k per
  window, 0.5%/side, close fills, long-only). Results:
  `results/cycle2/winner_wf_protocol_robustness.json`; headline table:
  §14.3.
- **Pre-specified rule:** nomination survives iff `sma100_filter` is the
  riskadj unique plurality AND top strict-tail RA under both variants.
  Result: unique plurality fails under both (V1: st_20_4.0 46/109 vs
  sma100 35; V2: 13–13 tie); top strict-tail RA holds (51.00 vs 39.95 /
  31.57; B&H −22.13) → **PROTOCOL-SENSITIVE (flagged)**, applied as
  written. The WF selection-frequency lens does not independently support
  the nomination under any protocol variant — the §12.4 divergence
  repeating; the nomination continues to rest on the mission's primary
  criteria (cross-span consistency + OOS survival). No winner switch.
- **Honest negatives recorded:** in V2 the riskadj meta (+1,730%)
  slightly underperforms buy & hold (+1,789%) over its span; V1 meta
  +1,612% vs B&H +307%. `st_20_4.0` tops the static WF span under both
  variants (+1,435% / +3,232%) but is the least cross-span consistent
  candidate (5y +44.9% vs +120.4%).
- **Wiring check:** the frozen (365, 90) re-run on refreshed data
  reproduces the cycle-1 selection counts (10/8/18) and riskadj meta
  162,575.54 AUD exactly. Four-span context in the JSON matches campaign
  #4 to the cent.
- **Tables:** `campaign.json` unchanged this tick (no campaign re-run);
  §1/§2 tables remain current — no regeneration needed.
- Cycle-2 progress: 4/5 items done. Next queued: `combo_filter_x_ddscaling`
  (custom protocol: sma100_filter gate × DD-scaled sizing; falsifier
  pre-specified in the ledger).

### 2026-12-21 03:32 AEDT — Cycle 2 item 5: combo hypothesis (verdict REJECT) — cycle 2 complete; cron paused

- **Ledger step:** cycle-2 item 5 `combo_filter_x_ddscaling` (last queued
  item; hypothesis + falsifier pre-specified in the ledger AND in the
  custom module docstring before the run; the maxDD comparison span —
  10y full — fixed in the docstring before the run too).
- **Run:** `custom/combo_filter_x_ddscaling.py` (custom #6: sma100 entry
  gate × DD-scaled vol-target sizing; causal, no lookahead) evaluated by
  `cycle2_combo_filter.py` on refreshed data (3,653 bars, fetched
  2026-12-20 22:00 AEDT), frozen protocol, all four spans + strict 10y
  tail + per-span OOS 70/30 tails vs the `sma100_filter` baseline.
  Results: `results/cycle2/combo_filter_x_ddscaling.json`; headline
  numbers: §11 custom #6 + §14.4.
- **Pre-specified falsifier result:** REJECT if strict-tail RA < 40.3 or
  10y full maxDD does not improve vs `sma100_filter` alone. Outcome:
  RA 30.15 **fails** both the literal (40.3) and recomputed (40.8)
  floors; maxDD improves (−37.1% vs −66.1%); OOS tail wins 2/4 (marginal
  bear-tail deltas) < the 3/4 KEEP bar → **REJECT**, no walk-forward
  step. The hypothesis "preserves strict-tail RA while reducing maxDD"
  is falsified as written — the sizing leg cut drawdowns on every span
  but gave up upside everywhere (10y +3,441% vs baseline +10,501%;
  1,985 trades vs 116).
- **Wiring check:** the `sma100_filter` row reproduces item-2 window-100
  to the cent on all four spans and the strict tail.
- **Cycle-2 completion (§14.5):** all 5 items done — CONFIRMED / ROBUST
  / COST-ROBUST / PROTOCOL-SENSITIVE (flagged) / REJECT. Winner
  `sma100_filter` stands; no evidence displaced it; the item-4
  protocol-lens flag stays on the record. Cron job `28754b4baed3`
  paused (verified live: `[paused]`).
- **Tables:** `campaign.json` unchanged this tick (no campaign re-run;
  cycle-2 dedicated-script pattern, items 2–5). The combo file remains
  registered in `custom/` — any future full campaign auto-discovers it
  (ranking pool 37 → 38). §1/§2 tables unchanged.

### 2026-12-21 08:10 AEDT — Cycle 3 seeded on "resume research"; item 1 WF-lens diagnostic (verdict LENS-DISMISSIVE)

- **Trigger:** user instruction "resume research" (chat, 08:00 AEDT);
  cron job `28754b4baed3` re-enabled after the cycle-2 pause. Cycle 3
  seeded in the ledger — narrow scope: resolve the WF-lens anomaly
  (cycle-2 open question (a)) + fresh-data re-validation once a new
  daily bar exists. Not an open-ended search.
- **Item 1 — WF-lens diagnostic** (analysis of the committed
  `results/walkforward_final.json`; no new simulation; hypothesis +
  falsifier pre-specified in `results/cycle3/wf_lens_diagnostic.json`
  before the run):
  - Harness reproduction: selection = argmax(train RA) in **36/36**
    windows — no harness bug.
  - Concentration HOLDS: `st_20_4.0`'s 18 picks = 3 blocks [12, 5, 1];
    top-2 blocks = **94.4%** of picks; lag-1 autocorrelation 0.77 — two
    trending-regime captures (the 12-block spans the 2020–22 train
    period), not 18 independent votes.
  - Skill FAILS: hit rate 14/36 = 0.389 vs 0.333 chance (within noise);
    selected mean OOS +11.98% is **below** `st_20_4.0`'s own pool mean
    +12.33% — the dynamic rule adds nothing over statically holding it.
  - Pre-specified rule → **LENS-DISMISSIVE**; cycle-2 open question (a)
    resolved; the item-4 PROTOCOL-SENSITIVE flag is explained (the
    lens measures train-regime dominance; it never carried independent
    weight under any protocol variant).
  - Honest counter-evidence recorded: `st_20_4.0` selected-window OOS
    mean +18.88% (beat B&H 9/18) vs `sma100_filter` −0.73% (3/10) —
    consistent with sma100's defensive design (the per-window OOS-return
    metric does not capture drawdown protection).
- **Results:** `results/cycle3/wf_lens_diagnostic.json` · REPORT.md
  §15.1 · ledger cycle-3 item 1 done.
- **Winner:** `sma100_filter` stands (no change; mission criteria
  untouched — mean sweep rank 15.5 vs 28.5, strict-tail RA 50.42 vs
  31.06). Item 2 (data refresh) pending a fresh daily bar — earliest
  useful fetch 2026-12-22 AEDT.
- **Research only — not financial advice.**

### 2026-12-21 11:15 AEDT — Cycle 3 item-2 gate check: refresh deferred; live-feed gap found

- **Trigger:** scheduled tick; cycle-3 item 2 (`data_refresh_revalidation`)
  is gated — earliest useful fetch 2026-12-22 AEDT. Gate NOT met (now
  2026-12-21 11:15 AEDT); per the ledger's same-day rule the tick noted
  and proceeded without refreshing. No simulation run.
- **Read-only Yahoo probe (00:17 UTC / 11:17 AEDT; no writes to the
  frozen dataset):**
  - No completed new daily bar: the only new row is the in-progress
    2026-12-21 bar (~15 min old at probe time, close 71,496.20).
  - **Data-quality finding:** the live feed's 2026-12-20 row currently
    has `close: None`. The frozen dataset's 2026-12-20 close (71,709.30)
    is a mid-day snapshot (fetched 11:00 UTC that day) and is NOT
    corroborated by the current feed; 2026-12-18/12-19 closes corroborate
    to the cent (70,711.35 / 72,794.12).
  - A fetch now would silently DROP the 2026-12-20 bar (`fetch_10y.py`
    filters None closes) and append a 15-minute-old partial bar —
    strictly worse than the current dataset. Gate confirmed correct.
- **Carried to the 2026-12-22 fetch:** after fetching, check whether the
  2026-12-20 bar returned; if absent, record the one-day gap explicitly
  (span-coverage rule). Ledger item note updated with the same action.
- **State:** item 2 remains pending; campaign #4 tables unchanged;
  winner `sma100_filter` stands (no evidence touched).
- **Research only — not financial advice.**

### 2026-12-21 11:30 AEDT — Tick: verification + consistency note (combo auto-discovery); no simulation (gate not met)

- **Trigger:** scheduled tick, 15 min after the 11:15 gate-check tick.
- **Prior-state verification:** working tree clean; HEAD = origin/main =
  `d785e67` (0 unpushed); history.jsonl unchanged (5 runs, last =
  campaign #4, 37 strategies, 2026-12-20 22:01 AEDT) — the 11:15
  deferral left no simulation artefacts. Cycle-3 item-2 gate still NOT
  met (earliest useful fetch 2026-12-22 AEDT); no refresh, no campaign
  run this tick.
- **Consistency finding:** `custom/combo_filter_x_ddscaling.py`
  (cycle-2 item 5, verdict REJECT) has sat in `custom/` since 03:32
  AEDT with a valid `build()` (py_compile OK); campaign.py auto-
  discovers custom/ modules, so the next campaign run (gated to
  2026-12-22) will grow the ranking pool 37 -> 38. Precedent: campaign
  #4 kept the OOS-REJECT `asymmetric_trend_exit` in the pool ("a
  leaderboard fact, not evidence"). Recorded in the ledger's item-2
  gate_check: keep combo in the pool on the same basis, flag it as a
  leaderboard fact in the report tables, record the pool size.
  Item-2's core comparison (pre-specified FINAL pool strict-tail RAs)
  is unaffected.
- **State:** item 2 remains pending; campaign #4 tables unchanged;
  winner `sma100_filter` stands (no evidence touched).
- **Research only — not financial advice.**

### 2026-12-21 15:00 AEDT — Tick: gate re-check + table-freshness verification; no simulation (gate not met)

- **Trigger:** scheduled tick. Cycle-3 item 2 gate still NOT met
  (earliest useful fetch 2026-12-22 AEDT); no refresh, no campaign run.
- **Read-only feed re-probe (04:01 UTC / 15:01 AEDT):** the 2026-12-20
  row STILL has `close=None` (~17 h after the frozen snapshot — the
  11:15 finding is not a transient feed artefact); the 2026-12-21 bar
  is in progress (70,306.03 at 14:59 AEDT). The 2026-12-22 fetch will
  almost certainly carry the one-day 12-20 gap; the recorded action
  (check the bar after fetching, record the gap explicitly per the
  span-coverage rule) stands.
- **Table-freshness verification (AGENTS.md rule 12):** recomputed the
  true rankings from `results/campaign.json` (37-entry pool): TLDR
  top-10, §1 headline + consistency table (`asymmetric_trend_exit`
  2.75 / `sma100_filter` 3.25 / `donchian_100_50` 4.50 /
  `supertrend_20_3` 5.75 / `donchian_55_20` 7.50) and all four §2
  per-span top-10 tables match the recomputed rankings exactly — no
  edits needed.
- **State:** item 2 remains pending; winner `sma100_filter` stands (no
  evidence touched).
- **Research only — not financial advice.**

### 2026-12-21 16:30 AEDT — Tick: gate arithmetic check; no simulation (gate not met)

- **Trigger:** scheduled tick. Cycle-3 item 2 gate NOT met and now
  provably so by arithmetic: the 2026-12-21 daily bar only completes at
  00:00 UTC 2026-12-22 = 11:00 AEDT 12-22, so no completed new bar can
  exist before then. No feed probe this tick (the 15:01 probe finding —
  12-20 row `close=None` — stands; avoiding redundant feed access).
- **Table-freshness review (rule 12):** `results/campaign.json` unchanged
  since the 15:00 verification (mtime 2026-12-20 22:01, tree clean);
  spot-checked headline values against the report (sma100_filter 10y
  1,060,144.59 AUD; st_14_4.0 10y 1,579,509; asymmetric_trend_exit 5y
  winner row) — consistent. No edits needed.
- **State:** item 2 remains pending; earliest useful fetch 2026-12-22
  AEDT with the recorded action (check the 12-20 bar after fetching;
  record the one-day gap explicitly per the span-coverage rule). Winner
  `sma100_filter` stands.
- **Research only — not financial advice.**

### 2026-12-21 19:40 AEDT — Tick: cycle-4 item 1 evaluated (weekday gate + bar-shape filters); h4a KEEP-FLAGGED, h4b REJECT

- **Trigger:** scheduled tick. Cycle-4 seeded 18:59 AEDT (commit
  `209f255`); this tick took the first queued item `weekday_bar_shape`.
- **Run:** `cycle4_weekday_bar_shape.py` on the campaign-#4 dataset
  (3,653 bars, fetched 2026-12-20 22:00 AEDT — cycle-4 data_policy pin;
  cycle-3 item-2 gate still not met, no refresh this tick). Wiring
  check: baseline row reproduces cycle-2 item-2 window-100 exactly.
- **Results:** `results/cycle4/weekday_bar_shape.json`. Pre-specified
  H4a screen: weak weekdays = Tue/Thu/Fri/Sat (full-sample descriptives;
  no weekday statistically significant). `h4a_weekday_gate` 3/4 OOS RA
  wins → **KEEP by the rule, flagged not evidence** (in-sample weekday
  selection — all spans include the tested tails; 2 of 3 wins are
  bear-tail capital preservation; 1y tail an exact tie; multiplicity).
  `h4b_gap2pct_proxy` (close-to-close proxy — frozen data has no opens)
  0/4 → **REJECT**. CLV ≥ 0.5 **not computable** (no high/low in the
  frozen dataset — recorded, not faked).
- **Report:** new §16 (cycle 4) with the full per-span table in §1
  parallel format; ledger item marked done (`keep_flagged`) with a
  pre-specified clean head/tail follow-up. No winner switch;
  `sma100_filter` stands; `h4a_weekday_gate` flagged for owner decision.
- **Table freshness:** `results/campaign.json` unchanged (mtime
  2026-12-20 22:01); §1/§2/TLDR tables remain as verified at 16:30.
- **State:** cycle-4 items 2–4 pending (`vol_regime_sizing`,
  `reentry_recovery`, `weekly_confirmation`); cycle-3 item-2 gate still
  not met (earliest useful fetch 2026-12-22 AEDT).
- **Research only — not financial advice.**

### 2026-12-21 20:15 AEDT — Tick: cycle-4 item 2 evaluated (vol-regime sizing); all three variants REJECT

- **Trigger:** scheduled tick. First queued cycle-4 item after
  `weekday_bar_shape`: `vol_regime_sizing`.
- **Run:** `cycle4_vol_regime_sizing.py` on the campaign-#4 dataset
  (3,653 bars, fetched 2026-12-20 22:00 AEDT — cycle-4 data_policy pin;
  cycle-3 item-2 gate still not met, no refresh this tick). Wiring
  check: baseline row reproduces cycle-2 item-2 window-100 exactly.
- **Results:** `results/cycle4/vol_regime_sizing.json`. All three
  pre-specified variants **REJECT**: the trade-count guard (>20% more
  10y trades than the baseline's 116 = automatic fail) fails all three
  (895 / 846 / 503 trades — fractional-sizing rebalance churn, the combo
  #6 lesson repeating). Falsifier conjunction also fails independently:
  vol_bucket3 1/4 OOS RA wins (strict 10y tail RA 56.75, +5.75 — the
  item's only strict-tail win — but 5y/3y/1y tails exact ties);
  invvol_clip 0/4; volofvol_gate 3/4 but all bear-tail capital
  preservation while losing the strict tail badly (RA 28.44 vs 51.00).
  The hypothesis's maxDD clause holds on all three (10y maxDD −49.2 /
  −60.8 / −58.9% vs −66.1%) but the churn/fee cost outweighs it under
  the frozen model.
- **Report:** new §16.2 with the full per-span table in §1 parallel
  format; ledger item marked done (`reject`). No winner switch;
  `sma100_filter` stands.
- **Table freshness:** `results/campaign.json` unchanged (no campaign
  run this tick); §1/§2/TLDR tables remain as verified at 16:30.
- **State:** cycle-4 items 3–4 pending (`reentry_recovery`,
  `weekly_confirmation`); cycle-3 item-2 gate still not met (earliest
  useful fetch 2026-12-22 AEDT).
- **Research only — not financial advice.**
### 2026-12-21 20:45 AEDT — After-tax toggle added to the filterable dashboard

- **Gap closed.** §13 published the after-tax results, but the filterable
  dashboard — the surface the owner asked for ("a filterable table that
  shows the top 10 results overall") — was still pre-tax only, so the tax
  view existed solely as a static Markdown table. `make_dashboard.py` now
  joins `results/campaign_tax.json` onto every row (`post`, `ret_post`,
  `tax`) and renders a **Pre-tax | After tax** toggle.
- **Behaviour.** The toggle re-ranks the whole table on the after-tax
  figure, relabels the value and return column headers, and adds a
  "Tax paid (AUD)" column. It composes with the existing window / family /
  search filters. With `campaign_tax.json` absent the page degrades to
  pre-tax only and says so, rather than silently showing stale figures.
- **Verified in a browser, not assumed.** Clicking "After tax" flips the
  10-year leader from `supertrend_20_3` (1,303,013) to `buy_hold`
  (349,268) and relabels the headers; the after-tax top 10 reproduces
  §13.2 row for row; the 1y span filter works on the after-tax basis.
  Regenerated `results/dashboard.html` (43,086 bytes, 148 rows, all 148
  carrying after-tax data).
- **Integrity checks.** All 148 joined rows agree with `campaign.json`
  (worst delta 0.000000 AUD); 16 dashboard-vs-`campaign_tax.json`
  spot-checks, 0 mismatches. `campaign.json` and `campaign_tax.json`
  share the same dataset fingerprint and 37-entry pool, so the join is
  sound. Commit `60338f1`.
- **Note for future runs:** the dashboard regeneration rule now covers
  `results/campaign_tax.json` as well as `results/campaign.json` — a tax
  re-run without a dashboard regeneration will leave the two out of sync.
- **Research only — not financial advice.**

### 2026-12-21 21:07 AEDT — Tick: cycle-4 item 3 evaluated (re-entry / recovery rules); all three variants REJECT

- **Run:** `cycle4_reentry_recovery.py` · frozen model (10,000 AUD start,
  0.5%/side, same-day close fills, long-only) · campaign-#4 dataset
  (3,653 bars, 2016-12-20..2026-12-20, fetched 2026-12-20 22:00 AEDT).
  Baseline = `sma100_filter`. Wiring check vs cycle-2 item-2 window-100
  exact.
- **Tested:** 3 pre-specified re-entry gates (single value each, no grid):
  `cooldown10` (10-bar cooldown after exit), `price_2pct` (re-entry needs
  close ≥ exit × 1.02), `newhigh20` (re-entry needs a new 20-day high).
  Deferred re-entry semantics; gates apply to re-entries only, never force
  exits. All 4 spans + strict 10y tail + per-span OOS 70/30 tails.
- **Results:** `results/cycle4/reentry_recovery.json`; report §16.3;
  ledger item marked done. OOS RA wins vs baseline: cooldown10 **3/4**,
  price_2pct **1/4**, newhigh20 **2/4**.
- **Verdict:** all three **REJECT**. `cooldown10` reaches 3/4 mechanically
  (strict 10y-tail RA 76.26 vs 51.00, +25.26) but the pre-specified
  mechanism clause fails — the 30 skipped baseline entries were net
  **+473.74%** (the cooldown deferred winners along with the whipsaws),
  and it gives up 271,679 AUD on the 10y full span. `price_2pct` fails
  ≥3/4 (1/4 non-vacuous; its 3y/1y "wins" are at 0% exposure — vacuous).
  `newhigh20` fails ≥3/4 (2/4) + mechanism (32 skipped, net +794.08%),
  giving up 297,578 AUD on the 10y full span.
- **Observation:** across cycle-4 items 1–3, re-entry/gating overlays on
  `sma100_filter` improve tail RA while giving up full-span AUD, and the
  whipsaw-avoidance mechanism rarely holds on a value basis. Re-entry
  gates are tail-shaping devices, not free alpha.
- **No winner switch:** `sma100_filter` stands. No owner-decision flag (no
  variant beats the baseline on the OOS-surviving + cross-span-consistent
  basis). Cycle 4: 3 of 4 items done; `weekly_confirmation` remains (next
  tick).
- **Table freshness:** §1/§2 headline tables re-verified against
  `results/campaign.json` (unchanged this tick — cycle-4 items are
  standalone scripts); recomputed per-span top-3 and consistency ranks
  match the report.
- **Research only — not financial advice.**

### 2026-12-21 21:25 AEDT — dashboard opens on the after-tax basis

- **Change:** the filterable dashboard now defaults to **after tax** on
  load instead of pre-tax, per owner direction. The after-tax figure is
  the one that survives the 47% top-bracket rate, so it is the figure the
  rankings should lead with. Pre-tax remains one click away.
- **Implementation:** `make_dashboard.py` initialises the basis from
  `HAS_TAX` rather than hard-coding it, so the default follows whichever
  overlay is actually present. TLDR (§ opening) and §13.5 updated to match.
- **Verified in a browser:** on load the "After tax" button is active, the
  headers read "Final value, after tax (AUD)" / "Return, after tax", and
  #1 is `buy_hold` at 349,268. Clicking Pre-tax still restores
  `supertrend_20_3` at 1,303,013, and clicking back returns to after tax.
- **Note:** with the sync guard in place, a missing `campaign_tax.json`
  now blocks the build outright rather than falling back to a pre-tax-only
  page — so the pre-tax default is only reachable when the overlay is
  present but the owner has clicked over.
- **Research only — not financial advice.**

### 2026-12-21 21:47 AEDT — Tick: cycle-4 item 4 evaluated (weekly trend confirmation); both variants REJECT; cycle 4 declared complete

- **Run:** `cycle4_weekly_confirmation.py` · frozen model (10,000 AUD
  start, 0.5%/side, same-day close fills, long-only) · campaign-#4
  dataset (3,653 bars, 2016-12-20..2026-12-20, fetched 2026-12-20 22:00
  AEDT — cycle-4 data_policy pin). Baseline = `sma100_filter`. Wiring
  check vs cycle-2 item-2 window-100 exact.
- **Tested:** 2 pre-specified weekly entry-confirmation gates (weekly
  SMA 20 / 30 on completed ISO weeks only, no partial-week lookahead;
  entry-permission gate on ALL entries, exits signal-driven, never force
  exits; <k completed weeks → gate blocks). All 4 spans + strict 10y
  tail + per-span OOS 70/30 tails.
- **Results:** `results/cycle4/weekly_confirmation.json`; report §16.4;
  ledger item marked done. OOS RA wins vs baseline: `wk_sma20` **0/4**,
  `wk_sma30` **0/4** — both fail the ≥3/4 falsifier → **REJECT**.
  Strict-tail RA 17.25 (−33.75) / 40.83 (−10.17) vs baseline 51.00.
- **Mechanism:** the gate cut trades ~40% and fees ~50% and did cut max
  DD (−54.9%/−50.4% vs −66.1%), but the deferred baseline entries were
  net winners (mean +8.52%/+9.70%) — the weekly filter is too slow to
  catch the recovery leg. Unlike items 1–3 (tail RA up, full-span AUD
  down), here BOTH tail RA and full-span AUD fall ~45%: latency cost
  exceeds the drawdown benefit under the frozen model. 1y tail exact tie
  (gate did not bind). `wk_sma30`'s 5y lead (+157.2% vs +120.4%) is a
  single-span leaderboard fact.
- **Cycle 4 declared complete (§16.5):** all 4 pre-specified items
  evaluated; items 2–4 all REJECT; item 1 `h4a_weekday_gate` KEEP-
  FLAGGED (owner-decision flag stands). No variant beats the baseline on
  the OOS-surviving + cross-span-consistent basis → **no winner switch,
  no new owner flag; `sma100_filter` stands.**
- **Recovery note:** this tick also found the prior run's orphaned
  dashboard-default change (after-tax basis) committed by a concurrent
  session as `356e8f8` (pushed; origin/main = 356e8f8) before this
  commit — verified via sync check (148 rows) before the tree was touched.
- **Table freshness:** §1/§2 headline tables re-verified against
  `results/campaign.json` (unchanged this tick — cycle-4 items are
  standalone scripts); no recomputation needed.
- **State:** only cycle-3 item 2 (data-refresh re-validation) remains,
  gated until the 2026-12-22 bar completes (earliest useful fetch
  2026-12-22 AEDT). Cron stays enabled for that tick.
- **Research only — not financial advice.**

### 2026-12-21 21:59 AEDT — Visual overhaul of REPORT.md (user-directed; refs #2)

- **Change (presentation only):** header status board refreshed to the
  current cycle state (was stale at cycle-3 / 11:15 AEDT); new TLDR
  "Visual scoreboard" (program timeline, per-span magnitude bars,
  consistency-rank glyph matrix, verdict census); §12 selection-funnel
  diagram. No simulation run; no leaderboard number, rank or verdict
  changed.
- **Provenance:** bars/ranks generated from `results/campaign.json`
  (37-entry pool) by a scratch script and cross-checked cell-for-cell
  against §1's re-verified consistency table — all match (per-span ranks
  4/1/2/4, 2/4/4/3, 3/2/5/8, 1/13/7/2, 6/9/10/5; buy & hold 7/19/24/33;
  matrix averages 2.75 / 3.25 / 4.50 / 5.75 / 7.50); verdict census from
  the ledger `result.verdict` fields + §11/§14 records; funnel RA numbers
  from `results/walkforward_final.json` (strict-tail RA 50.42 / 41.98 /
  31.06; B&H tail +11.62%) and §12.3. GitHub issue #2.
- **Maintenance note:** the scoreboard is subject to the table-freshness
  rule — regenerate it whenever `results/campaign.json` changes (next:
  the 2026-12-22 data refresh).
- **Research only — not financial advice.**


### 2026-12-21 22:54 AEDT — Owner ruling: filterable dashboard retired (refs #1)

- **Ruling:** the owner directed that the filterable
  `results/dashboard.html` not be created any more — "I can't use it on
  GitHub" (GitHub serves HTML artefacts as raw text; the filtering never
  runs in a browser on github.com). AGENTS.md rule 13, the quick-reference
  commands and workflow step, the TLDR block and §13's browsable note are
  updated accordingly, and the skill's dashboard-sync rule is replaced by
  a retirement note.
- **Effect:** `make_dashboard.py` is retired (script kept for history);
  the committed dashboard is frozen and no longer regenerated.
  `tax_campaign.py` stays in the per-campaign workflow — the after-tax
  figures live in `results/campaign_tax.json` + §13 and must still track
  the fresh `campaign.json`.
- No simulation run; no results, rankings or verdicts changed.
- **Research only — not financial advice.**

### 2026-12-21 22:54 AEDT — Pre-gate loop health check + feed probe (no simulation)

- **Loop state:** continuous job enabled, tree clean, 0 unpushed. The
  one-shot `resume-research-loop-1222` job (scheduled 2026-12-22 11:05
  AEDT) has a stale prompt — it tries to re-enable the continuous job,
  which is already enabled. Harmless no-op; left untouched.
- **Feed probe (BTC-AUD via query2):** reachable. query1 hit a transient
  DNS failure (`getaddrinfo`); DNS is flaky on this host, HTTP works.
  Frozen-dataset tail: 2026-12-20 @ 71,709.30 was fetched mid-day
  (2026-12-20 11:00 UTC) — the FINALISED 2026-12-20 close is 71,785.67
  (+0.11%). The 2026-12-21 bar was still in progress at probe time
  (69,578.48).
- **Gate confirmation:** cycle-3 item 2 (data refresh + revalidation)
  stays gated until the completed 2026-12-21 bar exists — after
  2026-12-22 00:00 UTC (11:00 AEDT). Tomorrow's refresh will both add
  the new bar AND revise the frozen 2026-12-20 partial; the campaign
  diff must account for both.
- **Research only — not financial advice.**

### 2026-12-21 23:05 AEDT — Tick: cycle-4 item-1 follow-up — clean head/tail weekday validation → NOT PROMOTED (flag closed)

- **Run:** evaluated 2026-12-21 ~23:00 AEDT · `cycle4_weekday_followup.py`
  (new) · campaign-#4 dataset (3,653 bars, fetched 2026-12-20 22:00 AEDT;
  wiring check vs cycle-2 item-2 window-100 exact).
- **Test:** pre-specified §16.1 follow-up; promotion rule fixed before the
  run — promote only if the head-derived weak-weekday set equals
  {Tue, Thu, Fri, Sat} AND the strict-tail RA lead holds. Head = first 70%
  of the 10y span (2016-12-20..2023-12-20, 2,557 bars); head-only pooled
  weekday means; deferred-entry gate semantics identical to item 1; judged
  on the untouched 30% tail. All four spans evaluated (span-coverage rule).
- **Results:** head-only pooled weekday means ALL POSITIVE (Mon +0.432,
  Tue +0.261, Wed +0.350, Thu +0.012, Fri +0.219, Sat +0.274, Sun +0.081
  %/d) → head weak set EMPTY; condition (a) fails; the gate cannot bind →
  head-gate identical to baseline on all 4 spans and the strict tail
  (RA 51.00 = 51.00, exact tie) → condition (b) fails trivially.
  **NOT PROMOTED.** The full-sample {Tue, Thu, Fri, Sat} set was a
  recent-window artifact (§16.1 caveat (d) confirmed).
  `results/cycle4/weekday_followup.json`.
- **Verdict:** `h4a_weekday_gate` remains a leaderboard fact (3/4 OOS wins
  under full-sample selection), not a candidate; the owner-decision flag is
  resolved against promotion. **No winner switch — `sma100_filter` stands.**
  No campaign/tax/dashboard change (dataset unchanged; dashboard retired
  per owner ruling 22:54). Status board + §16.1/§16.5 + ledger updated.
- **Research only — not financial advice.**

### 2026-12-21 23:34 AEDT — Live-section dashboard mentions removed; 15-min intraday fetch added to the refresh workflow (refs #1)

- **Owner correction:** the retired-dashboard notice in the TLDR still
  named `results/dashboard.html`; the owner directed its removal ("the
  HTML report doesn't exist anymore"). The TLDR paragraph, the §2
  retired-version clause and the §13 browsable bullet are removed — the
  live report no longer references the dashboard anywhere. Historical
  experiment-log entries keep their mentions (append-only history). The
  committed `results/dashboard.html` and `make_dashboard.py` remain in
  the repo as frozen files.
- **Owner instruction:** dataset refreshes now also fetch 15-minute
  intraday BTC-AUD data. New `research/strategy-lab/fetch_intraday.py`
  (Yahoo chart API, interval=15m, range=60d — Yahoo's maximum for 15m
  bars; query1→query2 host fallback) merges into
  `research/strategy-lab/data/btc-aud-15m.json` (UTC ISO timestamps,
  dedupe-by-timestamp, newest fetch wins). Deep 15-min history is not
  retrievable from the feed, so intraday depth accumulates forward from
  2026-12-21. First fetch run 2026-12-21 23:32 AEDT: 5,707 bars,
  2026-10-23T00:00Z → 2026-12-21T12:32Z (trailing bar in progress).
- AGENTS.md quick-reference + workflow step 1, the skill's data-refresh
  note, and the cycle-3 ledger item updated so the 2026-12-22 refresh
  tick runs both fetches.
- **Research only — not financial advice.**

### 2026-12-21 23:58 AEDT — cycle-3 item-2 gate rechecked (still not met); 12-20 feed close recovered

- No campaign run this tick; `results/campaign.json` unchanged (campaign
  #4, 37-entry pool) — the §1/§2/TLDR tables remain the true rankings.
- Read-only daily-feed probe (~12:53 UTC): the 2026-12-20 close has
  **recovered** on the live feed (71,785.67; was `None` at the 15:01
  check). The one-day 12-20 gap recorded as a risk for the 2026-12-22
  fetch will NOT occur; instead the fetch will replace the frozen
  dataset's 12-20 mid-day snapshot (71,709.30) with the completed bar
  (71,785.67) — record that revision explicitly at fetch time. The
  2026-12-21 bar is still in progress (69,556.89; completes 2026-12-22
  00:00 UTC = 11:00 AEDT), so the gate remains NOT met and the refresh
  stays deferred per the same-day rule; ledger gate_check updated.
- Recovered and committed (`1c2da85`) the 23:34 session's
  complete-but-uncommitted REPORT.md edits (live-section dashboard
  mentions removed; intraday-fetch log entry). Claims verified before
  landing: `data/btc-aud-15m.json` holds 5,707 bars as logged.
- **Research only — not financial advice.**

### 2026-12-22 01:50 AEDT — cycle-3 item-2 gate rechecked (still not met); metrics/report tooling landed (refs #1, #3)

- No campaign run this tick; `results/campaign.json` unchanged (campaign
  #4, 37-entry pool) — the §1/§2/TLDR tables remain the true rankings.
- Read-only daily-feed probe (~14:47 UTC): the 2026-12-21 daily bar is
  **still in progress** (68,923.55; completes 2026-12-22 00:00 UTC =
  **11:00 AEDT**), so the earliest useful fetch is 11:00 AEDT today,
  not 01:45. Gate remains NOT met; the refresh stays deferred per the
  same-day rule; ledger gate_check updated. The 2026-12-20 close is
  corroborated on the feed (71,785.67) — the recovered-bar revision
  recorded at the 23:58 check stands for the 11:00 AEDT fetch.
- Landed the prior session's complete-but-uncommitted tooling
  (`6288608`, refs #3): `build_metrics.py` (rebuilds
  `results/metrics.json` from committed inputs, prints a drift report),
  `build_report.py` (gated one-shot migration to the concise 12-section
  layout — **not run**; issue #3 stays open), additive history.jsonl
  schema v2 in `campaign.py`. Verified before landing: all three
  compile; `build_metrics.py` runs clean (pool 37, winner sma100_filter,
  strict-tail RA 50.42, no drift vs campaign #4).
- **Research only — not financial advice.**

### 2026-12-22 03:30 AEDT — cycle-3 item-2 gate rechecked (6th; still not met); pre-gate cadence recorded

- No campaign run this tick; `results/campaign.json` unchanged (campaign
  #4, 37-entry pool) — the §1/§2/TLDR tables remain the true rankings.
- Read-only daily-feed probe (16:31 UTC, query2 host with UA header;
  query1 rate-limited): the 2026-12-21 daily bar is **still in progress**
  (69,574.66; completes 2026-12-22 00:00 UTC = **11:00 AEDT**). The
  2026-12-20 close remains corroborated (71,785.67) — the recovered-bar
  revision stands for the eventual fetch. Gate NOT met; refresh deferred
  per the same-day rule; ledger gate_check updated.
- Governance: the gate is now time-determined until 11:00 AEDT, so the
  ledger records a pre-gate tick cadence — ticks before 11:00 AEDT do
  not re-probe or commit unless an anomaly appears (12-20 close reverts
  to None; 12-21 bar unexpectedly completed/corrupted). The first tick
  at or after 11:00 AEDT runs the full item-2 refresh: both fetchers,
  one campaign run (pool 37 → 38, combo flagged as a leaderboard fact),
  strict-tail re-validation of the pre-specified FINAL pool, tax
  overlay, report update.
- **Research only — not financial advice.**
