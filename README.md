# bitcoin-trading-bot



A Python bitcoin (XBT-AUD) trading bot built for solo use in Australia.

**v1: paper trading only** — simulated orders against live Independent Reserve market data, with risk limits, a full trade journal and ATO-ready record exports. No real orders, no exchange API keys, no money moves.

**Docs:** [User guide](docs/user-guide.md) · [Technical guide](docs/technical.md) · [Research & replication files](research/README.md)

---

## What it does

Given a config file, the bot:

1. **Fetches live BTC-AUD market data** from [Independent Reserve](https://www.independentreserve.com)'s public (unauthenticated) API — with a graceful, journaled fallback to a bundled synthetic sample feed when the network is unavailable.
2. **Runs a rule-based strategy** that emits orders. Three built-ins:
   - `donchian` (**the default**): Donchian channel breakout — buy a close above the prior N-day high, sell the full balance on a close below the prior M-day low (long-only, cash otherwise; the best-performing family of the cross-strategy experiment over the last year, mostly by staying flat).
   - `dca`: buy a fixed AUD amount on a schedule — or value-average it (`mode = "value_avg"`: weight 1/price, spend more AUD when price is low).
   - `sma_cross` (the demo strategy): short/long simple-moving-average crossover — buy on a golden cross, sell the full balance on a death cross.
3. **Checks every order against risk limits** (max order size, max total position, max daily realised loss, max open orders). `max_order_size_aud` and the position cap apply to **buys only** — a position-closing sell is never blocked by order size, so the bot can always exit a position that grew past the cap (sells remain subject to the other limits, including a tripped daily-loss halt, which rejects everything). Anything over a limit is rejected and journaled with its reason; hitting the daily loss limit halts trading for the rest of the Australia/Sydney day.
4. **Fills orders in a paper broker** at the current market price with a configurable fee model (default 0.5% taker — Independent Reserve's base tier), tracking cash AUD and BTC holdings with **FIFO cost basis** (fees included in acquisition cost, netted off proceeds). Portfolio state persists to JSON with atomic writes.
5. **Journals every event** to an append-only JSONL log (orders, fills, rejections, halts, config loads, feed switches) and **exports ATO-ready records**: `trades.csv`, `trades.json` and a FIFO realised-gains summary (`summary.json`) with timestamps in both UTC and Australia/Sydney time, grouped by Australian financial year.

Live order placement is a later milestone: see [`bot/live.py`](bot/live.py), a clearly-marked stub that raises `NotImplementedError`. **No credentials are read anywhere in v1.**

## Compliance notes (read this)

- **Own funds only.** The owner is an Australian individual trading **only funds the owner owns** (the personal-use path). Under ASIC INFO 225, dealing on your own behalf is not a financial service. Nothing in v1 may touch other people's funds.
- **Paper trading only.** v1 places no real orders and moves no money. Exchange API keys are out of scope for v1 by design.
- **AUSTRAC-registered exchange.** Independent Reserve is registered with AUSTRAC; the bot uses its public market-data endpoints only (no auth). The exchange layer sits behind an interface so the venue can be swapped later (BTC Markets is the fallback candidate).
- **ATO record keeping.** Every simulated trade is journaled and exportable for capital-gains record keeping. The exports are a **record-keeping aid, not tax advice** — the owner remains responsible for their own ATO reporting; these records are inputs to it. FIFO cost basis includes acquisition fees in cost and nets disposal fees off proceeds.
- This is not legal advice. The personal path was confirmed by the owner via approval decisions (D-1 to D-4).

## How to run

Requires **Python 3.11+** on Windows (or any OS). The only external dependency is `requests`. Full walkthrough in the [user guide](docs/user-guide.md).

```powershell
# 1. Install (editable) — installs the bot and its dependencies
pip install -e ".[dev]"

# 2. Configure: copy the example and adjust
Copy-Item config.example.toml config.toml

# 3. Run one tick (live feed when reachable, sample feed otherwise)
python -m bot run --config config.toml --once

# 3b. Or run continuously (Ctrl+C to stop)
python -m bot run --config config.toml

# 4. Export ATO-ready records from the journal
python -m bot export --config config.toml --out reports\

# 5. Replay the bundled sample feed through the same engine
#    (isolated portfolio + journal under backtest\ — never touches real state)
python -m bot backtest --config config.toml
python -m bot backtest --config config.toml --export reports\backtest
```

A `bot` console script is also installed (`bot run --config config.toml --once`).

### Tests

```powershell
python -m pytest
```

132 tests, no network access — the live feed is exercised through injected fake HTTP sessions and the offline paths use the bundled fixture. Layout:

```
tests/
  conftest.py      shared fixtures (applies to every subdirectory)
  unit/            per-module tests (106)
  integration/     cli + paper + engine wiring (17)
  regression/      the 6 tests pinning the two fixed defects (feed-time clock, order-cap spares exits)
  e2e/             3 BDD scenarios through the real pipeline (config → feed → strategy → engine → journal → ATO export)
                   on the bundled sample feed, via a dependency-free Given/When/Then harness (tests/e2e/bdd.py)
```

## Configuration

`config.example.toml` is fully commented; every setting is optional (defaults shown there). Highlights:

| Section | Key | Default | Meaning |
| --- | --- | --- | --- |
| `[feed]` | `source` | `auto` | `auto` = live with sample fallback; `sample` = offline fixture; `independent_reserve` = live only (fails loudly) |
| | `primary` / `secondary` | `Xbt` / `Aud` | Independent Reserve codes Bitcoin **`Xbt`** (historical, not BTC); the AUD code is discovered at runtime via `GetValidSecondaryCurrencyCodes` |
| | `max_retries`, `backoff_s`, `min_request_interval_s` | 3 / 0.5 / 0.25 | Simple retry/backoff + rate limiting |
| `[strategy]` | `type` | `donchian` | `donchian` (default), `dca` or `sma_cross` |
| `[strategy.params]` | `entry_window`, `exit_window`, `order_size_aud` | 55 / 20 / 250 | Channel windows and buy size (donchian, the default) |
| | `amount_aud`, `interval_seconds`, `mode` | 100 / 3600 / `fixed` | Buy size, schedule and allocation mode (dca — `mode = "value_avg"` weights spend by 1/price) |
| | `fast`, `slow`, `order_size_aud` | 5 / 20 / 250 | SMA windows and buy size (sma_cross) |
| `[risk]` | `max_order_size_aud` | 500 | Largest single **buy** — exposure-increasing orders only; closing sells are exempt so the bot can always exit |
| | `max_total_position_aud` | 5000 | Largest total BTC position value |
| | `max_daily_realised_loss_aud` | 500 | Realised loss halts trading for the (Sydney) day |
| | `max_open_orders` | 10 | Open-order cap (v1 fills instantly, so this is 0 in practice) |
| `[paper]` | `initial_cash_aud` | 10000 | Starting cash for a fresh portfolio |
| | `fee_rate` | 0.005 | 0.5% taker (Independent Reserve base tier) |
| | `fill_price` | `last` | Fill at `last`, `bid` or `ask` |
| | `state_file` | `state/portfolio.json` | Persisted portfolio (atomic writes) |
| `[journal]` | `file` | `journal/events.jsonl` | Append-only JSONL event log |
| `[run]` | `interval_s` | 60 | Seconds between ticks |

Paths in the config resolve relative to the config file's directory. Unknown sections/keys are rejected — for a compliance tool, a typo'd setting should fail loudly.

Donchian example (`[strategy]` section):

```toml
[strategy]
type = "donchian"

[strategy.params]
entry_window = 55       # buy when the close breaks above the prior 55-day high
exit_window = 20        # sell the full balance when the close breaks below the prior 20-day low
order_size_aud = 250.0  # AUD to buy on a breakout
```

### Independent Reserve API notes

- Base URL `https://api.independentreserve.com`; public methods need no auth.
- `GetMarketSummary` provides `LastPrice`, `CurrentHighestBidPrice`, `CurrentLowestOfferPrice` and 24h volume for `Xbt-Aud`.
- The AUD secondary-currency code is verified at runtime (`GetValidSecondaryCurrencyCodes` → `Aud, Usd, Nzd, Sgd`); a missing/unknown code is handled gracefully (fallback + journal).
- v2 reference only: private methods need apiKey + nonce + HMAC-SHA256 signature; orders carry a `clientId` for idempotency.

## Project layout

```
bot/
  feed.py       MarketFeed interface; IndependentReserveFeed (public API); SampleFeed (bundled fixture)
  strategy.py   Strategy interface; DcaStrategy; SmaCrossStrategy; DonchianChannelStrategy
  risk.py       RiskManager + conservative limits; every rejection carries a reason
  paper.py      PaperBroker: immediate fills, fees, FIFO cost basis, atomic state persistence
  journal.py    Append-only JSONL event log (the compliance-critical artefact)
  ato.py        trades.csv / trades.json / FIFO summary.json export (pure journal replay)
  live.py       LiveExchange stub — raises NotImplementedError; documents v2 requirements
  engine.py     Wires feed → strategy → risk → broker → journal; fallback logic
  cli.py        run / export / backtest commands
  timeutil.py   UTC + Australia/Sydney conversion (stdlib only, DST-rule fallback)
  data/
    sample_feed.json   Bundled synthetic 600-tick fixture (offline runs, tests, CI)
docs/
  user-guide.md        Owner-facing: compliance, install, config, run/backtest/export, safety
  technical.md         Architecture, tick flow, strategy reference, test layout, decisions, limitations
research/
  strategy-report.md   The reviewed research report (verbatim)
  strategies-experiment/   Harness scripts + frozen data + results (replication files)
  README.md            Path note, replication instructions, model assumptions, caveats
scripts/
  make_sample_feed.py  Regenerates the deterministic synthetic fixture
.github/
  workflows/ci.yml     GitHub Actions: pytest on Python 3.11/3.12/3.13, offline
config.example.toml    Commented example configuration
tests/                 132 tests (unit / integration / regression / e2e); none touch the network
```

The bundled sample feed is **synthetic** (clearly labelled in the fixture) — it is not a record of real Independent Reserve trades. It exists so the bot runs, demos and tests with zero network access.

## Roadmap to v2 (live trading)

v1 deliberately stops short of real money. v2 will need (recorded in [`bot/live.py`](bot/live.py)):

- **Auth**: Independent Reserve private methods require `apiKey` + monotonically increasing `nonce` + **HMAC-SHA256** request signature.
- **Keys**: IP-whitelisted API keys, stored outside the repo/config (environment or OS secret store), never logged.
- **Idempotency**: every order carries a `clientId` so retries can never double-submit.
- **Order lifecycle**: submit → poll status → partial fills/cancels; reconcile exchange state against the journal on startup.
- **Safety rails**: the same risk limits gate live orders, plus a manual arming step and a per-day spend ceiling well below paper defaults.
- **Venue abstraction**: the `MarketFeed` interface stays; a live execution adapter mirrors the `PaperBroker` shape so the engine is venue-agnostic (BTC Markets as fallback).

## Disclaimer

This software is provided for personal, educational use. It is **not** financial, legal or tax advice. Cryptocurrency trading carries significant risk of loss. The owner remains solely responsible for compliance with Australian tax and reporting obligations (ATO) and for any decisions made based on the bot's output.