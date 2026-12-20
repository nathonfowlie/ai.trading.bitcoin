"""Configuration loading and validation (stdlib ``tomllib``).

Paths in the config (state file, journal, sample-feed path) are resolved
**relative to the config file's directory**, so the bot behaves the same no
matter where it is invoked from.  Unknown keys are rejected with a clear
message — for a compliance tool, a typo'd setting should fail loudly, not be
silently ignored.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .errors import ConfigError
from .feed import DEFAULT_BASE_URL, PRIMARY_CODE, SECONDARY_CODE


@dataclass
class FeedConfig:
    source: str = "auto"  # auto | sample | independent_reserve
    base_url: str = DEFAULT_BASE_URL
    primary: str = PRIMARY_CODE  # Independent Reserve codes Bitcoin as Xbt
    secondary: str = SECONDARY_CODE
    timeout_s: float = 10.0
    max_retries: int = 3
    backoff_s: float = 0.5
    min_request_interval_s: float = 0.25
    sample_path: str | None = None  # None = bundled fixture


@dataclass
class StrategyConfig:
    type: str = "donchian"  # donchian | dca | sma_cross
    params: dict = field(default_factory=dict)


@dataclass
class RiskConfig:
    max_order_size_aud: float = 500.0
    max_total_position_aud: float = 5000.0
    max_daily_realised_loss_aud: float = 500.0
    max_open_orders: int = 10


@dataclass
class PaperConfig:
    initial_cash_aud: float = 10_000.0
    fee_rate: float = 0.005  # Independent Reserve base-tier taker: 0.5%
    fill_price: str = "last"  # last | bid | ask
    state_file: str = "state/portfolio.json"


@dataclass
class JournalConfig:
    file: str = "journal/events.jsonl"


@dataclass
class RunConfig:
    interval_s: float = 60.0


@dataclass
class Config:
    feed: FeedConfig = field(default_factory=FeedConfig)
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    paper: PaperConfig = field(default_factory=PaperConfig)
    journal: JournalConfig = field(default_factory=JournalConfig)
    run: RunConfig = field(default_factory=RunConfig)
    config_path: Path | None = None

    # -- resolved paths ------------------------------------------------------

    @property
    def base_dir(self) -> Path:
        return self.config_path.parent if self.config_path else Path.cwd()

    def resolve(self, relative: str | None, default: str) -> Path:
        """Resolve a configured path relative to the config file's directory."""
        value = relative if relative else default
        path = Path(value)
        if not path.is_absolute():
            path = self.base_dir / path
        return path

    @property
    def state_file(self) -> Path:
        return self.resolve(self.paper.state_file, "state/portfolio.json")

    @property
    def journal_file(self) -> Path:
        return self.resolve(self.journal.file, "journal/events.jsonl")

    @property
    def sample_feed_path(self) -> Path | None:
        if self.feed.sample_path:
            return self.resolve(self.feed.sample_path, "")
        return None


# -- validation helpers --------------------------------------------------------

_FEED_SOURCES = {"auto", "sample", "independent_reserve"}
_STRATEGY_TYPES = {"dca", "sma_cross", "donchian"}
_FILL_PRICES = {"last", "bid", "ask"}

_KNOWN_SECTIONS = {
    "feed": FeedConfig,
    "strategy": "strategy",
    "risk": RiskConfig,
    "paper": PaperConfig,
    "journal": JournalConfig,
    "run": RunConfig,
}


def _require(section: str, data: dict, key: str, expected: type, cfg_name: str):
    if key not in data:
        return None
    value = data[key]
    if not isinstance(value, expected) or isinstance(value, bool):
        raise ConfigError(f"[{section}] {key} must be a {expected.__name__}, got {value!r}")
    return value


def _parse_feed(data: dict) -> FeedConfig:
    cfg = FeedConfig()
    cfg.source = _require("feed", data, "source", str, "feed") or cfg.source
    if cfg.source not in _FEED_SOURCES:
        raise ConfigError(f"[feed] source must be one of {sorted(_FEED_SOURCES)}, got {cfg.source!r}")
    cfg.base_url = _require("feed", data, "base_url", str, "feed") or cfg.base_url
    cfg.primary = _require("feed", data, "primary", str, "feed") or cfg.primary
    cfg.secondary = _require("feed", data, "secondary", str, "feed") or cfg.secondary
    cfg.timeout_s = float(_require("feed", data, "timeout_s", (int, float), "feed") or cfg.timeout_s)
    cfg.max_retries = int(_require("feed", data, "max_retries", int, "feed") or cfg.max_retries)
    cfg.backoff_s = float(_require("feed", data, "backoff_s", (int, float), "feed") or cfg.backoff_s)
    cfg.min_request_interval_s = float(
        _require("feed", data, "min_request_interval_s", (int, float), "feed") or cfg.min_request_interval_s
    )
    cfg.sample_path = _require("feed", data, "sample_path", str, "feed")
    _reject_unknown("feed", data, {"source", "base_url", "primary", "secondary", "timeout_s",
                                   "max_retries", "backoff_s", "min_request_interval_s", "sample_path"})
    return cfg


def _parse_strategy(data: dict) -> StrategyConfig:
    cfg = StrategyConfig()
    cfg.type = _require("strategy", data, "type", str, "strategy") or cfg.type
    if cfg.type not in _STRATEGY_TYPES:
        raise ConfigError(f"[strategy] type must be one of {sorted(_STRATEGY_TYPES)}, got {cfg.type!r}")
    params = _require("strategy", data, "params", dict, "strategy")
    cfg.params = dict(params) if params else {}
    allowed = {
        "dca": {"amount_aud", "interval_seconds", "mode"},
        "sma_cross": {"fast", "slow", "order_size_aud"},
        "donchian": {"entry_window", "exit_window", "order_size_aud"},
    }
    unknown = set(cfg.params) - allowed[cfg.type]
    if unknown:
        raise ConfigError(
            f"[strategy] unknown params {sorted(unknown)} for type {cfg.type!r} "
            f"(allowed: {sorted(allowed[cfg.type])})"
        )
    _reject_unknown("strategy", data, {"type", "params"})
    return cfg


def _parse_risk(data: dict) -> RiskConfig:
    cfg = RiskConfig()
    for key in ("max_order_size_aud", "max_total_position_aud", "max_daily_realised_loss_aud"):
        value = _require("risk", data, key, (int, float), "risk")
        if value is not None:
            value = float(value)
            if value <= 0:
                raise ConfigError(f"[risk] {key} must be positive, got {value}")
            setattr(cfg, key, value)
    value = _require("risk", data, "max_open_orders", int, "risk")
    if value is not None:
        if value < 0:
            raise ConfigError(f"[risk] max_open_orders must be >= 0, got {value}")
        cfg.max_open_orders = int(value)
    _reject_unknown("risk", data, {"max_order_size_aud", "max_total_position_aud",
                                   "max_daily_realised_loss_aud", "max_open_orders"})
    return cfg


def _parse_paper(data: dict) -> PaperConfig:
    cfg = PaperConfig()
    value = _require("paper", data, "initial_cash_aud", (int, float), "paper")
    if value is not None:
        if float(value) <= 0:
            raise ConfigError(f"[paper] initial_cash_aud must be positive, got {value}")
        cfg.initial_cash_aud = float(value)
    value = _require("paper", data, "fee_rate", (int, float), "paper")
    if value is not None:
        if not 0.0 <= float(value) <= 0.05:
            raise ConfigError(f"[paper] fee_rate must be between 0 and 0.05, got {value}")
        cfg.fee_rate = float(value)
    cfg.fill_price = _require("paper", data, "fill_price", str, "paper") or cfg.fill_price
    if cfg.fill_price not in _FILL_PRICES:
        raise ConfigError(f"[paper] fill_price must be one of {sorted(_FILL_PRICES)}, got {cfg.fill_price!r}")
    cfg.state_file = _require("paper", data, "state_file", str, "paper") or cfg.state_file
    _reject_unknown("paper", data, {"initial_cash_aud", "fee_rate", "fill_price", "state_file"})
    return cfg


def _parse_journal(data: dict) -> JournalConfig:
    cfg = JournalConfig()
    cfg.file = _require("journal", data, "file", str, "journal") or cfg.file
    _reject_unknown("journal", data, {"file"})
    return cfg


def _parse_run(data: dict) -> RunConfig:
    cfg = RunConfig()
    value = _require("run", data, "interval_s", (int, float), "run")
    if value is not None:
        if float(value) <= 0:
            raise ConfigError(f"[run] interval_s must be positive, got {value}")
        cfg.interval_s = float(value)
    _reject_unknown("run", data, {"interval_s"})
    return cfg


def _reject_unknown(section: str, data: dict, known: set[str]) -> None:
    unknown = set(data) - known
    if unknown:
        raise ConfigError(
            f"[{section}] unknown key(s) {sorted(unknown)}; known keys: {sorted(known)}"
        )


def load_config(path: Path | str) -> Config:
    """Load and validate a TOML config file.

    Raises :class:`~bot.errors.ConfigError` with a precise message on any
    problem (missing file, bad TOML, unknown section/key, out-of-range value).
    """
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"config file not found: {path}")
    try:
        raw_bytes = path.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):  # tolerate UTF-8 BOM (Windows editors)
            raw_bytes = raw_bytes[3:]
        raw = tomllib.loads(raw_bytes.decode("utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"config file {path} is not valid TOML: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise ConfigError(f"config file {path} is not valid UTF-8: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigError(f"config file {path} must be a TOML table at the top level")

    unknown_sections = set(raw) - set(_KNOWN_SECTIONS)
    if unknown_sections:
        raise ConfigError(
            f"unknown config section(s) {sorted(unknown_sections)}; "
            f"known sections: {sorted(_KNOWN_SECTIONS)}"
        )

    config = Config(
        feed=_parse_feed(raw.get("feed", {})),
        strategy=_parse_strategy(raw.get("strategy", {})),
        risk=_parse_risk(raw.get("risk", {})),
        paper=_parse_paper(raw.get("paper", {})),
        journal=_parse_journal(raw.get("journal", {})),
        run=_parse_run(raw.get("run", {})),
        config_path=path.resolve(),
    )
    return config