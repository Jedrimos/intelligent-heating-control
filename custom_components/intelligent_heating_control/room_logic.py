"""Room temperature calculation and schedule logic mixin for IHC Coordinator."""
from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta
from typing import Optional

from homeassistant.const import STATE_ON
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ROOM_ID,
    CONF_MIN_TEMP,
    CONF_MAX_TEMP,
    CONF_ROOM_OFFSET,
    CONF_COMFORT_TEMP,
    CURVE_REFERENCE_OUTDOOR,
    CONF_UPGRADE_NOTICE,
    UPGRADE_COLD_OUTDOOR,
    DEFAULT_HEATING_CURVE,
    CONF_ROOM_NAME,
    CONF_COMFORT_TEMP_ENTITY,
    CONF_ECO_TEMP_ENTITY,
    CONF_COMFORT_EXTEND_ENTITY,
    CONF_COMFORT_EXTEND_STATE,
    CONF_COMFORT_EXTEND_ENTRIES,
    DEFAULT_COMFORT_EXTEND_STATE,
    CONF_AWAY_TEMP_ROOM,
    CONF_ROOM_TEMP_THRESHOLD,
    DEFAULT_ROOM_TEMP_THRESHOLD,
    DEFAULT_AWAY_TEMP_ROOM,
    CONF_AWAY_TEMP,
    CONF_VACATION_TEMP,
    CONF_ABSOLUTE_MIN_TEMP,
    CONF_ROOM_QM,
    CONF_ROOM_PREHEAT_MINUTES,
    CONF_ECO_OFFSET,
    CONF_ECO_MAX_TEMP,
    CONF_SLEEP_OFFSET,
    CONF_SLEEP_MAX_TEMP,
    CONF_SLEEP_TEMP_PROFILE,
    CONF_AWAY_OFFSET,
    CONF_AWAY_MAX_TEMP,
    CONF_HA_SCHEDULES,
    CONF_HA_SCHEDULE_OFF_MODE,
    CONF_SCHEDULES,
    CONF_PREHEAT_MINUTES,
    CONF_NIGHT_SETBACK_OFFSET,
    CONF_OFF_USE_FROST_PROTECTION,
    CONF_ADAPTIVE_PREHEAT_ENABLED,
    CONF_FORECAST_COLDNIGHT_ENABLED,
    DEFAULT_FORECAST_COLDNIGHT_ENABLED,
    CONF_FORECAST_COLDNIGHT_TEMP,
    DEFAULT_FORECAST_COLDNIGHT_TEMP,
    CONF_FORECAST_ADVANCE_HOURS,
    DEFAULT_FORECAST_ADVANCE_HOURS,
    CONF_FORECAST_LOOKAHEAD_DAYS,
    DEFAULT_FORECAST_LOOKAHEAD_DAYS,
    DEFAULT_MIN_TEMP,
    DEFAULT_MAX_TEMP,
    DEFAULT_COMFORT_TEMP,
    DEFAULT_AWAY_TEMP,
    DEFAULT_VACATION_TEMP,
    DEFAULT_ABSOLUTE_MIN_TEMP,
    DEFAULT_ROOM_QM,
    DEFAULT_ROOM_PREHEAT_MINUTES,
    DEFAULT_ECO_OFFSET,
    DEFAULT_ECO_MAX_TEMP,
    DEFAULT_SLEEP_OFFSET,
    DEFAULT_SLEEP_MAX_TEMP,
    DEFAULT_AWAY_OFFSET,
    DEFAULT_AWAY_MAX_TEMP,
    DEFAULT_HA_SCHEDULE_OFF_MODE,
    DEFAULT_PREHEAT_MINUTES,
    DEFAULT_NIGHT_SETBACK_OFFSET,
    DEFAULT_OFF_USE_FROST_PROTECTION,
    DEFAULT_ADAPTIVE_PREHEAT_ENABLED,
    CONF_OPTIMUM_START_ENABLED,
    DEFAULT_OPTIMUM_START_ENABLED,
    CONF_BOOST_TEMP,
    DEFAULT_BOOST_TEMP,
    ROOM_MODE_AUTO,
    ROOM_MODE_COMFORT,
    ROOM_MODE_ECO,
    ROOM_MODE_SLEEP,
    ROOM_MODE_AWAY,
    ROOM_MODE_OFF,
    ROOM_MODE_MANUAL,
    SYSTEM_MODE_OFF,
    SYSTEM_MODE_AWAY,
    SYSTEM_MODE_VACATION,
    SYSTEM_MODE_GUEST,
    SYSTEM_MODE_HEAT,
)
from .heating_curve import HeatingCurve, same_curve
from .schedule_manager import (
    ScheduleManager, group_covers_day, interpolate_sleep_profile, pick_schedule_groups,
)

_LOGGER = logging.getLogger(__name__)

# Thermal-bridge heuristic (see get_thermal_bridge_status): a room's cooling
# rate must be at least this many times the average of its neighbors' rates,
# AND at least this much in absolute terms, before it's flagged as suspicious.
# The absolute floor avoids flagging noisy near-zero rates (e.g. 0.02 vs.
# 0.01 is technically "2x" but not a meaningful thermal bridge).
THERMAL_BRIDGE_RATIO_THRESHOLD = 1.8
THERMAL_BRIDGE_MIN_RATE = 0.1

# Warmup-stall watchdog (see _update_warmup_stall_tracking / get_warmup_stall_info): a room
# that's been actively calling for heat far longer than its own learned warmup time without
# actually warming up likely has a real problem (airlock, boiler not firing, door blocking
# circulation) rather than a mechanically stuck valve (already covered separately by
# _detect_stuck_valves, which only looks at valve position, not whether the room responds).
WARMUP_STALL_MULTIPLIER = 1.8      # must run at least this many times the learned warmup time
WARMUP_STALL_MIN_MINUTES = 45.0    # ...but never trigger before this many minutes regardless
WARMUP_STALL_FALLBACK_MINUTES = 75.0  # used while no learned warmup data exists yet for this room
WARMUP_STALL_MIN_RISE_C = 0.3      # risen at least this much since start = not stalled


class RoomLogicMixin:
    """Mixin for room temperature calculation and schedule evaluation."""

    def _update_warmup_tracking(
        self,
        room_id: str,
        was_cold: bool,
        is_now_warm: bool,
        outdoor_temp: Optional[float] = None,
    ) -> None:
        """Track how long a room took to warm up.

        Stores in two structures:
        - _warmup_history[room_id]: flat list (backward-compat, max 10 entries)
        - _warmup_history_by_temp[room_id][bucket]: bucketed by outdoor temp (max 5 per bucket)
          bucket = round(outdoor_temp) to nearest integer °C
        """
        if was_cold and self._warmup_start.get(room_id) is None:
            self._warmup_start[room_id] = (datetime.now(), outdoor_temp)
        if is_now_warm and self._warmup_start.get(room_id) is not None:
            start_info = self._warmup_start[room_id]
            # Handle both old format (just datetime) and new format (datetime, outdoor_temp)
            if isinstance(start_info, tuple):
                start_time, start_outdoor = start_info
            else:
                start_time, start_outdoor = start_info, None
            minutes = (datetime.now() - start_time).total_seconds() / 60
            if 2.0 <= minutes <= 240.0:  # sanity bounds: 2 min – 4 hours
                minutes = round(minutes, 1)
                # Flat history (existing)
                history = self._warmup_history.setdefault(room_id, [])
                history.append(minutes)
                if len(history) > 10:
                    history.pop(0)
                # Bucketed by outdoor temp (new)
                ot = start_outdoor if start_outdoor is not None else outdoor_temp
                if ot is not None:
                    bucket = round(ot)  # integer °C
                    by_temp = self._warmup_history_by_temp.setdefault(room_id, {})
                    bucket_list = by_temp.setdefault(bucket, [])
                    bucket_list.append(minutes)
                    if len(bucket_list) > 5:
                        bucket_list.pop(0)
            self._warmup_start[room_id] = None

    def _update_cooling_tracking(
        self,
        room_id: str,
        demand: float,
        current_temp: Optional[float],
        outdoor_temp: Optional[float],
        window_open: bool,
    ) -> None:
        """Track room cooling rate when heating is off.

        Stores (outdoor_temp, rate) pairs in _cooling_rate_history[room_id].
        rate = °C/h lost per 1°C of (indoor - outdoor) temperature difference.
        Typical well-insulated room: 0.05–0.15; leaky room: 0.2–0.5.
        """
        if window_open:
            # Window open invalidates cooling measurement – cancel any ongoing tracking
            self._cooling_start.pop(room_id, None)
            return

        prev_demand = self._cooling_prev_demand.get(room_id, 0.0)
        now = datetime.now()

        # Heating just stopped → start cooling timer
        if prev_demand > 0 and demand == 0 and current_temp is not None and outdoor_temp is not None:
            if current_temp > outdoor_temp + 3.0:  # only meaningful if indoors is warmer
                self._cooling_start[room_id] = (now, current_temp, outdoor_temp)

        # Already tracking cooling – check after ≥30 min
        if demand == 0 and room_id in self._cooling_start and current_temp is not None and outdoor_temp is not None:
            start_time, start_temp, start_outdoor = self._cooling_start[room_id]
            elapsed_h = (now - start_time).total_seconds() / 3600.0
            if elapsed_h >= 0.5:  # 30 minutes minimum
                delta_t = start_temp - current_temp          # how much it cooled
                avg_outdoor = (start_outdoor + outdoor_temp) / 2.0
                avg_indoor  = (start_temp + current_temp) / 2.0
                indoor_outdoor_delta = avg_indoor - avg_outdoor
                if indoor_outdoor_delta > 2.0 and delta_t >= 0:
                    rate = delta_t / elapsed_h / indoor_outdoor_delta
                    if 0.0 < rate < 2.0:  # sanity bounds
                        hist = self._cooling_rate_history.setdefault(room_id, [])
                        hist.append(round(rate, 4))
                        if len(hist) > 15:
                            hist.pop(0)
                # Stop tracking after first measurement (reset on next heating cycle)
                del self._cooling_start[room_id]

        self._cooling_prev_demand[room_id] = demand

    def _update_warmup_stall_tracking(
        self, room_id: str, demand: float, current_temp: Optional[float], window_open: bool,
    ) -> None:
        """Track how long a room has been continuously calling for heat (demand > 0) and
        the room temp at the moment that started, so get_warmup_stall_info() can tell
        whether it's taking far longer than its own learned warmup time to respond.

        Resets whenever demand drops to 0 (room reached target - success, even if late),
        the window opens (invalidates the measurement), or the sensor is unavailable.
        """
        if demand <= 0 or window_open or current_temp is None:
            self._warmup_stall_start.pop(room_id, None)
            return
        if room_id not in self._warmup_stall_start:
            self._warmup_stall_start[room_id] = (datetime.now(), current_temp)

    def get_warmup_stall_info(
        self, room_id: str, current_temp: Optional[float], outdoor_temp: Optional[float],
        min_minutes: float = 0,
    ) -> dict:
        """Return whether this room's current heating-demand run has stalled: calling for
        heat far longer than its learned warmup time (or a conservative fallback while
        still learning) without the room temperature actually rising.
        """
        start_info = self._warmup_stall_start.get(room_id)
        if start_info is None or current_temp is None:
            return {"stalled": False, "minutes_elapsed": None, "expected_minutes": None}
        start_time, start_temp = start_info
        elapsed_minutes = (datetime.now() - start_time).total_seconds() / 60

        expected = self.get_learned_preheat_minutes(room_id, outdoor_temp) if outdoor_temp is not None else None
        threshold = max(expected * WARMUP_STALL_MULTIPLIER, WARMUP_STALL_MIN_MINUTES) if expected else WARMUP_STALL_FALLBACK_MINUTES
        threshold = max(threshold, min_minutes)   # v3.0.0 – a screed floor needs hours
        risen = current_temp - start_temp

        return {
            "stalled": elapsed_minutes >= threshold and risen < WARMUP_STALL_MIN_RISE_C,
            "minutes_elapsed": round(elapsed_minutes, 1),
            "expected_minutes": expected,
            "risen_c": round(risen, 2),
        }

    def get_learned_preheat_minutes(
        self, room_id: str, outdoor_temp: float
    ) -> Optional[float]:
        """Return learned warmup minutes for the given outdoor temperature.

        Uses weighted interpolation from nearby outdoor-temp buckets.
        Returns None if insufficient data (< 2 samples in range ±6°C).
        Adds 10% safety buffer to the result.
        """
        by_temp = self._warmup_history_by_temp.get(room_id)
        if not by_temp:
            return None

        bucket = round(outdoor_temp)
        # Collect buckets within ±6°C that have ≥ 2 samples
        candidates = [
            (b, samples)
            for b, samples in by_temp.items()
            if abs(b - bucket) <= 6 and len(samples) >= 2
        ]
        if not candidates:
            return None

        # Weighted average: weight = samples / (1 + distance²)
        total_w = 0.0
        total_m = 0.0
        for b, samples in candidates:
            dist = abs(b - bucket)
            w = len(samples) / (1.0 + dist * dist)
            avg = sum(samples) / len(samples)
            total_m += avg * w
            total_w += w

        return round((total_m / total_w) * 1.1, 1)  # +10% safety buffer

    def get_avg_cooling_rate(self, room_id: str) -> Optional[float]:
        """Return median cooling rate (°C/h per °C delta) or None if no data."""
        hist = self._cooling_rate_history.get(room_id)
        if not hist:
            return None
        sorted_h = sorted(hist)
        n = len(sorted_h)
        mid = n // 2
        if n % 2 == 0:
            return round((sorted_h[mid - 1] + sorted_h[mid]) / 2.0, 4)
        return round(sorted_h[mid], 4)

    def get_thermal_bridge_status(self, room_id: str, all_room_ids: list) -> dict:
        """Compare a room's learned cooling rate against the rest of the home's.

        A room that loses heat much faster than its neighbors (same learning
        model as Optimum Stop/thermal mass, see avg_cooling_rate) is often a
        sign of a thermal bridge - poor insulation, a badly sealed window, an
        uninsulated exterior wall corner, etc. This is purely informational
        (surfaced in the Analyse tab); it never changes heating behavior.

        Needs at least 2 *other* rooms with a learned rate to compare against,
        otherwise a single outlier room could never be judged reliably.
        """
        my_rate = self.get_avg_cooling_rate(room_id)
        if my_rate is None:
            return {"suspected": False, "ratio": None}

        other_rates = [
            rate for rate in (
                self.get_avg_cooling_rate(other_id)
                for other_id in all_room_ids
                if other_id != room_id
            )
            if rate is not None
        ]
        if len(other_rates) < 2:
            return {"suspected": False, "ratio": None}

        avg_other = sum(other_rates) / len(other_rates)
        if avg_other <= 0:
            return {"suspected": False, "ratio": None}

        ratio = round(my_rate / avg_other, 2)
        suspected = ratio >= THERMAL_BRIDGE_RATIO_THRESHOLD and my_rate >= THERMAL_BRIDGE_MIN_RATE
        return {"suspected": suspected, "ratio": ratio}

    OPTIMUM_STOP_MAX_DROP = 0.5   # K below the lower deadband edge allowed at the end of a period

    def get_optimum_stop_info(
        self,
        room_id: str,
        current_temp: Optional[float],
        outdoor_temp: Optional[float],
        room: dict,
        target_temp: Optional[float] = None,
        deadband: float = 0.5,
    ) -> dict:
        """
        Optimum Stop – Abschaltzeit-Optimierung mit Thermischer Masse.

        Determines whether heating can be stopped early because the room's thermal
        inertia will coast the temperature down to the next scheduled setpoint by the
        time the schedule changes.

        Returns a dict:
          {
            "active": bool,           True if heating should be withheld now
            "minutes_until_change": float | None,
            "predicted_temp": float | None,   temp at period-change time without heating
            "next_target": float | None,
          }
        """
        result: dict = {"active": False, "minutes_until_change": None,
                        "predicted_temp": None, "next_target": None}

        if current_temp is None or outdoor_temp is None:
            return result

        cooling_rate = self.get_avg_cooling_rate(room_id)
        if cooling_rate is None or cooling_rate <= 0:
            return result

        # Only activate when room is warmer than outdoor (heat flows out)
        if current_temp <= outdoor_temp:
            return result

        # Get current period end and next period target from IHC schedules
        active_scheds = room.get("schedules", [])
        if not active_scheds:
            return result

        _now = dt_util.now()
        mgr = self._room_schedule_manager(room, _now)

        minutes_until_change = mgr.get_active_period_end_minutes(now=_now)
        if minutes_until_change is None or minutes_until_change <= 0 or minutes_until_change > 90:
            # Only optimise within 90 min of period end to avoid false triggers
            return result

        # v3.0.0 – what follows is whatever the schedule says at the moment this period
        # ends (asked for that moment, so a day change and that day's plan variants count).
        # Comparing only the clock strings took a period on ANOTHER day that happens to
        # start at the same time for the direct successor.
        _end = _now + timedelta(minutes=minutes_until_change)
        next_period = self._room_schedule_manager(room, _end).get_active_period(now=_end)

        # Resolve the period's mode to a temperature the same way _calculate_target_temp
        # does for the active period — the raw "temperature" field is only meaningful for
        # manual/legacy periods; comfort/eco/sleep/away periods are resolved dynamically
        # from the live heating curve and can drift arbitrarily far from a stale stored value.
        comfort_base, eco_base, sleep_base, away_base = self._get_room_preset_temps(room, outdoor_temp)
        mode_to_temp = {
            ROOM_MODE_COMFORT: comfort_base,
            ROOM_MODE_ECO:     eco_base,
            ROOM_MODE_SLEEP:   sleep_base,
            ROOM_MODE_AWAY:    away_base,
        }
        if next_period is not None:
            next_mode = next_period.get("mode", "manual")
            if next_mode in mode_to_temp:
                next_target = mode_to_temp[next_mode]
            else:
                next_target = float(next_period.get("temperature", current_temp))
        else:
            # v3.0.0 – a gap follows: the room drops to "Außerhalb der Heizzeiten" (eco by
            # default), not to the mode of the next period hours later
            off_mode = room.get(CONF_HA_SCHEDULE_OFF_MODE, DEFAULT_HA_SCHEDULE_OFF_MODE)
            next_target = {ROOM_MODE_SLEEP: sleep_base, ROOM_MODE_AWAY: away_base}.get(off_mode, eco_base)
        # Only useful when next period has a LOWER target (otherwise no coast needed)
        if next_target >= current_temp - 0.3:
            return result

        # Predict temperature at period end using cooling rate:
        #   ΔT = cooling_rate [°C/h per °C delta] × (current - outdoor) × hours
        hours = minutes_until_change / 60.0
        delta_predicted = cooling_rate * (current_temp - outdoor_temp) * hours
        predicted_temp = round(current_temp - delta_predicted, 1)

        result["minutes_until_change"] = round(minutes_until_change, 1)
        result["predicted_temp"] = predicted_temp
        result["next_target"] = next_target

        # v3.0.0 – stop only if the room stays within OPTIMUM_STOP_MAX_DROP below the lower
        # edge of the deadband of the CURRENT target until the period ends. It used to stop
        # as soon as the room would coast down to the NEXT (lower) target, i.e. it gave up
        # comfort for up to 90 minutes. This is only called with demand > 0, i.e. the room is
        # already below target - deadband, so the limit must be measured from there.
        if target_temp is not None and predicted_temp >= target_temp - deadband - self.OPTIMUM_STOP_MAX_DROP:
            result["active"] = True

        return result

    def get_warmup_curve_data(self, room_id: str) -> list:
        """Return list of {bucket, avg_minutes, samples} sorted by outdoor temp for display."""
        by_temp = self._warmup_history_by_temp.get(room_id, {})
        result = []
        for bucket in sorted(by_temp.keys()):
            samples = by_temp[bucket]
            if samples:
                result.append({
                    "outdoor_temp": bucket,
                    "avg_minutes": round(sum(samples) / len(samples), 1),
                    "samples": len(samples),
                })
        return result

    def _detect_sensor_anomaly(self, room_id: str) -> Optional[str]:
        """
        Roadmap 1.1 – Anomalie-Erkennung.

        Returns a short anomaly description or None.
        Checks:
          - Sensor drift: last 10 readings all identical (stuck value)
          - Sudden drop: temperature fell > 4 °C in last 3 readings (window open?)
        """
        history = list(self._temp_history.get(room_id, []))
        if len(history) < 3:
            return None
        vals = [p["v"] for p in history]
        # Stuck sensor: last 10 readings (or all available) are identical
        check = vals[-10:]
        if len(check) >= 5 and len(set(check)) == 1:
            return "sensor_stuck"
        # Sudden temperature drop (>4°C over last 3 readings)
        if vals[-1] < vals[-3] - 4.0:
            return "temp_drop"
        return None

    def _schedule_condition(self, entry: dict) -> Optional[bool]:
        """Condition of an IHC schedule group or HA schedule entry: None = it has none
        (always applies), otherwise whether it is met right now.

        v3.0.0 – besides "entity has state" (several states comma-separated, e.g.
        "home,on"): a calendar event (optionally only with a keyword in its title),
        IHC's guest mode, the holiday calendar, someone / nobody at home."""
        ctype = entry.get("condition_type") or ""
        eid = entry.get("condition_entity", "") or ""
        if ctype == "guest":
            return self._system_mode == SYSTEM_MODE_GUEST
        if ctype == "holiday":
            return bool(getattr(self, "_holiday_active", False))
        if ctype in ("home", "nobody_home"):
            home = self._check_presence()
            return home if ctype == "home" else not home
        if not eid:
            return None
        state = self.hass.states.get(eid)
        if state is None:
            return False
        keyword = str(entry.get("condition_keyword", "") or "").strip().casefold()
        if eid.startswith("calendar.") and keyword:
            text = f"{state.attributes.get('message', '')} {state.attributes.get('description', '')}"
            return state.state == STATE_ON and keyword in text.casefold()
        wanted = [x.strip() for x in str(entry.get("condition_state", "on") or "on").split(",") if x.strip()]
        return state.state in (wanted or ["on"])

    def _is_schedule_group_active(self, schedule_group: dict) -> bool:
        """True if the group's condition is met or it has none."""
        return self._schedule_condition(schedule_group) is not False

    def _room_has_guest_plan(self, room: dict) -> bool:
        """A schedule group / HA schedule entry that applies only in guest mode."""
        return any(e.get("condition_type") == "guest"
                   for e in list(room.get(CONF_SCHEDULES, []) or []) + list(room.get(CONF_HA_SCHEDULES, []) or []))

    def _room_schedule_groups(self, room: dict, now) -> list:
        """The room's IHC schedule groups that apply now, in priority order (see
        schedule_manager.pick_schedule_groups: plan variants replace the normal plan)."""
        return pick_schedule_groups(room.get(CONF_SCHEDULES, []) or [], self._schedule_condition, now.weekday())

    def _room_schedule_manager(self, room: dict, now) -> ScheduleManager:
        """ScheduleManager for the groups that apply today; the after-midnight part of an
        overnight period comes from the groups that applied yesterday (v3.0.0)."""
        groups = room.get(CONF_SCHEDULES, []) or []
        yesterday = pick_schedule_groups(groups, self._schedule_condition, (now.weekday() - 1) % 7)
        return ScheduleManager(self._room_schedule_groups(room, now), tail_schedules=yesterday)

    def get_next_schedule_period(self, room_id: str) -> Optional[dict]:
        """Return the next scheduled period for a room (for informational display)."""
        room = self.get_room_config(room_id) if hasattr(self, "get_room_config") else None
        if not room or not room.get(CONF_SCHEDULES):
            return None
        now = dt_util.now()
        return self._room_schedule_manager(room, now).get_next_period(now=now)

    def get_avg_warmup_minutes(self, room_id: str) -> Optional[float]:
        """Average warmup duration in minutes for predictive pre-heating."""
        history = self._warmup_history.get(room_id, [])
        if not history:
            return None
        return round(sum(history) / len(history), 1)

    def _get_room_preset_temps(self, room: dict, outdoor_temp: Optional[float]) -> tuple[float, float, float, float]:
        """
        Compute outdoor-regulated comfort/eco/sleep/away base temperatures for a room.

        comfort = comfort_temp + curve(outdoor) - curve(10 °C)  [no outdoor temp: comfort_temp]
        eco     = min(eco_max_temp,   comfort - eco_offset)
        sleep   = min(sleep_max_temp, comfort - sleep_offset)
        away    = min(away_max_temp,  comfort - away_offset)

        Values are bounded by room min_temp/max_temp but do NOT include room_offset
        (that is applied separately in _calculate_target_temp when returning).

        Returns (comfort_base, eco_base, sleep_base, away_base) – all WITHOUT room_offset.
        """
        min_temp     = float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
        max_temp     = float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
        abs_min_temp = float(room.get(CONF_ABSOLUTE_MIN_TEMP, DEFAULT_ABSOLUTE_MIN_TEMP))
        # Effective floor is the higher of min_temp and absolute_min_temp
        effective_floor = max(min_temp, abs_min_temp)

        comfort_base = float(room.get(CONF_COMFORT_TEMP, DEFAULT_COMFORT_TEMP))
        if outdoor_temp is not None:
            # v3.0.0 – the room's own Wohlfühltemperatur is the base, the curve only adds the
            # weather correction around 10 °C outside (colder walls -> a bit warmer). Before,
            # the curve replaced the Wohlfühltemperatur completely as soon as an outdoor
            # temperature existed (since 2.6.0 always, via the weather fallback), so every
            # room heated to the same value whatever was set for it.
            curve_out = self._curve_outdoor(outdoor_temp) if hasattr(self, "_curve_outdoor") else outdoor_temp
            comfort_base += (self._heating_curve.get_target_temp(curve_out)
                             - self._heating_curve.get_target_temp(CURVE_REFERENCE_OUTDOOR))

        comfort_base = min(max_temp, max(effective_floor, comfort_base))

        # Dynamic comfort/eco temperature via HA entities (Blueprint: input_temperature_comfort/eco)
        comfort_entity = room.get(CONF_COMFORT_TEMP_ENTITY, "")
        if comfort_entity:
            entity_state = self.hass.states.get(comfort_entity)
            if entity_state and entity_state.state not in ("unknown", "unavailable"):
                try:
                    comfort_base = min(max_temp, max(effective_floor, float(entity_state.state)))
                except (ValueError, TypeError):
                    pass  # keep curve-based value on parse error

        eco_offset  = float(room.get(CONF_ECO_OFFSET, DEFAULT_ECO_OFFSET))
        eco_max     = float(room.get(CONF_ECO_MAX_TEMP, DEFAULT_ECO_MAX_TEMP))
        eco_base    = min(eco_max, min(max_temp, max(effective_floor, comfort_base - eco_offset)))

        eco_entity = room.get(CONF_ECO_TEMP_ENTITY, "")
        if eco_entity:
            entity_state = self.hass.states.get(eco_entity)
            if entity_state and entity_state.state not in ("unknown", "unavailable"):
                try:
                    eco_base = min(max_temp, max(effective_floor, float(entity_state.state)))
                except (ValueError, TypeError):
                    pass  # keep offset-based value on parse error

        sleep_offset = float(room.get(CONF_SLEEP_OFFSET, DEFAULT_SLEEP_OFFSET))
        sleep_max    = float(room.get(CONF_SLEEP_MAX_TEMP, DEFAULT_SLEEP_MAX_TEMP))
        sleep_profile = room.get(CONF_SLEEP_TEMP_PROFILE, [])
        profile_temp = interpolate_sleep_profile(sleep_profile, dt_util.now().time()) if sleep_profile else None
        if profile_temp is not None:
            # Profile points are absolute target temps (not offsets from comfort) -
            # only clamp to the room's hard floor/ceiling, sleep_max_temp doesn't apply here.
            sleep_base = min(max_temp, max(effective_floor, profile_temp))
        else:
            sleep_base   = min(sleep_max, min(max_temp, max(effective_floor, comfort_base - sleep_offset)))

        away_offset  = float(room.get(CONF_AWAY_OFFSET, DEFAULT_AWAY_OFFSET))
        away_max     = float(room.get(CONF_AWAY_MAX_TEMP, DEFAULT_AWAY_MAX_TEMP))
        away_base    = min(away_max, min(max_temp, max(effective_floor, comfort_base - away_offset)))

        return comfort_base, eco_base, sleep_base, away_base

    def build_upgrade_report(self) -> dict:
        """v3.0.0 – update assistant: per room what it heated to up to 2.8 and what it heats
        to now, at today's outdoor temperature and at -10 °C.

        Up to 2.8 the curve value replaced the Wohlfühltemperatur (comfort = curve(outdoor),
        the same for every room); now comfort = Wohlfühltemperatur + curve(outdoor) -
        curve(10 °C). Between the periods of an IHC week plan the room heated to comfort,
        now it uses "Außerhalb der Heizzeiten". The old curve comes from the migration notice
        (async_migrate_entry), because the migration may have replaced it.
        """
        notice = self.get_config().get(CONF_UPGRADE_NOTICE)
        if not isinstance(notice, dict):
            return {"available": False}
        try:
            old_curve = HeatingCurve(notice.get("old_curve"))
        except (TypeError, ValueError, KeyError):
            old_curve = HeatingCurve(DEFAULT_HEATING_CURVE)
        r1 = lambda v: None if v is None else round(float(v), 1)  # noqa: E731
        # the value of the last cycle - _get_outdoor_temp() has side effects (source, cache)
        outdoor = (getattr(self, "data", None) or {}).get("outdoor_temp")
        curve_out = self._curve_outdoor(outdoor) if hasattr(self, "_curve_outdoor") else outdoor
        ref = self._heating_curve.get_target_temp(CURVE_REFERENCE_OUTDOOR)
        corr = lambda o: self._heating_curve.get_target_temp(o) - ref  # noqa: E731
        corr_now = corr(curve_out) if curve_out is not None else 0.0
        corr_cold = corr(UPGRADE_COLD_OUTDOOR)
        corr_warm = corr(20.0)
        old_points = [dict(p) for p in old_curve.points]
        rooms = []
        for room in self.get_rooms():
            floor = max(float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)),
                        float(room.get(CONF_ABSOLUTE_MIN_TEMP, DEFAULT_ABSOLUTE_MIN_TEMP)))
            max_t = float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
            clamp = lambda v: min(max_t, max(floor, v))  # noqa: E731
            offset = float(room.get(CONF_ROOM_OFFSET, 0.0) or 0.0)
            comfort = float(room.get(CONF_COMFORT_TEMP, DEFAULT_COMFORT_TEMP))
            # a comfort entity (input_number) set the value before and still does
            entity_id = room.get(CONF_COMFORT_TEMP_ENTITY, "") or ""
            entity_val = None
            if entity_id:
                st = self.hass.states.get(entity_id)
                if st and st.state not in ("unknown", "unavailable"):
                    try:
                        entity_val = clamp(float(st.state))
                    except (TypeError, ValueError):
                        entity_val = None

            def old_base(o):
                if entity_val is not None:
                    return entity_val
                return clamp(comfort if o is None else old_curve.get_target_temp(o))

            def new_base(c):
                return entity_val if entity_val is not None else clamp(comfort + c)

            old_now, new_now = old_base(curve_out), new_base(corr_now)
            between = None
            if any(isinstance(g, dict) and g.get("periods") for g in room.get(CONF_SCHEDULES, []) or []):
                _c, eco, sleep, away = self._get_room_preset_temps(room, outdoor)
                mode = room.get(CONF_HA_SCHEDULE_OFF_MODE, DEFAULT_HA_SCHEDULE_OFF_MODE)
                temp = {"eco": eco, "sleep": sleep, "away": away}.get(mode, eco)
                between = {"mode": mode if mode in ("eco", "sleep", "away") else "eco",
                           "old": r1(old_now + offset), "new": r1(temp + offset)}
            rooms.append({
                "room_id": room.get(CONF_ROOM_ID),
                "name": room.get(CONF_ROOM_NAME, ""),
                "comfort_temp": r1(comfort),
                "comfort_entity": entity_id if entity_val is not None else "",
                "floor": r1(floor),
                "max": r1(max_t),
                "offset": r1(offset),
                "old_now": r1(old_now + offset),
                "new_now": r1(new_now + offset),
                "old_cold": r1(old_base(UPGRADE_COLD_OUTDOOR) + offset),
                "new_cold": r1(new_base(corr_cold) + offset),
                # Wohlfühltemperatur that heats like before at today's weather (with an
                # unchanged curve: at every outdoor temperature)
                "comfort_like_before": r1(old_base(curve_out) - corr_now) if entity_val is None else None,
                "between": between,
            })
        effective = self.heating_curve_points() if hasattr(self, "heating_curve_points") else []
        return {
            "available": True,
            "version": notice.get("version", ""),
            "pending": not notice.get("dismissed", False),
            "outdoor": r1(curve_out),
            "cold_outdoor": UPGRADE_COLD_OUTDOOR,
            "correction_now": r1(corr_now),
            "correction_cold": r1(corr_cold),
            # same rule as the curve tab's warning
            "steep": corr_cold > 2 or corr_warm < -2,
            "curve_anchor": r1(ref),
            # the unchanged old default was replaced by the flat curve during the update
            "curve_replaced": same_curve(old_points, DEFAULT_HEATING_CURVE)
                              and not same_curve(effective, DEFAULT_HEATING_CURVE),
            "rooms": rooms,
        }

    def _comfort_extend_active(self, room: dict) -> bool:
        """Return True if ANY comfort-extension condition is currently met."""
        # New-style: list of {entity, state} entries (OR logic)
        entries = room.get(CONF_COMFORT_EXTEND_ENTRIES, [])
        for entry in entries:
            entity = entry.get("entity", "")
            expected = entry.get("state", DEFAULT_COMFORT_EXTEND_STATE)
            if entity:
                s = self.hass.states.get(entity)
                if s is not None and s.state == expected:
                    return True
        # Legacy single entity (backward compat)
        entity = room.get(CONF_COMFORT_EXTEND_ENTITY, "")
        if entity:
            expected = room.get(CONF_COMFORT_EXTEND_STATE, DEFAULT_COMFORT_EXTEND_STATE)
            s = self.hass.states.get(entity)
            if s is not None and s.state == expected:
                return True
        return False

    def _calculate_target_temp(self, room: dict, outdoor_temp: Optional[float]) -> tuple[float, dict]:
        """
        Calculate the effective target temperature for a room.

        Priority (highest wins):
          1. System mode override (AWAY, VACATION → fixed global temp)
          2. Room mode override (COMFORT, ECO, SLEEP, AWAY, OFF, MANUAL)
          3. Active schedule period temperature
          4. Heating curve target + room offset (default)

        This is only Phase A of the full decision chain - coordinator._process_room()
        applies further modifiers afterwards (boosts, window restore/cascade, felt-temp),
        and _update_phase_apply_trv_setpoints() can still override everything at send time
        (window open, startup grace, summer mode, ...). See CLAUDE.md Kapitel 15
        "Prioritätenkette" for the full, accurate A→D chain and where to add a new rule.

        Returns (effective_target_temp, metadata_dict)
        """
        room_id = room.get(CONF_ROOM_ID, "")
        room_offset = float(room.get(CONF_ROOM_OFFSET, 0.0))
        min_temp = float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
        max_temp = float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))

        cfg = self.get_config()
        room_mode = self.get_room_mode(room_id)
        system_mode = self._system_mode

        frost_temp = self._get_frost_protection_temp()

        # Compute outdoor-regulated base temps (WITHOUT room_offset — applied at return time)
        comfort_base, eco_base, sleep_base, away_base = self._get_room_preset_temps(room, outdoor_temp)

        # --- 1. System mode overrides ---
        if system_mode == SYSTEM_MODE_OFF:
            off_use_frost = bool(cfg.get(CONF_OFF_USE_FROST_PROTECTION, DEFAULT_OFF_USE_FROST_PROTECTION))
            if off_use_frost:
                # Legacy behaviour: keep valves at frost-protection temp
                return frost_temp, {"source": "frost_protection", "schedule_active": False}
            else:
                # Default: valves are turned off completely (handled in update loop)
                return frost_temp, {"source": "system_off", "schedule_active": False}

        if system_mode == SYSTEM_MODE_AWAY:
            away_temp = float(cfg.get(CONF_AWAY_TEMP, DEFAULT_AWAY_TEMP))
            # Frost protection: away temp must be at least frost_temp
            return max(away_temp, frost_temp), {"source": "system_away", "schedule_active": False}

        if system_mode == SYSTEM_MODE_VACATION:
            vac_temp = float(cfg.get(CONF_VACATION_TEMP, DEFAULT_VACATION_TEMP))
            return max(vac_temp, frost_temp), {"source": "system_vacation", "schedule_active": False}

        # v3.0.0 – a room with its own guest plan (schedule group / HA schedule entry with
        # the condition "Gäste-Modus") follows that plan instead of flat comfort.
        if system_mode == SYSTEM_MODE_GUEST and not self._room_has_guest_plan(room):
            return min(max_temp, max(min_temp, comfort_base + room_offset)), {
                "source": "guest_mode", "schedule_active": False
            }

        if system_mode == SYSTEM_MODE_HEAT:
            # Explicit "heat now" override: force full comfort heating everywhere,
            # ignoring schedule/room mode (e.g. cold day, Heizperiode still off,
            # need hot water NOW). Same priority as the other system-mode overrides.
            return min(max_temp, max(min_temp, comfort_base + room_offset)), {
                "source": "system_heat", "schedule_active": False
            }

        # --- 1c. Room temperature threshold override (Blueprint: input_mode_room_temperature_threshold) ---
        # If current room temp is below threshold, force comfort heating regardless of room mode.
        # Does NOT override system-level OFF/VACATION (handled above). MUST run before the
        # presence-based away checks (1b/1b2) below: this is a hard safety floor against
        # freezing rooms, and it must still apply while nobody is home (AUTO + presence-away),
        # not just when a room is manually set to AWAY.
        room_threshold = float(room.get(CONF_ROOM_TEMP_THRESHOLD, DEFAULT_ROOM_TEMP_THRESHOLD))
        if room_threshold > 0.0 and room_mode in (ROOM_MODE_AUTO, ROOM_MODE_ECO, ROOM_MODE_SLEEP, ROOM_MODE_AWAY):
            # Same multi-sensor-aware reading (with its last-known-value fallback) as the
            # main per-cycle read, instead of a separate raw single-sensor state read -
            # this safety floor benefits from the same robustness/multi-sensor averaging.
            current_temp = self._get_room_temp_sensors_reading(room)
            if current_temp is not None and current_temp < room_threshold:
                target = min(max_temp, max(min_temp, comfort_base + room_offset))
                return target, {
                    "source": "temp_threshold_override",
                    "schedule_active": False,
                    "threshold": room_threshold,
                    "current_temp": current_temp,
                }

        # --- 1b0. Holiday calendar override (v1.8) ---
        # When a public holiday / school holiday calendar event is active, treat the day
        # as a weekend (use Saturday schedule) OR force comfort temperature.
        _holiday_active = getattr(self, "_holiday_active", False)
        if _holiday_active and room_mode == ROOM_MODE_AUTO:
            _holiday_mode = getattr(self, "_holiday_schedule_mode", "weekend")
            if _holiday_mode == "comfort":
                return min(max_temp, max(min_temp, comfort_base + room_offset)), {
                    "source": "holiday_comfort", "schedule_active": False
                }
            # "weekend" mode: if today is a weekday (Mon–Fri), fake Saturday for schedule lookup
            # We set _holiday_force_weekend on self so that the schedule manager call below
            # uses a modified datetime with weekday=5 (Saturday) instead of the real day.
            # This is stored as a simple boolean flag and read just before ScheduleManager calls.
            _today_weekday = dt_util.now().weekday()  # 0=Mon … 4=Fri → use Sat; 5/6 already weekend
            self._holiday_force_weekend = _today_weekday < 5
        else:
            self._holiday_force_weekend = False

        # --- 1b. Room-specific presence → away temp (Roadmap 1.2) ---
        if not self._check_room_presence(room) and room_mode == ROOM_MODE_AUTO:
            away_temp_room = float(room.get(CONF_AWAY_TEMP_ROOM, DEFAULT_AWAY_TEMP_ROOM))
            effective_away = max(away_temp_room, frost_temp)
            return min(max_temp, max(min_temp, effective_away)), {
                "source": "room_presence_away", "schedule_active": False,
                "away_base": effective_away,
            }

        # --- 1b2. PIR/motion sensor presence override ---
        # If a per-room PIR sensor is configured and confirms absence, apply away temp.
        pir_presence = self._check_room_pir_presence(room)
        if pir_presence is False and room_mode == ROOM_MODE_AUTO:
            away_temp_room = float(room.get(CONF_AWAY_TEMP_ROOM, DEFAULT_AWAY_TEMP_ROOM))
            effective_pir_away = max(away_temp_room, frost_temp)
            return min(max_temp, max(min_temp, effective_pir_away)), {
                "source": "pir_absence", "schedule_active": False,
                "away_base": effective_pir_away,
            }

        # --- 2. Room mode preset overrides ---
        if room_mode == ROOM_MODE_OFF:
            return min_temp, {"source": "room_off", "schedule_active": False}

        if room_mode == ROOM_MODE_AWAY:
            # Use per-room fixed away temperature if configured, else offset-based away_base
            away_temp_room = float(room.get(CONF_AWAY_TEMP_ROOM, DEFAULT_AWAY_TEMP_ROOM))
            effective_away = max(away_temp_room, frost_temp)
            return min(max_temp, max(min_temp, effective_away)), {
                "source": "room_away", "schedule_active": False, "away_base": effective_away,
            }

        if room_mode == ROOM_MODE_COMFORT:
            # Boost mode switches room_mode to COMFORT (see coordinator.set_room_boost).
            # If a custom boost temperature is configured, use it instead of the
            # regular comfort target while the boost is actually active.
            if room_id in getattr(self, "_boost_until", {}):
                boost_temp = float(room.get(CONF_BOOST_TEMP, DEFAULT_BOOST_TEMP))
                if boost_temp > 0.0:
                    return min(max_temp, max(min_temp, boost_temp)), {
                        "source": "boost", "schedule_active": False,
                        "boost_temp": boost_temp,
                    }
            return min(max_temp, max(min_temp, comfort_base + room_offset)), {
                "source": "comfort", "schedule_active": False,
                "comfort_base": comfort_base,
            }

        if room_mode == ROOM_MODE_ECO:
            return min(max_temp, max(min_temp, eco_base + room_offset)), {
                "source": "eco", "schedule_active": False,
                "eco_base": eco_base,
            }

        if room_mode == ROOM_MODE_SLEEP:
            return min(max_temp, max(min_temp, sleep_base + room_offset)), {
                "source": "sleep", "schedule_active": False,
                "sleep_base": sleep_base,
            }

        if room_mode == ROOM_MODE_MANUAL:
            manual = self.get_room_manual_temp(room_id)
            if manual is not None:
                return min(max_temp, max(min_temp, manual)), {
                    "source": "manual", "schedule_active": False
                }
            # No stored manual temp (e.g. after restart without persisted value) –
            # fall back to auto so the room continues heating normally.
            self._room_modes[room_id] = ROOM_MODE_AUTO
            self._room_manual_since.pop(room_id, None)
            self._room_manual_period_key.pop(room_id, None)
            self._room_manual_sched_states.pop(room_id, None)
            room_mode = ROOM_MODE_AUTO

        # Determine night setback modifier (applied to schedule and curve temps)
        night_setback = 0.0
        night_active = self._is_night_setback_active()
        if night_active:
            night_setback = float(cfg.get(CONF_NIGHT_SETBACK_OFFSET, DEFAULT_NIGHT_SETBACK_OFFSET))

        # Pre-heat window: per-room override > adaptive warmup history > qm-based > global static
        global_preheat  = int(cfg.get(CONF_PREHEAT_MINUTES, DEFAULT_PREHEAT_MINUTES))
        room_preheat_cfg = int(room.get(CONF_ROOM_PREHEAT_MINUTES, DEFAULT_ROOM_PREHEAT_MINUTES))
        room_qm          = float(room.get(CONF_ROOM_QM, DEFAULT_ROOM_QM))

        if room_preheat_cfg >= 0:
            # Explicit per-room override (0 = disabled for this room)
            static_preheat = room_preheat_cfg
        elif room_qm > 0 and global_preheat > 0:
            # Scale global preheat by room size relative to a 15 m² reference room
            static_preheat = max(1, round(global_preheat * math.sqrt(room_qm / 15.0)))
        else:
            static_preheat = global_preheat

        if cfg.get(CONF_OPTIMUM_START_ENABLED, DEFAULT_OPTIMUM_START_ENABLED):
            # v1.7 Optimum Start: use outdoor-temp-bucketed warmup history when available.
            # Falls back to adaptive/static if no bucketed data yet.
            _outdoor = getattr(self, "_last_outdoor_temp", None)
            if _outdoor is None:
                _outdoor = self._get_outdoor_temp()
            learned = self.get_learned_preheat_minutes(room_id, _outdoor) if _outdoor is not None else None
            # v2.8 – the room's RC model (thermal_model.py) predicts the warm-up for the
            # actual start temperature; blended with the bucketed history when both exist
            _model = getattr(self, "_model_warmup", {}).get(room_id)
            if _model is not None:
                learned = round((learned + _model) / 2) if learned is not None else round(_model * 1.1)
            if learned is not None:
                preheat_minutes = max(static_preheat, int(learned))
            elif static_preheat > 0 and cfg.get(CONF_ADAPTIVE_PREHEAT_ENABLED, DEFAULT_ADAPTIVE_PREHEAT_ENABLED):
                avg_warmup = self.get_avg_warmup_minutes(room_id)
                preheat_minutes = max(static_preheat, round(avg_warmup * 1.1)) if avg_warmup else static_preheat
            else:
                preheat_minutes = static_preheat
        elif static_preheat > 0 and cfg.get(CONF_ADAPTIVE_PREHEAT_ENABLED, DEFAULT_ADAPTIVE_PREHEAT_ENABLED):
            avg_warmup = self.get_avg_warmup_minutes(room_id)
            # Use historical warmup + 10% safety buffer (floor = static_preheat)
            preheat_minutes = max(static_preheat, round(avg_warmup * 1.1)) if avg_warmup else static_preheat
        else:
            preheat_minutes = static_preheat

        # v1.4 – ETA-based preheat: if someone arrives home soon, start heating early enough.
        # Use the ETA as an additional preheat trigger even if static/adaptive preheat is 0.
        eta_minutes = getattr(self, "_current_eta_minutes", None)
        if eta_minutes and eta_minutes > 0:
            preheat_minutes = max(preheat_minutes, int(eta_minutes))

        # Forecast cold night: start heating earlier when tonight will be cold.
        if cfg.get(CONF_FORECAST_COLDNIGHT_ENABLED, DEFAULT_FORECAST_COLDNIGHT_ENABLED):
            advance_hours = int(cfg.get(CONF_FORECAST_ADVANCE_HOURS, DEFAULT_FORECAST_ADVANCE_HOURS))
            if advance_hours > 0:
                forecast = self._get_weather_forecast()
                if forecast:
                    lookahead_days = int(cfg.get(CONF_FORECAST_LOOKAHEAD_DAYS, DEFAULT_FORECAST_LOOKAHEAD_DAYS))
                    tonight_min = self._get_forecast_min_within_days(forecast, lookahead_days)
                    coldnight_temp = float(cfg.get(CONF_FORECAST_COLDNIGHT_TEMP, DEFAULT_FORECAST_COLDNIGHT_TEMP))
                    if tonight_min is not None and tonight_min <= coldnight_temp:
                        preheat_minutes = preheat_minutes + advance_hours * 60

        # Temperature outside the heating times of a schedule ("Außerhalb der Heizzeiten").
        # v3.0.0 – "away" used to fall back to eco; it is now also used for IHC schedules.
        off_mode = room.get(CONF_HA_SCHEDULE_OFF_MODE, DEFAULT_HA_SCHEDULE_OFF_MODE)
        off_base = {ROOM_MODE_SLEEP: sleep_base, ROOM_MODE_AWAY: away_base}.get(off_mode, eco_base)

        def _off_result(kind: str):
            """Target + metadata outside the schedule's heating times (kind: ha_schedule / schedule)."""
            # ETA override: if someone is arriving home soon, heat to comfort instead of off-mode
            eta = getattr(self, "_current_eta_minutes", None)
            if eta and eta > 0:
                return min(max_temp, max(min_temp, comfort_base + room_offset - night_setback)), {
                    "source": "preheat", "schedule_active": False,
                    "eta_minutes": eta, "night_setback": night_setback,
                }
            tgt = min(max_temp, max(min_temp, off_base + room_offset - night_setback))
            ext = False
            if self._comfort_extend_active(room):
                floor = min(max_temp, max(min_temp, comfort_base + room_offset - night_setback))
                if tgt < floor:
                    tgt, ext = floor, True
            return tgt, {
                "source": "comfort_extended" if ext else f"{kind}_{off_mode}",
                "schedule_active": False,
                "ha_schedule_off_mode": off_mode,
                "off_mode": off_mode,
                "night_setback": night_setback,
                "comfort_extend_active": ext,
            }

        # --- 3a. HA schedule entities (external schedule.* entities with optional condition) ---
        # Each entry uses an existing room preset (comfort/eco/sleep/away) – no separate temp needed.
        # Priority: conditional schedules (condition_entity set) are evaluated BEFORE unconditional
        # ones so they act as overrides. Within each group, first active wins.
        ha_scheds = room.get(CONF_HA_SCHEDULES, [])
        if ha_scheds:
            mode_to_temp = {
                ROOM_MODE_COMFORT: comfort_base,
                ROOM_MODE_ECO:     eco_base,
                ROOM_MODE_SLEEP:   sleep_base,
                ROOM_MODE_AWAY:    away_base,
            }
            # Entries with a met condition first (they win), plan variants replace the
            # unconditional entries, entries whose condition is not met are dropped.
            for ha_sched in pick_schedule_groups(ha_scheds, self._schedule_condition, None):
                entity_id = ha_sched.get("entity", "")
                if not entity_id:
                    continue
                # Check whether the HA schedule is currently active
                sched_state = self.hass.states.get(entity_id)
                if sched_state and sched_state.state == STATE_ON:
                    sched_mode = ha_sched.get("mode", ROOM_MODE_COMFORT)
                    ha_temp = mode_to_temp.get(sched_mode, mode_to_temp[ROOM_MODE_COMFORT])
                    target = min(max_temp, max(min_temp, ha_temp + room_offset - night_setback))
                    # Comfort extend: if condition entity is active, don't drop below comfort
                    extend = False
                    if self._comfort_extend_active(room):
                        comfort_floor = min(max_temp, max(min_temp, comfort_base + room_offset - night_setback))
                        if target < comfort_floor:
                            target = comfort_floor
                            extend = True
                    return target, {
                        "source": "comfort_extended" if extend else "ha_schedule",
                        "schedule_active": True,
                        "ha_schedule_entity": entity_id,
                        "ha_schedule_mode": sched_mode,
                        "night_setback": night_setback,
                        "comfort_extend_active": extend,
                    }
            # Schedules configured but none active → configured off-mode (eco/sleep/away)
            return _off_result("ha_schedule")

        # --- 3b. Active internal schedule or upcoming pre-heat period ---
        all_schedules = room.get(CONF_SCHEDULES, [])
        if all_schedules:
            # v1.8 – Holiday weekend override: treat today as Saturday for schedule lookup
            # Always evaluate schedules in Home Assistant's configured time zone.
            # ScheduleManager's own default (datetime.now()) uses the OS/process time
            # zone, which differs on e.g. a UTC Docker host -> schedules ran 1-2 h off.
            _sched_now = dt_util.now()
            if getattr(self, "_holiday_force_weekend", False):
                _real_now = dt_util.now()
                # Move to next Saturday: weekday=5; timedelta shifts days
                _days_to_sat = (5 - _real_now.weekday()) % 7
                if _days_to_sat == 0:
                    _days_to_sat = 0  # already Saturday
                _sched_now = _real_now + timedelta(days=_days_to_sat)
                # Keep same time-of-day but use Saturday date
                _sched_now = _sched_now.replace(
                    hour=_real_now.hour, minute=_real_now.minute,
                    second=_real_now.second, microsecond=0
                )

            # Groups whose condition is met first, plan variants replace the normal plan
            # on the days they cover (v3.0.0 - before: list order, so a "Gäste" group below
            # the normal plan never won)
            schedule_mgr = self._room_schedule_manager(room, _sched_now)
            active_scheds = schedule_mgr.schedules
            active_period = schedule_mgr.get_active_period(now=_sched_now)

            # Pre-heat: if no active period but an upcoming one starts within preheat_minutes
            if active_period is None and preheat_minutes > 0:
                active_period = schedule_mgr.get_upcoming_period(preheat_minutes, now=_sched_now)
                if active_period:
                    source_tag = "preheat"
                else:
                    # No upcoming period found – but if ETA is active, heat to comfort anyway
                    eta_minutes = getattr(self, "_current_eta_minutes", None)
                    if eta_minutes and eta_minutes > 0:
                        target = min(max_temp, max(min_temp, comfort_base + room_offset - night_setback))
                        return target, {
                            "source": "preheat",
                            "schedule_active": False,
                            "eta_minutes": eta_minutes,
                            "night_setback": night_setback,
                        }
                    source_tag = "schedule"
            else:
                source_tag = "schedule"

            if active_period:
                # Resolve period mode to temperature:
                # comfort/eco/sleep/away → room preset; manual or legacy → stored temperature
                period_mode = active_period.get("mode", "manual")
                mode_to_temp = {
                    ROOM_MODE_COMFORT: comfort_base,
                    ROOM_MODE_ECO:     eco_base,
                    ROOM_MODE_SLEEP:   sleep_base,
                    ROOM_MODE_AWAY:    away_base,
                }
                if period_mode in mode_to_temp:
                    sched_temp = mode_to_temp[period_mode]
                else:
                    sched_temp = float(active_period.get("temperature", comfort_base))
                sched_offset = float(active_period.get("offset", 0.0))
                # Schedule temp + per-period offset + room offset - night setback
                target = sched_temp + sched_offset + room_offset - night_setback
                target = min(max_temp, max(min_temp, target))
                # Comfort extend: if condition entity is active, don't drop below comfort
                extend = False
                if self._comfort_extend_active(room):
                    comfort_floor = min(max_temp, max(min_temp, comfort_base + room_offset - night_setback))
                    if target < comfort_floor:
                        target = comfort_floor
                        extend = True
                return target, {
                    "source": "comfort_extended" if extend else source_tag,
                    "schedule_active": True,
                    "period_start": active_period["start"],
                    "period_end": active_period["end"],
                    "schedule_mode": period_mode,
                    "schedule_base": sched_temp,
                    "schedule_offset": sched_offset,
                    "night_setback": night_setback,
                    "comfort_extend_active": extend,
                }

            # v3.0.0 – outside the heating times of a day the plan covers: the room's
            # "Außerhalb der Heizzeiten" temperature (eco by default). Before, the room fell
            # through to the curve below = comfort all day, so a weekly plan saved nothing.
            if any(group_covers_day(g, _sched_now.weekday()) for g in active_scheds):
                return _off_result("schedule")

        # --- 4. Heating curve + room offset (default / outside schedule) ---
        # comfort_base is already the curve-derived comfort target (see _get_room_preset_temps)
        target = comfort_base + room_offset - night_setback
        target = min(max_temp, max(min_temp, target))
        return target, {
            "source": "heating_curve",
            "schedule_active": False,
            "curve_base": comfort_base,
            "eco_base": eco_base,
            "sleep_base": sleep_base,
            "room_offset": room_offset,
            "night_setback": night_setback,
        }
