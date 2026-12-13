"""Intelligent Heating Control - Home Assistant Integration."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, Unauthorized

from .heating_curve import same_curve
from . import push as push_mod
from .const import (
    CONF_CURVE_POINTS,
    CONF_GROUPS,
    CONF_HEATING_CURVE,
    DEFAULT_HEATING_CURVE,
    DEFAULT_HEATING_CURVE_FLAT,
    CONF_UPGRADE_NOTICE,
    UPGRADE_NOTICE_VERSION,
    SERVICE_UPGRADE_REPORT,
    SERVICE_DISMISS_UPGRADE_NOTICE,
    SERVICE_PUSH_TEST,
    SERVICE_HEAT_CHECK_REPORT,
    SERVICE_ASK,
    CONF_PUSH_TARGETS,
    CONF_PUSH_KINDS,
    CONF_PUSH_QUIET_START,
    CONF_PUSH_QUIET_END,
    SERVICE_COPY_SCHEDULE,
    SERVICE_APPLY_SCHEDULE_SUGGESTION,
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
    PLATFORMS,
    PANEL_URL,
    PANEL_TITLE,
    PANEL_ICON,
    SERVICE_ADD_ROOM,
    SERVICE_ADD_ROOMS,
    SERVICE_REMOVE_ROOM,
    SERVICE_UPDATE_ROOM,
    SERVICE_UPDATE_GLOBAL_SETTINGS,
    SERVICE_SET_ROOM_MODE,
    SERVICE_SET_SYSTEM_MODE,
    SERVICE_BOOST_ROOM,
    SERVICE_RELOAD,
    SERVICE_EXPORT_CONFIG,
    SERVICE_IMPORT_CONFIG,
    SERVICE_ACTIVATE_GUEST_MODE,
    SERVICE_DEACTIVATE_GUEST_MODE,
    SERVICE_RESET_STATS,
    # Backlog 2026-11-02 – Kindersicherung: globaler Reset-Button/Service
    SERVICE_RESET_ALL_ROOMS,
    SERVICE_FEEL,
    SERVICE_RESET_COMFORT_LEARNING,
    CONF_TRV_EXTERNAL_SENSOR_SYNC,
    DEFAULT_TRV_EXTERNAL_SENSOR_SYNC,
    CONF_WAKEUP_ENABLED,
    DEFAULT_WAKEUP_ENABLED,
    # v1.7 – Heizgruppen
    SERVICE_ADD_GROUP,
    SERVICE_REMOVE_GROUP,
    SERVICE_UPDATE_GROUP,
    SERVICE_SET_GROUP_MODE,
    CONF_GROUP_ID,
    CONF_GROUP_NAME,
    CONF_GROUP_ROOMS,
    CONF_ROOM_ID,
    CONF_ROOMS,
    CONF_ROOM_NAME,
    CONF_TEMP_SENSOR,
    CONF_TEMP_SENSORS,
    CONF_VALVE_ENTITY,
    CONF_ROOM_OFFSET,
    CONF_DEADBAND,
    CONF_SCHEDULES,
    CONF_WINDOW_SENSOR,
    CONF_WINDOW_SENSORS,
    CONF_VALVE_ENTITIES,
    CONF_COMFORT_TEMP,
    CONF_AWAY_TEMP_ROOM,
    CONF_MIN_TEMP,
    CONF_MAX_TEMP,
    DEFAULT_DEADBAND,
    DEFAULT_COMFORT_TEMP,
    DEFAULT_AWAY_TEMP_ROOM,
    DEFAULT_MIN_TEMP,
    DEFAULT_MAX_TEMP,
    ROOM_MODES,
    SYSTEM_MODES,
    CONF_SHOW_PANEL,
    CONF_HA_SCHEDULES,
    CONF_HUMIDITY_SENSOR,
    CONF_MOLD_PROTECTION_ENABLED,
    DEFAULT_MOLD_PROTECTION_ENABLED,
    CONF_CO2_SENSOR,
    CONF_CO2_THRESHOLD_GOOD,
    CONF_CO2_THRESHOLD_BAD,
    DEFAULT_CO2_THRESHOLD_GOOD,
    DEFAULT_CO2_THRESHOLD_BAD,
    CONF_RADIATOR_KW,
    CONF_HKV_SENSOR,
    CONF_HKV_FACTOR,
    DEFAULT_RADIATOR_KW,
    DEFAULT_HKV_FACTOR,
    CONF_ECO_OFFSET,
    CONF_SLEEP_OFFSET,
    CONF_AWAY_OFFSET,
    CONF_ECO_MAX_TEMP,
    CONF_SLEEP_MAX_TEMP,
    CONF_SLEEP_TEMP_PROFILE,
    CONF_AWAY_MAX_TEMP,
    CONF_HA_SCHEDULE_OFF_MODE,
    DEFAULT_ECO_OFFSET,
    DEFAULT_SLEEP_OFFSET,
    DEFAULT_AWAY_OFFSET,
    DEFAULT_ECO_MAX_TEMP,
    DEFAULT_SLEEP_MAX_TEMP,
    DEFAULT_AWAY_MAX_TEMP,
    DEFAULT_HA_SCHEDULE_OFF_MODE,
    CONF_WINDOW_REACTION_TIME,
    CONF_WINDOW_CLOSE_DELAY,
    CONF_ROOM_QM,
    CONF_ABSOLUTE_MIN_TEMP,
    CONF_ROOM_PREHEAT_MINUTES,
    CONF_ROOM_PRESENCE_ENTITIES,
    CONF_BOOST_DEFAULT_DURATION,
    CONF_BOOST_TEMP,
    DEFAULT_BOOST_TEMP,
    CONF_TRV_TEMP_WEIGHT,
    CONF_TRV_TEMP_OFFSET,
    CONF_TRV_MIN_SEND_INTERVAL,
    CONF_TRV_CALIBRATIONS,
    CONF_ROOM_TEMP_THRESHOLD,
    DEFAULT_ROOM_TEMP_THRESHOLD,
    CONF_ROOM_IGNORE_HEATING_PERIOD,
    DEFAULT_ROOM_IGNORE_HEATING_PERIOD,
    CONF_COMFORT_TEMP_ENTITY,
    CONF_ECO_TEMP_ENTITY,
    CONF_COMFORT_EXTEND_ENTITY,
    CONF_COMFORT_EXTEND_STATE,
    CONF_COMFORT_EXTEND_ENTRIES,
    DEFAULT_COMFORT_EXTEND_STATE,
    CONF_MOLD_HUMIDITY_THRESHOLD,
    CONF_WINDOW_OPEN_TEMP,
    DEFAULT_WINDOW_OPEN_TEMP,
    CONF_WINDOW_RESTORE_MODE,
    DEFAULT_WINDOW_RESTORE_MODE,
    CONF_WINDOW_CASCADE_ROOMS,
    CONF_WINDOW_CASCADE_DELAY_MINUTES,
    CONF_WINDOW_CASCADE_OFFSET,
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
    DEFAULT_WINDOW_CASCADE_DELAY_MINUTES,
    DEFAULT_WINDOW_CASCADE_OFFSET,
    CONF_AGGRESSIVE_MODE_ENABLED,
    DEFAULT_AGGRESSIVE_MODE_ENABLED,
    CONF_AGGRESSIVE_MODE_RANGE,
    DEFAULT_AGGRESSIVE_MODE_RANGE,
    CONF_AGGRESSIVE_MODE_OFFSET,
    DEFAULT_AGGRESSIVE_MODE_OFFSET,
    CONF_PRESENCE_SENSOR,
    CONF_PRESENCE_SENSOR_ON_DELAY,
    CONF_PRESENCE_SENSOR_OFF_DELAY,
    DEFAULT_PRESENCE_SENSOR_ON_DELAY,
    DEFAULT_PRESENCE_SENSOR_OFF_DELAY,
    DEFAULT_WINDOW_REACTION_TIME,
    DEFAULT_WINDOW_CLOSE_DELAY,
    DEFAULT_ROOM_QM,
    DEFAULT_ABSOLUTE_MIN_TEMP,
    DEFAULT_ROOM_PREHEAT_MINUTES,
    DEFAULT_BOOST_DEFAULT_DURATION,
    DEFAULT_TRV_TEMP_WEIGHT,
    DEFAULT_TRV_TEMP_OFFSET,
    DEFAULT_TRV_MIN_SEND_INTERVAL,
    DEFAULT_MOLD_HUMIDITY_THRESHOLD,
    CONF_TEMP_CALIBRATION,
)
from .coordinator import IHCCoordinator

_LOGGER = logging.getLogger(__name__)


def _coerce_bool(value: Any) -> bool:
    """Safely coerce a service-call value to bool.

    `bool("false")` is `True` in Python, so a plain bool() cast would corrupt
    any boolean field that arrives as a string (e.g. from a YAML script/template
    instead of the frontend's native JSON boolean).
    """
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _entity_list(value: Any) -> list:
    """Entity ids from a list or a comma-separated text (YAML scripts, older backups)."""
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, (list, tuple)):
        return []
    return [str(e).strip() for e in value if isinstance(e, str) and e.strip()]


def async_register_admin_service(hass: HomeAssistant, domain: str, service: str, handler,
                                 supports_response: SupportsResponse = SupportsResponse.NONE) -> None:
    """Admin-only service WITHOUT a call-data schema.

    HA's own async_register_admin_service defaults to an empty schema that rejects every
    key since HA 2026.11 ("not a valid option at 'id'"), breaking all our admin services.
    """
    async def _admin_handler(call: ServiceCall):
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None or not user.is_admin:
                raise Unauthorized(context=call.context)
        return await handler(call)

    hass.services.async_register(domain, service, _admin_handler, supports_response=supports_response)


def _flat_if_old_default(curve):
    """The flat curve if ``curve`` is the unchanged pre-3.0.0 default, else None."""
    pts = curve.get(CONF_CURVE_POINTS) if isinstance(curve, dict) else None
    if isinstance(pts, list) and same_curve(pts, DEFAULT_HEATING_CURVE):
        return {**curve, CONF_CURVE_POINTS: [dict(p) for p in DEFAULT_HEATING_CURVE_FLAT]}
    return None


def _curve_points_ok(pts) -> bool:
    """True if ``pts`` is a usable list of curve points (at least two, numeric)."""
    if not isinstance(pts, list) or len(pts) < 2:
        return False
    try:
        return all(isinstance(p, dict) and float(p["outdoor_temp"]) == float(p["outdoor_temp"])
                   and float(p["target_temp"]) == float(p["target_temp"]) for p in pts)
    except (KeyError, TypeError, ValueError):
        return False


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Config entry migrations (all v3.0.0).

    1.1 -> 1.2: the room temperature curve is only the weather correction on top of each
    room's Wohlfühltemperatur now. The old steep default (+2.5 K at -10 °C) was meant as an
    absolute target for all rooms; an installation that still has it unchanged gets the
    flat curve. Once - a user who saves that shape later keeps it.

    1.2 -> 1.3: an installation with rooms gets the update assistant notice. It keeps the
    curve that applied up to 2.8 (the saved one, or the old default when none was saved)
    so the panel can show per room "heated to before -> heats to now".
    """
    if entry.version == 1 and entry.minor_version < 3:
        options = dict(entry.options)
        cfg = {**entry.data, **entry.options}
        curve = cfg.get(CONF_HEATING_CURVE)
        pts = curve.get(CONF_CURVE_POINTS) if isinstance(curve, dict) else None
        # up to 2.8 an installation without a saved curve used the old default
        old_points = [dict(p) for p in (pts if _curve_points_ok(pts) else DEFAULT_HEATING_CURVE)]
        if entry.minor_version < 2:
            flat = _flat_if_old_default(curve)
            if flat is not None:
                options[CONF_HEATING_CURVE] = flat
                _LOGGER.info("IHC: unchanged old default curve replaced by the flat curve")
        if cfg.get(CONF_ROOMS) and not isinstance(options.get(CONF_UPGRADE_NOTICE), dict):
            options[CONF_UPGRADE_NOTICE] = {
                "version": UPGRADE_NOTICE_VERSION,
                "old_curve": old_points,
                "dismissed": False,
            }
        hass.config_entries.async_update_entry(entry, options=options, minor_version=3)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Intelligent Heating Control from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    coordinator = IHCCoordinator(hass, entry)
    await coordinator.async_load_runtime_state()
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Register entity platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register the custom frontend panel (only if not hidden by user)
    cfg = dict(entry.data)
    cfg.update(entry.options)
    if cfg.get(CONF_SHOW_PANEL, True):
        try:
            await _async_register_panel(hass)
        except Exception:  # noqa: BLE001
            _LOGGER.warning(
                "IHC: Panel registration failed – integration will still work, "
                "but the custom panel may not appear in the sidebar.",
                exc_info=True,
            )

    # Register HA services (always fresh, so the current coordinator is used)
    _register_services(hass, coordinator, entry)

    # Reload when options change (e.g. from HA options flow)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    # Unregister services so they are re-registered with the new coordinator on reload
    for service in [
        SERVICE_ADD_ROOM, SERVICE_ADD_ROOMS, SERVICE_REMOVE_ROOM, SERVICE_UPDATE_ROOM,
        SERVICE_SET_ROOM_MODE, SERVICE_SET_SYSTEM_MODE, SERVICE_BOOST_ROOM,
        SERVICE_RELOAD, SERVICE_EXPORT_CONFIG, SERVICE_IMPORT_CONFIG, SERVICE_UPDATE_GLOBAL_SETTINGS,
        SERVICE_ACTIVATE_GUEST_MODE, SERVICE_DEACTIVATE_GUEST_MODE, SERVICE_RESET_STATS,
        SERVICE_RESET_ALL_ROOMS, SERVICE_FEEL, SERVICE_RESET_COMFORT_LEARNING,
        SERVICE_COPY_SCHEDULE, SERVICE_APPLY_SCHEDULE_SUGGESTION,
        SERVICE_UPGRADE_REPORT, SERVICE_DISMISS_UPGRADE_NOTICE, SERVICE_PUSH_TEST,
        SERVICE_HEAT_CHECK_REPORT, SERVICE_ASK,
        # v1.7 – Heizgruppen (must be unregistered here too)
        SERVICE_ADD_GROUP, SERVICE_REMOVE_GROUP, SERVICE_UPDATE_GROUP, SERVICE_SET_GROUP_MODE,
    ]:
        hass.services.async_remove(DOMAIN, service)

    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coord = hass.data[DOMAIN].pop(entry.entry_id, None)
        # v3.0 – a reload (settings change, update) must not lose what was learned since the
        # last save
        if coord is not None:
            await coord._async_save_runtime_state()
        # v2.7.1 – drop state listeners so a reload doesn't leave the old coordinator
        # reacting to window/schedule/thermostat changes
        for attr in ("_window_listener_unsub", "_ha_sched_listener_unsub", "_trv_listener_unsub",
                     "_push_listener_unsub"):
            unsub = getattr(coord, attr, None)
            if callable(unsub):
                unsub()
                setattr(coord, attr, None)

    # Remove panel if no more entries
    if not hass.data[DOMAIN]:
        frontend.async_remove_panel(hass, PANEL_URL)

    return unloaded


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the config entry when options change (e.g. from HA options flow).

    Suppressed when the coordinator itself triggers an internal options update
    (add/remove/update room, global settings) to avoid redundant full reloads.
    """
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if coordinator is not None and getattr(coordinator, "_suppress_reload", False):
        return
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_register_panel(hass: HomeAssistant) -> None:
    """Register the custom frontend panel."""
    from pathlib import Path

    panel_dir = Path(__file__).parent / "frontend"
    panel_file = panel_dir / "ihc-panel.js"

    if not await hass.async_add_executor_job(panel_file.exists):
        _LOGGER.warning("IHC frontend panel file not found: %s", panel_file)
        return

    # Register static path
    await hass.http.async_register_static_paths([
        StaticPathConfig("/ihc_static", str(panel_dir), cache_headers=False)
    ])

    # Register as custom panel
    frontend.async_register_built_in_panel(
        hass,
        component_name="custom",
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        frontend_url_path=PANEL_URL,
        config={
            "_panel_custom": {
                "name": "ihc-panel",
                "js_url": "/ihc_static/ihc-panel.js?v=3.0.0",
                "embed_iframe": False,
                "trust_external_script": True,
            }
        },
        require_admin=False,
    )

    # Auto-register Lovelace custom cards as resources (storage mode only).
    # In YAML Lovelace mode this is a no-op; users must add resources manually.
    await _async_register_lovelace_cards(hass)


async def _async_register_lovelace_cards(hass: HomeAssistant) -> None:
    """Register IHC custom Lovelace cards as resources (storage Lovelace only)."""
    card_urls = [
        "/ihc_static/ihc-room-card.js",
        "/ihc_static/ihc-dashboard-card.js",
    ]
    try:
        lovelace = hass.data.get("lovelace")
        if lovelace is None:
            return
        resources = getattr(lovelace, "resources", None)
        if resources is None:
            return
        await resources.async_load()
        existing = {r["url"] for r in resources.async_items()}
        for url in card_urls:
            if url not in existing:
                await resources.async_create_item({"res_type": "module", "url": url})
                _LOGGER.debug("IHC: registered Lovelace resource %s", url)
    except Exception:  # noqa: BLE001
        _LOGGER.info(
            "IHC: Could not auto-register Lovelace card resources "
            "(YAML Lovelace mode?). Add these URLs manually under "
            "Settings → Dashboards → Resources: %s",
            card_urls,
        )


def _register_services(hass: HomeAssistant, coordinator: IHCCoordinator, entry: ConfigEntry) -> None:
    """Register custom HA services."""

    def _build_room_config(data) -> dict:
        """Room dict with defaults for every field (shared by add_room/add_rooms)."""
        return {
            CONF_ROOM_NAME: data.get(CONF_ROOM_NAME, "New Room"),
            CONF_TEMP_SENSOR: data.get(CONF_TEMP_SENSOR, ""),
            CONF_TEMP_SENSORS: list(data.get(CONF_TEMP_SENSORS, [])),
            CONF_VALVE_ENTITY: data.get(CONF_VALVE_ENTITY, ""),
            CONF_VALVE_ENTITIES: data.get(CONF_VALVE_ENTITIES, []),
            CONF_ROOM_OFFSET: float(data.get(CONF_ROOM_OFFSET, 0.0)),
            CONF_DEADBAND: float(data.get(CONF_DEADBAND, DEFAULT_DEADBAND)),
            CONF_COMFORT_TEMP: float(data.get(CONF_COMFORT_TEMP, DEFAULT_COMFORT_TEMP)),
            CONF_AWAY_TEMP_ROOM: float(data.get(CONF_AWAY_TEMP_ROOM, DEFAULT_AWAY_TEMP_ROOM)),
            CONF_ECO_OFFSET: float(data.get(CONF_ECO_OFFSET, DEFAULT_ECO_OFFSET)),
            CONF_SLEEP_OFFSET: float(data.get(CONF_SLEEP_OFFSET, DEFAULT_SLEEP_OFFSET)),
            CONF_AWAY_OFFSET: float(data.get(CONF_AWAY_OFFSET, DEFAULT_AWAY_OFFSET)),
            CONF_ECO_MAX_TEMP: float(data.get(CONF_ECO_MAX_TEMP, DEFAULT_ECO_MAX_TEMP)),
            CONF_SLEEP_MAX_TEMP: float(data.get(CONF_SLEEP_MAX_TEMP, DEFAULT_SLEEP_MAX_TEMP)),
            CONF_SLEEP_TEMP_PROFILE: list(data.get(CONF_SLEEP_TEMP_PROFILE, [])),
            CONF_AWAY_MAX_TEMP: float(data.get(CONF_AWAY_MAX_TEMP, DEFAULT_AWAY_MAX_TEMP)),
            CONF_HA_SCHEDULE_OFF_MODE: data.get(CONF_HA_SCHEDULE_OFF_MODE, DEFAULT_HA_SCHEDULE_OFF_MODE),
            CONF_WINDOW_SENSOR: data.get(CONF_WINDOW_SENSOR, ""),
            CONF_WINDOW_SENSORS: data.get(CONF_WINDOW_SENSORS, []),
            CONF_MIN_TEMP: float(data.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)),
            CONF_MAX_TEMP: float(data.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)),
            CONF_SCHEDULES: data.get(CONF_SCHEDULES, []),
            CONF_HA_SCHEDULES: data.get(CONF_HA_SCHEDULES, []),
            CONF_HUMIDITY_SENSOR: data.get(CONF_HUMIDITY_SENSOR, ""),
            CONF_MOLD_PROTECTION_ENABLED: _coerce_bool(data.get(CONF_MOLD_PROTECTION_ENABLED, DEFAULT_MOLD_PROTECTION_ENABLED)),
            CONF_CO2_SENSOR: data.get(CONF_CO2_SENSOR, ""),
            CONF_CO2_THRESHOLD_GOOD: int(data.get(CONF_CO2_THRESHOLD_GOOD, DEFAULT_CO2_THRESHOLD_GOOD)),
            CONF_CO2_THRESHOLD_BAD: int(data.get(CONF_CO2_THRESHOLD_BAD, DEFAULT_CO2_THRESHOLD_BAD)),
            CONF_RADIATOR_KW: float(data.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW)),
            CONF_HKV_SENSOR: data.get(CONF_HKV_SENSOR, ""),
            CONF_HKV_FACTOR: float(data.get(CONF_HKV_FACTOR, DEFAULT_HKV_FACTOR)),
            CONF_WINDOW_REACTION_TIME: int(data.get(CONF_WINDOW_REACTION_TIME, DEFAULT_WINDOW_REACTION_TIME)),
            CONF_WINDOW_CLOSE_DELAY: int(data.get(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY)),
            CONF_ROOM_QM: float(data.get(CONF_ROOM_QM, DEFAULT_ROOM_QM)),
            CONF_ABSOLUTE_MIN_TEMP: float(data.get(CONF_ABSOLUTE_MIN_TEMP, DEFAULT_ABSOLUTE_MIN_TEMP)),
            CONF_ROOM_PREHEAT_MINUTES: int(data.get(CONF_ROOM_PREHEAT_MINUTES, DEFAULT_ROOM_PREHEAT_MINUTES)),
            CONF_ROOM_PRESENCE_ENTITIES: data.get(CONF_ROOM_PRESENCE_ENTITIES, []),
            CONF_BOOST_DEFAULT_DURATION: int(data.get(CONF_BOOST_DEFAULT_DURATION, DEFAULT_BOOST_DEFAULT_DURATION)),
            CONF_BOOST_TEMP: float(data.get(CONF_BOOST_TEMP, DEFAULT_BOOST_TEMP)),
            CONF_MOLD_HUMIDITY_THRESHOLD: float(data.get(CONF_MOLD_HUMIDITY_THRESHOLD, DEFAULT_MOLD_HUMIDITY_THRESHOLD)),
            CONF_TRV_TEMP_WEIGHT: float(data.get(CONF_TRV_TEMP_WEIGHT, DEFAULT_TRV_TEMP_WEIGHT)),
            CONF_TRV_TEMP_OFFSET: float(data.get(CONF_TRV_TEMP_OFFSET, DEFAULT_TRV_TEMP_OFFSET)),
            CONF_TRV_MIN_SEND_INTERVAL: int(data.get(CONF_TRV_MIN_SEND_INTERVAL, DEFAULT_TRV_MIN_SEND_INTERVAL)),
            CONF_TRV_CALIBRATIONS: data.get(CONF_TRV_CALIBRATIONS) or {},
            CONF_WINDOW_OPEN_TEMP: float(data.get(CONF_WINDOW_OPEN_TEMP, DEFAULT_WINDOW_OPEN_TEMP)),
            CONF_WINDOW_RESTORE_MODE: str(data.get(CONF_WINDOW_RESTORE_MODE, DEFAULT_WINDOW_RESTORE_MODE)),
            CONF_WINDOW_TILT_MODE: str(data.get(CONF_WINDOW_TILT_MODE, DEFAULT_WINDOW_TILT_MODE)),
            CONF_WINDOW_TILT_OFFSET: float(data.get(CONF_WINDOW_TILT_OFFSET, DEFAULT_WINDOW_TILT_OFFSET)),
            CONF_WINDOW_TILT_OPEN_AFTER_MINUTES: int(data.get(CONF_WINDOW_TILT_OPEN_AFTER_MINUTES, DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES)),
            CONF_DEWPOINT_GUARD_ENABLED: _coerce_bool(data.get(CONF_DEWPOINT_GUARD_ENABLED, DEFAULT_DEWPOINT_GUARD_ENABLED)),
            CONF_WINDOW_GLAZING: str(data.get(CONF_WINDOW_GLAZING, DEFAULT_WINDOW_GLAZING)),
            CONF_DEWPOINT_GUARD_SKIP_SLEEP: _coerce_bool(data.get(CONF_DEWPOINT_GUARD_SKIP_SLEEP, DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP)),
            CONF_DEWPOINT_GUARD_VENTILATE_FIRST: _coerce_bool(data.get(CONF_DEWPOINT_GUARD_VENTILATE_FIRST, DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST)),
            CONF_SHOWER_DETECTION_ENABLED: _coerce_bool(data.get(CONF_SHOWER_DETECTION_ENABLED, DEFAULT_SHOWER_DETECTION_ENABLED)),
            CONF_DIRECT_VALVE_CONTROL: _coerce_bool(data.get(CONF_DIRECT_VALVE_CONTROL, DEFAULT_DIRECT_VALVE_CONTROL)),
            # v3.0.0 – Fußbodenheizung (Beta)
            CONF_HEATING_TYPE: (data.get(CONF_HEATING_TYPE) if data.get(CONF_HEATING_TYPE) in HEATING_TYPES
                                else DEFAULT_HEATING_TYPE),
            CONF_FLOOR_ACTUATORS: _entity_list(data.get(CONF_FLOOR_ACTUATORS)),
            CONF_FLOOR_ACTUATOR_INVERTED: _coerce_bool(data.get(CONF_FLOOR_ACTUATOR_INVERTED, DEFAULT_FLOOR_ACTUATOR_INVERTED)),
            CONF_FLOOR_TEMP_SENSOR: str(data.get(CONF_FLOOR_TEMP_SENSOR) or ""),
            CONF_FLOOR_MAX_TEMP: float(data.get(CONF_FLOOR_MAX_TEMP, DEFAULT_FLOOR_MAX_TEMP)),
            CONF_FLOOR_CYCLE_MINUTES: int(float(data.get(CONF_FLOOR_CYCLE_MINUTES, DEFAULT_FLOOR_CYCLE_MINUTES))),
            # v3.0.0 – Vor-/Rücklauffühler am Heizkörper
            CONF_RADIATOR_FLOW_SENSOR: str(data.get(CONF_RADIATOR_FLOW_SENSOR) or ""),
            CONF_RADIATOR_RETURN_SENSOR: str(data.get(CONF_RADIATOR_RETURN_SENSOR) or ""),
            CONF_PRESENCE_SENSOR: data.get(CONF_PRESENCE_SENSOR, ""),
            CONF_PRESENCE_SENSOR_ON_DELAY: int(data.get(CONF_PRESENCE_SENSOR_ON_DELAY, DEFAULT_PRESENCE_SENSOR_ON_DELAY)),
            CONF_PRESENCE_SENSOR_OFF_DELAY: int(data.get(CONF_PRESENCE_SENSOR_OFF_DELAY, DEFAULT_PRESENCE_SENSOR_OFF_DELAY)),
            CONF_ROOM_TEMP_THRESHOLD: float(data.get(CONF_ROOM_TEMP_THRESHOLD, DEFAULT_ROOM_TEMP_THRESHOLD)),
            CONF_ROOM_IGNORE_HEATING_PERIOD: bool(data.get(CONF_ROOM_IGNORE_HEATING_PERIOD, DEFAULT_ROOM_IGNORE_HEATING_PERIOD)),
            CONF_TRV_EXTERNAL_SENSOR_SYNC: _coerce_bool(data.get(CONF_TRV_EXTERNAL_SENSOR_SYNC, DEFAULT_TRV_EXTERNAL_SENSOR_SYNC)),
            CONF_WAKEUP_ENABLED: _coerce_bool(data.get(CONF_WAKEUP_ENABLED, DEFAULT_WAKEUP_ENABLED)),
            CONF_COMFORT_TEMP_ENTITY: data.get(CONF_COMFORT_TEMP_ENTITY, ""),
            CONF_ECO_TEMP_ENTITY: data.get(CONF_ECO_TEMP_ENTITY, ""),
            CONF_COMFORT_EXTEND_ENTITY: data.get(CONF_COMFORT_EXTEND_ENTITY, ""),
            CONF_COMFORT_EXTEND_STATE: data.get(CONF_COMFORT_EXTEND_STATE, DEFAULT_COMFORT_EXTEND_STATE),
            CONF_COMFORT_EXTEND_ENTRIES: list(data.get(CONF_COMFORT_EXTEND_ENTRIES, [])),
            CONF_AGGRESSIVE_MODE_ENABLED: _coerce_bool(data.get(CONF_AGGRESSIVE_MODE_ENABLED, DEFAULT_AGGRESSIVE_MODE_ENABLED)),
            CONF_AGGRESSIVE_MODE_RANGE: float(data.get(CONF_AGGRESSIVE_MODE_RANGE, DEFAULT_AGGRESSIVE_MODE_RANGE)),
            CONF_AGGRESSIVE_MODE_OFFSET: float(data.get(CONF_AGGRESSIVE_MODE_OFFSET, DEFAULT_AGGRESSIVE_MODE_OFFSET)),
            CONF_TEMP_CALIBRATION: float(data.get(CONF_TEMP_CALIBRATION, 0.0)),
            CONF_WINDOW_CASCADE_ROOMS: list(data.get(CONF_WINDOW_CASCADE_ROOMS, [])),
            CONF_WINDOW_CASCADE_DELAY_MINUTES: int(data.get(CONF_WINDOW_CASCADE_DELAY_MINUTES, DEFAULT_WINDOW_CASCADE_DELAY_MINUTES)),
            CONF_WINDOW_CASCADE_OFFSET: float(data.get(CONF_WINDOW_CASCADE_OFFSET, DEFAULT_WINDOW_CASCADE_OFFSET)),
            CONF_COVER_ENTITIES: list(data.get(CONF_COVER_ENTITIES, [])),
            CONF_WINDOW_ORIENTATION: data.get(CONF_WINDOW_ORIENTATION, ""),
            CONF_SOLAR_PASSIVE_HEAT: bool(data.get(CONF_SOLAR_PASSIVE_HEAT, DEFAULT_SOLAR_PASSIVE_HEAT)),
            CONF_SOLAR_PASSIVE_COOL: bool(data.get(CONF_SOLAR_PASSIVE_COOL, DEFAULT_SOLAR_PASSIVE_COOL)),
            CONF_LUX_SENSOR: data.get(CONF_LUX_SENSOR, ""),
            CONF_SOLAR_EVENING_PRIVACY_ENABLED: bool(data.get(CONF_SOLAR_EVENING_PRIVACY_ENABLED, DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED)),
            CONF_SOLAR_GLARE_PROTECTION_ENABLED: bool(data.get(CONF_SOLAR_GLARE_PROTECTION_ENABLED, DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED)),
        }

    async def handle_add_room(call: ServiceCall) -> None:
        await coordinator.async_add_room(_build_room_config(call.data))

    async def handle_add_rooms(call: ServiceCall) -> None:
        """v2.6 – add several rooms in ONE options update (used by the panel's
        automatic room discovery). Separate add_room calls would each trigger a
        full reload and race each other."""
        rooms = [r for r in (call.data.get("rooms") or []) if isinstance(r, dict) and r.get(CONF_ROOM_NAME)]
        if rooms:
            await coordinator.async_add_rooms([_build_room_config(r) for r in rooms])

    async def handle_remove_room(call: ServiceCall) -> None:
        room_id = call.data.get(CONF_ROOM_ID)
        if room_id:
            await coordinator.async_remove_room(room_id)

    async def handle_update_room(call: ServiceCall) -> None:
        room_id = call.data.get(CONF_ROOM_ID)
        if not room_id:
            return
        raw = {k: v for k, v in call.data.items() if k != CONF_ROOM_ID}
        # Apply type coercion so coordinator always gets correct types
        _FLOAT_FIELDS = {
            CONF_WINDOW_TILT_OFFSET,
            CONF_ROOM_OFFSET, CONF_DEADBAND, CONF_COMFORT_TEMP,
            CONF_AWAY_TEMP_ROOM, CONF_ECO_OFFSET, CONF_SLEEP_OFFSET, CONF_AWAY_OFFSET,
            CONF_ECO_MAX_TEMP, CONF_SLEEP_MAX_TEMP, CONF_AWAY_MAX_TEMP,
            CONF_MIN_TEMP, CONF_MAX_TEMP, CONF_ABSOLUTE_MIN_TEMP, CONF_ROOM_QM,
            CONF_RADIATOR_KW, CONF_HKV_FACTOR, CONF_MOLD_HUMIDITY_THRESHOLD,
            CONF_TRV_TEMP_WEIGHT, CONF_TRV_TEMP_OFFSET, CONF_ROOM_TEMP_THRESHOLD,
            CONF_WINDOW_OPEN_TEMP, CONF_AGGRESSIVE_MODE_RANGE, CONF_AGGRESSIVE_MODE_OFFSET,
            CONF_TEMP_CALIBRATION, CONF_WINDOW_CASCADE_OFFSET, CONF_BOOST_TEMP,
            CONF_FLOOR_MAX_TEMP,
        }
        _INT_FIELDS = {
            CONF_WINDOW_TILT_OPEN_AFTER_MINUTES,
            CONF_WINDOW_REACTION_TIME, CONF_WINDOW_CLOSE_DELAY,
            CONF_ROOM_PREHEAT_MINUTES, CONF_CO2_THRESHOLD_GOOD, CONF_CO2_THRESHOLD_BAD,
            CONF_BOOST_DEFAULT_DURATION, CONF_TRV_MIN_SEND_INTERVAL,
            CONF_PRESENCE_SENSOR_ON_DELAY, CONF_PRESENCE_SENSOR_OFF_DELAY,
            CONF_WINDOW_CASCADE_DELAY_MINUTES, CONF_FLOOR_CYCLE_MINUTES,
        }
        _BOOL_FIELDS = {
            CONF_DEWPOINT_GUARD_ENABLED, CONF_DEWPOINT_GUARD_SKIP_SLEEP,
            CONF_DEWPOINT_GUARD_VENTILATE_FIRST, CONF_SHOWER_DETECTION_ENABLED, CONF_DIRECT_VALVE_CONTROL,
            CONF_MOLD_PROTECTION_ENABLED, CONF_AGGRESSIVE_MODE_ENABLED, CONF_ROOM_IGNORE_HEATING_PERIOD,
            CONF_SOLAR_PASSIVE_HEAT, CONF_SOLAR_PASSIVE_COOL,
            CONF_SOLAR_EVENING_PRIVACY_ENABLED, CONF_SOLAR_GLARE_PROTECTION_ENABLED,
            CONF_TRV_EXTERNAL_SENSOR_SYNC, CONF_WAKEUP_ENABLED, CONF_FLOOR_ACTUATOR_INVERTED,
        }
        # Remaining valid fields that pass through unchanged (str/list) - explicitly
        # listed so arbitrary/unknown keys from the service call can't be injected
        # into room config (mirrors the allow-list in handle_update_global_settings)
        _STR_OR_LIST_FIELDS = {
            CONF_TEMP_SENSOR, CONF_TEMP_SENSORS, CONF_VALVE_ENTITY, CONF_VALVE_ENTITIES,
            CONF_WINDOW_SENSOR, CONF_WINDOW_SENSORS, CONF_HA_SCHEDULE_OFF_MODE,
            CONF_SCHEDULES, CONF_HA_SCHEDULES, CONF_SLEEP_TEMP_PROFILE,
            CONF_HUMIDITY_SENSOR, CONF_CO2_SENSOR, CONF_HKV_SENSOR,
            CONF_ROOM_PRESENCE_ENTITIES, CONF_TRV_CALIBRATIONS,
            CONF_WINDOW_RESTORE_MODE, CONF_WINDOW_CASCADE_ROOMS, CONF_COVER_ENTITIES,
            CONF_WINDOW_ORIENTATION, CONF_COMFORT_TEMP_ENTITY, CONF_ECO_TEMP_ENTITY,
            CONF_COMFORT_EXTEND_ENTRIES, CONF_COMFORT_EXTEND_ENTITY, CONF_COMFORT_EXTEND_STATE,
            CONF_PRESENCE_SENSOR, CONF_LUX_SENSOR, CONF_WINDOW_TILT_MODE, CONF_WINDOW_GLAZING,
            CONF_HEATING_TYPE, CONF_FLOOR_ACTUATORS, CONF_FLOOR_TEMP_SENSOR,
            CONF_RADIATOR_FLOW_SENSOR, CONF_RADIATOR_RETURN_SENSOR,
        }
        _ALLOWED_FIELDS = _FLOAT_FIELDS | _INT_FIELDS | _BOOL_FIELDS | _STR_OR_LIST_FIELDS
        updates: dict = {}
        for k, v in raw.items():
            if k not in _ALLOWED_FIELDS:
                _LOGGER.warning("IHC update_room: unknown field %s, ignoring", k)
                continue
            try:
                if k in _FLOAT_FIELDS:
                    updates[k] = float(v)
                elif k in _INT_FIELDS:
                    updates[k] = int(float(v))
                elif k in _BOOL_FIELDS:
                    updates[k] = _coerce_bool(v)
                elif k == CONF_HEATING_TYPE:
                    if v not in HEATING_TYPES:
                        raise ValueError(v)
                    updates[k] = v
                elif k == CONF_FLOOR_ACTUATORS:
                    updates[k] = _entity_list(v)
                else:
                    updates[k] = v
            except (TypeError, ValueError):
                _LOGGER.warning("IHC update_room: invalid value for %s=%r, skipping", k, v)
        await coordinator.async_update_room(room_id, updates)

    def _rid(call: ServiceCall):
        """v2.8 – rooms may be given as id, name or climate entity (voice/automations)."""
        return coordinator.resolve_room_id(call.data.get(CONF_ROOM_ID) or call.data.get("name"))

    async def handle_set_room_mode(call: ServiceCall) -> None:
        room_id = _rid(call)
        mode = call.data.get("mode", "auto")
        if room_id and mode in ROOM_MODES:
            coordinator.set_room_mode(room_id, mode)

    async def handle_set_system_mode(call: ServiceCall) -> None:
        mode = call.data.get("mode", "auto")
        if mode in SYSTEM_MODES:
            coordinator.set_system_mode(mode)

    async def handle_boost_room(call: ServiceCall) -> None:
        room_id = _rid(call)
        duration = int(call.data.get("duration_minutes", 60))
        cancel = _coerce_bool(call.data.get("cancel", False))
        if room_id:
            if cancel:
                coordinator.cancel_room_boost(room_id)
            else:
                coordinator.set_room_boost(room_id, duration)

    async def handle_reload(call: ServiceCall) -> None:
        await hass.config_entries.async_reload(entry.entry_id)

    # All valid global setting keys – explicitly listed so arbitrary data can't be injected.
    # v3.0.0: shared with import_config, which filters the settings of old panel backups.
    global_setting_keys = frozenset({
        "away_temp", "vacation_temp",
        "summer_mode_enabled", "summer_threshold",
        "frost_protection_temp", "off_use_frost_protection",
        "night_setback_enabled", "night_setback_offset", "sun_entity",
        "felt_temp_adjustment_enabled", "felt_temp_adjustment_max",
        "preheat_minutes",
        "presence_entities",
        "outdoor_temp_sensor",
        "show_panel",
        # Heating curve
        "heating_curve",
        # Roadmap 1.3 – Energy
        "solar_entity", "solar_surplus_threshold", "solar_boost_temp",
        "solar_min_elevation", "solar_shade_position", "solar_heat_min_outdoor",
        "solar_night_insulation_enabled", "solar_morning_mode", "solar_morning_latest_time",
        "solar_weather_protection_enabled", "solar_wind_speed_threshold", "solar_wind_warn_threshold", "solar_weather_resume_minutes",
        # Rollo-Backlog 2026-10-15
        "solar_evening_privacy_mode", "solar_evening_privacy_time", "solar_evening_privacy_position",
        "lux_on_threshold", "lux_off_threshold", "solar_cover_override_rearm_minutes",
        "solar_glare_max_elevation", "solar_glare_position",
        "energy_price_entity", "energy_price_threshold", "energy_price_eco_offset",
        # Backlog 2026-10-15 – Echtes Lastmanagement
        "load_management_enabled", "battery_soc_entity",
        "battery_soc_low_threshold", "battery_soc_full_threshold",
        # Vacation assistant + calendar integration
        "vacation_start", "vacation_end",
        "vacation_calendar", "vacation_calendar_keyword",
        # v1.5 – Price forecast attribute
        "price_forecast_attribute",
        # Predictive pre-heat
        "adaptive_preheat_enabled",
        # v1.4 – ETA-based pre-heat
        "eta_preheat_enabled",
        "eta_preheat_threshold_minutes",
        # Roadmap 2.0
        "guest_duration_hours",
        "vacation_return_preheat_days",
        "weather_entity", "weather_cold_threshold", "weather_cold_boost",
        # Ventilation advice
        "outdoor_humidity_sensor",
        "ventilation_advice_enabled",
        # Static energy price (fallback when no price sensor)
        "static_energy_price",
        # Stuck-valve detection
        "stuck_valve_timeout",
        # Kalkschutz (limescale protection)
        "limescale_protection_enabled", "limescale_interval_days",
        "limescale_time", "limescale_duration_minutes",
        # Startup grace period
        "startup_grace_seconds",
        # Outdoor temperature smoothing (moving average window)
        "outdoor_temp_smoothing_minutes",
        # Presence delay timers (away + arrive)
        "presence_away_delay_minutes",
        "presence_arrive_delay_minutes",
        # Heating period entity (Heizperiode input_boolean / binary_sensor) + automatic detection
        "heating_period_entity",
        "heating_period_auto_enabled", "heating_period_auto_low_temp",
        "heating_period_auto_high_temp", "heating_period_auto_days",
        "heating_period_notify_enabled",
        # Summer mode external entity + forecast cold-night early start
        "summer_mode_entity",
        "summer_mode_hysteresis_enabled", "summer_mode_hysteresis_band", "summer_mode_hysteresis_days",
        "forecast_coldnight_enabled", "forecast_coldnight_temp", "forecast_advance_hours",
        "forecast_lookahead_days",
        # Optimum Start – learn heating rate per room bucketed by outdoor temp
        "optimum_start_enabled",
        # v1.8 – Holiday calendar
        "holiday_calendar", "holiday_schedule_mode",
        # v1.8 – Peak Shaving
        "peak_shaving_enabled", "peak_shaving_delay_minutes",
        # Backlog 2026-11-02 – Kessel-Relais-Signal
        "boiler_switch_entity", "boiler_min_on_seconds", "boiler_min_off_seconds",
        "mold_boost_exceeds_preset_max",
        # Fester Timeout für manuelle Zimmer-Übersteuerung
        "manual_override_timeout_minutes",
        # Warmup-Stall-Watchdog
        "warmup_stall_notify_enabled",
        # v2.6 – Sensorlose Fenstererkennung
        "window_auto_detect_enabled", "window_auto_detect_drop", "afterheat_enabled", "monthly_report_enabled",
        # v2.8
        "weekly_report_enabled", "solar_gain_forecast_enabled", "solar_gain_offset", "solar_gain_include_partly",
        "load_shed_power_entity", "load_shed_limit_w", "load_shed_offset",
        # v3.0.0 – vorausschauendes Heizen nach Strompreis, §14a-Dimmung
        "price_preheat_enabled", "price_preheat_max_k", "grid_dimming_entity", "grid_dimming_offset",
        "tariff_high_windows", "tariff_low_windows",
        # v3.0.0 (Beta) – Vorlauftemperatur nach Bedarf
        "flow_control_enabled", "flow_control_entity", "flow_control_mode", "flow_control_min", "flow_control_max",
        "flow_control_target", "flow_control_gateway",
        "outdoor_running_mean_enabled", "setback_limit_enabled", "min_flow_room",
        "window_auto_detect_minutes", "window_auto_detect_hold_minutes",
        # v2.6 – Sparen / virtuelle Anwesenheit
        "saving_offset", "window_reminder_minutes", "presence_auto_persons",
        # v3.0.0 – push to phones
        "push_targets", "push_kinds", "push_quiet_start", "push_quiet_end", "push_only_home",
        # v2.6 – Komfort
        "wakeup_alarm_entities", "wakeup_preheat_minutes", "wakeup_comfort_minutes",
        "person_preferences", "feel_duration_minutes", "feel_learning_enabled",
        # v2.6 – Verbrauch
        "heating_system", "heating_efficiency", "design_flow_temp", "flow_temp_sensor", "energy_meter_entity",
        # Heizgradtage
        "degree_day_base_temp", "degree_day_threshold_temp",
    })

    def _push_settings_problem(updates: dict) -> str | None:
        """v3.0.0 – push settings are stored as given, so check them first."""
        for key in (CONF_PUSH_TARGETS, CONF_PUSH_KINDS):
            if key in updates and not (isinstance(updates[key], list)
                                       and all(isinstance(x, str) for x in updates[key])):
                return f"{key} must be a list of texts"
        if CONF_PUSH_KINDS in updates and any(k not in push_mod.KINDS for k in updates[CONF_PUSH_KINDS]):
            return f"push_kinds: unknown kind (allowed: {', '.join(push_mod.KINDS)})"
        for key in (CONF_PUSH_QUIET_START, CONF_PUSH_QUIET_END):
            if key in updates and not push_mod.valid_time(updates[key]):
                return f"{key} must be HH:MM or empty"
        return None

    async def handle_update_global_settings(call: ServiceCall) -> None:
        updates = {k: v for k, v in call.data.items() if k in global_setting_keys}
        problem = _push_settings_problem(updates)
        if problem:
            raise HomeAssistantError(problem)
        if CONF_PUSH_TARGETS in updates:
            updates[CONF_PUSH_TARGETS] = [push_mod.service_name(t) for t in updates[CONF_PUSH_TARGETS]
                                          if push_mod.service_name(t)]
        if updates:
            await coordinator.async_update_global_settings(updates)

    async def handle_export_config(call: ServiceCall):
        """Export the complete configuration.

        v3.0.0: with ``return_response`` (the panel's backup download) the backup is
        returned in the format import_config restores; without it, it is shown as a
        persistent notification as before.
        """
        import json
        backup = coordinator.build_backup()
        if call.return_response:
            return backup
        payload = json.dumps(backup, indent=2, default=str)
        await hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "message": f"```json\n{payload}\n```",
                "title": "IHC Konfigurationsexport",
                "notification_id": f"{DOMAIN}_config_export",
            },
        )
        return None

    def _is_number_text(val) -> bool:
        if not isinstance(val, str):
            return False
        try:
            float(val)
        except ValueError:
            return False
        return True

    def _backup_problem(cfg: dict) -> str | None:
        """Why a backup configuration cannot be used, or None. List and object fields
        must have the type a newly created room has, numbers must be numbers - otherwise
        a backup with e.g. ``schedules: "x"`` was stored and then broke every update
        cycle. Text/bool fields stay lenient: older versions stored them in other forms."""
        template = _build_room_config({CONF_ROOM_NAME: "x"})
        for room in cfg.get(CONF_ROOMS) or []:
            if not isinstance(room, dict):
                return "room is not an object"
            name = room.get(CONF_ROOM_NAME)
            for key, default in template.items():
                val = room.get(key)
                if val is None:
                    continue
                if isinstance(default, (list, dict)):
                    ok = isinstance(val, type(default))
                elif isinstance(default, bool):
                    ok = isinstance(val, (bool, int, str))
                elif isinstance(default, (int, float)):
                    ok = isinstance(val, (int, float)) or _is_number_text(val)
                else:
                    # Text fields: older versions / update_room also stored lists here.
                    ok = not isinstance(val, dict)
                if not ok:
                    return f"room {name}: field {key} has the wrong type"
            for group in room.get(CONF_SCHEDULES) or []:
                if not isinstance(group, dict) or not isinstance(group.get("periods", []), list) \
                        or not all(isinstance(p, dict) and isinstance(p.get("start"), str)
                                   and isinstance(p.get("end"), str) for p in group.get("periods", [])):
                    return f"room {name}: schedule is not valid"
            if not all(isinstance(e, dict) and isinstance(e.get("entity"), str)
                       for e in room.get(CONF_HA_SCHEDULES) or []):
                return f"room {name}: HA schedule entry is not valid"
        curve = cfg.get(CONF_HEATING_CURVE)
        if curve is not None:
            pts = curve.get(CONF_CURVE_POINTS) if isinstance(curve, dict) else None
            if not isinstance(pts, list) or not all(
                    isinstance(p, dict) and isinstance(p.get("outdoor_temp"), (int, float))
                    and isinstance(p.get("target_temp"), (int, float)) for p in pts):
                return "room temperature curve is not valid"
        groups = cfg.get(CONF_GROUPS)
        if groups is not None and not (isinstance(groups, list) and all(isinstance(g, dict) for g in groups)):
            return "groups are not valid"
        return None

    async def handle_import_config(call: ServiceCall) -> None:
        """v3.0.0 – restore a backup in ONE options update (all or nothing).

        The panel used to delete every room and re-add them one by one from its own
        display data: a room that failed halfway left the installation without rooms,
        and fields the panel does not show were lost. Old panel backups
        (``global_settings`` + ``rooms``) are still accepted and converted here.
        """
        raw = call.data.get("backup")
        if not isinstance(raw, dict):
            raise HomeAssistantError("Backup unreadable: not an object")
        backup = dict(raw)
        if "config" not in backup and ("global_settings" in backup or "rooms" in backup):
            settings = backup.get("global_settings")
            settings = {} if settings is None else settings
            old_rooms = backup.get("rooms")
            old_rooms = [] if old_rooms is None else old_rooms
            if not isinstance(settings, dict) or not isinstance(old_rooms, list):
                raise HomeAssistantError("Backup unreadable: global_settings/rooms have the wrong type")
            try:
                rooms = []
                for r in old_rooms:
                    if not isinstance(r, dict) or not r.get(CONF_ROOM_NAME):
                        continue
                    # panel display data: empty values (null) fall back to the defaults
                    room_cfg = _build_room_config({k: v for k, v in r.items() if v is not None})
                    rid = r.get(CONF_ROOM_ID) or r.get("room_id")
                    if rid:
                        room_cfg[CONF_ROOM_ID] = str(rid)
                    rooms.append(room_cfg)
            except (TypeError, ValueError) as exc:
                raise HomeAssistantError(f"Backup unreadable: {exc}") from exc
            cfg = dict(coordinator.get_config())
            cfg.update({k: v for k, v in settings.items() if k in global_setting_keys})
            cfg[CONF_ROOMS] = rooms
            # pre-3.0.0 backup: same curve migration as async_migrate_entry
            flat = _flat_if_old_default(cfg.get(CONF_HEATING_CURVE))
            if flat is not None:
                cfg[CONF_HEATING_CURVE] = flat
            backup = {"config": cfg}
        if isinstance(backup.get("config"), dict):
            problem = _backup_problem(backup["config"])
            if problem:
                raise HomeAssistantError(f"Backup unreadable: {problem}")
        try:
            await coordinator.async_import_backup(backup)
        except ValueError as exc:
            raise HomeAssistantError(f"Backup unreadable: {exc}") from exc

    async def handle_activate_guest_mode(call: ServiceCall) -> None:
        duration = call.data.get("duration_hours")
        coordinator.activate_guest_mode(int(duration) if duration is not None else None)

    async def handle_deactivate_guest_mode(call: ServiceCall) -> None:
        coordinator.deactivate_guest_mode()

    async def handle_reset_stats(call: ServiceCall) -> None:
        """Reset energy and runtime statistics to zero."""
        coordinator.reset_runtime_stats()
        await coordinator.async_request_refresh()

    async def handle_reset_all_rooms(call: ServiceCall) -> None:
        """Backlog 2026-11-02 – globaler Reset: every room back to AUTO mode."""
        await coordinator.async_reset_all_rooms()

    async def handle_feel(call: ServiceCall) -> None:
        """v2.6 – "Mir ist kalt / warm" for one room (id) or every room (no id)."""
        feeling = str(call.data.get("feeling", "cold")).lower()
        if feeling not in ("cold", "warm", "reset"):
            return
        given = call.data.get(CONF_ROOM_ID) or call.data.get("name")
        room_id = coordinator.resolve_room_id(given)
        if given and not room_id:
            _LOGGER.warning("IHC feel: unknown room %s", given)
            return
        ids = [room_id] if room_id else [r.get(CONF_ROOM_ID) for r in coordinator.get_rooms()]
        for rid in ids:
            if rid:
                await coordinator.async_feel(rid, feeling)

    async def handle_copy_schedule(call: ServiceCall) -> None:
        """v2.8 – copy one room's schedule to other rooms or a whole heating group."""
        source = coordinator.resolve_room_id(call.data.get("source"))
        targets = [coordinator.resolve_room_id(t) for t in (call.data.get("targets") or [])]
        group_id = call.data.get("group_id")
        if group_id:
            grp = next((g for g in coordinator.get_groups() if g.get(CONF_GROUP_ID) == group_id), None)
            targets += list((grp or {}).get(CONF_GROUP_ROOMS, []))
        if source:
            await coordinator.async_copy_schedule(source, [t for t in targets if t])

    async def handle_apply_schedule_suggestion(call: ServiceCall) -> None:
        """v2.8 – take over the schedule IHC suggests from the learned room occupancy."""
        room_id = _rid(call)
        sug = coordinator.get_schedule_suggestion(room_id) if room_id else None
        if sug:
            await coordinator.async_update_room(room_id, {CONF_SCHEDULES: sug, CONF_HA_SCHEDULES: []})

    async def handle_reset_comfort_learning(call: ServiceCall) -> None:
        await coordinator.async_reset_comfort_learning(call.data.get(CONF_ROOM_ID))

    # v1.7 – Heizgruppen
    async def handle_add_group(call: ServiceCall) -> None:
        name = call.data.get(CONF_GROUP_NAME, "Neue Gruppe")
        room_ids = call.data.get(CONF_GROUP_ROOMS, [])
        await coordinator.async_add_group(name=name, room_ids=room_ids)

    async def handle_remove_group(call: ServiceCall) -> None:
        group_id = call.data.get(CONF_GROUP_ID)
        if group_id:
            await coordinator.async_remove_group(group_id=group_id)

    async def handle_update_group(call: ServiceCall) -> None:
        group_id = call.data.get(CONF_GROUP_ID)
        if not group_id:
            return
        await coordinator.async_update_group(
            group_id=group_id,
            group_name=call.data.get(CONF_GROUP_NAME),
            group_rooms=call.data.get(CONF_GROUP_ROOMS),
        )

    async def handle_upgrade_report(call: ServiceCall):
        """v3.0.0 – update assistant: per room what it heated to up to 2.8 and now."""
        return coordinator.build_upgrade_report()

    async def handle_heat_check_report(call: ServiceCall):
        """v3.0.0 – heat-load and radiator check: data + Markdown report for the installer."""
        return coordinator.build_heat_check_report()

    async def handle_ask(call: ServiceCall):
        """v3.0.0 – „Frag deine Heizung“: {answer, lines, topic, room_id, room}."""
        def _txt(key):
            v = call.data.get(key)
            return str(v).strip() if v not in (None, "") else None
        question, topic = _txt("question"), _txt("topic")
        room = _txt(CONF_ROOM_ID) or _txt("name")
        if not question and not topic and not room:
            raise HomeAssistantError("Ask a question (question) or pick a topic")
        return coordinator.build_ask_answer(question=question, topic=topic, room=room,
                                            language=_txt("language"))

    async def handle_push_test(call: ServiceCall):
        """v3.0.0 – test push to the given phones (the settings card, before saving) or the
        saved ones. Answers {sent, missing}."""
        targets = call.data.get("targets")
        if targets is not None and not (isinstance(targets, list) and all(isinstance(t, str) for t in targets)):
            raise HomeAssistantError("targets must be a list of notify services")
        result = coordinator.async_push_test(targets)
        if not result["sent"]:
            raise HomeAssistantError("No phone reached: " + (", ".join(result["missing"]) or "no phone selected"))
        return result if call.return_response else None

    async def handle_dismiss_upgrade_notice(call: ServiceCall) -> None:
        """v3.0.0 – the update assistant was read: don't open it by itself any more."""
        await coordinator.async_dismiss_upgrade_notice()

    async def handle_set_group_mode(call: ServiceCall) -> None:
        group_id = call.data.get(CONF_GROUP_ID)
        mode = call.data.get("mode", "auto")
        if group_id:
            await coordinator.async_set_group_mode(group_id=group_id, mode=mode)

    # Config-changing services (create/edit/delete rooms or groups, rewrite global
    # settings, destructively reset learned stats) require admin - a non-admin
    # household member can control heating day-to-day but can't rewrite the setup.
    async_register_admin_service(hass, DOMAIN, SERVICE_ADD_ROOM, handle_add_room)
    async_register_admin_service(hass, DOMAIN, SERVICE_ADD_ROOMS, handle_add_rooms)
    async_register_admin_service(hass, DOMAIN, SERVICE_REMOVE_ROOM, handle_remove_room)
    async_register_admin_service(hass, DOMAIN, SERVICE_UPDATE_ROOM, handle_update_room)
    async_register_admin_service(hass, DOMAIN, SERVICE_RELOAD, handle_reload)
    async_register_admin_service(hass, DOMAIN, SERVICE_UPDATE_GLOBAL_SETTINGS, handle_update_global_settings)
    async_register_admin_service(hass, DOMAIN, SERVICE_RESET_STATS, handle_reset_stats)
    async_register_admin_service(hass, DOMAIN, SERVICE_IMPORT_CONFIG, handle_import_config)
    async_register_admin_service(hass, DOMAIN, SERVICE_DISMISS_UPGRADE_NOTICE, handle_dismiss_upgrade_notice)
    async_register_admin_service(hass, DOMAIN, SERVICE_PUSH_TEST, handle_push_test,
                                 supports_response=SupportsResponse.OPTIONAL)

    # Day-to-day operational services stay open to any authenticated user,
    # same as HA's own built-in climate services.
    hass.services.async_register(DOMAIN, SERVICE_SET_ROOM_MODE, handle_set_room_mode)
    hass.services.async_register(DOMAIN, SERVICE_SET_SYSTEM_MODE, handle_set_system_mode)
    hass.services.async_register(DOMAIN, SERVICE_BOOST_ROOM, handle_boost_room)
    hass.services.async_register(
        DOMAIN, SERVICE_EXPORT_CONFIG, handle_export_config,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_UPGRADE_REPORT, handle_upgrade_report,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_HEAT_CHECK_REPORT, handle_heat_check_report,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_ASK, handle_ask,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(DOMAIN, SERVICE_ACTIVATE_GUEST_MODE, handle_activate_guest_mode)
    hass.services.async_register(DOMAIN, SERVICE_DEACTIVATE_GUEST_MODE, handle_deactivate_guest_mode)
    hass.services.async_register(DOMAIN, SERVICE_RESET_ALL_ROOMS, handle_reset_all_rooms)
    hass.services.async_register(DOMAIN, SERVICE_FEEL, handle_feel)
    hass.services.async_register(DOMAIN, SERVICE_COPY_SCHEDULE, handle_copy_schedule)
    hass.services.async_register(DOMAIN, SERVICE_APPLY_SCHEDULE_SUGGESTION, handle_apply_schedule_suggestion)
    hass.services.async_register(DOMAIN, SERVICE_RESET_COMFORT_LEARNING, handle_reset_comfort_learning)

    # v1.7 – Heizgruppen: add/remove/update are config-changing, set_group_mode is day-to-day
    async_register_admin_service(hass, DOMAIN, SERVICE_ADD_GROUP, handle_add_group)
    async_register_admin_service(hass, DOMAIN, SERVICE_REMOVE_GROUP, handle_remove_group)
    async_register_admin_service(hass, DOMAIN, SERVICE_UPDATE_GROUP, handle_update_group)
    hass.services.async_register(DOMAIN, SERVICE_SET_GROUP_MODE, handle_set_group_mode)
