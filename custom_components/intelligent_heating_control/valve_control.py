"""Direct valve control (v2.8) – HA-free, unit-tested.

Thermostats like the Sonoff TRVZB expose the maximum valve opening as a number entity.
IHC sets it from the room's own control error (proportional band) so the radiator gets
exactly the share of hot water it needs, instead of the thermostat's on/off guessing.
Changes are sent in 10 % steps only (battery / radio).
"""
from __future__ import annotations

from typing import Optional

BAND_K = 1.5          # full opening at 1.5 K below target
MIN_OPEN = 10         # never limit below this while heating (flow noise / sticking)
STEP = 10


def opening(current: Optional[float], target: Optional[float], heating_allowed: bool = True) -> Optional[int]:
    if current is None or target is None:
        return None
    if not heating_allowed or current >= target:
        return 0
    share = (target - current) / BAND_K
    value = max(MIN_OPEN, min(100, round(share * 100)))
    return int(round(value / STEP) * STEP)


def should_send(new: Optional[int], last: Optional[int]) -> bool:
    return new is not None and (last is None or abs(new - last) >= STEP)
