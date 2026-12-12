"""Next occurrence of a wall-clock time, across daylight saving changes."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta, tzinfo

from homeassistant.util import dt as dt_util


# Return the local wall-clock time of a UTC timestamp, without time zone
def _wall(timestamp: int, zone: tzinfo) -> datetime:
    return datetime.fromtimestamp(timestamp, UTC).astimezone(zone).replace(tzinfo=None)


# Return when a day reaches a wall-clock time: the first one of a repeated hour,
# the end of the gap for an hour skipped by the clocks
def wall_time_to_utc(day: date, at: time, zone: tzinfo) -> datetime:
    naive = datetime.combine(day, at.replace(tzinfo=None))
    first = naive.replace(tzinfo=zone, fold=0)
    if first.astimezone(UTC).astimezone(zone).replace(tzinfo=None) == naive:
        return first.astimezone(UTC)
    low = int(naive.replace(tzinfo=zone, fold=1).timestamp())
    high = int(first.timestamp())
    low, high = min(low, high), max(low, high)
    while high - low > 1:
        middle = (low + high) // 2
        if _wall(middle, zone) >= naive:
            high = middle
        else:
            low = middle
    return datetime.fromtimestamp(high, UTC)


# Return the next moment, after now, of a daily time moved by an offset
def next_occurrence(
    at: time, offset: timedelta, now: datetime, zone: tzinfo | None = None
) -> datetime:
    zone = zone or dt_util.get_default_time_zone()
    day = (now - offset).astimezone(zone).date() - timedelta(days=1)
    while True:
        moment = wall_time_to_utc(day, at, zone) + offset
        if moment > now:
            return moment
        day += timedelta(days=1)
