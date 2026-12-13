"""Config flow for Intelligent Heating Control."""
from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_MIN_FLOW_ROOM,
    CONF_OUTDOOR_RUNNING_MEAN_ENABLED,
    DEFAULT_OUTDOOR_RUNNING_MEAN_ENABLED,
    CONF_SETBACK_LIMIT_ENABLED,
    DEFAULT_SETBACK_LIMIT_ENABLED,
    CONF_DIRECT_VALVE_CONTROL,
    CONF_HEATING_TYPE,
    DEFAULT_HEATING_TYPE,
    HEATING_TYPES,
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
    DEFAULT_DIRECT_VALVE_CONTROL,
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
    DEFAULT_PRICE_PREHEAT_MAX_K,
    CONF_TARIFF_HIGH_WINDOWS,
    CONF_TARIFF_LOW_WINDOWS,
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
    CONF_OUTDOOR_TEMP_SENSOR,
    CONF_AWAY_TEMP,
    CONF_VACATION_TEMP,
    CONF_SUMMER_MODE_ENABLED,
    CONF_SUMMER_THRESHOLD,
    CONF_SUMMER_MODE_ENTITY,
    CONF_SUMMER_MODE_HYSTERESIS_ENABLED,
    DEFAULT_SUMMER_MODE_HYSTERESIS_ENABLED,
    CONF_SUMMER_MODE_HYSTERESIS_BAND,
    DEFAULT_SUMMER_MODE_HYSTERESIS_BAND,
    CONF_SUMMER_MODE_HYSTERESIS_DAYS,
    DEFAULT_SUMMER_MODE_HYSTERESIS_DAYS,
    CONF_FORECAST_COLDNIGHT_ENABLED,
    DEFAULT_FORECAST_COLDNIGHT_ENABLED,
    CONF_FORECAST_COLDNIGHT_TEMP,
    DEFAULT_FORECAST_COLDNIGHT_TEMP,
    CONF_FORECAST_ADVANCE_HOURS,
    DEFAULT_FORECAST_ADVANCE_HOURS,
    CONF_FORECAST_LOOKAHEAD_DAYS,
    DEFAULT_FORECAST_LOOKAHEAD_DAYS,
    CONF_SHOW_PANEL,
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
    DEFAULT_HEATING_PERIOD_NOTIFY_ENABLED,
    CONF_WARMUP_STALL_NOTIFY_ENABLED,
    DEFAULT_WARMUP_STALL_NOTIFY_ENABLED,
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
    CONF_SAVING_OFFSET,
    DEFAULT_SAVING_OFFSET,
    CONF_WINDOW_AUTO_DETECT_DROP,
    DEFAULT_WINDOW_AUTO_DETECT_DROP,
    CONF_WINDOW_AUTO_DETECT_MINUTES,
    DEFAULT_WINDOW_AUTO_DETECT_MINUTES,
    CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES,
    DEFAULT_WINDOW_AUTO_DETECT_HOLD_MINUTES,
    CONF_DEGREE_DAY_BASE_TEMP,
    DEFAULT_DEGREE_DAY_BASE_TEMP,
    CONF_DEGREE_DAY_THRESHOLD_TEMP,
    DEFAULT_DEGREE_DAY_THRESHOLD_TEMP,
    CONF_PRESENCE_AWAY_DELAY_MINUTES,
    DEFAULT_PRESENCE_AWAY_DELAY_MINUTES,
    CONF_PRESENCE_ARRIVE_DELAY_MINUTES,
    DEFAULT_PRESENCE_ARRIVE_DELAY_MINUTES,
    CONF_PRESENCE_SENSOR,
    CONF_PRESENCE_SENSOR_ON_DELAY,
    CONF_PRESENCE_SENSOR_OFF_DELAY,
    DEFAULT_PRESENCE_SENSOR_ON_DELAY,
    DEFAULT_PRESENCE_SENSOR_OFF_DELAY,
    CONF_WINDOW_OPEN_TEMP,
    DEFAULT_WINDOW_OPEN_TEMP,
    CONF_WINDOW_RESTORE_MODE,
    DEFAULT_WINDOW_RESTORE_MODE,
    CONF_WINDOW_CASCADE_DELAY_MINUTES,
    CONF_WINDOW_CASCADE_OFFSET,
    CONF_WINDOW_CASCADE_ROOMS,
    DEFAULT_WINDOW_CASCADE_DELAY_MINUTES,
    DEFAULT_WINDOW_CASCADE_OFFSET,
    CONF_FROST_PROTECTION_TEMP,
    CONF_OFF_USE_FROST_PROTECTION,
    CONF_NIGHT_SETBACK_ENABLED,
    CONF_NIGHT_SETBACK_OFFSET,
    CONF_FELT_TEMP_ADJUSTMENT_ENABLED,
    DEFAULT_FELT_TEMP_ADJUSTMENT_ENABLED,
    CONF_FELT_TEMP_ADJUSTMENT_MAX,
    DEFAULT_FELT_TEMP_ADJUSTMENT_MAX,
    CONF_SUN_ENTITY,
    CONF_PREHEAT_MINUTES,
    CONF_SOLAR_ENTITY,
    CONF_SOLAR_SURPLUS_THRESHOLD,
    CONF_SOLAR_BOOST_TEMP,
    CONF_COVER_ENTITIES,
    CONF_WINDOW_ORIENTATION,
    CONF_SOLAR_PASSIVE_HEAT,
    DEFAULT_SOLAR_PASSIVE_HEAT,
    CONF_SOLAR_PASSIVE_COOL,
    DEFAULT_SOLAR_PASSIVE_COOL,
    CONF_SOLAR_MIN_ELEVATION,
    DEFAULT_SOLAR_MIN_ELEVATION,
    CONF_SOLAR_SHADE_POSITION,
    DEFAULT_SOLAR_SHADE_POSITION,
    CONF_SOLAR_HEAT_MIN_OUTDOOR,
    DEFAULT_SOLAR_HEAT_MIN_OUTDOOR,
    CONF_SOLAR_NIGHT_INSULATION_ENABLED,
    DEFAULT_SOLAR_NIGHT_INSULATION_ENABLED,
    CONF_SOLAR_MORNING_MODE,
    DEFAULT_SOLAR_MORNING_MODE,
    CONF_SOLAR_MORNING_LATEST_TIME,
    DEFAULT_SOLAR_MORNING_LATEST_TIME,
    CONF_SOLAR_WEATHER_PROTECTION_ENABLED,
    DEFAULT_SOLAR_WEATHER_PROTECTION_ENABLED,
    CONF_SOLAR_WIND_SPEED_THRESHOLD,
    CONF_SOLAR_WIND_WARN_THRESHOLD,
    DEFAULT_SOLAR_WIND_WARN_THRESHOLD,
    CONF_SOLAR_WEATHER_RESUME_MINUTES,
    DEFAULT_SOLAR_WEATHER_RESUME_MINUTES,
    DEFAULT_SOLAR_WIND_SPEED_THRESHOLD,
    CONF_SOLAR_EVENING_PRIVACY_ENABLED,
    DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED,
    CONF_SOLAR_EVENING_PRIVACY_MODE,
    DEFAULT_SOLAR_EVENING_PRIVACY_MODE,
    CONF_SOLAR_EVENING_PRIVACY_TIME,
    DEFAULT_SOLAR_EVENING_PRIVACY_TIME,
    CONF_SOLAR_EVENING_PRIVACY_POSITION,
    DEFAULT_SOLAR_EVENING_PRIVACY_POSITION,
    CONF_LUX_SENSOR,
    CONF_LUX_ON_THRESHOLD,
    DEFAULT_LUX_ON_THRESHOLD,
    CONF_LUX_OFF_THRESHOLD,
    DEFAULT_LUX_OFF_THRESHOLD,
    CONF_SOLAR_COVER_OVERRIDE_REARM_MINUTES,
    DEFAULT_SOLAR_COVER_OVERRIDE_REARM_MINUTES,
    CONF_SOLAR_GLARE_PROTECTION_ENABLED,
    DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED,
    CONF_SOLAR_GLARE_MAX_ELEVATION,
    DEFAULT_SOLAR_GLARE_MAX_ELEVATION,
    CONF_SOLAR_GLARE_POSITION,
    DEFAULT_SOLAR_GLARE_POSITION,
    CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES,
    DEFAULT_MANUAL_OVERRIDE_TIMEOUT_MINUTES,
    CONF_ENERGY_PRICE_ENTITY,
    CONF_ENERGY_PRICE_THRESHOLD,
    CONF_ENERGY_PRICE_ECO_OFFSET,
    CONF_LOAD_MANAGEMENT_ENABLED,
    DEFAULT_LOAD_MANAGEMENT_ENABLED,
    CONF_BATTERY_SOC_ENTITY,
    CONF_BATTERY_SOC_LOW_THRESHOLD,
    DEFAULT_BATTERY_SOC_LOW_THRESHOLD,
    CONF_BATTERY_SOC_FULL_THRESHOLD,
    DEFAULT_BATTERY_SOC_FULL_THRESHOLD,
    DEFAULT_SOLAR_SURPLUS_THRESHOLD,
    DEFAULT_SOLAR_BOOST_TEMP,
    DEFAULT_ENERGY_PRICE_THRESHOLD,
    DEFAULT_ENERGY_PRICE_ECO_OFFSET,
    CONF_HEATING_CURVE,
    CONF_CURVE_POINTS,
    CONF_ROOMS,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_TEMP_SENSOR,
    CONF_TEMP_SENSORS,
    CONF_VALVE_ENTITY,
    CONF_VALVE_ENTITIES,
    CONF_WINDOW_SENSORS,
    CONF_ROOM_OFFSET,
    CONF_DEADBAND,
    CONF_COMFORT_TEMP,
    CONF_AWAY_TEMP_ROOM,
    CONF_ECO_OFFSET,
    CONF_SLEEP_OFFSET,
    CONF_AWAY_OFFSET,
    CONF_ECO_MAX_TEMP,
    CONF_SLEEP_MAX_TEMP,
    CONF_AWAY_MAX_TEMP,
    CONF_WINDOW_SENSOR,
    CONF_WINDOW_REACTION_TIME,
    CONF_WINDOW_CLOSE_DELAY,
    CONF_MIN_TEMP,
    CONF_MAX_TEMP,
    CONF_SCHEDULES,
    CONF_HA_SCHEDULES,
    CONF_ABSOLUTE_MIN_TEMP,
    CONF_ROOM_QM,
    CONF_ROOM_PREHEAT_MINUTES,
    # Room-level features
    CONF_HUMIDITY_SENSOR,
    CONF_MOLD_PROTECTION_ENABLED,
    CONF_MOLD_HUMIDITY_THRESHOLD,
    CONF_CO2_SENSOR,
    CONF_CO2_THRESHOLD_GOOD,
    CONF_CO2_THRESHOLD_BAD,
    CONF_RADIATOR_KW,
    CONF_HKV_SENSOR,
    CONF_HKV_FACTOR,
    CONF_HA_SCHEDULE_OFF_MODE,
    CONF_BOOST_DEFAULT_DURATION,
    CONF_BOOST_TEMP,
    DEFAULT_BOOST_TEMP,
    CONF_ROOM_PRESENCE_ENTITIES,
    CONF_TRV_TEMP_WEIGHT,
    CONF_TRV_TEMP_OFFSET,
    CONF_TRV_MIN_SEND_INTERVAL,
    # Global advanced settings missing from original flow
    CONF_WEATHER_ENTITY,
    CONF_WEATHER_COLD_THRESHOLD,
    CONF_WEATHER_COLD_BOOST,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_VENTILATION_ADVICE_ENABLED,
    CONF_ADAPTIVE_PREHEAT_ENABLED,
    CONF_ETA_PREHEAT_ENABLED,
    CONF_ETA_PREHEAT_THRESHOLD_MINUTES,
    DEFAULT_ETA_PREHEAT_THRESHOLD_MINUTES,
    CONF_VACATION_CALENDAR,
    CONF_VACATION_CALENDAR_KEYWORD,
    CONF_VACATION_START,
    CONF_VACATION_END,
    CONF_VACATION_RETURN_PREHEAT_DAYS,
    DEFAULT_VACATION_RETURN_PREHEAT_DAYS,
    CONF_PRICE_FORECAST_ATTRIBUTE,
    DEFAULT_PRICE_FORECAST_ATTRIBUTE,
    CONF_GUEST_DURATION_HOURS,
    DEFAULT_GUEST_DURATION_HOURS,
    # v1.8 – Holiday calendar
    CONF_HOLIDAY_CALENDAR,
    CONF_HOLIDAY_SCHEDULE_MODE,
    DEFAULT_HOLIDAY_SCHEDULE_MODE,
    # v1.8 – Peak Shaving
    CONF_PEAK_SHAVING_ENABLED,
    DEFAULT_PEAK_SHAVING_ENABLED,
    CONF_PEAK_SHAVING_DELAY_MINUTES,
    DEFAULT_PEAK_SHAVING_DELAY_MINUTES,
    CONF_BOILER_SWITCH_ENTITY,
    CONF_BOILER_MIN_ON_SECONDS,
    DEFAULT_BOILER_MIN_ON_SECONDS,
    CONF_BOILER_MIN_OFF_SECONDS,
    CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX,
    DEFAULT_MOLD_BOOST_EXCEEDS_PRESET_MAX,
    DEFAULT_BOILER_MIN_OFF_SECONDS,
    # New features
    CONF_TRV_CALIBRATIONS,
    CONF_ROOM_TEMP_THRESHOLD,
    DEFAULT_ROOM_TEMP_THRESHOLD,
    CONF_ROOM_IGNORE_HEATING_PERIOD,
    CONF_TRV_EXTERNAL_SENSOR_SYNC,
    DEFAULT_TRV_EXTERNAL_SENSOR_SYNC,
    CONF_WAKEUP_ENABLED,
    DEFAULT_WAKEUP_ENABLED,
    CONF_WAKEUP_PREHEAT_MINUTES,
    DEFAULT_WAKEUP_PREHEAT_MINUTES,
    CONF_WAKEUP_COMFORT_MINUTES,
    DEFAULT_WAKEUP_COMFORT_MINUTES,
    CONF_FEEL_DURATION_MINUTES,
    DEFAULT_FEEL_DURATION_MINUTES,
    CONF_FEEL_LEARNING_ENABLED,
    DEFAULT_FEEL_LEARNING_ENABLED,
    CONF_HEATING_SYSTEM,
    DEFAULT_HEATING_SYSTEM,
    CONF_HEATING_EFFICIENCY,
    CONF_DESIGN_FLOW_TEMP,
    DEFAULT_ROOM_IGNORE_HEATING_PERIOD,
    CONF_COMFORT_TEMP_ENTITY,
    CONF_ECO_TEMP_ENTITY,
    CONF_COMFORT_EXTEND_ENTITY,
    CONF_COMFORT_EXTEND_STATE,
    DEFAULT_COMFORT_EXTEND_STATE,
    CONF_STUCK_VALVE_TIMEOUT,
    DEFAULT_STUCK_VALVE_TIMEOUT,
    CONF_LIMESCALE_PROTECTION_ENABLED,
    DEFAULT_LIMESCALE_PROTECTION_ENABLED,
    CONF_LIMESCALE_INTERVAL_DAYS,
    DEFAULT_LIMESCALE_INTERVAL_DAYS,
    CONF_LIMESCALE_TIME,
    DEFAULT_LIMESCALE_TIME,
    CONF_LIMESCALE_DURATION_MINUTES,
    DEFAULT_LIMESCALE_DURATION_MINUTES,
    DEFAULT_DEADBAND,
    DEFAULT_COMFORT_TEMP,
    DEFAULT_AWAY_TEMP_ROOM,
    DEFAULT_AWAY_TEMP,
    DEFAULT_VACATION_TEMP,
    DEFAULT_MIN_TEMP,
    DEFAULT_MAX_TEMP,
    DEFAULT_HEATING_CURVE_FLAT,
    DEFAULT_WINDOW_REACTION_TIME,
    DEFAULT_WINDOW_CLOSE_DELAY,
    DEFAULT_ABSOLUTE_MIN_TEMP,
    DEFAULT_ROOM_QM,
    DEFAULT_ROOM_PREHEAT_MINUTES,
    DEFAULT_MOLD_HUMIDITY_THRESHOLD,
    DEFAULT_MOLD_PROTECTION_ENABLED,
    DEFAULT_CO2_THRESHOLD_GOOD,
    DEFAULT_CO2_THRESHOLD_BAD,
    DEFAULT_RADIATOR_KW,
    DEFAULT_HKV_FACTOR,
    DEFAULT_HA_SCHEDULE_OFF_MODE,
    DEFAULT_BOOST_DEFAULT_DURATION,
    DEFAULT_TRV_TEMP_WEIGHT,
    DEFAULT_TRV_TEMP_OFFSET,
    DEFAULT_TRV_MIN_SEND_INTERVAL,
    DEFAULT_SUMMER_THRESHOLD,
    DEFAULT_WEATHER_COLD_THRESHOLD,
    DEFAULT_WEATHER_COLD_BOOST,
    CONF_STARTUP_GRACE_SECONDS,
    DEFAULT_STARTUP_GRACE_SECONDS,
    DEFAULT_ADAPTIVE_PREHEAT_ENABLED,
    DEFAULT_ETA_PREHEAT_ENABLED,
    DEFAULT_VACATION_CALENDAR_KEYWORD,
    DEFAULT_VENTILATION_ADVICE_ENABLED,
    DEFAULT_FROST_PROTECTION_TEMP,
    DEFAULT_OFF_USE_FROST_PROTECTION,
    DEFAULT_NIGHT_SETBACK_OFFSET,
    DEFAULT_PREHEAT_MINUTES,
    DEFAULT_ECO_OFFSET,
    DEFAULT_SLEEP_OFFSET,
    DEFAULT_AWAY_OFFSET,
    DEFAULT_ECO_MAX_TEMP,
    DEFAULT_SLEEP_MAX_TEMP,
    DEFAULT_AWAY_MAX_TEMP,
    CONF_AGGRESSIVE_MODE_ENABLED,
    DEFAULT_AGGRESSIVE_MODE_ENABLED,
    CONF_AGGRESSIVE_MODE_RANGE,
    DEFAULT_AGGRESSIVE_MODE_RANGE,
    CONF_AGGRESSIVE_MODE_OFFSET,
    DEFAULT_AGGRESSIVE_MODE_OFFSET,
    CONF_OPTIMUM_START_ENABLED,
    DEFAULT_OPTIMUM_START_ENABLED,
    CONF_TEMP_CALIBRATION,
    CONF_COMFORT_EXTEND_ENTRIES,
    CONF_SLEEP_TEMP_PROFILE,
)

_LOGGER = logging.getLogger(__name__)


_ENTITY_KEYS_GLOBAL = (CONF_SUMMER_MODE_ENTITY, CONF_HEATING_PERIOD_ENTITY, CONF_BATTERY_SOC_ENTITY,
                       CONF_BOILER_SWITCH_ENTITY, CONF_LOAD_SHED_POWER_ENTITY, CONF_GRID_DIMMING_ENTITY,
                       CONF_FLOW_CONTROL_ENTITY)
_ENTITY_KEYS_ROOM = (CONF_LUX_SENSOR, CONF_PRESENCE_SENSOR, CONF_FLOOR_TEMP_SENSOR,
                     CONF_RADIATOR_FLOW_SENSOR, CONF_RADIATOR_RETURN_SENSOR)


def _opt_entity(key: str, current):
    """Optional single-entity field (HACS review 2026-11-24): an entity selector rejects "",
    so it must never get default="" - that made every form fail when the optional field was
    left empty. The stored value is only a suggestion; a cleared field arrives as a missing
    key, which the step handlers store as "" (see _ENTITY_KEYS_*)."""
    if current:
        return vol.Optional(key, description={"suggested_value": current})
    return vol.Optional(key)

class IHCConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the initial setup flow for Intelligent Heating Control."""

    VERSION = 1
    # 1.2 (v3.0.0): unchanged old default curve -> flat curve; 1.3: update assistant notice.
    # See async_migrate_entry. A new installation starts at the current minor version and
    # therefore never gets the notice.
    MINOR_VERSION = 3

    def __init__(self) -> None:
        self._data: dict = {}

    async def async_step_user(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Step 1: Basic settings (outdoor sensor)."""
        if self._async_current_entries(include_ignore=False):
            return self.async_abort(reason="already_configured")

        errors: dict = {}

        if user_input is not None:
            # Validate that the outdoor sensor exists
            outdoor_sensor = user_input.get(CONF_OUTDOOR_TEMP_SENSOR, "")
            if outdoor_sensor and self.hass.states.get(outdoor_sensor) is None:
                errors[CONF_OUTDOOR_TEMP_SENSOR] = "entity_not_found"

            if not errors:
                self._data.update(user_input)
                return await self.async_step_temperatures()

        schema = vol.Schema({
            _opt_entity(CONF_OUTDOOR_TEMP_SENSOR, ""): selector.selector({
                "entity": {"domain": "sensor"}
            }),
        })

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
            description_placeholders={},
        )

    async def async_step_temperatures(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Step 2: Global temperature settings (away, vacation)."""
        if user_input is not None:
            if self._async_current_entries(include_ignore=False):
                return self.async_abort(reason="already_configured")

            self._data.update(user_input)
            # Add default heating curve and empty rooms list
            # new installs: flat room-temperature curve (v2.8, heating-engineer review)
            self._data[CONF_HEATING_CURVE] = {CONF_CURVE_POINTS: DEFAULT_HEATING_CURVE_FLAT}
            self._data[CONF_ROOMS] = []
            return self.async_create_entry(
                title="Intelligent Heating Control",
                data=self._data,
            )

        schema = vol.Schema({
            vol.Optional(CONF_AWAY_TEMP, default=DEFAULT_AWAY_TEMP): selector.selector({
                "number": {"min": 5, "max": 30, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_VACATION_TEMP, default=DEFAULT_VACATION_TEMP): selector.selector({
                "number": {"min": 5, "max": 25, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
        })

        return self.async_show_form(
            step_id="temperatures",
            data_schema=schema,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return IHCOptionsFlow(config_entry)


class IHCOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow - manage rooms, heating curve, schedules."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry
        self._options = dict(config_entry.options)
        self._selected_room_id: Optional[str] = None

    async def async_step_init(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Main options menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "global_settings",
                "heating_curve",
                "add_room",
                "edit_room",
                "remove_room",
            ],
        )

    # ------------------------------------------------------------------
    # Global settings
    # ------------------------------------------------------------------

    async def async_step_global_settings(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        cfg = dict(self._config_entry.data)
        cfg.update(self._options)
        errors: dict = {}

        if user_input is not None:
            if not errors:
                for key in _ENTITY_KEYS_GLOBAL:  # cleared entity field = key missing
                    user_input.setdefault(key, "")
                self._options.update(user_input)
                return self.async_create_entry(title="", data=self._options)

        schema_dict: dict = {
            vol.Optional(
                CONF_OUTDOOR_TEMP_SENSOR,
                default=cfg.get(CONF_OUTDOOR_TEMP_SENSOR, "")
            ): selector.selector({"text": {}}),
        }
        schema_dict.update({
            vol.Optional(
                CONF_AWAY_TEMP,
                default=float(cfg.get(CONF_AWAY_TEMP, DEFAULT_AWAY_TEMP))
            ): selector.selector({
                "number": {"min": 5, "max": 30, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(
                CONF_VACATION_TEMP,
                default=float(cfg.get(CONF_VACATION_TEMP, DEFAULT_VACATION_TEMP))
            ): selector.selector({
                "number": {"min": 5, "max": 25, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(
                CONF_SUMMER_MODE_ENABLED,
                default=bool(cfg.get(CONF_SUMMER_MODE_ENABLED, False))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_SUMMER_THRESHOLD,
                default=float(cfg.get(CONF_SUMMER_THRESHOLD, DEFAULT_SUMMER_THRESHOLD))
            ): selector.selector({
                "number": {"min": 10, "max": 30, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            _opt_entity(CONF_SUMMER_MODE_ENTITY, cfg.get(CONF_SUMMER_MODE_ENTITY, "")): selector.selector({
                "entity": {"domain": ["input_boolean", "binary_sensor"]}
            }),
            vol.Optional(
                CONF_SUMMER_MODE_HYSTERESIS_ENABLED,
                default=bool(cfg.get(CONF_SUMMER_MODE_HYSTERESIS_ENABLED, DEFAULT_SUMMER_MODE_HYSTERESIS_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_SUMMER_MODE_HYSTERESIS_BAND,
                default=float(cfg.get(CONF_SUMMER_MODE_HYSTERESIS_BAND, DEFAULT_SUMMER_MODE_HYSTERESIS_BAND))
            ): selector.selector({"number": {"min": 0.5, "max": 10, "step": 0.5, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_SUMMER_MODE_HYSTERESIS_DAYS,
                default=int(cfg.get(CONF_SUMMER_MODE_HYSTERESIS_DAYS, DEFAULT_SUMMER_MODE_HYSTERESIS_DAYS))
            ): selector.selector({"number": {"min": 1, "max": 14, "step": 1, "unit_of_measurement": "Tage"}}),
            vol.Optional(
                CONF_FORECAST_COLDNIGHT_ENABLED,
                default=bool(cfg.get(CONF_FORECAST_COLDNIGHT_ENABLED, DEFAULT_FORECAST_COLDNIGHT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_FORECAST_COLDNIGHT_TEMP,
                default=float(cfg.get(CONF_FORECAST_COLDNIGHT_TEMP, DEFAULT_FORECAST_COLDNIGHT_TEMP))
            ): selector.selector({
                "number": {"min": -10, "max": 20, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(
                CONF_FORECAST_ADVANCE_HOURS,
                default=int(cfg.get(CONF_FORECAST_ADVANCE_HOURS, DEFAULT_FORECAST_ADVANCE_HOURS))
            ): selector.selector({
                "number": {"min": 1, "max": 8, "step": 1, "unit_of_measurement": "h", "mode": "slider"}
            }),
            vol.Optional(
                CONF_FORECAST_LOOKAHEAD_DAYS,
                default=int(cfg.get(CONF_FORECAST_LOOKAHEAD_DAYS, DEFAULT_FORECAST_LOOKAHEAD_DAYS))
            ): selector.selector({
                "number": {"min": 1, "max": 3, "step": 1, "unit_of_measurement": "Tage", "mode": "slider"}
            }),
            vol.Optional(
                CONF_SHOW_PANEL,
                default=bool(cfg.get(CONF_SHOW_PANEL, True))
            ): selector.selector({"boolean": {}}),
            # --- Presence detection ---
            vol.Optional(
                CONF_PRESENCE_ENTITIES,
                default=list(cfg.get(CONF_PRESENCE_ENTITIES, []))
            ): selector.selector({
                "entity": {"domain": ["person", "device_tracker", "input_boolean"], "multiple": True}
            }),
            # --- Heizperiode-Entität (optional - manuelle Übersteuerung) ---
            _opt_entity(CONF_HEATING_PERIOD_ENTITY, cfg.get(CONF_HEATING_PERIOD_ENTITY, "")): selector.selector({
                "entity": {"domain": ["input_boolean", "binary_sensor", "switch"]}
            }),
            # --- Automatische Heizperioden-Erkennung (greift wenn obige Entität fehlt/unavailable) ---
            vol.Optional(
                CONF_HEATING_PERIOD_AUTO_ENABLED,
                default=bool(cfg.get(CONF_HEATING_PERIOD_AUTO_ENABLED, DEFAULT_HEATING_PERIOD_AUTO_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_HEATING_PERIOD_AUTO_LOW_TEMP,
                default=float(cfg.get(CONF_HEATING_PERIOD_AUTO_LOW_TEMP, DEFAULT_HEATING_PERIOD_AUTO_LOW_TEMP))
            ): selector.selector({"number": {"min": -10, "max": 20, "step": 0.5, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_HEATING_PERIOD_AUTO_HIGH_TEMP,
                default=float(cfg.get(CONF_HEATING_PERIOD_AUTO_HIGH_TEMP, DEFAULT_HEATING_PERIOD_AUTO_HIGH_TEMP))
            ): selector.selector({"number": {"min": -5, "max": 25, "step": 0.5, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_HEATING_PERIOD_AUTO_DAYS,
                default=int(cfg.get(CONF_HEATING_PERIOD_AUTO_DAYS, DEFAULT_HEATING_PERIOD_AUTO_DAYS))
            ): selector.selector({"number": {"min": 1, "max": 14, "step": 1, "unit_of_measurement": "Tage"}}),
            vol.Optional(
                CONF_HEATING_PERIOD_NOTIFY_ENABLED,
                default=bool(cfg.get(CONF_HEATING_PERIOD_NOTIFY_ENABLED, DEFAULT_HEATING_PERIOD_NOTIFY_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_WARMUP_STALL_NOTIFY_ENABLED,
                default=bool(cfg.get(CONF_WARMUP_STALL_NOTIFY_ENABLED, DEFAULT_WARMUP_STALL_NOTIFY_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_MONTHLY_REPORT_ENABLED,
                default=bool(cfg.get(CONF_MONTHLY_REPORT_ENABLED, DEFAULT_MONTHLY_REPORT_ENABLED))
            ): selector.selector({"boolean": {}}),
            # --- v2.8: Wochenbericht, Sonnenprognose, Lastabwurf ---
            vol.Optional(
                CONF_MIN_FLOW_ROOM,
                default=str(cfg.get(CONF_MIN_FLOW_ROOM, "") or "")
            ): selector.selector({"select": {"options": [{"value": "", "label": "—"}] + [
                {"value": r.get(CONF_ROOM_ID, ""), "label": r.get(CONF_ROOM_NAME, r.get(CONF_ROOM_ID, ""))}
                for r in cfg.get(CONF_ROOMS, [])], "mode": "dropdown"}}),
            vol.Optional(
                CONF_OUTDOOR_RUNNING_MEAN_ENABLED,
                default=bool(cfg.get(CONF_OUTDOOR_RUNNING_MEAN_ENABLED, DEFAULT_OUTDOOR_RUNNING_MEAN_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_SETBACK_LIMIT_ENABLED,
                default=bool(cfg.get(CONF_SETBACK_LIMIT_ENABLED, DEFAULT_SETBACK_LIMIT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_WEEKLY_REPORT_ENABLED,
                default=bool(cfg.get(CONF_WEEKLY_REPORT_ENABLED, DEFAULT_WEEKLY_REPORT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_SOLAR_GAIN_FORECAST_ENABLED,
                default=bool(cfg.get(CONF_SOLAR_GAIN_FORECAST_ENABLED, DEFAULT_SOLAR_GAIN_FORECAST_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_SOLAR_GAIN_OFFSET,
                default=float(cfg.get(CONF_SOLAR_GAIN_OFFSET, DEFAULT_SOLAR_GAIN_OFFSET))
            ): selector.selector({"number": {"min": 0.5, "max": 4, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}}),
            vol.Optional(
                CONF_SOLAR_GAIN_INCLUDE_PARTLY,
                default=bool(cfg.get(CONF_SOLAR_GAIN_INCLUDE_PARTLY, DEFAULT_SOLAR_GAIN_INCLUDE_PARTLY))
            ): selector.selector({"boolean": {}}),
            _opt_entity(CONF_LOAD_SHED_POWER_ENTITY, cfg.get(CONF_LOAD_SHED_POWER_ENTITY, "")): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(
                CONF_LOAD_SHED_LIMIT_W,
                default=int(cfg.get(CONF_LOAD_SHED_LIMIT_W, DEFAULT_LOAD_SHED_LIMIT_W) or 0)
            ): selector.selector({"number": {"min": 0, "max": 50000, "step": 100, "unit_of_measurement": "W", "mode": "box"}}),
            vol.Optional(
                CONF_LOAD_SHED_OFFSET,
                default=float(cfg.get(CONF_LOAD_SHED_OFFSET, DEFAULT_LOAD_SHED_OFFSET))
            ): selector.selector({"number": {"min": 0.5, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}}),
            # --- v3.0.0: §14a-Dimmung + vorausschauendes Heizen nach Strompreis ---
            _opt_entity(CONF_GRID_DIMMING_ENTITY, cfg.get(CONF_GRID_DIMMING_ENTITY, "")): selector.selector(
                {"entity": {"domain": ["binary_sensor", "input_boolean", "switch"]}}),
            vol.Optional(
                CONF_GRID_DIMMING_OFFSET,
                default=float(cfg.get(CONF_GRID_DIMMING_OFFSET, DEFAULT_GRID_DIMMING_OFFSET))
            ): selector.selector({"number": {"min": 0.5, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}}),
            vol.Optional(
                CONF_PRICE_PREHEAT_ENABLED,
                default=bool(cfg.get(CONF_PRICE_PREHEAT_ENABLED, DEFAULT_PRICE_PREHEAT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_PRICE_PREHEAT_MAX_K,
                default=float(cfg.get(CONF_PRICE_PREHEAT_MAX_K, DEFAULT_PRICE_PREHEAT_MAX_K))
            ): selector.selector({"number": {"min": 0.5, "max": 3, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}}),
            # --- v3.0.0: feste Tarifzeiten (HT/NT, §14a Modul 3) ---
            vol.Optional(
                CONF_TARIFF_HIGH_WINDOWS,
                default=str(cfg.get(CONF_TARIFF_HIGH_WINDOWS, "") or "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_TARIFF_LOW_WINDOWS,
                default=str(cfg.get(CONF_TARIFF_LOW_WINDOWS, "") or "")
            ): selector.selector({"text": {}}),
            # --- v2.7: Restwärme nutzen ---
            vol.Optional(
                CONF_AFTERHEAT_ENABLED,
                default=bool(cfg.get(CONF_AFTERHEAT_ENABLED, DEFAULT_AFTERHEAT_ENABLED))
            ): selector.selector({"boolean": {}}),
            # --- v2.6: sensorlose Fenstererkennung (Temperatursturz) ---
            vol.Optional(
                CONF_WINDOW_AUTO_DETECT_ENABLED,
                default=bool(cfg.get(CONF_WINDOW_AUTO_DETECT_ENABLED, DEFAULT_WINDOW_AUTO_DETECT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_WINDOW_AUTO_DETECT_DROP,
                default=float(cfg.get(CONF_WINDOW_AUTO_DETECT_DROP, DEFAULT_WINDOW_AUTO_DETECT_DROP))
            ): selector.selector({"number": {"min": 0.3, "max": 3, "step": 0.1, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_WINDOW_AUTO_DETECT_MINUTES,
                default=int(cfg.get(CONF_WINDOW_AUTO_DETECT_MINUTES, DEFAULT_WINDOW_AUTO_DETECT_MINUTES))
            ): selector.selector({"number": {"min": 2, "max": 20, "step": 1, "unit_of_measurement": "min"}}),
            vol.Optional(
                CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES,
                default=int(cfg.get(CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES, DEFAULT_WINDOW_AUTO_DETECT_HOLD_MINUTES))
            ): selector.selector({"number": {"min": 5, "max": 90, "step": 5, "unit_of_measurement": "min"}}),
            # --- v2.6: Heizkosten sparen / virtuelle Anwesenheit ---
            vol.Optional(
                CONF_SAVING_OFFSET,
                default=float(cfg.get(CONF_SAVING_OFFSET, DEFAULT_SAVING_OFFSET))
            ): selector.selector({"number": {"min": 0, "max": 3, "step": 0.5, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_WINDOW_REMINDER_MINUTES,
                default=int(cfg.get(CONF_WINDOW_REMINDER_MINUTES, DEFAULT_WINDOW_REMINDER_MINUTES))
            ): selector.selector({"number": {"min": 0, "max": 120, "step": 5, "unit_of_measurement": "min"}}),
            vol.Optional(
                CONF_PRESENCE_AUTO_PERSONS,
                default=bool(cfg.get(CONF_PRESENCE_AUTO_PERSONS, DEFAULT_PRESENCE_AUTO_PERSONS))
            ): selector.selector({"boolean": {}}),
            # --- v2.6: Komfort ---
            vol.Optional(
                CONF_WAKEUP_PREHEAT_MINUTES,
                default=int(cfg.get(CONF_WAKEUP_PREHEAT_MINUTES, DEFAULT_WAKEUP_PREHEAT_MINUTES))
            ): selector.selector({"number": {"min": 0, "max": 180, "step": 5, "unit_of_measurement": "min"}}),
            vol.Optional(
                CONF_WAKEUP_COMFORT_MINUTES,
                default=int(cfg.get(CONF_WAKEUP_COMFORT_MINUTES, DEFAULT_WAKEUP_COMFORT_MINUTES))
            ): selector.selector({"number": {"min": 0, "max": 240, "step": 5, "unit_of_measurement": "min"}}),
            vol.Optional(
                CONF_FEEL_DURATION_MINUTES,
                default=int(cfg.get(CONF_FEEL_DURATION_MINUTES, DEFAULT_FEEL_DURATION_MINUTES))
            ): selector.selector({"number": {"min": 15, "max": 480, "step": 15, "unit_of_measurement": "min"}}),
            vol.Optional(
                CONF_FEEL_LEARNING_ENABLED,
                default=bool(cfg.get(CONF_FEEL_LEARNING_ENABLED, DEFAULT_FEEL_LEARNING_ENABLED))
            ): selector.selector({"boolean": {}}),
            # --- v2.6: Verbrauch ---
            vol.Optional(
                CONF_HEATING_SYSTEM,
                default=str(cfg.get(CONF_HEATING_SYSTEM, DEFAULT_HEATING_SYSTEM))
            ): selector.selector({"select": {"options": ["gas", "oil", "pellets", "heatpump", "district", "electric"], "mode": "dropdown"}}),
            vol.Optional(
                CONF_HEATING_EFFICIENCY,
                default=float(cfg.get(CONF_HEATING_EFFICIENCY, 0) or 0)
            ): selector.selector({"number": {"min": 0, "max": 7, "step": 0.05, "mode": "box"}}),
            vol.Optional(
                CONF_DESIGN_FLOW_TEMP,
                default=float(cfg.get(CONF_DESIGN_FLOW_TEMP, 0) or 0)
            ): selector.selector({"number": {"min": 0, "max": 90, "step": 1, "unit_of_measurement": "°C", "mode": "box"}}),
            # --- Heizgradtage (für die kumulative Heizgradtage-Entity) ---
            vol.Optional(
                CONF_DEGREE_DAY_BASE_TEMP,
                default=float(cfg.get(CONF_DEGREE_DAY_BASE_TEMP, DEFAULT_DEGREE_DAY_BASE_TEMP))
            ): selector.selector({"number": {"min": 15, "max": 22, "step": 0.5, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_DEGREE_DAY_THRESHOLD_TEMP,
                default=float(cfg.get(CONF_DEGREE_DAY_THRESHOLD_TEMP, DEFAULT_DEGREE_DAY_THRESHOLD_TEMP))
            ): selector.selector({"number": {"min": 10, "max": 20, "step": 0.5, "unit_of_measurement": "°C"}}),
            # --- Anwesenheits-Verzögerung ---
            vol.Optional(
                CONF_PRESENCE_AWAY_DELAY_MINUTES,
                default=int(cfg.get(CONF_PRESENCE_AWAY_DELAY_MINUTES, DEFAULT_PRESENCE_AWAY_DELAY_MINUTES))
            ): selector.selector({
                "number": {"min": 0, "max": 120, "step": 5, "unit_of_measurement": "min", "mode": "slider"}
            }),
            vol.Optional(
                CONF_PRESENCE_ARRIVE_DELAY_MINUTES,
                default=int(cfg.get(CONF_PRESENCE_ARRIVE_DELAY_MINUTES, DEFAULT_PRESENCE_ARRIVE_DELAY_MINUTES))
            ): selector.selector({
                "number": {"min": 0, "max": 30, "step": 1, "unit_of_measurement": "min", "mode": "box"}
            }),
            # --- Frost protection ---
            vol.Optional(
                CONF_FROST_PROTECTION_TEMP,
                default=float(cfg.get(CONF_FROST_PROTECTION_TEMP, DEFAULT_FROST_PROTECTION_TEMP))
            ): selector.selector({
                "number": {"min": 4, "max": 15, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(
                CONF_OFF_USE_FROST_PROTECTION,
                default=bool(cfg.get(CONF_OFF_USE_FROST_PROTECTION, DEFAULT_OFF_USE_FROST_PROTECTION))
            ): selector.selector({"boolean": {}}),
            # --- Night setback ---
            vol.Optional(
                CONF_NIGHT_SETBACK_ENABLED,
                default=bool(cfg.get(CONF_NIGHT_SETBACK_ENABLED, False))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_NIGHT_SETBACK_OFFSET,
                default=float(cfg.get(CONF_NIGHT_SETBACK_OFFSET, DEFAULT_NIGHT_SETBACK_OFFSET))
            ): selector.selector({
                "number": {"min": 0.5, "max": 6, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(
                CONF_FELT_TEMP_ADJUSTMENT_ENABLED,
                default=bool(cfg.get(CONF_FELT_TEMP_ADJUSTMENT_ENABLED, DEFAULT_FELT_TEMP_ADJUSTMENT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_FELT_TEMP_ADJUSTMENT_MAX,
                default=float(cfg.get(CONF_FELT_TEMP_ADJUSTMENT_MAX, DEFAULT_FELT_TEMP_ADJUSTMENT_MAX))
            ): selector.selector({
                "number": {"min": 0.5, "max": 4, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(
                CONF_SUN_ENTITY,
                default=cfg.get(CONF_SUN_ENTITY, "sun.sun")
            ): selector.selector({"text": {}}),
            # --- Pre-heat window ---
            vol.Optional(
                CONF_PREHEAT_MINUTES,
                default=int(cfg.get(CONF_PREHEAT_MINUTES, DEFAULT_PREHEAT_MINUTES))
            ): selector.selector({
                "number": {"min": 0, "max": 120, "step": 5, "unit_of_measurement": "min", "mode": "slider"}
            }),
            # --- Roadmap 1.3: Energy optimisation ---
            vol.Optional(
                CONF_SOLAR_ENTITY,
                default=cfg.get(CONF_SOLAR_ENTITY, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_SOLAR_SURPLUS_THRESHOLD,
                default=float(cfg.get(CONF_SOLAR_SURPLUS_THRESHOLD, DEFAULT_SOLAR_SURPLUS_THRESHOLD))
            ): selector.selector({
                "number": {"min": 100, "max": 10000, "step": 100, "unit_of_measurement": "W", "mode": "box"}
            }),
            vol.Optional(
                CONF_SOLAR_BOOST_TEMP,
                default=float(cfg.get(CONF_SOLAR_BOOST_TEMP, DEFAULT_SOLAR_BOOST_TEMP))
            ): selector.selector({
                "number": {"min": 0.5, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            # --- Roadmap 2.1: Passive Solar Heating/Shading via Rollosteuerung (global) ---
            vol.Optional(
                CONF_SOLAR_MIN_ELEVATION,
                default=float(cfg.get(CONF_SOLAR_MIN_ELEVATION, DEFAULT_SOLAR_MIN_ELEVATION))
            ): selector.selector({"number": {"min": 0, "max": 45, "step": 1, "unit_of_measurement": "°"}}),
            vol.Optional(
                CONF_SOLAR_SHADE_POSITION,
                default=int(cfg.get(CONF_SOLAR_SHADE_POSITION, DEFAULT_SOLAR_SHADE_POSITION))
            ): selector.selector({"number": {"min": 0, "max": 100, "step": 5, "unit_of_measurement": "%"}}),
            vol.Optional(
                CONF_SOLAR_HEAT_MIN_OUTDOOR,
                default=float(cfg.get(CONF_SOLAR_HEAT_MIN_OUTDOOR, DEFAULT_SOLAR_HEAT_MIN_OUTDOOR))
            ): selector.selector({"number": {"min": -25, "max": 15, "step": 0.5, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_SOLAR_NIGHT_INSULATION_ENABLED,
                default=bool(cfg.get(CONF_SOLAR_NIGHT_INSULATION_ENABLED, DEFAULT_SOLAR_NIGHT_INSULATION_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_SOLAR_MORNING_MODE,
                default=str(cfg.get(CONF_SOLAR_MORNING_MODE, DEFAULT_SOLAR_MORNING_MODE))
            ): selector.selector({"select": {"options": ["sun", "sunrise"], "mode": "dropdown"}}),
            vol.Optional(
                CONF_SOLAR_MORNING_LATEST_TIME,
                default=str(cfg.get(CONF_SOLAR_MORNING_LATEST_TIME, DEFAULT_SOLAR_MORNING_LATEST_TIME))
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_SOLAR_WEATHER_PROTECTION_ENABLED,
                default=bool(cfg.get(CONF_SOLAR_WEATHER_PROTECTION_ENABLED, DEFAULT_SOLAR_WEATHER_PROTECTION_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_SOLAR_WIND_SPEED_THRESHOLD,
                default=float(cfg.get(CONF_SOLAR_WIND_SPEED_THRESHOLD, DEFAULT_SOLAR_WIND_SPEED_THRESHOLD))
            ): selector.selector({"number": {"min": 10, "max": 120, "step": 5, "unit_of_measurement": "km/h"}}),
            vol.Optional(
                CONF_SOLAR_WIND_WARN_THRESHOLD,
                default=float(cfg.get(CONF_SOLAR_WIND_WARN_THRESHOLD, DEFAULT_SOLAR_WIND_WARN_THRESHOLD))
            ): selector.selector({"number": {"min": 0, "max": 120, "step": 5, "unit_of_measurement": "km/h"}}),
            vol.Optional(
                CONF_SOLAR_WEATHER_RESUME_MINUTES,
                default=int(cfg.get(CONF_SOLAR_WEATHER_RESUME_MINUTES, DEFAULT_SOLAR_WEATHER_RESUME_MINUTES))
            ): selector.selector({"number": {"min": 0, "max": 120, "step": 5, "unit_of_measurement": "min"}}),
            # --- Rollo-Backlog 2026-10-15 ---
            vol.Optional(
                CONF_SOLAR_EVENING_PRIVACY_MODE,
                default=cfg.get(CONF_SOLAR_EVENING_PRIVACY_MODE, DEFAULT_SOLAR_EVENING_PRIVACY_MODE)
            ): selector.selector({"select": {"options": ["sunset", "time"]}}),
            vol.Optional(
                CONF_SOLAR_EVENING_PRIVACY_TIME,
                default=cfg.get(CONF_SOLAR_EVENING_PRIVACY_TIME, DEFAULT_SOLAR_EVENING_PRIVACY_TIME)
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_SOLAR_EVENING_PRIVACY_POSITION,
                default=int(cfg.get(CONF_SOLAR_EVENING_PRIVACY_POSITION, DEFAULT_SOLAR_EVENING_PRIVACY_POSITION))
            ): selector.selector({"number": {"min": 0, "max": 100, "step": 5, "unit_of_measurement": "%"}}),
            vol.Optional(
                CONF_LUX_ON_THRESHOLD,
                default=float(cfg.get(CONF_LUX_ON_THRESHOLD, DEFAULT_LUX_ON_THRESHOLD))
            ): selector.selector({"number": {"min": 0, "max": 2000, "step": 10, "unit_of_measurement": "lx"}}),
            vol.Optional(
                CONF_LUX_OFF_THRESHOLD,
                default=float(cfg.get(CONF_LUX_OFF_THRESHOLD, DEFAULT_LUX_OFF_THRESHOLD))
            ): selector.selector({"number": {"min": 0, "max": 2000, "step": 10, "unit_of_measurement": "lx"}}),
            vol.Optional(
                CONF_SOLAR_COVER_OVERRIDE_REARM_MINUTES,
                default=int(cfg.get(CONF_SOLAR_COVER_OVERRIDE_REARM_MINUTES, DEFAULT_SOLAR_COVER_OVERRIDE_REARM_MINUTES))
            ): selector.selector({"number": {"min": 10, "max": 720, "step": 10, "unit_of_measurement": "min"}}),
            vol.Optional(
                CONF_SOLAR_GLARE_MAX_ELEVATION,
                default=float(cfg.get(CONF_SOLAR_GLARE_MAX_ELEVATION, DEFAULT_SOLAR_GLARE_MAX_ELEVATION))
            ): selector.selector({"number": {"min": 0, "max": 30, "step": 1, "unit_of_measurement": "°"}}),
            vol.Optional(
                CONF_SOLAR_GLARE_POSITION,
                default=int(cfg.get(CONF_SOLAR_GLARE_POSITION, DEFAULT_SOLAR_GLARE_POSITION))
            ): selector.selector({"number": {"min": 0, "max": 100, "step": 5, "unit_of_measurement": "%"}}),
            vol.Optional(
                CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES,
                default=int(cfg.get(CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES, DEFAULT_MANUAL_OVERRIDE_TIMEOUT_MINUTES))
            ): selector.selector({"number": {"min": 0, "max": 480, "step": 5, "unit_of_measurement": "min", "mode": "box"}}),
            vol.Optional(
                CONF_ENERGY_PRICE_ENTITY,
                default=cfg.get(CONF_ENERGY_PRICE_ENTITY, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_ENERGY_PRICE_THRESHOLD,
                default=float(cfg.get(CONF_ENERGY_PRICE_THRESHOLD, DEFAULT_ENERGY_PRICE_THRESHOLD))
            ): selector.selector({
                "number": {"min": 0.05, "max": 2.0, "step": 0.01, "unit_of_measurement": "€/kWh", "mode": "box"}
            }),
            vol.Optional(
                CONF_ENERGY_PRICE_ECO_OFFSET,
                default=float(cfg.get(CONF_ENERGY_PRICE_ECO_OFFSET, DEFAULT_ENERGY_PRICE_ECO_OFFSET))
            ): selector.selector({
                "number": {"min": 0.5, "max": 6, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            # --- Backlog 2026-10-15: Echtes Lastmanagement ---
            vol.Optional(
                CONF_LOAD_MANAGEMENT_ENABLED,
                default=bool(cfg.get(CONF_LOAD_MANAGEMENT_ENABLED, DEFAULT_LOAD_MANAGEMENT_ENABLED))
            ): selector.selector({"boolean": {}}),
            _opt_entity(CONF_BATTERY_SOC_ENTITY, cfg.get(CONF_BATTERY_SOC_ENTITY, "")): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(
                CONF_BATTERY_SOC_LOW_THRESHOLD,
                default=float(cfg.get(CONF_BATTERY_SOC_LOW_THRESHOLD, DEFAULT_BATTERY_SOC_LOW_THRESHOLD))
            ): selector.selector({"number": {"min": 0, "max": 50, "step": 5, "unit_of_measurement": "%"}}),
            vol.Optional(
                CONF_BATTERY_SOC_FULL_THRESHOLD,
                default=float(cfg.get(CONF_BATTERY_SOC_FULL_THRESHOLD, DEFAULT_BATTERY_SOC_FULL_THRESHOLD))
            ): selector.selector({"number": {"min": 50, "max": 100, "step": 5, "unit_of_measurement": "%"}}),
            # --- Weather integration ---
            vol.Optional(
                CONF_WEATHER_ENTITY,
                default=cfg.get(CONF_WEATHER_ENTITY, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_WEATHER_COLD_THRESHOLD,
                default=float(cfg.get(CONF_WEATHER_COLD_THRESHOLD, DEFAULT_WEATHER_COLD_THRESHOLD))
            ): selector.selector({
                "number": {"min": -20, "max": 10, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(
                CONF_WEATHER_COLD_BOOST,
                default=float(cfg.get(CONF_WEATHER_COLD_BOOST, DEFAULT_WEATHER_COLD_BOOST))
            ): selector.selector({
                "number": {"min": 0, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            # --- Humidity / ventilation ---
            vol.Optional(
                CONF_OUTDOOR_HUMIDITY_SENSOR,
                default=cfg.get(CONF_OUTDOOR_HUMIDITY_SENSOR, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_VENTILATION_ADVICE_ENABLED,
                default=bool(cfg.get(CONF_VENTILATION_ADVICE_ENABLED, DEFAULT_VENTILATION_ADVICE_ENABLED))
            ): selector.selector({"boolean": {}}),
            # --- Predictive pre-heat ---
            vol.Optional(
                CONF_ADAPTIVE_PREHEAT_ENABLED,
                default=bool(cfg.get(CONF_ADAPTIVE_PREHEAT_ENABLED, DEFAULT_ADAPTIVE_PREHEAT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_ETA_PREHEAT_ENABLED,
                default=bool(cfg.get(CONF_ETA_PREHEAT_ENABLED, DEFAULT_ETA_PREHEAT_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_ETA_PREHEAT_THRESHOLD_MINUTES,
                default=int(cfg.get(CONF_ETA_PREHEAT_THRESHOLD_MINUTES, DEFAULT_ETA_PREHEAT_THRESHOLD_MINUTES))
            ): selector.selector({
                "number": {"min": 10, "max": 240, "step": 5, "unit_of_measurement": "min", "mode": "slider"}
            }),
            # --- Optimum Start (lernt Aufheizrate pro Zimmer) ---
            vol.Optional(
                CONF_OPTIMUM_START_ENABLED,
                default=bool(cfg.get(CONF_OPTIMUM_START_ENABLED, DEFAULT_OPTIMUM_START_ENABLED))
            ): selector.selector({"boolean": {}}),
            # --- Vacation calendar ---
            vol.Optional(
                CONF_VACATION_CALENDAR,
                default=cfg.get(CONF_VACATION_CALENDAR, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_VACATION_CALENDAR_KEYWORD,
                default=cfg.get(CONF_VACATION_CALENDAR_KEYWORD, DEFAULT_VACATION_CALENDAR_KEYWORD)
            ): selector.selector({"text": {}}),
            # --- v1.8 Holiday / school-holiday calendar ---
            vol.Optional(
                CONF_HOLIDAY_CALENDAR,
                default=cfg.get(CONF_HOLIDAY_CALENDAR, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_HOLIDAY_SCHEDULE_MODE,
                default=cfg.get(CONF_HOLIDAY_SCHEDULE_MODE, DEFAULT_HOLIDAY_SCHEDULE_MODE)
            ): selector.selector({"select": {"options": ["weekend", "comfort"]}}),
            # --- Startup grace period (Zigbee/Z-Wave sensor warmup) ---
            vol.Optional(
                CONF_STARTUP_GRACE_SECONDS,
                default=int(cfg.get(CONF_STARTUP_GRACE_SECONDS, DEFAULT_STARTUP_GRACE_SECONDS))
            ): selector.selector({
                "number": {"min": 0, "max": 300, "step": 10, "unit_of_measurement": "s", "mode": "slider"}
            }),
            # --- Stuck-Valve-Erkennung ---
            vol.Optional(
                CONF_STUCK_VALVE_TIMEOUT,
                default=int(cfg.get(CONF_STUCK_VALVE_TIMEOUT, DEFAULT_STUCK_VALVE_TIMEOUT))
            ): selector.selector({
                "number": {"min": 300, "max": 7200, "step": 300, "unit_of_measurement": "s", "mode": "box"}
            }),
            # --- Kalkschutz ---
            vol.Optional(
                CONF_LIMESCALE_PROTECTION_ENABLED,
                default=bool(cfg.get(CONF_LIMESCALE_PROTECTION_ENABLED, DEFAULT_LIMESCALE_PROTECTION_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_LIMESCALE_INTERVAL_DAYS,
                default=int(cfg.get(CONF_LIMESCALE_INTERVAL_DAYS, DEFAULT_LIMESCALE_INTERVAL_DAYS))
            ): selector.selector({
                "number": {"min": 7, "max": 90, "step": 1, "unit_of_measurement": "Tage", "mode": "box"}
            }),
            vol.Optional(
                CONF_LIMESCALE_TIME,
                default=cfg.get(CONF_LIMESCALE_TIME, DEFAULT_LIMESCALE_TIME)
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_LIMESCALE_DURATION_MINUTES,
                default=int(cfg.get(CONF_LIMESCALE_DURATION_MINUTES, DEFAULT_LIMESCALE_DURATION_MINUTES))
            ): selector.selector({
                "number": {"min": 1, "max": 30, "step": 1, "unit_of_measurement": "min", "mode": "box"}
            }),
            # --- v1.8 Peak Shaving ---
            vol.Optional(
                CONF_PEAK_SHAVING_ENABLED,
                default=bool(cfg.get(CONF_PEAK_SHAVING_ENABLED, DEFAULT_PEAK_SHAVING_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_PEAK_SHAVING_DELAY_MINUTES,
                default=int(cfg.get(CONF_PEAK_SHAVING_DELAY_MINUTES, DEFAULT_PEAK_SHAVING_DELAY_MINUTES))
            ): selector.selector({
                "number": {"min": 1, "max": 15, "step": 1, "unit_of_measurement": "min", "mode": "slider"}
            }),
            # --- Backlog 2026-11-02: Kessel-/Pumpen-Relais-Signal (additiv zu TRV-only) ---
            _opt_entity(CONF_BOILER_SWITCH_ENTITY, cfg.get(CONF_BOILER_SWITCH_ENTITY, "")): selector.selector({"entity": {"domain": "switch"}}),
            vol.Optional(
                CONF_BOILER_MIN_ON_SECONDS,
                default=int(cfg.get(CONF_BOILER_MIN_ON_SECONDS, DEFAULT_BOILER_MIN_ON_SECONDS))
            ): selector.selector({"number": {"min": 0, "max": 1800, "step": 30, "unit_of_measurement": "s"}}),
            vol.Optional(
                CONF_BOILER_MIN_OFF_SECONDS,
                default=int(cfg.get(CONF_BOILER_MIN_OFF_SECONDS, DEFAULT_BOILER_MIN_OFF_SECONDS))
            ): selector.selector({"number": {"min": 0, "max": 1800, "step": 30, "unit_of_measurement": "s"}}),
            # --- v3.0.0 (Beta): Vorlauftemperatur nach Bedarf ---
            vol.Optional(
                CONF_FLOW_CONTROL_ENABLED,
                default=bool(cfg.get(CONF_FLOW_CONTROL_ENABLED, DEFAULT_FLOW_CONTROL_ENABLED))
            ): selector.selector({"boolean": {}}),
            vol.Optional(
                CONF_FLOW_CONTROL_TARGET,
                default=cfg.get(CONF_FLOW_CONTROL_TARGET, DEFAULT_FLOW_CONTROL_TARGET)
            ): selector.selector({"select": {"options": ["entity", "opentherm_gw"], "mode": "dropdown"}}),
            _opt_entity(CONF_FLOW_CONTROL_ENTITY, cfg.get(CONF_FLOW_CONTROL_ENTITY, "")): selector.selector(
                {"entity": {"domain": ["number", "input_number", "script"]}}),
            vol.Optional(
                CONF_FLOW_CONTROL_GATEWAY,
                default=str(cfg.get(CONF_FLOW_CONTROL_GATEWAY, "") or "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_FLOW_CONTROL_MODE,
                default=cfg.get(CONF_FLOW_CONTROL_MODE, DEFAULT_FLOW_CONTROL_MODE)
            ): selector.selector({"select": {"options": ["setpoint", "offset"], "mode": "dropdown"}}),
            vol.Optional(
                CONF_FLOW_CONTROL_MIN,
                default=float(cfg.get(CONF_FLOW_CONTROL_MIN, DEFAULT_FLOW_CONTROL_MIN))
            ): selector.selector({"number": {"min": 15, "max": 60, "step": 1, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_FLOW_CONTROL_MAX,
                default=float(cfg.get(CONF_FLOW_CONTROL_MAX, DEFAULT_FLOW_CONTROL_MAX))
            ): selector.selector({"number": {"min": 0, "max": 90, "step": 1, "unit_of_measurement": "°C"}}),
            vol.Optional(
                CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX,
                default=bool(cfg.get(CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX, DEFAULT_MOLD_BOOST_EXCEEDS_PRESET_MAX))
            ): selector.selector({"boolean": {}}),
            # --- Urlaubs-Assistent / Gäste-Modus / Preisprognose ---
            # Plain text (not a date selector) so an empty/unset value round-trips cleanly -
            # the custom panel's own date inputs write the same "YYYY-MM-DD" / "" format.
            vol.Optional(
                CONF_VACATION_START,
                default=cfg.get(CONF_VACATION_START, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_VACATION_END,
                default=cfg.get(CONF_VACATION_END, "")
            ): selector.selector({"text": {}}),
            vol.Optional(
                CONF_VACATION_RETURN_PREHEAT_DAYS,
                default=int(cfg.get(CONF_VACATION_RETURN_PREHEAT_DAYS, DEFAULT_VACATION_RETURN_PREHEAT_DAYS))
            ): selector.selector({
                "number": {"min": 0, "max": 14, "step": 1, "unit_of_measurement": "Tage", "mode": "box"}
            }),
            vol.Optional(
                CONF_GUEST_DURATION_HOURS,
                default=int(cfg.get(CONF_GUEST_DURATION_HOURS, DEFAULT_GUEST_DURATION_HOURS))
            ): selector.selector({
                "number": {"min": 0, "max": 168, "step": 1, "unit_of_measurement": "h", "mode": "box"}
            }),
            vol.Optional(
                CONF_PRICE_FORECAST_ATTRIBUTE,
                default=cfg.get(CONF_PRICE_FORECAST_ATTRIBUTE, DEFAULT_PRICE_FORECAST_ATTRIBUTE)
            ): selector.selector({"text": {}}),
        })
        return self.async_show_form(step_id="global_settings", data_schema=vol.Schema(schema_dict), errors=errors)

    # ------------------------------------------------------------------
    # Heating curve editor
    # ------------------------------------------------------------------

    async def async_step_heating_curve(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Edit the heating curve as a text field (JSON-like)."""
        cfg = dict(self._config_entry.data)
        cfg.update(self._options)
        current_curve = cfg.get(CONF_HEATING_CURVE, {}).get(CONF_CURVE_POINTS, DEFAULT_HEATING_CURVE_FLAT)
        errors: dict = {}

        if user_input is not None:
            # Parse the curve from individual fields (up to 15 points, skip empty)
            try:
                points = []
                for i in range(15):
                    ot_key = f"outdoor_{i}"
                    tt_key = f"target_{i}"
                    ot = user_input.get(ot_key)
                    tt = user_input.get(tt_key)
                    if ot is not None and tt is not None:
                        points.append({
                            "outdoor_temp": float(ot),
                            "target_temp": float(tt),
                        })
                points = sorted(points, key=lambda p: p["outdoor_temp"])
                self._options[CONF_HEATING_CURVE] = {CONF_CURVE_POINTS: points}
                return self.async_create_entry(title="", data=self._options)
            except (ValueError, KeyError):
                errors["base"] = "invalid_curve"

        # Build form with up to 15 curve point rows (show all existing + 2 spares)
        _max_points = min(15, max(7, len(current_curve) + 2))
        schema_dict = {}
        for i in range(_max_points):
            pt = current_curve[i] if i < len(current_curve) else None
            if pt is not None:
                schema_dict[vol.Optional(f"outdoor_{i}", default=float(pt["outdoor_temp"]))] = (
                    selector.selector({"number": {"min": -30, "max": 40, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}})
                )
                schema_dict[vol.Optional(f"target_{i}", default=float(pt["target_temp"]))] = (
                    selector.selector({"number": {"min": 10, "max": 80, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}})
                )
            else:
                schema_dict[vol.Optional(f"outdoor_{i}")] = (
                    selector.selector({"number": {"min": -30, "max": 40, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}})
                )
                schema_dict[vol.Optional(f"target_{i}")] = (
                    selector.selector({"number": {"min": 10, "max": 80, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}})
                )

        return self.async_show_form(
            step_id="heating_curve",
            data_schema=vol.Schema(schema_dict),
            errors=errors,
        )

    # ------------------------------------------------------------------
    # Room management
    # ------------------------------------------------------------------

    async def async_step_add_room(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Add a new room."""
        errors: dict = {}
        if user_input is not None:
            single_valve = user_input.get(CONF_VALVE_ENTITY, "")
            single_window = user_input.get(CONF_WINDOW_SENSOR, "")
            new_room = {
                CONF_ROOM_ID: str(uuid.uuid4())[:8],
                CONF_ROOM_NAME: user_input[CONF_ROOM_NAME],
                CONF_TEMP_SENSOR: user_input.get(CONF_TEMP_SENSOR, ""),
                CONF_TEMP_SENSORS: list(user_input.get(CONF_TEMP_SENSORS, [])),
                CONF_VALVE_ENTITY: single_valve,
                CONF_VALVE_ENTITIES: [single_valve] if single_valve else [],
                CONF_ROOM_OFFSET: float(user_input.get(CONF_ROOM_OFFSET, 0.0)),
                CONF_DEADBAND: float(user_input.get(CONF_DEADBAND, DEFAULT_DEADBAND)),
                CONF_COMFORT_TEMP: float(user_input.get(CONF_COMFORT_TEMP, DEFAULT_COMFORT_TEMP)),
                CONF_AWAY_TEMP_ROOM: float(user_input.get(CONF_AWAY_TEMP_ROOM, DEFAULT_AWAY_TEMP_ROOM)),
                CONF_ECO_OFFSET: float(user_input.get(CONF_ECO_OFFSET, DEFAULT_ECO_OFFSET)),
                CONF_SLEEP_OFFSET: float(user_input.get(CONF_SLEEP_OFFSET, DEFAULT_SLEEP_OFFSET)),
                CONF_AWAY_OFFSET: float(user_input.get(CONF_AWAY_OFFSET, DEFAULT_AWAY_OFFSET)),
                CONF_ECO_MAX_TEMP: float(user_input.get(CONF_ECO_MAX_TEMP, DEFAULT_ECO_MAX_TEMP)),
                CONF_SLEEP_MAX_TEMP: float(user_input.get(CONF_SLEEP_MAX_TEMP, DEFAULT_SLEEP_MAX_TEMP)),
                CONF_AWAY_MAX_TEMP: float(user_input.get(CONF_AWAY_MAX_TEMP, DEFAULT_AWAY_MAX_TEMP)),
                CONF_WINDOW_SENSOR: single_window,
                CONF_WINDOW_SENSORS: [single_window] if single_window else [],
                CONF_MIN_TEMP: float(user_input.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)),
                CONF_MAX_TEMP: float(user_input.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)),
                CONF_ABSOLUTE_MIN_TEMP: float(user_input.get(CONF_ABSOLUTE_MIN_TEMP, DEFAULT_ABSOLUTE_MIN_TEMP)),
                CONF_ROOM_QM: float(user_input.get(CONF_ROOM_QM, DEFAULT_ROOM_QM)),
                CONF_ROOM_PREHEAT_MINUTES: int(user_input.get(CONF_ROOM_PREHEAT_MINUTES, DEFAULT_ROOM_PREHEAT_MINUTES)),
                CONF_WINDOW_REACTION_TIME: int(user_input.get(CONF_WINDOW_REACTION_TIME, DEFAULT_WINDOW_REACTION_TIME)),
                CONF_WINDOW_CLOSE_DELAY: int(user_input.get(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY)),
                CONF_HA_SCHEDULE_OFF_MODE: user_input.get(CONF_HA_SCHEDULE_OFF_MODE, DEFAULT_HA_SCHEDULE_OFF_MODE),
                CONF_HUMIDITY_SENSOR: user_input.get(CONF_HUMIDITY_SENSOR, ""),
                CONF_MOLD_PROTECTION_ENABLED: bool(user_input.get(CONF_MOLD_PROTECTION_ENABLED, DEFAULT_MOLD_PROTECTION_ENABLED)),
                CONF_MOLD_HUMIDITY_THRESHOLD: float(user_input.get(CONF_MOLD_HUMIDITY_THRESHOLD, DEFAULT_MOLD_HUMIDITY_THRESHOLD)),
                CONF_CO2_SENSOR: user_input.get(CONF_CO2_SENSOR, ""),
                CONF_CO2_THRESHOLD_GOOD: int(user_input.get(CONF_CO2_THRESHOLD_GOOD, DEFAULT_CO2_THRESHOLD_GOOD)),
                CONF_CO2_THRESHOLD_BAD: int(user_input.get(CONF_CO2_THRESHOLD_BAD, DEFAULT_CO2_THRESHOLD_BAD)),
                CONF_RADIATOR_KW: float(user_input.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW)),
                CONF_HKV_SENSOR: user_input.get(CONF_HKV_SENSOR, ""),
                CONF_HKV_FACTOR: float(user_input.get(CONF_HKV_FACTOR, DEFAULT_HKV_FACTOR)),
                CONF_BOOST_DEFAULT_DURATION: int(user_input.get(CONF_BOOST_DEFAULT_DURATION, DEFAULT_BOOST_DEFAULT_DURATION)),
                CONF_BOOST_TEMP: float(user_input.get(CONF_BOOST_TEMP, DEFAULT_BOOST_TEMP)),
                CONF_ROOM_PRESENCE_ENTITIES: user_input.get(CONF_ROOM_PRESENCE_ENTITIES, []),
                CONF_TRV_TEMP_WEIGHT: float(user_input.get(CONF_TRV_TEMP_WEIGHT, DEFAULT_TRV_TEMP_WEIGHT)),
                CONF_TRV_TEMP_OFFSET: float(user_input.get(CONF_TRV_TEMP_OFFSET, DEFAULT_TRV_TEMP_OFFSET)),
                CONF_TRV_MIN_SEND_INTERVAL: int(user_input.get(CONF_TRV_MIN_SEND_INTERVAL, DEFAULT_TRV_MIN_SEND_INTERVAL)),
                CONF_TRV_CALIBRATIONS: user_input.get(CONF_TRV_CALIBRATIONS) or {},
                CONF_WINDOW_OPEN_TEMP: float(user_input.get(CONF_WINDOW_OPEN_TEMP, DEFAULT_WINDOW_OPEN_TEMP)),
                CONF_WINDOW_RESTORE_MODE: str(user_input.get(CONF_WINDOW_RESTORE_MODE, DEFAULT_WINDOW_RESTORE_MODE)),
                CONF_WINDOW_TILT_MODE: str(user_input.get(CONF_WINDOW_TILT_MODE, DEFAULT_WINDOW_TILT_MODE)),
                CONF_WINDOW_TILT_OFFSET: float(user_input.get(CONF_WINDOW_TILT_OFFSET, DEFAULT_WINDOW_TILT_OFFSET)),
                CONF_WINDOW_TILT_OPEN_AFTER_MINUTES: int(user_input.get(CONF_WINDOW_TILT_OPEN_AFTER_MINUTES, DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES)),
                CONF_DEWPOINT_GUARD_ENABLED: bool(user_input.get(CONF_DEWPOINT_GUARD_ENABLED, DEFAULT_DEWPOINT_GUARD_ENABLED)),
                CONF_WINDOW_GLAZING: str(user_input.get(CONF_WINDOW_GLAZING, DEFAULT_WINDOW_GLAZING)),
                CONF_DEWPOINT_GUARD_SKIP_SLEEP: bool(user_input.get(CONF_DEWPOINT_GUARD_SKIP_SLEEP, DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP)),
                CONF_DEWPOINT_GUARD_VENTILATE_FIRST: bool(user_input.get(CONF_DEWPOINT_GUARD_VENTILATE_FIRST, DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST)),
                CONF_SHOWER_DETECTION_ENABLED: bool(user_input.get(CONF_SHOWER_DETECTION_ENABLED, DEFAULT_SHOWER_DETECTION_ENABLED)),
                CONF_DIRECT_VALVE_CONTROL: bool(user_input.get(CONF_DIRECT_VALVE_CONTROL, DEFAULT_DIRECT_VALVE_CONTROL)),
                CONF_HEATING_TYPE: user_input.get(CONF_HEATING_TYPE, DEFAULT_HEATING_TYPE),
                CONF_FLOOR_ACTUATORS: list(user_input.get(CONF_FLOOR_ACTUATORS, [])),
                CONF_FLOOR_ACTUATOR_INVERTED: bool(user_input.get(CONF_FLOOR_ACTUATOR_INVERTED, DEFAULT_FLOOR_ACTUATOR_INVERTED)),
                CONF_FLOOR_TEMP_SENSOR: user_input.get(CONF_FLOOR_TEMP_SENSOR, ""),
                CONF_FLOOR_MAX_TEMP: float(user_input.get(CONF_FLOOR_MAX_TEMP, DEFAULT_FLOOR_MAX_TEMP)),
                CONF_FLOOR_CYCLE_MINUTES: int(user_input.get(CONF_FLOOR_CYCLE_MINUTES, DEFAULT_FLOOR_CYCLE_MINUTES)),
                CONF_RADIATOR_FLOW_SENSOR: user_input.get(CONF_RADIATOR_FLOW_SENSOR, ""),
                CONF_RADIATOR_RETURN_SENSOR: user_input.get(CONF_RADIATOR_RETURN_SENSOR, ""),
                CONF_PRESENCE_SENSOR: user_input.get(CONF_PRESENCE_SENSOR, ""),
                CONF_PRESENCE_SENSOR_ON_DELAY: int(user_input.get(CONF_PRESENCE_SENSOR_ON_DELAY, DEFAULT_PRESENCE_SENSOR_ON_DELAY)),
                CONF_PRESENCE_SENSOR_OFF_DELAY: int(user_input.get(CONF_PRESENCE_SENSOR_OFF_DELAY, DEFAULT_PRESENCE_SENSOR_OFF_DELAY)),
                CONF_ROOM_TEMP_THRESHOLD: float(user_input.get(CONF_ROOM_TEMP_THRESHOLD, DEFAULT_ROOM_TEMP_THRESHOLD)),
                CONF_ROOM_IGNORE_HEATING_PERIOD: bool(user_input.get(CONF_ROOM_IGNORE_HEATING_PERIOD, DEFAULT_ROOM_IGNORE_HEATING_PERIOD)),
                CONF_TRV_EXTERNAL_SENSOR_SYNC: bool(user_input.get(CONF_TRV_EXTERNAL_SENSOR_SYNC, DEFAULT_TRV_EXTERNAL_SENSOR_SYNC)),
                CONF_WAKEUP_ENABLED: bool(user_input.get(CONF_WAKEUP_ENABLED, DEFAULT_WAKEUP_ENABLED)),
                CONF_COMFORT_TEMP_ENTITY: user_input.get(CONF_COMFORT_TEMP_ENTITY, ""),
                CONF_ECO_TEMP_ENTITY: user_input.get(CONF_ECO_TEMP_ENTITY, ""),
                CONF_COMFORT_EXTEND_ENTITY: user_input.get(CONF_COMFORT_EXTEND_ENTITY, ""),
                CONF_COMFORT_EXTEND_STATE: user_input.get(CONF_COMFORT_EXTEND_STATE, DEFAULT_COMFORT_EXTEND_STATE),
                CONF_AGGRESSIVE_MODE_ENABLED: bool(user_input.get(CONF_AGGRESSIVE_MODE_ENABLED, DEFAULT_AGGRESSIVE_MODE_ENABLED)),
                CONF_AGGRESSIVE_MODE_RANGE: float(user_input.get(CONF_AGGRESSIVE_MODE_RANGE, DEFAULT_AGGRESSIVE_MODE_RANGE)),
                CONF_AGGRESSIVE_MODE_OFFSET: float(user_input.get(CONF_AGGRESSIVE_MODE_OFFSET, DEFAULT_AGGRESSIVE_MODE_OFFSET)),
                CONF_TEMP_CALIBRATION: float(user_input.get(CONF_TEMP_CALIBRATION, 0.0)),
                CONF_COMFORT_EXTEND_ENTRIES: list(user_input.get(CONF_COMFORT_EXTEND_ENTRIES, [])),
                CONF_SLEEP_TEMP_PROFILE: list(user_input.get(CONF_SLEEP_TEMP_PROFILE, [])),
                CONF_WINDOW_CASCADE_ROOMS: list(user_input.get(CONF_WINDOW_CASCADE_ROOMS, [])),
                CONF_WINDOW_CASCADE_DELAY_MINUTES: int(user_input.get(CONF_WINDOW_CASCADE_DELAY_MINUTES, DEFAULT_WINDOW_CASCADE_DELAY_MINUTES)),
                CONF_WINDOW_CASCADE_OFFSET: float(user_input.get(CONF_WINDOW_CASCADE_OFFSET, DEFAULT_WINDOW_CASCADE_OFFSET)),
                CONF_COVER_ENTITIES: list(user_input.get(CONF_COVER_ENTITIES, [])),
                CONF_WINDOW_ORIENTATION: user_input.get(CONF_WINDOW_ORIENTATION, ""),
                CONF_SOLAR_PASSIVE_HEAT: bool(user_input.get(CONF_SOLAR_PASSIVE_HEAT, DEFAULT_SOLAR_PASSIVE_HEAT)),
                CONF_SOLAR_PASSIVE_COOL: bool(user_input.get(CONF_SOLAR_PASSIVE_COOL, DEFAULT_SOLAR_PASSIVE_COOL)),
                CONF_LUX_SENSOR: user_input.get(CONF_LUX_SENSOR, ""),
                CONF_SOLAR_EVENING_PRIVACY_ENABLED: bool(user_input.get(CONF_SOLAR_EVENING_PRIVACY_ENABLED, DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED)),
                CONF_SOLAR_GLARE_PROTECTION_ENABLED: bool(user_input.get(CONF_SOLAR_GLARE_PROTECTION_ENABLED, DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED)),
                CONF_SCHEDULES: [],
                CONF_HA_SCHEDULES: [],
            }
            rooms = list(self._options.get(CONF_ROOMS, []))
            rooms.append(new_room)
            self._options[CONF_ROOMS] = rooms
            return self.async_create_entry(title="", data=self._options)

        schema = vol.Schema({
            vol.Required(CONF_ROOM_NAME): str,
            vol.Optional(CONF_TEMP_SENSOR, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_TEMP_SENSORS, default=[]): selector.selector({"object": {}}),
            vol.Optional(CONF_VALVE_ENTITY, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_WINDOW_SENSOR, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_ROOM_OFFSET, default=0.0): selector.selector({
                "number": {"min": -5, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "slider"}
            }),
            vol.Optional(CONF_DEADBAND, default=DEFAULT_DEADBAND): selector.selector({
                "number": {"min": 0.1, "max": 2.0, "step": 0.1, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_COMFORT_TEMP, default=DEFAULT_COMFORT_TEMP): selector.selector({
                "number": {"min": 15, "max": 30, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_AWAY_TEMP_ROOM, default=DEFAULT_AWAY_TEMP_ROOM): selector.selector({
                "number": {"min": 10, "max": 22, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ECO_OFFSET, default=DEFAULT_ECO_OFFSET): selector.selector({
                "number": {"min": 0, "max": 8, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ECO_MAX_TEMP, default=DEFAULT_ECO_MAX_TEMP): selector.selector({
                "number": {"min": 14, "max": 26, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_SLEEP_OFFSET, default=DEFAULT_SLEEP_OFFSET): selector.selector({
                "number": {"min": 0, "max": 8, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_SLEEP_MAX_TEMP, default=DEFAULT_SLEEP_MAX_TEMP): selector.selector({
                "number": {"min": 12, "max": 24, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_AWAY_OFFSET, default=DEFAULT_AWAY_OFFSET): selector.selector({
                "number": {"min": 0, "max": 10, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_AWAY_MAX_TEMP, default=DEFAULT_AWAY_MAX_TEMP): selector.selector({
                "number": {"min": 10, "max": 22, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_MIN_TEMP, default=DEFAULT_MIN_TEMP): selector.selector({
                "number": {"min": 5, "max": 15, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_MAX_TEMP, default=DEFAULT_MAX_TEMP): selector.selector({
                "number": {"min": 20, "max": 35, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ABSOLUTE_MIN_TEMP, default=DEFAULT_ABSOLUTE_MIN_TEMP): selector.selector({
                "number": {"min": 5, "max": 25, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_QM, default=DEFAULT_ROOM_QM): selector.selector({
                "number": {"min": 0, "max": 200, "step": 1, "unit_of_measurement": "m²", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_PREHEAT_MINUTES, default=DEFAULT_ROOM_PREHEAT_MINUTES): selector.selector({
                "number": {"min": -1, "max": 120, "step": 1, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_REACTION_TIME, default=DEFAULT_WINDOW_REACTION_TIME): selector.selector({
                "number": {"min": 0, "max": 300, "step": 5, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CLOSE_DELAY, default=DEFAULT_WINDOW_CLOSE_DELAY): selector.selector({
                "number": {"min": 0, "max": 600, "step": 5, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_OPEN_TEMP, default=float(DEFAULT_WINDOW_OPEN_TEMP)): selector.selector({
                "number": {"min": 0, "max": 22, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_RESTORE_MODE, default=DEFAULT_WINDOW_RESTORE_MODE): selector.selector({
                "select": {"options": ["schedule", "previous"]}
            }),
            vol.Optional(CONF_WINDOW_TILT_MODE, default=str(DEFAULT_WINDOW_TILT_MODE)): selector.selector({
                "select": {"options": ["open", "reduce", "ignore"], "translation_key": "window_tilt_mode"}
            }),
            vol.Optional(CONF_WINDOW_TILT_OFFSET, default=float(DEFAULT_WINDOW_TILT_OFFSET)): selector.selector({
                "number": {"min": 0.5, "max": 8, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_TILT_OPEN_AFTER_MINUTES, default=int(DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES)): selector.selector({
                "number": {"min": 0, "max": 240, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_DEWPOINT_GUARD_ENABLED, default=bool(DEFAULT_DEWPOINT_GUARD_ENABLED)): selector.selector({"boolean": {}}),
            vol.Optional(CONF_WINDOW_GLAZING, default=str(DEFAULT_WINDOW_GLAZING)): selector.selector({
                "select": {"options": ["triple", "double", "old_double", "single"], "translation_key": "window_glazing"}
            }),
            vol.Optional(CONF_DEWPOINT_GUARD_SKIP_SLEEP, default=bool(DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP)): selector.selector({"boolean": {}}),
            vol.Optional(CONF_DEWPOINT_GUARD_VENTILATE_FIRST, default=bool(DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST)): selector.selector({"boolean": {}}),
            vol.Optional(CONF_SHOWER_DETECTION_ENABLED, default=bool(DEFAULT_SHOWER_DETECTION_ENABLED)): selector.selector({"boolean": {}}),
            vol.Optional(CONF_DIRECT_VALVE_CONTROL, default=bool(DEFAULT_DIRECT_VALVE_CONTROL)): selector.selector({"boolean": {}}),
            vol.Optional(CONF_HEATING_TYPE, default=DEFAULT_HEATING_TYPE): selector.selector({
                "select": {"options": list(HEATING_TYPES), "translation_key": "heating_type"}
            }),
            vol.Optional(CONF_FLOOR_ACTUATORS, default=[]): selector.selector({
                "entity": {"domain": ["switch", "valve", "input_boolean"], "multiple": True}
            }),
            vol.Optional(CONF_FLOOR_ACTUATOR_INVERTED, default=bool(DEFAULT_FLOOR_ACTUATOR_INVERTED)): selector.selector({"boolean": {}}),
            _opt_entity(CONF_FLOOR_TEMP_SENSOR, ""): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(CONF_FLOOR_MAX_TEMP, default=float(DEFAULT_FLOOR_MAX_TEMP)): selector.selector({
                "number": {"min": 0, "max": 60, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_FLOOR_CYCLE_MINUTES, default=DEFAULT_FLOOR_CYCLE_MINUTES): selector.selector({
                "number": {"min": 10, "max": 60, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CASCADE_DELAY_MINUTES, default=DEFAULT_WINDOW_CASCADE_DELAY_MINUTES): selector.selector({
                "number": {"min": 5, "max": 120, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CASCADE_OFFSET, default=float(DEFAULT_WINDOW_CASCADE_OFFSET)): selector.selector({
                "number": {"min": 0.5, "max": 10, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CASCADE_ROOMS, default=[]): selector.selector({
                "select": {
                    "multiple": True,
                    "custom_value": True,
                    "options": [
                        {"label": r.get(CONF_ROOM_NAME, r.get(CONF_ROOM_ID, "")), "value": r.get(CONF_ROOM_ID, "")}
                        for r in self._options.get(CONF_ROOMS, [])
                    ],
                }
            }),
            # --- Roadmap 2.1: Passive Solar Heating/Shading via Rollosteuerung (per room) ---
            vol.Optional(CONF_COVER_ENTITIES, default=[]): selector.selector({
                "entity": {"domain": "cover", "multiple": True}
            }),
            vol.Optional(CONF_WINDOW_ORIENTATION, default=""): selector.selector({
                "select": {"options": ["", "N", "NE", "E", "SE", "S", "SW", "W", "NW"]}
            }),
            vol.Optional(CONF_SOLAR_PASSIVE_HEAT, default=DEFAULT_SOLAR_PASSIVE_HEAT): selector.selector({"boolean": {}}),
            vol.Optional(CONF_SOLAR_PASSIVE_COOL, default=DEFAULT_SOLAR_PASSIVE_COOL): selector.selector({"boolean": {}}),
            _opt_entity(CONF_LUX_SENSOR, ""): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(CONF_SOLAR_EVENING_PRIVACY_ENABLED, default=DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED): selector.selector({"boolean": {}}),
            vol.Optional(CONF_SOLAR_GLARE_PROTECTION_ENABLED, default=DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED): selector.selector({"boolean": {}}),
            vol.Optional(CONF_HA_SCHEDULE_OFF_MODE, default=DEFAULT_HA_SCHEDULE_OFF_MODE): selector.selector({
                "select": {"options": ["eco", "sleep", "away"]}
            }),
            vol.Optional(CONF_HUMIDITY_SENSOR, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_MOLD_PROTECTION_ENABLED, default=DEFAULT_MOLD_PROTECTION_ENABLED): selector.selector({"boolean": {}}),
            vol.Optional(CONF_MOLD_HUMIDITY_THRESHOLD, default=DEFAULT_MOLD_HUMIDITY_THRESHOLD): selector.selector({
                "number": {"min": 50, "max": 95, "step": 1, "unit_of_measurement": "%", "mode": "box"}
            }),
            vol.Optional(CONF_CO2_SENSOR, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_CO2_THRESHOLD_GOOD, default=DEFAULT_CO2_THRESHOLD_GOOD): selector.selector({
                "number": {"min": 400, "max": 1000, "step": 50, "unit_of_measurement": "ppm", "mode": "box"}
            }),
            vol.Optional(CONF_CO2_THRESHOLD_BAD, default=DEFAULT_CO2_THRESHOLD_BAD): selector.selector({
                "number": {"min": 800, "max": 2000, "step": 50, "unit_of_measurement": "ppm", "mode": "box"}
            }),
            vol.Optional(CONF_RADIATOR_KW, default=DEFAULT_RADIATOR_KW): selector.selector({
                "number": {"min": 0.1, "max": 10, "step": 0.1, "unit_of_measurement": "kW", "mode": "box"}
            }),
            _opt_entity(CONF_RADIATOR_FLOW_SENSOR, ""): selector.selector({"entity": {"domain": "sensor"}}),
            _opt_entity(CONF_RADIATOR_RETURN_SENSOR, ""): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(CONF_HKV_SENSOR, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_HKV_FACTOR, default=DEFAULT_HKV_FACTOR): selector.selector({
                "number": {"min": 0.01, "max": 1.0, "step": 0.001, "unit_of_measurement": "kWh/Einheit", "mode": "box"}
            }),
            vol.Optional(CONF_BOOST_DEFAULT_DURATION, default=DEFAULT_BOOST_DEFAULT_DURATION): selector.selector({
                "number": {"min": 5, "max": 480, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_BOOST_TEMP, default=float(DEFAULT_BOOST_TEMP)): selector.selector({
                "number": {"min": 0, "max": 30, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_TRV_TEMP_WEIGHT, default=DEFAULT_TRV_TEMP_WEIGHT): selector.selector({
                "number": {"min": 0.0, "max": 0.5, "step": 0.05, "mode": "box"}
            }),
            vol.Optional(CONF_TRV_TEMP_OFFSET, default=DEFAULT_TRV_TEMP_OFFSET): selector.selector({
                "number": {"min": -10, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_TRV_MIN_SEND_INTERVAL, default=DEFAULT_TRV_MIN_SEND_INTERVAL): selector.selector({
                "number": {"min": 0, "max": 1800, "step": 60, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_TRV_CALIBRATIONS, default={}): selector.selector({"object": {}}),
            vol.Optional(CONF_ROOM_PRESENCE_ENTITIES, default=[]): selector.selector({
                "entity": {"domain": ["person", "device_tracker", "input_boolean", "binary_sensor"], "multiple": True}
            }),
            _opt_entity(CONF_PRESENCE_SENSOR, ""): selector.selector({
                "entity": {"domain": ["binary_sensor"]}
            }),
            vol.Optional(CONF_PRESENCE_SENSOR_ON_DELAY, default=int(DEFAULT_PRESENCE_SENSOR_ON_DELAY)): selector.selector({
                "number": {"min": 0, "max": 3600, "step": 30, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_PRESENCE_SENSOR_OFF_DELAY, default=int(DEFAULT_PRESENCE_SENSOR_OFF_DELAY)): selector.selector({
                "number": {"min": 0, "max": 3600, "step": 30, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_TEMP_THRESHOLD, default=DEFAULT_ROOM_TEMP_THRESHOLD): selector.selector({
                "number": {"min": 0, "max": 25, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_IGNORE_HEATING_PERIOD, default=DEFAULT_ROOM_IGNORE_HEATING_PERIOD): selector.selector({"boolean": {}}),
            vol.Optional(CONF_TRV_EXTERNAL_SENSOR_SYNC, default=DEFAULT_TRV_EXTERNAL_SENSOR_SYNC): selector.selector({"boolean": {}}),
            vol.Optional(CONF_WAKEUP_ENABLED, default=DEFAULT_WAKEUP_ENABLED): selector.selector({"boolean": {}}),
            vol.Optional(CONF_COMFORT_TEMP_ENTITY, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_ECO_TEMP_ENTITY, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_COMFORT_EXTEND_ENTITY, default=""): selector.selector({"text": {}}),
            vol.Optional(CONF_COMFORT_EXTEND_STATE, default=DEFAULT_COMFORT_EXTEND_STATE): selector.selector({"text": {}}),
            # Multi-entry variants of the two fields above and the sleep-temperature-profile
            # curve are lists of objects - no single-value selector fits, so expose them as a
            # raw YAML/JSON object editor (same pattern as CONF_TRV_CALIBRATIONS below). The
            # custom panel's dedicated row editors remain the friendlier way to edit these.
            vol.Optional(CONF_COMFORT_EXTEND_ENTRIES, default=[]): selector.selector({"object": {}}),
            vol.Optional(CONF_SLEEP_TEMP_PROFILE, default=[]): selector.selector({"object": {}}),
            vol.Optional(CONF_AGGRESSIVE_MODE_ENABLED, default=DEFAULT_AGGRESSIVE_MODE_ENABLED): selector.selector({"boolean": {}}),
            vol.Optional(CONF_AGGRESSIVE_MODE_RANGE, default=float(DEFAULT_AGGRESSIVE_MODE_RANGE)): selector.selector({
                "number": {"min": 0.5, "max": 5.0, "step": 0.5, "unit_of_measurement": "°C", "mode": "slider"}
            }),
            vol.Optional(CONF_AGGRESSIVE_MODE_OFFSET, default=float(DEFAULT_AGGRESSIVE_MODE_OFFSET)): selector.selector({
                "number": {"min": 0.5, "max": 8.0, "step": 0.5, "unit_of_measurement": "°C", "mode": "slider"}
            }),
            vol.Optional(CONF_TEMP_CALIBRATION, default=0.0): selector.selector({
                "number": {"min": -5.0, "max": 5.0, "step": 0.1, "unit_of_measurement": "°C", "mode": "box"}
            }),
        })
        return self.async_show_form(
            step_id="add_room",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_edit_room(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Select which room to edit."""
        rooms = self._options.get(CONF_ROOMS, [])
        if not rooms:
            return self.async_abort(reason="no_rooms")

        room_options = {r[CONF_ROOM_ID]: r.get(CONF_ROOM_NAME, r[CONF_ROOM_ID]) for r in rooms}

        if user_input is not None:
            self._selected_room_id = user_input["room_id"]
            return await self.async_step_edit_room_details()

        schema = vol.Schema({
            vol.Required("room_id"): vol.In(room_options)
        })
        return self.async_show_form(step_id="edit_room", data_schema=schema)

    async def async_step_edit_room_details(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Edit the selected room's details."""
        rooms = list(self._options.get(CONF_ROOMS, []))
        room = next((r for r in rooms if r[CONF_ROOM_ID] == self._selected_room_id), None)
        if room is None:
            return self.async_abort(reason="room_not_found")

        if user_input is not None:
            for key in _ENTITY_KEYS_ROOM:  # cleared entity field = key missing
                user_input.setdefault(key, "")
            updated_room = {**room, **user_input}
            for i, r in enumerate(rooms):
                if r[CONF_ROOM_ID] == self._selected_room_id:
                    rooms[i] = updated_room
                    break
            self._options[CONF_ROOMS] = rooms
            return self.async_create_entry(title="", data=self._options)

        schema = vol.Schema({
            vol.Optional(CONF_ROOM_NAME, default=room.get(CONF_ROOM_NAME, "")): str,
            vol.Optional(CONF_TEMP_SENSOR, default=room.get(CONF_TEMP_SENSOR, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_TEMP_SENSORS, default=room.get(CONF_TEMP_SENSORS, [])): selector.selector({"object": {}}),
            vol.Optional(CONF_VALVE_ENTITY, default=room.get(CONF_VALVE_ENTITY, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_WINDOW_SENSOR, default=room.get(CONF_WINDOW_SENSOR, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_ROOM_OFFSET, default=float(room.get(CONF_ROOM_OFFSET, 0.0))): selector.selector({
                "number": {"min": -5, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "slider"}
            }),
            vol.Optional(CONF_DEADBAND, default=float(room.get(CONF_DEADBAND, DEFAULT_DEADBAND))): selector.selector({
                "number": {"min": 0.1, "max": 2.0, "step": 0.1, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_COMFORT_TEMP, default=float(room.get(CONF_COMFORT_TEMP, DEFAULT_COMFORT_TEMP))): selector.selector({
                "number": {"min": 15, "max": 30, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_AWAY_TEMP_ROOM, default=float(room.get(CONF_AWAY_TEMP_ROOM, DEFAULT_AWAY_TEMP_ROOM))): selector.selector({
                "number": {"min": 10, "max": 22, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ECO_OFFSET, default=float(room.get(CONF_ECO_OFFSET, DEFAULT_ECO_OFFSET))): selector.selector({
                "number": {"min": 0, "max": 8, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ECO_MAX_TEMP, default=float(room.get(CONF_ECO_MAX_TEMP, DEFAULT_ECO_MAX_TEMP))): selector.selector({
                "number": {"min": 14, "max": 26, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_SLEEP_OFFSET, default=float(room.get(CONF_SLEEP_OFFSET, DEFAULT_SLEEP_OFFSET))): selector.selector({
                "number": {"min": 0, "max": 8, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_SLEEP_MAX_TEMP, default=float(room.get(CONF_SLEEP_MAX_TEMP, DEFAULT_SLEEP_MAX_TEMP))): selector.selector({
                "number": {"min": 12, "max": 24, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_AWAY_OFFSET, default=float(room.get(CONF_AWAY_OFFSET, DEFAULT_AWAY_OFFSET))): selector.selector({
                "number": {"min": 0, "max": 10, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_AWAY_MAX_TEMP, default=float(room.get(CONF_AWAY_MAX_TEMP, DEFAULT_AWAY_MAX_TEMP))): selector.selector({
                "number": {"min": 10, "max": 22, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_MIN_TEMP, default=float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))): selector.selector({
                "number": {"min": 5, "max": 15, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_MAX_TEMP, default=float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))): selector.selector({
                "number": {"min": 20, "max": 35, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ABSOLUTE_MIN_TEMP, default=float(room.get(CONF_ABSOLUTE_MIN_TEMP, DEFAULT_ABSOLUTE_MIN_TEMP))): selector.selector({
                "number": {"min": 5, "max": 25, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_QM, default=float(room.get(CONF_ROOM_QM, DEFAULT_ROOM_QM))): selector.selector({
                "number": {"min": 0, "max": 200, "step": 1, "unit_of_measurement": "m²", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_PREHEAT_MINUTES, default=int(room.get(CONF_ROOM_PREHEAT_MINUTES, DEFAULT_ROOM_PREHEAT_MINUTES))): selector.selector({
                "number": {"min": -1, "max": 120, "step": 1, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_REACTION_TIME, default=int(room.get(CONF_WINDOW_REACTION_TIME, DEFAULT_WINDOW_REACTION_TIME))): selector.selector({
                "number": {"min": 0, "max": 300, "step": 5, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CLOSE_DELAY, default=int(room.get(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY))): selector.selector({
                "number": {"min": 0, "max": 600, "step": 5, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_OPEN_TEMP, default=float(room.get(CONF_WINDOW_OPEN_TEMP, DEFAULT_WINDOW_OPEN_TEMP))): selector.selector({
                "number": {"min": 0, "max": 22, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_RESTORE_MODE, default=str(room.get(CONF_WINDOW_RESTORE_MODE, DEFAULT_WINDOW_RESTORE_MODE))): selector.selector({
                "select": {"options": ["schedule", "previous"]}
            }),
            vol.Optional(CONF_WINDOW_TILT_MODE, default=str(room.get(CONF_WINDOW_TILT_MODE, DEFAULT_WINDOW_TILT_MODE))): selector.selector({
                "select": {"options": ["open", "reduce", "ignore"], "translation_key": "window_tilt_mode"}
            }),
            vol.Optional(CONF_WINDOW_TILT_OFFSET, default=float(room.get(CONF_WINDOW_TILT_OFFSET, DEFAULT_WINDOW_TILT_OFFSET))): selector.selector({
                "number": {"min": 0.5, "max": 8, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_TILT_OPEN_AFTER_MINUTES, default=int(room.get(CONF_WINDOW_TILT_OPEN_AFTER_MINUTES, DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES))): selector.selector({
                "number": {"min": 0, "max": 240, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_DEWPOINT_GUARD_ENABLED, default=bool(room.get(CONF_DEWPOINT_GUARD_ENABLED, DEFAULT_DEWPOINT_GUARD_ENABLED))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_WINDOW_GLAZING, default=str(room.get(CONF_WINDOW_GLAZING, DEFAULT_WINDOW_GLAZING))): selector.selector({
                "select": {"options": ["triple", "double", "old_double", "single"], "translation_key": "window_glazing"}
            }),
            vol.Optional(CONF_DEWPOINT_GUARD_SKIP_SLEEP, default=bool(room.get(CONF_DEWPOINT_GUARD_SKIP_SLEEP, DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_DEWPOINT_GUARD_VENTILATE_FIRST, default=bool(room.get(CONF_DEWPOINT_GUARD_VENTILATE_FIRST, DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_SHOWER_DETECTION_ENABLED, default=bool(room.get(CONF_SHOWER_DETECTION_ENABLED, DEFAULT_SHOWER_DETECTION_ENABLED))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_DIRECT_VALVE_CONTROL, default=bool(room.get(CONF_DIRECT_VALVE_CONTROL, DEFAULT_DIRECT_VALVE_CONTROL))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_HEATING_TYPE, default=room.get(CONF_HEATING_TYPE) if room.get(CONF_HEATING_TYPE) in HEATING_TYPES else DEFAULT_HEATING_TYPE): selector.selector({
                "select": {"options": list(HEATING_TYPES), "translation_key": "heating_type"}
            }),
            vol.Optional(CONF_FLOOR_ACTUATORS, default=list(room.get(CONF_FLOOR_ACTUATORS) or [])): selector.selector({
                "entity": {"domain": ["switch", "valve", "input_boolean"], "multiple": True}
            }),
            vol.Optional(CONF_FLOOR_ACTUATOR_INVERTED, default=bool(room.get(CONF_FLOOR_ACTUATOR_INVERTED, DEFAULT_FLOOR_ACTUATOR_INVERTED))): selector.selector({"boolean": {}}),
            _opt_entity(CONF_FLOOR_TEMP_SENSOR, room.get(CONF_FLOOR_TEMP_SENSOR, "")): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(CONF_FLOOR_MAX_TEMP, default=float(room.get(CONF_FLOOR_MAX_TEMP, DEFAULT_FLOOR_MAX_TEMP))): selector.selector({
                "number": {"min": 0, "max": 60, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_FLOOR_CYCLE_MINUTES, default=int(room.get(CONF_FLOOR_CYCLE_MINUTES, DEFAULT_FLOOR_CYCLE_MINUTES))): selector.selector({
                "number": {"min": 10, "max": 60, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CASCADE_DELAY_MINUTES, default=int(room.get(CONF_WINDOW_CASCADE_DELAY_MINUTES, DEFAULT_WINDOW_CASCADE_DELAY_MINUTES))): selector.selector({
                "number": {"min": 5, "max": 120, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CASCADE_OFFSET, default=float(room.get(CONF_WINDOW_CASCADE_OFFSET, DEFAULT_WINDOW_CASCADE_OFFSET))): selector.selector({
                "number": {"min": 0.5, "max": 10, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_WINDOW_CASCADE_ROOMS, default=list(room.get(CONF_WINDOW_CASCADE_ROOMS, []))): selector.selector({
                "select": {
                    "multiple": True,
                    "custom_value": True,
                    "options": [
                        {"label": r.get(CONF_ROOM_NAME, r.get(CONF_ROOM_ID, "")), "value": r.get(CONF_ROOM_ID, "")}
                        for r in self._options.get(CONF_ROOMS, [])
                        if r.get(CONF_ROOM_ID) != self._selected_room_id
                    ],
                }
            }),
            vol.Optional(CONF_COVER_ENTITIES, default=list(room.get(CONF_COVER_ENTITIES, []))): selector.selector({
                "entity": {"domain": "cover", "multiple": True}
            }),
            vol.Optional(CONF_WINDOW_ORIENTATION, default=room.get(CONF_WINDOW_ORIENTATION, "")): selector.selector({
                "select": {"options": ["", "N", "NE", "E", "SE", "S", "SW", "W", "NW"]}
            }),
            vol.Optional(CONF_SOLAR_PASSIVE_HEAT, default=bool(room.get(CONF_SOLAR_PASSIVE_HEAT, DEFAULT_SOLAR_PASSIVE_HEAT))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_SOLAR_PASSIVE_COOL, default=bool(room.get(CONF_SOLAR_PASSIVE_COOL, DEFAULT_SOLAR_PASSIVE_COOL))): selector.selector({"boolean": {}}),
            _opt_entity(CONF_LUX_SENSOR, room.get(CONF_LUX_SENSOR, "")): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(CONF_SOLAR_EVENING_PRIVACY_ENABLED, default=bool(room.get(CONF_SOLAR_EVENING_PRIVACY_ENABLED, DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_SOLAR_GLARE_PROTECTION_ENABLED, default=bool(room.get(CONF_SOLAR_GLARE_PROTECTION_ENABLED, DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_HA_SCHEDULE_OFF_MODE, default=room.get(CONF_HA_SCHEDULE_OFF_MODE, DEFAULT_HA_SCHEDULE_OFF_MODE)): selector.selector({
                "select": {"options": ["eco", "sleep", "away"]}
            }),
            vol.Optional(CONF_HUMIDITY_SENSOR, default=room.get(CONF_HUMIDITY_SENSOR, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_MOLD_PROTECTION_ENABLED, default=bool(room.get(CONF_MOLD_PROTECTION_ENABLED, DEFAULT_MOLD_PROTECTION_ENABLED))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_MOLD_HUMIDITY_THRESHOLD, default=float(room.get(CONF_MOLD_HUMIDITY_THRESHOLD, DEFAULT_MOLD_HUMIDITY_THRESHOLD))): selector.selector({
                "number": {"min": 50, "max": 95, "step": 1, "unit_of_measurement": "%", "mode": "box"}
            }),
            vol.Optional(CONF_CO2_SENSOR, default=room.get(CONF_CO2_SENSOR, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_CO2_THRESHOLD_GOOD, default=int(room.get(CONF_CO2_THRESHOLD_GOOD, DEFAULT_CO2_THRESHOLD_GOOD))): selector.selector({
                "number": {"min": 400, "max": 1000, "step": 50, "unit_of_measurement": "ppm", "mode": "box"}
            }),
            vol.Optional(CONF_CO2_THRESHOLD_BAD, default=int(room.get(CONF_CO2_THRESHOLD_BAD, DEFAULT_CO2_THRESHOLD_BAD))): selector.selector({
                "number": {"min": 800, "max": 2000, "step": 50, "unit_of_measurement": "ppm", "mode": "box"}
            }),
            vol.Optional(CONF_RADIATOR_KW, default=float(room.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW))): selector.selector({
                "number": {"min": 0.1, "max": 10, "step": 0.1, "unit_of_measurement": "kW", "mode": "box"}
            }),
            _opt_entity(CONF_RADIATOR_FLOW_SENSOR, room.get(CONF_RADIATOR_FLOW_SENSOR, "")): selector.selector({"entity": {"domain": "sensor"}}),
            _opt_entity(CONF_RADIATOR_RETURN_SENSOR, room.get(CONF_RADIATOR_RETURN_SENSOR, "")): selector.selector({"entity": {"domain": "sensor"}}),
            vol.Optional(CONF_HKV_SENSOR, default=room.get(CONF_HKV_SENSOR, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_HKV_FACTOR, default=float(room.get(CONF_HKV_FACTOR, DEFAULT_HKV_FACTOR))): selector.selector({
                "number": {"min": 0.01, "max": 1.0, "step": 0.001, "unit_of_measurement": "kWh/Einheit", "mode": "box"}
            }),
            vol.Optional(CONF_BOOST_DEFAULT_DURATION, default=int(room.get(CONF_BOOST_DEFAULT_DURATION, DEFAULT_BOOST_DEFAULT_DURATION))): selector.selector({
                "number": {"min": 5, "max": 480, "step": 5, "unit_of_measurement": "min", "mode": "box"}
            }),
            vol.Optional(CONF_BOOST_TEMP, default=float(room.get(CONF_BOOST_TEMP, DEFAULT_BOOST_TEMP))): selector.selector({
                "number": {"min": 0, "max": 30, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_TRV_TEMP_WEIGHT, default=float(room.get(CONF_TRV_TEMP_WEIGHT, DEFAULT_TRV_TEMP_WEIGHT))): selector.selector({
                "number": {"min": 0.0, "max": 0.5, "step": 0.05, "mode": "box"}
            }),
            vol.Optional(CONF_TRV_TEMP_OFFSET, default=float(room.get(CONF_TRV_TEMP_OFFSET, DEFAULT_TRV_TEMP_OFFSET))): selector.selector({
                "number": {"min": -10, "max": 5, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_TRV_MIN_SEND_INTERVAL, default=int(room.get(CONF_TRV_MIN_SEND_INTERVAL, DEFAULT_TRV_MIN_SEND_INTERVAL))): selector.selector({
                "number": {"min": 0, "max": 1800, "step": 60, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_TRV_CALIBRATIONS, default=room.get(CONF_TRV_CALIBRATIONS) or {}): selector.selector({"object": {}}),
            vol.Optional(CONF_ROOM_PRESENCE_ENTITIES, default=room.get(CONF_ROOM_PRESENCE_ENTITIES, [])): selector.selector({
                "entity": {"domain": ["person", "device_tracker", "input_boolean", "binary_sensor"], "multiple": True}
            }),
            _opt_entity(CONF_PRESENCE_SENSOR, room.get(CONF_PRESENCE_SENSOR, "")): selector.selector({
                "entity": {"domain": ["binary_sensor"]}
            }),
            vol.Optional(CONF_PRESENCE_SENSOR_ON_DELAY, default=int(room.get(CONF_PRESENCE_SENSOR_ON_DELAY, DEFAULT_PRESENCE_SENSOR_ON_DELAY))): selector.selector({
                "number": {"min": 0, "max": 3600, "step": 30, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_PRESENCE_SENSOR_OFF_DELAY, default=int(room.get(CONF_PRESENCE_SENSOR_OFF_DELAY, DEFAULT_PRESENCE_SENSOR_OFF_DELAY))): selector.selector({
                "number": {"min": 0, "max": 3600, "step": 30, "unit_of_measurement": "s", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_TEMP_THRESHOLD, default=float(room.get(CONF_ROOM_TEMP_THRESHOLD, DEFAULT_ROOM_TEMP_THRESHOLD))): selector.selector({
                "number": {"min": 0, "max": 25, "step": 0.5, "unit_of_measurement": "°C", "mode": "box"}
            }),
            vol.Optional(CONF_ROOM_IGNORE_HEATING_PERIOD, default=bool(room.get(CONF_ROOM_IGNORE_HEATING_PERIOD, DEFAULT_ROOM_IGNORE_HEATING_PERIOD))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_TRV_EXTERNAL_SENSOR_SYNC, default=bool(room.get(CONF_TRV_EXTERNAL_SENSOR_SYNC, DEFAULT_TRV_EXTERNAL_SENSOR_SYNC))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_WAKEUP_ENABLED, default=bool(room.get(CONF_WAKEUP_ENABLED, DEFAULT_WAKEUP_ENABLED))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_COMFORT_TEMP_ENTITY, default=room.get(CONF_COMFORT_TEMP_ENTITY, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_ECO_TEMP_ENTITY, default=room.get(CONF_ECO_TEMP_ENTITY, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_COMFORT_EXTEND_ENTITY, default=room.get(CONF_COMFORT_EXTEND_ENTITY, "")): selector.selector({"text": {}}),
            vol.Optional(CONF_COMFORT_EXTEND_STATE, default=room.get(CONF_COMFORT_EXTEND_STATE, DEFAULT_COMFORT_EXTEND_STATE)): selector.selector({"text": {}}),
            vol.Optional(CONF_COMFORT_EXTEND_ENTRIES, default=room.get(CONF_COMFORT_EXTEND_ENTRIES, [])): selector.selector({"object": {}}),
            vol.Optional(CONF_SLEEP_TEMP_PROFILE, default=room.get(CONF_SLEEP_TEMP_PROFILE, [])): selector.selector({"object": {}}),
            vol.Optional(CONF_AGGRESSIVE_MODE_ENABLED, default=bool(room.get(CONF_AGGRESSIVE_MODE_ENABLED, DEFAULT_AGGRESSIVE_MODE_ENABLED))): selector.selector({"boolean": {}}),
            vol.Optional(CONF_AGGRESSIVE_MODE_RANGE, default=float(room.get(CONF_AGGRESSIVE_MODE_RANGE, DEFAULT_AGGRESSIVE_MODE_RANGE))): selector.selector({
                "number": {"min": 0.5, "max": 5.0, "step": 0.5, "unit_of_measurement": "°C", "mode": "slider"}
            }),
            vol.Optional(CONF_AGGRESSIVE_MODE_OFFSET, default=float(room.get(CONF_AGGRESSIVE_MODE_OFFSET, DEFAULT_AGGRESSIVE_MODE_OFFSET))): selector.selector({
                "number": {"min": 0.5, "max": 8.0, "step": 0.5, "unit_of_measurement": "°C", "mode": "slider"}
            }),
            vol.Optional(CONF_TEMP_CALIBRATION, default=float(room.get(CONF_TEMP_CALIBRATION, 0.0))): selector.selector({
                "number": {"min": -5.0, "max": 5.0, "step": 0.1, "unit_of_measurement": "°C", "mode": "box"}
            }),
        })
        return self.async_show_form(step_id="edit_room_details", data_schema=schema)

    async def async_step_remove_room(
        self, user_input: Optional[dict[str, Any]] = None
    ) -> config_entries.FlowResult:
        """Remove a room."""
        rooms = self._options.get(CONF_ROOMS, [])
        if not rooms:
            return self.async_abort(reason="no_rooms")

        room_options = {r[CONF_ROOM_ID]: r.get(CONF_ROOM_NAME, r[CONF_ROOM_ID]) for r in rooms}

        if user_input is not None:
            room_id = user_input["room_id"]
            self._options[CONF_ROOMS] = [r for r in rooms if r[CONF_ROOM_ID] != room_id]
            return self.async_create_entry(title="", data=self._options)

        schema = vol.Schema({
            vol.Required("room_id"): vol.In(room_options)
        })
        return self.async_show_form(step_id="remove_room", data_schema=schema)
