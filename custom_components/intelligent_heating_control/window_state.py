"""Window sensor states incl. "tilted" (v2.8) – HA-free, unit-tested.

Plain contacts report on/off. Tilt-capable sensors report three states, in one of these ways:
- a `sensor`/`select`/`event` entity whose state is open / tilted / closed (Zigbee2MQTT and ZHA
  window handles, many Tuya/Aqara devices), in English or German;
- a `binary_sensor` that is "on" for open AND tilted, with the detail in an attribute such as
  `window_state: TILTED` (Homematic IP window handle sensor);
- a separate `binary_sensor` that only means "tilted" (entity id or name contains tilt/kipp).
"""
from __future__ import annotations

from typing import Mapping, Optional

OPEN = "open"
TILTED = "tilted"
CLOSED = "closed"

_OPEN = {"on", "open", "opened", "offen", "geöffnet", "true", "1"}
_TILTED = {"tilted", "tilt", "gekippt", "kipp", "kippstellung", "ajar", "half_open", "halfopen",
           "partially_open", "partial", "vented", "vent"}
_CLOSED = {"off", "closed", "close", "geschlossen", "zu", "false", "0"}
_TILT_HINTS = ("tilt", "kipp")
_DETAIL_ATTRS = ("window_state", "state_detail", "window_handle", "handle_state", "position_state")

TILT_MODES = ("open", "reduce", "ignore")
DEFAULT_TILT_MODE = "open"


def _norm(value) -> str:
    return str(value).strip().lower().replace(" ", "_").replace("-", "_")


def classify(entity_id: str, state: Optional[str], attributes: Optional[Mapping] = None,
             friendly_name: str = "") -> Optional[str]:
    """open / tilted / closed, or None when the state is unknown/unavailable."""
    if state is None:
        return None
    s = _norm(state)
    if s in ("unknown", "unavailable", "none", ""):
        return None
    attrs = attributes or {}
    for key in _DETAIL_ATTRS:
        detail = attrs.get(key)
        if detail is not None:
            d = _norm(detail)
            if d in _TILTED:
                return TILTED
            if d in _OPEN and s not in _CLOSED:
                return OPEN
            if d in _CLOSED:
                return CLOSED
    if s in _TILTED:
        return TILTED
    if s in _OPEN:
        # a binary_sensor that only stands for "tilted"
        if entity_id.startswith("binary_sensor.") and any(
                h in (entity_id + " " + (friendly_name or "")).lower() for h in _TILT_HINTS):
            return TILTED
        return OPEN
    if s in _CLOSED:
        return CLOSED
    return CLOSED  # anything else (e.g. a raw number) counts as closed, as before


def combine(levels) -> Optional[str]:
    """Strongest state of several sensors (open > tilted > closed); None if all unknown."""
    known = [lv for lv in levels if lv is not None]
    if not known:
        return None
    if OPEN in known:
        return OPEN
    if TILTED in known:
        return TILTED
    return CLOSED


def effective_open(level: Optional[str], mode: str, tilted_minutes: float,
                   open_after_minutes: float) -> bool:
    """Does this window state stop the heating? Tilted follows the room's tilt mode;
    with `open_after_minutes` > 0 a long tilt counts as open in every mode."""
    if level == OPEN:
        return True
    if level != TILTED:
        return False
    if mode not in ("reduce", "ignore"):
        return True
    return bool(open_after_minutes and open_after_minutes > 0 and tilted_minutes >= open_after_minutes)
