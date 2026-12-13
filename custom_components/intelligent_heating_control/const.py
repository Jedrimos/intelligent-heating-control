"""Constants for Intelligent Heating Control."""
from typing import Final

DOMAIN: Final = "intelligent_heating_control"
# "button" added Backlog 2026-11-02 for the globale Reset-Button (Kindersicherung-Feature)
PLATFORMS: Final = ["climate", "sensor", "binary_sensor", "switch", "number", "select", "button"]

# Config keys - global
CONF_OUTDOOR_TEMP_SENSOR: Final = "outdoor_temp_sensor"
CONF_HEATING_CURVE: Final = "heating_curve"
CONF_SYSTEM_MODE: Final = "system_mode"
CONF_AWAY_TEMP: Final = "away_temp"
CONF_VACATION_TEMP: Final = "vacation_temp"
CONF_SUMMER_MODE_ENABLED: Final = "summer_mode_enabled"
CONF_SUMMER_THRESHOLD: Final = "summer_threshold"
CONF_SHOW_PANEL: Final = "show_panel"

# Presence detection
CONF_PRESENCE_ENTITIES: Final = "presence_entities"  # list of person / device_tracker entities

# Frost protection
CONF_FROST_PROTECTION_TEMP: Final = "frost_protection_temp"  # min temp even in OFF/AWAY mode
CONF_OFF_USE_FROST_PROTECTION: Final = "off_use_frost_protection"  # True = frost-protect in OFF mode; False = actually turn off TRVs

# Night setback
CONF_NIGHT_SETBACK_ENABLED: Final = "night_setback_enabled"
CONF_NIGHT_SETBACK_OFFSET: Final = "night_setback_offset"   # °C to subtract at night
CONF_SUN_ENTITY: Final = "sun_entity"                        # defaults to "sun.sun"

# Gefühlte Temperatur (Komfortindex, ASHRAE-nah): wenn ein Raum sich laut Luftfeuchte kälter
# anfühlt als der Sensor misst, Sollwert leicht anheben (gedeckelt). Opt-in - reine
# Komfort-Feinjustierung, kein Ersatz für den Raumsensor. Global statt pro Zimmer, da es
# einfach nur an/aus ist und nur Zimmer mit Feuchtesensor überhaupt betroffen sind.
CONF_FELT_TEMP_ADJUSTMENT_ENABLED: Final = "felt_temp_adjustment_enabled"
DEFAULT_FELT_TEMP_ADJUSTMENT_ENABLED: Final = False
CONF_FELT_TEMP_ADJUSTMENT_MAX: Final = "felt_temp_adjustment_max"
DEFAULT_FELT_TEMP_ADJUSTMENT_MAX: Final = 1.5  # °C Obergrenze für die Anhebung

# Pre-heat window (minutes before schedule start to begin heating)
CONF_PREHEAT_MINUTES: Final = "preheat_minutes"

# Config keys - rooms
CONF_ROOMS: Final = "rooms"
CONF_ROOM_ID: Final = "id"
CONF_ROOM_NAME: Final = "name"
CONF_TEMP_SENSOR: Final = "temp_sensor"
# list - additional temp sensors beyond CONF_TEMP_SENSOR, each a dict:
# {"sensor": entity_id, "presence_entity": entity_id (optional), "weight": float (optional,
# default 1.0)}. Combined into a single weighted-average reading (see coordinator.py
# _get_room_temp_sensors_reading) - a sensor whose presence_entity is currently "on" counts
# TEMP_SENSOR_OCCUPIED_WEIGHT_BOOST times its base weight. Empty by default: a room with no
# CONF_TEMP_SENSORS entries behaves exactly as before, driven solely by CONF_TEMP_SENSOR.
CONF_TEMP_SENSORS: Final = "temp_sensors"
CONF_VALVE_ENTITY: Final = "valve_entity"
CONF_ROOM_OFFSET: Final = "room_offset"
CONF_DEADBAND: Final = "deadband"
CONF_MIN_TEMP: Final = "min_temp"
CONF_MAX_TEMP: Final = "max_temp"
CONF_COMFORT_TEMP: Final = "comfort_temp"
CONF_AWAY_TEMP_ROOM: Final = "away_temp_room"
CONF_WINDOW_SENSOR: Final = "window_sensor"
CONF_WINDOW_SENSORS: Final = "window_sensors"   # list – mehrere Fenstersensoren
CONF_WINDOW_REACTION_TIME: Final = "window_reaction_time"   # seconds open before reacting (per room)
CONF_WINDOW_CLOSE_DELAY: Final = "window_close_delay"       # seconds after close before resuming (per room)
CONF_VALVE_ENTITIES: Final = "valve_entities"   # list – mehrere Thermostate/TRVs
CONF_ABSOLUTE_MIN_TEMP: Final = "absolute_min_temp"  # per-room hard floor – setpoint never goes below this
CONF_ROOM_QM: Final = "room_qm"                      # room area in m² (for preheat/weight/energy)
CONF_ROOM_PREHEAT_MINUTES: Final = "room_preheat_minutes"  # per-room preheat override (-1 = use global/auto)
CONF_ECO_OFFSET: Final = "eco_offset"              # °C below comfort/curve target
CONF_SLEEP_OFFSET: Final = "sleep_offset"          # °C below comfort/curve target
CONF_AWAY_OFFSET: Final = "away_offset"            # °C below comfort/curve target (per room away)
CONF_ECO_MAX_TEMP: Final = "eco_max_temp"          # hard ceiling for eco temperature
CONF_SLEEP_MAX_TEMP: Final = "sleep_max_temp"      # hard ceiling for sleep temperature
# Optional: night-long temperature curve instead of a fixed sleep_offset, e.g.
# [{"time": "22:00", "temp": 19}, {"time": "03:00", "temp": 16}, {"time": "06:00", "temp": 18}].
# Empty list (default) = feature off, falls back to sleep_offset/sleep_max_temp as before.
CONF_SLEEP_TEMP_PROFILE: Final = "sleep_temp_profile"
CONF_AWAY_MAX_TEMP: Final = "away_max_temp"        # hard ceiling for per-room away temperature
CONF_HA_SCHEDULE_OFF_MODE: Final = "ha_schedule_off_mode"  # "eco" or "sleep" when no HA schedule active
CONF_RADIATOR_KW: Final = "radiator_kw"          # rated heat output of this room's radiator(s) in kW
CONF_HKV_SENSOR: Final = "hkv_sensor"            # HA sensor entity with live HKV Einheiten reading
CONF_HKV_FACTOR: Final = "hkv_factor"            # kWh per HKV-Einheit (from annual billing statement)
CONF_SCHEDULES: Final = "schedules"

# Heating curve config keys
CONF_CURVE_POINTS: Final = "points"

# Defaults
DEFAULT_DEADBAND: Final = 0.5
DEFAULT_COMFORT_TEMP: Final = 21.0
DEFAULT_AWAY_TEMP_ROOM: Final = 16.0
DEFAULT_AWAY_TEMP: Final = 16.0
DEFAULT_VACATION_TEMP: Final = 14.0
DEFAULT_MIN_TEMP: Final = 5.0
DEFAULT_MAX_TEMP: Final = 30.0
DEFAULT_WINDOW_REACTION_TIME: Final = 30   # seconds
DEFAULT_WINDOW_CLOSE_DELAY: Final = 0      # seconds (0 = immediate resume)
DEFAULT_ABSOLUTE_MIN_TEMP: Final = 15.0    # °C – absolute per-room floor
DEFAULT_ROOM_QM: Final = 0.0               # 0 = not configured
DEFAULT_ROOM_PREHEAT_MINUTES: Final = -1   # -1 = use global/auto
DEFAULT_ECO_OFFSET: Final = 3.0       # eco is 3°C below comfort by default
DEFAULT_SLEEP_OFFSET: Final = 4.0     # sleep is 4°C below comfort by default
DEFAULT_AWAY_OFFSET: Final = 6.0      # away is 6°C below comfort by default
DEFAULT_ECO_MAX_TEMP: Final = 21.0    # eco never above 21°C
DEFAULT_SLEEP_MAX_TEMP: Final = 19.0  # sleep never above 19°C
DEFAULT_AWAY_MAX_TEMP: Final = 18.0   # per-room away never above 18°C
DEFAULT_HA_SCHEDULE_OFF_MODE: Final = "eco"  # fallback when no HA schedule active
DEFAULT_RADIATOR_KW: Final = 1.0             # kW – sensible default for a single-radiator room
DEFAULT_HKV_FACTOR: Final = 0.083           # kWh per Einheit (typical district-heating value)
DEFAULT_SUMMER_THRESHOLD: Final = 18.0

# External entity override for summer mode (input_boolean.* or binary_sensor.*)
# ON = summer active (heating blocked); OFF = heating allowed
CONF_SUMMER_MODE_ENTITY: Final = "summer_mode_entity"

# Sommerautomatik-Hysterese: gleitendes Mehrtage-Mittel statt Momentanwert, um Flip-Flop an
# Grenztagen zu vermeiden (gleiches Prinzip wie die automatische Heizperioden-Erkennung).
CONF_SUMMER_MODE_HYSTERESIS_ENABLED: Final = "summer_mode_hysteresis_enabled"
DEFAULT_SUMMER_MODE_HYSTERESIS_ENABLED: Final = True
CONF_SUMMER_MODE_HYSTERESIS_BAND: Final = "summer_mode_hysteresis_band"
DEFAULT_SUMMER_MODE_HYSTERESIS_BAND: Final = 2.0  # °C unter der Schwelle, ab der wieder deaktiviert wird
CONF_SUMMER_MODE_HYSTERESIS_DAYS: Final = "summer_mode_hysteresis_days"
DEFAULT_SUMMER_MODE_HYSTERESIS_DAYS: Final = 3

# Forecast cold-night: suspend summer mode and start heating earlier when tonight will be cold
CONF_FORECAST_COLDNIGHT_ENABLED: Final = "forecast_coldnight_enabled"
DEFAULT_FORECAST_COLDNIGHT_ENABLED: Final = False
CONF_FORECAST_COLDNIGHT_TEMP: Final = "forecast_coldnight_temp"
DEFAULT_FORECAST_COLDNIGHT_TEMP: Final = 8.0
CONF_FORECAST_ADVANCE_HOURS: Final = "forecast_advance_hours"
DEFAULT_FORECAST_ADVANCE_HOURS: Final = 3
# How many days ahead the cold-night check looks (1 = tonight only, the original behavior;
# up to 3, the forecast horizon _get_weather_forecast() fetches). Raising this lets a cold
# snap 1-2 days out reactivate the heating period / suspend summer mode / add preheat time
# early, instead of only reacting once it's literally tonight.
CONF_FORECAST_LOOKAHEAD_DAYS: Final = "forecast_lookahead_days"
DEFAULT_FORECAST_LOOKAHEAD_DAYS: Final = 1

DEFAULT_FROST_PROTECTION_TEMP: Final = 7.0
DEFAULT_OFF_USE_FROST_PROTECTION: Final = False  # default: actually turn off TRVs in OFF mode
DEFAULT_NIGHT_SETBACK_OFFSET: Final = 2.0
DEFAULT_PREHEAT_MINUTES: Final = 0  # disabled by default

# Default heating curve points (outdoor_temp -> target_temp)
DEFAULT_HEATING_CURVE: Final = [
    {"outdoor_temp": -20.0, "target_temp": 24.0},
    {"outdoor_temp": -10.0, "target_temp": 23.0},
    {"outdoor_temp":   0.0, "target_temp": 22.0},
    {"outdoor_temp":  10.0, "target_temp": 20.5},
    {"outdoor_temp":  15.0, "target_temp": 19.5},
    {"outdoor_temp":  20.0, "target_temp": 18.0},
    {"outdoor_temp":  25.0, "target_temp": 16.0},
]

# System / room operation modes
SYSTEM_MODE_AUTO: Final = "auto"
SYSTEM_MODE_HEAT: Final = "heat"
SYSTEM_MODE_OFF: Final = "off"
SYSTEM_MODE_AWAY: Final = "away"
SYSTEM_MODE_VACATION: Final = "vacation"
SYSTEM_MODE_GUEST: Final = "guest"
SYSTEM_MODES: Final = [
    SYSTEM_MODE_AUTO,
    SYSTEM_MODE_HEAT,
    SYSTEM_MODE_OFF,
    SYSTEM_MODE_AWAY,
    SYSTEM_MODE_VACATION,
    SYSTEM_MODE_GUEST,
]

ROOM_MODE_AUTO: Final = "auto"
ROOM_MODE_COMFORT: Final = "comfort"
ROOM_MODE_ECO: Final = "eco"
ROOM_MODE_SLEEP: Final = "sleep"
ROOM_MODE_AWAY: Final = "away"
ROOM_MODE_OFF: Final = "off"
ROOM_MODE_MANUAL: Final = "manual"
ROOM_MODES: Final = [
    ROOM_MODE_AUTO,
    ROOM_MODE_COMFORT,
    ROOM_MODE_ECO,
    ROOM_MODE_SLEEP,
    ROOM_MODE_AWAY,
    ROOM_MODE_OFF,
    ROOM_MODE_MANUAL,
]

# Update interval in seconds
UPDATE_INTERVAL: Final = 60

# Signal constants
SIGNAL_UPDATE_ENTITY: Final = f"{DOMAIN}_update_{{entry_id}}"

# Service names
SERVICE_ADD_ROOM: Final = "add_room"
SERVICE_ADD_ROOMS: Final = "add_rooms"  # v2.6 – mehrere Zimmer auf einmal (Auto-Erkennung)
SERVICE_REMOVE_ROOM: Final = "remove_room"
SERVICE_UPDATE_ROOM: Final = "update_room"
SERVICE_UPDATE_GLOBAL_SETTINGS: Final = "update_global_settings"
SERVICE_SET_ROOM_MODE: Final = "set_room_mode"
SERVICE_SET_SYSTEM_MODE: Final = "set_system_mode"
SERVICE_BOOST_ROOM: Final = "boost_room"
SERVICE_RELOAD: Final = "reload"
SERVICE_EXPORT_CONFIG: Final = "export_config"
SERVICE_IMPORT_CONFIG: Final = "import_config"   # v3.0.0 – restore a backup atomically
BACKUP_FORMAT: Final = 2                          # "ihc_backup" marker in exported files
SERVICE_ACTIVATE_GUEST_MODE: Final = "activate_guest_mode"
SERVICE_DEACTIVATE_GUEST_MODE: Final = "deactivate_guest_mode"
SERVICE_RESET_STATS: Final = "reset_stats"

# Backlog 2026-11-02 – Decision-Sensor: fired per room whenever its priority-chain
# "source" (the rule that decided target_temp - see room_logic.py _calculate_target_temp)
# changes, analogous to home-assistant's own *_changed event naming convention.
EVENT_DECISION_CHANGED: Final = f"{DOMAIN}_decision_changed"

# Backlog 2026-11-02 – Kindersicherung: globaler "alle Zimmer zurück auf Auto" Service.
# Per-room lock itself is runtime state (switch.ihc_<room>_kindersicherung, like room_mode -
# no CONF_* needed), persisted via coordinator runtime state, not config_flow.
SERVICE_RESET_ALL_ROOMS: Final = "reset_all_rooms"

# Roadmap 1.3 – Energy optimisation
CONF_SOLAR_ENTITY: Final = "solar_entity"                       # solar power sensor (W)
CONF_SOLAR_SURPLUS_THRESHOLD: Final = "solar_surplus_threshold" # W above which surplus is detected
CONF_SOLAR_BOOST_TEMP: Final = "solar_boost_temp"               # °C boost added when solar surplus
CONF_ENERGY_PRICE_ENTITY: Final = "energy_price_entity"         # dynamic price sensor (€/kWh)
CONF_ENERGY_PRICE_THRESHOLD: Final = "energy_price_threshold"   # €/kWh above which eco kicks in
CONF_ENERGY_PRICE_ECO_OFFSET: Final = "energy_price_eco_offset" # °C reduction when price is high
CONF_STATIC_ENERGY_PRICE: Final = "static_energy_price"         # fallback price €/kWh when no sensor

# Backlog 2026-10-15 – Echtes Lastmanagement: makes the existing solar-boost and price-forecast
# offset above battery-state-aware instead of reacting to solar surplus / price in isolation.
# Opt-in - when disabled, both functions behave exactly as before this feature.
CONF_LOAD_MANAGEMENT_ENABLED: Final = "load_management_enabled"
DEFAULT_LOAD_MANAGEMENT_ENABLED: Final = False
CONF_BATTERY_SOC_ENTITY: Final = "battery_soc_entity"  # sensor.* (%) - home battery state of charge
CONF_BATTERY_SOC_LOW_THRESHOLD: Final = "battery_soc_low_threshold"
DEFAULT_BATTERY_SOC_LOW_THRESHOLD: Final = 20.0  # below this: avoid extra grid draw for heating
CONF_BATTERY_SOC_FULL_THRESHOLD: Final = "battery_soc_full_threshold"
DEFAULT_BATTERY_SOC_FULL_THRESHOLD: Final = 90.0  # solar-boost only once the battery is this full

# Roadmap 2.1 – Passive Solar Heating/Shading via Rollosteuerung. Opt-in per room
# (CONF_SOLAR_PASSIVE_HEAT/_COOL below) - IHC never touches a room's covers unless
# explicitly told to for that room.
CONF_COVER_ENTITIES: Final = "cover_entities"                   # per room: cover.* entities
CONF_WINDOW_ORIENTATION: Final = "window_orientation"           # per room: N/NE/E/SE/S/SW/W/NW
CONF_SOLAR_PASSIVE_HEAT: Final = "solar_passive_heat"           # per room, bool
DEFAULT_SOLAR_PASSIVE_HEAT: Final = False
CONF_SOLAR_PASSIVE_COOL: Final = "solar_passive_cool"           # per room, bool
DEFAULT_SOLAR_PASSIVE_COOL: Final = False
CONF_SOLAR_MIN_ELEVATION: Final = "solar_min_elevation"         # global, ° sun elevation to activate
DEFAULT_SOLAR_MIN_ELEVATION: Final = 10.0
CONF_SOLAR_SHADE_POSITION: Final = "solar_shade_position"       # global, cover % when shading
DEFAULT_SOLAR_SHADE_POSITION: Final = 20
CONF_SOLAR_HEAT_MIN_OUTDOOR: Final = "solar_heat_min_outdoor"   # global, °C - not worth it below this
DEFAULT_SOLAR_HEAT_MIN_OUTDOOR: Final = -20.0  # v2.6: Solargewinn lohnt auch bei Frost (war 5.0)
# Wind/rain/frost safety override for passive-solar covers - reuses the existing CONF_WEATHER_ENTITY
# rather than requiring a dedicated per-room sensor. Hard override: forces covers open regardless of
# the heat/cool logic below, since an extended cover is the one that's at risk of wind/water/ice
# damage (same reasoning as Loxone's "Windwächter").
CONF_SOLAR_WEATHER_PROTECTION_ENABLED: Final = "solar_weather_protection_enabled"
DEFAULT_SOLAR_WEATHER_PROTECTION_ENABLED: Final = False
CONF_SOLAR_WIND_SPEED_THRESHOLD: Final = "solar_wind_speed_threshold"  # global, km/h
DEFAULT_SOLAR_WIND_SPEED_THRESHOLD: Final = 40.0
# v2.7 – Sturmschutz zweistufig: ab der Warn-Schwelle bewegt IHC Rollläden nicht mehr (Stufe 1),
# ab der Sturm-Schwelle (oben) fahren sie in Schutzstellung (Stufe 2). Nach dem Sturm erst nach
# einer ruhigen Wartezeit zurück, damit Böen kein Hin und Her auslösen. 0 = Warnstufe aus.
CONF_SOLAR_WIND_WARN_THRESHOLD: Final = "solar_wind_warn_threshold"   # km/h
DEFAULT_SOLAR_WIND_WARN_THRESHOLD: Final = 25.0
CONF_SOLAR_WEATHER_RESUME_MINUTES: Final = "solar_weather_resume_minutes"
DEFAULT_SOLAR_WEATHER_RESUME_MINUTES: Final = 15

# Backlog 2026-10-15 – Rollo-Sicherheit/Komfort (Recherche), vier Erweiterungen des obigen
# Passive-Solar-Features, alle opt-in und ohne Wirkung auf Zimmer ohne konfigurierte Rolladen.

# 1) Abendliche Privatsphäre-Schließung: fix nach Uhrzeit oder nach Sonnenuntergang, unabhängig
# von der Heiz-/Kühl-Temperaturlogik oben. Übersteuert passive_heat "voll offen", da es nachts
# ohnehin keinen nennenswerten Solarertrag gibt.
CONF_SOLAR_EVENING_PRIVACY_ENABLED: Final = "solar_evening_privacy_enabled"  # per room, bool
DEFAULT_SOLAR_EVENING_PRIVACY_ENABLED: Final = False
CONF_SOLAR_EVENING_PRIVACY_MODE: Final = "solar_evening_privacy_mode"  # global, "sunset" | "time"
DEFAULT_SOLAR_EVENING_PRIVACY_MODE: Final = "sunset"
CONF_SOLAR_EVENING_PRIVACY_TIME: Final = "solar_evening_privacy_time"  # global, "HH:MM"
DEFAULT_SOLAR_EVENING_PRIVACY_TIME: Final = "21:00"
CONF_SOLAR_EVENING_PRIVACY_POSITION: Final = "solar_evening_privacy_position"  # global, cover %
DEFAULT_SOLAR_EVENING_PRIVACY_POSITION: Final = 0

# 2) Helligkeits-/Lux-Hysterese: optionaler Lux-Sensor pro Zimmer verschärft den rein geometrischen
# Sonnenwinkel-Check (sun_hits_orientation) um ein Helligkeits-Ein/Aus-Paar mit 30-Min-Mittel, um
# Flackern bei durchziehenden Wolken zu vermeiden (Loxone-Vorbild). Ohne konfigurierten Sensor bleibt
# das Verhalten exakt wie bisher (rein geometrisch).
CONF_LUX_SENSOR: Final = "lux_sensor"  # per room, optional sensor.* (lx)
CONF_LUX_ON_THRESHOLD: Final = "lux_on_threshold"  # global, lx – darüber: Sonne "scharf"
DEFAULT_LUX_ON_THRESHOLD: Final = 350.0
CONF_LUX_OFF_THRESHOLD: Final = "lux_off_threshold"  # global, lx – darunter: Sonne "nicht scharf"
DEFAULT_LUX_OFF_THRESHOLD: Final = 270.0

# 3) Manuelle-Übersteuerung-Erkennung für Rollos: bestätigungsbasiert wie die TRV-Override-Erkennung
# (_trv_cmd_pending) – IHC merkt sich den zuletzt gesendeten Sollwert, erkennt eine Abweichung erst
# wenn sie nach einer Bestätigungsfrist noch besteht, und lässt das Rollo dann in Ruhe statt es jeden
# Zyklus zurückzufahren. Re-arm nach einer festen Pause statt eines expliziten Reset-Triggers (Rollos
# haben keine "Zeitplan-Wechsel"-Entsprechung wie Zimmer).
CONF_SOLAR_COVER_OVERRIDE_REARM_MINUTES: Final = "solar_cover_override_rearm_minutes"  # global, min
DEFAULT_SOLAR_COVER_OVERRIDE_REARM_MINUTES: Final = 120

# 4) Blendschutz-Zone fürs TV/Bildschirm: bei niedrigem Sonnenwinkel (Nahe am Horizont, Richtung
# window_orientation) stärker runterfahren als die reine Heiz-/Kühllogik verlangen würde – eher
# Komfort- als Sicherheitsfeature, übersteuert daher nur passive_heat "voll offen", nicht aber die
# davor geprüfte Privatsphäre-Schließung/Fenster-offen/Wetter-Sicherheit/manuelle Übersteuerung.
# v2.6 – Loxone-Tageszyklus für Rollläden (Zimmer mit solar_passive_heat):
# nachts in der Heizsaison schließen (Wärmedämmung), morgens zu lassen bis die Sonne auf die
# Fassade kommt (spätestens zur angegebenen Uhrzeit), danach Sonnenwärme nutzen.
CONF_SOLAR_NIGHT_INSULATION_ENABLED: Final = "solar_night_insulation_enabled"  # global, bool
DEFAULT_SOLAR_NIGHT_INSULATION_ENABLED: Final = True
CONF_SOLAR_MORNING_MODE: Final = "solar_morning_mode"  # global, "sun" | "sunrise"
DEFAULT_SOLAR_MORNING_MODE: Final = "sun"
CONF_SOLAR_MORNING_LATEST_TIME: Final = "solar_morning_latest_time"  # global, "HH:MM"
DEFAULT_SOLAR_MORNING_LATEST_TIME: Final = "09:30"

CONF_SOLAR_GLARE_PROTECTION_ENABLED: Final = "solar_glare_protection_enabled"  # per room, bool
DEFAULT_SOLAR_GLARE_PROTECTION_ENABLED: Final = False
CONF_SOLAR_GLARE_MAX_ELEVATION: Final = "solar_glare_max_elevation"  # global, ° – Band 0..diesem Wert
DEFAULT_SOLAR_GLARE_MAX_ELEVATION: Final = 15.0
CONF_SOLAR_GLARE_POSITION: Final = "solar_glare_position"  # global, cover %
DEFAULT_SOLAR_GLARE_POSITION: Final = 30

# Roadmap 1.4 – Advanced room control
CONF_TEMP_CALIBRATION: Final = "temp_calibration"               # per-room sensor offset (°C)
CONF_ROOM_PRESENCE_ENTITIES: Final = "room_presence_entities"   # per-room presence list

# Roadmap 1.1 – Temperature history (7 days × 24 hours of hourly snapshots)
CONF_TEMP_HISTORY_SIZE: Final = 168                             # 7 × 24 hourly readings per room

# Outdoor temperature smoothing – moving average to prevent heating oscillation on fast sun/cloud changes
CONF_OUTDOOR_TEMP_SMOOTHING_MINUTES: Final = "outdoor_temp_smoothing_minutes"
DEFAULT_OUTDOOR_TEMP_SMOOTHING_MINUTES: Final = 30              # minutes of averaging window (0 = off)

# Roadmap 1.2 – Vacation assistant (date range for automatic vacation mode)
CONF_VACATION_START: Final = "vacation_start"    # ISO date string "YYYY-MM-DD"
CONF_VACATION_END: Final = "vacation_end"        # ISO date string "YYYY-MM-DD" (inclusive)
CONF_VACATION_CALENDAR: Final = "vacation_calendar"         # calendar.* entity to auto-detect vacation
CONF_VACATION_CALENDAR_KEYWORD: Final = "vacation_calendar_keyword"  # keyword to match in event summary
DEFAULT_VACATION_CALENDAR_KEYWORD: Final = "urlaub"

# v1.8 – Holiday / school-holiday calendar
CONF_HOLIDAY_CALENDAR: Final = "holiday_calendar"            # calendar.* entity for public holidays / school holidays
CONF_HOLIDAY_SCHEDULE_MODE: Final = "holiday_schedule_mode"  # "weekend" | "comfort"
DEFAULT_HOLIDAY_SCHEDULE_MODE: Final = "weekend"

# v1.3 – Predictive pre-heating (uses warmup history when available)
CONF_ADAPTIVE_PREHEAT_ENABLED: Final = "adaptive_preheat_enabled"
DEFAULT_ADAPTIVE_PREHEAT_ENABLED: Final = True

# v1.7 – Optimum Start: outdoor-temp-bucketed warmup learning + thermal mass (cooling rate)
CONF_OPTIMUM_START_ENABLED: Final = "optimum_start_enabled"
DEFAULT_OPTIMUM_START_ENABLED: Final = False  # opt-in

# v1.4 – ETA-based pre-heating
CONF_ETA_PREHEAT_ENABLED: Final = "eta_preheat_enabled"
DEFAULT_ETA_PREHEAT_ENABLED: Final = False
CONF_ETA_PREHEAT_THRESHOLD_MINUTES: Final = "eta_preheat_threshold_minutes"
DEFAULT_ETA_PREHEAT_THRESHOLD_MINUTES: Final = 90  # start preheating when arrival ≤ this many minutes away

# v1.5 – Tibber / dynamic price forecast attribute
CONF_PRICE_FORECAST_ATTRIBUTE: Final = "price_forecast_attribute"
DEFAULT_PRICE_FORECAST_ATTRIBUTE: Final = "today_prices"

# Defaults for new options
DEFAULT_SOLAR_SURPLUS_THRESHOLD: Final = 1000   # W
DEFAULT_SOLAR_BOOST_TEMP: Final = 1.0           # °C
DEFAULT_ENERGY_PRICE_THRESHOLD: Final = 0.30   # €/kWh
DEFAULT_ENERGY_PRICE_ECO_OFFSET: Final = 2.0   # °C

# Presence / away-mode reason
PRESENCE_AUTO_AWAY_REASON: Final = "presence_auto_away"

# Storage key
STORAGE_KEY: Final = f"{DOMAIN}.storage"
STORAGE_VERSION: Final = 1

# Frontend panel
PANEL_URL: Final = "intelligent-heating-control"
PANEL_TITLE: Final = "IHC"
PANEL_ICON: Final = "mdi:radiator"

# Days of week
DAYS_OF_WEEK: Final = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_NAMES_DE: Final = {
    "mon": "Montag",
    "tue": "Dienstag",
    "wed": "Mittwoch",
    "thu": "Donnerstag",
    "fri": "Freitag",
    "sat": "Samstag",
    "sun": "Sonntag",
}

# Attribute names (for extra state attributes)
ATTR_DEMAND: Final = "demand"
ATTR_TARGET_TEMP: Final = "target_temperature"
ATTR_CURRENT_TEMP: Final = "current_temperature"
ATTR_OUTDOOR_TEMP: Final = "outdoor_temperature"
ATTR_CURVE_TARGET: Final = "curve_target"
ATTR_SCHEDULE_ACTIVE: Final = "schedule_active"
ATTR_SCHEDULE_NAME: Final = "schedule_name"
ATTR_WINDOW_OPEN: Final = "window_open"
ATTR_ROOM_MODE: Final = "room_mode"
ATTR_OFFSET: Final = "offset"
ATTR_MANUAL_TEMP: Final = "manual_temperature"
ATTR_ROOMS: Final = "rooms"
ATTR_TOTAL_DEMAND: Final = "total_demand"
ATTR_HEATING_ACTIVE: Final = "heating_active"
ATTR_ROOMS_DEMANDING: Final = "rooms_demanding"
ATTR_SYSTEM_MODE: Final = "system_mode"

# Roadmap 2.0 – New features

# Boost-Modus (per room) – uses HA native climate boost preset
CONF_BOOST_DEFAULT_DURATION: Final = "boost_default_duration"  # minutes
DEFAULT_BOOST_DEFAULT_DURATION: Final = 60
CONF_BOOST_TEMP: Final = "boost_temp"  # °C target while boosted; 0 = disabled (falls back to comfort_temp)
DEFAULT_BOOST_TEMP: Final = 0.0

# Gäste-Modus
CONF_GUEST_DURATION_HOURS: Final = "guest_duration_hours"
DEFAULT_GUEST_DURATION_HOURS: Final = 24

# Startup-Gnadenfrist: Sekunden nach HA-Neustart, in denen unknown/unavailable
# Fenstersensoren (z.B. Zigbee noch nicht bereit) als "offen" behandelt werden.
CONF_STARTUP_GRACE_SECONDS: Final = "startup_grace_seconds"
DEFAULT_STARTUP_GRACE_SECONDS: Final = 60

# Rückkehr-Vorheizung: start heating N days before vacation end
CONF_VACATION_RETURN_PREHEAT_DAYS: Final = "vacation_return_preheat_days"
DEFAULT_VACATION_RETURN_PREHEAT_DAYS: Final = 0  # disabled

# Wettervorhersage
CONF_WEATHER_ENTITY: Final = "weather_entity"
CONF_WEATHER_COLD_THRESHOLD: Final = "weather_cold_threshold"  # °C below which cold warning shows
DEFAULT_WEATHER_COLD_THRESHOLD: Final = 0.0
CONF_WEATHER_COLD_BOOST: Final = "weather_cold_boost"          # °C added to target when cold warning
DEFAULT_WEATHER_COLD_BOOST: Final = 0.0                        # 0 = disabled by default

# HA Schedule-Entitäten pro Zimmer
CONF_HA_SCHEDULES: Final = "ha_schedules"
# Each entry is a dict:
#   entity          (str)  – schedule.* entity_id
#   temperature     (float)– target temp when schedule is ON
#   condition_entity(str)  – optional entity to check before using this schedule
#   condition_state (str)  – state the condition_entity must have (default "on")

# Schimmelschutz (mold protection) – per room
CONF_HUMIDITY_SENSOR: Final = "humidity_sensor"
CONF_MOLD_PROTECTION_ENABLED: Final = "mold_protection_enabled"
CONF_MOLD_HUMIDITY_THRESHOLD: Final = "mold_humidity_threshold"  # % above which risk is elevated
DEFAULT_MOLD_HUMIDITY_THRESHOLD: Final = 70.0
DEFAULT_MOLD_PROTECTION_ENABLED: Final = True

# Lüftungsempfehlung (ventilation advice) – global + per room
CONF_OUTDOOR_HUMIDITY_SENSOR: Final = "outdoor_humidity_sensor"
CONF_CO2_SENSOR: Final = "co2_sensor"               # per room – optional
CONF_CO2_THRESHOLD_GOOD: Final = "co2_threshold_good"
CONF_CO2_THRESHOLD_BAD: Final = "co2_threshold_bad"
DEFAULT_CO2_THRESHOLD_GOOD: Final = 800    # ppm – below = good air quality
DEFAULT_CO2_THRESHOLD_BAD: Final = 1200   # ppm – above = ventilation recommended
CONF_VENTILATION_ADVICE_ENABLED: Final = "ventilation_advice_enabled"
DEFAULT_VENTILATION_ADVICE_ENABLED: Final = True

# TRV-Sensordaten (per room – all optional)
# Temperatur-Blending: gewichteter Anteil der TRV-Eigentemperatur
CONF_TRV_TEMP_WEIGHT: Final = "trv_temp_weight"   # 0.0 = deaktiviert
DEFAULT_TRV_TEMP_WEIGHT: Final = 0.0
# Offset der TRV-Temperatur vor dem Blending (TRV sitzt nah am Heizkörper → misst wärmer)
CONF_TRV_TEMP_OFFSET: Final = "trv_temp_offset"   # °C – typisch negativ (z.B. -2.0)
DEFAULT_TRV_TEMP_OFFSET: Final = -2.0
# Minimaler Abstand zwischen zwei Funk-Befehlen an denselben TRV (Batterieschutz)
# 0 = deaktiviert (immer senden wenn Schwelle überschritten), Empfehlung: 300 s (5 min)
CONF_TRV_MIN_SEND_INTERVAL: Final = "trv_min_send_interval"  # Sekunden
DEFAULT_TRV_MIN_SEND_INTERVAL: Final = 0  # 0 = nur Temperatur-Hysterese aktiv (compat)

# Blueprint-Kompatibilität: Heizperiode-Steuerung via externe HA-Entität
CONF_HEATING_PERIOD_ENTITY: Final = "heating_period_entity"  # input_boolean.* → OFF = kein Heizen
# Wenn keine (verfügbare) heating_period_entity gesetzt ist, entscheidet IHC automatisch anhand
# eines gleitenden Mehrtage-Mittels der Außentemperatur (Hysterese) + Kälteprognose-Override
# (nutzt dieselbe CONF_FORECAST_COLDNIGHT_*-Logik wie die Sommerautomatik) - macht dem Namen
# "Intelligent Heating Control" alle Ehre, ohne den manuellen Schalter zu entfernen.
CONF_HEATING_PERIOD_AUTO_ENABLED: Final = "heating_period_auto_enabled"
DEFAULT_HEATING_PERIOD_AUTO_ENABLED: Final = True
CONF_HEATING_PERIOD_AUTO_LOW_TEMP: Final = "heating_period_auto_low_temp"
DEFAULT_HEATING_PERIOD_AUTO_LOW_TEMP: Final = 12.0  # °C Ø – darunter: Heizperiode aktiv
CONF_HEATING_PERIOD_AUTO_HIGH_TEMP: Final = "heating_period_auto_high_temp"
DEFAULT_HEATING_PERIOD_AUTO_HIGH_TEMP: Final = 16.0  # °C Ø – darüber: Heizperiode inaktiv
CONF_HEATING_PERIOD_AUTO_DAYS: Final = "heating_period_auto_days"
DEFAULT_HEATING_PERIOD_AUTO_DAYS: Final = 3  # Fenstergröße des gleitenden Mittels (Tage)
# Statt ein Zimmer nur still zu sperren: Benachrichtigung wenn die (aktive) Heizperiode ein Zimmer
# blockiert, das eigentlich heizen würde (Sommerautomatik ist ein bewusster Block, kein Hinweis nötig).
CONF_HEATING_PERIOD_NOTIFY_ENABLED: Final = "heating_period_notify_enabled"
DEFAULT_HEATING_PERIOD_NOTIFY_ENABLED: Final = True

# Heizgradtage (degree days): rides the same rolling daily-outdoor-temp-average
# infrastructure as the Heizperioden-Erkennung above. Accumulated into a single
# ever-increasing sensor (state_class total_increasing) so HA's own long-term
# statistics provide daily/monthly/yearly sums for free - no extra storage in IHC.
CONF_DEGREE_DAY_BASE_TEMP: Final = "degree_day_base_temp"
DEFAULT_DEGREE_DAY_BASE_TEMP: Final = 20.0  # °C Referenztemperatur (Gt = Basis − Tagesmittel)
CONF_DEGREE_DAY_THRESHOLD_TEMP: Final = "degree_day_threshold_temp"
DEFAULT_DEGREE_DAY_THRESHOLD_TEMP: Final = 15.0  # °C – nur Tage mit Tagesmittel darunter zählen

# Warmup-stall watchdog: notify when a room calls for heat far longer than its learned
# warmup time without actually warming up (see room_logic.py get_warmup_stall_info)
CONF_WARMUP_STALL_NOTIFY_ENABLED: Final = "warmup_stall_notify_enabled"
DEFAULT_WARMUP_STALL_NOTIFY_ENABLED: Final = True

# v2.6 – Sensorlose Fenstererkennung (Temperatursturz), nur für Zimmer ohne Fenstersensor
# (siehe window_auto_detect.py). Standard an - ein echter Sensor hat immer Vorrang.
CONF_WINDOW_AUTO_DETECT_ENABLED: Final = "window_auto_detect_enabled"
DEFAULT_WINDOW_AUTO_DETECT_ENABLED: Final = True  # nur Zimmer OHNE Fenstersensor
# v2.7 – Restwärme nutzen: lernt das Nachheizen des Heizkörpers und schließt das Ventil früher
CONF_AFTERHEAT_ENABLED: Final = "afterheat_enabled"
DEFAULT_AFTERHEAT_ENABLED: Final = True
# v2.7 – Monatsbericht (Verbrauch + Spar-Bilanz) als HA-Benachrichtigung am Monatsanfang
CONF_MONTHLY_REPORT_ENABLED: Final = "monthly_report_enabled"
DEFAULT_MONTHLY_REPORT_ENABLED: Final = True
EVENT_MONTHLY_REPORT: Final = "intelligent_heating_control_monthly_report"
CONF_WINDOW_AUTO_DETECT_DROP: Final = "window_auto_detect_drop"
DEFAULT_WINDOW_AUTO_DETECT_DROP: Final = 0.8          # °C Temperatursturz ...
CONF_WINDOW_AUTO_DETECT_MINUTES: Final = "window_auto_detect_minutes"
DEFAULT_WINDOW_AUTO_DETECT_MINUTES: Final = 6         # ... innerhalb dieser Minuten
CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES: Final = "window_auto_detect_hold_minutes"
DEFAULT_WINDOW_AUTO_DETECT_HOLD_MINUTES: Final = 20   # max. Dauer, danach heizt das Zimmer wieder

# v2.6 – ohne eingetragene Anwesenheits-Entitäten automatisch alle HA-Personen (person.*)
# mit Standortverfolgung nutzen; dann gilt mindestens PRESENCE_AUTO_MIN_DELAY_MINUTES Verzögerung.
CONF_PRESENCE_AUTO_PERSONS: Final = "presence_auto_persons"
DEFAULT_PRESENCE_AUTO_PERSONS: Final = True
PRESENCE_AUTO_MIN_DELAY_MINUTES: Final = 20

# v2.6 – Fenster-offen-Erinnerung (Persistent-Notification + Event), 0 = aus
CONF_WINDOW_REMINDER_MINUTES: Final = "window_reminder_minutes"
DEFAULT_WINDOW_REMINDER_MINUTES: Final = 15
EVENT_WINDOW_OPEN_TOO_LONG: Final = "intelligent_heating_control_window_open_too_long"

# v2.6 – globaler Spar-Regler: senkt alle Wohlfühl-/Zeitplan-Temperaturen um X °C
CONF_SAVING_OFFSET: Final = "saving_offset"
DEFAULT_SAVING_OFFSET: Final = 0.0

# ── v2.6 Komfort-Funktionen ──────────────────────────────────────────────────
# Raumfühler ins Thermostat (pro Zimmer, opt-in): Raumtemperatur an TRVs mit externem
# Fühler-Eingang senden (Sonoff TRVZB, Aqara E1, Bosch BTH-RA, Danfoss Ally, Shelly BLU TRV)
CONF_TRV_EXTERNAL_SENSOR_SYNC: Final = "trv_external_sensor_sync"
DEFAULT_TRV_EXTERNAL_SENSOR_SYNC: Final = False
DISPLAY_TARGET_HOLD_FACTOR: Final = 0.75      # v2.7.3: keep the sent step until |raw - sent| >= 0.75 step
EXTERNAL_SYNC_RESEND_S: Final = 1500        # Wert spätestens alle 25 min erneut senden
# Warm aufwachen (pro Zimmer opt-in, Wecker aus der HA-Companion-App: sensor.*_next_alarm)
CONF_WAKEUP_ENABLED: Final = "wakeup_enabled"
DEFAULT_WAKEUP_ENABLED: Final = False
CONF_WAKEUP_ALARM_ENTITIES: Final = "wakeup_alarm_entities"   # leer = automatisch alle *_next_alarm
CONF_WAKEUP_PREHEAT_MINUTES: Final = "wakeup_preheat_minutes"
DEFAULT_WAKEUP_PREHEAT_MINUTES: Final = 30
CONF_WAKEUP_COMFORT_MINUTES: Final = "wakeup_comfort_minutes"
DEFAULT_WAKEUP_COMFORT_MINUTES: Final = 60
# Wärmeempfinden pro Person: [{"person": "person.anna", "offset": 1.0}]
CONF_PERSON_PREFERENCES: Final = "person_preferences"
# "Mir ist kalt / warm"
CONF_FEEL_DURATION_MINUTES: Final = "feel_duration_minutes"
DEFAULT_FEEL_DURATION_MINUTES: Final = 120
CONF_FEEL_LEARNING_ENABLED: Final = "feel_learning_enabled"
DEFAULT_FEEL_LEARNING_ENABLED: Final = True
SERVICE_FEEL: Final = "feel"
SERVICE_RESET_COMFORT_LEARNING: Final = "reset_comfort_learning"

# ── v2.6 Verbrauch physikalisch (heat_output.py) ─────────────────────────────
CONF_HEATING_SYSTEM: Final = "heating_system"        # gas|oil|pellets|heatpump|district|electric
DEFAULT_HEATING_SYSTEM: Final = "gas"
CONF_HEATING_EFFICIENCY: Final = "heating_efficiency"  # 0 = automatisch nach Heizungsart (Wirkungsgrad bzw. JAZ)
CONF_DESIGN_FLOW_TEMP: Final = "design_flow_temp"      # 0 = automatisch nach Heizungsart (°C bei -12 °C außen)
CONF_FLOW_TEMP_SENSOR: Final = "flow_temp_sensor"      # optional: echter Vorlauf-Sensor
CONF_ENERGY_METER_ENTITY: Final = "energy_meter_entity"  # optional: Gas-/Wärme-/WP-Stromzähler (kWh oder m³)

# Anwesenheits-Verzögerung: Minuten bis Auto-Away nach Abwesenheit aller Personen
CONF_PRESENCE_AWAY_DELAY_MINUTES: Final = "presence_away_delay_minutes"
DEFAULT_PRESENCE_AWAY_DELAY_MINUTES: Final = 0  # 0 = sofort (rückwärtskompatibel)

# Ankunfts-Verzögerung: Minuten Wartezeit nach Ankunft bevor Komfort-Modus aktiv wird
CONF_PRESENCE_ARRIVE_DELAY_MINUTES: Final = "presence_arrive_delay_minutes"
DEFAULT_PRESENCE_ARRIVE_DELAY_MINUTES: Final = 0  # 0 = sofort (rückwärtskompatibel)

# Fester Timeout für manuelle Zimmer-Übersteuerung (ROOM_MODE_MANUAL) - unabhängig vom
# bestehenden Auto-Reset-bei-Zeitplan-Wechsel. 0 = aus (nur das bestehende Verhalten).
CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES: Final = "manual_override_timeout_minutes"
DEFAULT_MANUAL_OVERRIDE_TIMEOUT_MINUTES: Final = 0  # 0 = kein fester Timeout (rückwärtskompatibel)

# Pro-Zimmer PIR/Bewegungsmelder-Präsenz (unabhängig von person.* Tracking)
CONF_PRESENCE_SENSOR: Final = "presence_sensor"            # binary_sensor.* für Bewegungserkennung
CONF_PRESENCE_SENSOR_ON_DELAY: Final = "presence_sensor_on_delay"    # Sekunden bis Komfort (Sensor ON)
CONF_PRESENCE_SENSOR_OFF_DELAY: Final = "presence_sensor_off_delay"  # Sekunden bis Eco (Sensor OFF)
DEFAULT_PRESENCE_SENSOR_ON_DELAY: Final = 300   # 5 Minuten – verhindert kurze Bewegungen sofort Komfort
DEFAULT_PRESENCE_SENSOR_OFF_DELAY: Final = 300  # 5 Minuten – verhindert sofortige Eco bei kurzer Abwesenheit

# Fenster-Mindesttemperatur (pro Zimmer): Statt Frostschutz diese Temp bei offenem Fenster
CONF_WINDOW_OPEN_TEMP: Final = "window_open_temp"
DEFAULT_WINDOW_OPEN_TEMP: Final = 0.0  # 0 = Frostschutz-Temp verwenden (Legacy-Verhalten)

# Sollwert-Wiederherstellung nach Fenster schließen
CONF_WINDOW_RESTORE_MODE: Final = "window_restore_mode"
DEFAULT_WINDOW_RESTORE_MODE: Final = "schedule"   # "schedule" = Zeitplan neu berechnen | "previous" = letzten Sollwert vor Öffnung wiederherstellen
# v2.8 – tilt-capable window sensors (window_state.py)
CONF_WINDOW_TILT_MODE: Final = "window_tilt_mode"            # open | reduce | ignore
DEFAULT_WINDOW_TILT_MODE: Final = "open"                     # behaves like before: tilted = open
CONF_WINDOW_TILT_OFFSET: Final = "window_tilt_offset"
DEFAULT_WINDOW_TILT_OFFSET: Final = 3.0                      # °C less while tilted ("reduce")
CONF_WINDOW_TILT_OPEN_AFTER_MINUTES: Final = "window_tilt_open_after_minutes"
DEFAULT_WINDOW_TILT_OPEN_AFTER_MINUTES: Final = 0            # 0 = off; else long tilt counts as open
# v2.8 – Nebenraum-Modus / dew-point guard (dewpoint_guard.py)
CONF_DEWPOINT_GUARD_ENABLED: Final = "dewpoint_guard_enabled"
DEFAULT_DEWPOINT_GUARD_ENABLED: Final = False
CONF_WINDOW_GLAZING: Final = "window_glazing"                # triple | double | old_double | single
DEFAULT_WINDOW_GLAZING: Final = "double"
CONF_DEWPOINT_GUARD_SKIP_SLEEP: Final = "dewpoint_guard_skip_sleep"
DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP: Final = True
CONF_DEWPOINT_GUARD_VENTILATE_FIRST: Final = "dewpoint_guard_ventilate_first"
DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST: Final = True
CONF_SHOWER_DETECTION_ENABLED: Final = "shower_detection_enabled"
DEFAULT_SHOWER_DETECTION_ENABLED: Final = False

# Aggressiver Modus: Überhitzt TRV-Sollwert wenn Raum weit unter Soll (für träge TRVs)
CONF_AGGRESSIVE_MODE_ENABLED: Final = "aggressive_mode_enabled"
DEFAULT_AGGRESSIVE_MODE_ENABLED: Final = False
CONF_AGGRESSIVE_MODE_RANGE: Final = "aggressive_mode_range"    # °C unter Soll → aktiviert
DEFAULT_AGGRESSIVE_MODE_RANGE: Final = 2.0
CONF_AGGRESSIVE_MODE_OFFSET: Final = "aggressive_mode_offset"  # °C Überhöhung über Soll
DEFAULT_AGGRESSIVE_MODE_OFFSET: Final = 3.0

# Pro-Zimmer Temperaturschwelle: Heizt immer wenn Raumtemperatur darunter liegt (Blueprint: input_mode_room_temperature_threshold)
CONF_ROOM_TEMP_THRESHOLD: Final = "room_temp_threshold"  # °C, 0.0 = deaktiviert
DEFAULT_ROOM_TEMP_THRESHOLD: Final = 0.0

# Pro-Zimmer Ausnahme: dieses Zimmer heizt immer nach Zeitplan/Modus, auch wenn die (automatische
# oder manuelle) Heizperiode gerade inaktiv ist - z.B. Bad, das ganzjährig heizbar bleiben soll.
# Sommerautomatik bleibt davon unberührt (macht bei echter Sommerhitze ohnehin keinen Sinn).
CONF_ROOM_IGNORE_HEATING_PERIOD: Final = "room_ignore_heating_period"
DEFAULT_ROOM_IGNORE_HEATING_PERIOD: Final = False

# Pro-Zimmer dynamische Temperaturen via HA-Entitäten (Blueprint: input_temperature_comfort/eco)
CONF_COMFORT_TEMP_ENTITY: Final = "comfort_temp_entity"  # input_number.* für dynamischen Komfort-Sollwert
CONF_ECO_TEMP_ENTITY: Final = "eco_temp_entity"          # input_number.* für dynamischen Eco-Sollwert

# Komfort-Verlängerung: Wenn eine Entity im gewünschten Zustand ist, wird ein Zeitplan-Downgrade
# (Komfort → Eco/Schlaf) blockiert und die Komforttemperatur beibehalten.
CONF_COMFORT_EXTEND_ENTITY: Final = "comfort_extend_entity"  # entity_id (z.B. media_player.tv)
CONF_COMFORT_EXTEND_STATE: Final = "comfort_extend_state"    # Zustand der Verlängerung auslöst
DEFAULT_COMFORT_EXTEND_STATE: Final = "on"
CONF_COMFORT_EXTEND_ENTRIES: Final = "comfort_extend_entries"  # list[{entity, state}]

# Per-TRV Kalibrierung (pro Entität, ergänzt den Zimmer-weiten trv_temp_offset)
# Dict: {"climate.trv_schrank": -2.0, "climate.trv_fenster": 0.5}
CONF_TRV_CALIBRATIONS: Final = "trv_calibrations"

# Stuck-Valve-Erkennung: Wie lange (Sekunden) muss ein Ventil stuck bleiben
# bevor ein Alarm ausgelöst wird (Standard: 30 min = 1800s)
CONF_STUCK_VALVE_TIMEOUT: Final = "stuck_valve_timeout"
DEFAULT_STUCK_VALVE_TIMEOUT: Final = 1800  # 30 Minuten

# Kalkschutz: periodisches Ventil-Bewegen um Verkalkungs-Festfressen zu verhindern
CONF_LIMESCALE_PROTECTION_ENABLED: Final = "limescale_protection_enabled"
DEFAULT_LIMESCALE_PROTECTION_ENABLED: Final = False
CONF_LIMESCALE_INTERVAL_DAYS: Final = "limescale_interval_days"
DEFAULT_LIMESCALE_INTERVAL_DAYS: Final = 14  # alle 2 Wochen
CONF_LIMESCALE_TIME: Final = "limescale_time"
DEFAULT_LIMESCALE_TIME: Final = "10:00"      # Uhrzeit für Kalkschutz-Übung
CONF_LIMESCALE_DURATION_MINUTES: Final = "limescale_duration_minutes"
DEFAULT_LIMESCALE_DURATION_MINUTES: Final = 5  # Minuten vollständig geöffnet

# Backlog 2026-11-02 – Kessel-/Pumpen-Relais-Signal aus aggregiertem Raum-Wärmebedarf. Rein
# additiv zur bestehenden TRV-only-Steuerung (siehe Kapitel 1/14 CLAUDE.md) - TRVs regeln
# weiterhin jedes Zimmer einzeln, dieses Signal schaltet nur zusätzlich einen externen Kessel-/
# Pumpen-Schalter, für Nutzer die TRVs UND einen Wärmeerzeuger mit Ein/Aus-Signal haben.
CONF_BOILER_SWITCH_ENTITY: Final = "boiler_switch_entity"  # global, optional switch.*
CONF_BOILER_MIN_ON_SECONDS: Final = "boiler_min_on_seconds"
DEFAULT_BOILER_MIN_ON_SECONDS: Final = 300  # 5 min - gegen Kurztakten/Relais-Verschleiß
# Schimmelschutz-Aufschlag (+1 °C) darf das Eco-/Schlaf-/Abwesend-Maximum des Zimmers überschreiten
CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX: Final = "mold_boost_exceeds_preset_max"
DEFAULT_MOLD_BOOST_EXCEEDS_PRESET_MAX: Final = False
CONF_BOILER_MIN_OFF_SECONDS: Final = "boiler_min_off_seconds"
DEFAULT_BOILER_MIN_OFF_SECONDS: Final = 300

# v1.8 – Peak Shaving: stagger room demand activation after boiler start
CONF_PEAK_SHAVING_ENABLED: Final = "peak_shaving_enabled"
DEFAULT_PEAK_SHAVING_ENABLED: Final = False
CONF_PEAK_SHAVING_DELAY_MINUTES: Final = "peak_shaving_delay_minutes"
DEFAULT_PEAK_SHAVING_DELAY_MINUTES: Final = 3
# How far above current room temp a shaved room's TRV setpoint may rise during
# the staggered-start window - keeps the valve mostly closed (real load
# staggering) instead of fully opening like an unshaved room, without
# freezing the room out entirely while its sensor still reports a valid value.
PEAK_SHAVING_HOLD_MARGIN_C: Final = 1.0


# v1.7 – Heizgruppen: Zusammenfassen von Zimmern zu gemeinsam steuerbaren Gruppen
CONF_GROUPS: Final = "groups"           # Liste aller Gruppen-Konfigurationen
CONF_GROUP_ID: Final = "group_id"       # Interne Gruppen-ID (uuid)
CONF_GROUP_NAME: Final = "group_name"   # Anzeigename der Gruppe
CONF_GROUP_ROOMS: Final = "group_rooms" # Liste von room_ids die zu dieser Gruppe gehören

# Services (v1.7)
SERVICE_ADD_GROUP: Final = "add_group"
SERVICE_REMOVE_GROUP: Final = "remove_group"
SERVICE_UPDATE_GROUP: Final = "update_group"
SERVICE_SET_GROUP_MODE: Final = "set_group_mode"

# Fenster-Kaskade: Wenn dieses Zimmer zu lange gelüftet wird, andere Räume absenken
CONF_WINDOW_CASCADE_ROOMS: Final = "window_cascade_rooms"             # list[str] Ziel-Zimmer-IDs
CONF_WINDOW_CASCADE_DELAY_MINUTES: Final = "window_cascade_delay_minutes"  # int, Minuten bis Kaskade aktiv
CONF_WINDOW_CASCADE_OFFSET: Final = "window_cascade_offset"           # float, °C Absenkung in Zielräumen
DEFAULT_WINDOW_CASCADE_DELAY_MINUTES: Final = 30
DEFAULT_WINDOW_CASCADE_OFFSET: Final = 3.0

# v2.8 – solar-gain forecast, load shedding, weekly report (global); direct valve control (room)
CONF_SOLAR_GAIN_FORECAST_ENABLED: Final = "solar_gain_forecast_enabled"
DEFAULT_SOLAR_GAIN_FORECAST_ENABLED: Final = False
CONF_SOLAR_GAIN_OFFSET: Final = "solar_gain_offset"
DEFAULT_SOLAR_GAIN_OFFSET: Final = 1.0
CONF_SOLAR_GAIN_INCLUDE_PARTLY: Final = "solar_gain_include_partly"
DEFAULT_SOLAR_GAIN_INCLUDE_PARTLY: Final = False
CONF_LOAD_SHED_POWER_ENTITY: Final = "load_shed_power_entity"
CONF_LOAD_SHED_LIMIT_W: Final = "load_shed_limit_w"
DEFAULT_LOAD_SHED_LIMIT_W: Final = 0                 # 0 = off
CONF_LOAD_SHED_OFFSET: Final = "load_shed_offset"
DEFAULT_LOAD_SHED_OFFSET: Final = 2.0
# v3.0.0 – vorausschauendes Heizen nach Strompreis (price_planner.py) + §14a-EnWG-Dimmung
CONF_PRICE_PREHEAT_ENABLED: Final = "price_preheat_enabled"
DEFAULT_PRICE_PREHEAT_ENABLED: Final = False
CONF_PRICE_PREHEAT_MAX_K: Final = "price_preheat_max_k"
DEFAULT_PRICE_PREHEAT_MAX_K: Final = 1.5
# Feste Tarif-Zeitfenster (HT/NT-Tarif, §14a Modul 3) als Preisquelle ohne Stundenpreise,
# z. B. "17:00-20:00" oder "Mo-Fr 06:00-08:00; 22:00-06:00" (price_planner.parse_windows)
CONF_TARIFF_HIGH_WINDOWS: Final = "tariff_high_windows"
CONF_TARIFF_LOW_WINDOWS: Final = "tariff_low_windows"
CONF_GRID_DIMMING_ENTITY: Final = "grid_dimming_entity"     # on = Netzbetreiber dimmt (§14a)
CONF_GRID_DIMMING_OFFSET: Final = "grid_dimming_offset"
DEFAULT_GRID_DIMMING_OFFSET: Final = 1.0
# v3.0.0 (Beta) – Vorlauftemperatur nach Bedarf (flow_control.py): das Zimmer, das das wärmste
# Wasser braucht, bestimmt den Vorlauf. Ziel: number/input_number (Sollwert °C oder
# Verschiebung der Kesselkurve in K) oder script (bekommt beides als Variablen).
CONF_FLOW_CONTROL_ENABLED: Final = "flow_control_enabled"
DEFAULT_FLOW_CONTROL_ENABLED: Final = False
CONF_FLOW_CONTROL_ENTITY: Final = "flow_control_entity"
CONF_FLOW_CONTROL_MODE: Final = "flow_control_mode"         # setpoint | offset
DEFAULT_FLOW_CONTROL_MODE: Final = "setpoint"
CONF_FLOW_CONTROL_MIN: Final = "flow_control_min"           # °C
DEFAULT_FLOW_CONTROL_MIN: Final = 25.0
CONF_FLOW_CONTROL_MAX: Final = "flow_control_max"           # °C, 0 = Auslegungs-Vorlauf
DEFAULT_FLOW_CONTROL_MAX: Final = 0.0
# Ziel-Art: entity (number/input_number/script) oder opentherm_gw (Dienst
# opentherm_gw.set_control_setpoint, Gateway-ID leer = erstes geladenes Gateway)
CONF_FLOW_CONTROL_TARGET: Final = "flow_control_target"     # entity | opentherm_gw
DEFAULT_FLOW_CONTROL_TARGET: Final = "entity"
CONF_FLOW_CONTROL_GATEWAY: Final = "flow_control_gateway"
CONF_WEEKLY_REPORT_ENABLED: Final = "weekly_report_enabled"
DEFAULT_WEEKLY_REPORT_ENABLED: Final = False
EVENT_WEEKLY_REPORT: Final = "intelligent_heating_control_weekly_report"
CONF_DIRECT_VALVE_CONTROL: Final = "direct_valve_control"
DEFAULT_DIRECT_VALVE_CONTROL: Final = False
SERVICE_COPY_SCHEDULE: Final = "copy_schedule"
SERVICE_APPLY_SCHEDULE_SUGGESTION: Final = "apply_schedule_suggestion"
# v2.8 – science: EN 16798 running mean for the heating curve, setback limiter
CONF_OUTDOOR_RUNNING_MEAN_ENABLED: Final = "outdoor_running_mean_enabled"
DEFAULT_OUTDOOR_RUNNING_MEAN_ENABLED: Final = False
CONF_SETBACK_LIMIT_ENABLED: Final = "setback_limit_enabled"
DEFAULT_SETBACK_LIMIT_ENABLED: Final = False
# v2.8 – heating-engineer review: minimum-flow room, staggered closing, flatter default curve
CONF_MIN_FLOW_ROOM: Final = "min_flow_room"          # room id that is never closed while heating runs
MAX_CLOSES_PER_CYCLE: Final = 2                      # valve "close" moves per 60 s cycle (no boiler cycling)
# Room-temperature curve for NEW installs: the heat source's own flow curve already compensates
# outdoor temperature; the room target only needs ~0.5 K per 10 K for colder walls.
# v3.0.0 – the curve is the weather correction around this outdoor temperature: a room heats
# to its own Wohlfühltemperatur at 10 °C outside, plus curve(outdoor) - curve(10 °C).
CURVE_REFERENCE_OUTDOOR: Final = 10.0
DEFAULT_HEATING_CURVE_FLAT: Final = [
    {"outdoor_temp": -20.0, "target_temp": 22.0},
    {"outdoor_temp": -10.0, "target_temp": 21.5},
    {"outdoor_temp":   0.0, "target_temp": 21.0},
    {"outdoor_temp":  10.0, "target_temp": 20.5},
    {"outdoor_temp":  20.0, "target_temp": 20.0},
]
# v3.0.0 – update assistant: an installation updated from 2.x gets this notice once (config
# entry migration 1.2 -> 1.3). It keeps the curve that applied before, so the panel can show
# per room what the room heated to before and what it heats to now.
# {"version": "3.0.0", "old_curve": [points], "dismissed": bool}
CONF_UPGRADE_NOTICE: Final = "upgrade_notice"
UPGRADE_NOTICE_VERSION: Final = "3.0.0"
UPGRADE_COLD_OUTDOOR: Final = -10.0                  # second comparison column: a cold day
SERVICE_UPGRADE_REPORT: Final = "upgrade_report"
SERVICE_DISMISS_UPGRADE_NOTICE: Final = "dismiss_upgrade_notice"
# v3.0.0 – push to phones (companion app): IHC's notifications additionally as push messages
# with action buttons (push.py). Targets are notify services ("mobile_app_pixel_8").
CONF_PUSH_TARGETS: Final = "push_targets"
CONF_PUSH_KINDS: Final = "push_kinds"                # see push.KINDS
CONF_PUSH_QUIET_START: Final = "push_quiet_start"    # "HH:MM", "" = no quiet hours
DEFAULT_PUSH_QUIET_START: Final = "22:00"
CONF_PUSH_QUIET_END: Final = "push_quiet_end"
DEFAULT_PUSH_QUIET_END: Final = "07:00"
CONF_PUSH_ONLY_HOME: Final = "push_only_home"        # only phones whose device tracker is home
DEFAULT_PUSH_ONLY_HOME: Final = False
SERVICE_PUSH_TEST: Final = "push_test"
# v3.0.0 – heat-load and radiator check (heat_load.py): answer-only service with the data
# and a Markdown report for the heating installer
SERVICE_HEAT_CHECK_REPORT: Final = "heat_check_report"
# v3.0.0 – „Frag deine Heizung“ (ask.py): answer-only service, an everyday question in →
# a plain-language answer from IHC's own data out (panel card, voice blueprint)
SERVICE_ASK: Final = "ask"
# v3.0.0 – Fußbodenheizung (Beta, floor_heating.py): heating type per room. "floor" rooms
# switch actuators (switch./valve./input_boolean.) with time-proportional control, keep
# setbacks shallow, and can be shut by a floor/flow sensor (Estrich-Schutz). Floor
# thermostats (climate.*) keep receiving setpoints like TRVs.
CONF_HEATING_TYPE: Final = "heating_type"            # radiator | floor
DEFAULT_HEATING_TYPE: Final = "radiator"
HEATING_TYPES: Final = ["radiator", "floor"]
CONF_FLOOR_ACTUATORS: Final = "floor_actuators"
CONF_FLOOR_ACTUATOR_INVERTED: Final = "floor_actuator_inverted"  # normally open (stromlos offen)
DEFAULT_FLOOR_ACTUATOR_INVERTED: Final = False
CONF_FLOOR_TEMP_SENSOR: Final = "floor_temp_sensor"  # floor surface or floor-circuit flow sensor
CONF_FLOOR_MAX_TEMP: Final = "floor_max_temp"
DEFAULT_FLOOR_MAX_TEMP: Final = 29.0                 # EN 1264 living areas (bathroom 33)
CONF_FLOOR_CYCLE_MINUTES: Final = "floor_cycle_minutes"
DEFAULT_FLOOR_CYCLE_MINUTES: Final = 20
# v3.0.0 – Vor-/Rücklauffühler am Heizkörper (radiator_sensors.py): clamp-on sensors on a
# room's radiator pipes → measured spread (hydraulic balance) and real radiator output
CONF_RADIATOR_FLOW_SENSOR: Final = "radiator_flow_sensor"
CONF_RADIATOR_RETURN_SENSOR: Final = "radiator_return_sensor"
