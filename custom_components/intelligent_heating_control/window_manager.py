"""Window detection mixin for IHC Coordinator."""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

# States that mean "sensor has no real value yet"
_UNKNOWN_STATES = frozenset(("unknown", "unavailable"))

from homeassistant.core import callback, Event
from homeassistant.helpers.event import async_track_state_change_event, async_call_later

from .const import (
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_WINDOW_SENSOR,
    CONF_WINDOW_SENSORS,
    CONF_WINDOW_REACTION_TIME,
    CONF_WINDOW_CLOSE_DELAY,
    CONF_WINDOW_RESTORE_MODE,
    DEFAULT_WINDOW_REACTION_TIME,
    DEFAULT_WINDOW_CLOSE_DELAY,
    DEFAULT_WINDOW_RESTORE_MODE,
    CONF_WINDOW_TILT_MODE,
    DEFAULT_WINDOW_TILT_MODE,
    CONF_WINDOW_TILT_OPEN_AFTER_MINUTES,
    DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES,
)
from .window_state import CLOSED, OPEN, TILTED, classify, combine, effective_open

_LOGGER = logging.getLogger(__name__)


class WindowManagerMixin:
    """Mixin for window open detection and sensor event listeners."""

    def _is_window_open(self, room: dict, current_temp: Optional[float]) -> bool:
        """
        Detect window open state with per-room reaction time and close delay.

        - window_reaction_time: seconds a sensor must be ON before IHC reacts (default 30 s)
        - window_close_delay:   seconds after sensor goes OFF before IHC resumes heating (default 0 s)

        Startup behaviour (no fixed grace timer):
        If a sensor is unknown/unavailable (e.g. Zigbee not yet ready after HA restart)
        we use the LAST KNOWN state for that sensor.  The state-change event listener
        fires as soon as the sensor reports a real value, so the system reacts instantly
        without any artificial wait time.  Sensors that were "closed" before restart
        stay closed; sensors that were "open" stay open – both are safe defaults.
        """
        room_id = room.get(CONF_ROOM_ID, "")
        reaction_time = int(room.get(CONF_WINDOW_REACTION_TIME, DEFAULT_WINDOW_REACTION_TIME))
        close_delay   = int(room.get(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY))
        now           = time.monotonic()

        # v2.8 – sensors may report open / tilted / closed (window_state.py)
        sensors = [x for x in room.get(CONF_WINDOW_SENSORS, []) if x]
        single = room.get(CONF_WINDOW_SENSOR)
        if single and single not in sensors:
            sensors.append(single)
        levels = []
        for sensor in sensors:
            state = self.hass.states.get(sensor)
            level = classify(sensor, state.state if state else None,
                             state.attributes if state else None,
                             state.attributes.get("friendly_name", "") if state else "")
            if level is None:
                # Sensor not ready → fall back to last known value (default closed)
                last = self._window_sensor_last_known.get(sensor, CLOSED)
                level = (OPEN if last else CLOSED) if isinstance(last, bool) else last
                _LOGGER.debug("IHC: Window sensor %s unknown – using last known state: %s", sensor, level)
            else:
                self._window_sensor_last_known[sensor] = level
            levels.append(level)
        level = combine(levels) or CLOSED

        tilt_mode = room.get(CONF_WINDOW_TILT_MODE, DEFAULT_WINDOW_TILT_MODE)
        if level == TILTED:
            if self._window_tilted_since.get(room_id) is None:
                self._window_tilted_since[room_id] = now
        else:
            self._window_tilted_since.pop(room_id, None)
        tilted_min = (now - self._window_tilted_since[room_id]) / 60.0 if level == TILTED else 0.0
        sensor_open = effective_open(level, tilt_mode, tilted_min,
                                     float(room.get(CONF_WINDOW_TILT_OPEN_AFTER_MINUTES,
                                                    DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES) or 0))
        # "reduce": a tilted window lowers the target instead of switching the heating off
        self._window_tilt_reduce[room_id] = (
            level == TILTED and not sensor_open and tilt_mode == "reduce"
        )
        self._window_level[room_id] = level

        if sensor_open:
            if self._window_open_since.get(room_id) is None:
                # Brief-reopen guard: if window closed recently (within reaction_time),
                # restore the original opening time so the reaction timer continues
                # uninterrupted instead of restarting from zero.
                closed_at  = self._window_closed_at.get(room_id)
                prev_since = self._window_prev_open_since.pop(room_id, None)
                if prev_since is not None and closed_at is not None and (now - closed_at) < reaction_time:
                    self._window_open_since[room_id] = prev_since
                    _LOGGER.debug(
                        "IHC: %s – window briefly closed and reopened (%.0fs), restoring reaction timer",
                        room_id, now - closed_at,
                    )
                else:
                    self._window_open_since[room_id] = now
            self._window_closed_since[room_id] = None
            self._window_closed_at[room_id]    = None
            # React only after reaction_time has elapsed
            return (now - self._window_open_since[room_id]) >= reaction_time
        else:
            # Window closed: save opening timestamp for brief-reopen guard, reset open tracker
            if self._window_open_since.get(room_id) is not None:
                self._window_prev_open_since[room_id] = self._window_open_since[room_id]
                self._window_open_since[room_id] = None
                self._window_closed_at[room_id] = now
                if close_delay > 0:
                    self._window_closed_since[room_id] = now
            # During close delay: still report as open
            closed_at = self._window_closed_since.get(room_id)
            if closed_at is not None:
                if (now - closed_at) < close_delay:
                    return True
                self._window_closed_since[room_id] = None
            return False

    def _prefill_window_states(self) -> None:
        """Pre-populate _window_open_since for windows that are already open at startup.

        Without this, after an HA restart the system needs to wait reaction_time seconds
        before recognizing an already-open window.  During that gap a mode change would
        compute a demand and potentially start heating even though the window is open.

        Fix: if a window sensor is already ON at startup, set _window_open_since to
        ``now - reaction_time`` so the very first call to _is_window_open returns True.
        """
        now = time.monotonic()
        for room in self.get_rooms():
            room_id = room.get(CONF_ROOM_ID, "")
            if not room_id:
                continue
            if room_id in self._window_open_since and self._window_open_since[room_id] is not None:
                continue  # already tracked

            reaction_time = int(room.get(CONF_WINDOW_REACTION_TIME, DEFAULT_WINDOW_REACTION_TIME))

            # Check all window sensors (open, or tilted when the room treats tilted as open)
            sensors = [x for x in room.get(CONF_WINDOW_SENSORS, []) if x]
            if room.get(CONF_WINDOW_SENSOR):
                sensors.append(room.get(CONF_WINDOW_SENSOR))
            levels = []
            for sensor in sensors:
                state = self.hass.states.get(sensor)
                if state is not None:
                    levels.append(classify(sensor, state.state, state.attributes,
                                           state.attributes.get("friendly_name", "")))
            level = combine(levels)
            sensor_open = effective_open(level, room.get(CONF_WINDOW_TILT_MODE, DEFAULT_WINDOW_TILT_MODE), 0, 0)

            if sensor_open:
                # Mark window as already open long enough to react immediately
                self._window_open_since[room_id] = now - reaction_time
                _LOGGER.debug(
                    "IHC: Startup – window already open in '%s', pre-filled reaction timer",
                    room.get(CONF_ROOM_NAME, room_id),
                )

    def _setup_window_listeners(self) -> None:
        """Subscribe to state changes of all window sensors for event-driven detection.

        When a window sensor changes state, immediately trigger a coordinator refresh
        so the reaction_time countdown starts right away instead of waiting up to
        UPDATE_INTERVAL seconds (60s) before the next timer-based cycle.

        Uses a SINGLE subscription for all sensors (not per-sensor).  A per-sensor
        approach had a bug: removing one sensor called the shared unsub and silently
        cancelled monitoring for ALL sensors.
        """
        # Collect all configured window sensor entity_ids
        sensor_ids: set[str] = set()
        for room in self.get_rooms():
            for sid in room.get(CONF_WINDOW_SENSORS, []):
                if sid:
                    sensor_ids.add(sid)
            single = room.get(CONF_WINDOW_SENSOR)
            if single:
                sensor_ids.add(single)

        # Nothing to do if sensor set hasn't changed
        if sensor_ids == self._window_listener_sensors:
            return

        # Cancel the old subscription (covers previous sensor set)
        if self._window_listener_unsub is not None:
            self._window_listener_unsub()
            self._window_listener_unsub = None

        self._window_listener_sensors = sensor_ids

        if not sensor_ids:
            return

        @callback
        def _on_window_sensor_change(event: Event) -> None:
            """Trigger coordinator refresh when any window sensor changes."""
            new_state = event.data.get("new_state")
            old_state = event.data.get("old_state")
            # Only refresh on meaningful state transitions (not attribute-only updates)
            new_s = new_state.state if new_state else None
            old_s = old_state.state if old_state else None
            entity_id = event.data.get("entity_id")
            # v2.8: compare open/tilted/closed - a Homematic handle stays "on" while its
            # window_state attribute goes OPEN -> TILTED
            def _lvl(st):
                return classify(entity_id, st.state if st else None, st.attributes if st else None,
                                st.attributes.get("friendly_name", "") if st else "")
            if _lvl(new_state) == _lvl(old_state):
                return

            _LOGGER.debug(
                "IHC: Window sensor %s changed %s→%s, requesting immediate refresh",
                entity_id, old_s, new_s,
            )
            # Immediate refresh – starts the reaction_time countdown
            self.hass.async_create_task(self.async_request_refresh())

            # If window opened: schedule a second refresh after reaction_time so IHC
            # actually acts on the open window without waiting up to 60s for the next
            # regular update cycle. Symmetrically, if it closed: schedule a refresh
            # after close_delay so heating resumes the instant the delay is over
            # instead of lagging behind the next periodic cycle.
            for room in self.get_rooms():
                room_sensors = list(room.get(CONF_WINDOW_SENSORS, []))
                single = room.get(CONF_WINDOW_SENSOR)
                if single and single not in room_sensors:
                    room_sensors.append(single)
                if entity_id in room_sensors:
                    if _lvl(new_state) in (OPEN, TILTED):
                        delay = int(room.get(CONF_WINDOW_REACTION_TIME, DEFAULT_WINDOW_REACTION_TIME))
                    else:
                        delay = int(room.get(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY))
                    if delay > 0:
                        @callback
                        def _delayed_refresh(_now) -> None:
                            self.hass.async_create_task(self.async_request_refresh())
                        async_call_later(self.hass, delay, _delayed_refresh)
                    break

        self._window_listener_unsub = async_track_state_change_event(
            self.hass, list(sensor_ids), _on_window_sensor_change
        )
