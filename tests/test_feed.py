"""Feed tests — all offline: bundled fixture + fake HTTP sessions.

These tests must never touch the live network; the Independent Reserve feed
is exercised through an injected fake ``requests.Session``.
"""

from __future__ import annotations

import json

import pytest

from bot.errors import FeedError
from bot.feed import (
    SAMPLE_FEED_PATH,
    IndependentReserveFeed,
    MarketData,
    SampleFeed,
    build_feed,
)
from tests.conftest import FakeSession


# -- SampleFeed -----------------------------------------------------------------


def test_sample_feed_bundled_fixture_loads():
    feed = SampleFeed()
    tick = feed.get_market_data()
    assert isinstance(tick, MarketData)
    assert tick.primary == "Xbt"
    assert tick.secondary == "Aud"
    assert tick.last_price > 0
    assert tick.timestamp.tzinfo is not None


def test_sample_feed_advances_and_cycles():
    feed = SampleFeed(SAMPLE_FEED_PATH, cycle=True)
    first = feed.get_market_data()
    second = feed.get_market_data()
    assert first.timestamp < second.timestamp  # fixture is chronological

    # Exhaust it, then confirm cycling restarts from the beginning.
    feed._index = len(feed._ticks)
    assert feed.exhausted
    wrapped = feed.get_market_data()
    assert wrapped.timestamp == first.timestamp


def test_sample_feed_no_cycle_raises_when_exhausted():
    feed = SampleFeed(SAMPLE_FEED_PATH, cycle=False)
    feed._index = len(feed._ticks)
    with pytest.raises(FeedError):
        feed.get_market_data()


def test_sample_feed_custom_path(tmp_path):
    fixture = tmp_path / "mini.json"
    fixture.write_text(
        json.dumps({"ticks": [{"timestamp": "2026-01-01T00:00:00Z", "last_price": 100.0}]}),
        encoding="utf-8",
    )
    feed = SampleFeed(fixture)
    tick = feed.get_market_data()
    assert tick.last_price == 100.0


def test_sample_feed_missing_file_raises(tmp_path):
    with pytest.raises(FeedError):
        SampleFeed(tmp_path / "nope.json")


# -- IndependentReserveFeed (fake session) ---------------------------------------

SUMMARY_PAYLOAD = {
    "DayHighestPrice": 73681.69,
    "DayLowestPrice": 69986.79,
    "CurrentLowestOfferPrice": 72281.36,
    "CurrentHighestBidPrice": 72141.35,
    "LastPrice": 72141.09,
    "PrimaryCurrencyCode": "Xbt",
    "SecondaryCurrencyCode": "Aud",
    "DayVolumeXbt": 20.25,
    "CreatedTimestampUtc": "2026-12-19T18:31:03.0420262Z",
}


def make_live_feed(session) -> IndependentReserveFeed:
    return IndependentReserveFeed(
        session=session,
        backoff_s=0.0,
        min_request_interval_s=0.0,
        max_retries=3,
    )


def test_live_feed_parses_market_summary():
    session = FakeSession({
        "GetValidSecondaryCurrencyCodes": ["Aud", "Usd", "Nzd", "Sgd"],
        "GetMarketSummary": SUMMARY_PAYLOAD,
    })
    feed = make_live_feed(session)
    data = feed.get_market_data()
    assert data.last_price == 72141.09
    assert data.bid == 72141.35
    assert data.ask == 72281.36
    assert data.volume_24h == 20.25
    assert data.source == "independent_reserve"
    assert data.symbol == "Xbt-Aud"


def test_live_feed_discovers_secondary_codes_at_runtime():
    session = FakeSession({
        "GetValidSecondaryCurrencyCodes": ["Aud", "Usd"],
        "GetMarketSummary": SUMMARY_PAYLOAD,
    })
    feed = make_live_feed(session)
    feed.get_market_data()  # triggers discovery + summary in one go
    # The summary request must carry the discovered code.
    summary_call = next(c for c in session.calls if "GetMarketSummary" in c[0])
    assert summary_call[1]["secondaryCurrencyCode"] == "Aud"


def test_live_feed_case_insensitive_secondary_match():
    session = FakeSession({
        "GetValidSecondaryCurrencyCodes": ["AUD"],
        "GetMarketSummary": {**SUMMARY_PAYLOAD, "SecondaryCurrencyCode": "AUD"},
    })
    feed = make_live_feed(session)
    assert feed.resolve_secondary_code() == "AUD"


def test_live_feed_missing_aud_code_raises():
    session = FakeSession({"GetValidSecondaryCurrencyCodes": ["Usd", "Sgd"]})
    feed = make_live_feed(session)
    with pytest.raises(FeedError, match="not available"):
        feed.get_market_data()


def test_live_feed_retries_then_succeeds():
    session = FakeSession({
        "GetValidSecondaryCurrencyCodes": ["Aud"],
        "GetMarketSummary": (
            ConnectionError("boom"),
            ConnectionError("boom"),
            SUMMARY_PAYLOAD,
        ),
    })
    feed = make_live_feed(session)
    data = feed.get_market_data()
    assert data.last_price == 72141.09
    summary_calls = [c for c in session.calls if "GetMarketSummary" in c[0]]
    assert len(summary_calls) == 3


def test_live_feed_gives_up_after_max_retries():
    session = FakeSession({
        "GetValidSecondaryCurrencyCodes": ["Aud"],
        "GetMarketSummary": ConnectionError("down"),
    })
    feed = make_live_feed(session)
    feed.max_retries = 2
    with pytest.raises(FeedError, match="failed after 2 attempts"):
        feed.get_market_data()


def test_live_feed_accepts_misspelled_volume_field():
    payload = {k: v for k, v in SUMMARY_PAYLOAD.items() if k != "DayVolumeXbt"}
    payload["DayVolumeXbtInSecondaryCurrrency"] = 18.6  # the live API's typo
    session = FakeSession({
        "GetValidSecondaryCurrencyCodes": ["Aud"],
        "GetMarketSummary": payload,
    })
    data = make_live_feed(session).get_market_data()
    assert data.volume_24h == 18.6


def test_live_feed_missing_last_price_raises():
    session = FakeSession({
        "GetValidSecondaryCurrencyCodes": ["Aud"],
        "GetMarketSummary": {"PrimaryCurrencyCode": "Xbt"},
    })
    with pytest.raises(FeedError, match="LastPrice"):
        make_live_feed(session).get_market_data()


# -- build_feed -------------------------------------------------------------------


def test_build_feed_sources():
    assert isinstance(build_feed("sample"), SampleFeed)
    assert isinstance(build_feed("auto"), IndependentReserveFeed)
    assert isinstance(build_feed("independent_reserve"), IndependentReserveFeed)
    with pytest.raises(FeedError):
        build_feed("btc-markets")