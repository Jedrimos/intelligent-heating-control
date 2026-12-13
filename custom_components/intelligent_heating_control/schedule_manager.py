"""Schedule manager - time-based temperature setpoints with offsets."""
from __future__ import annotations

import logging
from datetime import datetime, time
from typing import Optional

_LOGGER = logging.getLogger(__name__)

WEEKDAY_MAP = {
    "mon": 0, "tue": 1, "wed": 2, "thu": 3,
    "fri": 4, "sat": 5, "sun": 6,
}


def _parse_time(time_str: str) -> time:
    """Parse 'HH:MM' string to time object."""
    parts = time_str.split(":")
    if len(parts) < 2:
        raise ValueError(f"Invalid time format: {time_str!r}")
    return time(int(parts[0]), int(parts[1]))


def period_active(start: time, end: time, now_t: time, weekday: int, days: list) -> bool:
    """Is a period of a group with these weekdays active at weekday/now_t?

    v3.0.0 – an overnight period (22:00-06:00) belongs to the day it starts on: its part after
    midnight is checked against YESTERDAY. Before, a Mon-Fri group heated Sunday night after
    midnight (Monday 03:00) but not Friday night (Saturday 03:00)."""
    if start <= end:
        return weekday in days and start <= now_t < end
    if now_t >= start:
        return weekday in days
    if now_t < end:
        return (weekday - 1) % 7 in days
    return False


def group_covers_day(group: dict, weekday: int) -> bool:
    """True when the group has periods on this weekday (0 = Monday)."""
    days = [WEEKDAY_MAP.get(d, -1) for d in group.get("days", []) or []]
    return weekday in days and bool(group.get("periods"))


def pick_schedule_groups(groups: list, condition, weekday: Optional[int] = None) -> list:
    """Which schedule groups/entries apply now, in priority order.

    `condition(group)` returns None (no condition: always applies), True or False.
    - A group with a met condition comes before the unconditional plan, so it wins where
      both have a period at the same time ("ergänzt den normalen Plan").
    - A met group marked `condition_replace` is a plan variant ("statt des normalen Plans",
      e.g. "kids are here"): on the days it covers, the unconditional groups are dropped.
      `weekday` None (HA schedule entities have no days) = it always covers.
    - Groups whose condition is not met are dropped."""
    variants, extra, always = [], [], []
    for g in groups or []:
        c = condition(g)
        if c is None:
            always.append(g)
        elif c:
            (variants if g.get("condition_replace") else extra).append(g)
    if any(weekday is None or group_covers_day(g, weekday) for g in variants):
        return variants + extra
    return extra + always + variants


def interpolate_sleep_profile(profile: list, now: time) -> Optional[float]:
    """Interpolate a sleep-temperature profile ([{"time": "HH:MM", "temp": float}, ...])
    for the given time-of-night, wrapping across midnight since a night profile spans
    two calendar days (e.g. 22:00 -> 02:00 -> 06:00 -> back to 22:00).

    Points don't need to be pre-sorted. Returns None if the profile is empty or every
    entry is malformed (missing/unparsable "time"/"temp").
    """
    points = []
    for p in profile:
        try:
            t = _parse_time(p["time"])
            temp = float(p["temp"])
        except (KeyError, ValueError, TypeError):
            continue
        points.append((t.hour * 60 + t.minute, temp))
    if not points:
        return None
    if len(points) == 1:
        return points[0][1]

    points.sort(key=lambda pt: pt[0])
    now_minutes = now.hour * 60 + now.minute

    for i, (t0, v0) in enumerate(points):
        t1, v1 = points[(i + 1) % len(points)]
        span = (t1 - t0) % 1440
        if span == 0:
            continue
        offset = (now_minutes - t0) % 1440
        if offset <= span:
            return round(v0 + (v1 - v0) * (offset / span), 2)
    return points[0][1]  # unreachable in practice - every point is covered by some segment


class ScheduleManager:
    """
    Manages weekly schedules for a room.

    Schedule structure:
      [
        {
          "days": ["mon", "tue", "wed", "thu", "fri"],
          "periods": [
            {"start": "06:30", "end": "08:00", "temperature": 21.0, "offset": 0.0},
            {"start": "17:00", "end": "22:00", "temperature": 22.0, "offset": 0.5}
          ]
        },
        {
          "days": ["sat", "sun"],
          "periods": [
            {"start": "08:00", "end": "23:00", "temperature": 21.5, "offset": 0.0}
          ]
        }
      ]
    """

    def __init__(self, schedules: list, tail_schedules: Optional[list] = None) -> None:
        self._schedules = schedules
        # v3.0.0 – the groups that applied YESTERDAY. The after-midnight part of an overnight
        # period belongs to the day it started, so it is taken from these (a plan variant
        # starting today must not cut off last night's period). None = same list (old way).
        self._tail_schedules = tail_schedules

    @staticmethod
    def _period_info(period: dict) -> dict:
        return {
            "temperature": float(period.get("temperature", 21.0)),
            "offset": float(period.get("offset", 0.0)),
            "start": period["start"],
            "end": period["end"],
            "mode": period.get("mode", "manual"),
        }

    def get_active_period(self, now: Optional[datetime] = None) -> Optional[dict]:
        """
        Return the currently active schedule period, or None if outside all periods.

        Returns dict with keys: temperature, offset, start, end
        """
        if now is None:
            now = datetime.now()

        weekday = now.weekday()  # 0=Mon, 6=Sun
        current_time = now.time().replace(second=0, microsecond=0)

        split = self._tail_schedules is not None
        for schedule in self._schedules:
            days = [WEEKDAY_MAP.get(d, -1) for d in schedule.get("days", [])]
            for period in schedule.get("periods", []):
                try:
                    start = _parse_time(period["start"])
                    end = _parse_time(period["end"])
                except (KeyError, ValueError):
                    continue
                if split and start > end and current_time < end:
                    continue  # last night's part - taken from yesterday's groups below
                if period_active(start, end, current_time, weekday, days):
                    return self._period_info(period)
        for schedule in (self._tail_schedules or []):
            days = [WEEKDAY_MAP.get(d, -1) for d in schedule.get("days", [])]
            for period in schedule.get("periods", []):
                try:
                    start = _parse_time(period["start"])
                    end = _parse_time(period["end"])
                except (KeyError, ValueError):
                    continue
                if start > end and current_time < end and (weekday - 1) % 7 in days:
                    return self._period_info(period)
        return None

    def get_upcoming_period(self, within_minutes: int, now: Optional[datetime] = None) -> Optional[dict]:
        """
        Return the next scheduled period if it starts within `within_minutes` from now.
        Used for pre-heat logic: start heating before scheduled start.

        Handles midnight boundary: if the pre-heat window extends past midnight,
        also checks the first period of the next weekday.
        """
        if now is None:
            now = datetime.now()

        current_time = now.time().replace(second=0, microsecond=0)
        now_seconds = current_time.hour * 3600 + current_time.minute * 60

        # Determine how many days to check (typically 1, but 2 if window spans midnight).
        # Use >= so a window that reaches exactly to midnight (within_minutes ==
        # minutes_remaining_today) still looks at a 00:00-starting period tomorrow.
        minutes_remaining_today = (24 * 60) - (now_seconds // 60)
        days_to_check = 2 if within_minutes >= minutes_remaining_today else 1

        for day_offset in range(days_to_check):
            check_weekday = (now.weekday() + day_offset) % 7
            for schedule in self._schedules:
                days = [WEEKDAY_MAP.get(d, -1) for d in schedule.get("days", [])]
                if check_weekday not in days:
                    continue
                for period in schedule.get("periods", []):
                    try:
                        start = _parse_time(period["start"])
                    except (KeyError, ValueError):
                        continue
                    start_seconds = start.hour * 3600 + start.minute * 60
                    # Minutes until start, accounting for day_offset
                    if day_offset == 0:
                        if start_seconds <= now_seconds:
                            continue  # already passed today
                        minutes_until = (start_seconds - now_seconds) / 60
                    else:
                        # Period is on the next day
                        minutes_until = minutes_remaining_today + start_seconds / 60

                    if 0 < minutes_until <= within_minutes:
                        return {
                            "temperature": float(period.get("temperature", 21.0)),
                            "offset": float(period.get("offset", 0.0)),
                            "start": period["start"],
                            "end": period["end"],
                            "mode": period.get("mode", "manual"),
                        }
        return None

    def get_next_period(self, now: Optional[datetime] = None) -> Optional[dict]:
        """Return the next scheduled period (for informational display)."""
        if now is None:
            now = datetime.now()

        weekday = now.weekday()
        current_time = now.time().replace(second=0, microsecond=0)
        candidates = []

        # range(8), not range(7): a schedule whose only active weekday is
        # today needs day_offset=7 (today's weekday, one week from now) as a
        # fallback candidate for any period that has already passed today -
        # otherwise "next period" would wrongly return None for the rest of
        # that day even though the same period recurs next week.
        for day_offset in range(8):
            check_day = (weekday + day_offset) % 7
            for schedule in self._schedules:
                days = [WEEKDAY_MAP.get(d, -1) for d in schedule.get("days", [])]
                if check_day not in days:
                    continue
                for period in schedule.get("periods", []):
                    try:
                        start = _parse_time(period["start"])
                    except (KeyError, ValueError):
                        continue
                    if day_offset == 0 and start <= current_time:
                        continue
                    candidates.append((day_offset, start, period))

        if not candidates:
            return None

        candidates.sort(key=lambda x: (x[0], x[1]))
        days_ahead, _, period = candidates[0]
        return {
            "temperature": float(period.get("temperature", 21.0)),
            "offset": float(period.get("offset", 0.0)),
            "start": period["start"],
            "end": period["end"],
            "mode": period.get("mode", "manual"),
            "days_ahead": days_ahead,     # v3.0.0 – "today / tomorrow / on Monday" in answers
        }

    def get_active_period_end_minutes(self, now: Optional[datetime] = None) -> Optional[float]:
        """Return minutes until the currently active period ends, or None if no active period."""
        if now is None:
            now = datetime.now()
        active = self.get_active_period(now)
        if active is None:
            return None
        try:
            end_h, end_m = [int(x) for x in active["end"].split(":")]
        except (KeyError, ValueError):
            return None
        now_minutes = now.hour * 60 + now.minute
        end_minutes = end_h * 60 + end_m
        diff = end_minutes - now_minutes
        if diff < 0:
            diff += 24 * 60  # overnight period
        return float(diff)

    def update_schedules(self, schedules: list) -> None:
        """Update schedules."""
        self._schedules = schedules

    @property
    def schedules(self) -> list:
        """Return current schedules."""
        return self._schedules
