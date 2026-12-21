#!/usr/bin/env python3
"""One-shot migration: restructure REPORT.md to the concise 12-section layout
(owner-approved 2026-12-21; issue #3).

REQUIRES the pre-restructure REPORT.md (2,650 lines @ d891b76). It reads that
file, locates every region by heading anchor, extracts every data table
verbatim by line range (nothing is retyped), collapses the narrative
experiment log to one line per run, and writes the new report.

Assertions before any write:
  * every region anchor resolves, in order;
  * the cut region (visual scoreboard) contains the mermaid timeline + bars;
  * exactly 39 tables exist; 5 (scoreboard) cut, 34 kept;
  * per-region table counts match the manifest;
  * every kept table appears EXACTLY once in the output; no cut table appears;
  * every carried-over block appears verbatim; no @@TOKEN@@ survives.

Read-only on results/*.json. Run from anywhere:
  python research/strategy-lab/build_report.py
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT = HERE / "REPORT.md"

SPAN_ORDER = ["10y", "5y", "3y", "1y"]


def die(msg: str) -> None:
    print(f"FATAL: {msg}")
    sys.exit(1)


def now_local() -> tuple[str, str]:
    local = datetime.now(timezone.utc).astimezone()
    off = (local.utcoffset() or timedelta(0)).total_seconds() / 3600
    label = {11.0: "AEDT", 10.0: "AEST"}.get(off, f"UTC{off:+g}")
    return local.strftime("%Y-%m-%d %H:%M"), label


# ------------------------------------------------- after-tax top-10 tables
# Owner direction (issue #4, 2026-12-22): the five top-10 tables (TLDR +
# per-span x4) order by after-tax gain and show pre-tax / after-tax final
# values, each marked vs the 10,000 start with the existing green-up /
# red-down convention. After-tax = final_aud_after_tax_realised from
# campaign_tax.json -- the same source as section 8, whose tables already
# carry both figures and are left untouched. Membership stays the pre-tax
# top 10; only the order changes.
TAX = json.loads((HERE / "results" / "campaign_tax.json")
                 .read_text(encoding="utf-8"))["spans"]
SPAN_WORD = {"10 years": "10y", "5 years": "5y", "3 years": "3y", "1 year": "1y"}
_UP, _DOWN = "\U0001F7E2 \u25B2", "\U0001F534 \u25BC"


def _fmt_val(v):
    return (_UP if v > 10000 else _DOWN) + f" {v:,.0f}"


def _pre_of(cell):
    return float(re.sub(r"[^0-9.]", "", cell))


def _find_strategy(cell, span):
    hits = [k for k in TAX[span]
            if re.search(r"(?<![A-Za-z0-9_])" + re.escape(k) + r"(?![A-Za-z0-9_])", cell)]
    if len(hits) == 1:
        return hits[0]
    if not hits and "buy & hold" in cell:   # benchmark footnote rows spell it out
        return "buy_hold"
    die(f"strategy match {hits!r} in {cell!r} (span {span})")


def _final_cell(cell, pre, post):
    txt = f"{_fmt_val(pre)} / {_fmt_val(post)}"
    return f"*{txt}*" if cell.strip().startswith("*") else txt


def _transform_top10(tbl, span):
    """Raw top-10 table text -> re-ordered, annotated text. span=None reads
    the Span column (TLDR table); otherwise a fixed span (per-span tables).
    Every ranked row's pre-tax figure must match campaign_tax.json, else die.
    """
    lines = [l for l in tbl.strip().split("\n") if l.strip().startswith("|")]
    if len(lines) < 4:
        die("table too short to transform")
    header = [c.strip() for c in lines[0].strip().strip("|").split("|")]
    ni = header.index("#")
    si = next(i for i, h in enumerate(header) if h.startswith("Strategy"))
    finals = [i for i, h in enumerate(header)
              if h in ("Final value (AUD)", "Final AUD")]
    if len(finals) != 1:
        die(f"expected one final-value column, got {finals}")
    fi = finals[0]
    spi = header.index("Span") if span is None else None
    ranked, foot = [], None
    for ln in lines[2:]:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if cells[ni].isdigit():
            ranked.append(cells)
        elif cells[ni] == "\u2014":          # unranked benchmark footnote row
            if foot is not None:
                die("two footnote rows in one table")
            foot = cells
        else:
            die(f"unparsable row: {ln[:70]!r}")
    if len(ranked) != 10:
        die(f"expected 10 ranked rows, got {len(ranked)}")
    recs = []
    for cells in ranked:
        sp = SPAN_WORD[cells[spi]] if span is None else span
        strat = _find_strategy(cells[si], sp)
        e = TAX[sp].get(strat)
        if e is None:
            die(f"{strat} missing from tax data for {sp}")
        pre = _pre_of(cells[fi])
        if round(pre) != round(e["final_aud"]):
            die(f"pre-tax mismatch {strat}/{sp}: table {pre:,.0f} vs tax {e['final_aud']:,.2f}")
        recs.append((e["final_aud_after_tax_realised"], pre, cells))
    recs.sort(key=lambda r: -r[0])           # order by after-tax gain, desc
    new = [lines[0], lines[1]]
    for i, (post, pre, cells) in enumerate(recs):
        cells[ni] = str(i + 1)
        cells[fi] = _final_cell(cells[fi], pre, post)
        new.append("| " + " | ".join(cells) + " |")
    if foot is not None:
        if span is None:
            die("footnote row in a span-column table")
        strat = _find_strategy(foot[si], span)
        e = TAX[span][strat]
        pre = _pre_of(foot[fi])
        if round(pre) != round(e["final_aud"]):
            die(f"footnote pre-tax mismatch {strat}/{span}: {pre:,.0f} vs {e['final_aud']:,.2f}")
        foot[fi] = _final_cell(foot[fi], pre, e["final_aud_after_tax_realised"])
        new.append("| " + " | ".join(foot) + " |")
    return "\n".join(new)


# ---------------------------------------------------------------- regions

def find(lines, pred, start=0, tag=""):
    for i in range(start, len(lines)):
        if pred(lines[i]):
            return i
    die(f"anchor not found: {tag}")


def contains(s):
    return lambda line: s in line


def main():
    raw = REPORT.read_text(encoding="utf-8")
    lines = raw.split("\n")
    if len(lines) < 2000:
        die(f"REPORT.md is only {len(lines)} lines — is this the pre-restructure file?")

    i_model = find(lines, contains("**Model (fixed):**"), 0, "model box")
    i_scope = find(lines, contains("**Scope:**"), i_model, "scope")
    i_tz = find(lines, contains("**Timezone:**"), 0, "timezone note")
    i_tldr = find(lines, contains("TLDR"), i_scope, "TLDR block")
    i_score = find(lines, contains("Visual scoreboard"), i_tldr, "scoreboard")
    i_census = find(lines, contains("Verdict census"), i_score, "census")
    i_s1 = find(lines, lambda l: re.match(r"^## 1\.", l), i_census, "old §1")
    s_idx = {}
    for n in range(2, 17):
        s_idx[n] = find(lines, lambda l, n=n: re.match(rf"^## {n}\.", l),
                        s_idx.get(n - 1, i_s1) + 1 if n > 2 else i_s1, f"old §{n}")
    # sections are ordered; re-walk to keep them monotonic
    prev = i_s1
    for n in range(2, 17):
        i = find(lines, lambda l, n=n: re.match(rf"^## {n}\.", l), prev + 1, f"old §{n}")
        s_idx[n] = i
        prev = i
    i_log = find(lines, lambda l: re.match(r"^##.*[Ee]xperiment log", l), prev + 1,
                 "experiment log")

    print(f"regions: model={i_model+1} scope={i_scope+1} tz={i_tz+1} tldr={i_tldr+1} "
          f"score={i_score+1} census={i_census+1} s1={i_s1+1} log={i_log+1} "
          f"(file {len(lines)} lines)")

    # cut region sanity: must contain the mermaid timeline and bar glyphs
    score_region = "\n".join(lines[i_score:i_census])
    if "```mermaid" not in score_region:
        die("scoreboard region has no mermaid block — wrong region?")
    if "█" not in score_region:
        die("scoreboard region has no bar glyphs — wrong region?")

    # carried-over blocks (verbatim)
    def block(a, b):
        t = "\n".join(lines[a:b]).rstrip()
        return t

    tldr_block = block(i_tldr, i_score)
    if tldr_block.startswith("## "):
        tldr_block = "###" + tldr_block[2:]  # demote the carried-over H2 under §3
    census_block = block(i_census, i_s1)
    s1_block = block(i_s1 + 1, s_idx[2])
    def para(i):  # anchor line + continuation lines until a blank line
        j = i
        while j < len(lines) and lines[j].strip():
            j += 1
        return "\n".join(lines[i:j])

    model_block = para(i_model)
    scope_block = para(i_scope)
    tz_line = lines[i_tz]

    # ---------------------------------------------------------------- tables
    tables = []  # (start, end_exclusive, text)
    i = 0
    while i < len(lines):
        if lines[i].startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            tables.append((i, j, "\n".join(lines[i:j])))
            i = j
        else:
            i += 1
    if len(tables) != 39:
        die(f"expected 39 tables, found {len(tables)}")

    cut = [t for t in tables if i_score <= t[0] < i_census]
    kept = [t for t in tables if not (i_score <= t[0] < i_census)]
    if len(cut) != 5 or len(kept) != 34:
        die(f"table split wrong: cut={len(cut)} kept={len(kept)} (want 5/34)")

    def tables_in(a, b):
        return [t[2] for t in tables if a <= t[0] < b]

    def expect(seq, n, tag):
        if len(seq) != n:
            die(f"{tag}: expected {n} tables, found {len(seq)}")
        return seq

    span_top = expect(tables_in(s_idx[2], s_idx[3]), 4, "§2 per-span top-10")
    dca = expect(tables_in(s_idx[3], s_idx[4]), 1, "§3 DCA")[0]
    oos = expect(tables_in(s_idx[5], s_idx[6]), 1, "§5 OOS guard")[0]
    sweep = expect(tables_in(s_idx[10], s_idx[11]), 2, "§10 sweep")
    cust = expect(tables_in(s_idx[11], s_idx[12]), 6, "§11 invented")
    win = expect(tables_in(s_idx[12], s_idx[13]), 3, "§12 winner")
    tax = expect(tables_in(s_idx[13], s_idx[14]), 2, "§13 tax")
    c2 = expect(tables_in(s_idx[14], s_idx[15]), 6, "§14 cycle-2")
    c3 = expect(tables_in(s_idx[15], s_idx[16]), 1, "§15 cycle-3")[0]
    c4 = expect(tables_in(s_idx[16], i_log), 4, "§16 cycle-4")
    if tables_in(i_log, len(lines)):
        die("tables found inside the experiment log — handle manually")
    if len(tables_in(i_tldr, i_score)) != 1:
        die("TLDR block table count != 1")
    if len(tables_in(i_census, i_s1)) != 1:
        die("census block table count != 1")
    if len(tables_in(i_s1, s_idx[2])) != 2:
        die("old §1 block table count != 2 (best-by-span + consistency)")

    # ---------------------------------------------------------------- log
    DROP = [r"user approved push", r"presentation:", r"verification \+ consistency",
            r"table[-\s]?freshness", r"arithmetic", r"after-tax toggle", r"dashboard opens",
            r"visual overhaul", r"dashboard retired", r"loop health check"]
    KEEP = [
        (r"campaign #1", "7d7cd72"), (r"campaign #2", "9143e3b"),
        (r"campaign #3", "6d660b7"), (r"campaign #4", "6bfd263"),
        (r"sweep s1", "21cfae6"),
        (r"custom #1", "ab39834"), (r"custom #2", "daa4d39"),
        (r"custom #3", "415a478"), (r"custom #4", "005f5a9"),
        (r"custom #5", "a058331"),
        (r"final:", "a1ef05a"), (r"tax overlay", "f22a2c3"),
        (r"param(?:eter)? sensitivity", "5547d6e"), (r"cost sensitivity", "10e627f"),
        (r"wf-protocol", "728dd98"), (r"combo", "69a5581"),
        (r"wf-lens", "53d059b"),
        (r"follow-up", "1d55fbb"), (r"gate check", "d785e67"),
        (r"gate recheck", "d891b76"),
        (r"weekday gate", "b231078"), (r"vol-regime", "5a4603f"),
        (r"re-entry", "a2f7dc5"), (r"weekly(?: trend)? confirmation", "de14a2f"),
        (r"intraday", "ccf964f"),
    ]
    entries = []  # (date, time, title)
    for ln in lines[i_log + 1:]:
        m = re.match(r"^#{2,3} (.+)$", ln)
        if not m:
            continue
        title = m.group(1)
        dm = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) AEDT\s*[—–-]\s*(.*)", title)
        if dm:
            entries.append((dm.group(1), dm.group(2), dm.group(3)))
        else:
            entries.append((None, None, title))
    if len(entries) < 33:
        die(f"only {len(entries)} log entries parsed (want >= 33)")

    now, label = now_local()
    keep_hits = {p: 0 for p, _ in KEEP}
    drop_hits = {p: 0 for p in DROP}
    log_lines, dropped, warned = [], 0, []
    for date, time, title in entries:
        low = title.lower()
        if any(re.search(p, low) for p in DROP):
            dropped += 1
            for p in DROP:
                if re.search(p, low):
                    drop_hits[p] += 1
            continue
        commit = None
        for p, c in KEEP:
            if re.search(p, low):
                commit = c
                keep_hits[p] += 1
                break
        if commit is None:
            warned.append(title)
            commit = "(see git log)"
        stamp = f"**{date} {time}** — " if date else ""
        log_lines.append(f"- {stamp}{title} — `{commit}`")
    log_lines.append(
        f"- **{now} {label}** — Report restructured to the 12-section layout "
        f"(issue #3); metrics persisted to `results/metrics.json` — see git log")
    for p, n in keep_hits.items():
        if n == 0:
            warned.append(f"KEEP pattern never matched: {p}")
    for p, n in drop_hits.items():
        if n == 0:
            warned.append(f"DROP pattern never matched: {p}")

    # ---------------------------------------------------------------- template
    TEMPLATE = r"""# BTC-AUD Strategy Lab — Report

@@TZ@@

## 1. Model & scope

@@MODEL@@

@@SCOPE@@

## 2. Status board

- **Winner: `sma100_filter`** — long when close > 100-day SMA, else cash. 10y 1,060,145 AUD (+10,501%, maxDD −66.1%); strict 10y-tail RA 50.42; consistency rank #2 of 37 (mean 3.25; per-span 2/4/4/3; #1 is the OOS-rejected `asymmetric_trend_exit`, 2.75). No winner switch at any point (cycles 2–4).
- **Cycles 2–4 complete.** 17 pre-specified items: 4 🟢 confirmed/robust · 1 🟢 cost-robust · 2 🟡 flagged · 1 ⚪ pending (data-refresh gate) · 9 🔴 rejected. Full census in §4.
- **Data gate:** cycle-3 item 2 ⚪ pending — the 2026-12-21 daily bar completes **2026-12-22 11:00 AEDT** (UTC day boundary); that is the earliest useful fetch, and pre-gate ticks stay silent. 6th recheck 2026-12-22 03:30 AEDT (`7b9df5a`): 12-21 bar still in progress at 69,574.66 — not met. Feed's 2026-12-20 close corroborated at **71,785.67** vs the frozen dataset's mid-day partial 71,709.30 (+0.11%) — reconcile against 71,785.67 at refresh.
- **Dataset:** 3,653 daily BTC-AUD bars, 2016-12-20 → 2026-12-20 (fetched 2026-12-20 22:00 AEDT). Intraday: 5,707 × 15-min bars, 2026-10-23 → 2026-12-21 (`data/btc-aud-15m.json`, rolling 60-day merge — Yahoo caps 15m history; not usable under the frozen daily-close model without a separate labelled harness).
- **Metrics persisted:** `results/metrics.json` (rebuilt any time by `build_metrics.py` from committed inputs; prints a drift report vs the previous snapshot). `results/history.jsonl` schema v2 adds dataset fingerprint + winner risk/turnover detail (additive; v1 rows unchanged).
- **Last updated:** @@NOW@@ @@LABEL@@

## 3. Headline results

@@TLDR@@

## 4. Consistency & verdicts

@@S1@@

@@CENSUS@@

### Item-level census (cycles 2–4 + invented strategies)

| Item | Hypothesis (one line) | Verdict | Key number |
| --- | --- | --- | --- |
| Invented #1 `regime_gated_donchian` | ATR-percentile regime gate on Donchian breakouts improves tails | 🔴 REJECT (1/4) | Highest 10y custom (306,649 AUD) yet rejected; gate blocked 197/346 breakouts |
| Invented #2 `momentum_trend_hybrid` | Momentum + trend agreement beats either alone | 🟢 KEEP (4/4) | 4/4 strict-tail OOS wins vs `tsmom_252` |
| Invented #3 `drawdown_scaled_sizing` | Scaling size down in drawdown cuts DD without killing return | 🟢 KEEP (4/4) | 10y maxDD −75.0% → −55.1% |
| Invented #4 `calendar_seasonality` | Month-of-year effects are tradable | 🔴 REJECT (0/4, null) | 0/4 tails |
| Invented #5 `asymmetric_trend_exit` | Asymmetric exit beats symmetric | 🔴 REJECT (2/4) | Widest 10y-tail win (+99.3% vs +41.6%; RA 85.05 vs 20.49) yet 2/4 < 3/4 |
| Custom #6 `combo_filter_x_ddscaling` | Filter (whether) × sizing (how much) combine | 🔴 REJECT | Tail RA 30.15 < 40.3 falsifier; maxDD clause passed (−37.1% vs −66.1%) |
| C2-1 `data_refresh_campaign_diff` | Campaign-4 rankings survive the data refresh | 🟢 CONFIRMED | Refresh-surviving conclusions are the trustworthy ones |
| C2-2 `winner_param_sensitivity` | SMA window 100 is not a knife-edge | 🟢 ROBUST | Neighbour RAs 43.80/49.04/56.39/26.15, mean 43.84 ≥ 25.2 |
| C2-3 `winner_cost_sensitivity` | Winner survives higher fees | 🟢 COST-ROBUST | Holds at 1.0%/side (labelled deviation) |
| C2-4 `winner_wf_protocol_robustness` | Winner choice is WF-protocol invariant | 🟡 PROTOCOL-SENSITIVE | Monthly / train-730d protocol shifts the pick |
| C2-5 `combo_filter_x_ddscaling` | (same item as custom #6, run under cycle 2) | 🔴 REJECT | See custom #6 row |
| C3-1 `wf_lens_diagnostic` | WF selection-frequency lens is diagnostic, not a bug | 🟡 LENS-DISMISSIVE | Harness reproduces argmax-train-RA in 36/36 windows |
| C3-2 `data_refresh_revalidation` | Winner holds on refreshed data | ⚪ PENDING | Gate: earliest useful fetch 2026-12-22 AEDT |
| C4-1 `weekday_bar_shape` | Weekday-of-week entry gate | 🟡 KEEP-FLAGGED → **NOT PROMOTED** | 3/4 tail wins; follow-up validation closed promotion (`1d55fbb`) |
| C4-2 `vol_regime_sizing` | Vol-regime sizing beats baseline | 🔴 REJECT | Trades 895/846/503 vs guard 139.2; give-up 463,472.69 AUD |
| C4-3 `reentry_recovery` | Re-entry rules recover skipped winners for free | 🔴 REJECT | 30 skipped baseline entries net +473.74%; give-up 271,679 AUD |
| C4-4 `weekly_confirmation` | Weekly trend gate improves consistency | 🔴 REJECT | 0/4 tail wins, both variants; deferred entries were net winners |

**No winner switch occurred at any point.** The phase-level census above is the search-space ledger's own `result.verdict` record; this table adds the item-level detail.

## 5. Winner evidence

**`sma100_filter`** — long when close > 100-day SMA, else cash. Identified by walk-forward over 36 quarterly windows (2017-12-20 → 2026-11-02; train 365d → trade next 90d; fresh 10,000 AUD per window), executed 2026-12-20 19:33 AEDT on 3,652 bars (fetched 12:53 AEDT). The candidate pool was committed to the ledger at 19:23 AEDT — **before** the run — so the top-3 narrowing cannot be post-hoc; the discretionary swap clause was not exercised. (The campaign/tax dataset carries one more bar: 3,653, fetched 22:00 AEDT — both fingerprints are real; cite both.)

Per-span results vs buy & hold:

@@WIN_PERSPAN@@

Walk-forward selection lenses (risk-adjusted meta vs static best vs naive):

@@WIN_WF@@

Pre-specified candidate pool (strict-tail RAs, fixed before the run):

@@WIN_POOL@@

Robustness: parameter sensitivity ROBUST (§6 cycle-2 table below), cost-robust to 1.0%/side, WF-protocol-sensitive (flagged — the monthly/train-730d protocol shifts the pick; the strict-tail lens does not). `st_20_4.0` is the documented alternative (WF selection-frequency lens would name it; §6 cycle-3).

## 6. Research cycles 2–4

Pre-specified items only; no re-tuning; falsifiers fixed before runs. Verdicts in §4.

### Cycle 2 — winner robustness (complete)

Parameter sensitivity (windows {70, 85, 100, 115, 130}) — **ROBUST**:

@@C2_PARAM@@

Cost sensitivity (0.3% / 0.5% / 1.0% per side; the 0.3%/1.0% tiers are a **labelled deviation** from the frozen 0.5%) — **COST-ROBUST**:

@@C2_COST@@

WF-protocol robustness (monthly rebalance; train-730d) — **PROTOCOL-SENSITIVE (flagged)**:

@@C2_WF_A@@

@@C2_WF_B@@

Combo hypothesis `combo_filter_x_ddscaling` (custom #6) — **REJECT**. Full span:

@@C2_COMBO_FULL@@

Strict-tail OOS:

@@C2_COMBO_TAIL@@

Falsifier check (RA < 40.3 = 0.8 × 50.4 → reject; maxDD must improve vs −66.1%):

@@C2_FALSIFIER@@

Cycle-2 conclusion:

@@C2_CONCL@@

### Cycle 3 — WF lens + data gate

WF selection-frequency diagnostic — **LENS-DISMISSIVE** (no bug: the harness reproduces argmax-train-RA in 36/36 windows; `st_20_4.0` picks cluster in 3 blocks [12, 5, 1], top-2 blocks 94.4%, lag-1 autocorrelation 0.77; OOS hit rate 14/36 = 0.389 vs 0.333 chance; selected mean OOS +11.98% < own pool mean +12.33%):

@@C3_LENS@@

Data-refresh revalidation — ⚪ **PENDING**; gate: earliest useful fetch 2026-12-22 AEDT (§11).

### Cycle 4 — new hypotheses (complete; none promoted)

Item 1 weekday bar-shape gate — 🟡 KEEP-FLAGGED (3/4 tail wins) → **NOT PROMOTED** after the clean head/tail follow-up (`1d55fbb`):

@@C4_WEEKDAY@@

Item 2 vol-regime sizing — 🔴 REJECT (trade-count guard 1.2 × 116 = 139.2; variants ran 895/846/503 trades; upside give-up 463,472.69 AUD):

@@C4_VOL@@

Item 3 re-entry/recovery — 🔴 REJECT. Re-entry gates are tail-shaping devices, not free alpha: the 30 skipped baseline entries were net winners (+473.74%; give-up 271,679 AUD → 788,465 vs 1,060,145); `newhigh20` raised strict-tail RA (85.72 vs 51.00) but gave up 297,578 AUD full-span:

@@C4_REENTRY@@

Item 4 weekly trend confirmation — 🔴 REJECT (0/4 both variants; ~45% of the 10y final given up; the deferred baseline entries were net winners — 37 skipped, mean +8.52%; 33 skipped, mean +9.70%):

@@C4_WEEKLY@@

## 7. Evidence base

Supporting tables, verbatim. Selection-bias note: ~540 scored configurations (32 strategies × 4 spans + 150 stop variants + 32 DCA configs + 226 sweep configs) — single-span wins are hypotheses; only cross-span, OOS-surviving results are evidence.

### 7.1 Per-span top 10 (campaign #4, 37-entry pool)

@@SPAN_10Y@@

@@SPAN_5Y@@

@@SPAN_3Y@@

@@SPAN_1Y@@

### 7.2 Systematic sweep (226 configs × 12 families; `sweep.py`, commit `21cfae6`)

In-sample full-span leaders (selection-biased — hypotheses only; the 5y pool #1 is the OOS-rejected `asymmetric_trend_exit`, a leaderboard fact not evidence; the 1y leader `rsi_21_20` has 3 trades and its family fails the OOS test):

@@SWEEP_LEAD@@

OOS validation (rank on the 70% head, score on the untouched 30% tail; strict test — 10y tail, B&H +11.6%: **6/12 families beat it**; best survivor `sma100_filter` +69.5% / maxDD −38.3%; bear-tail "wins" are mostly capital preservation, and `trailing_stop`'s are vacuous — zero exposure days, `oos_final_aud` exactly 10,000.0):

@@SWEEP_OOS@@

### 7.3 Invented strategies (custom #1–#5) and custom #6

Verdicts (falsifiers pre-specified; ≥3/4 strict-tail OOS wins to keep):

@@CUSTOM_VERD@@

Full-span results:

@@CUSTOM_FULL@@

OOS tails:

@@CUSTOM_TAIL@@

Best custom per span:

@@CUSTOM_BEST@@

Read: leaderboard ≠ evidence — `regime_gated_donchian` posted the highest 10y absolute return of any custom (306,649 AUD) and was rejected; its ATR-percentile gate blocked 197 of 346 breakouts. `asymmetric_trend_exit` is the sharpest near-miss (widest 10y-tail win, best raw 10y figure 710,742 AUD) yet rejected 2/4 < 3/4. The two KEEPs (`momentum_trend_hybrid`, `drawdown_scaled_sizing`) feed the final identification phase. `drawdown_scaled_sizing` registry values (campaign #4: 229,604 / 10,776 / 11,746 / 6,946) govern; its own custom run quoted 230,563-era figures.

### 7.4 DCA allocation rules

@@DCA@@

Bull regimes favour early deployment; bear/range favour buying weakness (1y: every DCA variant beat lump sum by 9.5–18.4pp). `trend_filter` is the worst DCA rule in every span. Cadence barely matters (1y finals within 1.6%, 10y within 6.3%) — **the allocation rule matters, the cadence does not**.

### 7.5 Stop-loss overlays (180 variants: 6 stops × 30 signal families)

- **10y:** only 14/180 beat base on final AUD; 12/180 improved max DD. `supertrend_20_3` + fixed 15/20% is *identical* to no-stop; its fixed 10% costs 14.7% (1,110,997 vs 1,303,013). Fixed stops on `sma100_filter` never trip (all three identical to base, 1,060,145); trailing variants range +3.4% (25%) to −41.9% (15%).
- **5y:** 38/180 beat base; best signal overlays `tsmom_252__fixed10` (25,044 vs 23,324 base; DD −49.1 vs −52.8) and `donchian_100_50__fixed10` (23,932; DD −29.9 vs −31.2).
- **3y/1y:** 46–48/180 beat base.
- **Verdict:** a 10% fixed stop is cheap insurance on *momentum* strategies in range-bound regimes; redundant-to-harmful on ATR-based trend filters. Only one stop turned a losing family positive: 1y `sma200_filter__trail15` −2.7% → +1.2%.

### 7.6 Out-of-sample selection guard (70/30 per span)

Best in-sample per family scored on the untouched 30% tail:

@@OOS@@

Leaderboards from a fixed grid are partly luck; only OOS-surviving picks are evidence.

## 8. After-tax results

Basis: AU CGT **47% flat** (45% top marginal + 2% Medicare levy); **no CGT discount**, per owner direction — disclosure: the 50% discount for >12-month assets remains law until 1 July 2027, then the Treasury Laws Amendment (Tax Reform No. 1) Act 2026 replaces it with cost-base indexation + a 30% minimum tax, with a **deemed sale on 30 June 2027** (first return affected 2027–28; no crypto carve-out) — applying 0% across 2016–2026 is conservative. Taxable event: each sale; cost base **FIFO** (ATO default); buy fees join cost base, sell fees reduce proceeds; **Australian financial years** (1 Jul – 30 Jun); losses net and carry forward indefinitely; tax paid out of cash at each FY-end (if short, BTC is sold and that gain taxed the same year, solved to a fixed point); position **deemed sold** at window end; **no Bitcoin network fees** (0.0001 BTC ≈ 7 AUD would only arise on withdrawal, which this lab never does). A record-keeping aid, **not tax advice**.

10y leaderboard flip (pre-tax → after tax):

@@TAX_FLIP@@

- **Buy & hold: #7 pre-tax → #1 after tax** (349,268 vs best trader 220,829). **`supertrend_20_3`: #1 pre-tax → #2 after tax** (tax paid in 8 of 10 FYs).
- **Gap flips sign:** pre-tax the best trader beat B&H 2.01×; after tax B&H beats the best trader 1.58×.
- **Turnover is the tax-efficiency variable:** `donchian_100_50` (26 trades) keeps 176,419 of 860,179; `vol_target_20` (782 trades) keeps 107,270 of 398,749.

Shorter windows (B&H raw returns: 5y +8.2%, 3y +11.6%, 1y −45.9%):

@@TAX_SHORT@@

Verification: the overlay is equivalent to the canonical engine at 0% tax; B&H 10y hand-computed `647,259 − 0.47 × (647,259 × 0.995 − 10,000) = 349,268.33 AUD`; a double-counting bug in `tax_engine.py` was found and fixed 2026-12-21 and **148 runs recomputed** (largest unpaid liability 0.03 AUD). Deferral beats rate shopping; loss harvesting works; buy & hold is structurally the most tax-efficient. The 2027 indexation + 30% minimum-tax regime with deemed sale is **not modelled**.

## 9. Risks & caveats

- **One asset, one pair, one decade.** A single BTC-AUD series; no regime outside it is represented.
- **Multiple comparisons.** ≈540 scored configurations; the 10y full-span leaderboard is selection-biased by construction. Only cross-span-consistent, OOS-surviving results are treated as evidence here.
- **Idealised execution.** Same-day close fills, no slippage/spread, no intraday risk modelling; the 15-min intraday set exists but cannot feed the frozen daily-close model without a separate labelled harness.
- **WF-lens caveat.** The selection-frequency lens is dismissive of a harness bug (36/36 reproduction) but a frequency reading would name `st_20_4.0`, not the winner (§5); the strict-tail RA lens does not.
- **The strict tail is one ~3-year window** (2023-12-20 → 2026-12-20); bear-tail "beats" of a −33% to −55% benchmark are mostly capital preservation, not alpha.
- **Fee-tier sensitivity** beyond the tested 0.3–1.0%/side is unmodelled; the winner is cost-robust within it.
- **Survivorship of the idea space.** Families that failed were dropped from the pool; the pool itself was pre-specified, but the space around it was not exhaustively enumerated.
- **Research only — not financial advice.** `bot/live.py` stays a stub; nothing here can place a real order. The default-strategy question is the owner's call.

## 10. Recommendation

1. **Primary signal: `sma100_filter` or `donchian_100_50`** — `donchian_100_50` best 5y (+134.9%), shallowest leader 10y DD (−48.6%); the sweep reinforces `sma100_filter` (+69.5% strict-tail, maxDD −38.3%).
2. **Keep `donchian_55_20` (current default) as the secondary.**
3. **Bear-regime posture:** prefer configurations that can sit in cash — flat-when-broken rules preserved 108% of capital in 1y vs buy & hold 54%.
4. **DCA block: use `value_avg`, drop the trend filter.**
5. **Stops: 10% fixed on momentum is cheap insurance; don't add stops to ATR-based filters.**
6. **Do not promote any single-span winner to the live/paper default** — require cross-span consistency + a walk-forward pass. (No single-span winner was promoted in cycles 2–4; the weekday gate was flagged then NOT PROMOTED.)

## 11. Open items

- [ ] **Data-refresh gate (cycle-3 item 2):** earliest useful fetch **2026-12-22 11:00 AEDT** (the 2026-12-21 UTC bar completes then) — fetch daily + 15-min intraday, snapshot the dataset per the cycle-2 data policy, re-run `campaign.py` exactly once, recompute the pre-specified FINAL pool's strict-tail RAs and per-span rankings; confirm the winner holds on the new bar or flag any change explicitly. Reconcile 2026-12-20 against the finalised **71,785.67** (+0.11% vs the frozen partial 71,709.30) and log the revision.
- [ ] Fee-tier sensitivity sweep (0.1% / 0.25% / 0.5%) for the top 5.
- [ ] Test `trailing_stop_30`'s 3y win against a re-entrant variant.
- [x] Exhaustive parameter sweep (226 configs × 12 families) — done 2026-12-20 (§7.2).
- [x] Invented custom strategies — 6/6 evaluated; `program.custom_queue` exhausted (§7.3).
- [x] Walk-forward identification of the winner — done 2026-12-20 (§5).

## 12. Experiment log

One line per research run: date (AEDT) — what — verdict — commit. Process entries (tooling, dashboards, health checks) are omitted from the restructure; they remain in git history, and the full narrative record is the pre-restructure report (`git show d891b76:research/strategy-lab/REPORT.md`). **Future ticks: append exactly one line here.**

@@LOG@@
"""

    out = TEMPLATE
    subs = {
        "@@TZ@@": tz_line, "@@MODEL@@": model_block, "@@SCOPE@@": scope_block,
        "@@NOW@@": now, "@@LABEL@@": label,
        "@@TLDR@@": tldr_block, "@@S1@@": s1_block, "@@CENSUS@@": census_block,
        "@@WIN_PERSPAN@@": win[0], "@@WIN_WF@@": win[1], "@@WIN_POOL@@": win[2],
        "@@C2_PARAM@@": c2[0], "@@C2_COST@@": c2[1],
        "@@C2_WF_A@@": c2[2], "@@C2_WF_B@@": c2[3],
        "@@C2_COMBO_FULL@@": cust[4], "@@C2_COMBO_TAIL@@": cust[5],
        "@@C2_FALSIFIER@@": c2[4], "@@C2_CONCL@@": c2[5],
        "@@C3_LENS@@": c3,
        "@@C4_WEEKDAY@@": c4[0], "@@C4_VOL@@": c4[1],
        "@@C4_REENTRY@@": c4[2], "@@C4_WEEKLY@@": c4[3],
        "@@SPAN_10Y@@": span_top[0], "@@SPAN_5Y@@": span_top[1],
        "@@SPAN_3Y@@": span_top[2], "@@SPAN_1Y@@": span_top[3],
        "@@SWEEP_LEAD@@": sweep[0], "@@SWEEP_OOS@@": sweep[1],
        "@@CUSTOM_VERD@@": cust[1], "@@CUSTOM_FULL@@": cust[2],
        "@@CUSTOM_TAIL@@": cust[3], "@@CUSTOM_BEST@@": cust[0],
        "@@DCA@@": dca, "@@OOS@@": oos,
        "@@TAX_FLIP@@": tax[0], "@@TAX_SHORT@@": tax[1],
        "@@LOG@@": "\n".join(log_lines),
    }
    for tok, val in subs.items():
        if tok not in out:
            die(f"token {tok} not present in template")
        out = out.replace(tok, val)
    if "@@" in out:
        left = re.findall(r"@@\w+@@", out)
        die(f"unreplaced tokens: {left}")

    # ---------------------------------------------------------- assertions
    for t in kept:
        n = out.count(t[2])
        if n != 1:
            die(f"kept table appears {n}x (want 1): {t[2][:60]!r}")
    for t in cut:
        if any(t[2] in k[2] for k in kept):
            continue  # cut text is a substring of a kept table; skip
        if out.count(t[2]) != 0:
            die(f"cut table survived: {t[2][:60]!r}")
    for name, blk in (("tldr", tldr_block), ("census", census_block), ("s1", s1_block)):
        if blk not in out:
            die(f"{name} block missing from output")

    # ------------------------------------- after-tax top-10 transform (#4)
    patches = [
        ("ranked in every window together by final AUD from the 10,000 start.",
         "ranked in every window together by after-tax final AUD from the 10,000 "
         "start; membership is the pre-tax top 10."),
        ("auto-discovered the 5 invented strategies (\u00a711) \u2014 and takes the #7 spot.",
         "auto-discovered the 5 invented strategies (\u00a77.3) \u2014 and takes the #1 "
         "spot after tax (pre-tax #7)."),
        ("Legend: \U0001F7E2 \u25B2 = gain \u00b7 \U0001F534 \u25BC = loss (final value vs the 10,000 start, and\n"
         "return). Worst fall from peak is always a loss figure, so it stays\n"
         "unmarked.",
         "Legend: \U0001F7E2 \u25B2 = gain \u00b7 \U0001F534 \u25BC = loss vs the 10,000 start. "
         "The final-value\n"
         "column shows pre-tax / after-tax (realised CGT, \u00a78); the return column\n"
         "is pre-tax. Worst fall from peak is always a loss figure, so it stays\n"
         "unmarked."),
        ("### 7.1 Per-span top 10 (campaign #4, 37-entry pool)\n",
         "### 7.1 Per-span top 10 (campaign #4, 37-entry pool)\n\n"
         "Ordered by after-tax gain (realised CGT, \u00a78); membership = pre-tax top 10; "
         "each final value marked \U0001F7E2 \u25B2 / \U0001F534 \u25BC vs the 10,000 start.\n"),
    ]
    for old, new in patches:
        n = out.count(old)
        if n != 1:
            die(f"text-patch anchor count {n} (want 1): {old[:60]!r}")
        out = out.replace(old, new)

    ls = out.split("\n")
    tldr_idx = [i for i, l in enumerate(ls)
                if l.startswith("| # | Strategy | Span | Final value (AUD) |")]
    span_idx = [i for i, l in enumerate(ls)
                if l.startswith("| # | Strategy | Final AUD |")]
    if len(tldr_idx) != 1 or len(span_idx) != 4:
        die(f"top-10 anchors: tldr={len(tldr_idx)} perspan={len(span_idx)} (want 1/4)")
    if "Exposure" not in ls[span_idx[0]]:
        die("first per-span table is not the 8-column 10y table")

    def table_end(i):
        j = i
        while j < len(ls) and ls[j].strip().startswith("|"):
            j += 1
        return j

    for pos in (3, 2, 1, 0):            # bottom-up; row counts are preserved
        i = span_idx[pos]
        j = table_end(i)
        ls[i:j] = _transform_top10("\n".join(ls[i:j]), SPAN_ORDER[pos]).split("\n")
    i = tldr_idx[0]
    j = table_end(i)
    ls[i:j] = _transform_top10("\n".join(ls[i:j]), None).split("\n")
    out = "\n".join(ls)

    # ------------------------------------------- section-ref remap (issue #5)
    # Carried-over text cites the OLD numbering (map in the report header).
    # Remap to the new 12-section scheme; counts are asserted so the mapping
    # cannot silently rot. Anchors are context-specific: template-authored
    # refs (already new-numbered, e.g. the legitimate §11 gate item) never
    # match. Owner-directed wording fix included ("Model (fixed)" -> "Model").
    refpatches = [
        ("per-window top 10s are in §2, the most consistent performers\nin §1.",
         "per-window top 10s are in §7.1, the most consistent performers\nin §4.", 1),
        ("OOS REJECT, §11)*", "OOS REJECT, §7.3)*", 7),
        ("KEEP, §11)*", "KEEP, §7.3)*", 2),
        ("(added 2026-12-21, §13)", "(added 2026-12-21, §8)", 1),
        ("per-span tables: §13.", "per-span tables: §8.", 1),
        ("(see §5, OOS guard)", "(see §7.6, OOS guard)", 1),
        ("(2/4 tails, §11)", "(2/4 tails, §7.3)", 1),
        ("`sma100_filter` (§12).", "`sma100_filter` (§5).", 1),
        ("OOS REJECT (§11); in-sample", "OOS REJECT (§7.3); in-sample", 1),
        ("FINAL winner (§12)", "FINAL winner (§5)", 1),
        ("tails, §11) — the mission", "tails, §7.3) — the mission", 1),
        ("Full metrics in **§11**", "Full metrics in **§7.3**", 1),
        ("(§1/§2 tables, tagged *(custom)*)", "(§3/§7.1 tables, tagged *(custom)*)", 1),
        ("caveats in **§12**", "caveats in **§5**", 1),
        ("§11/§14 records", "§7.3/§6 records", 1),
        ("Invented #1–#5 (§11)", "Invented #1–#5 (§7.3)", 1),
        ("Custom #6 combo filter (§14.4)", "Custom #6 combo filter (§6)", 1),
        ("Cycle 2 robustness (§14)", "Cycle 2 robustness (§6)", 1),
        ("Cycle 3 (§15)", "Cycle 3 (§6)", 1),
        ("Cycle 4 (§16)", "Cycle 4 (§6)", 1),
        ("**Model (fixed):**", "**Model:**", 1),
        ("**Model:** 10,000 AUD start · 0.5% fee per side · same-day close\nfills · long-only · no leverage · no slippage/spread modelled · **paper\ntrading only — nothing in this repo can place a real order.**",
         "**Model:**\n\n- 10,000 AUD start\n- 0.5% fee per side\n- same-day close fills\n- long-only\n- no leverage\n- no slippage/spread modelled\n- **paper trading only — nothing in this repo can place a real order.**", 1),
        (" Harness JSON keeps UTC.", "", 1),
    ]
    for old, new, n in refpatches:
        c = out.count(old)
        if c != n:
            die(f"ref-patch anchor count {c} (want {n}): {old[:50]!r}")
        out = out.replace(old, new)
    ls = out.split("\n")

    if "| 1 | `buy_hold` *(benchmark)* | 10 years | \U0001F7E2 \u25B2 647,259 / \U0001F7E2 \u25B2 349,268 |" not in out:
        die("TLDR after-tax #1 row (buy_hold) missing from output")
    for i, l in enumerate(ls):          # ordering check on the final text
        if l.startswith("| # | Strategy |") and ("Final value (AUD)" in l or "Final AUD" in l):
            posts, j = [], i + 2
            while j < len(ls) and ls[j].strip().startswith("|"):
                cells = [c.strip() for c in ls[j].strip().strip("|").split("|")]
                if cells[0].isdigit():
                    fv = next(c for c in cells if " / " in c)
                    posts.append(float(re.sub(r"[^0-9.]", "", fv.split(" / ")[1])))
                j += 1
            if posts != sorted(posts, reverse=True) or len(posts) != 10:
                die(f"table at line {i + 1} not ordered by after-tax gain: {posts}")

    REPORT.write_text(out, encoding="utf-8", newline="\n")
    n_lines = out.count("\n") + (0 if out.endswith("\n") else 1)
    n_tables = sum(1 for i2, l in enumerate(out.split("\n"))
                   if l.startswith("|") and (i2 == 0 or not out.split("\n")[i2 - 1].startswith("|")))
    print(f"WROTE {REPORT} — {n_lines} lines, {n_tables} tables "
          f"(34 carried verbatim + 1 new item census)")
    print(f"log: {len(log_lines)} lines ({dropped} process entries dropped, "
          f"{len(entries)} parsed)")
    if warned:
        print("WARNINGS:")
        for w in warned:
            print(f"  - {w}")
    else:
        print("log mapping: all entries matched a commit reference")


if __name__ == "__main__":
    main()