# Technical guide — bitcoin-trading-bot v1

How the bot is built. For installation, configuration and day-to-day use see
the [user guide](user-guide.md). For the strategy research behind the default
parameters see [`research/`](../research/).

## Module map

```
cli → config → feed → strategy → engine → paper → risk → journal → ato
```

| Module | Responsibility |
| --- | --- |
| `bot/cli.py` | Argument parsing and the three commands (`run`, `export`, `backtest`); wires config → feed → engine. |
| `bot/config.py` | Loads/validates `config.toml` (stdlib `tomllib`), resolves relative paths against the config's directory, applies defaults. |
| `bot/feed.py` | Market data: `IndependentReserveFeed` (public REST API, no auth), `SampleFeed` (bundled fixture), and the `auto` fallback wiring. |
| `bot/strategy.py` | Signal generation: `DonchianChannelStrategy` (default), `DcaStrategy`, `SmaCrossStrategy`. Each returns order *intents* — it never places orders. |
| `bot/engine.py` | The tick loop: fetch → signal → order → risk → fill → journal. Owns the logic clock (feed time, not wall time). |
| `bot/paper.py` | Simulated broker: cash/BTC ledger, FIFO lots, instant fills at `last`/`bid`/`ask` minus fee, persisted state file. |
| `bot/risk.py` | Pre-trade checks: order size cap (buys only), total position cap, daily realised-loss halt, open-order cap. |
| `bot/journal.py` | Append-only JSONL event log — the audit trail and the input to the ATO export. |
| `bot/ato.py` | Replays the journal into per-trade records and a FIFO realised-gains summary grouped by Australian financial year; writes `trades.csv` / `trades.json` / `summary.json`. |
| `bot/timeutil.py` | UTC instants everywhere; Australia/Sydney local time for ATO records (IANA `zoneinfo` with an AEST/AEDT fallback). |
| `bot/live.py` | **Deliberate stub.** `place_order` raises `NotImplementedError`; no credentials are read anywhere in v1. |

## Tick flow

One tick, end to end (`engine.run_once`):

1. **Fetch** a market tick from the feed (with `auto` fallback to the sample
   feed, journaled when it switches). Journal `tick`.
2. **Logic clock**: the strategy scheduler and the daily-loss risk state use
   the feed's market timestamp when present, falling back to wall time — so
   a year of daily candles replays in seconds instead of collapsing into one
   day. Journal `ts_utc` stays real wall time.
3. **Signal**: `strategy.on_tick(market, broker, now)` returns zero or more
   order intents (strategy, side, quantity/amount, reason string).
4. **Order**: each intent is journalled as `order_submitted`.
5. **Risk**: `risk.check(order, state)` — rejections are journalled with the
   reason and stage (`risk` or `broker`); a daily-loss halt is journalled
   once per feed day.
6. **Fill**: the paper broker fills instantly (no partial fills in v1),
   journalled as `order_filled` with price, quantity, gross, fee, net,
   resulting cash/BTC balances and remaining cost basis. Position-dependent
   risk figures are refreshed after every fill.
7. **Persist**: broker state is saved after each tick.

The ATO export is a **pure replay of the journal** — it never reads the
broker state file (see Known limitations).

## Sample feed

`bot/data/sample_feed.json` is a bundled, deterministic, **synthetic**
600-tick fixture (2026-12-01T00:00:00Z → 09:59:00Z, prices ≈ 65,881–78,779
AUD). It is clearly labelled as fake, ships inside the package
(`package-data`), and drives `bot backtest`, the e2e suite and every offline
test. Nothing in the test suite or CI touches the network.

## Time

- All instants are stored and journaled in **UTC**.
- ATO records additionally carry **Australia/Sydney** local time and the
  Australian financial year (1 July – 30 June).
- `bot/timeutil.py` prefers the IANA database via `zoneinfo`; if it is
  unavailable (possible on some Windows installs) it falls back to a
  self-contained AEST/AEDT calculation using the official DST rules (DST
  starts first Sunday of October 02:00 local standard time; ends first
  Sunday of April 03:00 local daylight time). No `tzdata` dependency.

## Strategy reference

### `donchian` (default) — Donchian channel breakout 55/20

Ported from the reference `pos_donchian` of the cross-strategy experiment
(pre-specified 55/20 parameters, textbook Donchian):

- **Entry**: close breaks **strictly above** the highest close of the previous
  `entry_window` ticks (default 55) while flat → buy `order_size_aud`.
- **Exit**: close breaks **strictly below** the lowest close of the previous
  `exit_window` ticks (default 20) while in position → sell the **full BTC
  balance**.
- The channel **excludes the current tick** (`closes[i-window:i]`); signals
  fire only on the tick where the breakout/breakdown happens, never every
  tick while the condition holds; the strategy warms up until
  `entry_window` observations have accrued.
- Long-only: cash otherwise. Never sells short, never shorts.

### `dca` — dollar-cost averaging

Buys `amount_aud` every `interval_seconds` (first tick after start buys
immediately). Two modes:

- `fixed` (default): every buy is `amount_aud`.
- `value_avg`: each buy is scaled by the current price's weight relative to
  the mean weight since the first buy, `w = 1/price`:

      spend = amount_aud * w / mean(w)

  so more AUD is spent when price is low and less when high (the
  DCA-variants experiment's winner: it beat fixed DCA in 11 of 11 start-date
  windows over ten years). The **first buy is exactly `amount_aud`** (the
  mean of one weight is that weight — journalled as `weight 1.00x mean`),
  and a constant price reproduces fixed mode exactly.
- Implementation notes: the spend is rounded to 2 decimal places; a
  non-positive price or a spend that rounds to 0.00 AUD is **skipped and
  logged** (no order emitted); the strategy only scales `amount_aud` — fees
  stay with the paper engine, and the risk caps still apply to every buy.
- Buys only; never sells.

### `sma_cross` — moving-average crossover (demo)

Buy `order_size_aud` when the fast SMA crosses above the slow SMA (golden
cross); sell the full BTC balance on a death cross. Windows in ticks
(defaults 5/20).

## Test layout

```
tests/
  conftest.py          # shared fixtures (market/broker doubles, feed builders)
  unit/                # per-module tests (config, strategy, risk, engine,
                       # feed, paper-adjacent, journal, ato, timeutil, live)
  integration/         # cli + paper + engine wiring across modules
  regression/          # the six tests pinning the two fixed defects
                       # (feed-time logic clock; order-cap spares exits)
  e2e/                 # bdd.py harness + 3 Gherkin scenarios through the
                       # real pipeline on the bundled sample feed
```

- `tests/e2e/bdd.py` is a minimal, **dependency-free** BDD harness:
  `@given`/`@when`/`@then` step registry + Gherkin-ish parser +
  `run_scenario`. No pytest-bdd — the repo rule is stdlib + pytest only.
- E2E scenarios run the real pipeline (config → feed → strategy → engine →
  journal → ATO export) on the 600-tick sample feed, each in its own
  isolated temp base dir.
- Everything runs offline; CI re-verifies with a dead-proxy environment.
- Run everything with `python -m pytest` (`testpaths = ["tests"]`).

## Decisions (D-1 … D-5)

- **D-1 — Own funds only**: personal-use path under ASIC INFO 225; no AFSL,
  no AUSTRAC registration needed for the operator.
- **D-2 — Exchange**: Independent Reserve (public API, no auth in v1);
  BTC Markets was the shortlisted fallback.
- **D-3 — Scope**: start simple, paper-trade first — no real orders in v1.
- **D-4 — Language**: Python (3.11+), stdlib-heavy; `requests` is the only
  runtime dependency.
- **D-5 — Strategy upgrades**: both shipped — Donchian 55/20 as the default
  strategy, and a value-averaging DCA mode (w = 1/price, spend more when
  cheap).

## Known limitations

- **No live trading.** `bot/live.py` is a stub by design; placing real
  orders, key management and order lifecycle are out of scope for v1.
- **The ATO export trusts the journal, not the state file.** It is a pure
  journal replay: lots that pre-date the journal (e.g. a seeded position)
  are invisible to its FIFO, and an oversell can show a negative open
  position rather than crashing. Keep the journal intact.
- **Strategy history does not persist across restarts.** Donchian/sma_cross
  warm up from ticks seen in the current process; after a restart the
  channels/SMA rebuild from scratch (the paper portfolio, however, does
  persist).
- **Instant fills only.** No partial fills, no order book depth, no slippage
  or spread model, and no tax modelling — fills happen at `last`/`bid`/`ask`
  minus the configured fee rate; CGT consequences are the owner's problem
  (the export is a record-keeping aid).
- **Backtest journals append per base dir.** `bot backtest` always starts
  from a fresh broker but appends to `<base_dir>/backtest/journal.jsonl` —
  use a fresh base dir per run if you want isolated journals (the e2e suite
  does exactly that via temp dirs).
- **Single symbol, single strategy per process** (BTC/AUD via Independent
  Reserve's `Xbt`/`Aud` codes).
- **Sample feed is synthetic.** Backtests on it validate the machinery, not
  the strategy; see the research report's caveats for real-market results.
- **Journal grows without bound** — one JSONL line per event; rotate or
  archive long-running journals yourself.
