"""Climate platform - one entity per room."""
from __future__ import annotations

import logging
from typing import Any, Optional

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
    HVACAction,
)
from homeassistant.const import UnitOfTemperature, ATTR_TEMPERATURE
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_DIRECT_VALVE_CONTROL,
    DEFAULT_DIRECT_VALVE_CONTROL,
    CONF_HEATING_TYPE,
    DEFAULT_HEATING_TYPE,
    CONF_FLOOR_ACTUATORS,
    CONF_FLOOR_ACTUATOR_INVERTED,
    DEFAULT_FLOOR_ACTUATOR_INVERTED,
    CONF_FLOOR_TEMP_SENSOR,
    CONF_RADIATOR_FLOW_SENSOR,
    CONF_RADIATOR_RETURN_SENSOR,
    CONF_FLOOR_MAX_TEMP,
    DEFAULT_FLOOR_MAX_TEMP,
    CONF_FLOOR_CYCLE_MINUTES,
    DEFAULT_FLOOR_CYCLE_MINUTES,
    CONF_WINDOW_TILT_MODE,
    DEFAULT_WINDOW_TILT_MODE,
    CONF_WINDOW_TILT_OFFSET,
    DEFAULT_WINDOW_TILT_OFFSET,
    CONF_WINDOW_TILT_OPEN_AFTER_MINUTES,
    DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES,
    CONF_DEWPOINT_GUARD_ENABLED,
    DEFAULT_DEWPOINT_GUARD_ENABLED,
    CONF_WINDOW_GLAZING,
    DEFAULT_WINDOW_GLAZING,
    CONF_DEWPOINT_GUARD_SKIP_SLEEP,
    DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP,
    CONF_DEWPOINT_GUARD_VENTILATE_FIRST,
    DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST,
    CONF_SHOWER_DETECTION_ENABLED,
    DEFAULT_SHOWER_DETECTION_ENABLED,
    DOMAIN,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_MIN_TEMP,
    CONF_MAX_TEMP,
    DEFAULT_MIN_TEMP,
    DEFAULT_MAX_TEMP,
    ROOM_MODE_AUTO,
    ROOM_MODE_COMFORT,
    ROOM_MODE_ECO,
    ROOM_MODE_SLEEP,
    ROOM_MODE_AWAY,
    ROOM_MODE_OFF,
    ROOM_MODE_MANUAL,
    SYSTEM_MODE_OFF,
    ATTR_DEMAND,
    ATTR_SCHEDULE_ACTIVE,
    ATTR_WINDOW_OPEN,
    ATTR_ROOM_MODE,
    CONF_ABSOLUTE_MIN_TEMP,
    CONF_ROOM_QM,
    CONF_ROOM_PREHEAT_MINUTES,
    CONF_WINDOW_REACTION_TIME,
    CONF_WINDOW_CLOSE_DELAY,
    CONF_HA_SCHEDULE_OFF_MODE,
    CONF_HUMIDITY_SENSOR,
    CONF_MOLD_PROTECTION_ENABLED,
    CONF_MOLD_HUMIDITY_THRESHOLD,
    CONF_CO2_SENSOR,
    CONF_CO2_THRESHOLD_GOOD,
    CONF_CO2_THRESHOLD_BAD,
    CONF_RADIATOR_KW,
    CONF_HKV_SENSOR,
    CONF_HKV_FACTOR,
    CONF_AWAY_TEMP_ROOM,
    DEFAULT_AWAY_TEMP_ROOM,
    CONF_BOOST_DEFAULT_DURATION,
    CONF_BOOST_TEMP,
    DEFAULT_BOOST_TEMP,
    CONF_TRV_TEMP_WEIGHT,
    DEFAULT_TRV_TEMP_WEIGHT,
    CONF_TRV_TEMP_OFFSET,
    DEFAULT_TRV_TEMP_OFFSET,
    CONF_TRV_MIN_SEND_INTERVAL,
    DEFAULT_TRV_MIN_SEND_INTERVAL,
    CONF_TRV_CALIBRATIONS,
    CONF_TEMP_CALIBRATION,
    DEFAULT_ABSOLUTE_MIN_TEMP,
    DEFAULT_ROOM_QM,
    DEFAULT_ROOM_PREHEAT_MINUTES,
    DEFAULT_WINDOW_REACTION_TIME,
    DEFAULT_WINDOW_CLOSE_DELAY,
    DEFAULT_HA_SCHEDULE_OFF_MODE,
    DEFAULT_MOLD_PROTECTION_ENABLED,
    DEFAULT_MOLD_HUMIDITY_THRESHOLD,
    DEFAULT_CO2_THRESHOLD_GOOD,
    DEFAULT_CO2_THRESHOLD_BAD,
    DEFAULT_RADIATOR_KW,
    DEFAULT_HKV_FACTOR,
    DEFAULT_BOOST_DEFAULT_DURATION,
    CONF_PRESENCE_SENSOR,
    CONF_PRESENCE_SENSOR_ON_DELAY,
    CONF_PRESENCE_SENSOR_OFF_DELAY,
    DEFAULT_PRESENCE_SENSOR_ON_DELAY,
    DEFAULT_PRESENCE_SENSOR_OFF_DELAY,
    CONF_WINDOW_OPEN_TEMP,
    DEFAULT_WINDOW_OPEN_TEMP,
    CONF_WINDOW_RESTORE_MODE,
    DEFAULT_WINDOW_RESTORE_MODE,
    CONF_WINDOW_CASCADE_ROOMS,
    CONF_WINDOW_CASCADE_DELAY_MINUTES,
    CONF_WINDOW_CASCADE_OFFSET,
    DEFAULT_WINDOW_CASCADE_DELAY_MINUTES,
    DEFAULT_WINDOW_CASCADE_OFFSET,
    CONF_ROOM_TEMP_THRESHOLD,
    DEFAULT_ROOM_TEMP_THRESHOLD,
    CONF_ROOM_IGNORE_HEATING_PERIOD,
    DEFAULT_ROOM_IGNORE_HEATING_PERIOD,
    CONF_SLEEP_TEMP_PROFILE,
    CONF_COVER_ENTITIES,
    CONF_WINDOW_ORIENTATION,
    CONF_SOLAR_PASSIVE_HEAT,
    DEFAULT_SOLAR_PASSIVE_HEAT,
    CONF_SOLAR_PASSIVE_COOL,
    DEFAULT_SOLAR_PASSIVE_COOL,
    CONF_LUX_SENSOR,
    CONF_SOLAR_EVENING_PRIVACY_ENABLED,
    DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED,
    CONF_SOLAR_GLARE_PROTECTION_ENABLED,
    DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED,
    CONF_COMFORT_TEMP_ENTITY,
    CONF_ECO_TEMP_ENTITY,
    CONF_COMFORT_EXTEND_ENTITY,
    CONF_COMFORT_EXTEND_STATE,
    CONF_COMFORT_EXTEND_ENTRIES,
    DEFAULT_COMFORT_EXTEND_STATE,
    CONF_AGGRESSIVE_MODE_ENABLED,
    DEFAULT_AGGRESSIVE_MODE_ENABLED,
    CONF_AGGRESSIVE_MODE_RANGE,
    DEFAULT_AGGRESSIVE_MODE_RANGE,
    CONF_AGGRESSIVE_MODE_OFFSET,
    DEFAULT_AGGRESSIVE_MODE_OFFSET,
)
from .coordinator import IHCCoordinator

_LOGGER = logging.getLogger(__name__)

# Map HA preset names to our room modes (permanent modes only)
PRESET_TO_MODE = {
    "Auto": ROOM_MODE_AUTO,
    "Comfort": ROOM_MODE_COMFORT,
    "Eco": ROOM_MODE_ECO,
    "Sleep": ROOM_MODE_SLEEP,
    "Away": ROOM_MODE_AWAY,
    "Manual": ROOM_MODE_MANUAL,
}
MODE_TO_PRESET = {v: k for k, v in PRESET_TO_MODE.items()}
# "Boost" is a runtime-only preset – handled separately in preset_mode/async_set_preset_mode.
# It must NOT be in PRESET_TO_MODE to avoid MODE_TO_PRESET overwriting "Comfort" → "Boost".

HVAC_MODE_MAP = {
    ROOM_MODE_OFF: HVACMode.OFF,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IHCCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []
    for room in coordinator.get_rooms():
        entities.append(IHCRoomClimate(coordinator, entry, room))
    async_add_entities(entities, update_before_add=True)


# IHC attributes that stay in the recorder history (see _unrecorded_attributes below)
RECORDED_ATTRS = frozenset({"demand", "room_mode", "source", "window_open"})


class IHCRoomClimate(CoordinatorEntity, ClimateEntity):
    """Climate entity representing a single room."""

    _attr_has_entity_name = False
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_preset_modes = list(PRESET_TO_MODE.keys()) + ["Boost"]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )
    # Recorder: keep the standard climate attributes (current/target temperature, hvac_action)
    # plus the few IHC values worth a history graph (_RECORDED_ATTRS). Everything else is a
    # live mirror for the panel - recording it wrote ~6 KB per room per minute into the
    # database (v3.0). tests_ha/test_recorder.py fails if a new attribute is missing here.
    _unrecorded_attributes = frozenset({
        "absolute_min_temp",
        "afterheat_coasting",
        "afterheat_minutes",
        "afterheat_overshoot",
        "afterheat_samples",
        "aggressive_mode_enabled",
        "aggressive_mode_offset",
        "aggressive_mode_range",
        "anomaly",
        "avg_cooling_rate",
        "avg_warmup_minutes",
        "away_max_temp",
        "away_offset",
        "away_temp_eff",
        "away_temp_room",
        "boost_default_duration",
        "boost_remaining",
        "boost_temp",
        "child_lock",
        "co2_ppm",
        "co2_preheat_boost",
        "co2_sensor",
        "co2_threshold_bad",
        "co2_threshold_good",
        "co2_ventilation_eta_minutes",
        "comfort_extend_active",
        "comfort_extend_entity",
        "comfort_extend_entries",
        "comfort_extend_state",
        "comfort_temp",
        "comfort_temp_eff",
        "comfort_temp_entity",
        "cover_entities",
        "deadband",
        "demand_heatmap",
        "dewpoint_guard",
        "dewpoint_guard_enabled",
        "dewpoint_guard_skip_sleep",
        "dewpoint_guard_ventilate_first",
        "direct_valve_control",
        "eco_max_temp",
        "eco_offset",
        "eco_temp_eff",
        "eco_temp_entity",
        "energy_today_kwh",
        "energy_yesterday_kwh",
        "external_sensor_sync",
        "feel_learned_offset",
        "feel_learned_profile",
        "feel_temp_offset",
        "feel_temp_until",
        "felt_temperature",
        "floor_actuator_inverted",
        "floor_actuators",
        "floor_cycle_minutes",
        "floor_duty",
        "floor_feedforward",
        "floor_max_temp",
        "floor_on",
        "floor_open",
        "floor_protect_active",
        "floor_temp",
        "floor_temp_entity",
        "floor_temp_sensor",
        "ha_schedule_blocks",
        "ha_schedule_entity",
        "ha_schedule_mode",
        "ha_schedule_off_mode",
        "ha_schedules",
        "heat_check",
        "heating_type",
        "hkv_factor",
        "hkv_sensor",
        "humidity",
        "humidity_sensor",
        "hydraulic_basis",
        "hydraulic_hint",
        "hydraulic_hours",
        "hydraulic_valve_avg",
        "ignore_heating_period",
        "instant_power_w",
        "learned_preheat_minutes",
        "lux_sensor",
        "manual_temp",
        "manual_trigger",
        "max_temp",
        "min_flow_active",
        "min_temp",
        "model_warmup_minutes",
        "mold",
        "mold_humidity_threshold",
        "mold_protection_enabled",
        "mould_index",
        "mould_level",
        "next_period",
        "night_setback",
        "no_heat_reason",
        "optimum_stop_active",
        "optimum_stop_minutes",
        "optimum_stop_predicted",
        "person_offset",
        "persons_home_with_preference",
        "pir_presence",
        "presence_sensor",
        "presence_sensor_off_delay",
        "presence_sensor_on_delay",
        "price_preheat",
        "radiator_flow_sensor",
        "radiator_flow_temp",
        "radiator_kw",
        "radiator_return_sensor",
        "radiator_return_temp",
        "radiator_spread",
        "reason",
        "room_id",
        "room_offset",
        "room_preheat_minutes",
        "room_presence_active",
        "room_presence_entities",
        "room_qm",
        "room_temp_threshold",
        "runtime_today_minutes",
        "schedule_active",
        "schedule_suggestion",
        "schedules",
        "sensor_failed",
        "setback_advice",
        "shower_detection_enabled",
        "sleep_max_temp",
        "sleep_offset",
        "sleep_temp_eff",
        "sleep_temp_profile",
        "solar_cover_active",
        "solar_cover_overridden",
        "solar_cover_position",
        "solar_cover_reason",
        "solar_evening_privacy_enabled",
        "solar_glare_protection_enabled",
        "solar_passive_cool",
        "solar_passive_heat",
        "spread_info",
        "surface_rh",
        "target_adjustments",
        "target_base",
        "temp_calibration",
        "temp_sensor",
        "temp_sensors",
        "thermal_bridge",
        "thermal_model",
        "trv_any_heating",
        "trv_avg_valve",
        "trv_calibrations",
        "trv_capabilities",
        "trv_humidity",
        "trv_low_battery",
        "trv_min_battery",
        "trv_min_send_interval",
        "trv_raw_temp",
        "trv_stuck_valves",
        "trv_suggested_offset",
        "trv_temp_offset",
        "trv_temp_weight",
        "valve_entities",
        "valve_limit",
        "ventilation",
        "wakeup_active",
        "wakeup_enabled",
        "warmup_curve",
        "warmup_stall_active",
        "warmup_stall_expected_minutes",
        "warmup_stall_minutes_elapsed",
        "window_auto_detected",
        "window_cascade_active",
        "window_cascade_delay_minutes",
        "window_cascade_offset",
        "window_cascade_offset_cfg",
        "window_cascade_rooms",
        "window_cascade_source",
        "window_close_delay",
        "window_glazing",
        "window_open_minutes",
        "window_open_temp",
        "window_orientation",
        "window_reaction_time",
        "window_restore_mode",
        "window_sensors",
        "window_state",
        "window_tilt_mode",
        "window_tilt_offset",
        "window_tilt_open_after_minutes",
    })

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}"
        self._attr_name = f"IHC {self._room_name}"
        self._attr_min_temp = float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
        self._attr_max_temp = float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
        self._attr_target_temperature_step = 0.5

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, f"{self._entry.entry_id}_{self._room_id}")},
            "name": f"IHC {self._room_name}",
            "manufacturer": "IHC",
            "model": "Zimmer",
            "via_device": (DOMAIN, self._entry.entry_id),
        }

    @property
    def _room_data(self) -> Optional[dict]:
        if self.coordinator.data:
            return self.coordinator.data.get("rooms", {}).get(self._room_id)
        return None

    @property
    def current_temperature(self) -> Optional[float]:
        d = self._room_data
        return d.get("current_temp") if d else None

    @property
    def target_temperature(self) -> Optional[float]:
        # In summer mode there is no heating target
        if (self.coordinator.data or {}).get("summer_mode", False):
            return None
        # During boost: report max_temp so the climate tile matches what we send to the TRV
        if self.coordinator.get_boost_remaining_minutes(self._room_id) > 0:
            room_cfg = self.coordinator.get_room_config(self._room_id) or {}
            return float(room_cfg.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
        d = self._room_data
        return d.get("target_temp") if d else None

    @property
    def hvac_mode(self) -> HVACMode:
        if self.coordinator.get_system_mode() == SYSTEM_MODE_OFF:
            return HVACMode.OFF
        # Summer mode: heating globally disabled
        if (self.coordinator.data or {}).get("summer_mode", False):
            return HVACMode.OFF
        mode = self.coordinator.get_room_mode(self._room_id)
        if mode == ROOM_MODE_OFF:
            return HVACMode.OFF
        # Window open → OFF (heating is disabled while ventilating)
        d = self._room_data
        if d and d.get("window_open"):
            return HVACMode.OFF
        return HVACMode.HEAT

    @property
    def hvac_action(self) -> Optional[HVACAction]:
        d = self._room_data
        if d is None:
            return None
        if self.coordinator.data and self.coordinator.data.get("summer_mode", False):
            return HVACAction.OFF
        if self.coordinator.get_system_mode() == SYSTEM_MODE_OFF:
            return HVACAction.OFF
        if d.get("room_mode") == ROOM_MODE_OFF:
            return HVACAction.OFF
        # Window open → IDLE (heating paused while ventilating)
        if d.get("window_open"):
            return HVACAction.IDLE

        # v3.0.0 – floor actuators: open = heating; a room with only actuators idles when shut
        if d.get("floor_on"):
            return HVACAction.HEATING
        if d.get("floor_on") is not None and d.get("floor_only"):
            return HVACAction.IDLE

        demand = d.get("demand", 0)
        current_temp = d.get("current_temp")
        target_temp = d.get("target_temp")

        # demand > 0, TRV reports heating action, or valve physically open.
        # Valve > 8% is the most reliable signal – TRV's own controller has decided to heat.
        trv_avg_valve = d.get("trv_avg_valve")
        trv_any_heating = d.get("trv_any_heating", False)
        if (demand > 0
                or trv_any_heating
                or (trv_avg_valve is not None and trv_avg_valve > 8)):
            return HVACAction.HEATING
        # Fallback for TRVs that don't report valve position or hvac_action:
        # show HEATING whenever IHC is actively trying to heat the room
        # (target above current – the TRV received a setpoint above room temp).
        # Only when the TRV gave us no data at all - otherwise trv_any_heating already holds the
        # (reported or inferred) answer and a closed valve must show IDLE.
        if (trv_avg_valve is None and not trv_any_heating
                and d.get("trv_raw_temp") is None
                and current_temp is not None and target_temp is not None
                and current_temp < target_temp):
            return HVACAction.HEATING
        return HVACAction.IDLE

    @property
    def preset_mode(self) -> Optional[str]:
        # Read boost state directly from coordinator (not from room_data) so the
        # preset updates immediately on set_room_boost() without waiting for the
        # next coordinator refresh cycle.
        if self.coordinator.get_boost_remaining_minutes(self._room_id) > 0:
            return "Boost"
        mode = self.coordinator.get_room_mode(self._room_id)
        return MODE_TO_PRESET.get(mode, "Auto")

    @property
    def extra_state_attributes(self) -> dict:
        d = self._room_data or {}
        room_cfg = self.coordinator.get_room_config(self._room_id) or {}
        return {
            ATTR_DEMAND: d.get("demand", 0),
            ATTR_SCHEDULE_ACTIVE: d.get("schedule_active", False),
            ATTR_WINDOW_OPEN: d.get("window_open", False),
            ATTR_ROOM_MODE: d.get("room_mode", ROOM_MODE_AUTO),
            "source": d.get("source", ""),
            # Backlog 2026-11-02 – Decision-Sensor: human translation of "source" above,
            # plus why a below-target room isn't heating right now (None = nothing to explain)
            "reason": d.get("reason", ""),
            "no_heat_reason": d.get("no_heat_reason"),
            # Backlog 2026-11-02 – Kindersicherung: see switch.ihc_<room>_kindersicherung
            "child_lock": d.get("child_lock", False),
            "window_auto_detected": d.get("window_auto_detected", False),
            # v2.6 comfort + TRV capabilities
            "wakeup_enabled": room_cfg.get("wakeup_enabled", False),
            "wakeup_active": d.get("wakeup_active", False),
            "person_offset": d.get("person_offset", 0.0),
            "persons_home_with_preference": d.get("persons_home_with_preference", []),
            "feel_temp_offset": d.get("feel_temp_offset", 0.0),
            "feel_temp_until": d.get("feel_temp_until"),
            "feel_learned_offset": d.get("feel_learned_offset", 0.0),
            "feel_learned_profile": d.get("feel_learned_profile", []),
            "external_sensor_sync": d.get("external_sensor_sync", False),
            "trv_capabilities": d.get("trv_capabilities", []),
            "room_id": self._room_id,
            "boost_remaining": d.get("boost_remaining", 0),
            "night_setback": d.get("night_setback", 0.0),
            "runtime_today_minutes": d.get("runtime_today_minutes", 0.0),
            "energy_today_kwh": d.get("energy_today_kwh", 0.0),
            "energy_yesterday_kwh": d.get("energy_yesterday_kwh", 0.0),
            "instant_power_w": d.get("instant_power_w", 0.0),
            # Room config – exposed for frontend panel
            "temp_sensor": room_cfg.get("temp_sensor", ""),
            "temp_sensors": room_cfg.get("temp_sensors", []),
            "valve_entities": room_cfg.get("valve_entities", []),
            "window_sensors": room_cfg.get("window_sensors", []),
            # Legacy fixed temps (kept for fallback / sensor-absent scenario)
            "comfort_temp": room_cfg.get("comfort_temp", 21.0),
            "away_temp_room": room_cfg.get(CONF_AWAY_TEMP_ROOM, DEFAULT_AWAY_TEMP_ROOM),
            # Outdoor-regulated offsets & caps
            "eco_offset": room_cfg.get("eco_offset", 3.0),
            "sleep_offset": room_cfg.get("sleep_offset", 4.0),
            "away_offset": room_cfg.get("away_offset", 6.0),
            "eco_max_temp": room_cfg.get("eco_max_temp", 21.0),
            "sleep_max_temp": room_cfg.get("sleep_max_temp", 19.0),
            "sleep_temp_profile": room_cfg.get(CONF_SLEEP_TEMP_PROFILE, []),
            "away_max_temp": room_cfg.get("away_max_temp", 18.0),
            "ha_schedule_off_mode": room_cfg.get(CONF_HA_SCHEDULE_OFF_MODE, DEFAULT_HA_SCHEDULE_OFF_MODE),
            "ha_schedule_entity": d.get("ha_schedule_entity", ""),
            "ha_schedule_mode": d.get("ha_schedule_mode", ""),
            # Effective computed temps (from coordinator runtime data)
            "comfort_temp_eff": d.get("comfort_temp_eff"),
            "eco_temp_eff": d.get("eco_temp_eff"),
            "sleep_temp_eff": d.get("sleep_temp_eff"),
            "away_temp_eff": d.get("away_temp_eff"),
            "room_offset": room_cfg.get("room_offset", 0.0),
            "deadband": room_cfg.get("deadband", 0.5),
            # Per-room advanced settings
            "absolute_min_temp": room_cfg.get(CONF_ABSOLUTE_MIN_TEMP, DEFAULT_ABSOLUTE_MIN_TEMP),
            "min_temp": room_cfg.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP),
            "max_temp": room_cfg.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP),
            "room_qm": room_cfg.get(CONF_ROOM_QM, DEFAULT_ROOM_QM),
            "room_preheat_minutes": room_cfg.get(CONF_ROOM_PREHEAT_MINUTES, DEFAULT_ROOM_PREHEAT_MINUTES),
            "window_reaction_time": room_cfg.get(CONF_WINDOW_REACTION_TIME, DEFAULT_WINDOW_REACTION_TIME),
            "window_close_delay": room_cfg.get(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY),
            "schedules": room_cfg.get("schedules", []),
            "ha_schedules": room_cfg.get("ha_schedules", []),
            "ha_schedule_blocks": d.get("ha_schedule_blocks", {}),
            "next_period": d.get("next_period"),
            "anomaly": d.get("anomaly"),
            # Per-room energy config
            "radiator_kw": room_cfg.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW),
            "hkv_sensor": room_cfg.get(CONF_HKV_SENSOR, ""),
            "hkv_factor": room_cfg.get(CONF_HKV_FACTOR, DEFAULT_HKV_FACTOR),
            # Mold protection
            "humidity_sensor": room_cfg.get(CONF_HUMIDITY_SENSOR, ""),
            "mold_protection_enabled": room_cfg.get(CONF_MOLD_PROTECTION_ENABLED, DEFAULT_MOLD_PROTECTION_ENABLED),
            "mold_humidity_threshold": room_cfg.get(CONF_MOLD_HUMIDITY_THRESHOLD, DEFAULT_MOLD_HUMIDITY_THRESHOLD),
            "mold": d.get("mold"),
            "humidity": d.get("humidity"),
            "felt_temperature": d.get("felt_temperature"),
            # v2.7.1 – Phase-A target and every adjustment on top of it (key + delta °C)
            "target_base": d.get("target_base"),
            "target_adjustments": d.get("target_adjustments") or [],
            "manual_trigger": d.get("manual_trigger"),
            # Presence
            "room_presence_entities": room_cfg.get("room_presence_entities", []),
            "room_presence_active": d.get("room_presence_active"),
            "manual_temp": d.get("manual_temp"),
            # PIR sensor presence
            "presence_sensor": room_cfg.get(CONF_PRESENCE_SENSOR, ""),
            "presence_sensor_on_delay": room_cfg.get(CONF_PRESENCE_SENSOR_ON_DELAY, DEFAULT_PRESENCE_SENSOR_ON_DELAY),
            "presence_sensor_off_delay": room_cfg.get(CONF_PRESENCE_SENSOR_OFF_DELAY, DEFAULT_PRESENCE_SENSOR_OFF_DELAY),
            "pir_presence": d.get("pir_presence"),
            # Window open temperature
            "window_open_temp": room_cfg.get(CONF_WINDOW_OPEN_TEMP, DEFAULT_WINDOW_OPEN_TEMP),
            "window_restore_mode": room_cfg.get(CONF_WINDOW_RESTORE_MODE, DEFAULT_WINDOW_RESTORE_MODE),
            # v2.8 – tilted windows + Nebenraum-Modus
            "window_state": d.get("window_state", "closed"),
            "window_tilt_mode": room_cfg.get(CONF_WINDOW_TILT_MODE, DEFAULT_WINDOW_TILT_MODE),
            "window_tilt_offset": room_cfg.get(CONF_WINDOW_TILT_OFFSET, DEFAULT_WINDOW_TILT_OFFSET),
            "window_tilt_open_after_minutes": room_cfg.get(CONF_WINDOW_TILT_OPEN_AFTER_MINUTES, DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES),
            "dewpoint_guard_enabled": room_cfg.get(CONF_DEWPOINT_GUARD_ENABLED, DEFAULT_DEWPOINT_GUARD_ENABLED),
            "window_glazing": room_cfg.get(CONF_WINDOW_GLAZING, DEFAULT_WINDOW_GLAZING),
            "dewpoint_guard_skip_sleep": room_cfg.get(CONF_DEWPOINT_GUARD_SKIP_SLEEP, DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP),
            "dewpoint_guard_ventilate_first": room_cfg.get(CONF_DEWPOINT_GUARD_VENTILATE_FIRST, DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST),
            "shower_detection_enabled": room_cfg.get(CONF_SHOWER_DETECTION_ENABLED, DEFAULT_SHOWER_DETECTION_ENABLED),
            "direct_valve_control": room_cfg.get(CONF_DIRECT_VALVE_CONTROL, DEFAULT_DIRECT_VALVE_CONTROL),
            "valve_limit": d.get("valve_limit"),
            # v3.0.0 – Fußbodenheizung (Beta)
            "heating_type": room_cfg.get(CONF_HEATING_TYPE, DEFAULT_HEATING_TYPE),
            "floor_actuators": list(room_cfg.get(CONF_FLOOR_ACTUATORS) or []),
            "floor_actuator_inverted": room_cfg.get(CONF_FLOOR_ACTUATOR_INVERTED, DEFAULT_FLOOR_ACTUATOR_INVERTED),
            "floor_temp_sensor": room_cfg.get(CONF_FLOOR_TEMP_SENSOR, ""),
            "floor_max_temp": room_cfg.get(CONF_FLOOR_MAX_TEMP, DEFAULT_FLOOR_MAX_TEMP),
            "floor_cycle_minutes": room_cfg.get(CONF_FLOOR_CYCLE_MINUTES, DEFAULT_FLOOR_CYCLE_MINUTES),
            "floor_on": d.get("floor_on"),
            "floor_open": d.get("floor_open"),
            "floor_duty": d.get("floor_duty"),
            "floor_feedforward": d.get("floor_feedforward"),
            "floor_temp": d.get("floor_temp"),
            "floor_temp_entity": d.get("floor_temp_entity"),
            "floor_protect_active": d.get("floor_protect_active", False),
            "schedule_suggestion": d.get("schedule_suggestion"),
            # v2.8 – science
            "surface_rh": d.get("surface_rh"),
            "mould_index": d.get("mould_index"),
            "mould_level": d.get("mould_level"),
            "thermal_model": d.get("thermal_model"),
            "heat_check": d.get("heat_check"),
            "model_warmup_minutes": d.get("model_warmup_minutes"),
            "setback_advice": d.get("setback_advice"),
            "min_flow_active": bool(d.get("min_flow_active")),
            "dewpoint_guard": d.get("dewpoint_guard"),
            # Room temperature threshold
            "room_temp_threshold": room_cfg.get(CONF_ROOM_TEMP_THRESHOLD, DEFAULT_ROOM_TEMP_THRESHOLD),
            "ignore_heating_period": room_cfg.get(CONF_ROOM_IGNORE_HEATING_PERIOD, DEFAULT_ROOM_IGNORE_HEATING_PERIOD),
            # Roadmap 2.1 – Passive Solar Heating/Shading via Rollosteuerung
            "cover_entities": room_cfg.get(CONF_COVER_ENTITIES, []),
            "window_orientation": room_cfg.get(CONF_WINDOW_ORIENTATION, ""),
            "solar_passive_heat": room_cfg.get(CONF_SOLAR_PASSIVE_HEAT, DEFAULT_SOLAR_PASSIVE_HEAT),
            "solar_passive_cool": room_cfg.get(CONF_SOLAR_PASSIVE_COOL, DEFAULT_SOLAR_PASSIVE_COOL),
            "solar_cover_active": d.get("solar_cover_active", False),
            "solar_cover_position": d.get("solar_cover_position"),
            "solar_cover_overridden": d.get("solar_cover_overridden", False),
            "solar_cover_reason": d.get("solar_cover_reason"),
            # Rollo-Backlog 2026-10-15
            "lux_sensor": room_cfg.get(CONF_LUX_SENSOR, ""),
            "solar_evening_privacy_enabled": room_cfg.get(CONF_SOLAR_EVENING_PRIVACY_ENABLED, DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED),
            "solar_glare_protection_enabled": room_cfg.get(CONF_SOLAR_GLARE_PROTECTION_ENABLED, DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED),
            # Dynamic temperature entities
            "comfort_temp_entity": room_cfg.get(CONF_COMFORT_TEMP_ENTITY, ""),
            "eco_temp_entity": room_cfg.get(CONF_ECO_TEMP_ENTITY, ""),
            # Comfort extend
            "comfort_extend_entity": room_cfg.get(CONF_COMFORT_EXTEND_ENTITY, ""),
            "comfort_extend_state": room_cfg.get(CONF_COMFORT_EXTEND_STATE, DEFAULT_COMFORT_EXTEND_STATE),
            "comfort_extend_entries": room_cfg.get(CONF_COMFORT_EXTEND_ENTRIES, []),
            "comfort_extend_active": d.get("comfort_extend_active", False),
            # Aggressive mode
            "aggressive_mode_enabled": room_cfg.get(CONF_AGGRESSIVE_MODE_ENABLED, DEFAULT_AGGRESSIVE_MODE_ENABLED),
            "aggressive_mode_range": room_cfg.get(CONF_AGGRESSIVE_MODE_RANGE, DEFAULT_AGGRESSIVE_MODE_RANGE),
            "aggressive_mode_offset": room_cfg.get(CONF_AGGRESSIVE_MODE_OFFSET, DEFAULT_AGGRESSIVE_MODE_OFFSET),
            # Boost config
            "boost_default_duration": room_cfg.get(CONF_BOOST_DEFAULT_DURATION, DEFAULT_BOOST_DEFAULT_DURATION),
            "boost_temp": room_cfg.get(CONF_BOOST_TEMP, DEFAULT_BOOST_TEMP),
            # Ventilation advice + CO2
            "co2_sensor": room_cfg.get(CONF_CO2_SENSOR, ""),
            "co2_threshold_good": room_cfg.get(CONF_CO2_THRESHOLD_GOOD, DEFAULT_CO2_THRESHOLD_GOOD),
            "co2_threshold_bad": room_cfg.get(CONF_CO2_THRESHOLD_BAD, DEFAULT_CO2_THRESHOLD_BAD),
            "co2_ppm": d.get("co2_ppm"),
            "co2_ventilation_eta_minutes": d.get("co2_ventilation_eta_minutes"),
            "co2_preheat_boost": d.get("co2_preheat_boost", False),
            "ventilation": d.get("ventilation"),
            # TRV sensor data integration (optional)
            "trv_temp_weight": room_cfg.get(CONF_TRV_TEMP_WEIGHT, DEFAULT_TRV_TEMP_WEIGHT),
            "trv_temp_offset": room_cfg.get(CONF_TRV_TEMP_OFFSET, DEFAULT_TRV_TEMP_OFFSET),
            "trv_min_send_interval": room_cfg.get(CONF_TRV_MIN_SEND_INTERVAL, DEFAULT_TRV_MIN_SEND_INTERVAL),
            "trv_calibrations": room_cfg.get(CONF_TRV_CALIBRATIONS, {}),
            "temp_calibration": room_cfg.get(CONF_TEMP_CALIBRATION, 0.0),
            "trv_raw_temp": d.get("trv_raw_temp"),
            "trv_humidity": d.get("trv_humidity"),
            "trv_avg_valve": d.get("trv_avg_valve"),
            "trv_any_heating": d.get("trv_any_heating", False),
            "trv_min_battery": d.get("trv_min_battery"),
            "trv_low_battery": d.get("trv_low_battery", False),
            "trv_stuck_valves": d.get("trv_stuck_valves", []),
            "trv_suggested_offset": d.get("trv_suggested_offset"),  # calibration assistant, see architecture.md
            # Warmup-stall watchdog: calling for heat but not actually warming up
            "warmup_stall_active": d.get("warmup_stall_active", False),
            "warmup_stall_minutes_elapsed": d.get("warmup_stall_minutes_elapsed"),
            "warmup_stall_expected_minutes": d.get("warmup_stall_expected_minutes"),
            # Demand heatmap (7 days × 24 hours EMA)
            "demand_heatmap": d.get("demand_heatmap", []),
            # Optimum Start & Thermal Mass learning data
            "avg_warmup_minutes": d.get("avg_warmup_minutes"),          # flat average, no outdoor sensor needed
            "learned_preheat_minutes": d.get("learned_preheat_minutes"),
            "avg_cooling_rate": d.get("avg_cooling_rate"),
            "thermal_bridge": d.get("thermal_bridge"),  # {"suspected": bool, "ratio": float|None}
            "warmup_curve": d.get("warmup_curve", []),
            # Optimum Stop (Abschaltzeit-Optimierung)
            "optimum_stop_active": d.get("optimum_stop_active", False),
            "optimum_stop_minutes": d.get("optimum_stop_minutes"),
            "optimum_stop_predicted": d.get("optimum_stop_predicted"),
            "sensor_failed": d.get("sensor_failed", False),
            "hydraulic_hint": d.get("hydraulic_hint"),
            "hydraulic_valve_avg": d.get("hydraulic_valve_avg"),
            "hydraulic_hours": d.get("hydraulic_hours", 0),
            # v3.0.0 – Vor-/Rücklauffühler am Heizkörper
            "radiator_flow_sensor": room_cfg.get(CONF_RADIATOR_FLOW_SENSOR, ""),
            "radiator_return_sensor": room_cfg.get(CONF_RADIATOR_RETURN_SENSOR, ""),
            "radiator_flow_temp": d.get("radiator_flow_temp"),
            "radiator_return_temp": d.get("radiator_return_temp"),
            "radiator_spread": d.get("radiator_spread"),
            "spread_info": d.get("spread_info"),
            "hydraulic_basis": d.get("hydraulic_basis"),
            # v3.0.0 – vorausschauendes Heizen vor teuren Stunden
            "price_preheat": d.get("price_preheat"),
            # v2.7 – Restwärme nutzen
            "afterheat_overshoot": d.get("afterheat_overshoot"),
            "afterheat_minutes": d.get("afterheat_minutes"),
            "afterheat_samples": d.get("afterheat_samples", 0),
            "afterheat_coasting": d.get("afterheat_coasting", False),
            # Fenster-Kaskade: Status + Quelle
            "window_cascade_active": d.get("window_cascade_active", False),
            "window_cascade_offset": d.get("window_cascade_offset"),
            "window_cascade_source": d.get("window_cascade_source"),
            "window_open_minutes": d.get("window_open_minutes"),
            # Fenster-Kaskade: Konfiguration (zum Vorbelegen im Panel)
            "window_cascade_rooms": room_cfg.get(CONF_WINDOW_CASCADE_ROOMS, []),
            "window_cascade_delay_minutes": room_cfg.get(CONF_WINDOW_CASCADE_DELAY_MINUTES, DEFAULT_WINDOW_CASCADE_DELAY_MINUTES),
            "window_cascade_offset_cfg": room_cfg.get(CONF_WINDOW_CASCADE_OFFSET, DEFAULT_WINDOW_CASCADE_OFFSET),
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is not None:
            self.coordinator.set_room_manual_temp(self._room_id, float(temp))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            self.coordinator.set_room_mode(self._room_id, ROOM_MODE_OFF)
        elif hvac_mode == HVACMode.HEAT:
            current = self.coordinator.get_room_mode(self._room_id)
            if current == ROOM_MODE_OFF:
                self.coordinator.set_room_mode(self._room_id, ROOM_MODE_AUTO)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode == "Boost":
            room_cfg = self.coordinator.get_room_config(self._room_id) or {}
            duration = int(room_cfg.get(CONF_BOOST_DEFAULT_DURATION, DEFAULT_BOOST_DEFAULT_DURATION))
            self.coordinator.set_room_boost(self._room_id, duration)
        else:
            # Cancel boost timer before switching to another preset so the countdown
            # stops immediately and the TRV returns to normal setpoint on the next cycle.
            if self.coordinator.get_boost_remaining_minutes(self._room_id) > 0:
                self.coordinator.cancel_room_boost(self._room_id)
            mode = PRESET_TO_MODE.get(preset_mode, ROOM_MODE_AUTO)
            self.coordinator.set_room_mode(self._room_id, mode)
