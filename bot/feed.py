"""Market-data feeds.

* :class:`MarketFeed` — the interface every feed implements (swap-friendly:
  BTC Markets or any other venue can be added later without touching the rest
  of the bot).
* :class:`IndependentReserveFeed` — live data from Independent Reserve's
  **public** (unauthenticated) REST API.  Bitcoin is coded ``Xbt`` on this
  exchange; the AUD secondary-currency code is discovered at runtime via
  ``GetValidSecondaryCurrencyCodes`` and handled gracefully.
* :class:`SampleFeed` — a bundled, deterministic fixture for offline runs,
  backtests and tests.  No test in this repo may hit the live network.

The engine (``bot.engine``) wires the fallback: when the configured source is
``auto`` and the live feed fails, it switches to the sample feed and journals
the switch.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol, runtime_checkable

from .errors import FeedError
from .timeutil import utc_now

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.independentreserve.com"
SAMPLE_FEED_PATH = Path(__file__).resolve().parent / "data" / "sample_feed.json"

#: Exchange currency codes (Independent Reserve convention).
PRIMARY_CODE = "Xbt"
SECONDARY_CODE = "Aud"


@dataclass(frozen=True)
class MarketData:
    """One market snapshot for a currency pair."""

    primary: str
    secondary: str
    timestamp: datetime  # aware, UTC
    last_price: float
    bid: float | None = None
    ask: float | None = None
    volume_24h: float | None = None
    source: str = "sample"

    @property
    def symbol(self) -> str:
        return f"{self.primary}-{self.secondary}"

    def as_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "timestamp": self.timestamp.isoformat(),
            "last_price": self.last_price,
            "bid": self.bid,
            "ask": self.ask,
            "volume_24h": self.volume_24h,
            "source": self.source,
        }


@runtime_checkable
class MarketFeed(Protocol):
    """Interface for market-data providers."""

    name: str

    def get_market_data(self) -> MarketData:
        """Return the latest :class:`MarketData`, or raise :class:`FeedError`."""
        ...

    def close(self) -> None:
        """Release any underlying resources (HTTP sessions etc.)."""
        ...


# ---------------------------------------------------------------------------
# Live feed: Independent Reserve public API
# ---------------------------------------------------------------------------


class IndependentReserveFeed:
    """Live BTC-AUD market data from Independent Reserve's public API.

    Public methods need no authentication and no API keys are read or stored
    anywhere in v1.  Base URL: ``https://api.independentreserve.com``.

    Relevant public endpoints (all GET, JSON responses):

    * ``/public/GetValidPrimaryCurrencyCodes``
    * ``/public/GetValidSecondaryCurrencyCodes``
    * ``/public/GetMarketSummary?primaryCurrencyCode=Xbt&secondaryCurrencyCode=Aud``
      (used for market data: ``LastPrice``, ``CurrentHighestBidPrice``,
      ``CurrentLowestOfferPrice``, ``DayVolumeXbt``)
    """

    name = "independent_reserve"

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        primary: str = PRIMARY_CODE,
        secondary: str = SECONDARY_CODE,
        timeout_s: float = 10.0,
        max_retries: int = 3,
        backoff_s: float = 0.5,
        min_request_interval_s: float = 0.25,
        session=None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.primary = primary
        self.secondary = secondary
        self.timeout_s = timeout_s
        self.max_retries = max(1, int(max_retries))
        self.backoff_s = backoff_s
        self.min_request_interval_s = min_request_interval_s
        self._session = session
        self._last_request_ts = 0.0
        self._secondary_codes: list[str] | None = None

    # -- HTTP plumbing -----------------------------------------------------

    def _get_session(self):
        if self._session is None:
            try:
                import requests  # the only external dependency, imported lazily
            except ImportError as exc:  # pragma: no cover
                raise FeedError(
                    "the 'requests' package is required for live market data "
                    "(pip install requests); use [feed] source = \"sample\" to run offline"
                ) from exc
            self._session = requests.Session()
        return self._session

    def _throttle(self) -> None:
        """Very small rate limiter: keep a minimum gap between requests."""
        if self.min_request_interval_s <= 0:
            return
        wait = self.min_request_interval_s - (time.monotonic() - self._last_request_ts)
        if wait > 0:
            time.sleep(wait)
        self._last_request_ts = time.monotonic()

    def _get_json(self, path: str, params: dict | None = None) -> dict | list:
        """GET a public endpoint with simple retry/backoff.

        Raises :class:`FeedError` once all retries are exhausted.
        """
        url = f"{self.base_url}{path}"
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            self._throttle()
            try:
                response = self._get_session().get(
                    url, params=params, timeout=self.timeout_s
                )
                status = getattr(response, "status_code", 200)
                if status != 200:
                    raise FeedError(f"HTTP {status} from {path}: {getattr(response, 'text', '')[:200]}")
                return response.json()
            except FeedError:
                raise
            except Exception as exc:  # network errors, JSON decode errors, ...
                last_error = exc
                if attempt < self.max_retries:
                    delay = self.backoff_s * (2 ** (attempt - 1))
                    log.warning(
                        "IR API %s attempt %d/%d failed (%s); retrying in %.1fs",
                        path, attempt, self.max_retries, exc, delay,
                    )
                    time.sleep(delay)
        raise FeedError(f"IR API {path} failed after {self.max_retries} attempts: {last_error}")

    # -- public API methods --------------------------------------------------

    def get_valid_secondary_currency_codes(self) -> list[str]:
        """Discover valid secondary currency codes (e.g. Aud, Usd, Nzd, Sgd).

        Cached after the first successful call.  The bot uses this to verify
        at runtime that the configured secondary code (AUD) really exists on
        the exchange, instead of hard-coding it.
        """
        if self._secondary_codes is None:
            codes = self._get_json("/public/GetValidSecondaryCurrencyCodes")
            if not isinstance(codes, list):
                raise FeedError(f"unexpected GetValidSecondaryCurrencyCodes response: {codes!r}")
            self._secondary_codes = [str(c) for c in codes]
            log.debug("valid secondary currency codes: %s", self._secondary_codes)
        return self._secondary_codes

    def resolve_secondary_code(self) -> str:
        """Return the exchange's canonical code for the configured secondary.

        Raises :class:`FeedError` (gracefully handled by the engine's fallback)
        if the configured code is not among the valid codes.
        """
        codes = self.get_valid_secondary_currency_codes()
        wanted = self.secondary.lower()
        for code in codes:
            if code.lower() == wanted:
                return code
        raise FeedError(
            f"secondary currency code {self.secondary!r} not available on Independent Reserve "
            f"(valid codes: {', '.join(codes)})"
        )

    def get_market_summary(self) -> dict:
        """Raw ``GetMarketSummary`` payload for the configured pair."""
        self.resolve_secondary_code()  # validate/normalise at runtime
        secondary = self._secondary_codes and next(
            (c for c in self._secondary_codes if c.lower() == self.secondary.lower()),
            self.secondary,
        )
        data = self._get_json(
            "/public/GetMarketSummary",
            params={
                "primaryCurrencyCode": self.primary,
                "secondaryCurrencyCode": secondary,
            },
        )
        if not isinstance(data, dict):
            raise FeedError(f"unexpected GetMarketSummary response: {data!r}")
        return data

    def get_market_data(self) -> MarketData:
        summary = self.get_market_summary()
        try:
            last_price = float(summary["LastPrice"])
        except (KeyError, TypeError, ValueError) as exc:
            raise FeedError(f"GetMarketSummary missing/invalid LastPrice: {summary!r}") from exc
        if last_price <= 0:
            raise FeedError(f"GetMarketSummary returned non-positive LastPrice: {last_price}")

        def _opt(key: str) -> float | None:
            value = summary.get(key)
            try:
                return float(value) if value is not None else None
            except (TypeError, ValueError):
                return None

        # NOTE: the live API historically misspells this field
        # ("DayVolumeXbtInSecondaryCurrrency"); accept both spellings.
        volume = _opt("DayVolumeXbt")
        if volume is None:
            volume = _opt("DayVolumeXbtInSecondaryCurrrency")

        timestamp = utc_now()
        created = summary.get("CreatedTimestampUtc")
        if isinstance(created, str):
            try:
                timestamp = datetime.fromisoformat(created.replace("Z", "+00:00"))
            except ValueError:
                pass

        return MarketData(
            primary=str(summary.get("PrimaryCurrencyCode", self.primary)),
            secondary=str(summary.get("SecondaryCurrencyCode", self.secondary)),
            timestamp=timestamp,
            last_price=last_price,
            bid=_opt("CurrentHighestBidPrice"),
            ask=_opt("CurrentLowestOfferPrice"),
            volume_24h=volume,
            source=self.name,
        )

    def close(self) -> None:
        if self._session is not None and hasattr(self._session, "close"):
            try:
                self._session.close()
            except Exception:  # pragma: no cover - best effort
                pass
        self._session = None


# ---------------------------------------------------------------------------
# Offline feed: bundled sample fixture
# ---------------------------------------------------------------------------


class SampleFeed:
    """Deterministic bundled market-data fixture.

    Reads ``bot/data/sample_feed.json`` (synthetic, clearly labelled) and
    returns one tick per :meth:`get_market_data` call.  When the fixture is
    exhausted it optionally cycles back to the start so long runs and
    backtests keep working.
    """

    name = "sample"

    def __init__(self, path: Path | str | None = None, cycle: bool = True) -> None:
        self.path = Path(path) if path else SAMPLE_FEED_PATH
        self.cycle = cycle
        self._ticks: list[dict] = []
        self._index = 0
        self._cycled = False
        self._load()

    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise FeedError(f"cannot read sample feed {self.path}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise FeedError(f"sample feed {self.path} is not valid JSON: {exc}") from exc
        ticks = raw.get("ticks") if isinstance(raw, dict) else raw
        if not isinstance(ticks, list) or not ticks:
            raise FeedError(f"sample feed {self.path} contains no ticks")
        self._ticks = ticks

    @property
    def exhausted(self) -> bool:
        return self._index >= len(self._ticks)

    def get_market_data(self) -> MarketData:
        if self.exhausted:
            if not self.cycle:
                raise FeedError("sample feed exhausted (cycle disabled)")
            if not self._cycled:
                log.debug("sample feed exhausted; cycling back to start")
                self._cycled = True
            self._index = 0
        tick = dict(self._ticks[self._index])
        self._index += 1

        timestamp_raw = tick.get("timestamp")
        try:
            timestamp = (
                datetime.fromisoformat(str(timestamp_raw).replace("Z", "+00:00"))
                if timestamp_raw
                else utc_now()
            )
        except ValueError:
            timestamp = utc_now()
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        return MarketData(
            primary=str(tick.get("primary", PRIMARY_CODE)),
            secondary=str(tick.get("secondary", SECONDARY_CODE)),
            timestamp=timestamp,
            last_price=float(tick["last_price"]),
            bid=float(tick["bid"]) if tick.get("bid") is not None else None,
            ask=float(tick["ask"]) if tick.get("ask") is not None else None,
            volume_24h=float(tick["volume_24h"]) if tick.get("volume_24h") is not None else None,
            source=self.name,
        )

    def close(self) -> None:  # nothing to release
        pass


def build_feed(
    source: str = "auto",
    *,
    sample_path: Path | str | None = None,
    **live_kwargs,
) -> MarketFeed:
    """Build a feed for the configured ``source``.

    ``auto`` starts with the live Independent Reserve feed; the engine is
    responsible for falling back to :class:`SampleFeed` (and journaling the
    switch) when the live feed raises :class:`FeedError`.
    """
    source = (source or "auto").lower()
    if source == "sample":
        return SampleFeed(sample_path)
    if source in ("auto", "independent_reserve", "live"):
        return IndependentReserveFeed(**live_kwargs)
    raise FeedError(f"unknown feed source {source!r} (expected auto|sample|independent_reserve)")