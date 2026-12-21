#!/usr/bin/env python3
"""Generate results/dashboard.html — the filterable top-10 dashboard.

Reads results/campaign.json (the authoritative ranking source) and, when
present, results/campaign_tax.json (the after-tax overlay documented in §13
of REPORT.md), and writes a self-contained HTML file: no external
dependencies, works offline. GitHub
renders REPORT.md tables as plain text, so the *filterable* top-10 view with
colour-coded status lozenges lives here; the report links to it.

Features:
  - span filter (All / 10y / 5y / 3y / 1y), family filter, name search
  - sortable columns; default rank = final AUD within the selected span
  - buy & hold is IN the ranking pool (badged as the benchmark)
  - green ▲ / red ▼ status lozenges on final value, return and worst fall
  - pre-tax / after-tax basis toggle (Australian CGT, top bracket);
    opens on the after-tax basis when the overlay is present

Usage:  python make_dashboard.py            (from research/strategy-lab)
        python make_dashboard.py --check    (verify only, write nothing)

Regenerate whenever campaign.json OR campaign_tax.json changes. The two
results files must describe the same dataset: this script refuses to write
a dashboard built from a mismatched pair, because the after-tax toggle
would then silently serve stale numbers.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "results" / "campaign.json"
TAX_SRC = HERE / "results" / "campaign_tax.json"
OUT = HERE / "results" / "dashboard.html"
START_AUD = 10_000.0

FAMILY_PREFIXES = [
    ("bollinger_rev", "Bollinger mean reversion"),
    ("const_mix", "Constant-mix rebalancing"),
    ("donchian", "Donchian channel breakout"),
    ("golden_cross", "Golden cross"),
    ("kama_filter", "KAMA filter"),
    ("macd_cross", "MACD cross"),
    ("rsi_meanrev", "RSI mean reversion"),
    ("sma100_filter", "SMA-100 trend filter"),
    ("sma200_filter", "SMA-200 trend filter"),
    ("sma_cross", "SMA cross"),
    ("supertrend", "Supertrend"),
    ("trailing_stop", "Trailing stop"),
    ("tsmom", "Time-series momentum"),
    ("vol_target", "Volatility targeting"),
]

SPAN_LABELS = {"10y": "10 years", "5y": "5 years", "3y": "3 years", "1y": "1 year"}


def family_of(name: str) -> str:
    if name == "buy_hold":
        return "Buy & hold"
    for prefix, label in FAMILY_PREFIXES:
        if name.startswith(prefix):
            return label
    return "Other"


def check_sync(doc: dict, tax_doc: dict | None) -> list[str]:
    """Return a list of reasons the two results files must not be joined.

    The dashboard ranks on campaign.json and colours the after-tax view from
    campaign_tax.json. If the two were produced from different datasets, or
    one names strategies the other does not, the toggle would quietly show
    numbers that never coexisted. Better to refuse than to publish that.
    """
    problems: list[str] = []
    pm = doc.get("meta", {})
    tm = (tax_doc or {}).get("meta", {})

    if tax_doc is None:
        problems.append(
            f"{TAX_SRC.name} is missing — run `python tax_campaign.py` "
            f"before regenerating the dashboard")
        return problems

    # 1. same dataset on both sides
    for key in ("data_fetched_at", "data_range", "n_days"):
        a, b = pm.get(key), tm.get(key)
        if a != b:
            problems.append(
                f"dataset mismatch on {key!r}: campaign.json={a!r} vs "
                f"campaign_tax.json={b!r} — re-run tax_campaign.py")

    # 2. same pool size
    n_pre = pm.get("n_strategies")
    n_tax = tm.get("pool_size")
    if n_pre is not None and n_tax is not None and n_pre != n_tax:
        problems.append(
            f"pool size mismatch: campaign.json has {n_pre} strategies, "
            f"campaign_tax.json has {n_tax} — re-run tax_campaign.py")

    # 3. every pre-tax strategy is taxed, in every span
    tax_spans = (tax_doc or {}).get("spans", {})
    for span, entries in doc["spans"].items():
        tspan = tax_spans.get(span)
        if tspan is None:
            problems.append(f"span {span!r} absent from campaign_tax.json")
            continue
        missing = sorted(set(entries) - set(tspan))
        if missing:
            problems.append(
                f"span {span!r}: {len(missing)} untaxed entr"
                f"{'y' if len(missing) == 1 else 'ies'} "
                f"({', '.join(missing[:4])}"
                f"{'...' if len(missing) > 4 else ''})")

    # 4. the overlay must actually mirror the pre-tax numbers it decorates
    worst = 0.0
    for span, entries in doc["spans"].items():
        tspan = tax_spans.get(span, {})
        for name, m in entries.items():
            t = tspan.get(name)
            if not t or "final_aud" not in t:
                continue
            worst = max(worst, abs(m["final_aud"] - t["final_aud"]))
    if worst > 0.01:
        problems.append(
            f"final_aud disagrees between the two files (worst delta "
            f"{worst:,.2f} AUD) — one is stale; re-run tax_campaign.py")

    return problems


def build_rows(doc: dict, tax_doc: dict | None = None) -> list[dict]:
    """One row per strategy x span, carrying pre-tax and after-tax figures.

    After-tax values come from results/campaign_tax.json, produced by
    tax_engine.py: FIFO cost base, Australian financial years, capital
    losses netted and carried forward, a flat top-bracket rate and no CGT
    discount. When that file is absent the after-tax fields are null and
    the dashboard degrades to pre-tax only.
    """
    tax_spans = (tax_doc or {}).get("spans", {})
    rows = []
    for span, entries in doc["spans"].items():
        tspan = tax_spans.get(span, {})
        for name, m in entries.items():
            t = tspan.get(name)
            post = t["final_aud_after_tax_realised"] if t else None
            rows.append({
                "strategy": name,
                "family": family_of(name),
                "span": span,
                "final": round(m["final_aud"], 2),
                "ret": round(m["return_pct"], 1),
                "dd": round(m["max_dd_pct"], 1),
                "expo": round(m["exposure_pct"], 1),
                "trades": int(m["trades"]),
                "fees": round(m["fees_aud"], 2),
                "post": round(post, 2) if post is not None else None,
                "ret_post": (round((post / START_AUD - 1) * 100, 1)
                             if post is not None else None),
                "tax": round(t["total_tax_aud"], 2) if t else None,
                "bench": name == "buy_hold",
            })
    return rows


HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BTC-AUD Strategy Lab — Top 10 Dashboard</title>
<style>
  :root {
    --bg: #ffffff; --fg: #1f2328; --muted: #59636e; --border: #d1d9e0;
    --card: #f6f8fa; --accent: #0969da;
    --up-bg: #dafbe1; --up-fg: #0a7a3d; --down-bg: #ffebe9; --down-fg: #c0392b;
    --flat-bg: #eaeef2; --flat-fg: #59636e; --bench-bg: #fff4d6; --bench-fg: #7a5b00;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #0d1117; --fg: #e6edf3; --muted: #9198a1; --border: #3d444d;
      --card: #151b23; --accent: #4493f8;
      --up-bg: #12261a; --up-fg: #3fb950; --down-bg: #2d1214; --down-fg: #f85149;
      --flat-bg: #21262d; --flat-fg: #9198a1; --bench-bg: #2d2405; --bench-fg: #d29900;
    }
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 24px; background: var(--bg); color: var(--fg);
    font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }
  .wrap { max-width: 1100px; margin: 0 auto; }
  h1 { font-size: 20px; margin: 0 0 4px; }
  .sub { color: var(--muted); margin: 0 0 16px; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
  .btn {
    border: 1px solid var(--border); background: var(--card); color: var(--fg);
    padding: 5px 12px; border-radius: 999px; cursor: pointer; font: inherit;
  }
  .btn.active { background: var(--accent); border-color: var(--accent); color: #fff; }
  select, input[type="search"] {
    border: 1px solid var(--border); background: var(--card); color: var(--fg);
    padding: 5px 10px; border-radius: 6px; font: inherit;
  }
  input[type="search"] { min-width: 200px; }
  .count { color: var(--muted); margin: 0 0 8px; }
  .sep { display: inline-block; width: 1px; height: 22px; background: var(--border); margin: 0 6px; vertical-align: middle; }
  table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
  th, td { padding: 7px 10px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child, th:nth-child(2), td:nth-child(2),
  th:nth-child(3), td:nth-child(3), th:nth-child(4), td:nth-child(4) { text-align: left; }
  th { cursor: pointer; user-select: none; color: var(--muted); font-weight: 600; }
  th:hover { color: var(--accent); }
  th .arrow { font-size: 10px; }
  tbody tr:hover { background: var(--card); }
  .pill {
    display: inline-flex; align-items: center; gap: 4px; padding: 1px 9px;
    border-radius: 999px; font-weight: 600; font-size: 12.5px;
  }
  .pill.up { background: var(--up-bg); color: var(--up-fg); }
  .pill.down { background: var(--down-bg); color: var(--down-fg); }
  .pill.flat { background: var(--flat-bg); color: var(--flat-fg); }
  .badge {
    display: inline-block; margin-left: 6px; padding: 0 7px; border-radius: 999px;
    font-size: 11px; font-weight: 600; background: var(--bench-bg); color: var(--bench-fg);
  }
  .muted { color: var(--muted); }
  .notes { margin-top: 18px; padding: 12px 16px; background: var(--card);
           border: 1px solid var(--border); border-radius: 8px; color: var(--muted); font-size: 12.5px; }
  .notes p { margin: 4px 0; }
</style>
</head>
<body>
<div class="wrap">
  <h1>BTC-AUD Strategy Lab — top 10 results</h1>
  <p class="sub">Paper-trading backtest · 10,000 AUD start · 0.5% fee per side · long-only · daily closes ·
  buy &amp; hold is included in the ranking pool. Generated __GENERATED__ from
  <code>results/campaign.json</code>__TAX_SRC__.</p>

  <div class="controls">
    <span id="spanBtns"></span>
    <span class="sep"></span>
    <span id="basisBtns" title="Rank and score by pre-tax or after-tax value"></span>
    <select id="familySel" title="Filter by family"></select>
    <input type="search" id="q" placeholder="Search strategy…">
  </div>
  <p class="count" id="count"></p>

  <table id="tbl">
    <thead>
      <tr>
        <th data-key="rank">#</th>
        <th data-key="strategy">Strategy</th>
        <th data-key="span">Span</th>
        <th data-key="final" class="sorted"><span id="finalHdr">Final value (AUD)</span> <span class="arrow">▼</span></th>
        <th data-key="ret"><span id="retHdr">Return</span></th>
        <th data-key="dd">Worst fall from peak</th>
        <th data-key="tax">Tax paid (AUD)</th>
        <th data-key="expo">Exposure</th>
        <th data-key="trades">Trades</th>
        <th data-key="fees">Fees paid (AUD)</th>
      </tr>
    </thead>
    <tbody id="tbody"></tbody>
  </table>

  <div class="notes">
    <p><strong>Reading the lozenges:</strong> 🟢 ▲ = gain, 🔴 ▼ = loss, on final value (vs the 10,000 AUD
    start), return, and worst fall from peak (always a loss figure).</p>
    <p><strong>Model (fixed):</strong> 10,000 AUD start · 0.5% fee per side (Independent Reserve base tier) ·
    same-day close fills · long-only · no leverage · no slippage or spread modelled · paper trading only —
    nothing here can place a real order.</p>
    <p><strong>Data:</strong> __DATA_RANGE__ daily BTC-AUD bars (__N_DAYS__ days), fetched __FETCHED__.</p>
    <p><strong>After-tax basis:</strong> __TAX_NOTE__</p>
    <p>Ranking is by final AUD within the selected span. The "All spans" view ranks every result
    (strategy × span) together — its top 10 is necessarily dominated by the longest window.
    Exports are a record-keeping aid, not tax or financial advice.</p>
  </div>
</div>

<script>
const DATA = __DATA__;
const SPANS = ["10y", "5y", "3y", "1y"];
const SPAN_LABELS = __SPAN_LABELS__;
const START = 10000;

const HAS_TAX = DATA.some(r => r.post !== null && r.post !== undefined);

// After tax is the default basis whenever the overlay is present: it is the
// figure that survives the 47% top-bracket rate, so it is the one worth
// ranking on. Pre-tax remains one click away, and stays the default only
// when the tax overlay is missing entirely.
let state = { span: "all", family: "all", q: "", sortKey: "final", sortDir: -1,
              basis: HAS_TAX ? "post" : "pre" };

// the figures the current basis ranks and scores by
const curVal = r => (state.basis === "post" && r.post !== null) ? r.post : r.final;
const curRet = r => (state.basis === "post" && r.ret_post !== null) ? r.ret_post : r.ret;

// rank by final AUD within the current span filter (independent of sort column)
function rankMap(span) {
  const rows = DATA.filter(r => span === "all" || r.span === span)
                   .slice().sort((a, b) => curVal(b) - curVal(a));
  const m = new Map();
  rows.forEach((r, i) => m.set(r.strategy + "|" + r.span, i + 1));
  return m;
}

const fmtAud = v => Math.round(v).toLocaleString("en-AU");
const fmtPct = v => (v > 0 ? "+" : v < 0 ? "\\u2212" : "") + Math.abs(v).toFixed(1) + "%";

function pill(kind, v) {
  if (kind === "aud") {
    const up = v >= START;
    return `<span class="pill ${up ? "up" : "down"}">${up ? "▲" : "▼"} ${fmtAud(v)}</span>`;
  }
  if (kind === "dd") {
    if (v === 0) return `<span class="pill flat">—</span>`;
    return `<span class="pill down">▼ ${Math.abs(v).toFixed(1)}%</span>`;
  }
  const cls = v > 0 ? "up" : v < 0 ? "down" : "flat";
  const arrow = v > 0 ? "▲" : v < 0 ? "▼" : "";
  return `<span class="pill ${cls}">${arrow ? arrow + " " : ""}${fmtPct(v)}</span>`;
}

function visibleRows() {
  const q = state.q.trim().toLowerCase();
  return DATA.filter(r =>
    (state.span === "all" || r.span === state.span) &&
    (state.family === "all" || r.family === state.family) &&
    (!q || r.strategy.toLowerCase().includes(q) || r.family.toLowerCase().includes(q)));
}

function render() {
  const ranks = rankMap(state.span);
  let rows = visibleRows();
  const total = rows.length;
  const k = state.sortKey, dir = state.sortDir;
  rows.sort((a, b) => {
    let va, vb;
    if (k === "rank") { va = ranks.get(a.strategy + "|" + a.span); vb = ranks.get(b.strategy + "|" + b.span); }
    else if (k === "strategy") { return dir * a.strategy.localeCompare(b.strategy); }
    else if (k === "span") { va = SPANS.indexOf(a.span); vb = SPANS.indexOf(b.span); }
    else if (k === "final") { va = curVal(a); vb = curVal(b); }
    else if (k === "ret") { va = curRet(a); vb = curRet(b); }
    else { va = a[k]; vb = b[k]; }
    return dir * (va - vb);
  });
  const top = rows.slice(0, 10);

  document.getElementById("count").textContent =
    `Showing top ${Math.min(10, total)} of ${total} result${total === 1 ? "" : "s"}` +
    (state.span === "all" ? " (all spans combined)" : " — " + SPAN_LABELS[state.span]) +
    (total > 10 ? ". Switch span or search to see the rest." : ".");

  document.getElementById("tbody").innerHTML = top.map(r => {
    const rank = ranks.get(r.strategy + "|" + r.span);
    const bench = r.bench ? `<span class="badge">benchmark</span>` : "";
    return `<tr>
      <td class="muted">${rank}</td>
      <td><code>${r.strategy}</code>${bench}<br><span class="muted" style="font-size:11px">${r.family}</span></td>
      <td>${SPAN_LABELS[r.span]}</td>
      <td>${pill("aud", curVal(r))}</td>
      <td>${pill("ret", curRet(r))}</td>
      <td>${pill("dd", r.dd)}</td>
      <td class="muted">${r.tax === null ? "—" : fmtAud(r.tax)}</td>
      <td class="muted">${r.expo.toFixed(1)}%</td>
      <td class="muted">${r.trades.toLocaleString("en-AU")}</td>
      <td class="muted">${fmtAud(r.fees)}</td>
    </tr>`;
  }).join("");

  document.getElementById("finalHdr").textContent =
    state.basis === "post" ? "Final value, after tax (AUD)" : "Final value (AUD)";
  document.getElementById("retHdr").textContent =
    state.basis === "post" ? "Return, after tax" : "Return";

  document.querySelectorAll("th").forEach(th => {
    const on = th.dataset.key === state.sortKey;
    th.querySelector(".arrow")?.remove();
    if (on) th.insertAdjacentHTML("beforeend",
      ` <span class="arrow">${state.sortDir === -1 ? "▼" : "▲"}</span>`);
  });
}

function initControls() {
  const spanBox = document.getElementById("spanBtns");
  const opts = [["all", "All spans"], ...SPANS.map(s => [s, SPAN_LABELS[s]])];
  spanBox.innerHTML = opts.map(([v, l]) =>
    `<button class="btn${state.span === v ? " active" : ""}" data-span="${v}">${l}</button>`).join(" ");
  spanBox.querySelectorAll("button").forEach(b => b.onclick = () => {
    state.span = b.dataset.span;
    spanBox.querySelectorAll("button").forEach(x => x.classList.toggle("active", x === b));
    render();
  });

  const basisBox = document.getElementById("basisBtns");
  if (HAS_TAX) {
    basisBox.innerHTML = [["pre", "Pre-tax"], ["post", "After tax"]].map(([v, l]) =>
      `<button class="btn${state.basis === v ? " active" : ""}" data-basis="${v}">${l}</button>`).join(" ");
    basisBox.querySelectorAll("button").forEach(b => b.onclick = () => {
      state.basis = b.dataset.basis;
      basisBox.querySelectorAll("button").forEach(x => x.classList.toggle("active", x === b));
      render();
    });
  } else {
    basisBox.innerHTML = `<span class="muted" style="font-size:12px">after-tax data unavailable</span>`;
  }

  const fams = [...new Set(DATA.map(r => r.family))].sort();
  const sel = document.getElementById("familySel");
  sel.innerHTML = `<option value="all">All families</option>` +
    fams.map(f => `<option value="${f}">${f}</option>`).join("");
  sel.onchange = () => { state.family = sel.value; render(); };

  document.getElementById("q").oninput = e => { state.q = e.target.value; render(); };

  document.querySelectorAll("th").forEach(th => th.onclick = () => {
    const k = th.dataset.key;
    if (state.sortKey === k) state.sortDir *= -1;
    else { state.sortKey = k; state.sortDir = (k === "strategy" || k === "span") ? 1 : -1; }
    render();
  });
}

initControls();
render();
</script>
</body>
</html>
"""


def _sydney_dst(dt: datetime) -> bool:
    """True if Australia/Sydney is on daylight time at this UTC instant.

    Eastern DST runs from the first Sunday in October to the first Sunday
    in April, with the clocks changing at 16:00 UTC on the Saturday before
    (2:00 am local going forward, 3:00 am local going back). Computed here
    so the stamp does not depend on whether the running interpreter has
    tzdata installed.

    The window straddles New Year, so both the preceding and following
    October/April pairs have to be considered.
    """
    def first_sunday(year: int, month: int) -> datetime:
        d = datetime(year, month, 1)
        return d + timedelta(days=(6 - d.weekday()) % 7)

    y = dt.year
    for yr in (y - 1, y, y + 1):
        start = (first_sunday(yr, 10) - timedelta(days=1)
                 + timedelta(hours=16)).replace(tzinfo=timezone.utc)
        end = (first_sunday(yr + 1, 4) - timedelta(days=1)
               + timedelta(hours=16)).replace(tzinfo=timezone.utc)
        if start <= dt < end:
            return True
    return False


def generated_stamp() -> str:
    """Sydney-local stamp, identical whichever interpreter builds it.

    tzdata is not guaranteed to be installed, and the old host-local
    fallback produced a *different* string depending on the machine — so
    the same data could yield two different stamps. Resolve the offset
    explicitly instead.
    """
    try:
        from zoneinfo import ZoneInfo
        local = datetime.now(ZoneInfo("Australia/Sydney"))
        return local.strftime("%Y-%m-%d %H:%M %Z")
    except Exception:
        utc = datetime.now(timezone.utc)
        dst = _sydney_dst(utc)
        local = utc.astimezone(timezone(timedelta(hours=11 if dst else 10)))
        return local.strftime(f"%Y-%m-%d %H:%M {'AEDT' if dst else 'AEST'}")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    check_only = "--check" in argv

    doc = json.loads(SRC.read_text(encoding="utf-8"))
    meta = doc.get("meta", {})
    tax_doc = json.loads(TAX_SRC.read_text(encoding="utf-8")) if TAX_SRC.exists() else None

    problems = check_sync(doc, tax_doc)
    if problems:
        print(f"SYNC CHECK FAILED — {len(problems)} problem(s):", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        if check_only:
            return 1
        print("\nRefusing to write dashboard.html: the pre-tax and after-tax "
              "sources disagree, so the toggle would mix two datasets.",
              file=sys.stderr)
        return 1

    rows = build_rows(doc, tax_doc)

    if check_only:
        n_taxed = sum(1 for r in rows if r["post"] is not None)
        print(f"sync check passed: {len(doc['spans'])} spans, "
              f"{len(rows)} rows, {n_taxed} carrying after-tax data")
        return 0

    generated = generated_stamp()
    fetched = str(meta.get("data_fetched_at", "?"))
    data_range = meta.get("data_range", ["?", "?"])

    has_tax = any(r["post"] is not None for r in rows)
    tax_src_note = (" and <code>results/campaign_tax.json</code>" if has_tax else "")
    tax_note = (
        "Australian CGT at the top bracket — 47% flat (45% top rate + 2% Medicare "
        "levy), <strong>no CGT discount</strong>, FIFO cost base, capital losses "
        "netted within each financial year and carried forward indefinitely, and "
        "the open position deemed sold at the end of each window. Use the toggle "
        "to rank the whole table by after-tax value. Record-keeping aid, not tax "
        "advice." if has_tax else
        "<code>results/campaign_tax.json</code> not found — run "
        "<code>python tax_campaign.py</code> to enable the after-tax basis.")

    html = (HTML
            .replace("__DATA__", json.dumps(rows, separators=(",", ":")))
            .replace("__SPAN_LABELS__", json.dumps(SPAN_LABELS))
            .replace("__GENERATED__", generated)
            .replace("__DATA_RANGE__", f"{data_range[0]} .. {data_range[1]}")
            .replace("__N_DAYS__", str(meta.get("n_days", "?")))
            .replace("__FETCHED__", fetched)
            .replace("__TAX_SRC__", tax_src_note)
            .replace("__TAX_NOTE__", tax_note))
    OUT.write_text(html, encoding="utf-8")

    # verification summary
    print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes)")
    print(f"rows: {len(rows)} ({len(rows) // 4} strategies x 4 spans)")
    overall = sorted(rows, key=lambda r: -r["final"])[:10]
    print("overall top 10 (all spans, by final AUD):")
    for i, r in enumerate(overall, 1):
        tag = "  <-- BENCHMARK" if r["bench"] else ""
        print(f"  {i:>2} {r['strategy']:<22} {r['span']:>3} {r['final']:>12,.0f}{tag}")
    bh = [r for r in rows if r["bench"]]
    print("buy & hold ranks (pre-tax):", {r["span"]: rank_of(rows, r) for r in bh})
    if any(r["post"] is not None for r in rows):
        post = sorted((r for r in rows if r["post"] is not None),
                      key=lambda r: -r["post"])[:10]
        print("overall top 10 (all spans, by AFTER-TAX AUD):")
        for i, r in enumerate(post, 1):
            tag = "  <-- BENCHMARK" if r["bench"] else ""
            print(f"  {i:>2} {r['strategy']:<22} {r['span']:>3} "
                  f"{r['post']:>12,.0f}  (tax {r['tax']:>10,.0f}){tag}")


def rank_of(rows: list, r: dict) -> int:
    same = sorted((x for x in rows if x["span"] == r["span"]), key=lambda x: -x["final"])
    return [i + 1 for i, x in enumerate(same) if x["strategy"] == r["strategy"]][0]


if __name__ == "__main__":
    raise SystemExit(main())
