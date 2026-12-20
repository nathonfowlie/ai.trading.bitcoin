# User guide — bitcoin-trading-bot v1

A **paper-trading** bitcoin bot for your own funds. It reads market data
(Independent Reserve public API, with a bundled offline sample feed), applies
a pre-specified strategy to simulated orders, and journals every event so you
have ATO-ready records if you ever move to real trading.

**v1 never places a real order.** No exchange API keys are read or stored
anywhere, no money moves, and the live-trading module
([`bot/live.py`](../bot/live.py)) is a deliberate stub that raises
`NotImplementedError`.

---

## Compliance notes (read this first)

- **Your own funds only.** This bot is built for the personal-use path: you
  trade your own money on your own account. Under ASIC INFO 225, managing
  your own funds does not require an Australian Financial Services Licence.
- **No AFSL / AUSTRAC registration for the operator.** Because v1 only
  paper-trades your own funds and never holds or moves anyone else's money,
  no AFSL or AUSTRAC dealer registration is needed for running it.
- **The exchange is registered.** If you later trade for real, Independent
  Reserve is an AUSTRAC-registered Australian digital currency exchange —
  but that registration is the exchange's, not this bot's.
- **ATO records are prepared, not filed.** The bot produces FIFO cost-basis
  trade records grouped by Australian financial year. You (or your
  accountant) remain responsible for declaring capital gains and filing your
  tax return. Crypto gains are CGT events under Australian tax law.
- **This is not legal or tax advice.** Consult a qualified professional about
  your own circumstances.

## Requirements

- Python **3.11 or newer** (3.12 / 3.13 tested in CI).
- Internet access is optional — the bundled sample feed works fully offline.
- The only runtime dependency is `requests` (used for the live feed; not
  needed for offline/backtest runs).

## Install

From the repository root:

```bash
pip install -e ".[dev]"
```

This installs the `bot` command and `pytest` (dev extra) into your
environment. Check it works:

```bash
bot --version
```

## Configure

Copy the example config and adjust it:

```bash
copy config.example.toml config.toml   # Windows
# cp config.example.toml config.toml   # macOS/Linux
```

All paths in the config are resolved relative to the config file's directory.
Every setting is optional — the values in the example are the defaults.

### `[feed]` — where market data comes from

| `source` | Behaviour |
| --- | --- |
| `"auto"` (default) | Try the Independent Reserve live API; fall back to the bundled sample feed if the network fails (the switch is journaled). |
| `"sample"` | Bundled synthetic fixture only — fully offline. |
| `"independent_reserve"` | Live only; fails loudly instead of falling back. |

The live feed uses Independent Reserve's **public** REST API (no auth, no
keys). Bitcoin is coded `Xbt` on that exchange; the AUD side is discovered at
runtime. Retry/timeout/rate-limit knobs (`timeout_s`, `max_retries`,
`backoff_s`, `min_request_interval_s`) are all optional.

### `[strategy]` — what the bot does

Three strategies ship with the bot:

- **`donchian`** (default) — Donchian channel breakout. Buy `order_size_aud`
  when the price closes above the prior `entry_window`-day high (default
  55); sell the full BTC balance when it closes below the prior
  `exit_window`-day low (default 20). Long-only: cash otherwise.
- **`dca`** — buy `amount_aud` every `interval_seconds`. With
  `mode = "value_avg"` it spends more AUD when the price is low
  (weight = 1/price); the first buy is exactly `amount_aud`.
- **`sma_cross`** — demo strategy: buy on a fast/slow SMA golden cross, sell
  the full balance on a death cross.

Example (the default, written out):

```toml
[strategy]
type = "donchian"

[strategy.params]
entry_window = 55
exit_window = 20
order_size_aud = 250.0
```

### `[risk]` — conservative limits

Every rejection is journaled with its reason:

- `max_order_size_aud` (default 500) — largest single **buy**. Closing sells
  are exempt so a position can always be exited.
- `max_total_position_aud` (default 5000) — largest total BTC position value.
- `max_daily_realised_loss_aud` (default 500) — a realised loss of this size
  halts trading for the rest of the (feed) day.
- `max_open_orders` (default 10) — v1 fills instantly, so this rarely binds.

### `[paper]` — the simulated portfolio

- `initial_cash_aud` (10000) — starting cash for a fresh portfolio.
- `fee_rate` (0.005) — 0.5% taker, Independent Reserve's base tier.
- `fill_price` — `"last"`, `"bid"` or `"ask"`.
- `state_file` — where the simulated portfolio is persisted between runs
  (e.g. `state/portfolio.json`).

### `[journal]` and `[run]`

- `file` — append-only JSONL event log (default `journal/events.jsonl`).
- `interval_s` — seconds between ticks in continuous mode (default 60).

## Run it

### Backtest (recommended first step)

Replays the bundled 600-tick sample feed in an **isolated** portfolio — it
never touches your persisted state:

```bash
bot backtest --config config.toml --export reports
```

Use `--ticks N` to replay only the first N ticks. With `--export DIR` it also
writes the ATO export files (see below).

### Paper-trade continuously

```bash
bot run --config config.toml            # until you stop it
bot run --config config.toml --once     # a single tick, then exit
bot run --config config.toml --max-ticks 40   # stop after 40 ticks (demo aid)
```

`bot run` loads and updates the persisted portfolio state, so it picks up
where it left off. With `source = "auto"` it uses live market data when the
network is up and the sample feed otherwise.

### Export ATO records

```bash
bot export --config config.toml --out reports
```

Reads the journal and writes, into `reports/`:

- `trades.csv` / `trades.json` — one record per simulated trade, with both
  UTC and Australia/Sydney timestamps, financial year, fees, and FIFO
  realised gain per sale.
- `summary.json` — realised gains via FIFO cost basis, grouped by Australian
  financial year.

`--journal PATH` overrides the journal path from the config.

**What to do with these files:** keep them with your tax records. If you ever
trade real money on Independent Reserve, reconcile these records against the
exchange's own transaction history and give both to your accountant. The bot
does not file anything for you.

## Safety notes

- **Paper trading only in v1.** `bot/live.py` is a stub; there is no code
  path that places a real order, and no credentials are read anywhere.
- **Never put secrets in `config.toml`** — v1 does not need any, and the
  config is committed example-only.
- The bundled sample feed (`bot/data/sample_feed.json`) is synthetic and
  clearly labelled; backtests on it are not investment advice.
- Strategy choices in this repo come from a research exercise
  (see [`research/`](../research/)) with explicit caveats — past or
  simulated performance says nothing about future results.
