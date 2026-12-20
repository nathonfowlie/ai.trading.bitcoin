"""Tests for time helpers: UTC/Sydney conversion, DST rules, financial years.

These exercise the stdlib-only Australia/Sydney implementation (with or
without the IANA database present — both paths must agree).
"""

from __future__ import annotations

from datetime import datetime

import pytest

from bot.timeutil import (
    australian_financial_year,
    iso_sydney,
    iso_utc,
    sydney_today,
    to_sydney,
)


def utc(s: str) -> datetime:
    return datetime.fromisoformat(s)


# -- standard vs daylight saving ------------------------------------------------


@pytest.mark.parametrize(
    "instant,expected_offset_hours,expected_label",
    [
        # January: AEDT (+11)
        ("2026-01-15T12:00:00+00:00", 11, "+11:00"),
        # July: AEST (+10)
        ("2026-07-15T12:00:00+00:00", 10, "+10:00"),
        # DST start: first Sunday of Oct 2026 = Oct 4, 02:00 AEST = Oct 3 16:00 UTC
        ("2026-10-03T15:59:59+00:00", 10, "+10:00"),
        ("2026-10-03T16:00:00+00:00", 11, "+11:00"),
        # DST end: first Sunday of April 2026 = Apr 5, 03:00 AEDT = Apr 4 16:00 UTC
        ("2026-04-04T15:59:59+00:00", 11, "+11:00"),
        ("2026-04-04T16:00:00+00:00", 10, "+10:00"),
    ],
)
def test_sydney_offsets(instant, expected_offset_hours, expected_label):
    local = to_sydney(utc(instant))
    assert local.utcoffset().total_seconds() == expected_offset_hours * 3600
    assert expected_label in local.isoformat()


def test_sydney_wall_clock_values():
    # 2026-12-20T00:00Z is 11:00 AEDT on the same day (summer).
    assert to_sydney(utc("2026-12-20T00:00:00+00:00")).hour == 11
    # 2026-07-20T00:00Z is 10:00 AEST.
    assert to_sydney(utc("2026-07-20T00:00:00+00:00")).hour == 10


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        to_sydney(datetime(2026, 12, 20))


def test_sydney_today_boundary():
    # 13:30Z on Dec 19 is already Dec 20 in Sydney (+11).
    assert sydney_today(utc("2026-12-19T13:30:00+00:00")).day == 20
    # 12:59Z on Dec 19 is still Dec 19 in Sydney.
    assert sydney_today(utc("2026-12-19T12:59:00+00:00")).day == 19


# -- formatting -------------------------------------------------------------------


def test_iso_utc_format():
    assert iso_utc(utc("2026-12-20T05:31:03.123456+00:00")) == "2026-12-20T05:31:03Z"


def test_iso_sydney_format():
    assert iso_sydney(utc("2026-12-20T05:31:03+00:00")) == "2026-12-20T16:31:03+11:00"


# -- financial years ----------------------------------------------------------------


@pytest.mark.parametrize(
    "instant,expected",
    [
        ("2026-12-20T00:00:00+00:00", "FY2026-27"),  # current (Dec 2026)
        # FY boundary is Sydney midnight: Jun 30 23:00 AEST = 13:00 UTC.
        ("2026-06-30T13:00:00+00:00", "FY2025-26"),  # last hour of FY25-26
        ("2026-06-30T14:00:00+00:00", "FY2026-27"),  # first hour of FY26-27
        ("2026-07-01T00:00:00+00:00", "FY2026-27"),
        ("2025-08-01T00:00:00+00:00", "FY2025-26"),
    ],
)
def test_australian_financial_year(instant, expected):
    assert australian_financial_year(utc(instant)) == expected