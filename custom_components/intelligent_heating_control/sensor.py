"""Sensor platform - demand, target temp, outdoor temp, total demand."""
from __future__ import annotations

import logging
from typing import Optional

from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature, PERCENTAGE, UnitOfPower
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MATCH_ALL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import heat_output
from . import push as push_mod
from .const import (
    CURVE_REFERENCE_OUTDOOR,
    CONF_MIN_FLOW_ROOM,
    CONF_OUTDOOR_RUNNING_MEAN_ENABLED,
    DEFAULT_OUTDOOR_RUNNING_MEAN_ENABLED,
    CONF_SETBACK_LIMIT_ENABLED,
    DEFAULT_SETBACK_LIMIT_ENABLED,
    CONF_SOLAR_GAIN_FORECAST_ENABLED,
    DEFAULT_SOLAR_GAIN_FORECAST_ENABLED,
    CONF_SOLAR_GAIN_OFFSET,
    DEFAULT_SOLAR_GAIN_OFFSET,
    CONF_SOLAR_GAIN_INCLUDE_PARTLY,
    DEFAULT_SOLAR_GAIN_INCLUDE_PARTLY,
    CONF_LOAD_SHED_POWER_ENTITY,
    CONF_LOAD_SHED_LIMIT_W,
    DEFAULT_LOAD_SHED_LIMIT_W,
    CONF_LOAD_SHED_OFFSET,
    DEFAULT_LOAD_SHED_OFFSET,
    CONF_PRICE_PREHEAT_ENABLED,
    DEFAULT_PRICE_PREHEAT_ENABLED,
    CONF_PRICE_PREHEAT_MAX_K,
    CONF_TARIFF_HIGH_WINDOWS,
    CONF_TARIFF_LOW_WINDOWS,
    DEFAULT_PRICE_PREHEAT_MAX_K,
    CONF_GRID_DIMMING_ENTITY,
    CONF_GRID_DIMMING_OFFSET,
    DEFAULT_GRID_DIMMING_OFFSET,
    CONF_FLOW_CONTROL_ENABLED,
    DEFAULT_FLOW_CONTROL_ENABLED,
    CONF_FLOW_CONTROL_ENTITY,
    CONF_FLOW_CONTROL_MODE,
    DEFAULT_FLOW_CONTROL_MODE,
    CONF_FLOW_CONTROL_MIN,
    DEFAULT_FLOW_CONTROL_MIN,
    CONF_FLOW_CONTROL_MAX,
    DEFAULT_FLOW_CONTROL_MAX,
    CONF_FLOW_CONTROL_TARGET,
    DEFAULT_FLOW_CONTROL_TARGET,
    CONF_FLOW_CONTROL_GATEWAY,
    CONF_WEEKLY_REPORT_ENABLED,
    DEFAULT_WEEKLY_REPORT_ENABLED,
    DOMAIN, CONF_ROOM_ID, CONF_ROOM_NAME,
    CONF_OUTDOOR_TEMP_SENSOR,
    CONF_AWAY_TEMP, CONF_VACATION_TEMP,
    CONF_SUMMER_MODE_ENABLED, CONF_SUMMER_THRESHOLD,
    CONF_FROST_PROTECTION_TEMP, CONF_OFF_USE_FROST_PROTECTION, CONF_NIGHT_SETBACK_ENABLED,
    CONF_NIGHT_SETBACK_OFFSET, CONF_PREHEAT_MINUTES,
    CONF_FELT_TEMP_ADJUSTMENT_ENABLED, DEFAULT_FELT_TEMP_ADJUSTMENT_ENABLED,
    CONF_FELT_TEMP_ADJUSTMENT_MAX, DEFAULT_FELT_TEMP_ADJUSTMENT_MAX,
    CONF_PRESENCE_ENTITIES,
    CONF_HEATING_PERIOD_ENTITY,
    CONF_HEATING_PERIOD_AUTO_ENABLED,
    DEFAULT_HEATING_PERIOD_AUTO_ENABLED,
    CONF_HEATING_PERIOD_AUTO_LOW_TEMP,
    DEFAULT_HEATING_PERIOD_AUTO_LOW_TEMP,
    CONF_HEATING_PERIOD_AUTO_HIGH_TEMP,
    DEFAULT_HEATING_PERIOD_AUTO_HIGH_TEMP,
    CONF_HEATING_PERIOD_AUTO_DAYS,
    DEFAULT_HEATING_PERIOD_AUTO_DAYS,
    CONF_HEATING_PERIOD_NOTIFY_ENABLED,
    CONF_UPGRADE_NOTICE,
    DEFAULT_HEATING_PERIOD_NOTIFY_ENABLED,
    CONF_WARMUP_STALL_NOTIFY_ENABLED,
    DEFAULT_WARMUP_STALL_NOTIFY_ENABLED,
    CONF_DEGREE_DAY_BASE_TEMP,
    DEFAULT_DEGREE_DAY_BASE_TEMP,
    CONF_DEGREE_DAY_THRESHOLD_TEMP,
    DEFAULT_DEGREE_DAY_THRESHOLD_TEMP,
    CONF_WINDOW_AUTO_DETECT_ENABLED,
    DEFAULT_WINDOW_AUTO_DETECT_ENABLED,
    CONF_AFTERHEAT_ENABLED,
    DEFAULT_AFTERHEAT_ENABLED,
    CONF_MONTHLY_REPORT_ENABLED,
    DEFAULT_MONTHLY_REPORT_ENABLED,
    CONF_PRESENCE_AUTO_PERSONS,
    DEFAULT_PRESENCE_AUTO_PERSONS,
    CONF_WINDOW_REMINDER_MINUTES,
    DEFAULT_WINDOW_REMINDER_MINUTES,
    CONF_PUSH_TARGETS,
    CONF_PUSH_KINDS,
    CONF_PUSH_QUIET_START,
    DEFAULT_PUSH_QUIET_START,
    CONF_PUSH_QUIET_END,
    DEFAULT_PUSH_QUIET_END,
    CONF_PUSH_ONLY_HOME,
    DEFAULT_PUSH_ONLY_HOME,
    CONF_SAVING_OFFSET,
    DEFAULT_SAVING_OFFSET,
    CONF_WINDOW_AUTO_DETECT_DROP,
    DEFAULT_WINDOW_AUTO_DETECT_DROP,
    CONF_WINDOW_AUTO_DETECT_MINUTES,
    DEFAULT_WINDOW_AUTO_DETECT_MINUTES,
    CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES,
    DEFAULT_WINDOW_AUTO_DETECT_HOLD_MINUTES,
    CONF_PRESENCE_AWAY_DELAY_MINUTES, DEFAULT_PRESENCE_AWAY_DELAY_MINUTES,
    CONF_PRESENCE_ARRIVE_DELAY_MINUTES, DEFAULT_PRESENCE_ARRIVE_DELAY_MINUTES,
    CONF_SOLAR_ENTITY, CONF_SOLAR_SURPLUS_THRESHOLD, CONF_SOLAR_BOOST_TEMP,
    CONF_SOLAR_MIN_ELEVATION, DEFAULT_SOLAR_MIN_ELEVATION,
    CONF_SOLAR_SHADE_POSITION, DEFAULT_SOLAR_SHADE_POSITION,
    CONF_SOLAR_HEAT_MIN_OUTDOOR, DEFAULT_SOLAR_HEAT_MIN_OUTDOOR,
    CONF_SOLAR_NIGHT_INSULATION_ENABLED, DEFAULT_SOLAR_NIGHT_INSULATION_ENABLED,
    CONF_SOLAR_MORNING_MODE, DEFAULT_SOLAR_MORNING_MODE,
    CONF_SOLAR_MORNING_LATEST_TIME, DEFAULT_SOLAR_MORNING_LATEST_TIME,
    CONF_SOLAR_WEATHER_PROTECTION_ENABLED, DEFAULT_SOLAR_WEATHER_PROTECTION_ENABLED,
    CONF_SOLAR_WIND_SPEED_THRESHOLD, DEFAULT_SOLAR_WIND_SPEED_THRESHOLD,
    CONF_SOLAR_WIND_WARN_THRESHOLD, DEFAULT_SOLAR_WIND_WARN_THRESHOLD,
    CONF_SOLAR_WEATHER_RESUME_MINUTES, DEFAULT_SOLAR_WEATHER_RESUME_MINUTES,
    CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES, DEFAULT_MANUAL_OVERRIDE_TIMEOUT_MINUTES,
    CONF_SOLAR_COVER_OVERRIDE_REARM_MINUTES, DEFAULT_SOLAR_COVER_OVERRIDE_REARM_MINUTES,
    CONF_SOLAR_EVENING_PRIVACY_MODE, DEFAULT_SOLAR_EVENING_PRIVACY_MODE,
    CONF_SOLAR_EVENING_PRIVACY_TIME, DEFAULT_SOLAR_EVENING_PRIVACY_TIME,
    CONF_SOLAR_EVENING_PRIVACY_POSITION, DEFAULT_SOLAR_EVENING_PRIVACY_POSITION,
    CONF_LUX_ON_THRESHOLD, DEFAULT_LUX_ON_THRESHOLD,
    CONF_LUX_OFF_THRESHOLD, DEFAULT_LUX_OFF_THRESHOLD,
    CONF_SOLAR_GLARE_MAX_ELEVATION, DEFAULT_SOLAR_GLARE_MAX_ELEVATION,
    CONF_SOLAR_GLARE_POSITION, DEFAULT_SOLAR_GLARE_POSITION,
    CONF_LOAD_MANAGEMENT_ENABLED, DEFAULT_LOAD_MANAGEMENT_ENABLED,
    CONF_BATTERY_SOC_ENTITY,
    CONF_BATTERY_SOC_LOW_THRESHOLD, DEFAULT_BATTERY_SOC_LOW_THRESHOLD,
    CONF_BATTERY_SOC_FULL_THRESHOLD, DEFAULT_BATTERY_SOC_FULL_THRESHOLD,
    CONF_ENERGY_PRICE_ENTITY, CONF_ENERGY_PRICE_THRESHOLD, CONF_ENERGY_PRICE_ECO_OFFSET,
    CONF_VACATION_START, CONF_VACATION_END,
    CONF_VACATION_CALENDAR,
    CONF_VACATION_CALENDAR_KEYWORD, DEFAULT_VACATION_CALENDAR_KEYWORD,
    CONF_PRICE_FORECAST_ATTRIBUTE, DEFAULT_PRICE_FORECAST_ATTRIBUTE,
    CONF_STATIC_ENERGY_PRICE,
    # v1.3 Predictive pre-heat
    CONF_ADAPTIVE_PREHEAT_ENABLED, DEFAULT_ADAPTIVE_PREHEAT_ENABLED,
    # v1.4 ETA pre-heat
    CONF_ETA_PREHEAT_ENABLED, DEFAULT_ETA_PREHEAT_ENABLED,
    CONF_ETA_PREHEAT_THRESHOLD_MINUTES, DEFAULT_ETA_PREHEAT_THRESHOLD_MINUTES,
    # Roadmap 2.0
    CONF_GUEST_DURATION_HOURS, DEFAULT_GUEST_DURATION_HOURS,
    CONF_VACATION_RETURN_PREHEAT_DAYS, DEFAULT_VACATION_RETURN_PREHEAT_DAYS,
    CONF_WEATHER_ENTITY, CONF_WEATHER_COLD_THRESHOLD, DEFAULT_WEATHER_COLD_THRESHOLD,
    CONF_WEATHER_COLD_BOOST, DEFAULT_WEATHER_COLD_BOOST,
    CONF_SUN_ENTITY,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_VENTILATION_ADVICE_ENABLED, DEFAULT_VENTILATION_ADVICE_ENABLED,
    DEFAULT_AWAY_TEMP, DEFAULT_VACATION_TEMP,
    DEFAULT_SUMMER_THRESHOLD, DEFAULT_FROST_PROTECTION_TEMP, DEFAULT_OFF_USE_FROST_PROTECTION,
    DEFAULT_NIGHT_SETBACK_OFFSET, DEFAULT_PREHEAT_MINUTES,
    DEFAULT_SOLAR_SURPLUS_THRESHOLD, DEFAULT_SOLAR_BOOST_TEMP,
    DEFAULT_ENERGY_PRICE_THRESHOLD, DEFAULT_ENERGY_PRICE_ECO_OFFSET,
    CONF_STARTUP_GRACE_SECONDS, DEFAULT_STARTUP_GRACE_SECONDS,
    CONF_STUCK_VALVE_TIMEOUT, DEFAULT_STUCK_VALVE_TIMEOUT,
    CONF_LIMESCALE_PROTECTION_ENABLED, DEFAULT_LIMESCALE_PROTECTION_ENABLED,
    CONF_LIMESCALE_INTERVAL_DAYS, DEFAULT_LIMESCALE_INTERVAL_DAYS,
    CONF_LIMESCALE_TIME, DEFAULT_LIMESCALE_TIME,
    CONF_LIMESCALE_DURATION_MINUTES, DEFAULT_LIMESCALE_DURATION_MINUTES,
    CONF_OUTDOOR_TEMP_SMOOTHING_MINUTES, DEFAULT_OUTDOOR_TEMP_SMOOTHING_MINUTES,
    CONF_SUMMER_MODE_ENTITY,
    CONF_SUMMER_MODE_HYSTERESIS_ENABLED,
    DEFAULT_SUMMER_MODE_HYSTERESIS_ENABLED,
    CONF_SUMMER_MODE_HYSTERESIS_BAND,
    DEFAULT_SUMMER_MODE_HYSTERESIS_BAND,
    CONF_SUMMER_MODE_HYSTERESIS_DAYS,
    DEFAULT_SUMMER_MODE_HYSTERESIS_DAYS,
    CONF_FORECAST_COLDNIGHT_ENABLED, DEFAULT_FORECAST_COLDNIGHT_ENABLED,
    CONF_FORECAST_COLDNIGHT_TEMP, DEFAULT_FORECAST_COLDNIGHT_TEMP,
    CONF_FORECAST_ADVANCE_HOURS, DEFAULT_FORECAST_ADVANCE_HOURS,
    CONF_FORECAST_LOOKAHEAD_DAYS, DEFAULT_FORECAST_LOOKAHEAD_DAYS,
    CONF_OPTIMUM_START_ENABLED, DEFAULT_OPTIMUM_START_ENABLED,
    # v1.8 – Holiday calendar
    CONF_HOLIDAY_CALENDAR,
    CONF_HOLIDAY_SCHEDULE_MODE,
    DEFAULT_HOLIDAY_SCHEDULE_MODE,
    # v1.8 – Peak Shaving
    CONF_BOILER_SWITCH_ENTITY,
    CONF_BOILER_MIN_ON_SECONDS, DEFAULT_BOILER_MIN_ON_SECONDS,
    CONF_BOILER_MIN_OFF_SECONDS, DEFAULT_BOILER_MIN_OFF_SECONDS,
    CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX, DEFAULT_MOLD_BOOST_EXCEEDS_PRESET_MAX,
    CONF_PEAK_SHAVING_ENABLED,
    DEFAULT_PEAK_SHAVING_ENABLED,
    CONF_PEAK_SHAVING_DELAY_MINUTES,
    DEFAULT_PEAK_SHAVING_DELAY_MINUTES,
)
from .coordinator import IHCCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IHCCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list = [
        IHCTotalDemandSensor(coordinator, entry),
        IHCOutdoorTempSensor(coordinator, entry),
        IHCCurveTargetSensor(coordinator, entry),
        IHCHeatingRuntimeSensor(coordinator, entry),
        IHCEnergyTodaySensor(coordinator, entry),
        IHCEnergyYesterdaySensor(coordinator, entry),
        IHCDegreeDaysSensor(coordinator, entry),
        IHCHeatingRuntimeYesterdaySensor(coordinator, entry),
    ]
    for room in coordinator.get_rooms():
        entities.append(IHCRoomDemandSensor(coordinator, entry, room))
        entities.append(IHCRoomTargetTempSensor(coordinator, entry, room))
        entities.append(IHCRoomRuntimeSensor(coordinator, entry, room))
        entities.append(IHCRoomEnergySensor(coordinator, entry, room))
        entities.append(IHCRoomPowerSensor(coordinator, entry, room))
        if room.get("humidity_sensor"):
            entities.append(IHCRoomHumiditySensor(coordinator, entry, room))
        entities.append(IHCRoomFeltTempSensor(coordinator, entry, room))
        entities.append(IHCRoomDecisionSensor(coordinator, entry, room))
    async_add_entities(entities, update_before_add=True)


class _IHCBase(CoordinatorEntity):
    # Recorder: only the state (plus unit/device class/friendly name). The attributes are a
    # live mirror for the panel, which never reads them from history - recording them wrote
    # several KB per minute into the database (v3.0).
    _unrecorded_attributes = frozenset({MATCH_ALL})

    # Some HA versions combine the device name into the friendly_name (and the
    # auto-generated entity_id) unless has_entity_name is explicitly pinned.
    # The frontend relies on the short "sensor.ihc_*" entity_ids, so keep this
    # False for every IHC entity (see also binary_sensor.py, which already had
    # this set).
    _attr_has_entity_name = False

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry

    @property
    def device_info(self):
        """Hub/central device – used by all global (non-room) entities."""
        return {
            "identifiers": {(DOMAIN, self._entry.entry_id)},
            "name": "Intelligent Heating Control",
            "manufacturer": "IHC",
            "model": "v1.0",
        }

    def _room_device_info(self, room_id: str, room_name: str) -> dict:
        """Per-room device, linked to the hub via via_device."""
        return {
            "identifiers": {(DOMAIN, f"{self._entry.entry_id}_{room_id}")},
            "name": f"IHC {room_name}",
            "manufacturer": "IHC",
            "model": "Zimmer",
            "via_device": (DOMAIN, self._entry.entry_id),
        }


# ------------------------------------------------------------------
# Global sensors
# ------------------------------------------------------------------

class IHCTotalDemandSensor(_IHCBase, SensorEntity):
    """Total / aggregated heating demand across all rooms."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:thermometer-lines"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_total_demand"
        self._attr_name = "IHC Gesamtanforderung"

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            return self.coordinator.data.get("total_demand")
        return None

    @property
    def extra_state_attributes(self) -> dict:
        d = self.coordinator.data or {}
        return {
            "rooms_demanding":        d.get("rooms_demanding", 0),
            "heating_active":         d.get("heating_active", False),
            "summer_mode":            d.get("summer_mode", False),
            "summer_mode_auto_active": d.get("summer_mode_auto_active", False),
            "summer_mode_rolling_avg": d.get("summer_mode_rolling_avg"),
            "forecast_coldnight_active": d.get("forecast_coldnight_active", False),
            "forecast_coldnight_min_temp": d.get("forecast_coldnight_min_temp"),
            "forecast_coldnight_days_ahead": d.get("forecast_coldnight_days_ahead"),
            "startup_grace_active":   d.get("startup_grace_active", False),
            "heating_period_active":  d.get("heating_period_active", True),
            "heating_period_auto_active": d.get("heating_period_auto_active", True),
            "heating_period_rolling_avg": d.get("heating_period_rolling_avg"),
            "night_setback_active":   d.get("night_setback_active", False),
            "presence_away_active":   d.get("presence_away_active", False),
            "presence_away_pending":  d.get("presence_away_pending", False),
            "presence_away_pending_minutes_remaining": d.get("presence_away_pending_minutes_remaining"),
            "vacation_auto_active":        d.get("vacation_auto_active", False),
            "vacation_range":              d.get("vacation_range", {}),
            "efficiency_score":            d.get("efficiency_score"),
            "system_mode":                 d.get("system_mode", "auto"),
            "heating_runtime_today":       d.get("heating_runtime_today", 0.0),
            "heating_runtime_yesterday":   d.get("heating_runtime_yesterday", 0.0),
            "return_preheat_active":       d.get("return_preheat_active", False),
            "guest_mode_active":           d.get("guest_mode_active", False),
            "guest_remaining_minutes":     d.get("guest_remaining_minutes"),
            "weather_forecast":            d.get("weather_forecast"),
            "outdoor_humidity":            d.get("outdoor_humidity"),
            "outdoor_temp_source":         d.get("outdoor_temp_source"),
            "weather_entity_effective":    d.get("weather_entity_effective"),
            # v1.8 – Holiday calendar + Peak Shaving
            "holiday_active":              d.get("holiday_active", False),
            "someone_home":                d.get("someone_home", True),
            "holiday_schedule_mode":       d.get("holiday_schedule_mode", "weekend"),
            "peak_shaving_active":         d.get("peak_shaving_active", False),
            # v1.7 – Heizgruppen (read by frontend panel)
            "groups":                      d.get("groups", []),
            # Global config settings (read by frontend panel for pre-populating forms)
            **self._get_global_config_attrs(),
        }


    def _get_global_config_attrs(self) -> dict:
        cfg = self.coordinator.get_config()
        return {
            # System hardware (needed by Settings tab to pre-fill inputs)
            "outdoor_temp_sensor":         cfg.get(CONF_OUTDOOR_TEMP_SENSOR, ""),
            # Temperature presets
            "away_temp":                   cfg.get(CONF_AWAY_TEMP, DEFAULT_AWAY_TEMP),
            "vacation_temp":               cfg.get(CONF_VACATION_TEMP, DEFAULT_VACATION_TEMP),
            "summer_mode_enabled":         cfg.get(CONF_SUMMER_MODE_ENABLED, False),
            "summer_threshold":            cfg.get(CONF_SUMMER_THRESHOLD, DEFAULT_SUMMER_THRESHOLD),
            "summer_mode_entity":          cfg.get(CONF_SUMMER_MODE_ENTITY, ""),
            "summer_mode_hysteresis_enabled": cfg.get(CONF_SUMMER_MODE_HYSTERESIS_ENABLED, DEFAULT_SUMMER_MODE_HYSTERESIS_ENABLED),
            "summer_mode_hysteresis_band":    cfg.get(CONF_SUMMER_MODE_HYSTERESIS_BAND, DEFAULT_SUMMER_MODE_HYSTERESIS_BAND),
            "summer_mode_hysteresis_days":    cfg.get(CONF_SUMMER_MODE_HYSTERESIS_DAYS, DEFAULT_SUMMER_MODE_HYSTERESIS_DAYS),
            "forecast_coldnight_enabled":  cfg.get(CONF_FORECAST_COLDNIGHT_ENABLED, DEFAULT_FORECAST_COLDNIGHT_ENABLED),
            "forecast_coldnight_temp":     cfg.get(CONF_FORECAST_COLDNIGHT_TEMP, DEFAULT_FORECAST_COLDNIGHT_TEMP),
            "forecast_advance_hours":      cfg.get(CONF_FORECAST_ADVANCE_HOURS, DEFAULT_FORECAST_ADVANCE_HOURS),
            "forecast_lookahead_days":     cfg.get(CONF_FORECAST_LOOKAHEAD_DAYS, DEFAULT_FORECAST_LOOKAHEAD_DAYS),
            "frost_protection_temp":       cfg.get(CONF_FROST_PROTECTION_TEMP, DEFAULT_FROST_PROTECTION_TEMP),
            "off_use_frost_protection":    cfg.get(CONF_OFF_USE_FROST_PROTECTION, DEFAULT_OFF_USE_FROST_PROTECTION),
            "night_setback_enabled":       cfg.get(CONF_NIGHT_SETBACK_ENABLED, False),
            "night_setback_offset":        cfg.get(CONF_NIGHT_SETBACK_OFFSET, DEFAULT_NIGHT_SETBACK_OFFSET),
            "felt_temp_adjustment_enabled": cfg.get(CONF_FELT_TEMP_ADJUSTMENT_ENABLED, DEFAULT_FELT_TEMP_ADJUSTMENT_ENABLED),
            "felt_temp_adjustment_max":     cfg.get(CONF_FELT_TEMP_ADJUSTMENT_MAX, DEFAULT_FELT_TEMP_ADJUSTMENT_MAX),
            "preheat_minutes":             cfg.get(CONF_PREHEAT_MINUTES, DEFAULT_PREHEAT_MINUTES),
            "presence_entities":           cfg.get(CONF_PRESENCE_ENTITIES, []),
            "solar_entity":                cfg.get(CONF_SOLAR_ENTITY, ""),
            "solar_surplus_threshold":     cfg.get(CONF_SOLAR_SURPLUS_THRESHOLD, DEFAULT_SOLAR_SURPLUS_THRESHOLD),
            "solar_boost_temp":            cfg.get(CONF_SOLAR_BOOST_TEMP, DEFAULT_SOLAR_BOOST_TEMP),
            "solar_min_elevation":         cfg.get(CONF_SOLAR_MIN_ELEVATION, DEFAULT_SOLAR_MIN_ELEVATION),
            "solar_shade_position":        cfg.get(CONF_SOLAR_SHADE_POSITION, DEFAULT_SOLAR_SHADE_POSITION),
            "solar_heat_min_outdoor":      cfg.get(CONF_SOLAR_HEAT_MIN_OUTDOOR, DEFAULT_SOLAR_HEAT_MIN_OUTDOOR),
            "solar_night_insulation_enabled": cfg.get(CONF_SOLAR_NIGHT_INSULATION_ENABLED, DEFAULT_SOLAR_NIGHT_INSULATION_ENABLED),
            "solar_morning_mode":          cfg.get(CONF_SOLAR_MORNING_MODE, DEFAULT_SOLAR_MORNING_MODE),
            "solar_morning_latest_time":   cfg.get(CONF_SOLAR_MORNING_LATEST_TIME, DEFAULT_SOLAR_MORNING_LATEST_TIME),
            "solar_weather_protection_enabled": cfg.get(CONF_SOLAR_WEATHER_PROTECTION_ENABLED, DEFAULT_SOLAR_WEATHER_PROTECTION_ENABLED),
            "solar_wind_speed_threshold":  cfg.get(CONF_SOLAR_WIND_SPEED_THRESHOLD, DEFAULT_SOLAR_WIND_SPEED_THRESHOLD),
            "solar_wind_warn_threshold":   cfg.get(CONF_SOLAR_WIND_WARN_THRESHOLD, DEFAULT_SOLAR_WIND_WARN_THRESHOLD),
            "solar_weather_resume_minutes": cfg.get(CONF_SOLAR_WEATHER_RESUME_MINUTES, DEFAULT_SOLAR_WEATHER_RESUME_MINUTES),
            "manual_override_timeout_minutes": cfg.get(CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES, DEFAULT_MANUAL_OVERRIDE_TIMEOUT_MINUTES),
            # Rollo-Backlog 2026-10-15
            "solar_cover_override_rearm_minutes": cfg.get(CONF_SOLAR_COVER_OVERRIDE_REARM_MINUTES, DEFAULT_SOLAR_COVER_OVERRIDE_REARM_MINUTES),
            "solar_evening_privacy_mode":     cfg.get(CONF_SOLAR_EVENING_PRIVACY_MODE, DEFAULT_SOLAR_EVENING_PRIVACY_MODE),
            "solar_evening_privacy_time":     cfg.get(CONF_SOLAR_EVENING_PRIVACY_TIME, DEFAULT_SOLAR_EVENING_PRIVACY_TIME),
            "solar_evening_privacy_position": cfg.get(CONF_SOLAR_EVENING_PRIVACY_POSITION, DEFAULT_SOLAR_EVENING_PRIVACY_POSITION),
            "lux_on_threshold":  cfg.get(CONF_LUX_ON_THRESHOLD, DEFAULT_LUX_ON_THRESHOLD),
            "lux_off_threshold": cfg.get(CONF_LUX_OFF_THRESHOLD, DEFAULT_LUX_OFF_THRESHOLD),
            "solar_glare_max_elevation": cfg.get(CONF_SOLAR_GLARE_MAX_ELEVATION, DEFAULT_SOLAR_GLARE_MAX_ELEVATION),
            "solar_glare_position":      cfg.get(CONF_SOLAR_GLARE_POSITION, DEFAULT_SOLAR_GLARE_POSITION),
            "energy_price_entity":         cfg.get(CONF_ENERGY_PRICE_ENTITY, ""),
            "energy_price_threshold":      cfg.get(CONF_ENERGY_PRICE_THRESHOLD, DEFAULT_ENERGY_PRICE_THRESHOLD),
            "energy_price_eco_offset":     cfg.get(CONF_ENERGY_PRICE_ECO_OFFSET, DEFAULT_ENERGY_PRICE_ECO_OFFSET),
            # Backlog 2026-10-15 – Echtes Lastmanagement
            "load_management_enabled":     cfg.get(CONF_LOAD_MANAGEMENT_ENABLED, DEFAULT_LOAD_MANAGEMENT_ENABLED),
            "battery_soc_entity":          cfg.get(CONF_BATTERY_SOC_ENTITY, ""),
            "battery_soc_low_threshold":   cfg.get(CONF_BATTERY_SOC_LOW_THRESHOLD, DEFAULT_BATTERY_SOC_LOW_THRESHOLD),
            "battery_soc_full_threshold":  cfg.get(CONF_BATTERY_SOC_FULL_THRESHOLD, DEFAULT_BATTERY_SOC_FULL_THRESHOLD),
            "vacation_start":              cfg.get(CONF_VACATION_START, ""),
            "vacation_end":               cfg.get(CONF_VACATION_END, ""),
            # Roadmap 2.0
            "guest_duration_hours":        cfg.get(CONF_GUEST_DURATION_HOURS, DEFAULT_GUEST_DURATION_HOURS),
            "vacation_return_preheat_days": cfg.get(CONF_VACATION_RETURN_PREHEAT_DAYS, DEFAULT_VACATION_RETURN_PREHEAT_DAYS),
            "weather_entity":              cfg.get(CONF_WEATHER_ENTITY, ""),
            "weather_cold_threshold":      cfg.get(CONF_WEATHER_COLD_THRESHOLD, DEFAULT_WEATHER_COLD_THRESHOLD),
            "weather_cold_boost":          cfg.get(CONF_WEATHER_COLD_BOOST, DEFAULT_WEATHER_COLD_BOOST),
            "sun_entity":                  cfg.get(CONF_SUN_ENTITY, "sun.sun"),
            # Ventilation advice
            "outdoor_humidity_sensor":     cfg.get(CONF_OUTDOOR_HUMIDITY_SENSOR, ""),
            "ventilation_advice_enabled":  cfg.get(CONF_VENTILATION_ADVICE_ENABLED, DEFAULT_VENTILATION_ADVICE_ENABLED),
            # Intelligent control (predictive pre-heat)
            "adaptive_preheat_enabled":    cfg.get(CONF_ADAPTIVE_PREHEAT_ENABLED, DEFAULT_ADAPTIVE_PREHEAT_ENABLED),
            "eta_preheat_enabled":              cfg.get(CONF_ETA_PREHEAT_ENABLED, DEFAULT_ETA_PREHEAT_ENABLED),
            "eta_preheat_threshold_minutes":   cfg.get(CONF_ETA_PREHEAT_THRESHOLD_MINUTES, DEFAULT_ETA_PREHEAT_THRESHOLD_MINUTES),
            "vacation_calendar":           cfg.get(CONF_VACATION_CALENDAR, ""),
            "vacation_calendar_keyword":   cfg.get(CONF_VACATION_CALENDAR_KEYWORD, DEFAULT_VACATION_CALENDAR_KEYWORD),
            "price_forecast_attribute":    cfg.get(CONF_PRICE_FORECAST_ATTRIBUTE, DEFAULT_PRICE_FORECAST_ATTRIBUTE),
            "static_energy_price":         cfg.get(CONF_STATIC_ENERGY_PRICE),
            # Startup grace for Zigbee/Z-Wave sensors
            "startup_grace_seconds":       cfg.get(CONF_STARTUP_GRACE_SECONDS, DEFAULT_STARTUP_GRACE_SECONDS),
            # Stuck-valve detection
            "stuck_valve_timeout":         cfg.get(CONF_STUCK_VALVE_TIMEOUT, DEFAULT_STUCK_VALVE_TIMEOUT),
            # Kalkschutz (limescale protection)
            "limescale_protection_enabled": cfg.get(CONF_LIMESCALE_PROTECTION_ENABLED, DEFAULT_LIMESCALE_PROTECTION_ENABLED),
            "limescale_interval_days":     cfg.get(CONF_LIMESCALE_INTERVAL_DAYS, DEFAULT_LIMESCALE_INTERVAL_DAYS),
            "limescale_time":              cfg.get(CONF_LIMESCALE_TIME, DEFAULT_LIMESCALE_TIME),
            "limescale_duration_minutes":  cfg.get(CONF_LIMESCALE_DURATION_MINUTES, DEFAULT_LIMESCALE_DURATION_MINUTES),
            # Outdoor temperature smoothing
            "outdoor_temp_smoothing_minutes": cfg.get(CONF_OUTDOOR_TEMP_SMOOTHING_MINUTES, DEFAULT_OUTDOOR_TEMP_SMOOTHING_MINUTES),
            # Presence delay timers
            "presence_away_delay_minutes":     cfg.get(CONF_PRESENCE_AWAY_DELAY_MINUTES, DEFAULT_PRESENCE_AWAY_DELAY_MINUTES),
            "presence_arrive_delay_minutes":   cfg.get(CONF_PRESENCE_ARRIVE_DELAY_MINUTES, DEFAULT_PRESENCE_ARRIVE_DELAY_MINUTES),
            # Heating period entity (Heizperiode) + automatic detection settings
            "heating_period_entity":           cfg.get(CONF_HEATING_PERIOD_ENTITY, ""),
            "heating_period_auto_enabled":     cfg.get(CONF_HEATING_PERIOD_AUTO_ENABLED, DEFAULT_HEATING_PERIOD_AUTO_ENABLED),
            "heating_period_auto_low_temp":    cfg.get(CONF_HEATING_PERIOD_AUTO_LOW_TEMP, DEFAULT_HEATING_PERIOD_AUTO_LOW_TEMP),
            "heating_period_auto_high_temp":   cfg.get(CONF_HEATING_PERIOD_AUTO_HIGH_TEMP, DEFAULT_HEATING_PERIOD_AUTO_HIGH_TEMP),
            "heating_period_auto_days":        cfg.get(CONF_HEATING_PERIOD_AUTO_DAYS, DEFAULT_HEATING_PERIOD_AUTO_DAYS),
            "heating_period_notify_enabled":   cfg.get(CONF_HEATING_PERIOD_NOTIFY_ENABLED, DEFAULT_HEATING_PERIOD_NOTIFY_ENABLED),
            "warmup_stall_notify_enabled":     cfg.get(CONF_WARMUP_STALL_NOTIFY_ENABLED, DEFAULT_WARMUP_STALL_NOTIFY_ENABLED),
            # v3.0.0 – update assistant: opens by itself while pending, from the settings after
            "upgrade_notice_version":          (cfg.get(CONF_UPGRADE_NOTICE) or {}).get("version", "")
                                               if isinstance(cfg.get(CONF_UPGRADE_NOTICE), dict) else "",
            "upgrade_notice_pending":          isinstance(cfg.get(CONF_UPGRADE_NOTICE), dict)
                                               and not cfg[CONF_UPGRADE_NOTICE].get("dismissed", False),
            # were read by the settings tab but never exposed -> fields showed defaults and
            # saving the temperature card overwrote the user's values with them
            "degree_day_base_temp":            cfg.get(CONF_DEGREE_DAY_BASE_TEMP, DEFAULT_DEGREE_DAY_BASE_TEMP),
            "degree_day_threshold_temp":       cfg.get(CONF_DEGREE_DAY_THRESHOLD_TEMP, DEFAULT_DEGREE_DAY_THRESHOLD_TEMP),
            "window_auto_detect_enabled":      cfg.get(CONF_WINDOW_AUTO_DETECT_ENABLED, DEFAULT_WINDOW_AUTO_DETECT_ENABLED),
            "afterheat_enabled":               cfg.get(CONF_AFTERHEAT_ENABLED, DEFAULT_AFTERHEAT_ENABLED),
            "monthly_report_enabled":          cfg.get(CONF_MONTHLY_REPORT_ENABLED, DEFAULT_MONTHLY_REPORT_ENABLED),
            "weekly_report_enabled":           cfg.get(CONF_WEEKLY_REPORT_ENABLED, DEFAULT_WEEKLY_REPORT_ENABLED),
            "solar_gain_forecast_enabled":     cfg.get(CONF_SOLAR_GAIN_FORECAST_ENABLED, DEFAULT_SOLAR_GAIN_FORECAST_ENABLED),
            "solar_gain_offset":               cfg.get(CONF_SOLAR_GAIN_OFFSET, DEFAULT_SOLAR_GAIN_OFFSET),
            "solar_gain_include_partly":       cfg.get(CONF_SOLAR_GAIN_INCLUDE_PARTLY, DEFAULT_SOLAR_GAIN_INCLUDE_PARTLY),
            "load_shed_power_entity":          cfg.get(CONF_LOAD_SHED_POWER_ENTITY, ""),
            "load_shed_limit_w":               cfg.get(CONF_LOAD_SHED_LIMIT_W, DEFAULT_LOAD_SHED_LIMIT_W),
            "load_shed_offset":                cfg.get(CONF_LOAD_SHED_OFFSET, DEFAULT_LOAD_SHED_OFFSET),
            "price_preheat_enabled":           cfg.get(CONF_PRICE_PREHEAT_ENABLED, DEFAULT_PRICE_PREHEAT_ENABLED),
            "price_preheat_max_k":             cfg.get(CONF_PRICE_PREHEAT_MAX_K, DEFAULT_PRICE_PREHEAT_MAX_K),
            "tariff_high_windows":             cfg.get(CONF_TARIFF_HIGH_WINDOWS, ""),
            "tariff_low_windows":              cfg.get(CONF_TARIFF_LOW_WINDOWS, ""),
            "grid_dimming_entity":             cfg.get(CONF_GRID_DIMMING_ENTITY, ""),
            "grid_dimming_offset":             cfg.get(CONF_GRID_DIMMING_OFFSET, DEFAULT_GRID_DIMMING_OFFSET),
            "flow_control_enabled":            cfg.get(CONF_FLOW_CONTROL_ENABLED, DEFAULT_FLOW_CONTROL_ENABLED),
            "flow_control_entity":             cfg.get(CONF_FLOW_CONTROL_ENTITY, ""),
            "flow_control_mode":               cfg.get(CONF_FLOW_CONTROL_MODE, DEFAULT_FLOW_CONTROL_MODE),
            "flow_control_min":                cfg.get(CONF_FLOW_CONTROL_MIN, DEFAULT_FLOW_CONTROL_MIN),
            "flow_control_max":                cfg.get(CONF_FLOW_CONTROL_MAX, DEFAULT_FLOW_CONTROL_MAX),
            "flow_control_target":             cfg.get(CONF_FLOW_CONTROL_TARGET, DEFAULT_FLOW_CONTROL_TARGET),
            "flow_control_gateway":            cfg.get(CONF_FLOW_CONTROL_GATEWAY, ""),
            "flow_control_gateways":           [{"id": g["id"], "name": g["name"]}
                                                for g in self.coordinator.opentherm_gateways()],
            "outdoor_running_mean_enabled":    cfg.get(CONF_OUTDOOR_RUNNING_MEAN_ENABLED, DEFAULT_OUTDOOR_RUNNING_MEAN_ENABLED),
            "setback_limit_enabled":           cfg.get(CONF_SETBACK_LIMIT_ENABLED, DEFAULT_SETBACK_LIMIT_ENABLED),
            "min_flow_room":                   cfg.get(CONF_MIN_FLOW_ROOM, ""),
            "outdoor_running_mean":            (self.coordinator.data or {}).get("outdoor_running_mean"),
            "window_auto_detect_drop":         cfg.get(CONF_WINDOW_AUTO_DETECT_DROP, DEFAULT_WINDOW_AUTO_DETECT_DROP),
            "window_auto_detect_minutes":      cfg.get(CONF_WINDOW_AUTO_DETECT_MINUTES, DEFAULT_WINDOW_AUTO_DETECT_MINUTES),
            "window_auto_detect_hold_minutes": cfg.get(CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES, DEFAULT_WINDOW_AUTO_DETECT_HOLD_MINUTES),
            "saving_offset":                   cfg.get(CONF_SAVING_OFFSET, DEFAULT_SAVING_OFFSET),
            "window_reminder_minutes":         cfg.get(CONF_WINDOW_REMINDER_MINUTES, DEFAULT_WINDOW_REMINDER_MINUTES),
            # v3.0.0 – push to phones
            "push_targets":                    list(cfg.get(CONF_PUSH_TARGETS) or []),
            "push_kinds":                      (list(cfg[CONF_PUSH_KINDS]) if isinstance(cfg.get(CONF_PUSH_KINDS), list)
                                                else list(push_mod.DEFAULT_KINDS)),
            "push_quiet_start":                cfg.get(CONF_PUSH_QUIET_START, DEFAULT_PUSH_QUIET_START),
            "push_quiet_end":                  cfg.get(CONF_PUSH_QUIET_END, DEFAULT_PUSH_QUIET_END),
            "push_only_home":                  bool(cfg.get(CONF_PUSH_ONLY_HOME, DEFAULT_PUSH_ONLY_HOME)),
            "presence_auto_persons":           cfg.get(CONF_PRESENCE_AUTO_PERSONS, DEFAULT_PRESENCE_AUTO_PERSONS),
            # v2.6 – Komfort
            "wakeup_alarm_entities":           cfg.get("wakeup_alarm_entities", []),
            "wakeup_alarm_entities_effective": self.coordinator._get_wakeup_alarm_entities(),
            "wakeup_preheat_minutes":          cfg.get("wakeup_preheat_minutes", 30),
            "wakeup_comfort_minutes":          cfg.get("wakeup_comfort_minutes", 60),
            "person_preferences":              cfg.get("person_preferences", []),
            "feel_duration_minutes":           cfg.get("feel_duration_minutes", 120),
            "feel_learning_enabled":           cfg.get("feel_learning_enabled", True),
            # v2.6 – Verbrauch (config + live)
            "heating_system":                  cfg.get("heating_system", "gas"),
            "heating_efficiency":              cfg.get("heating_efficiency", 0),
            "design_flow_temp":                cfg.get("design_flow_temp", 0),
            # v3.0.0 – what "0 = automatisch" means per heating type (setup wizard)
            "design_flow_defaults":            {k: v["flow"] for k, v in heat_output.HEATING_SYSTEMS.items()},
            "flow_temp_sensor":                cfg.get("flow_temp_sensor", ""),
            "energy_meter_entity":             cfg.get("energy_meter_entity", ""),
            "flow_temp_now":                   (self.coordinator.data or {}).get("flow_temp_now"),
            "flow_recommendation":             (self.coordinator.data or {}).get("flow_recommendation"),
            "heat_check":                      (self.coordinator.data or {}).get("heat_check") or {},
            "savings":                         (self.coordinator.data or {}).get("savings"),
            "manual_log":                      (self.coordinator.data or {}).get("manual_log") or [],
            "load_shed_active":                bool((self.coordinator.data or {}).get("load_shed_active")),
            "grid_dimming_active":             bool((self.coordinator.data or {}).get("grid_dimming_active")),
            "price_plan":                      (self.coordinator.data or {}).get("price_plan"),
            "tariff_level":                    (self.coordinator.data or {}).get("tariff_level"),
            "flow_control":                    (self.coordinator.data or {}).get("flow_control"),
            "energy_calibration_factor":       (self.coordinator.data or {}).get("energy_calibration_factor", 1.0),
            "meter_today_kwh":                 (self.coordinator.data or {}).get("meter_today_kwh"),
            # v2.6 – the presence entities actually used (configured or auto-discovered persons)
            "presence_entities_effective":     self.coordinator._get_presence_entities(),
            # Optimum Start (learn heating rate per outdoor-temp bucket)
            "optimum_start_enabled":           cfg.get(CONF_OPTIMUM_START_ENABLED, DEFAULT_OPTIMUM_START_ENABLED),
            # v1.8 – Holiday calendar
            "holiday_calendar":                cfg.get(CONF_HOLIDAY_CALENDAR, ""),
            "holiday_schedule_mode":           cfg.get(CONF_HOLIDAY_SCHEDULE_MODE, DEFAULT_HOLIDAY_SCHEDULE_MODE),
            # v1.8 – Peak Shaving
            "peak_shaving_enabled":            cfg.get(CONF_PEAK_SHAVING_ENABLED, DEFAULT_PEAK_SHAVING_ENABLED),
            "peak_shaving_delay_minutes":      cfg.get(CONF_PEAK_SHAVING_DELAY_MINUTES, DEFAULT_PEAK_SHAVING_DELAY_MINUTES),
            # Backlog 2026-11-02 – Kessel-Relais-Signal
            "boiler_switch_entity":     cfg.get(CONF_BOILER_SWITCH_ENTITY, ""),
            "boiler_min_on_seconds":    cfg.get(CONF_BOILER_MIN_ON_SECONDS, DEFAULT_BOILER_MIN_ON_SECONDS),
            "boiler_min_off_seconds":   cfg.get(CONF_BOILER_MIN_OFF_SECONDS, DEFAULT_BOILER_MIN_OFF_SECONDS),
            "mold_boost_exceeds_preset_max": cfg.get(CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX, DEFAULT_MOLD_BOOST_EXCEEDS_PRESET_MAX),
        }


class IHCOutdoorTempSensor(_IHCBase, SensorEntity):
    """Outdoor temperature (mirrored for easy access)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_outdoor_temp"
        self._attr_name = "IHC Außentemperatur"

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            return self.coordinator.data.get("outdoor_temp")
        return None


class IHCCurveTargetSensor(_IHCBase, SensorEntity):
    """Current heating curve target temperature (before room offsets)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_curve_target"
        self._attr_name = "IHC Heizkurven-Zieltemperatur"

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            return self.coordinator.data.get("curve_target")
        return None

    @property
    def extra_state_attributes(self) -> dict:
        return {
            # v3.0.0: the curve in use (flat default when none is saved), not the raw option
            "curve_points": self.coordinator.heating_curve_points(),
            "reference_outdoor": CURVE_REFERENCE_OUTDOOR,
            # v3.0.0 – the state is the raw curve value; what rooms get is this correction
            # on top of their own Wohlfühltemperatur (0 at 10 °C outside)
            "weather_correction": (self.coordinator.data or {}).get("curve_correction"),
        }


# ------------------------------------------------------------------
# Per-room sensors
# ------------------------------------------------------------------

class IHCRoomDemandSensor(_IHCBase, SensorEntity):
    """Heating demand for a single room (0-100 %)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:thermometer-alert"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_demand"
        self._attr_name = f"IHC {self._room_name} Anforderung"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                return room.get("demand", 0)
        return None

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id, {})
            return {
                "current_temp": room.get("current_temp"),
                "target_temp": room.get("target_temp"),
                "window_open": room.get("window_open", False),
                "room_mode": room.get("room_mode", "auto"),
                "source": room.get("source", ""),
                "night_setback": room.get("night_setback", 0.0),
                "temp_history":   room.get("temp_history", []),          # Roadmap 1.1
                "target_history": room.get("target_history", []),       # v1.6.2
                "avg_warmup_minutes": room.get("avg_warmup_minutes"),  # Roadmap 1.1
                "learned_preheat_minutes": room.get("learned_preheat_minutes"),
                "avg_cooling_rate": room.get("avg_cooling_rate"),
                "warmup_curve": room.get("warmup_curve", []),
                "anomaly": room.get("anomaly"),                        # Roadmap 1.1
                "room_presence_active": room.get("room_presence_active"),  # Roadmap 1.2
                "mold": room.get("mold"),                                  # Roadmap 2.0
                "ventilation": room.get("ventilation"),                    # Ventilation advice
                "co2_ppm": room.get("co2_ppm"),
                "co2_ventilation_eta_minutes": room.get("co2_ventilation_eta_minutes"),
            }
        return {}


class IHCRoomTargetTempSensor(_IHCBase, SensorEntity):
    """Calculated target temperature for a single room."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_target"
        self._attr_name = f"IHC {self._room_name} Zieltemperatur"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                return room.get("target_temp")
        return None

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id, {})
            return {
                "source": room.get("source", ""),
                "schedule_active": room.get("schedule_active", False),
                "curve_base": room.get("curve_base"),
                "room_offset": room.get("room_offset"),
                "schedule_base": room.get("schedule_base"),
                "schedule_offset": room.get("schedule_offset"),
                "period_start": room.get("period_start"),
                "period_end": room.get("period_end"),
                "night_setback": room.get("night_setback", 0.0),
            }
        return {}


class IHCHeatingRuntimeSensor(_IHCBase, SensorEntity):
    """Total heating system on-time today in minutes."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "min"
    _attr_icon = "mdi:timer-outline"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_heating_runtime_today"
        self._attr_name = "IHC Heizlaufzeit heute"

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            return self.coordinator.data.get("heating_runtime_today", 0.0)
        return None

    @property
    def extra_state_attributes(self) -> dict:
        d = self.coordinator.data or {}
        return {
            "heating_active": d.get("heating_active", False),
        }


class IHCEnergyTodaySensor(_IHCBase, SensorEntity):
    """Estimated energy consumption today in kWh (HKV sensor or runtime × radiator_kw, summed per room)."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = "kWh"
    _attr_icon = "mdi:lightning-bolt"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_energy_today_kwh"
        self._attr_name = "IHC Energie heute"

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            return self.coordinator.data.get("energy_today_kwh", 0.0)
        return None

    @property
    def extra_state_attributes(self) -> dict:
        d = self.coordinator.data or {}
        return {
            "solar_boost":              d.get("solar_boost", 0.0),
            "cold_boost":               d.get("cold_boost", 0.0),
            "solar_power":              d.get("solar_power"),
            "battery_soc":              d.get("battery_soc"),
            "energy_price":             d.get("energy_price"),
            "energy_price_eco_active":  (d.get("energy_price_eco_offset") or 0.0) < 0,
            "energy_yesterday_kwh":     d.get("energy_yesterday_kwh", 0.0),
            "eta_preheat_minutes":      d.get("eta_preheat_minutes"),
            "price_forecast":           d.get("price_forecast", []),
        }


class IHCEnergyYesterdaySensor(_IHCBase, SensorEntity):
    """Energy consumed yesterday in kWh – useful for daily comparison statistics."""

    _attr_state_class = SensorStateClass.TOTAL  # energy device_class requires total or total_increasing
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = "kWh"
    _attr_icon = "mdi:lightning-bolt-outline"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_energy_yesterday_kwh"
        self._attr_name = "IHC Energie gestern"

    @property
    def native_value(self):
        if self.coordinator.data:
            return self.coordinator.data.get("energy_yesterday_kwh", 0.0)
        return None


class IHCDegreeDaysSensor(_IHCBase, SensorEntity):
    """Cumulative Heizgradtage (heating degree days), ever-increasing.

    A total_increasing sensor so HA's own long-term statistics provide correct
    daily/monthly/yearly sums without IHC having to store years of history itself -
    same idiom as a utility meter. See CONF_DEGREE_DAY_BASE_TEMP/_THRESHOLD_TEMP.
    """

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "Kd"
    _attr_icon = "mdi:thermometer-lines"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_cumulative_degree_days"
        self._attr_name = "IHC Heizgradtage"

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            return self.coordinator.data.get("cumulative_degree_days", 0.0)
        return None


class IHCHeatingRuntimeYesterdaySensor(_IHCBase, SensorEntity):
    """Heating runtime yesterday in minutes."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "min"
    _attr_icon = "mdi:timer-outline"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_heating_runtime_yesterday"
        self._attr_name = "IHC Heizlaufzeit gestern"

    @property
    def native_value(self):
        if self.coordinator.data:
            return self.coordinator.data.get("heating_runtime_yesterday", 0.0)
        return None


class IHCRoomRuntimeSensor(_IHCBase, SensorEntity):
    """Heating demand runtime today for a single room in minutes."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "min"
    _attr_icon = "mdi:timer-sand"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_runtime"
        self._attr_name = f"IHC {self._room_name} Laufzeit heute"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                return room.get("runtime_today_minutes", 0.0)
        return None


class IHCRoomEnergySensor(_IHCBase, SensorEntity):
    """Estimated energy consumption today for a single room in kWh (HKV sensor or
    runtime × radiator_kw - same estimate as the global energy sensor, per room)."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = "kWh"
    _attr_icon = "mdi:lightning-bolt"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_energy_today"
        self._attr_name = f"IHC {self._room_name} Energie heute"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                # 0.01 kWh steps: a new database row every ~minute of heating is plenty (v3.0)
                return round(room.get("energy_today_kwh", 0.0) or 0.0, 2)
        return None

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                return {"energy_yesterday_kwh": room.get("energy_yesterday_kwh", 0.0)}
        return {}


class IHCRoomPowerSensor(_IHCBase, SensorEntity):
    """Estimated current heat output for a single room in Watts: rated radiator
    power × how open the TRV valve currently is (see _calculate_room_instant_power_w)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_icon = "mdi:radiator"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_power"
        self._attr_name = f"IHC {self._room_name} Leistung"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                return round(room.get("instant_power_w", 0.0) or 0.0)
        return None


class IHCRoomHumiditySensor(_IHCBase, SensorEntity):
    """Room humidity level in % – based on the configured humidity_sensor."""

    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:water-percent"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_humidity"
        self._attr_name = f"IHC {self._room_name} Luftfeuchtigkeit"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room and room.get("humidity") is not None:
                return round(float(room["humidity"]), 1)
        return None

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                mold = room.get("mold") or {}
                return {
                    "dew_point": mold.get("dew_point"),
                    "mold_risk": mold.get("risk", False),
                    "threshold": mold.get("threshold"),
                    "room_id": self._room_id,
                }
        return {}


class IHCRoomFeltTempSensor(_IHCBase, SensorEntity):
    """Gefühlte Temperatur (Apparent Temperature) based on room temp + humidity."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_icon = "mdi:thermometer-water"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_felt_temp"
        self._attr_name = f"IHC {self._room_name} Gefühlte Temperatur"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                return room.get("felt_temperature")
        return None

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id, {})
            return {
                "actual_temp": room.get("current_temp"),
                "humidity": room.get("humidity") if room.get("humidity") is not None else room.get("trv_humidity"),
                "room_id": self._room_id,
            }
        return {}


class IHCRoomDecisionSensor(_IHCBase, SensorEntity):
    """Backlog 2026-11-02 – which rule currently decides this room's target temperature.

    State is the raw, stable "source" tag (good for automations); the human-readable
    translation lives in the "reason" attribute (see decision_reason.get_decision_reason).
    Fires EVENT_DECISION_CHANGED (coordinator._update_phase_aggregate_and_runtime)
    whenever this changes, instead of only being pollable here.
    """

    _attr_icon = "mdi:thought-bubble-outline"

    def __init__(self, coordinator: IHCCoordinator, entry: ConfigEntry, room: dict) -> None:
        super().__init__(coordinator, entry)
        self._room_id = room[CONF_ROOM_ID]
        self._room_name = room.get(CONF_ROOM_NAME, self._room_id)
        self._attr_unique_id = f"{entry.entry_id}_room_{self._room_id}_decision"
        self._attr_name = f"IHC {self._room_name} Entscheidung"

    @property
    def device_info(self):
        return self._room_device_info(self._room_id, self._room_name)

    @property
    def native_value(self) -> Optional[str]:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id)
            if room:
                return room.get("source") or "unknown"
        return None

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.data:
            room = self.coordinator.data.get("rooms", {}).get(self._room_id, {})
            return {
                "reason": room.get("reason", ""),
                "no_heat_reason": room.get("no_heat_reason"),
                "target_temp": room.get("target_temp"),
                "current_temp": room.get("current_temp"),
                "demand": room.get("demand"),
                "window_open": room.get("window_open", False),
                "room_mode": room.get("room_mode", "auto"),
                "child_lock": room.get("child_lock", False),
            }
        return {}
