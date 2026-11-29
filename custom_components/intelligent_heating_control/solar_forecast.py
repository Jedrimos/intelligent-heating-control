"""Solar-gain forecast (v2.8) – HA-free, unit-tested.

On a day the forecast calls sunny, a room whose window faces the sun is about to get free
heat. Heating it to the full target just before that wastes energy and overheats the room
later. While the sun is about to reach (or is on) the window, the target is lowered a bit.
"""
from __future__ import annotations

from typing import Optional

ORIENTATION_AZIMUTHS = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
SUNNY = {"sunny", "clear-day", "clear"}
PARTLY = {"partlycloudy"}
SUN_DEG_PER_HOUR = 15.0
HIT_TOLERANCE = 45.0
MIN_ELEVATION = 5.0


def sunny_day(today_condition: Optional[str], include_partly: bool = False) -> bool:
    c = (today_condition or "").lower()
    return c in SUNNY or (include_partly and c in PARTLY)


def gain_expected(orientation: str, sun_azimuth: Optional[float], sun_elevation: Optional[float],
                  lookahead_hours: float = 2.0) -> bool:
    """True while the sun is on the window or reaches it within `lookahead_hours`."""
    if orientation not in ORIENTATION_AZIMUTHS or sun_azimuth is None or sun_elevation is None:
        return False
    if sun_elevation < MIN_ELEVATION:
        return False
    d = (ORIENTATION_AZIMUTHS[orientation] - sun_azimuth + 180.0) % 360.0 - 180.0
    # d > 0: the sun still has to travel d degrees (it moves east -> west, azimuth rising)
    return -HIT_TOLERANCE <= d <= HIT_TOLERANCE + SUN_DEG_PER_HOUR * lookahead_hours
