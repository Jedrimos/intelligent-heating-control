"""Learn when a room is used and suggest a schedule (v2.8) – HA-free, unit-tested.

A 7×24 grid holds, per weekday and hour, an exponential moving average of "occupied"
(0..1). Hours used on at least half of the days become comfort periods; weekdays with the
same pattern are merged into one schedule group, exactly in IHC's schedule format.
"""
from __future__ import annotations

from typing import List, Optional

ALPHA = 0.25            # weight of the newest week in the moving average
THRESHOLD = 0.5
MIN_WEEKS = 2           # samples per cell before a suggestion is offered
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def empty_grid() -> list:
    return [[None] * 24 for _ in range(7)]


def update(grid: Optional[list], counts: Optional[list], weekday: int, hour: int, occupied_share: float):
    """Fold one finished hour (share of minutes occupied, 0..1) into the grid."""
    grid = grid or empty_grid()
    counts = counts or [[0] * 24 for _ in range(7)]
    old = grid[weekday][hour]
    grid[weekday][hour] = round(occupied_share if old is None else old + ALPHA * (occupied_share - old), 3)
    counts[weekday][hour] = min(99, counts[weekday][hour] + 1)
    return grid, counts


def _periods(row: list) -> List[dict]:
    out, start = [], None
    for h in range(25):
        on = h < 24 and row[h] is not None and row[h] >= THRESHOLD
        if on and start is None:
            start = h
        elif not on and start is not None:
            out.append({"start": f"{start:02d}:00", "end": "23:59" if h == 24 else f"{h:02d}:00", "mode": "comfort"})
            start = None
    return out


def suggest(grid: Optional[list], counts: Optional[list]) -> Optional[list]:
    """IHC schedule groups, or None until every weekday has MIN_WEEKS of data."""
    if not grid or not counts:
        return None
    if any(max(counts[d]) < MIN_WEEKS for d in range(7)):
        return None
    groups: list = []
    for d in range(7):
        periods = _periods(grid[d])
        for g in groups:
            if g["periods"] == periods:
                g["days"].append(DAYS[d])
                break
        else:
            groups.append({"days": [DAYS[d]], "periods": periods})
    return [g for g in groups if g["periods"]] or None
