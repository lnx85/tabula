"""Tests of the next occurrence of a time, with daylight saving changes."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from custom_components.tabula.scheduler import next_occurrence, wall_time_to_utc

ROME = ZoneInfo("Europe/Rome")


def test_normal_day() -> None:
    moment = wall_time_to_utc(date(2026, 6, 1), time(8, 0), ROME)
    assert moment == datetime(2026, 6, 1, 6, 0, tzinfo=UTC)


def test_skipped_hour_fires_when_the_clocks_jump() -> None:
    # On 2026-03-29 the clocks go from 02:00 to 03:00 in Rome
    moment = wall_time_to_utc(date(2026, 3, 29), time(2, 30), ROME)
    assert moment == datetime(2026, 3, 29, 1, 0, tzinfo=UTC)
    assert moment.astimezone(ROME).time() == time(3, 0)


def test_repeated_hour_fires_once() -> None:
    # On 2026-10-25 the clocks go back from 03:00 to 02:00 in Rome
    first = wall_time_to_utc(date(2026, 10, 25), time(2, 30), ROME)
    assert first == datetime(2026, 10, 25, 0, 30, tzinfo=UTC)
    after = next_occurrence(time(2, 30), timedelta(), first, ROME)
    assert after == datetime(2026, 10, 26, 1, 30, tzinfo=UTC)


def test_next_occurrence() -> None:
    now = datetime(2026, 6, 1, 7, 0, tzinfo=UTC)
    assert next_occurrence(time(8, 0), timedelta(), now, ROME) == datetime(
        2026, 6, 2, 6, 0, tzinfo=UTC
    )
    assert next_occurrence(time(10, 0), timedelta(), now, ROME) == datetime(
        2026, 6, 1, 8, 0, tzinfo=UTC
    )


def test_offset_moves_across_midnight() -> None:
    now = datetime(2026, 6, 1, 21, 0, tzinfo=UTC)
    moment = next_occurrence(time(0, 10), timedelta(minutes=-20), now, ROME)
    assert moment == datetime(2026, 6, 1, 21, 50, tzinfo=UTC)
    assert moment.astimezone(ROME) == datetime(2026, 6, 1, 23, 50, tzinfo=ROME)


def test_default_time_zone() -> None:
    now = datetime(2026, 6, 1, 7, 0, tzinfo=UTC)
    assert next_occurrence(time(8, 0), timedelta(), now) > now
