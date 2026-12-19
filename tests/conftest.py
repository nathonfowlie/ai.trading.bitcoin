"""Shared test fixtures.

No test in this repository may hit the live network: everything runs on the
bundled sample fixture, in-process fakes, or injected fake HTTP sessions.
"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from bot.feed import MarketData
from bot.paper import PaperBroker


@pytest.fixture
def market():
    """A deterministic market tick (fixed UTC timestamp)."""
    return MarketData(
        primary="Xbt",
        secondary="Aud",
        timestamp=datetime(2026, 12, 20, 0, 0, 0, tzinfo=timezone.utc),
        last_price=50_000.0,
        bid=49_990.0,
        ask=50_010.0,
        volume_24h=20.0,
        source="test",
    )


@pytest.fixture
def broker(tmp_path):
    """A fresh paper broker with a temp state file."""
    return PaperBroker(
        initial_cash_aud=10_000.0,
        fee_rate=0.005,
        fill_price="last",
        state_path=tmp_path / "state" / "portfolio.json",
    )


class FakePortfolio:
    """Minimal portfolio view for strategy tests."""

    def __init__(self, btc_balance: float = 0.0, cash_aud: float = 10_000.0):
        self.btc_balance = btc_balance
        self.cash_aud = cash_aud


@pytest.fixture
def portfolio():
    return FakePortfolio()


class FakeSession:
    """Stand-in for ``requests.Session`` — replays canned responses.

    ``responses`` maps a URL substring to a canned response: either a single
    payload (returned as JSON with status 200) or an ``Exception`` instance
    (raised).  Use a **tuple** of responses to script a sequence (one per
    call — used for retry tests); the last item is sticky so "always fail"
    scenarios don't run dry mid-retry.  Lists are treated as single payloads.
    """

    def __init__(self, responses: dict[str, object]):
        self.responses = {k: (list(v) if isinstance(v, tuple) else [v]) for k, v in responses.items()}
        self.calls: list[tuple[str, dict | None]] = []

    def get(self, url: str, params: dict | None = None, timeout: float | None = None):
        self.calls.append((url, params))
        for key, queue in self.responses.items():
            if key in url:
                if not queue:
                    raise AssertionError(f"no canned response left for {url}")
                # Pop, but keep the last item sticky so "always fail"
                # scenarios don't run dry mid-retry.
                item = queue.pop(0) if len(queue) > 1 else queue[0]
                if isinstance(item, Exception):
                    raise item
                return SimpleNamespace(status_code=200, json=lambda payload=item: payload, text="")
        raise AssertionError(f"unexpected URL requested: {url}")

    def close(self):
        pass


def make_market(last_price: float, timestamp: datetime | None = None) -> MarketData:
    return MarketData(
        primary="Xbt",
        secondary="Aud",
        timestamp=timestamp or datetime(2026, 12, 20, tzinfo=timezone.utc),
        last_price=last_price,
        bid=None,
        ask=None,
        source="test",
    )