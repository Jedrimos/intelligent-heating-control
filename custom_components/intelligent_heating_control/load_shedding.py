"""Load shedding (v2.8) – HA-free, unit-tested.

With electric heating (heat pump, heating rods, infrared panels) the house connection or
a tariff limit can be exceeded. Above the limit IHC lowers all rooms a little; it releases
again only after the power stayed below 90 % of the limit for a while (no flapping).
"""
from __future__ import annotations

from typing import Optional

RELEASE_SHARE = 0.9
RELEASE_SECONDS = 120


def step(active: bool, below_since: Optional[float], power: Optional[float], limit: float,
         now: float) -> tuple:
    """Returns (active, below_since)."""
    if power is None or not limit or limit <= 0:
        return False, None
    if power > limit:
        return True, None
    if not active:
        return False, None
    if power > limit * RELEASE_SHARE:
        return True, None
    below_since = below_since if below_since is not None else now
    if now - below_since >= RELEASE_SECONDS:
        return False, None
    return True, below_since
