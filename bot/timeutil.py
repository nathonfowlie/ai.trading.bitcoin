"""Time helpers — stdlib only (no ``tzdata`` dependency allowed in v1).

All instants are stored and journaled in **UTC**.  ATO records additionally
carry Australia/Sydney local time.  We try :mod:`zoneinfo` first; if the IANA
database is unavailable (it can be missing on some Windows installs), we fall
back to a small, self-contained AEST/AEDT calculation using the official
Australian DST rules:

* DST starts: first Sunday of October, 02:00 local standard time (AEST -> AEDT)
* DST ends:   first Sunday of April, 03:00 local daylight time (AEDT -> AEST)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

AEST = timezone(timedelta(hours=10), "AEST")
AEDT = timezone(timedelta(hours=11), "AEDT")

try:  # Prefer the real IANA database when present.
    _SYDNEY: timezone | None = ZoneInfo("Australia/Sydney")
except ZoneInfoNotFoundError:  # pragma: no cover - depends on host tz database
    _SYDNEY = None


def utc_now() -> datetime:
    """Current time as an aware UTC datetime."""
    return datetime.now(timezone.utc)


def _first_sunday(year: int, month: int) -> datetime:
    """Naive datetime for the first Sunday of the given month/year at 00:00."""
    first = datetime(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7)


def _sydney_offset(utc_dt: datetime) -> timezone:
    """Return AEST or AEDT for a UTC instant using Australian DST rules."""
    year = utc_dt.year
    # DST starts first Sunday of October 02:00 AEST  ==  01:00 UTC-ish instant:
    start = _first_sunday(year, 10).replace(hour=2, tzinfo=timezone.utc) - timedelta(hours=10)
    # DST ends first Sunday of April 03:00 AEDT:
    end = _first_sunday(year, 4).replace(hour=3, tzinfo=timezone.utc) - timedelta(hours=11)
    # Southern-hemisphere DST spans the new year: in DST if we are on/after
    # this year's start, or before this year's end (i.e. Jan-Mar).
    in_dst = utc_dt >= start or utc_dt < end
    return AEDT if in_dst else AEST


def to_sydney(utc_dt: datetime) -> datetime:
    """Convert an aware UTC datetime to Australia/Sydney local time."""
    if utc_dt.tzinfo is None:
        raise ValueError("to_sydney expects an aware (UTC) datetime")
    if _SYDNEY is not None:
        return utc_dt.astimezone(_SYDNEY)
    return utc_dt.astimezone(_sydney_offset(utc_dt))


def sydney_now() -> datetime:
    """Current time in Australia/Sydney."""
    return to_sydney(utc_now())


def sydney_today(utc_dt: datetime | None = None) -> "datetime.date":
    """The Australia/Sydney calendar date for an instant (defaults to now).

    Used as the 'trading day' boundary for the daily realised-loss risk limit.
    """
    return (utc_dt or utc_now()).astimezone(
        _SYDNEY if _SYDNEY is not None else _sydney_offset(utc_dt or utc_now())
    ).date()


def iso_utc(utc_dt: datetime) -> str:
    """ISO-8601 UTC timestamp string (seconds precision, ``Z`` suffix)."""
    return utc_dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def iso_sydney(utc_dt: datetime) -> str:
    """ISO-8601 Australia/Sydney timestamp string with offset, e.g.
    ``2026-12-20T05:31:03+11:00``."""
    return to_sydney(utc_dt).isoformat(timespec="seconds")


def australian_financial_year(utc_dt: datetime) -> str:
    """Label the Australian financial year (1 July - 30 June) for an instant.

    ``2026-12-20`` -> ``"FY2026-27"``.
    """
    local = to_sydney(utc_dt)
    start_year = local.year if local.month >= 7 else local.year - 1
    return f"FY{start_year}-{str(start_year + 1)[2:]}"