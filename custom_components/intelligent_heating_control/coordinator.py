"""
Data coordinator for Intelligent Heating Control.

Responsible for:
- Reading outdoor temperature
- Calculating heating curve target
- Evaluating schedules per room
- Calculating effective target temp (curve + schedule + offset)
- Detecting window open events
- Aggregating demands via HeatingController
- Controlling heating/cooling switch entities
- Providing debug data for the frontend panel
"""
from __future__ import annotations

import logging
import math
import time
import uuid
from collections import deque
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from homeassistant.core import HomeAssistant, callback, Event

from . import savings as savings_mod
from .hydraulics import balance_hints, flow_recommendation, update_stats as hydraulic_update_stats
from .manual_cause import LOG_MAXLEN
from .comfort_physics import comfort_boost, felt as comfort_felt, running_mean as en16798_running_mean
from .comfort_physics import CORNER_FRSI, mould_level, mould_step, surface_rh
from . import setback as setback_mod, thermal_model as thermal_model_mod
from . import floor_heating as floor_mod
from . import heat_load as heat_load_mod, heat_output as heat_output_mod
from .const import CURVE_REFERENCE_OUTDOOR  # °C: where the heating curve is "neutral"
from .const import BACKUP_FORMAT
from . import load_shedding as load_shed_mod, occupancy as occupancy_mod, solar_forecast as solar_forecast_mod
from . import valve_control as valve_control_mod
from . import push as push_mod
from . import ask as ask_mod
from . import radiator_sensors as radiator_sensors_mod
from . import price_planner as price_planner_mod
from . import flow_control as flow_control_mod

# v3.0.0 – rooms that never pre-heat for an expensive stretch: fixed targets, set-back
# rooms (storing heat there defeats the set-back) and hand-set values
_PRICE_PREHEAT_SKIP = (
    "frost_protection", "system_off", "system_away", "system_vacation", "room_off", "room_away",
    "boost", "temp_threshold_override", "eco", "sleep", "ha_schedule_eco", "ha_schedule_sleep",
    "ha_schedule_away", "schedule_eco", "schedule_sleep", "schedule_away", "room_presence_away",
    "pir_absence",
)
from .weekly_report import text as weekly_report_text
from .dewpoint_guard import (
    DRYING_MINUTES, DRYING_RAISE_K, SHOWER_WINDOW_MIN, detect_shower,
    evaluate as dewpoint_evaluate, guard_target as dewpoint_guard_target, step as dewpoint_step,
)
from .afterheat import add_sample as afterheat_add_sample, coast_setpoint, coast_step, learned as afterheat_learned, update_tracker as afterheat_update_tracker
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.util import dt as dt_util
from homeassistant.helpers import issue_registry as ir

# Mixin imports – each mixin contains a focused group of methods
from .presence_manager import PresenceManagerMixin
from .window_manager import WindowManagerMixin
from .trv_controller import TRVControllerMixin
from .room_logic import RoomLogicMixin
from .decision_reason import get_decision_reason, get_no_heat_reason
from .energy_manager import EnergyManagerMixin
from .comfort_manager import ComfortManagerMixin
from .vacation_manager import VacationManagerMixin
from .climate_adjustments import ClimateAdjustmentsMixin
from .solar_cover_manager import SolarCoverManagerMixin

from .const import (
    DISPLAY_TARGET_HOLD_FACTOR,
    CONF_ROOM_OFFSET,
    CONF_ROOM_QM,
    CONF_FLOW_TEMP_SENSOR,
    CONF_MIN_FLOW_ROOM,
    MAX_CLOSES_PER_CYCLE,
    CONF_OUTDOOR_RUNNING_MEAN_ENABLED,
    DEFAULT_OUTDOOR_RUNNING_MEAN_ENABLED,
    CONF_SETBACK_LIMIT_ENABLED,
    DEFAULT_SETBACK_LIMIT_ENABLED,
    CONF_COMFORT_TEMP_ENTITY,
    CONF_WINDOW_ORIENTATION,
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
    CONF_GRID_DIMMING_ENTITY,
    CONF_GRID_DIMMING_OFFSET,
    DEFAULT_GRID_DIMMING_OFFSET,
    CONF_WEEKLY_REPORT_ENABLED,
    DEFAULT_WEEKLY_REPORT_ENABLED,
    EVENT_WEEKLY_REPORT,
    CONF_DIRECT_VALVE_CONTROL,
    CONF_FLOOR_MAX_TEMP,
    DEFAULT_FLOOR_MAX_TEMP,
    DEFAULT_DIRECT_VALVE_CONTROL,
    CONF_WINDOW_TILT_OFFSET,
    DEFAULT_WINDOW_TILT_OFFSET,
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
    UPDATE_INTERVAL,
    CONF_OUTDOOR_TEMP_SENSOR,
    CONF_HEATING_CURVE,
    CONF_ROOMS,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_TEMP_SENSOR,
    CONF_TEMP_SENSORS,
    CONF_COVER_ENTITIES,
    CONF_VALVE_ENTITY,
    CONF_RADIATOR_FLOW_SENSOR,
    CONF_RADIATOR_RETURN_SENSOR,
    CONF_DEADBAND,
    CONF_WINDOW_SENSOR,
    CONF_WINDOW_SENSORS,
    CONF_VALVE_ENTITIES,
    CONF_SCHEDULES,
    CONF_MIN_TEMP,
    CONF_MAX_TEMP,
    STORAGE_KEY,
    CONF_CURVE_POINTS,
    CONF_SUMMER_MODE_ENABLED,
    CONF_SUMMER_THRESHOLD,
    CONF_HEATING_PERIOD_ENTITY,
    CONF_HEATING_PERIOD_AUTO_ENABLED,
    DEFAULT_HEATING_PERIOD_AUTO_ENABLED,
    CONF_HEATING_PERIOD_AUTO_LOW_TEMP,
    DEFAULT_HEATING_PERIOD_AUTO_LOW_TEMP,
    CONF_HEATING_PERIOD_AUTO_HIGH_TEMP,
    DEFAULT_HEATING_PERIOD_AUTO_HIGH_TEMP,
    CONF_HEATING_PERIOD_AUTO_DAYS,
    DEFAULT_HEATING_PERIOD_AUTO_DAYS,
    CONF_ROOM_IGNORE_HEATING_PERIOD,
    DEFAULT_ROOM_IGNORE_HEATING_PERIOD,
    CONF_HEATING_PERIOD_NOTIFY_ENABLED,
    DEFAULT_HEATING_PERIOD_NOTIFY_ENABLED,
    CONF_DEGREE_DAY_BASE_TEMP,
    DEFAULT_DEGREE_DAY_BASE_TEMP,
    CONF_DEGREE_DAY_THRESHOLD_TEMP,
    DEFAULT_DEGREE_DAY_THRESHOLD_TEMP,
    CONF_PRESENCE_AWAY_DELAY_MINUTES,
    DEFAULT_PRESENCE_AWAY_DELAY_MINUTES,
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
    CONF_OFF_USE_FROST_PROTECTION,
    CONF_SUN_ENTITY,
    CONF_FELT_TEMP_ADJUSTMENT_ENABLED,
    DEFAULT_FELT_TEMP_ADJUSTMENT_ENABLED,
    CONF_FELT_TEMP_ADJUSTMENT_MAX,
    DEFAULT_FELT_TEMP_ADJUSTMENT_MAX,
    # Roadmap 1.3 – Energy
    CONF_ENERGY_PRICE_ENTITY,
    CONF_ENERGY_PRICE_ECO_OFFSET,
    DEFAULT_ENERGY_PRICE_ECO_OFFSET,
    # Roadmap 1.4
    CONF_ROOM_PRESENCE_ENTITIES,
    # Roadmap 1.1
    CONF_TEMP_HISTORY_SIZE,
    CONF_OUTDOOR_TEMP_SMOOTHING_MINUTES,
    DEFAULT_OUTDOOR_TEMP_SMOOTHING_MINUTES,
    CONF_STARTUP_GRACE_SECONDS,
    DEFAULT_STARTUP_GRACE_SECONDS,
    DEFAULT_SUMMER_THRESHOLD,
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
    DEFAULT_OFF_USE_FROST_PROTECTION,
    DEFAULT_DEADBAND,
    DEFAULT_MIN_TEMP,
    DEFAULT_MAX_TEMP,
    DEFAULT_HEATING_CURVE_FLAT,
    CONF_UPGRADE_NOTICE,
    ROOM_MODE_AUTO,
    ROOM_MODE_COMFORT,
    ROOM_MODE_SLEEP,
    ROOM_MODE_OFF,
    ROOM_MODE_MANUAL,
    SYSTEM_MODES,
    SYSTEM_MODE_AUTO,
    SYSTEM_MODE_OFF,
    SYSTEM_MODE_AWAY,
    SYSTEM_MODE_VACATION,
    SYSTEM_MODE_HEAT,
    # Roadmap 1.2 – Vacation assistant
    SYSTEM_MODE_GUEST,
    CONF_GUEST_DURATION_HOURS,
    DEFAULT_GUEST_DURATION_HOURS,
    CONF_WEATHER_ENTITY,

    CONF_HA_SCHEDULES,
    CONF_ECO_MAX_TEMP,
    CONF_SLEEP_MAX_TEMP,
    CONF_SLEEP_TEMP_PROFILE,
    CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX,
    DEFAULT_MOLD_BOOST_EXCEEDS_PRESET_MAX,
    CONF_AWAY_MAX_TEMP,
    DEFAULT_ECO_MAX_TEMP,
    DEFAULT_SLEEP_MAX_TEMP,
    DEFAULT_AWAY_MAX_TEMP,
    CONF_HUMIDITY_SENSOR,
    # Ventilation advice
    CONF_CO2_SENSOR,
    # Per-room energy / HKV
    CONF_RADIATOR_KW,
    DEFAULT_RADIATOR_KW,
    # v1.3 – Predictive pre-heat
    CONF_OPTIMUM_START_ENABLED,
    DEFAULT_OPTIMUM_START_ENABLED,
    # v1.4 – ETA pre-heat, vacation calendar
    # v1.8 – Holiday calendar
    CONF_HOLIDAY_CALENDAR,
    CONF_HOLIDAY_SCHEDULE_MODE,
    DEFAULT_HOLIDAY_SCHEDULE_MODE,
    # v1.8 – Peak Shaving
    CONF_PEAK_SHAVING_ENABLED,
    DEFAULT_PEAK_SHAVING_ENABLED,
    CONF_PEAK_SHAVING_DELAY_MINUTES,
    DEFAULT_PEAK_SHAVING_DELAY_MINUTES,
    PEAK_SHAVING_HOLD_MARGIN_C,
    CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES,
    DEFAULT_MANUAL_OVERRIDE_TIMEOUT_MINUTES,
    CONF_WARMUP_STALL_NOTIFY_ENABLED,
    DEFAULT_WARMUP_STALL_NOTIFY_ENABLED,
    CONF_WINDOW_AUTO_DETECT_ENABLED,
    DEFAULT_WINDOW_AUTO_DETECT_ENABLED,
    CONF_AFTERHEAT_ENABLED,
    DEFAULT_AFTERHEAT_ENABLED,
    CONF_MONTHLY_REPORT_ENABLED,
    DEFAULT_MONTHLY_REPORT_ENABLED,
    EVENT_MONTHLY_REPORT,
    CONF_STATIC_ENERGY_PRICE,
    CONF_WINDOW_REMINDER_MINUTES,
    CONF_PUSH_TARGETS,
    CONF_PUSH_KINDS,
    CONF_PUSH_QUIET_START,
    DEFAULT_PUSH_QUIET_START,
    CONF_PUSH_QUIET_END,
    DEFAULT_PUSH_QUIET_END,
    CONF_PUSH_ONLY_HOME,
    DEFAULT_PUSH_ONLY_HOME,
    DEFAULT_WINDOW_REMINDER_MINUTES,
    EVENT_WINDOW_OPEN_TOO_LONG,
    CONF_SAVING_OFFSET,
    DEFAULT_SAVING_OFFSET,
    CONF_TRV_EXTERNAL_SENSOR_SYNC,
    DEFAULT_TRV_EXTERNAL_SENSOR_SYNC,
    CONF_WAKEUP_ENABLED,
    DEFAULT_WAKEUP_ENABLED,
    CONF_WAKEUP_ALARM_ENTITIES,
    CONF_WAKEUP_PREHEAT_MINUTES,
    DEFAULT_WAKEUP_PREHEAT_MINUTES,
    CONF_WAKEUP_COMFORT_MINUTES,
    DEFAULT_WAKEUP_COMFORT_MINUTES,
    CONF_PERSON_PREFERENCES,
    CONF_FEEL_DURATION_MINUTES,
    DEFAULT_FEEL_DURATION_MINUTES,
    CONF_FEEL_LEARNING_ENABLED,
    DEFAULT_FEEL_LEARNING_ENABLED,
    CONF_WINDOW_AUTO_DETECT_DROP,
    DEFAULT_WINDOW_AUTO_DETECT_DROP,
    CONF_WINDOW_AUTO_DETECT_MINUTES,
    DEFAULT_WINDOW_AUTO_DETECT_MINUTES,
    CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES,
    DEFAULT_WINDOW_AUTO_DETECT_HOLD_MINUTES,
    # Backlog 2026-11-02 – Decision-Sensor pro Zimmer + Event
    EVENT_DECISION_CHANGED,
    # v1.5 – Price forecast
    CONF_PRICE_FORECAST_ATTRIBUTE,
    DEFAULT_PRICE_FORECAST_ATTRIBUTE,
    # v2.x – per-room advanced settings
    # TRV sensor data integration
    CONF_AGGRESSIVE_MODE_ENABLED,
    DEFAULT_AGGRESSIVE_MODE_ENABLED,
    CONF_AGGRESSIVE_MODE_RANGE,
    DEFAULT_AGGRESSIVE_MODE_RANGE,
    CONF_AGGRESSIVE_MODE_OFFSET,
    DEFAULT_AGGRESSIVE_MODE_OFFSET,
    # v1.7 – Heizgruppen
    CONF_GROUPS,
    CONF_GROUP_ID,
    CONF_GROUP_NAME,
    CONF_GROUP_ROOMS,
)
from .heating_curve import HeatingCurve
from .window_auto_detect import new_state as window_auto_new_state, update_auto_window
from . import comfort_learning
from .heating_controller import HeatingController

_LOGGER = logging.getLogger(__name__)

# TRV battery-save: minimum temperature change before sending a new setpoint to TRV
TRV_TEMP_HYSTERESIS = 0.3       # °C – only send update if setpoint changes by at least this much
TRV_LARGE_CHANGE_THRESHOLD = 1.0  # °C – above this, always send immediately (mode change etc.)
TRV_SETPOINT_STEP = 0.5         # °C – quantise setpoint to TRV resolution (most TRVs: 0.5 °C)

# Multi-sensor room temp averaging (see _get_room_temp_sensors_reading): how much more a
# sensor's weight counts while its paired presence_entity reads occupied
TEMP_SENSOR_OCCUPIED_WEIGHT_BOOST = 3.0


class IHCCoordinator(
    PresenceManagerMixin,
    WindowManagerMixin,
    TRVControllerMixin,
    RoomLogicMixin,
    EnergyManagerMixin,
    ComfortManagerMixin,
    VacationManagerMixin,
    ClimateAdjustmentsMixin,
    SolarCoverManagerMixin,
    DataUpdateCoordinator,
):
    """Central coordinator for Intelligent Heating Control."""

    def __init__(self, hass: HomeAssistant, config_entry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
        )
        self._config_entry = config_entry
        self._entry_id = config_entry.entry_id

        # Persistent storage for runtime state
        self._store: Store = Store(hass, 1, f"{STORAGE_KEY}.{config_entry.entry_id}")

        # Runtime state (persisted via Store)
        self._system_mode: str = SYSTEM_MODE_AUTO
        self._room_modes: Dict[str, str] = {}
        self._room_manual_temps: Dict[str, float] = {}
        # Manual-override tracking: reset to AUTO on schedule transition
        self._room_manual_since: Dict[str, datetime] = {}       # room_id → when manual was set
        self._room_manual_period_key: Dict[str, str] = {}       # room_id → "start|end" snapshot
        self._room_manual_sched_states: Dict[str, Dict[str, str]] = {}  # room_id → {schedule entity: state}
        # v2.7.1 – why a room went to manual (manual_cause.py): current trigger per room,
        # a short persisted log, IHC's own command contexts and recent TRV setpoint steps
        self._manual_trigger: Dict[str, dict] = {}
        self._display_target_prev: Dict[str, float] = {}   # v2.7.3 rounding hysteresis
        # v2.8 – tilted windows + dew-point guard
        self._window_tilted_since: Dict[str, float] = {}
        self._window_tilt_reduce: Dict[str, bool] = {}
        self._window_level: Dict[str, str] = {}
        self._dewpoint_state: Dict[str, dict] = {}
        self._humidity_samples: Dict[str, deque] = {}
        self._drying_until: Dict[str, float] = {}
        self._ventilate_notified: set = set()
        # v2.8 – load shedding, occupancy learning, direct valve control, weekly report
        self._load_shed_active: bool = False
        self._load_shed_below_since: Optional[float] = None
        # v3.0.0 – §14a dimming signal and the price planner's next expensive stretch
        self._grid_dimmed: bool = False
        self._price_block: Optional[dict] = None
        self._price_block_at: Optional[datetime] = None
        self._price_source: Optional[str] = None      # "prices" | "tariff" (fixed tariff windows)
        self._occupancy: Dict[str, dict] = {}
        self._valve_limit_last: Dict[str, int] = {}
        # v3.0.0 – Fußbodenheizung (floor_heating.py): PI controller, PWM and actuator
        # command state per room/entity, open time summed for the RC model, screed protection
        self._floor_ctrl: Dict[str, dict] = {}
        self._floor_pwm: Dict[str, dict] = {}
        self._floor_sent: Dict[str, tuple] = {}
        self._floor_on_acc: Dict[str, dict] = {}
        self._floor_protect: Dict[str, bool] = {}
        self._week: dict = {}
        # v2.8 – science: mould index, RC model, setback advice
        self._mould_index: Dict[str, float] = {}
        self._mould_last_ts: Dict[str, float] = {}
        self._thermal_models: Dict[str, dict] = {}
        self._thermal_last: Dict[str, tuple] = {}
        # v3.0.0 heat-load check: mean radiator output factor while heating (heat_load.py)
        self._heat_conditions: Dict[str, dict] = {}
        self._heat_check_summary: dict = {}
        self._model_warmup: Dict[str, float] = {}
        self._manual_log: list = []
        self._ihc_context_ids: deque = deque(maxlen=400)
        self._trv_setpoint_changes: Dict[str, deque] = {}
        self._trv_listener_unsub: Optional[Any] = None
        self._trv_listener_entities: set = set()
        self._window_open_counters: Dict[str, int] = {}  # room_id → consecutive drops
        self._boost_until: Dict[str, datetime] = {}  # room_id → boost expiry time
        self._room_pre_boost_mode: Dict[str, str] = {}  # room_id → mode before boost
        # Backlog 2026-11-02 – Kindersicherung: room_id → locked. Runtime state like
        # room_mode (toggled via switch.ihc_<room>_kindersicherung, not config_flow).
        self._room_child_locks: Dict[str, bool] = {}
        # HA schedule.* entities already warned about (logged once, not every 60s cycle)
        self._ha_schedule_warned: set = set()  # entity_ids already warned about

        # Presence-based auto-away
        self._presence_away_active: bool = False  # True when auto-away triggered by presence
        self._presence_away_pending_since = None  # datetime when all persons left (for delay)
        self._presence_arrive_pending_since = None  # datetime when someone arrived (for arrival delay)

        # PIR/motion sensor tracking per room: {room_id: datetime_of_last_motion}
        self._pir_last_on: Dict[str, Any] = {}   # when PIR last detected motion
        self._pir_last_off: Dict[str, Any] = {}  # when PIR last saw no motion

        # Roadmap 1.2 – Vacation assistant: track auto-vacation mode
        self._vacation_auto_active: bool = False  # True when activated by date range
        self._vacation_dismissed_range: Optional[str] = None  # "start|end" left by hand (early return)

        # Roadmap 2.0 – Guest mode
        self._guest_mode_active: bool = False
        self._guest_mode_until: Optional[datetime] = None  # auto-revert time

        # Roadmap 2.0 – Vacation return pre-heat: switched to AUTO N days before vac_end
        self._return_preheat_active: bool = False

        # Energy / runtime tracking
        self._heating_started_at: Optional[datetime] = None
        self._heating_runtime_today: float = 0.0       # total seconds today
        self._heating_runtime_yesterday: float = 0.0   # total seconds yesterday (Roadmap 2.0)
        self._room_demand_started: Dict[str, datetime] = {}  # room_id → when demand went > 0
        self._room_runtime_today: Dict[str, float] = {}      # room_id → seconds today
        self._room_runtime_yesterday: Dict[str, float] = {}  # room_id → seconds yesterday
        self._runtime_day: int = dt_util.now().day             # to detect day rollover
        # HKV (Heizkostenverteiler) – per-room reading at start of current day
        self._hkv_day_start: Dict[str, Optional[float]] = {}  # room_id → Einheiten at 00:00

        # Flag: suppress the update_listener reload for internal option writes
        self._suppress_reload: bool = False

        # Roadmap 1.1 – Temperature history per room (deque of (ts_iso, temp) tuples)
        self._temp_history: Dict[str, deque] = {}
        # Target temperature history (same format/cadence as _temp_history)
        self._target_history: Dict[str, deque] = {}
        # Track when history was last persisted (save at most once per hour)
        self._history_last_saved: Optional[datetime] = None

        # Roadmap 1.1 – Warmup tracking (for predictive pre-heating)
        self._warmup_start: Dict[str, Any] = {}                    # room_id → (start_time, outdoor_temp)
        self._warmup_history: Dict[str, List[float]] = {}          # room_id → flat warmup minutes (compat)

        # v1.7 – Optimum Start: outdoor-temp-bucketed warmup history
        self._warmup_history_by_temp: Dict[str, Dict[int, List[float]]] = {}  # room_id → {bucket→[minutes]}

        # v1.7 – Thermal mass: cooling rate tracking
        self._cooling_rate_history: Dict[str, List[float]] = {}    # room_id → [rate, ...]
        self._cooling_start: Dict[str, tuple] = {}                  # room_id → (start_time, start_temp, outdoor)
        self._cooling_prev_demand: Dict[str, float] = {}            # room_id → demand from last cycle

        # Roadmap 2.1 backlog – passive-solar sun-angle hysteresis: was this room's cover
        # logic already "armed" last cycle? (wider exit tolerance while True, see solar_cover_manager.py)
        self._solar_cover_armed: Dict[str, bool] = {}
        # Rollo-Backlog 2026-10-15: manual-override detection (cover_entity keyed, not persisted -
        # transient like _room_demand_started, resets cleanly on HA restart) + rolling lux buffers.
        self._cover_cmd_pending: Dict[str, dict] = {}     # cover_entity -> {"position", "sent_at"}
        self._cover_override_since: Dict[str, "datetime"] = {}  # cover_entity -> when override was detected
        self._cover_confirmed: Dict[str, int] = {}  # cover_entity -> position IHC sent and the cover reached
        self._lux_buffer: Dict[str, "deque"] = {}         # room_id -> deque of recent lux readings

        # Heating-automation backlog – warmup-stall watchdog: room_id → (start_time, start_temp)
        # while demand > 0, see room_logic.py _update_warmup_stall_tracking / get_warmup_stall_info
        self._warmup_stall_start: Dict[str, tuple] = {}
        self._warmup_stall_notified_rooms: set = set()

        # TRV offset calibration assistant: room-sensor-minus-TRV samples taken
        # while idle (demand == 0, window closed), used to suggest a
        # trv_temp_offset value instead of making the user guess it.
        self._trv_offset_samples: Dict[str, List[float]] = {}      # room_id → [room_temp - trv_avg, ...]
        # v2.7 – Restwärme nutzen: learning state, samples [[overshoot, minutes], ...], coast state
        self._afterheat_state: Dict[str, dict] = {}
        self._afterheat_samples: Dict[str, list] = {}
        self._afterheat_coast: Dict[str, dict] = {}
        # v2.7 – hydraulic balancing: per-room valve statistics while heating
        self._hydraulic_stats: Dict[str, dict] = {}
        self._flow_recommendation: Optional[dict] = None
        # v3.0.0 – clamp-on flow/return sensors: running spread statistics per room
        self._spread_stats: Dict[str, dict] = {}
        self._spread_info: Dict[str, dict] = {}
        # v2.7 – Spar-Bilanz + Monatsbericht: {"month": "YYYY-MM", "heat": {cat: kWh}, "consumption": kWh}
        self._savings_month: dict = {}
        self._savings_prev: dict = {}
        self._savings_last_ts: Optional[float] = None

        # v1.4 – Vacation calendar last-check (to avoid calling service every minute)
        self._vac_calendar_last_check: Optional[int] = None  # day-of-year

        # TRV battery save: track last sent temperature per entity to avoid unnecessary updates
        self._last_sent_temps: Dict[str, float] = {}  # entity_id → last sent temperature
        self._stagger_last_target: Dict[str, float] = {}  # room_id → last normal-branch setpoint (staggered closing)
        # TRV battery save: track timestamp of last actual send per entity (for time throttle)
        self._last_sent_times: Dict[str, float] = {}  # entity_id → monotonic time of last send
        # Manual override detection: track timestamp of last send per entity (for fallback timeout)
        self._trv_command_sent_at: Dict[str, float] = {}
        # Confirmation-based override guard: when IHC sends a new setpoint, suppress override
        # detection until the TRV *confirms* the command by reporting back the expected value.
        # This replaces the old time-based grace period and handles slow TRVs correctly
        # (e.g. Homematic TRVs that only update every 5–10 min via duty cycle).
        # Key = entity_id, value = the setpoint IHC sent that we're waiting to be confirmed.
        self._trv_cmd_pending: Dict[str, float] = {}
        # Fallback: if TRV never confirms within this many seconds (connectivity issue), give up
        # waiting and reset the baseline to the TRV's current reported value.
        self._trv_confirm_timeout: int = 600  # 10 minutes
        # On startup skip one cycle so _last_sent_temps can be pre-populated from TRV states
        # before the manual-override detector runs (prevents false "manual override" alerts)
        self._startup_cycles_remaining: int = 1
        # Startup grace: track the real wall-clock time when the first update cycle ran.
        # During this window all TRVs are held at frost-protection temp and the heating
        # switch stays off so we never blast heat before window sensors have reported.
        self._startup_time: Optional[datetime] = None

        # Fenster-Kaskade: Tracking wann welches Zimmer-Fenster geöffnet wurde
        self._window_opened_at: Dict[str, Optional[datetime]] = {}   # room_id → datetime when window opened
        # Fenster-Kaskade: aktive Absenkungen in Zielräumen {target_room_id → (offset°C, source_room_name)}
        self._window_cascade_active: Dict[str, tuple] = {}

        # Save debounce: avoid hammering the .storage/ file on bursts of rapid mode changes.
        # All save requests are coalesced into a single write after _SAVE_DEBOUNCE_SECONDS.
        self._SAVE_DEBOUNCE_SECONDS: int = 30

        # Reconnect guard: entities that were unavailable/unknown last cycle → skip override detection
        self._trv_unavailable_entities: set = set()

        # Stuck-valve detection: entity_id → monotonic time when stuck condition first appeared
        self._trv_stuck_since: Dict[str, float] = {}
        # Grace period after sending a command before stuck-valve detection may fire (seconds)
        self._trv_command_grace: int = 300  # 5 minutes – give TRV time to physically open

        # Kalkschutz: entity_id → date of last exercise
        self._limescale_last_exercise: Dict[str, Any] = {}
        # Kalkschutz: entity_id → monotonic time when exercise started (None = not in progress)
        self._limescale_in_progress: Dict[str, float] = {}

        # ETA preheat: last computed eta_minutes (shared across room loop)
        self._current_eta_minutes: Optional[float] = None

        # Window timing: track when window was first seen open/closed (timestamp)
        self._window_open_since: Dict[str, Optional[float]] = {}   # room_id → epoch when opened
        self._window_closed_since: Dict[str, Optional[float]] = {} # room_id → epoch when closed
        # Brief-reopen guard: saves opening time when window closes, restored on quick reopen
        self._window_prev_open_since: Dict[str, Optional[float]] = {}
        self._window_closed_at: Dict[str, Optional[float]] = {}    # always set when window closes
        # Window restore mode: track per-room state to detect open→closed transitions
        self._prev_window_open: Dict[str, bool] = {}               # room_id → was window open last cycle
        self._pre_window_temps: Dict[str, float] = {}              # room_id → target_temp before window opened
        self._window_restore_hold: Dict[str, tuple] = {}           # room_id → (restored temp, base decision at close)
        self._window_auto_state: Dict[str, dict] = {}              # room_id → window_auto_detect state (v2.6)
        # Persisted fields that used to exist only after async_load_runtime_state() found a
        # non-empty store - on a fresh install every save crashed with AttributeError, so
        # modes/boosts/history were never persisted until the first midnight rollover.
        self._smart_meter_day_start = None
        self._room_heat_kwh_today: Dict[str, float] = {}       # v2.6 integrated heat (kWh)
        self._room_final_kwh_yesterday: Dict[str, float] = {}  # v2.6 frozen at midnight
        self._energy_calibration_factor: float = 1.0           # v2.6 meter calibration
        self._flow_temp_now: Optional[float] = None
        self._curve_adaptation_delta: float = 0.0
        self._outdoor_temp_source: Optional[str] = None            # "sensor:<id>" | "weather:<id>" | None (v2.6)
        self._window_open_since_wall: Dict[str, datetime] = {}     # room_id -> when the window opened (reminder)
        self._window_reminder_sent: set = set()
        self._mould_notified: set = set()                           # rooms with a mould notification (2.8.6)
        self._legacy_warning_issues_purged: bool = False
        self._repair_issues: set = set()                            # active issue_registry ids (v2.6)
        self._unavailable_since: Dict[str, datetime] = {}
        self._repair_check_counter = 0
        self._logged_once: set = set()
        # v2.6 comfort features
        self._feel_temp: Dict[str, list] = {}       # room_id -> [offset, until ISO]  ("Mir ist kalt/warm")
        self._feel_presses: Dict[str, list] = {}    # room_id -> [(iso, hour, +1/-1)]  (learning)
        self._wakeup_alarms: Dict[str, datetime] = {}  # alarm entity -> last alarm time seen
        self._weather_forecast_cache: tuple = (None, [], 0.0)      # (entity_id, daily forecast, monotonic ts)
        # Backlog 2026-11-02 – Decision-Sensor: last-seen (source, target_temp) per room, to
        # fire EVENT_DECISION_CHANGED only when the decision actually changes, not every cycle.
        # Transient (not persisted) - a restart just re-fires once for the first real change.
        self._room_last_decision: Dict[str, tuple] = {}
        # Last-known sensor temperature cache: entity_id → (value, timestamp)
        # Used as fallback when a sensor goes unavailable during normal operation.
        # Stale after SENSOR_FALLBACK_SECONDS (30 min) → returns None again.
        self._last_known_sensor_temps: Dict[str, tuple] = {}       # entity_id → (float, datetime)

        # Event-driven window detection: single subscription for all window sensors.
        # Using one subscription (not per-sensor) avoids a bug where removing one sensor
        # would cancel the shared unsub and leave all other sensors unmonitored.
        self._window_listener_unsub: Optional[Any] = None   # single unsub callback
        self._window_listener_sensors: set = set()           # currently subscribed sensors
        self._window_sensor_last_known: Dict[str, bool] = {}  # entity_id → last real state

        # Event-driven HA schedule / condition detection: triggers immediate refresh when
        # a schedule entity or condition_entity (input_boolean, etc.) changes state.
        self._ha_sched_listener_unsub: Optional[Any] = None
        self._ha_sched_listener_entities: set = set()

        # Outdoor temperature smoothing: rolling buffer of raw readings (one per cycle = 1/min).
        # Moving average over the last N minutes filters out fast sun/cloud transitions that would
        # otherwise cause the heating curve to oscillate and the boiler to hunt.
        self._outdoor_temp_buffer: deque = deque(maxlen=60)  # max 60 readings = 60 min history

        # Automatische Heizperioden-Erkennung: gleitendes Mehrtage-Mittel der Außentemperatur
        # mit Hysterese, aktiv wenn keine (verfügbare) heating_period_entity konfiguriert ist.
        # Kälteprognose-Override nutzt die bestehende CONF_FORECAST_COLDNIGHT_*-Logik direkt in
        # _is_heating_period_active(), braucht hier keinen eigenen State.
        self._heating_period_daily_avg: deque = deque(maxlen=14)  # [(date_iso, avg_temp), ...]
        self._heating_period_day_sum: float = 0.0
        self._heating_period_day_count: int = 0
        self._heating_period_day_date: Optional[date] = None
        self._heating_period_auto_active: bool = True  # hysteresis state; safe default until enough history
        # Heizgradtage: ever-increasing cumulative total (see _update_heating_period_auto_tracking),
        # exposed as a total_increasing sensor so HA's recorder gives us daily/monthly/yearly sums.
        self._cumulative_degree_days: float = 0.0
        # Sommerautomatik hysteresis state (shares the daily-avg history above, own thresholds/band)
        self._summer_mode_auto_active: bool = False
        # Rooms currently shown a "Heizperiode blockiert dieses Zimmer" notification -
        # transient (not persisted), just tracks rising/falling edges to avoid re-firing
        # the same persistent_notification every update cycle.
        self._heating_period_notified_rooms: set = set()
        # v3.0.0 – push to phones: what was pushed (or waits for the end of the quiet
        # hours / a "remind me later"), by notification key; transient like the bell
        self._push_active: Dict[str, dict] = {}
        self._push_listener_unsub: Optional[Any] = None

        # v1.8 – CO₂ rate-of-rise tracking per room: {room_id: [(datetime, ppm), ...]}
        self._co2_history: Dict[str, list] = {}

        # v1.8 – Peak Shaving: track boiler start time and previous heat state
        self._was_heating: bool = False
        self._heating_start_time: Optional[datetime] = None

        # Backlog 2026-11-02 – Kessel-Relais-Signal: last commanded state + when, for the
        # min-on/off-time protection in energy_manager.py's _update_boiler_relay().
        self._boiler_state: Optional[bool] = None
        self._boiler_last_change: Optional[datetime] = None
        # v3.0.0 (Beta) – demand-driven flow temperature (energy_manager._update_flow_control):
        # sent = last value written (°C or K), flow = its absolute flow, trim = valve feedback (K)
        self._flow_ctrl: Dict[str, Any] = {"sent": None, "flow": None, "sent_at": None,
                                           "trim": 0.0, "trim_at": None, "heating": False}
        self._flow_ctrl_info: Optional[dict] = None

        # v1.8 – Holiday calendar: cached per-cycle flags (set in _async_update_data)
        self._holiday_active: bool = False
        self._holiday_schedule_mode: str = "weekend"

        # v1.6 – Anforderungs-Heatmap: 7-day × 24-hour EMA grid per room
        # Index [weekday 0=Mon…6][hour 0…23] → smoothed demand 0-100
        # Updated each cycle: new = 0.9 × old + 0.1 × current_demand
        self._demand_heatmap: Dict[str, List[List[float]]] = {}

        # Build sub-components from config
        self._rebuild_from_config()

    # ------------------------------------------------------------------
    # Configuration helpers
    # ------------------------------------------------------------------

    def heating_curve_points(self) -> list:
        """The curve that is really in use (after the default fallback), sorted."""
        return [dict(p) for p in self._heating_curve.points]

    def _rebuild_from_config(self) -> None:
        """Re-build all sub-components from the current config entry options."""
        opts = dict(self._config_entry.data)
        opts.update(self._config_entry.options)

        # Heating curve – fall back to the flat default if none (or < 2 points) is saved.
        # v3.0.0: the curve is only the weather correction on top of each room's
        # Wohlfühltemperatur (0 at 10 °C outside). An unchanged old steep default was
        # replaced once by async_migrate_entry (__init__.py).
        curve_cfg = opts.get(CONF_HEATING_CURVE, {})
        curve_points = curve_cfg.get(CONF_CURVE_POINTS) if isinstance(curve_cfg, dict) else None
        if not isinstance(curve_points, list) or len(curve_points) < 2:
            if curve_points:
                _LOGGER.warning("IHC: Heating curve has < 2 points, using defaults")
            curve_points = DEFAULT_HEATING_CURVE_FLAT
        self._heating_curve = HeatingCurve(curve_points)

        # (v3.0.0: no per-room ScheduleManager cache any more - room_logic builds one per
        # cycle from the groups that apply now, see _room_schedule_manager)

        # Per-room demand engine + cooling-switch gate
        self._controller = HeatingController()

        # Re-subscribe window sensor listeners whenever config changes so that newly
        # added sensors are monitored immediately (without needing an HA restart).
        # _setup_window_listeners() is a no-op when the sensor set hasn't changed.
        if self.hass is not None:
            self._setup_window_listeners()
            self._setup_ha_schedule_listeners()
            self._setup_trv_listeners()
            self._setup_push_listener()

    async def async_load_runtime_state(self) -> None:
        """Load persisted runtime state from Store."""
        data = await self._store.async_load()
        if not data:
            return
        # "cool" was a valid system mode before v2.0.0 (cooling support removed) -
        # coerce any persisted value from an older install back to auto.
        loaded_mode = data.get("system_mode", SYSTEM_MODE_AUTO)
        self._system_mode = loaded_mode if loaded_mode in SYSTEM_MODES else SYSTEM_MODE_AUTO
        self._room_modes = data.get("room_modes", {})
        self._room_manual_temps = data.get("room_manual_temps", {})
        self._room_child_locks = data.get("room_child_locks", {})
        self._feel_temp = data.get("feel_temp", {}) or {}
        self._room_heat_kwh_today = data.get("room_heat_kwh_today", {}) or {}
        self._room_final_kwh_yesterday = data.get("room_final_kwh_yesterday", {}) or {}
        self._energy_calibration_factor = float(data.get("energy_calibration_factor", 1.0) or 1.0)
        self._feel_presses = {k: [tuple(p) for p in v] for k, v in (data.get("feel_presses", {}) or {}).items()}
        # Populate manual tracking for rooms that were in MANUAL mode before restart.
        # Without a timestamp, the auto-reset logic would never fire after restart.
        # Setting utcnow() means: any schedule change AFTER restart will trigger auto-reset.
        for room_id, mode in self._room_modes.items():
            if mode == ROOM_MODE_MANUAL and room_id not in self._room_manual_since:
                self._room_manual_since[room_id] = dt_util.utcnow()
        self._presence_away_active = data.get("presence_away_active", False)
        pending_str = data.get("presence_away_pending_since")
        if pending_str:
            try:
                self._presence_away_pending_since = datetime.fromisoformat(pending_str)
            except (ValueError, TypeError):
                self._presence_away_pending_since = None
        arrive_str = data.get("presence_arrive_pending_since")
        if arrive_str:
            try:
                self._presence_arrive_pending_since = datetime.fromisoformat(arrive_str)
            except (ValueError, TypeError):
                self._presence_arrive_pending_since = None
        self._vacation_auto_active = data.get("vacation_auto_active", False)
        self._vacation_dismissed_range = data.get("vacation_dismissed_range")
        self._heating_runtime_today = data.get("heating_runtime_today", 0.0)
        self._heating_runtime_yesterday = data.get("heating_runtime_yesterday", 0.0)
        self._room_runtime_today = data.get("room_runtime_today", {})
        self._room_runtime_yesterday = data.get("room_runtime_yesterday", {})
        self._return_preheat_active = data.get("return_preheat_active", False)
        # Restore the day number so we don't falsely roll over on first update
        stored_day = data.get("runtime_day")
        if stored_day is not None:
            self._runtime_day = stored_day
        # Guest mode revert time (ISO string → datetime)
        guest_until_str = data.get("guest_mode_until")
        if guest_until_str:
            try:
                self._guest_mode_until = datetime.fromisoformat(guest_until_str)
                if self._system_mode == SYSTEM_MODE_GUEST:
                    self._guest_mode_active = True
            except ValueError:
                _LOGGER.warning("IHC: Could not restore guest_mode_until from store: %s", guest_until_str)
        # Restore HKV day-start baselines (so energy deltas survive HA restarts)
        self._hkv_day_start = data.get("hkv_day_start", {})
        # Restore smart meter baseline
        self._smart_meter_day_start = data.get("smart_meter_day_start")
        # Restore boost expiry times (ISO string → datetime)
        for rid, dt_str in data.get("boost_until", {}).items():
            try:
                self._boost_until[rid] = datetime.fromisoformat(dt_str)
            except (ValueError, TypeError):
                _LOGGER.debug("IHC: Could not restore boost_until for room %s: %s", rid, dt_str)
        # Restore the mode to return to when each boost ends
        self._room_pre_boost_mode = data.get("room_pre_boost_mode", {})
        # Restore limescale-protection last-exercised dates (ISO string → date)
        for eid, date_str in data.get("limescale_last_exercise", {}).items():
            try:
                self._limescale_last_exercise[eid] = date.fromisoformat(date_str)
            except (ValueError, TypeError):
                _LOGGER.debug("IHC: Could not restore limescale_last_exercise for %s: %s", eid, date_str)
        # Restore temperature history (persisted across restarts)
        for room_id, entries in data.get("temp_history", {}).items():
            self._temp_history[room_id] = deque(entries, maxlen=CONF_TEMP_HISTORY_SIZE)
        for room_id, entries in data.get("target_history", {}).items():
            self._target_history[room_id] = deque(entries, maxlen=CONF_TEMP_HISTORY_SIZE)
        # Restore warmup history (for predictive pre-heating)
        self._warmup_history = data.get("warmup_history", {})
        # v1.7 – Restore bucketed warmup history and cooling rates
        for room_id, buckets in data.get("warmup_history_by_temp", {}).items():
            self._warmup_history_by_temp[room_id] = {int(k): list(v) for k, v in buckets.items()}
        self._cooling_rate_history = {k: list(v) for k, v in data.get("cooling_rate_history", {}).items()}
        # TRV offset calibration samples (room-sensor-minus-TRV, collected while idle)
        self._trv_offset_samples = {k: list(v) for k, v in data.get("trv_offset_samples", {}).items()}
        self._afterheat_samples = {k: [list(s) for s in v] for k, v in data.get("afterheat_samples", {}).items()}
        self._hydraulic_stats = {k: dict(v) for k, v in data.get("hydraulic_stats", {}).items() if isinstance(v, dict)}
        self._spread_stats = {k: dict(v) for k, v in (data.get("spread_stats") or {}).items() if isinstance(v, dict)}
        self._savings_month = dict(data.get("savings_month") or {})
        self._occupancy = {k: dict(v) for k, v in (data.get("occupancy") or {}).items() if isinstance(v, dict)}
        self._week = dict(data.get("week") or {})
        self._mould_index = {k: float(v) for k, v in (data.get("mould_index") or {}).items()}
        self._thermal_models = {k: dict(v) for k, v in (data.get("thermal_models") or {}).items() if isinstance(v, dict)}
        self._heat_conditions = {k: dict(v) for k, v in (data.get("heat_conditions") or {}).items() if isinstance(v, dict)}
        self._savings_prev = dict(data.get("savings_prev") or {})
        self._manual_log = [e for e in (data.get("manual_log") or []) if isinstance(e, dict)][-LOG_MAXLEN:]
        for _e in self._manual_log:
            if self._room_modes.get(_e.get("room_id")) == ROOM_MODE_MANUAL:
                self._manual_trigger[_e["room_id"]] = _e
        # Restore adaptive curve state
        self._curve_adaptation_delta = float(data.get("curve_adaptation_delta", 0.0))
        # Restore demand heatmap (v1.6)
        for room_id, grid in data.get("demand_heatmap", {}).items():
            if isinstance(grid, list) and len(grid) == 7:
                self._demand_heatmap[room_id] = grid
        # Restore automatic Heizperioden-Erkennung state (rolling daily averages + hysteresis)
        # Issue #76: before 2.8.3 one bogus outdoor reading could poison the stored
        # daily averages (ø 1566360 °C → heating season off). Drop such entries on load.
        _restored_days = []
        for entry in data.get("heating_period_daily_avg", []):
            try:
                _d, _v = entry[0], float(entry[1])
            except (TypeError, ValueError, IndexError):
                continue
            if self._is_plausible_outdoor_temp(_v):
                _restored_days.append((_d, _v))
            else:
                _LOGGER.warning("IHC: discarding implausible stored daily outdoor average %s for %s", _v, _d)
        self._heating_period_daily_avg = deque(_restored_days, maxlen=14)
        self._heating_period_day_sum = float(data.get("heating_period_day_sum", 0.0))
        self._heating_period_day_count = int(data.get("heating_period_day_count", 0))
        if self._heating_period_day_count <= 0 or not self._is_plausible_outdoor_temp(
            self._heating_period_day_sum / max(1, self._heating_period_day_count)
        ):
            self._heating_period_day_sum = 0.0
            self._heating_period_day_count = 0
        day_str = data.get("heating_period_day_date")
        if day_str:
            try:
                self._heating_period_day_date = date.fromisoformat(day_str)
            except ValueError:
                self._heating_period_day_date = None
        # A saved warm-weather decision is only usable with enough valid history.
        self._heating_period_auto_active = (
            self.get_heating_period_rolling_avg() is None
            or bool(data.get("heating_period_auto_active", True))
        )
        self._cumulative_degree_days = float(data.get("cumulative_degree_days", 0.0))
        self._boiler_state = data.get("boiler_state")
        boiler_change_str = data.get("boiler_last_change")
        if boiler_change_str:
            try:
                self._boiler_last_change = datetime.fromisoformat(boiler_change_str)
            except (ValueError, TypeError):
                self._boiler_last_change = None
        fc_saved = data.get("flow_control")
        if isinstance(fc_saved, dict):
            for key in ("sent", "flow", "trim"):
                val = flow_control_mod.finite(fc_saved.get(key))
                if val is not None:
                    self._flow_ctrl[key] = val
            for key in ("mode", "entity", "target", "gateway"):
                self._flow_ctrl[key] = fc_saved.get(key)
            if isinstance(fc_saved.get("ch"), bool):
                self._flow_ctrl["ch"] = fc_saved["ch"]
        self._summer_mode_auto_active = (
            self.get_summer_mode_rolling_avg() is not None
            and bool(data.get("summer_mode_auto_active", False))
        )

    def _schedule_save(self) -> None:
        """Request a debounced save – coalesces rapid successive calls into one write.

        v3.0: HA's own delayed save. It also writes on Home Assistant shutdown (final write),
        which the old loop.call_later timer did not - a restart could lose up to an hour of
        learned data (thermal model, occupancy, mould index, ...)."""
        self._store.async_delay_save(self._runtime_state_data, self._SAVE_DEBOUNCE_SECONDS)

    async def _async_save_runtime_state(self) -> None:
        """Persist current runtime state to Store right now."""
        await self._store.async_save(self._runtime_state_data())

    # runtime-state keys that hold one entry per room - pruned to existing rooms on save (v2.8.1)
    _PER_ROOM_STATE_KEYS = (
        "room_modes", "room_manual_temps", "room_child_locks", "feel_temp", "feel_presses",
        "room_heat_kwh_today", "room_final_kwh_yesterday", "room_runtime_today",
        "room_runtime_yesterday", "boost_until", "room_pre_boost_mode", "temp_history",
        "target_history", "warmup_history", "warmup_history_by_temp", "demand_heatmap",
        "cooling_rate_history", "trv_offset_samples", "afterheat_samples", "hydraulic_stats",
        "occupancy", "mould_index", "thermal_models", "heat_conditions",
    )

    def _runtime_state_data(self) -> dict:
        """Everything IHC learns or must survive a restart (.storage, not the recorder).

        Every list is capped (7-day history, last N samples, 30-day presses …), so the file
        stays at roughly 20 KB per room at most; data of deleted rooms is dropped here."""
        data = self._runtime_state_raw()
        room_ids = {r.get(CONF_ROOM_ID) for r in self.get_rooms()}
        for key in self._PER_ROOM_STATE_KEYS:
            val = data.get(key)
            if isinstance(val, dict):
                data[key] = {k: v for k, v in val.items() if k in room_ids}
        return data

    def _runtime_state_raw(self) -> dict:
        return {
            "system_mode": self._system_mode,
            "room_modes": self._room_modes,
            "room_manual_temps": self._room_manual_temps,
            "room_child_locks": self._room_child_locks,
            "feel_temp": self._feel_temp,
            "room_heat_kwh_today": self._room_heat_kwh_today,
            "room_final_kwh_yesterday": self._room_final_kwh_yesterday,
            "energy_calibration_factor": self._energy_calibration_factor,
            "feel_presses": self._feel_presses,
            "presence_away_active": self._presence_away_active,
            "presence_away_pending_since": self._presence_away_pending_since.isoformat() if self._presence_away_pending_since else None,
            "presence_arrive_pending_since": self._presence_arrive_pending_since.isoformat() if self._presence_arrive_pending_since else None,
            "vacation_auto_active": self._vacation_auto_active,
            "vacation_dismissed_range": self._vacation_dismissed_range,
            "heating_runtime_today": self._heating_runtime_today,
            "heating_runtime_yesterday": self._heating_runtime_yesterday,
            "room_runtime_today": self._room_runtime_today,
            "room_runtime_yesterday": self._room_runtime_yesterday,
            "runtime_day": self._runtime_day,
            "return_preheat_active": self._return_preheat_active,
            "guest_mode_until": self._guest_mode_until.isoformat() if self._guest_mode_until else None,
            # Persist HKV day-start baselines so energy deltas survive HA restarts
            "hkv_day_start": self._hkv_day_start,
            # Persist smart meter baseline
            "smart_meter_day_start": self._smart_meter_day_start,
            # Persist boost expiry times so active boosts survive HA restarts
            "boost_until": {rid: dt.isoformat() for rid, dt in self._boost_until.items()},
            # Persist the mode to restore to when each boost ends
            "room_pre_boost_mode": self._room_pre_boost_mode,
            # Persist limescale-protection last-exercised dates so a restart near the
            # exercise window doesn't re-trigger it for valves already exercised today
            "limescale_last_exercise": {eid: d.isoformat() for eid, d in self._limescale_last_exercise.items()},
            # Persist temperature history so sparklines survive HA restarts
            "temp_history":    {rid: list(hist) for rid, hist in self._temp_history.items()},
            "target_history":  {rid: list(hist) for rid, hist in self._target_history.items()},
            # Persist warmup history for predictive pre-heating
            "warmup_history": self._warmup_history,
            # Persist adaptive curve state
            "curve_adaptation_delta": self._curve_adaptation_delta,
            # Persist demand heatmap (v1.6)
            "demand_heatmap": self._demand_heatmap,
            # v1.7 – Optimum Start: bucketed warmup history + cooling rates
            "warmup_history_by_temp": self._warmup_history_by_temp,
            "cooling_rate_history": self._cooling_rate_history,
            # TRV offset calibration samples
            "trv_offset_samples": self._trv_offset_samples,
            "afterheat_samples": self._afterheat_samples,
            "hydraulic_stats": self._hydraulic_stats,
            "spread_stats": self._spread_stats,
            "savings_month": self._savings_month,
            "occupancy": {k: {"grid": v.get("grid"), "counts": v.get("counts")} for k, v in self._occupancy.items()},
            "week": self._week,
            "mould_index": self._mould_index,
            "thermal_models": self._thermal_models,
            "heat_conditions": self._heat_conditions,
            "savings_prev": self._savings_prev,
            "manual_log": self._manual_log[-LOG_MAXLEN:],
            # Automatic Heizperioden-Erkennung: rolling daily averages + hysteresis state
            "heating_period_daily_avg": list(self._heating_period_daily_avg),
            "heating_period_day_sum": self._heating_period_day_sum,
            "heating_period_day_count": self._heating_period_day_count,
            "heating_period_day_date": self._heating_period_day_date.isoformat() if self._heating_period_day_date else None,
            "heating_period_auto_active": self._heating_period_auto_active,
            "cumulative_degree_days": self._cumulative_degree_days,
            "boiler_state": self._boiler_state,
            "boiler_last_change": self._boiler_last_change.isoformat() if self._boiler_last_change else None,
            "flow_control": {k: self._flow_ctrl.get(k) for k in ("sent", "flow", "trim", "mode", "entity",
                                                                  "target", "gateway", "ch")},
            "summer_mode_auto_active": self._summer_mode_auto_active,
        }

    def get_config(self) -> dict:
        """Return merged config (data + options)."""
        cfg = dict(self._config_entry.data)
        cfg.update(self._config_entry.options)
        return cfg

    def get_rooms(self) -> list:
        return self.get_config().get(CONF_ROOMS, [])

    def get_room_config(self, room_id: str) -> Optional[dict]:
        return next((r for r in self.get_rooms() if r.get(CONF_ROOM_ID) == room_id), None)

    # ------------------------------------------------------------------
    # v1.7 – Group management
    # ------------------------------------------------------------------

    def get_groups(self) -> list:
        return self.get_config().get(CONF_GROUPS, [])

    def get_group_config(self, group_id: str) -> Optional[dict]:
        return next((g for g in self.get_groups() if g.get(CONF_GROUP_ID) == group_id), None)

    async def async_add_group(self, name: str, room_ids: list) -> None:
        """Add a new room group and persist."""
        new_group = {
            CONF_GROUP_ID: str(uuid.uuid4()),
            CONF_GROUP_NAME: name,
            CONF_GROUP_ROOMS: room_ids,
        }
        opts = dict(self._config_entry.options)
        opts[CONF_GROUPS] = self.get_groups() + [new_group]
        self._update_options_without_reload(opts)
        await self.async_request_refresh()

    def _update_options_without_reload(self, options: dict) -> None:
        """Persist options without triggering the full reload listener. The flag used to
        stay True after group changes, so the next real options-flow change (e.g. a room
        added in HA's own dialog) silently skipped its reload."""
        self._suppress_reload = True
        try:
            self.hass.config_entries.async_update_entry(self._config_entry, options=options)
        finally:
            self._suppress_reload = False

    async def async_remove_group(self, group_id: str) -> None:
        """Remove a group by ID and persist."""
        opts = dict(self._config_entry.options)
        opts[CONF_GROUPS] = [g for g in self.get_groups() if g.get(CONF_GROUP_ID) != group_id]
        self._update_options_without_reload(opts)
        await self.async_request_refresh()

    async def async_update_group(self, group_id: str, **kwargs) -> None:
        """Update group name or room_ids and persist."""
        groups = list(self.get_groups())
        for i, g in enumerate(groups):
            if g.get(CONF_GROUP_ID) == group_id:
                groups[i] = {**g, **{k: v for k, v in kwargs.items() if v is not None}}
                break
        opts = dict(self._config_entry.options)
        opts[CONF_GROUPS] = groups
        self._update_options_without_reload(opts)
        await self.async_request_refresh()

    async def async_set_group_mode(self, group_id: str, mode: str) -> None:
        """Set room mode for all rooms in a group."""
        group = self.get_group_config(group_id)
        if not group:
            _LOGGER.warning("IHC: set_group_mode – group %s not found", group_id)
            return
        for room_id in group.get(CONF_GROUP_ROOMS, []):
            self._room_modes[room_id] = mode
        await self._async_save_runtime_state()
        await self.async_request_refresh()

    # ------------------------------------------------------------------
    # Room / system mode management
    # ------------------------------------------------------------------

    def set_system_mode(self, mode: str) -> None:
        if mode != self._system_mode:
            # v3.0.0 – a mode chosen by hand (panel, select, service) ends the automatic
            # presence-away: coming home used to switch a hand-picked "Aus"/"Urlaub" back
            # to auto. Presence and vacation logic set _system_mode directly, not via here.
            self._presence_away_active = False
            self._presence_arrive_pending_since = None
            # Same for the vacation assistant: leaving an automatic vacation by hand (back
            # early) must stick - it used to switch back to vacation within a minute, and a
            # mode picked during the trip was replaced by auto when the range ended.
            if self._vacation_auto_active:
                self._vacation_auto_active = False
                self._vacation_dismissed_range = self._vacation_range_key()
            # ... but picking "Urlaub" by hand again inside the range (e.g. after a guest
            # evening during the trip) hands it back to the assistant, so the end of the range
            # and the return pre-heat still switch back to auto.
            if mode == SYSTEM_MODE_VACATION and self._today_in_vacation_range():
                self._vacation_auto_active = True
                self._vacation_dismissed_range = None
        self._system_mode = mode
        # Re-check window states immediately so already-open windows are detected
        # on the very first update cycle after a mode change (e.g. OFF → AUTO).
        # Without this, the reaction_time delay causes a false "no window open" on
        # the first cycle because _window_open_since is None for that room.
        self._prefill_window_states()
        # Immediately notify all coordinator listeners (climate entities) so they
        # write their new hvac_mode to HA without waiting for the next 60s cycle.
        # hvac_mode reads from get_system_mode() which already reflects the new value.
        self.async_update_listeners()
        self._schedule_save()
        self.hass.async_create_task(self.async_request_refresh())

    def get_system_mode(self) -> str:
        return self._system_mode

    def set_room_mode(self, room_id: str, mode: str) -> None:
        # If a boost is currently active and the user explicitly picks a different mode
        # (not via set_room_boost/cancel_room_boost), treat it as cancelling the boost.
        # Otherwise the stale _boost_until entry would later re-apply boost_temp to this
        # room the next time it happens to be in ROOM_MODE_COMFORT, and _check_boost_expiry
        # would eventually overwrite the user's new mode with the pre-boost one.
        if room_id in self._boost_until:
            self._boost_until.pop(room_id, None)
            self._room_pre_boost_mode.pop(room_id, None)
        if mode == ROOM_MODE_MANUAL:
            # Track when manual mode was entered (for auto-reset on schedule transition)
            self._room_manual_since[room_id] = dt_util.utcnow()
            self._room_manual_period_key.pop(room_id, None)
            self._room_manual_sched_states[room_id] = self._ha_schedule_states(room_id)
            # Set through IHC (panel, IHC climate/select entity, service). The thermostat
            # override detection replaces this with the real cause right afterwards.
            if self._room_modes.get(room_id) != ROOM_MODE_MANUAL or room_id not in self._manual_trigger:
                self._record_manual_trigger(room_id, {"cause": "ihc_panel"})
        else:
            # Clear manual tracking when leaving manual mode
            if f"manual_override_{room_id}" in self._push_active:
                self._dismiss(f"manual_override_{room_id}")   # v3.0.0 – push on the phone is obsolete
            self._room_manual_since.pop(room_id, None)
            self._room_manual_period_key.pop(room_id, None)
            self._room_manual_sched_states.pop(room_id, None)
            self._manual_trigger.pop(room_id, None)
        self._room_modes[room_id] = mode
        # Same fix: re-check open windows so mode changes react immediately
        self._prefill_window_states()
        # Immediately notify all coordinator listeners so climate entities write their
        # new preset_mode/hvac_mode without waiting for the next full 60s cycle.
        # preset_mode reads from get_room_mode() which already reflects the new value.
        self.async_update_listeners()
        self._schedule_save()
        self.hass.async_create_task(self.async_request_refresh())

    def _ha_schedule_states(self, room_id: str) -> Dict[str, str]:
        """Current known states of the room's bound schedule.* entities."""
        room = self.get_room_config(room_id) or {}
        out: Dict[str, str] = {}
        for ha_sched in room.get(CONF_HA_SCHEDULES, []) or []:
            st = self.hass.states.get(ha_sched.get("entity", ""))
            if st is not None and st.state not in ("unknown", "unavailable"):
                out[st.entity_id] = st.state
        return out

    def get_room_mode(self, room_id: str) -> str:
        return self._room_modes.get(room_id, ROOM_MODE_AUTO)

    def is_room_child_locked(self, room_id: str) -> bool:
        """Backlog 2026-11-02 – Kindersicherung: True = IHC must not touch this room's
        TRVs or mode at all (enforced in _update_phase_apply_trv_setpoints, the one place
        that actually writes to hardware - see CLAUDE.md Kapitel 15 Phase D)."""
        return self._room_child_locks.get(room_id, False)

    def set_child_lock(self, room_id: str, locked: bool) -> None:
        self._room_child_locks[room_id] = locked
        self.async_update_listeners()
        self._schedule_save()
        self.hass.async_create_task(self.async_request_refresh())

    async def async_reset_all_rooms(self) -> None:
        """Backlog 2026-11-02 – globaler Reset: every room back to AUTO in one action.
        Skips child-locked rooms - a lock means hands-off, not even a "helpful" reset.
        """
        for room in self.get_rooms():
            room_id = room.get(CONF_ROOM_ID, "")
            if not room_id or self.is_room_child_locked(room_id):
                continue
            if room_id in self._boost_until:
                self._boost_until.pop(room_id, None)
                self._room_pre_boost_mode.pop(room_id, None)
            self._room_manual_since.pop(room_id, None)
            self._room_manual_period_key.pop(room_id, None)
            self._room_manual_sched_states.pop(room_id, None)
            self._room_modes[room_id] = ROOM_MODE_AUTO
        self._prefill_window_states()
        self.async_update_listeners()
        await self._async_save_runtime_state()
        await self.async_request_refresh()

    def _record_manual_trigger(self, room_id: str, trigger: dict, replace_last: bool = False) -> None:
        """Remember why a room is in manual mode (current + short log for the panel)."""
        room = next((r for r in self.get_rooms() if r.get(CONF_ROOM_ID) == room_id), None)
        entry = {
            "at": dt_util.now().isoformat(timespec="seconds"),
            "room_id": room_id,
            "room": (room or {}).get(CONF_ROOM_NAME, room_id),
            **trigger,
        }
        self._manual_trigger[room_id] = entry
        if (replace_last and self._manual_log and self._manual_log[-1].get("room_id") == room_id
                and self._manual_log[-1].get("cause") == "ihc_panel"):
            self._manual_log[-1] = entry
        else:
            self._manual_log.append(entry)
        del self._manual_log[:-LOG_MAXLEN]

    def get_manual_trigger(self, room_id: str) -> Optional[dict]:
        return self._manual_trigger.get(room_id)

    def get_manual_log(self) -> list:
        return list(self._manual_log)

    def set_room_manual_temp(self, room_id: str, temp: float) -> None:
        self._room_manual_temps[room_id] = temp
        # Use set_room_mode so _room_manual_since tracking is correctly recorded
        self.set_room_mode(room_id, ROOM_MODE_MANUAL)

    def get_room_manual_temp(self, room_id: str) -> Optional[float]:
        return self._room_manual_temps.get(room_id)

    def set_room_boost(self, room_id: str, duration_minutes: int = 60) -> None:
        """Activate boost mode for a room for the given duration.

        Uses HA native climate boost preset on TRV entities when supported.
        Falls back to comfort mode temperature for non-boost TRVs and switch mode.
        """
        # Remember current mode so we can restore it after boost ends
        if room_id not in self._boost_until:  # Only save if not already in boost
            self._room_pre_boost_mode[room_id] = self._room_modes.get(room_id, ROOM_MODE_AUTO)
        self._boost_until[room_id] = datetime.now() + timedelta(minutes=duration_minutes)
        self._room_modes[room_id] = ROOM_MODE_COMFORT
        self.async_update_listeners()
        self._schedule_save()
        self.hass.async_create_task(self.async_request_refresh())

    def cancel_room_boost(self, room_id: str) -> None:
        """Cancel boost mode for a room, restoring the mode that was active before boost."""
        self._boost_until.pop(room_id, None)
        prev_mode = self._room_pre_boost_mode.pop(room_id, ROOM_MODE_AUTO)
        self._room_modes[room_id] = prev_mode
        self.async_update_listeners()
        self._schedule_save()
        self.hass.async_create_task(self.async_request_refresh())

    def get_boost_remaining_minutes(self, room_id: str) -> int:
        """Return remaining boost minutes, 0 if not active."""
        expiry = self._boost_until.get(room_id)
        if expiry is None:
            return 0
        remaining = (expiry - datetime.now()).total_seconds() / 60
        return max(0, int(remaining))

    def _check_boost_expiry(self) -> None:
        """Expire boost modes that have timed out, restoring pre-boost mode."""
        now = datetime.now()
        expired = [rid for rid, expiry in self._boost_until.items() if now >= expiry]
        for rid in expired:
            del self._boost_until[rid]
            prev_mode = self._room_pre_boost_mode.pop(rid, ROOM_MODE_AUTO)
            self._room_modes[rid] = prev_mode
        if expired:
            self._schedule_save()

    def _is_summer_mode_active(self) -> bool:
        """Return True if Sommerautomatik should block heating."""
        cfg = self.get_config()

        # External entity takes full control when configured.
        # ON = summer active (heating blocked); OFF = summer inactive (heating allowed).
        summer_entity = cfg.get(CONF_SUMMER_MODE_ENTITY, "")
        if summer_entity:
            state = self.hass.states.get(summer_entity)
            if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                return state.state in ("on", "true", "1")

        if not cfg.get(CONF_SUMMER_MODE_ENABLED, False):
            return False

        if cfg.get(CONF_SUMMER_MODE_HYSTERESIS_ENABLED, DEFAULT_SUMMER_MODE_HYSTERESIS_ENABLED):
            # Multi-day rolling average with hysteresis (updated once per cycle in
            # _update_summer_mode_hysteresis()) - avoids flip-flopping around a single
            # threshold on a day with fluctuating temperatures.
            is_hot = self._summer_mode_auto_active
        else:
            # Legacy behaviour: react to the current instantaneous outdoor temp only.
            threshold = float(cfg.get(CONF_SUMMER_THRESHOLD, DEFAULT_SUMMER_THRESHOLD))
            outdoor_temp = self._get_outdoor_temp()
            is_hot = outdoor_temp is not None and outdoor_temp >= threshold

        if not is_hot:
            return False

        # Cold night forecast override: if tonight will be cold, suspend summer mode for today
        # so the schedule-based heating can start normally.
        if cfg.get(CONF_FORECAST_COLDNIGHT_ENABLED, DEFAULT_FORECAST_COLDNIGHT_ENABLED):
            forecast = self._get_weather_forecast()
            if forecast:
                lookahead_days = int(cfg.get(CONF_FORECAST_LOOKAHEAD_DAYS, DEFAULT_FORECAST_LOOKAHEAD_DAYS))
                tonight_min = self._get_forecast_min_within_days(forecast, lookahead_days)
                coldnight_temp = float(cfg.get(CONF_FORECAST_COLDNIGHT_TEMP, DEFAULT_FORECAST_COLDNIGHT_TEMP))
                if tonight_min is not None and tonight_min <= coldnight_temp:
                    return False  # Cold snap predicted within the lookahead window – keep heating available

        return True

    def _check_room_pir_presence(self, room: dict) -> Optional[bool]:
        """Return True=present / False=absent / None=not configured or pending.

        Tracks per-room PIR/motion sensor with configurable on/off delays.
        The sensor state changes are picked up on every update cycle (60s).
        """
        sensor_id = room.get(CONF_PRESENCE_SENSOR, "")
        if not sensor_id:
            return None  # feature not configured for this room
        room_id = room.get(CONF_ROOM_ID, "")
        if not room_id:
            return None
        state = self.hass.states.get(sensor_id)
        if state is None:
            return None  # sensor unavailable → don't influence temp

        on_delay = int(room.get(CONF_PRESENCE_SENSOR_ON_DELAY, DEFAULT_PRESENCE_SENSOR_ON_DELAY))
        off_delay = int(room.get(CONF_PRESENCE_SENSOR_OFF_DELAY, DEFAULT_PRESENCE_SENSOR_OFF_DELAY))
        now = dt_util.utcnow()

        if state.state in ("on", "home", "detected", "true", "1"):
            # Motion detected: start or maintain ON timer
            if self._pir_last_off.get(room_id) is not None:
                self._pir_last_off[room_id] = None  # cancel off-timer
            if self._pir_last_on.get(room_id) is None:
                self._pir_last_on[room_id] = now
            elapsed = (now - self._pir_last_on[room_id]).total_seconds()
            return elapsed >= on_delay  # True only after on_delay elapsed
        else:
            # No motion: start or maintain OFF timer
            if self._pir_last_on.get(room_id) is not None:
                self._pir_last_on[room_id] = None  # cancel on-timer
            if self._pir_last_off.get(room_id) is None:
                self._pir_last_off[room_id] = now
            elapsed = (now - self._pir_last_off[room_id]).total_seconds()
            if elapsed >= off_delay:
                return False  # confirmed absent
            return True  # still within off_delay → treat as present (pending)

    def _apply_aggressive_mode(
        self,
        room: dict,
        target_temp: float,
        current_temp: Optional[float],
    ) -> float:
        """Apply aggressive mode: overshoot setpoint when room is far from target.

        Only activates when:
          - aggressive_mode_enabled is True for the room
          - current_temp is known
          - current_temp < (target_temp - aggressive_mode_range)

        Returns the (possibly boosted) setpoint. The overshoot is capped
        by room max_temp so the TRV cannot be commanded above the configured maximum.
        """
        if not room.get(CONF_AGGRESSIVE_MODE_ENABLED, DEFAULT_AGGRESSIVE_MODE_ENABLED):
            return target_temp
        if current_temp is None:
            return target_temp
        agg_range = float(room.get(CONF_AGGRESSIVE_MODE_RANGE, DEFAULT_AGGRESSIVE_MODE_RANGE))
        agg_offset = float(room.get(CONF_AGGRESSIVE_MODE_OFFSET, DEFAULT_AGGRESSIVE_MODE_OFFSET))
        if current_temp < (target_temp - agg_range):
            max_temp = float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
            boosted = min(target_temp + agg_offset, max_temp)
            room_name = room.get(CONF_ROOM_NAME, room.get(CONF_ROOM_ID, "?"))
            _LOGGER.debug(
                "IHC: Aggressive mode active for %s – overshooting to %.1f°C (target %.1f°C, current %.1f°C)",
                room_name, boosted, target_temp, current_temp,
            )
            return boosted
        return target_temp

    def _update_heating_period_auto_tracking(self, outdoor_temp: Optional[float]) -> None:
        """Feed today's outdoor temp into the rolling daily average that drives the
        automatic Heizperioden-Erkennung, roll over at local midnight, and recompute
        the hysteresis-based active/inactive decision. Runs once per update cycle
        regardless of whether auto mode is actually in effect (cheap, and keeps the
        history warm for whenever the manual entity is removed/unavailable).
        """
        if outdoor_temp is None or not self._is_plausible_outdoor_temp(outdoor_temp):
            return
        today = dt_util.now().date()
        if self._heating_period_day_date is None:
            self._heating_period_day_date = today
        elif today != self._heating_period_day_date:
            avg = (self._heating_period_day_sum / self._heating_period_day_count
                   if self._heating_period_day_count > 0 else None)
            if avg is not None and self._is_plausible_outdoor_temp(avg):
                self._heating_period_daily_avg.append((self._heating_period_day_date.isoformat(), round(avg, 1)))
                cfg_dd = self.get_config()
                dd_base = float(cfg_dd.get(CONF_DEGREE_DAY_BASE_TEMP, DEFAULT_DEGREE_DAY_BASE_TEMP))
                dd_threshold = float(cfg_dd.get(CONF_DEGREE_DAY_THRESHOLD_TEMP, DEFAULT_DEGREE_DAY_THRESHOLD_TEMP))
                if avg < dd_threshold:
                    self._cumulative_degree_days += max(0.0, dd_base - avg)
                self._schedule_save()
            self._heating_period_day_sum = 0.0
            self._heating_period_day_count = 0
            self._heating_period_day_date = today
        self._heating_period_day_sum += outdoor_temp
        self._heating_period_day_count += 1

        cfg = self.get_config()
        days = max(1, int(cfg.get(CONF_HEATING_PERIOD_AUTO_DAYS, DEFAULT_HEATING_PERIOD_AUTO_DAYS)))
        rolling_avg = self._get_outdoor_rolling_avg(days)
        if rolling_avg is not None:
            low = float(cfg.get(CONF_HEATING_PERIOD_AUTO_LOW_TEMP, DEFAULT_HEATING_PERIOD_AUTO_LOW_TEMP))
            high = float(cfg.get(CONF_HEATING_PERIOD_AUTO_HIGH_TEMP, DEFAULT_HEATING_PERIOD_AUTO_HIGH_TEMP))
            if rolling_avg <= low:
                self._heating_period_auto_active = True
            elif rolling_avg >= high:
                self._heating_period_auto_active = False
            # else: within the hysteresis band – keep the previous state (avoids
            # flip-flopping around a single threshold, same idea as Sommerautomatik).

        self._update_summer_mode_hysteresis(cfg)

    def _get_outdoor_rolling_avg(self, days: int) -> Optional[float]:
        """Shared reader for the daily outdoor-temp average history - used by both the
        automatic Heizperioden-Erkennung and the Sommerautomatik-Hysterese below."""
        days = max(1, days)
        recent = list(self._heating_period_daily_avg)[-days:]
        if len(recent) < days:
            return None
        return round(sum(v for _, v in recent) / len(recent), 1)

    def _update_summer_mode_hysteresis(self, cfg: dict) -> None:
        """Recompute the Sommerautomatik hysteresis state from the same daily-average
        history the Heizperiode uses. Only matters when
        CONF_SUMMER_MODE_HYSTERESIS_ENABLED is on - _is_summer_mode_active() falls back
        to an instantaneous reading otherwise.
        """
        if not cfg.get(CONF_SUMMER_MODE_HYSTERESIS_ENABLED, DEFAULT_SUMMER_MODE_HYSTERESIS_ENABLED):
            return
        days = max(1, int(cfg.get(CONF_SUMMER_MODE_HYSTERESIS_DAYS, DEFAULT_SUMMER_MODE_HYSTERESIS_DAYS)))
        rolling_avg = self._get_outdoor_rolling_avg(days)
        if rolling_avg is None:
            return
        threshold = float(cfg.get(CONF_SUMMER_THRESHOLD, DEFAULT_SUMMER_THRESHOLD))
        band = float(cfg.get(CONF_SUMMER_MODE_HYSTERESIS_BAND, DEFAULT_SUMMER_MODE_HYSTERESIS_BAND))
        if rolling_avg >= threshold:
            self._summer_mode_auto_active = True
        elif rolling_avg < threshold - band:
            self._summer_mode_auto_active = False
        # else: within the hysteresis band – keep the previous state.

    def get_heating_period_rolling_avg(self) -> Optional[float]:
        """Return the current rolling-average outdoor temp used by the auto-detection,
        or None if there isn't enough history yet. Exposed for frontend transparency."""
        cfg = self.get_config()
        days = max(1, int(cfg.get(CONF_HEATING_PERIOD_AUTO_DAYS, DEFAULT_HEATING_PERIOD_AUTO_DAYS)))
        return self._get_outdoor_rolling_avg(days)

    def get_summer_mode_rolling_avg(self) -> Optional[float]:
        """Return the current rolling-average outdoor temp used by the Sommerautomatik
        hysteresis, or None if there isn't enough history yet."""
        cfg = self.get_config()
        days = max(1, int(cfg.get(CONF_SUMMER_MODE_HYSTERESIS_DAYS, DEFAULT_SUMMER_MODE_HYSTERESIS_DAYS)))
        return self._get_outdoor_rolling_avg(days)

    def _is_heating_period_active(self) -> bool:
        """Return True if heating is enabled.

        Priority:
          1. Manual heating_period_entity, if configured and available (unchanged
             behaviour - the switch always wins when you actually use it).
          2. Automatic detection (default on): a rolling multi-day outdoor-temp
             average with hysteresis, so a single warm or cold day can't flip it -
             plus the same Kälteprognose-Frühstart override used by Sommerautomatik,
             so an unexpected cold snap reactivates heating immediately even while
             the rolling average still says "off" (this was the original real-world
             bug report: warm week, auto-off, then one cold day with heating locked out).
          3. Legacy fallback if auto-detection is explicitly disabled: always on.
        """
        cfg = self.get_config()
        entity_id = cfg.get(CONF_HEATING_PERIOD_ENTITY, "")
        if entity_id:
            state = self.hass.states.get(entity_id)
            if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                return state.state.lower() not in ("off", "false", "0", "no")

        if not cfg.get(CONF_HEATING_PERIOD_AUTO_ENABLED, DEFAULT_HEATING_PERIOD_AUTO_ENABLED):
            return True  # auto-detection disabled and no usable entity → always enabled

        if self._heating_period_auto_active:
            return True

        # Rolling average currently says "off" - check for a forecast cold snap first.
        if cfg.get(CONF_FORECAST_COLDNIGHT_ENABLED, DEFAULT_FORECAST_COLDNIGHT_ENABLED):
            forecast = self._get_weather_forecast()
            if forecast:
                lookahead_days = int(cfg.get(CONF_FORECAST_LOOKAHEAD_DAYS, DEFAULT_FORECAST_LOOKAHEAD_DAYS))
                tonight_min = self._get_forecast_min_within_days(forecast, lookahead_days)
                coldnight_temp = float(cfg.get(CONF_FORECAST_COLDNIGHT_TEMP, DEFAULT_FORECAST_COLDNIGHT_TEMP))
                if tonight_min is not None and tonight_min <= coldnight_temp:
                    return True  # cold snap predicted within the lookahead window – keep heating available

        return False

    def _check_heating_period_notifications(
        self, room_data: Dict[str, dict], summer_mode: bool, heating_period_active: bool
    ) -> None:
        """Notify instead of silently blocking: if the Heizperiode gate (not
        Sommerautomatik - that's an intentional block, no hint needed) is preventing
        a room that actually wants to heat, send a persistent notification suggesting
        Boost or the per-room "ignore Heizperiode" option, instead of leaving the user
        guessing why a room stays cold (the original real-world bug report).
        Uses a stable notification_id per room so persistent_notification.create just
        refreshes it - no duplicate spam - and dismisses it once no longer relevant.
        """
        cfg = self.get_config()
        if not cfg.get(CONF_HEATING_PERIOD_NOTIFY_ENABLED, DEFAULT_HEATING_PERIOD_NOTIFY_ENABLED):
            should_notify_now: set = set()
        elif summer_mode or heating_period_active:
            should_notify_now = set()
        else:
            should_notify_now = set()
            for room in self.get_rooms():
                room_id = room.get(CONF_ROOM_ID, "")
                if not room_id or room_id not in room_data:
                    continue
                if room.get(CONF_ROOM_IGNORE_HEATING_PERIOD, DEFAULT_ROOM_IGNORE_HEATING_PERIOD):
                    continue
                if self.get_boost_remaining_minutes(room_id) > 0:
                    continue
                rdata = room_data[room_id]
                if rdata.get("source") == "temp_threshold_override":
                    continue
                if rdata.get("child_lock"):
                    continue  # Kindersicherung: hands-off, no "would like to heat" hint either
                current_temp = rdata.get("current_temp")
                target_temp = rdata.get("target_temp")
                if current_temp is None or target_temp is None:
                    continue
                if current_temp < target_temp - 1.0:
                    should_notify_now.add(room_id)

        # Notification (bell), created once on the rising edge, dismissed when no longer relevant
        for room_id in should_notify_now - self._heating_period_notified_rooms:
            name = (self.get_room_config(room_id) or {}).get(CONF_ROOM_NAME, room_id)
            self._notify(
                f"heating_period_blocked_{room_id}",
                self._t(f"IHC: Heizperiode blockiert {name}", f"IHC: heating season blocks {name}"),
                self._t(
                    f"**{name}** würde gerade heizen, aber die Heizperiode ist inaktiv. Per Boost "
                    "trotzdem kurz aufheizen, oder im Zimmer unter ⚙️ Einstellungen „Heizperiode für "
                    "dieses Zimmer ignorieren“ einschalten, wenn das öfter vorkommen soll. Die Meldung "
                    "verschwindet von selbst.",
                    f"**{name}** would heat right now, but the heating season is inactive. Use boost "
                    "for a quick warm-up, or enable \"ignore heating season for this room\" in the room "
                    "settings if this should happen more often. The message clears itself."),
            )
        for room_id in self._heating_period_notified_rooms - should_notify_now:
            self._dismiss(f"heating_period_blocked_{room_id}")
        self._heating_period_notified_rooms = should_notify_now

    # v2.8.6 – situational warnings are notifications (bell), not Repairs; Repairs are kept
    # for configuration problems the user has to fix (missing/unavailable entity, stale sensor).
    _NOTIFY_PREFIXES = ("mould_risk_", "heating_period_blocked_", "warmup_stall_")

    def _notify(self, key: str, title: str, message: str) -> None:
        """Persistent notification with a stable id (create = refresh, no duplicates).
        Also removes a Repairs issue of the same id left behind by versions before 2.8.6."""
        ir.async_delete_issue(self.hass, DOMAIN, key)
        self.hass.async_create_task(self.hass.services.async_call(
            "persistent_notification", "create",
            {"title": title, "message": message, "notification_id": f"ihc_{key}"}))
        self._push(key, title, message)

    def _dismiss(self, key: str) -> None:
        ir.async_delete_issue(self.hass, DOMAIN, key)
        self.hass.async_create_task(self.hass.services.async_call(
            "persistent_notification", "dismiss", {"notification_id": f"ihc_{key}"}))
        self._push_clear(key)

    # ── v3.0.0 push to phones (companion app), see push.py ───────────────────
    # Every bell notification that goes through _notify can also be pushed: once per
    # occurrence (a refreshed text does not buzz again), held back during the quiet hours,
    # removed from the phones again by _dismiss. Buttons send mobile_app_notification_action.

    def _push_targets(self, cfg: Optional[dict] = None) -> list[str]:
        cfg = cfg if cfg is not None else self.get_config()
        raw = cfg.get(CONF_PUSH_TARGETS) or []
        if isinstance(raw, str):
            raw = [raw]
        return [push_mod.service_name(t) for t in raw if push_mod.service_name(t)]

    def _push_quiet(self, cfg: dict) -> bool:
        return push_mod.in_quiet_hours(
            dt_util.now().strftime("%H:%M"),
            cfg.get(CONF_PUSH_QUIET_START, DEFAULT_PUSH_QUIET_START),
            cfg.get(CONF_PUSH_QUIET_END, DEFAULT_PUSH_QUIET_END))

    def _push(self, key: str, title: str, message: str) -> None:
        cfg = self.get_config()
        kind = push_mod.kind_of(key)
        kinds = cfg.get(CONF_PUSH_KINDS)
        if not isinstance(kinds, list):
            kinds = push_mod.DEFAULT_KINDS
        if kind is None or kind not in kinds or not self._push_targets(cfg):
            return
        entry = self._push_active.get(key)
        if entry is not None:
            # already pushed / waiting: only keep the newest text for a later send
            entry.update(title=title, message=message)
            return
        self._push_active[key] = {"title": title, "message": message, "kind": kind,
                                  "room_id": push_mod.room_of(key), "sent_to": [], "due": None}
        if not self._push_quiet(cfg):
            self._push_send(key)

    def _push_send(self, key: str) -> None:
        entry = self._push_active.get(key)
        if entry is None:
            return
        cfg = self.get_config()
        en = not str(self.hass.config.language or "de").lower().startswith("de")
        data = push_mod.payload(entry["title"], entry["message"], f"ihc_{key}",
                                push_mod.actions_for(entry["kind"], key, entry["room_id"], en))
        sent = self._push_to(self._push_targets(cfg), data,
                             only_home=bool(cfg.get(CONF_PUSH_ONLY_HOME, DEFAULT_PUSH_ONLY_HOME)))
        entry["sent_to"] = sorted(set(entry["sent_to"]) | set(sent))
        entry["due"] = None
        entry["sent"] = True
        if entry["kind"] == "reports":
            self._push_active.pop(key, None)   # a report is pushed once and stays on the phone

    def _push_target_home(self, service: str) -> bool:
        """Only-at-home: the phone's own device tracker if there is one, else anyone home."""
        tracker = push_mod.tracker_for(service)
        st = self.hass.states.get(tracker) if tracker else None
        if st is not None and st.state not in ("unknown", "unavailable"):
            return st.state == "home"
        return self._check_presence() is not False

    def _push_to(self, targets: list[str], data: dict, only_home: bool = False) -> list[str]:
        """Send to the notify services that exist (a removed phone is skipped, not an error)."""
        sent = []
        for target in targets:
            if not self.hass.services.has_service("notify", target):
                _LOGGER.debug("IHC: push target notify.%s not found", target)
                continue
            if only_home and not self._push_target_home(target):
                continue
            self.hass.async_create_task(self._async_push_call(target, data))
            sent.append(target)
        return sent

    async def _async_push_call(self, target: str, data: dict) -> None:
        try:
            await self.hass.services.async_call("notify", target, data, blocking=True)
        except Exception as exc:  # noqa: BLE001 - a phone problem must never break the cycle
            _LOGGER.warning("IHC: push to notify.%s failed: %s", target, exc)

    def _push_clear(self, key: str) -> None:
        entry = self._push_active.pop(key, None)
        if entry and entry.get("sent_to"):
            self._push_to(entry["sent_to"], push_mod.clear_payload(f"ihc_{key}"))

    def _push_tick(self) -> None:
        """Every cycle: send what waited for the end of the quiet hours or a reminder."""
        if not self._push_active:
            return
        cfg = self.get_config()
        if self._push_quiet(cfg):
            return
        now = dt_util.utcnow()
        for key, entry in list(self._push_active.items()):
            if not entry.get("sent") or (entry.get("due") and now >= entry["due"]):
                self._push_send(key)

    def _setup_push_listener(self) -> None:
        if self._push_listener_unsub is None:
            self._push_listener_unsub = self.hass.bus.async_listen(
                "mobile_app_notification_action", self._on_push_action)

    @callback
    def _on_push_action(self, event) -> None:
        """A button of an IHC push was pressed on a phone."""
        parsed = push_mod.parse_action((event.data or {}).get("action"))
        if parsed is None:
            return
        verb, arg = parsed
        if verb == "SNOOZE":
            entry = self._push_active.get(arg)
            if entry is not None:
                entry["due"] = dt_util.utcnow() + timedelta(minutes=push_mod.SNOOZE_MINUTES)
            return
        if not self.get_room_config(arg):
            return
        if verb == "BOOST":
            self.set_room_boost(arg, push_mod.BOOST_MINUTES)
        elif verb == "AUTO":
            self.set_room_mode(arg, ROOM_MODE_AUTO)
        self._dismiss_room_pushes(arg, verb)

    def _dismiss_room_pushes(self, room_id: str, verb: str) -> None:
        """After a button did its job, its notification is done (bell + phones)."""
        key = {"BOOST": f"heating_period_blocked_{room_id}", "AUTO": f"manual_override_{room_id}"}.get(verb)
        if key:
            self._dismiss(key)
            if verb == "BOOST":
                self._heating_period_notified_rooms.discard(room_id)

    def async_push_test(self, targets: Optional[list] = None) -> dict:
        """Test message to the given (or the saved) phones, regardless of quiet hours."""
        names = [push_mod.service_name(t) for t in (targets if targets is not None else self._push_targets()) if t]
        data = push_mod.payload(
            self._t("IHC: Test", "IHC: test"),
            self._t("So sehen Hinweise von IHC auf diesem Handy aus.",
                    "This is how IHC notifications look on this phone."),
            "ihc_push_test", [])
        sent = self._push_to(names, data)
        return {"sent": sent, "missing": [n for n in names if n not in sent]}

    def _purge_legacy_warning_issues(self) -> None:
        """Drop Repairs issues of the warnings that are notifications since 2.8.6."""
        for room in self.get_rooms():
            rid = room.get(CONF_ROOM_ID, "")
            for prefix in self._NOTIFY_PREFIXES:
                ir.async_delete_issue(self.hass, DOMAIN, f"{prefix}{rid}")

    def _t(self, de: str, en: str) -> str:
        """Notification text in Home Assistant's language (German, else English)."""
        return de if str(self.hass.config.language or "de").lower().startswith("de") else en

    # ── v2.6 Komfort: "Mir ist kalt/warm", Personen, Wecker ──────────────────────
    async def async_feel(self, room_id: str, feeling: str) -> None:
        """"Mir ist kalt" (+1 °C) / "Mir ist warm" (-1 °C) for feel_duration_minutes,
        stacking up to ±2 °C; "reset" clears it. Every press also feeds the per-hour
        learning (comfort_learning.py) unless disabled."""
        cfg = self.get_config()
        now = dt_util.now()
        if feeling == "reset":
            self._feel_temp.pop(room_id, None)
        else:
            delta = 1 if feeling == "cold" else -1
            current = self._get_feel_temp_offset(room_id)
            new = comfort_learning.add_temporary(current, delta)
            minutes = int(cfg.get(CONF_FEEL_DURATION_MINUTES, DEFAULT_FEEL_DURATION_MINUTES))
            self._feel_temp[room_id] = [new, (now + timedelta(minutes=minutes)).isoformat()]
            if cfg.get(CONF_FEEL_LEARNING_ENABLED, DEFAULT_FEEL_LEARNING_ENABLED):
                presses = comfort_learning.prune(self._feel_presses.get(room_id, []), now)
                presses.append((now.isoformat(), now.hour, delta))
                self._feel_presses[room_id] = presses
        self._schedule_save()
        await self.async_request_refresh()

    async def async_reset_comfort_learning(self, room_id: Optional[str] = None) -> None:
        if room_id:
            self._feel_presses.pop(room_id, None)
        else:
            self._feel_presses.clear()
        self._schedule_save()
        await self.async_request_refresh()

    def _get_feel_temp_offset(self, room_id: str) -> float:
        entry = self._feel_temp.get(room_id)
        if not entry:
            return 0.0
        try:
            until = datetime.fromisoformat(entry[1])
        except (TypeError, ValueError, IndexError):
            self._feel_temp.pop(room_id, None)
            return 0.0
        if dt_util.now() >= until:
            self._feel_temp.pop(room_id, None)
            return 0.0
        return float(entry[0])

    def _get_feel_learned_offset(self, room_id: str) -> float:
        presses = self._feel_presses.get(room_id)
        if not presses:
            return 0.0
        return comfort_learning.learned_offset(presses, dt_util.now().hour)

    def _get_person_offset(self) -> tuple:
        """Average comfort offset of the persons currently at home (Wärmeempfinden)."""
        prefs = self.get_config().get(CONF_PERSON_PREFERENCES) or []
        home = []
        for p in prefs:
            if not isinstance(p, dict) or not p.get("person"):
                continue
            st = self.hass.states.get(p["person"])
            if st is not None and st.state == "home":
                try:
                    home.append((p["person"], float(p.get("offset", 0) or 0)))
                except (TypeError, ValueError):
                    continue
        if not home:
            return 0.0, []
        return round(sum(o for _, o in home) / len(home) * 2) / 2, [e for e, _ in home]

    def _get_wakeup_alarm_entities(self) -> list:
        configured = [e for e in (self.get_config().get(CONF_WAKEUP_ALARM_ENTITIES) or []) if e]
        if configured:
            return configured
        return sorted(s.entity_id for s in self.hass.states.async_all("sensor")
                      if s.entity_id.endswith("_next_alarm"))

    def _update_wakeup_alarms(self) -> None:
        """Remember each phone's alarm time: the next_alarm sensor jumps to the NEXT alarm
        as soon as it rings, but the room should stay warm for a while after waking up."""
        now = dt_util.utcnow()
        for eid in self._get_wakeup_alarm_entities():
            st = self.hass.states.get(eid)
            if st is None or st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                continue
            alarm = dt_util.parse_datetime(st.state)
            if alarm is None:
                continue
            alarm = dt_util.as_utc(alarm)
            last = self._wakeup_alarms.get(eid)
            # keep a recently rung alarm until its comfort window is over
            if last is None or last < now - timedelta(hours=3) or alarm <= last or last > now:
                self._wakeup_alarms[eid] = alarm

    def _is_wakeup_active(self) -> tuple:
        cfg = self.get_config()
        lead = int(cfg.get(CONF_WAKEUP_PREHEAT_MINUTES, DEFAULT_WAKEUP_PREHEAT_MINUTES))
        keep = int(cfg.get(CONF_WAKEUP_COMFORT_MINUTES, DEFAULT_WAKEUP_COMFORT_MINUTES))
        now = dt_util.utcnow()
        for eid, alarm in self._wakeup_alarms.items():
            if alarm - timedelta(minutes=lead) <= now <= alarm + timedelta(minutes=keep):
                return True, eid, alarm
        return False, None, None

    def _log_problem_once(self, key: str, message: str, *args) -> None:
        """A failing optional feature used to be logged at DEBUG only (invisible). Log the
        first occurrence as WARNING with traceback, repeats at DEBUG (no log spam)."""
        if key not in self._logged_once:
            self._logged_once.add(key)
            _LOGGER.warning(message, *args, exc_info=True)
        else:
            _LOGGER.debug(message, *args, exc_info=True)

    _REPAIR_UNAVAILABLE_MINUTES = 60

    def _check_repairs(self) -> None:
        """v2.6 – Repairs (Settings → System → Repairs) for configuration problems instead of
        silently degraded behaviour: an entity referenced in the IHC config doesn't exist
        (renamed/removed device), or a thermostat/sensor has been unavailable for an hour.
        Issues clear themselves once the entity is back. Runs every 5th cycle."""
        self._repair_check_counter += 1
        if self._repair_check_counter % 5 != 1:
            return
        if self._startup_time is None or (dt_util.utcnow() - self._startup_time).total_seconds() < 300:
            return  # give integrations time to load after an HA restart
        now = dt_util.utcnow()
        wanted: Dict[str, tuple] = {}
        cfg = self.get_config()
        refs: list = []  # (entity_id, room_name, role)
        for room in self.get_rooms():
            name = room.get(CONF_ROOM_NAME, room.get(CONF_ROOM_ID, ""))
            valves = list(room.get(CONF_VALVE_ENTITIES) or [])
            if room.get(CONF_VALVE_ENTITY) and room.get(CONF_VALVE_ENTITY) not in valves:
                valves.append(room.get(CONF_VALVE_ENTITY))
            refs += [(e, name, "Thermostat") for e in valves]
            if room.get(CONF_TEMP_SENSOR):
                refs.append((room.get(CONF_TEMP_SENSOR), name, "Temperatursensor"))
            refs += [(t.get("sensor"), name, "Temperatursensor") for t in (room.get(CONF_TEMP_SENSORS) or []) if isinstance(t, dict)]
            refs += [(e, name, "Fenstersensor") for e in (room.get(CONF_WINDOW_SENSORS) or [])]
            refs += [(e, name, "Rollladen") for e in (room.get(CONF_COVER_ENTITIES) or [])]
            for key, role in ((CONF_HUMIDITY_SENSOR, "Feuchtesensor"), (CONF_CO2_SENSOR, "CO₂-Sensor")):
                if room.get(key):
                    refs.append((room.get(key), name, role))
        if cfg.get(CONF_OUTDOOR_TEMP_SENSOR):
            refs.append((cfg.get(CONF_OUTDOOR_TEMP_SENSOR), "Global", "Außentemperatursensor"))
        if cfg.get(CONF_WEATHER_ENTITY):
            refs.append((cfg.get(CONF_WEATHER_ENTITY), "Global", "Wetter-Entität"))
        for entity_id, room_name, role in refs:
            if not entity_id:
                continue
            state = self.hass.states.get(entity_id)
            if state is None:
                self._unavailable_since.pop(entity_id, None)
                wanted[f"missing_{entity_id}"] = ("missing_entity", {"entity": entity_id, "room": room_name, "role": role})
                continue
            if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN) and role in ("Thermostat", "Temperatursensor", "Außentemperatursensor"):
                since = self._unavailable_since.setdefault(entity_id, now)
                minutes = (now - since).total_seconds() / 60
                if minutes >= self._REPAIR_UNAVAILABLE_MINUTES:
                    wanted[f"unavailable_{entity_id}"] = ("entity_unavailable", {
                        "entity": entity_id, "room": room_name, "role": role, "minutes": str(int(minutes)),
                    })
            else:
                self._unavailable_since.pop(entity_id, None)
                if role == "Temperatursensor" and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                    hours = self._sensor_report_age_hours(state)
                    if hours > self.SENSOR_STALE_HOURS:
                        wanted[f"stale_{entity_id}"] = ("sensor_stale", {
                            "entity": entity_id, "room": room_name, "hours": str(int(hours)),
                        })
        # v2.8 – mould index (surface humidity over time, VTT-like): notification at >= 1,
        # cleared below 0.5 (since 2.8.6 a notification, no longer a Repairs issue)
        if not self._legacy_warning_issues_purged:
            self._legacy_warning_issues_purged = True
            self._purge_legacy_warning_issues()
        for room in self.get_rooms():
            rid = room.get(CONF_ROOM_ID, "")
            idx = self._mould_index.get(rid, 0.0)
            name = room.get(CONF_ROOM_NAME, rid)
            active = idx >= 1.0 or (rid in self._mould_notified and idx >= 0.5)
            if active and rid not in self._mould_notified:
                self._mould_notified.add(rid)
                self._notify(
                    f"mould_risk_{rid}",
                    self._t(f"IHC: Schimmelgefahr in {name}", f"IHC: risk of mould in {name}"),
                    self._t(
                        f"In **{name}** ist die Luft seit längerer Zeit so feucht, dass kalte Ecken und "
                        "Wärmebrücken über 80 % Oberflächenfeuchte liegen (Schimmel-Index "
                        f"{idx:.1f} von 6). Mehrmals täglich 5–10 Minuten stoßlüften, Tür geschlossen "
                        "halten, Möbel ein paar Zentimeter von Außenwänden abrücken. Der Taupunkt-Wächter "
                        "im Nebenraum-Modus heizt genau so viel wie nötig.",
                        f"For a long time the air in **{name}** has been so humid that cold corners and "
                        "thermal bridges stay above 80 % surface humidity (mould index "
                        f"{idx:.1f} of 6). Air the room several times a day for 5–10 minutes, keep the "
                        "door closed, keep furniture a few centimetres away from outer walls. The "
                        "dew-point guard in the side-room settings heats exactly as much as needed."),
                )
            elif not active and rid in self._mould_notified:
                self._mould_notified.discard(rid)
                self._dismiss(f"mould_risk_{rid}")
        for issue_id, (key, placeholders) in wanted.items():
            ir.async_create_issue(
                self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING,
                translation_key=key, translation_placeholders=placeholders,
            )
        for issue_id in self._repair_issues - set(wanted):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        self._repair_issues = set(wanted)

    def _check_window_reminders(self, room_data: Dict[str, dict], outdoor_temp: Optional[float]) -> None:
        """v2.6 – "Fenster schließen!" after CONF_WINDOW_REMINDER_MINUTES of airing while it
        is cold outside. Works for real window sensors and the sensorless detection alike.
        Persistent notification (stable id, auto-dismissed) + an event for own automations
        (TTS, push, light flash)."""
        minutes = int(self.get_config().get(CONF_WINDOW_REMINDER_MINUTES, DEFAULT_WINDOW_REMINDER_MINUTES))
        now = dt_util.utcnow()
        cold_outside = outdoor_temp is None or outdoor_temp < 15.0
        for room_id, rdata in room_data.items():
            if rdata.get("window_open") and not rdata.get("child_lock"):
                self._window_open_since_wall.setdefault(room_id, now)
            else:
                self._window_open_since_wall.pop(room_id, None)
            since = self._window_open_since_wall.get(room_id)
            due = (
                minutes > 0 and cold_outside and since is not None
                and (now - since).total_seconds() >= minutes * 60
            )
            if due and room_id not in self._window_reminder_sent:
                self._window_reminder_sent.add(room_id)
                name = rdata.get("name", room_id)
                open_min = round((now - since).total_seconds() / 60)
                self.hass.bus.async_fire(EVENT_WINDOW_OPEN_TOO_LONG, {
                    "room_id": room_id, "room_name": name, "minutes": open_min,
                    "outdoor_temp": outdoor_temp, "auto_detected": bool(rdata.get("window_auto_detected")),
                })
                self._notify(
                    f"window_open_{room_id}",
                    self._t(f"IHC: Fenster in {name} schließen?", f"IHC: close the window in {name}?"),
                    self._t(
                        f"In **{name}** ist seit {open_min} min ein Fenster offen"
                        + (f" (draußen {outdoor_temp:.0f} °C)" if outdoor_temp is not None else "")
                        + ". Stoßlüften für 5–10 Minuten reicht – danach heizt IHC das Zimmer wieder.",
                        f"A window in **{name}** has been open for {open_min} min"
                        + (f" ({outdoor_temp:.0f} °C outside)" if outdoor_temp is not None else "")
                        + ". 5–10 minutes of airing are enough – IHC heats the room again afterwards.",
                    ),
                )
            elif not due and room_id in self._window_reminder_sent and since is None:
                self._window_reminder_sent.discard(room_id)
                self._dismiss(f"window_open_{room_id}")

    def _check_warmup_stall_notifications(self, room_data: Dict[str, dict]) -> None:
        """Notify when a room has been calling for heat far longer than its own learned
        warmup time without actually warming up - likely a real problem (airlock, boiler
        not firing, door blocking circulation), distinct from a mechanically stuck valve
        (trv_stuck_valves, which only looks at valve position). Same stable-notification-id
        create/dismiss pattern as _check_heating_period_notifications - no spam, auto-clears
        once the room either warms up or stops calling for heat.
        """
        if not self.get_config().get(CONF_WARMUP_STALL_NOTIFY_ENABLED, DEFAULT_WARMUP_STALL_NOTIFY_ENABLED):
            should_notify_now: set = set()
        else:
            should_notify_now = {
                room_id for room_id, rdata in room_data.items()
                if rdata.get("warmup_stall_active") and not rdata.get("child_lock")
            }

        for room_id in should_notify_now - self._warmup_stall_notified_rooms:
            name = (self.get_room_config(room_id) or {}).get(CONF_ROOM_NAME, room_id)
            rdata = room_data[room_id]
            elapsed = f"{(rdata.get('warmup_stall_minutes_elapsed') or 0):.0f}"
            exp = rdata.get("warmup_stall_expected_minutes")
            expected = f"{exp:.0f}" if exp else "?"
            self._notify(
                f"warmup_stall_{room_id}",
                self._t(f"IHC: {name} wird nicht wärmer", f"IHC: {name} is not warming up"),
                self._t(
                    f"**{name}** heizt seit {elapsed} min, ohne spürbar wärmer zu werden (erwartet: "
                    f"etwa {expected} min). Mögliche Ursachen: Luft im Heizkörper, Tür zu, der "
                    "Wärmeerzeuger liefert keine Wärme oder das Ventil ist falsch kalibriert. Bitte den "
                    "Heizkörper prüfen. Die Meldung verschwindet, sobald das Zimmer warm wird.",
                    f"**{name}** has been heating for {elapsed} min without getting noticeably warmer "
                    f"(expected: about {expected} min). Possible causes: air in the radiator, door "
                    "closed, the heat source isn't delivering heat or the valve is miscalibrated. "
                    "Please check the radiator. The message clears once the room warms up."),
            )
        for room_id in self._warmup_stall_notified_rooms - should_notify_now:
            self._dismiss(f"warmup_stall_{room_id}")
        self._warmup_stall_notified_rooms = should_notify_now

    def _setup_ha_schedule_listeners(self) -> None:
        """Subscribe to state changes of all HA schedule entities and condition entities.

        When a schedule.* entity or a condition_entity (input_boolean etc.) changes state,
        trigger an immediate coordinator refresh so the heating reacts without waiting up
        to 60 seconds for the next regular poll cycle.

        Example: Plan 1 (no condition) ends at 18:00. User switches boolean ON at 18:30.
        Plan 2 (condition: boolean=on, active until 20:00) should immediately start heating.
        """
        entity_ids: set[str] = set()
        for room in self.get_rooms():
            for ha_sched in room.get(CONF_HA_SCHEDULES, []):
                sched_entity = ha_sched.get("entity", "")
                if sched_entity:
                    entity_ids.add(sched_entity)
                cond_entity = ha_sched.get("condition_entity", "")
                if cond_entity:
                    entity_ids.add(cond_entity)
            # v3.0.0 – also the conditions of IHC schedule groups (plan variants)
            for group in room.get(CONF_SCHEDULES, []) or []:
                cond_entity = group.get("condition_entity", "")
                if cond_entity:
                    entity_ids.add(cond_entity)

        # No-op if entity set hasn't changed
        if entity_ids == self._ha_sched_listener_entities:
            return

        # Cancel old subscription
        if self._ha_sched_listener_unsub is not None:
            self._ha_sched_listener_unsub()
            self._ha_sched_listener_unsub = None

        self._ha_sched_listener_entities = entity_ids

        if not entity_ids:
            return

        @callback
        def _on_ha_sched_change(event: Event) -> None:
            """Trigger immediate coordinator refresh on schedule/condition state change."""
            new_state = event.data.get("new_state")
            old_state = event.data.get("old_state")
            new_s = new_state.state if new_state else None
            old_s = old_state.state if old_state else None
            if new_s == old_s:
                return  # attribute-only update, ignore
            entity_id = event.data.get("entity_id")
            _LOGGER.debug(
                "IHC: HA schedule/condition entity %s changed %s→%s, triggering refresh",
                entity_id, old_s, new_s,
            )
            self.hass.async_create_task(self.async_request_refresh())

        self._ha_sched_listener_unsub = async_track_state_change_event(
            self.hass, list(entity_ids), _on_ha_sched_change
        )
        _LOGGER.debug("IHC: Registered HA schedule listeners for %d entities", len(entity_ids))

    # ------------------------------------------------------------------
    # Roadmap 1.2 – Vacation assistant
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Roadmap 2.0 – Guest mode
    # ------------------------------------------------------------------

    def activate_guest_mode(self, duration_hours: Optional[int] = None) -> None:
        """
        Activate guest mode: all rooms get comfort temperature.
        Optionally auto-reverts to AUTO after duration_hours.
        """
        cfg = self.get_config()
        hours = duration_hours if duration_hours is not None else int(
            cfg.get(CONF_GUEST_DURATION_HOURS, DEFAULT_GUEST_DURATION_HOURS)
        )
        self._system_mode = SYSTEM_MODE_GUEST
        self._guest_mode_active = True
        self._guest_mode_until = datetime.now() + timedelta(hours=hours) if hours > 0 else None
        _LOGGER.info("IHC: Guest mode activated (duration: %s h)", hours if hours > 0 else "indefinite")
        self._schedule_save()
        self.hass.async_create_task(self.async_request_refresh())

    def deactivate_guest_mode(self) -> None:
        """Deactivate guest mode and return to AUTO."""
        self._system_mode = SYSTEM_MODE_AUTO
        self._guest_mode_active = False
        self._guest_mode_until = None
        _LOGGER.info("IHC: Guest mode deactivated")
        self._schedule_save()
        self.hass.async_create_task(self.async_request_refresh())

    def _check_guest_mode_expiry(self) -> None:
        """Auto-revert guest mode when its timer expires."""
        if not self._guest_mode_active:
            return
        if self._guest_mode_until is None:
            return
        if datetime.now() >= self._guest_mode_until:
            _LOGGER.info("IHC: Guest mode timer expired – returning to AUTO")
            self._system_mode = SYSTEM_MODE_AUTO
            self._guest_mode_active = False
            self._guest_mode_until = None
            self._schedule_save()

    # ------------------------------------------------------------------
    # Roadmap 1.1 – Temperature history
    # ------------------------------------------------------------------

    def _update_temp_history(self, room_id: str, current_temp: Optional[float]) -> None:
        """Append hourly temperature snapshot to the per-room history deque (7 days)."""
        if current_temp is None:
            return
        history = self._temp_history.setdefault(
            room_id, deque(maxlen=CONF_TEMP_HISTORY_SIZE)
        )
        now = dt_util.now().replace(tzinfo=None)  # HA time zone (chart labels), naive like stored entries
        # Only store one reading per hour (55-minute guard)
        if history:
            last_entry = list(history)[-1]
            try:
                last_dt = datetime.fromisoformat(last_entry["t"])
                if (now - last_dt).total_seconds() < 3300:  # 55 min
                    return
            except (ValueError, KeyError):
                pass  # old format or missing – allow overwrite
        ts = now.isoformat(timespec="minutes")   # "2026-03-15T14:30"
        history.append({"t": ts, "v": round(current_temp, 1)})

    def get_temp_history(self, room_id: str) -> list:
        return list(self._temp_history.get(room_id, []))

    def _update_target_history(self, room_id: str, target_temp: Optional[float]) -> None:
        """Append hourly target-temperature snapshot (same cadence as _update_temp_history)."""
        if target_temp is None:
            return
        history = self._target_history.setdefault(
            room_id, deque(maxlen=CONF_TEMP_HISTORY_SIZE)
        )
        now = dt_util.now().replace(tzinfo=None)
        if history:
            last_entry = list(history)[-1]
            try:
                last_dt = datetime.fromisoformat(last_entry["t"])
                if (now - last_dt).total_seconds() < 3300:  # 55 min
                    return
            except (ValueError, KeyError):
                pass
        ts = now.isoformat(timespec="minutes")
        history.append({"t": ts, "v": round(target_temp, 1)})

    def get_target_history(self, room_id: str) -> list:
        return list(self._target_history.get(room_id, []))

    # NOTE: _update_warmup_tracking, _detect_sensor_anomaly, _is_schedule_group_active,
    # get_next_schedule_period, get_avg_warmup_minutes, _get_solar_boost,
    # _get_energy_price_eco_offset, _get_weather_cold_boost, _get_current_energy_price,
    # _get_solar_power, _get_weather_forecast, _check_mold_risk, _get_mold_temp_boost,
    # _get_outdoor_humidity, _get_room_co2, _calculate_ventilation_advice
    # are now in the mixin classes (RoomLogicMixin, ClimateAdjustmentsMixin, ComfortManagerMixin)

    # NOTE: _apply_room_calibration and _check_room_presence are in ComfortManagerMixin
    # and PresenceManagerMixin respectively.

    # NOTE: _reset_runtime_if_new_day, _update_runtime_tracking, get_heating_runtime_today_minutes,
    # get_heating_runtime_yesterday_minutes, get_room_runtime_today_minutes, reset_runtime_stats,
    # _calculate_room_energy_today, calculate_efficiency_score are now in EnergyManagerMixin.

    # NOTE: _calculate_room_energy_today, _get_price_forecast_offset,
    # _get_eta_preheat_minutes, _async_check_vacation_calendar,
    # calculate_efficiency_score are now in EnergyManagerMixin, ClimateAdjustmentsMixin,
    # and VacationManagerMixin respectively.

    # ------------------------------------------------------------------
    # Temperature calculation logic
    # ------------------------------------------------------------------

    def _get_weather_outdoor_temp(self) -> Optional[float]:
        """v2.6 – outdoor temperature from the effective weather entity (fallback for
        setups without an outdoor sensor, or while it is unavailable)."""
        entity_id = self._get_weather_entity_id()
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        try:
            temp = float(state.attributes.get("temperature"))
        except (TypeError, ValueError):
            return None
        # Weather entities report in the HA unit system; IHC works in °C throughout
        unit = state.attributes.get("temperature_unit")
        if unit in ("°F", "℉"):
            temp = (temp - 32) * 5 / 9
        if not self._is_plausible_outdoor_temp(temp):
            return None
        self._outdoor_temp_source = f"weather:{entity_id}"
        return round(temp, 1)

    def _get_outdoor_temp(self) -> Optional[float]:
        cfg = self.get_config()
        sensor = cfg.get(CONF_OUTDOOR_TEMP_SENSOR)
        self._outdoor_temp_source = None
        if not sensor:
            # No outdoor sensor: use the weather entity so heating curve, Sommerautomatik
            # and Heizperioden-Automatik still work out of the box (v2.6).
            return self._get_weather_outdoor_temp()
        state = self.hass.states.get(sensor)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            # Outdoor sensor unavailable – reuse last known value (same 30-min window)
            cached = self._last_known_sensor_temps.get(f"__outdoor__{sensor}")
            if cached is not None:
                cached_value, cached_at = cached
                if (dt_util.utcnow() - cached_at).total_seconds() < self._SENSOR_FALLBACK_SECONDS:
                    self._outdoor_temp_source = f"sensor:{sensor}"
                    return cached_value
            return self._get_weather_outdoor_temp()
        try:
            raw = float(state.state)
        except ValueError:
            return self._get_weather_outdoor_temp()
        unit = state.attributes.get("unit_of_measurement")
        if unit in ("°F", "℉"):
            raw = (raw - 32) * 5 / 9
        if not self._is_plausible_outdoor_temp(raw):
            # Issue #76: a single glitch (6553.5, a timestamp, nan …) must never reach the
            # smoothing buffer or the daily average that drives the heating season.
            _LOGGER.warning("IHC: ignoring implausible outdoor temperature %s from %s", state.state, sensor)
            cached = self._last_known_sensor_temps.get(f"__outdoor__{sensor}")
            if cached is not None and (dt_util.utcnow() - cached[1]).total_seconds() < self._SENSOR_FALLBACK_SECONDS:
                self._outdoor_temp_source = f"sensor:{sensor}"
                return cached[0]
            return self._get_weather_outdoor_temp()
        # Cache the fresh reading under a namespaced key
        self._last_known_sensor_temps[f"__outdoor__{sensor}"] = (raw, dt_util.utcnow())
        self._outdoor_temp_source = f"sensor:{sensor}"

        smoothing = int(cfg.get(CONF_OUTDOOR_TEMP_SMOOTHING_MINUTES, DEFAULT_OUTDOOR_TEMP_SMOOTHING_MINUTES))
        if smoothing <= 1:
            return raw  # smoothing disabled or set to 0/1 → use raw reading

        # Feed into rolling buffer and return the moving average.
        # The buffer holds at most 60 entries (one per coordinator cycle = ~1 per minute).
        # We only use the last `smoothing` readings so the window length is configurable
        # without changing the deque maxlen.
        self._outdoor_temp_buffer.append(raw)
        n = min(smoothing, len(self._outdoor_temp_buffer))
        readings = list(self._outdoor_temp_buffer)[-n:]
        return round(sum(readings) / len(readings), 1)

    # Max age for last-known sensor temperature fallback (30 minutes)
    _SENSOR_FALLBACK_SECONDS: int = 1800

    # Issue #76 – plausibility limits. Readings outside are glitches (Zigbee 0xFFFF/10 =
    # 6553.5, -273, a timestamp, nan/inf) and are treated like an unavailable sensor.
    OUTDOOR_TEMP_PLAUSIBLE_MIN: float = -60.0
    OUTDOOR_TEMP_PLAUSIBLE_MAX: float = 60.0
    ROOM_TEMP_PLAUSIBLE_MIN: float = -30.0
    ROOM_TEMP_PLAUSIBLE_MAX: float = 100.0  # generous: also fits °F installations

    @classmethod
    def _is_plausible_outdoor_temp(cls, value) -> bool:
        try:
            v = float(value)
        except (TypeError, ValueError):
            return False
        return math.isfinite(v) and cls.OUTDOOR_TEMP_PLAUSIBLE_MIN <= v <= cls.OUTDOOR_TEMP_PLAUSIBLE_MAX

    # v2.7 – a battery sensor often stays "available" with a frozen value when it dies.
    # Room thermometers report at least hourly (also without a change), so no report for
    # this long means the value can't be trusted any more.
    SENSOR_STALE_HOURS: float = 4.0

    def _sensor_report_age_hours(self, state) -> float:
        ts = getattr(state, "last_reported", None) or state.last_updated
        return (dt_util.utcnow() - ts).total_seconds() / 3600.0

    def _get_sensor_temp(self, sensor_entity: str) -> Optional[float]:
        if not sensor_entity:
            return None
        state = self.hass.states.get(sensor_entity)
        if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN) \
                and self._sensor_report_age_hours(state) > self.SENSOR_STALE_HOURS:
            return None  # frozen value - treated like a failed sensor (Sicherheitsmodus)
        if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            try:
                value = float(state.state)
            except ValueError:
                return None
            if math.isfinite(value) and self.ROOM_TEMP_PLAUSIBLE_MIN <= value <= self.ROOM_TEMP_PLAUSIBLE_MAX:
                # Update last-known cache with fresh reading
                self._last_known_sensor_temps[sensor_entity] = (value, dt_util.utcnow())
                return value
            _LOGGER.warning("IHC: ignoring implausible temperature %s from %s", state.state, sensor_entity)
            # fall through to the last-known value below
        # Sensor unavailable/unknown – use last-known value if fresh enough
        cached = self._last_known_sensor_temps.get(sensor_entity)
        if cached is not None:
            cached_value, cached_at = cached
            age = (dt_util.utcnow() - cached_at).total_seconds()
            if age < self._SENSOR_FALLBACK_SECONDS:
                _LOGGER.debug(
                    "IHC: Sensor %s unavailable – using last known value %.1f°C (age %.0fs)",
                    sensor_entity, cached_value, age,
                )
                return cached_value
        return None

    def _room_radiator_temps(self, room: dict) -> tuple:
        """v3.0.0 – (flow, return) °C from the clamp-on sensors at the room's radiator, or
        (None, None) without both sensors or with implausible readings (e.g. swapped)."""
        fs, rs_ = room.get(CONF_RADIATOR_FLOW_SENSOR), room.get(CONF_RADIATOR_RETURN_SENSOR)
        if not fs or not rs_:
            return None, None
        flow, ret = self._get_sensor_temp(fs), self._get_sensor_temp(rs_)
        if not radiator_sensors_mod.plausible(flow, ret):
            return None, None
        return flow, ret

    def _get_room_temp_sensors_reading(self, room: dict) -> Optional[float]:
        """Combine a room's temperature sensor(s) into a single reading.

        CONF_TEMP_SENSORS (list of {sensor, presence_entity?, weight?}) is the multi-
        sensor source; the legacy singular CONF_TEMP_SENSOR is folded in as an extra
        entry if it isn't already present in that list, so a room with no
        CONF_TEMP_SENSORS configured behaves exactly as before - single sensor, no
        weighting, same _get_sensor_temp() call as pre-multi-sensor code.

        With more than one sensor: weighted average, each entry's base weight (default
        1.0) multiplied by TEMP_SENSOR_OCCUPIED_WEIGHT_BOOST while its optional
        presence_entity reads "on" - the currently-occupied area's sensor counts for
        more without fully discarding the others (a single flaky presence sensor can't
        blank out the rest of the room's reading). Sensors that are unavailable (even
        via _get_sensor_temp's own last-known-value fallback) are skipped entirely.
        """
        entries = list(room.get(CONF_TEMP_SENSORS) or [])
        single = room.get(CONF_TEMP_SENSOR, "")
        if single and not any(e.get("sensor") == single for e in entries):
            entries = [{"sensor": single}] + entries
        if not entries:
            return None
        if len(entries) == 1:
            return self._get_sensor_temp(entries[0].get("sensor", ""))

        total_weight = 0.0
        weighted_sum = 0.0
        for entry in entries:
            value = self._get_sensor_temp(entry.get("sensor", ""))
            if value is None:
                continue
            weight = float(entry.get("weight") or 1.0)
            presence_entity = entry.get("presence_entity", "")
            if presence_entity:
                pstate = self.hass.states.get(presence_entity)
                if pstate is not None and pstate.state == STATE_ON:
                    weight *= TEMP_SENSOR_OCCUPIED_WEIGHT_BOOST
            weighted_sum += value * weight
            total_weight += weight

        if total_weight <= 0:
            return None
        return round(weighted_sum / total_weight, 2)

    # ------------------------------------------------------------------
    # Main update cycle
    # ------------------------------------------------------------------

    async def _async_update_data(self) -> dict:
        """
        Main update cycle - called every UPDATE_INTERVAL seconds.

        Returns the full data dict that entities read from.

        Broken into named phases (the `_update_phase_*` / `_process_room` /
        `_build_update_result` helpers below) so this method reads as a table
        of contents instead of one ~650-line function. Each phase threads its
        state forward through the shared `ctx` dict rather than a long
        positional-argument chain - that mirrors how the original single
        function passed everything through local variables, just split at the
        seams that were already there (startup housekeeping → outdoor/boost
        signals → window cascade → per-room loop → aggregation → TRV output →
        energy/ventilation → result assembly).
        """
        ctx = await self._update_phase_startup_and_timers()
        ctx["ha_schedule_blocks_by_room"] = await self._async_fetch_ha_schedule_blocks_by_room()
        self._update_phase_outdoor_and_adjustments(ctx)
        self._update_phase_window_cascade(ctx)

        room_data: Dict[str, dict] = {}
        for room in self.get_rooms():
            room_id = room.get(CONF_ROOM_ID, "")
            if not room_id:
                continue
            room_data[room_id] = self._process_room(room, room_id, ctx)

        self._update_phase_aggregate_and_runtime(room_data, ctx)
        self._update_phase_apply_trv_setpoints(room_data, ctx)
        self._update_phase_energy_and_ventilation(room_data, ctx)

        return self._build_update_result(room_data, ctx)

    # ------------------------------------------------------------------
    # _async_update_data phases
    # ------------------------------------------------------------------

    async def _update_phase_startup_and_timers(self) -> Dict[str, Any]:
        """Phase 1: startup grace bookkeeping, timer expiry, presence/vacation
        housekeeping, and the hourly history-persistence trigger.

        Returns the `ctx` dict every later phase reads from and adds to.
        """
        # Startup grace period: pre-populate _last_sent_temps from TRV states so the
        # manual-override detector has a valid baseline on the very first run.
        # This prevents false "manuell bedient" notifications right after HA restart.
        if self._startup_cycles_remaining > 0:
            self._startup_cycles_remaining -= 1
            self._startup_time = dt_util.utcnow()  # record when first cycle ran
            self._prefill_window_states()
            self._prefill_last_sent_temps()
            self._setup_window_listeners()
            self._setup_ha_schedule_listeners()
            self._setup_trv_listeners()
            await self._async_startup_presence_sync()

        # Check whether we are still inside the startup grace window.
        # During grace: TRVs stay at frost-protection temp, heating switch stays off.
        # This prevents blasting heat while window/temp sensors haven't reported yet.
        cfg = self.get_config()
        grace_seconds = int(cfg.get(CONF_STARTUP_GRACE_SECONDS, DEFAULT_STARTUP_GRACE_SECONDS))
        startup_grace_active = (
            self._startup_time is not None
            and grace_seconds > 0
            and (dt_util.utcnow() - self._startup_time).total_seconds() < grace_seconds
        )

        # Expire any boost timers
        self._check_boost_expiry()

        # Check guest mode timer expiry (Roadmap 2.0)
        self._check_guest_mode_expiry()

        # Presence-based auto-away
        self._update_presence_auto_away()

        # Vacation assistant: auto-activate/deactivate based on date range (Roadmap 1.2)
        self._update_vacation_auto_mode()

        # v1.4 – Auto-detect vacation from HA calendar (once per day)
        self.hass.async_create_task(self._async_check_vacation_calendar())

        # Rückkehr-Vorheizung: pre-heat before returning from vacation (Roadmap 2.0)
        self._update_vacation_return_preheat()

        # v2.6 – weather forecast via weather.get_forecasts (cached 30 min)
        try:
            await self._async_refresh_weather_forecast()
        except Exception:
            self._log_problem_once("forecast", "IHC: weather forecast refresh failed")

        # Persist temperature history once per hour (survives HA restarts)
        now = datetime.now()
        if self._history_last_saved is None or (now - self._history_last_saved).total_seconds() >= 3600:
            self._history_last_saved = now
            self._schedule_save()

        return {"cfg": cfg, "startup_grace_active": startup_grace_active}

    def _update_phase_outdoor_and_adjustments(self, ctx: Dict[str, Any]) -> None:
        """Phase 2: outdoor temperature, heating-curve base, and the boost/offset
        signals (solar, energy price, weather cold, ETA pre-heat, holiday
        calendar) every room's target-temperature calculation needs. Adds its
        results to `ctx` in place.
        """
        cfg = ctx["cfg"]

        self._update_wakeup_alarms()
        self._update_load_shedding(cfg)
        outdoor_temp = self._get_outdoor_temp()
        curve_target = (
            self._heating_curve.get_target_temp(self._curve_outdoor(outdoor_temp))
            if outdoor_temp is not None
            else None
        )
        # v3.0.0 – what the curve actually does now: the weather correction every room gets
        # on top of its Wohlfühltemperatur (0 at 10 °C outside)
        curve_correction = (
            round(curve_target - self._heating_curve.get_target_temp(CURVE_REFERENCE_OUTDOOR), 2)
            if curve_target is not None else None
        )
        # Feed the automatic Heizperioden-Erkennung + Sommerautomatik-Hysterese once per
        # cycle (independent of whether either is actually in effect) BEFORE evaluating
        # them below, so the hysteresis states are current for this cycle, not stale.
        self._update_heating_period_auto_tracking(outdoor_temp)
        summer_mode = self._is_summer_mode_active()
        heating_period_active = self._is_heating_period_active()

        # Compute forecast cold night status for data dict / sensor. Also find which day
        # within the lookahead window actually triggered it (earliest below-threshold day),
        # since with CONF_FORECAST_LOOKAHEAD_DAYS > 1 this may not be tonight - the frontend
        # banner needs this to say "in 2 days" instead of always "tonight".
        forecast_coldnight_active = False
        forecast_coldnight_min_temp = None
        forecast_coldnight_days_ahead = None
        if cfg.get(CONF_FORECAST_COLDNIGHT_ENABLED, DEFAULT_FORECAST_COLDNIGHT_ENABLED):
            _fc = self._get_weather_forecast()
            if _fc:
                _lookahead_days = int(cfg.get(CONF_FORECAST_LOOKAHEAD_DAYS, DEFAULT_FORECAST_LOOKAHEAD_DAYS))
                _cn_temp = float(cfg.get(CONF_FORECAST_COLDNIGHT_TEMP, DEFAULT_FORECAST_COLDNIGHT_TEMP))
                for _day in _fc.get("forecast") or []:
                    if _day.get("day_offset", 0) >= _lookahead_days or _day.get("min") is None:
                        continue
                    if _day["min"] <= _cn_temp:
                        forecast_coldnight_active = True
                        forecast_coldnight_min_temp = _day["min"]
                        forecast_coldnight_days_ahead = _day.get("day_offset", 0)
                        break  # list is already day_offset-ordered - first hit is the earliest

        # v1.8 – Holiday calendar: check if a holiday/school-holiday event is currently active
        holiday_active = False
        holiday_calendar = cfg.get(CONF_HOLIDAY_CALENDAR)
        if holiday_calendar:
            cal_state = self.hass.states.get(holiday_calendar)
            if cal_state and cal_state.state in ("on", "1", "true"):
                holiday_active = True
        holiday_schedule_mode = cfg.get(CONF_HOLIDAY_SCHEDULE_MODE, DEFAULT_HOLIDAY_SCHEDULE_MODE)
        # Store as instance variables so room_logic.py (_calculate_target_temp) can access them
        self._holiday_active = holiday_active
        self._holiday_schedule_mode = holiday_schedule_mode

        solar_boost = self._get_solar_boost()
        # Use enhanced price-forecast offset (Tibber / Nordpool hourly aware)
        price_eco_offset = self._get_price_forecast_offset()
        if self._grid_dimmed:
            # §14a: no extra heat (cheap-hour boost) while the grid operator limits the power
            price_eco_offset = min(price_eco_offset, 0.0)
        # v3.0.0 – look ahead: pre-heat before expensive stretches (opt-in, price_planner.py)
        price_slots = (self._get_price_slots()
                       if cfg.get(CONF_PRICE_PREHEAT_ENABLED, DEFAULT_PRICE_PREHEAT_ENABLED) else [])
        self._price_block = price_planner_mod.next_expensive_block(price_slots) if price_slots else None
        self._price_block_at = dt_util.now()
        cold_boost = self._get_weather_cold_boost()
        # v1.4 – ETA pre-heat: minutes until someone arrives home
        eta_minutes = self._get_eta_preheat_minutes()
        self._current_eta_minutes = eta_minutes

        ctx.update({
            "outdoor_temp": outdoor_temp,
            "curve_target": curve_target,
            "curve_correction": curve_correction,
            "summer_mode": summer_mode,
            "summer_mode_auto_active": self._summer_mode_auto_active,
            "summer_mode_rolling_avg": self.get_summer_mode_rolling_avg(),
            "heating_period_active": heating_period_active,
            "heating_period_auto_active": self._heating_period_auto_active,
            "heating_period_rolling_avg": self.get_heating_period_rolling_avg(),
            "forecast_coldnight_active": forecast_coldnight_active,
            "forecast_coldnight_min_temp": forecast_coldnight_min_temp,
            "forecast_coldnight_days_ahead": forecast_coldnight_days_ahead,
            "holiday_active": holiday_active,
            "holiday_schedule_mode": holiday_schedule_mode,
            "solar_boost": solar_boost,
            "price_eco_offset": price_eco_offset,
            "price_slots": price_slots,
            "cold_boost": cold_boost,
            "eta_minutes": eta_minutes,
        })

    def _update_phase_window_cascade(self, ctx: Dict[str, Any]) -> None:
        """Phase 3: window-cascade pre-pass - tracks how long each room's window
        has been open and computes which rooms should currently be cascaded
        down by a neighbor that has been airing out too long. Populates
        self._window_cascade_active and self._window_opened_at, both read by
        _process_room() for every room; also stamps ctx["now_cascade"] so the
        per-room pass and this pass agree on "now".
        """
        _now_cascade = datetime.now()
        _new_cascade: Dict[str, tuple] = {}  # target_room_id → (offset, source_room_name)
        for _cr in self.get_rooms():
            _cr_id = _cr.get(CONF_ROOM_ID, "")
            if not _cr_id:
                continue
            _cascade_target_ids = _cr.get(CONF_WINDOW_CASCADE_ROOMS, [])
            if not _cascade_target_ids:
                # No cascade configured – still track window-open time for future use
                _win_open = self._is_window_open(_cr, None)
                if not _win_open:
                    self._window_opened_at[_cr_id] = None
                elif self._window_opened_at.get(_cr_id) is None:
                    self._window_opened_at[_cr_id] = _now_cascade
                continue
            _win_open = self._is_window_open(_cr, None)
            if not _win_open:
                self._window_opened_at[_cr_id] = None
                continue
            if self._window_opened_at.get(_cr_id) is None:
                self._window_opened_at[_cr_id] = _now_cascade
            _opened_at = self._window_opened_at[_cr_id]
            _delay_min = int(_cr.get(CONF_WINDOW_CASCADE_DELAY_MINUTES, DEFAULT_WINDOW_CASCADE_DELAY_MINUTES))
            _open_min = (_now_cascade - _opened_at).total_seconds() / 60.0
            if _open_min < _delay_min:
                continue  # Not yet long enough
            _offset = float(_cr.get(CONF_WINDOW_CASCADE_OFFSET, DEFAULT_WINDOW_CASCADE_OFFSET))
            _src_name = _cr.get(CONF_ROOM_NAME, _cr_id)
            for _tgt_id in _cascade_target_ids:
                # Keep the largest offset if multiple source rooms cascade into same target
                existing = _new_cascade.get(_tgt_id)
                if existing is None or _offset > existing[0]:
                    _new_cascade[_tgt_id] = (_offset, _src_name)
        self._window_cascade_active = _new_cascade
        ctx["now_cascade"] = _now_cascade

    def _update_window_auto_detect(self, room: dict, room_id: str, temp: Optional[float], cfg: dict) -> bool:
        """v2.6 – sensorless open-window detection (see window_auto_detect.py).

        Only for rooms with no window sensor at all - a real sensor always wins.
        """
        has_sensor = bool(room.get(CONF_WINDOW_SENSOR)) or any(room.get(CONF_WINDOW_SENSORS) or [])
        if has_sensor or not cfg.get(CONF_WINDOW_AUTO_DETECT_ENABLED, DEFAULT_WINDOW_AUTO_DETECT_ENABLED):
            self._window_auto_state.pop(room_id, None)
            return False
        state = self._window_auto_state.setdefault(room_id, window_auto_new_state())
        was_active = state.get("active_since") is not None
        active = update_auto_window(
            state,
            time.monotonic(),
            temp,
            float(cfg.get(CONF_WINDOW_AUTO_DETECT_DROP, DEFAULT_WINDOW_AUTO_DETECT_DROP)),
            int(cfg.get(CONF_WINDOW_AUTO_DETECT_MINUTES, DEFAULT_WINDOW_AUTO_DETECT_MINUTES)) * 60,
            int(cfg.get(CONF_WINDOW_AUTO_DETECT_HOLD_MINUTES, DEFAULT_WINDOW_AUTO_DETECT_HOLD_MINUTES)) * 60,
        )
        if active != was_active:
            _LOGGER.info(
                "IHC: %s – sensorless window detection %s (temp %s °C)",
                room.get(CONF_ROOM_NAME, room_id), "OPEN" if active else "closed", temp,
            )
        return active

    def _process_room(self, room: dict, room_id: str, ctx: Dict[str, Any]) -> dict:
        """Phase 4 (run once per configured room): compute this room's target
        temperature through the full priority chain and boosts, resolve its
        heating demand (TRV-blended, safety-gated, Optimum-Stop-aware), update
        its learning trackers, and return the room_data entry for it.
        """
        cfg = ctx["cfg"]
        outdoor_temp = ctx["outdoor_temp"]
        solar_boost = ctx["solar_boost"]
        price_eco_offset = ctx["price_eco_offset"]
        cold_boost = ctx["cold_boost"]
        _now_cascade = ctx["now_cascade"]

        raw_temp = self._get_room_temp_sensors_reading(room)
        calibrated_temp = self._apply_room_calibration(room, raw_temp)

        # TRV sensor data integration.
        # Returns three values with distinct roles:
        #   current_temp  – Ist-Temperatur for display, window/frost/mold logic
        #                   Always room sensor; TRV only as last-resort fallback.
        #   demand_temp   – Temperature for demand calculation.
        #                   TRV mode: TRV sensor directly (faster, at radiator).
        #                   Switch mode / no TRV: same as current_temp.
        #   trv_raw_temp  – Unmodified TRV average for diagnostics.
        trv_data = self._get_trv_data(room)
        current_temp, demand_temp, trv_raw_temp = self._blend_trv_temp(
            room, calibrated_temp, trv_data
        )
        # v3.0.0 – Fußbodenheizung: actuator state, floor probe, open time for the RC model
        floor_state = self._read_floor_state(room, room_id)
        trv_data = {**trv_data, "floor_cum_on": floor_state["cum_on"]}

        window_open = self._is_window_open(room, current_temp)
        # v2.6 – sensorless window detection (temperature drop) for rooms without any
        # window sensor. Uses the room sensor reading, not the TRV-blended value: the
        # TRV's own temperature also drops whenever IHC closes the valve.
        window_auto_detected = self._update_window_auto_detect(room, room_id, calibrated_temp, cfg)
        if window_auto_detected:
            window_open = True
        room_mode = self.get_room_mode(room_id)
        deadband = float(room.get(CONF_DEADBAND, DEFAULT_DEADBAND))

        # ── Manual mode auto-reset on schedule transition ─────────────────
        if room_mode == ROOM_MODE_MANUAL:
            manual_since = self._room_manual_since.get(room_id)
            if manual_since is not None:
                reset_to_auto = False
                # 1. HA schedule: reset when a bound schedule entity really switched since
                # manual was set. v3.0.0 – compares the state, not last_changed: a schedule
                # helper that loads after IHC (every HA restart) or comes back from
                # "unavailable" got a fresh last_changed and reset manual mode to auto.
                snap = self._room_manual_sched_states.setdefault(room_id, {})
                for ha_sched in room.get(CONF_HA_SCHEDULES, []):
                    eid = ha_sched.get("entity", "")
                    st = self.hass.states.get(eid)
                    if st is None or st.state in ("unknown", "unavailable"):
                        continue
                    if eid not in snap:
                        snap[eid] = st.state   # first real state since manual was set
                    elif snap[eid] != st.state:
                        reset_to_auto = True
                        break
                # 2. IHC schedule: reset if the active period has changed since manual was set
                if not reset_to_auto and room.get(CONF_SCHEDULES):
                    # only the groups that apply now (v3.0.0 - a group whose condition is not
                    # met changing its period used to end manual mode too)
                    _now = dt_util.now()
                    mgr = self._room_schedule_manager(room, _now)
                    if mgr:
                        active = mgr.get_active_period(now=_now)
                        current_key = f"{active.get('start')}|{active.get('end')}" if active else "none"
                        stored_key = self._room_manual_period_key.get(room_id)
                        if stored_key is None:
                            # First cycle after entering manual – snapshot current period
                            self._room_manual_period_key[room_id] = current_key
                        elif current_key != stored_key:
                            reset_to_auto = True
                # 3. Fixed timeout, independent of schedule transitions (global opt-in via
                # CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES, 0 = off/unchanged behavior)
                if not reset_to_auto:
                    timeout_minutes = int(
                        self.get_config().get(CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES, DEFAULT_MANUAL_OVERRIDE_TIMEOUT_MINUTES)
                    )
                    if timeout_minutes > 0 and (dt_util.utcnow() - manual_since).total_seconds() / 60 >= timeout_minutes:
                        reset_to_auto = True
                if reset_to_auto:
                    _LOGGER.info("IHC: Room %s auto-reset from MANUAL to AUTO (schedule transitioned)", room_id)
                    self.set_room_mode(room_id, ROOM_MODE_AUTO)
                    room_mode = ROOM_MODE_AUTO
        # ─────────────────────────────────────────────────────────────────

        # Update temperature history (Roadmap 1.1)
        self._update_temp_history(room_id, current_temp)

        # Room-level presence check (Roadmap 1.2 – exposed to UI)
        room_presence_active = self._check_room_presence(room)

        target_temp, meta = self._calculate_target_temp(room, outdoor_temp)
        # Base decision before any boost - used to tell whether the schedule/mode moved on
        # while a "previous" window restore is being held (see below).
        _base_decision = (meta.get("source"), target_temp)

        # Emergency frost protection when system is OFF (and not already frost-protecting):
        # If outdoor temp is below 0°C AND room temp is very cold (<10°C) AND window is closed,
        # override to frost protection to prevent pipe freezing.
        if (
            meta.get("source") == "system_off"
            and outdoor_temp is not None and outdoor_temp < 0.0
            and current_temp is not None and current_temp < 10.0
            and not window_open
        ):
            target_temp = self._get_frost_protection_temp()
            meta["source"] = "frost_protection"
            meta["emergency_frost"] = True
        # Store the outdoor-regulated effective preset temps so entities can expose them
        comfort_eff, eco_eff, sleep_eff, away_eff = self._get_room_preset_temps(room, outdoor_temp)

        _FIXED_SOURCES = ("frost_protection", "system_off", "system_away", "system_vacation", "room_off",
                          "room_away", "manual", "temp_threshold_override", "boost")
        # v2.6 – warm aufwachen: comfort temperature from shortly before the phone alarm
        # until a while after it (bedroom/bathroom opt-in)
        wakeup_active = False
        if room.get(CONF_WAKEUP_ENABLED, DEFAULT_WAKEUP_ENABLED) and meta.get("source") not in _FIXED_SOURCES \
                and room_mode != ROOM_MODE_MANUAL:
            wakeup_active, _alarm_eid, _alarm_at = self._is_wakeup_active()
            if wakeup_active and comfort_eff is not None and target_temp < comfort_eff:
                target_temp = comfort_eff
                meta["source"] = "wakeup"
                meta["wakeup_alarm"] = _alarm_at.isoformat() if _alarm_at else None

        # v2.7.1 – what was decided in Phase A, plus every adjustment on top of it, so the
        # panel can explain "20.5 + 0.5 felt = 21.0" instead of showing an unexplained value.
        _target_base = target_temp
        _adjustments: list = []

        def _note(key: str, before: float, after: float) -> None:
            if abs(after - before) >= 0.05:
                _adjustments.append({"key": key, "delta": round(after - before, 1)})

        # A temperature someone set by hand (room mode "manual", or a TRV turned by hand,
        # which IHC adopts as manual) is exactly what they want: automatic boosts
        # (solar/price/mold/cold/CO2/felt) must not move it. Mold protection used to add
        # +1 °C here, so the thermostat jumped back up every time it was turned down.
        _manual_target = meta.get("source") == "manual" or room_mode == ROOM_MODE_MANUAL

        # Apply solar boost (Roadmap 1.3)
        _t0 = target_temp
        if solar_boost > 0 and not _manual_target and meta.get("source") not in ("frost_protection", "system_away", "system_vacation", "room_off"):
            target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)), target_temp + solar_boost)
            meta["solar_boost"] = solar_boost
        _note("solar", _t0, target_temp)

        # Apply energy price offset (Roadmap 1.3)
        # price_eco_offset > 0 → cheap hour: raise setpoint to store heat
        # price_eco_offset < 0 → expensive hour: lower setpoint to save energy
        _t0 = target_temp
        _target_before_price = target_temp
        if price_eco_offset != 0 and not _manual_target and meta.get("source") not in ("frost_protection", "system_away", "system_vacation", "room_off"):
            target_temp = min(
                float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)),
                max(float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)), target_temp + price_eco_offset),
            )
            meta["price_eco_offset"] = price_eco_offset
        _note("price", _t0, target_temp)

        # v3.0.0 – vorausschauend: before an expensive stretch, warm the room just enough that
        # it lasts through it without heating (price_planner.py, Kapitel 15 Stufe 21a)
        meta["price_preheat"] = None
        if (ctx["price_slots"] and not self._grid_dimmed and not _manual_target and price_eco_offset >= 0
                and not window_open and meta.get("source") not in _PRICE_PREHEAT_SKIP):
            _model = self._thermal_models.get(room_id)
            _plan = price_planner_mod.plan_room(
                ctx["price_slots"], _model["theta"] if thermal_model_mod.ready(_model) else None,
                outdoor_temp, _target_before_price,
                float(cfg.get(CONF_ENERGY_PRICE_ECO_OFFSET, DEFAULT_ENERGY_PRICE_ECO_OFFSET)),
                float(cfg.get(CONF_PRICE_PREHEAT_MAX_K, DEFAULT_PRICE_PREHEAT_MAX_K) or 0))
            if _plan["phase"] in ("waiting", "preheat"):
                _blk = _plan["block"]
                meta["price_preheat"] = {
                    "phase": _plan["phase"], "boost": _plan["boost"], "learned": _plan["learned"],
                    "lead_minutes": round(_plan["lead_h"] * 60),
                    "start": (dt_util.now() + timedelta(hours=_blk["start_h"])).isoformat(timespec="minutes"),
                    "hours": _blk["hours"], "price": _blk["price"],
                }
            _extra = _plan["boost"] - max(0.0, price_eco_offset)   # a cheap-hour boost already counts
            if _extra > 0:
                _t0 = target_temp
                target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)), target_temp + _extra)
                _note("price_preheat", _t0, target_temp)

        # Mold protection boost (Roadmap 2.0) – raise target to reduce humidity risk
        mold_boost = self._get_mold_temp_boost(room, current_temp)
        if _manual_target or room.get(CONF_DEWPOINT_GUARD_ENABLED, DEFAULT_DEWPOINT_GUARD_ENABLED):
            mold_boost = 0.0   # ventilation advice still reports the risk; the dew-point guard
                               # (v2.8) replaces the flat +1 °C where it is switched on
        _t0 = target_temp
        if mold_boost > 0 and meta.get("source") not in ("frost_protection", "system_away", "system_vacation"):
            target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)), target_temp + mold_boost)
            meta["mold_boost"] = mold_boost
        _note("mold", _t0, target_temp)

        # Weather cold boost – raise target on forecasted cold days
        _t0 = target_temp
        if cold_boost > 0 and not _manual_target and meta.get("source") not in ("frost_protection", "system_away", "system_vacation", "room_off"):
            target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)), target_temp + cold_boost)
            meta["cold_boost"] = cold_boost
        _note("cold", _t0, target_temp)

        # v1.8 – CO₂ predictive pre-heat boost:
        # If CO₂ will hit threshold_bad within 5 minutes, raise target by +1 °C so
        # the room is already warm when the window needs to be opened for ventilation.
        _t0 = target_temp
        if not _manual_target and meta.get("source") not in ("frost_protection", "system_away", "system_vacation", "room_off"):
            _co2_ppm_now = self._get_room_co2(room)
            if _co2_ppm_now is not None:
                _co2_eta = self._get_co2_ventilation_eta(room_id, room, _co2_ppm_now)
                if _co2_eta is not None and _co2_eta <= 5.0:
                    target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)), target_temp + 1.0)
                    meta["co2_preheat_boost"] = True
        _note("co2", _t0, target_temp)

        # v2.8 – felt temperature = operative temperature (ISO 7730 / EN 16798): mean of air
        # and radiant temperature (cold walls/windows from outdoor temp + glazing), minus a
        # small dry-air term. Replaces the Steadman formula (made for outdoor heat - it
        # overstated humidity indoors). Humidity: room sensor, else the TRV's.
        room_humidity = self._get_room_humidity_reading(room)
        felt_humidity = room_humidity if room_humidity is not None else trv_data.get("trv_humidity")
        _glazing = room.get(CONF_WINDOW_GLAZING, DEFAULT_WINDOW_GLAZING)
        felt_temperature = None
        if current_temp is not None:
            felt_temperature = comfort_felt(current_temp, outdoor_temp, felt_humidity, _glazing)

        # Optional (opt-in): raise the target so the room FEELS like its target. The
        # heating curve already raises the target when it is cold outside (that is its
        # job: compensate cold walls), so only what it does not cover is added - e.g. old
        # windows, or targets that do not come from the curve. Applied before the
        # eco/sleep/away maximum (v2.7.1) and never on a hand-set temperature.
        _t0 = target_temp
        if (
            cfg.get(CONF_FELT_TEMP_ADJUSTMENT_ENABLED, DEFAULT_FELT_TEMP_ADJUSTMENT_ENABLED)
            and current_temp is not None
            and not _manual_target
            and meta.get("source") not in ("frost_protection", "system_away", "system_vacation", "room_off")
        ):
            need = comfort_boost(current_temp, outdoor_temp, felt_humidity, _glazing,
                                 float(cfg.get(CONF_FELT_TEMP_ADJUSTMENT_MAX, DEFAULT_FELT_TEMP_ADJUSTMENT_MAX)))
            curve_comp = 0.0
            if outdoor_temp is not None and not room.get(CONF_COMFORT_TEMP_ENTITY) \
                    and meta.get("schedule_mode") != "manual":
                curve_comp = max(0.0, self._heating_curve.get_target_temp(self._curve_outdoor(outdoor_temp))
                                 - self._heating_curve.get_target_temp(CURVE_REFERENCE_OUTDOOR))
            felt_boost = round(max(0.0, need - curve_comp), 2)
            if felt_boost > 0:
                target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)), target_temp + felt_boost)
                meta["felt_temp_boost"] = felt_boost
        _note("felt", _t0, target_temp)

        # Additive boosts above (mold/solar/price/cold/CO2) only clamp to the room's hard
        # max_temp, so they used to push an eco/sleep/away target past that preset's own
        # configured maximum (e.g. sleep_max 17 -> 16.8 + mold +1 = 17.8 shown as 18).
        _src = meta.get("source", "")
        _mode_tag = meta.get("schedule_mode") or meta.get("ha_schedule_mode") or meta.get("off_mode") or ""
        _preset_max = None
        if _src in ("eco", "ha_schedule_eco") or _mode_tag == "eco":
            _preset_max = float(room.get(CONF_ECO_MAX_TEMP, DEFAULT_ECO_MAX_TEMP))
        elif _src in ("sleep", "ha_schedule_sleep") or _mode_tag == "sleep":
            if not room.get(CONF_SLEEP_TEMP_PROFILE):
                _preset_max = float(room.get(CONF_SLEEP_MAX_TEMP, DEFAULT_SLEEP_MAX_TEMP))
        elif _src == "room_away" or _mode_tag == "away":
            _preset_max = float(room.get(CONF_AWAY_MAX_TEMP, DEFAULT_AWAY_MAX_TEMP))
        if _preset_max is not None and cfg.get(CONF_MOLD_BOOST_EXCEEDS_PRESET_MAX, DEFAULT_MOLD_BOOST_EXCEEDS_PRESET_MAX):
            _preset_max += mold_boost  # opt-in: only the mold boost may exceed the preset max
        if _preset_max is not None and meta.get("source") != "comfort_extended" and target_temp > _preset_max:
            _t0 = target_temp
            target_temp = max(_preset_max, float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)))
            _note("preset_max", _t0, target_temp)

        # v2.6 – global saving offset ("Spar-Regler"): every °C less saves roughly 6 % heating
        # energy. Not applied to fixed/explicit targets (frost, away, vacation, off, manual,
        # safety threshold, boost) - those are already deliberate values.
        saving = float(cfg.get(CONF_SAVING_OFFSET, DEFAULT_SAVING_OFFSET))
        if saving > 0 and meta.get("source") not in (
            "frost_protection", "system_off", "system_away", "system_vacation", "room_off", "room_away",
            "manual", "temp_threshold_override", "boost",
        ) and room_mode != ROOM_MODE_MANUAL:
            _t0 = target_temp
            target_temp = max(self._get_frost_protection_temp(),
                              float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)), target_temp - saving)
            meta["saving_offset"] = saving
            _note("saving", _t0, target_temp)

        # v2.6 – Wärmeempfinden: persons at home (average) + "Mir ist kalt/warm" (temporary
        # press + learned per-hour offset). Same exclusions as the saving offset.
        person_offset, persons_home = self._get_person_offset()
        feel_temp = self._get_feel_temp_offset(room_id)
        feel_learned = self._get_feel_learned_offset(room_id)
        comfort_adjust = person_offset + feel_temp + feel_learned
        if comfort_adjust and meta.get("source") not in _FIXED_SOURCES and room_mode != ROOM_MODE_MANUAL:
            _t0 = target_temp
            target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)),
                              max(self._get_frost_protection_temp(), target_temp + comfort_adjust))
            meta["comfort_adjust"] = round(comfort_adjust, 1)
            _note("feel", _t0, target_temp)

        # Window restore mode: snapshot/restore target_temp around window open events
        prev_win = self._prev_window_open.get(room_id, False)
        if window_open and not prev_win:
            # Window just opened → snapshot pre-window target so we can restore it later
            # (if a previous restore is still being held, that held value is what the TRV had)
            _prev_hold = self._window_restore_hold.pop(room_id, None)
            self._pre_window_temps[room_id] = (
                _prev_hold[0] if _prev_hold is not None and _prev_hold[1] == _base_decision else target_temp
            )
        elif not window_open and prev_win:
            # Window just closed → restore previous target if mode == "previous"
            restore_mode = room.get(CONF_WINDOW_RESTORE_MODE, DEFAULT_WINDOW_RESTORE_MODE)
            if restore_mode == "previous" and room_id in self._pre_window_temps:
                # Hold the restored value until the underlying decision changes (next
                # schedule period, mode change, ...). It used to be applied for exactly one
                # 60 s cycle, after which the schedule value silently took over again.
                self._window_restore_hold[room_id] = (self._pre_window_temps.pop(room_id), _base_decision)
            else:
                self._pre_window_temps.pop(room_id, None)
        elif window_open:
            self._window_restore_hold.pop(room_id, None)
        self._prev_window_open[room_id] = window_open
        _hold = self._window_restore_hold.get(room_id)
        if _hold is not None and not window_open:
            if _hold[1] == _base_decision and _base_decision[0] not in (
                "system_off", "frost_protection", "system_away", "system_vacation",
                "guest_mode", "system_heat", "temp_threshold_override", "room_off",
            ):
                _note("window_restore", target_temp, _hold[0])
                target_temp = _hold[0]
                meta["source"] = f"{meta.get('source', 'schedule')}+window_restore"
            else:
                self._window_restore_hold.pop(room_id, None)

        # Fenster-Kaskade: Zieltemperatur absenken wenn ein anderes Zimmer lange gelüftet wird
        _cascade_info = self._window_cascade_active.get(room_id)
        if _cascade_info is not None and not window_open and room_mode not in (ROOM_MODE_OFF,):
            _casc_offset, _casc_src = _cascade_info
            _frost_temp = self._get_frost_protection_temp()
            _t0 = target_temp
            target_temp = max(_frost_temp, target_temp - _casc_offset)
            _note("cascade", _t0, target_temp)
            meta["window_cascade_active"] = True
            meta["window_cascade_offset"] = _casc_offset
            meta["window_cascade_source"] = _casc_src

        # v2.8 – tilted window in "reduce" mode: lower the target instead of switching off
        if self._window_tilt_reduce.get(room_id) and not window_open \
                and meta.get("source") not in ("frost_protection", "system_off", "room_off"):
            _t0 = target_temp
            target_temp = max(self._get_frost_protection_temp(),
                              target_temp - float(room.get(CONF_WINDOW_TILT_OFFSET, DEFAULT_WINDOW_TILT_OFFSET)))
            _note("tilt", _t0, target_temp)

        # v2.8 – solar-gain forecast and load shedding (both subtractive, never on
        # hand-set / fixed targets)
        _skip_sub = _manual_target or meta.get("source") in (
            "frost_protection", "system_off", "room_off", "boost", "temp_threshold_override",
            "system_away", "system_vacation")
        if not _skip_sub and self._solar_gain_now(room):
            _t0 = target_temp
            target_temp = max(self._get_frost_protection_temp(),
                              target_temp - float(cfg.get(CONF_SOLAR_GAIN_OFFSET, DEFAULT_SOLAR_GAIN_OFFSET)))
            _note("solar_forecast", _t0, target_temp)
        if not _skip_sub and (self._load_shed_active or self._grid_dimmed):
            # load shedding and §14a dimming: the larger of the two, never both added up
            _shed = float(cfg.get(CONF_LOAD_SHED_OFFSET, DEFAULT_LOAD_SHED_OFFSET)) if self._load_shed_active else 0.0
            _dim = float(cfg.get(CONF_GRID_DIMMING_OFFSET, DEFAULT_GRID_DIMMING_OFFSET) or 0) if self._grid_dimmed else 0.0
            _t0 = target_temp
            target_temp = max(self._get_frost_protection_temp(), target_temp - max(_shed, _dim))
            _note("grid_dimming" if _dim > _shed else "load_shed", _t0, target_temp)
        self._update_occupancy(room, room_id, room_presence_active)

        rad_flow, rad_ret = self._room_radiator_temps(room)
        _science = self._update_room_science(room, room_id, current_temp, room_humidity, outdoor_temp,
                                             trv_data, window_open)
        # v2.8 – setback limiter (opt-in): eco/sleep no deeper than the room can usefully cool
        _adv = _science.get("setback_advice")
        # v3.0.0 – a floor-heating room always: a deep setback only lengthens the screed's reheat
        _is_floor = floor_state["type"] == "floor"
        _depth = None
        if _is_floor:
            _depth = min(_adv["recommended_k"], floor_mod.FLOOR_SETBACK_K) if _adv else floor_mod.FLOOR_SETBACK_K
        elif _adv and cfg.get(CONF_SETBACK_LIMIT_ENABLED, DEFAULT_SETBACK_LIMIT_ENABLED):
            _depth = _adv["recommended_k"]
        if (_depth is not None and not _manual_target
                and comfort_eff is not None and (meta.get("source") in ("eco", "sleep", "ha_schedule_eco", "ha_schedule_sleep",
                                                                        "schedule_eco", "schedule_sleep")
                                                 or meta.get("schedule_mode") in ("eco", "sleep")
                                                 or meta.get("ha_schedule_mode") in ("eco", "sleep")
                                                 or meta.get("off_mode") in ("eco", "sleep"))):
            _floor = comfort_eff - _depth
            if target_temp < _floor:
                _t0 = target_temp
                target_temp = _floor
                _note("setback_limit", _t0, target_temp)
        meta.update(_science)

        # v2.8 – Nebenraum-Modus: dew-point guard + shower drying (dewpoint_guard.py)
        dewpoint_info, dewpoint_action = self._apply_dewpoint_guard(
            room, room_id, room_mode, meta, current_temp, room_humidity, outdoor_temp,
            window_open or self._window_level.get(room_id) in ("open", "tilted"))
        if dewpoint_action in ("heat", "drying") and not _manual_target and meta.get("source") not in (
                "frost_protection", "system_off", "room_off", "boost"):
            _t0 = target_temp
            if dewpoint_action == "heat":
                target_temp = dewpoint_guard_target(target_temp, dewpoint_info)
            else:
                target_temp = max(target_temp, min(target_temp + DRYING_RAISE_K,
                                                   max(target_temp, comfort_eff or target_temp)))
            target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)), target_temp)
            _note("dewpoint" if dewpoint_action == "heat" else "drying", _t0, target_temp)
        meta["dewpoint_guard"] = dict(dewpoint_info or {}, action=dewpoint_action) if (
            dewpoint_info or dewpoint_action != "ok") else None
        meta["window_state"] = self._window_level.get(room_id, "closed")

        meta["target_base"] = round(_target_base, 1)
        meta["target_adjustments"] = _adjustments

        # Manual TRV override detection: if TRV was adjusted by hand, switch room to manual
        # Skip during preheat: the preheat window sends the upcoming period's comfort setpoint
        # BEFORE the schedule officially starts.  The TRV's own internal schedule (if any),
        # small outdoor-temp-driven recalculations, or the confirmation-timeout baseline-reset
        # can all produce a ≥1.0 °C discrepancy during preheat that looks like a manual
        # override but isn't.  The room will auto-reset to AUTO at the schedule transition anyway.
        # Also skip while a boost is active: the native TRV "boost" preset changes the
        # TRV's reported setpoint without IHC having sent a temperature, which used to
        # be misread as a manual adjustment.
        if room_mode not in (ROOM_MODE_OFF,) and not window_open:
            if meta.get("source") != "preheat" and self.get_boost_remaining_minutes(room_id) <= 0:
                _manual_before = (room_mode, self.get_room_manual_temp(room_id))
                self._detect_manual_trv_override(room, room_id, room_mode)
                # v2.7.1 – a hand change detected in THIS cycle must already be what this
                # cycle sends. The target above was computed before the detection, so the
                # old (schedule) value used to be sent right back to the thermostat and
                # overwrote the change a few seconds after it was made.
                _manual_now = self.get_room_manual_temp(room_id)
                if (self.get_room_mode(room_id) == ROOM_MODE_MANUAL and _manual_now is not None
                        and (room_mode, _manual_before[1]) != (ROOM_MODE_MANUAL, _manual_now)):
                    room_mode = ROOM_MODE_MANUAL
                    target_temp = min(float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)),
                                      max(float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)), float(_manual_now)))
                    meta["source"] = "manual"
                    meta["schedule_active"] = False
                    meta["target_base"] = round(target_temp, 1)
                    meta["target_adjustments"] = []

        # Update controller state for this room.
        # demand_temp is used here: in TRV mode it is the TRV sensor temperature
        # (faster, physically at the radiator). current_temp (room sensor) is kept
        # for display and comfort-related logic throughout the rest of the loop.
        # System-wide overrides (Abwesend/Urlaub/Gäste/Heizen) outrank an individual
        # room's OFF setting (see _calculate_target_temp docstring). Without this, a
        # room a user turned off individually would show 0 % demand forever even
        # though target_temp above already reflects the active override.
        system_override_active = meta.get("source") in (
            "system_away", "system_vacation", "guest_mode", "system_heat",
        )
        controller_state = self._controller.update_room(
            room_id=room_id,
            current_temp=demand_temp,
            target_temp=target_temp,
            deadband=deadband,
            window_open=window_open,
            room_mode=ROOM_MODE_AUTO if (room_mode == ROOM_MODE_OFF and system_override_active) else room_mode,
            manual_temp=self.get_room_manual_temp(room_id),
        )

        # Warmup tracking: update predictive pre-heat data (Roadmap 1.1)
        demand = controller_state["demand"]

        # Correct demand using TRV valve position (graceful fallback: if the TRV
        # does not report valve position, returns demand unchanged).
        demand = self._apply_trv_valve_demand(demand, trv_data)

        # Safety gate: if room sensor is within deadband (current >= target - deadband),
        # the room is comfortable enough → force demand to 0 regardless of TRV valve
        # position. This matches the new demand formula which returns 0 within the
        # deadband zone, preventing TRV valve-position blending from inflating demand.
        if current_temp is not None and current_temp >= (target_temp - deadband):
            demand = 0.0
        # Sync the post-gate demand back to the controller so that get_total_demand()
        # and get_rooms_demanding() use the correct (gated) value, not the stale
        # pre-gate TRV-blended value. Without this, total demand would appear inflated
        # (e.g. "41.7% total demand, 3 rooms demanding" despite all rooms showing 0%).
        self._controller.override_demand(room_id, demand)

        # Optimum Stop: if thermal mass will coast room to next setpoint, skip heating now
        optimum_stop_info: dict = {"active": False}
        if (
            cfg.get(CONF_OPTIMUM_START_ENABLED, DEFAULT_OPTIMUM_START_ENABLED)
            and demand > 0
            and not window_open
            and room_mode not in (ROOM_MODE_OFF, ROOM_MODE_MANUAL, ROOM_MODE_COMFORT)
        ):
            optimum_stop_info = self.get_optimum_stop_info(
                room_id, current_temp, outdoor_temp, room, target_temp, deadband
            )
            if optimum_stop_info.get("active"):
                demand = 0.0
                self._controller.override_demand(room_id, 0.0)
                meta["optimum_stop"] = True

        self._update_warmup_tracking(
            room_id,
            was_cold=demand > 0,
            is_now_warm=demand == 0 and current_temp is not None,
            outdoor_temp=outdoor_temp,
        )
        self._update_cooling_tracking(
            room_id,
            demand=demand,
            current_temp=current_temp,
            outdoor_temp=outdoor_temp,
            window_open=window_open,
        )
        # demand/target_temp here are computed independent of summer mode, an inactive
        # Heizperiode, or startup grace - those are only enforced later, when
        # _update_phase_apply_trv_setpoints decides the actual TRV command. Tracking the
        # stall clock off the raw demand value would false-trigger as soon as one of those
        # ends and real heating finally starts. Boost/threshold-override bypass all three in
        # the real TRV logic too, but are deliberately not special-cased back in here - a
        # missed stall-check during a summer boost is a far smaller cost than a spurious
        # notification during ordinary summer/off-season operation.
        room_ignores_heating_period = bool(room.get(CONF_ROOM_IGNORE_HEATING_PERIOD, DEFAULT_ROOM_IGNORE_HEATING_PERIOD))
        heating_suppressed = (
            ctx.get("startup_grace_active")
            or ctx.get("summer_mode")
            or (not ctx.get("heating_period_active", True) and not room_ignores_heating_period)
        )
        self._update_warmup_stall_tracking(
            room_id,
            demand=0.0 if heating_suppressed else demand,
            current_temp=current_temp,
            window_open=window_open,
        )
        warmup_stall = self.get_warmup_stall_info(
            room_id, current_temp, outdoor_temp,
            min_minutes=floor_mod.STALL_MIN_MINUTES if floor_state["type"] == "floor" else 0)

        # TRV offset calibration assistant: sample room-vs-TRV difference while idle
        self._update_trv_offset_calibration(room_id, calibrated_temp, trv_raw_temp, demand, window_open)

        # Stuck-valve detection: are any TRV valves stuck (calcified / jammed)?
        stuck_valves = self._detect_stuck_valves(room, room_id, demand)

        # Collect mold data – use TRV humidity as fallback if no room humidity sensor
        mold_data = self._check_mold_risk(room, current_temp, trv_humidity=trv_data.get("trv_humidity"))

        # Quantise displayed target to 0.5 °C steps to stay consistent with the
        # actual setpoint sent to TRVs (avoids "21.1°C SOLL, but TRV gets 21.0°C")
        display_target = round(target_temp / TRV_SETPOINT_STEP) * TRV_SETPOINT_STEP
        # v2.7.3 – no flip-flop at the rounding boundary: a target hovering around x.25/x.75
        # (outdoor temperature, felt temperature drift a little every minute) used to round
        # to 18.5, then 19, then 18.5 ... - one radio command and one valve movement each.
        # Keep the previous step until the unrounded target is clearly closer to another one.
        _prev_disp = self._display_target_prev.get(room_id)
        if (_prev_disp is not None and display_target != _prev_disp
                and abs(target_temp - _prev_disp) < TRV_SETPOINT_STEP * DISPLAY_TARGET_HOLD_FACTOR):
            display_target = _prev_disp
        self._display_target_prev[room_id] = display_target

        # target_history logged with the FINAL display_target (includes all boosts/adjustments)
        self._update_target_history(room_id, display_target)

        return {
            "ventilation": None,  # filled below after outdoor_humidity is known
            "name": room.get(CONF_ROOM_NAME, room_id),
            "current_temp": current_temp,
            "target_temp": display_target,
            "demand": demand,
            "window_open": window_open,
            "window_auto_detected": window_auto_detected,
            "room_mode": room_mode,
            # v2.6 comfort / TRV capabilities
            "wakeup_active": wakeup_active,
            "person_offset": person_offset,
            "persons_home_with_preference": persons_home,
            "feel_temp_offset": feel_temp,
            "feel_temp_until": (self._feel_temp.get(room_id) or [None, None])[1] if feel_temp else None,
            "feel_learned_offset": feel_learned,
            "feel_learned_profile": comfort_learning.learned_profile(self._feel_presses.get(room_id, [])),
            "room_sensor_temp": calibrated_temp,
            # v2.7 – Sicherheitsmodus: room thermometer configured but failed/frozen
            "sensor_failed": calibrated_temp is None and bool(
                room.get(CONF_TEMP_SENSOR) or room.get(CONF_TEMP_SENSORS)),
            "external_sensor_sync": bool(room.get(CONF_TRV_EXTERNAL_SENSOR_SYNC, DEFAULT_TRV_EXTERNAL_SENSOR_SYNC)),
            "trv_capabilities": self._room_trv_capabilities(room),
            "ignore_heating_period": bool(room.get(CONF_ROOM_IGNORE_HEATING_PERIOD, DEFAULT_ROOM_IGNORE_HEATING_PERIOD)),
            # Backlog 2026-11-02 – Kindersicherung: enforced in _update_phase_apply_trv_setpoints
            "child_lock": self.is_room_child_locked(room_id),
            "manual_temp": self.get_room_manual_temp(room_id),
            "boost_remaining": self.get_boost_remaining_minutes(room_id),
            "temp_history":   self.get_temp_history(room_id),    # Roadmap 1.1
            "target_history": self.get_target_history(room_id), # v1.6.2 – target temp trend
            "avg_warmup_minutes": self.get_avg_warmup_minutes(room_id),
            # v1.7 – Optimum Start: learned warmup + thermal mass
            "learned_preheat_minutes": (
                self.get_learned_preheat_minutes(room_id, outdoor_temp)
                if cfg.get(CONF_OPTIMUM_START_ENABLED, DEFAULT_OPTIMUM_START_ENABLED) and outdoor_temp is not None
                else None
            ),
            "avg_cooling_rate": self.get_avg_cooling_rate(room_id),
            "warmup_curve": self.get_warmup_curve_data(room_id),
            "optimum_stop_active": optimum_stop_info.get("active", False),
            "optimum_stop_minutes": optimum_stop_info.get("minutes_until_change"),
            "optimum_stop_predicted": optimum_stop_info.get("predicted_temp"),
            "next_period": self.get_next_schedule_period(room_id),  # Roadmap 1.1
            "anomaly": self._detect_sensor_anomaly(room_id),    # Roadmap 1.1
            "room_presence_active": room_presence_active,       # Roadmap 1.2
            "pir_presence": self._check_room_pir_presence(room),  # PIR sensor presence state
            "mold": mold_data,                                  # Roadmap 2.0
            "humidity": round(room_humidity, 1) if room_humidity is not None else None,  # room humidity_sensor, independent of mold protection toggle
            "felt_temperature": felt_temperature,              # Gefühlte Temperatur
            # TRV sensor data (optional – all None when not available)
            "trv_raw_temp": trv_raw_temp,
            "trv_humidity": trv_data.get("trv_humidity"),
            "trv_avg_valve": trv_data.get("trv_avg_valve"),
            "trv_any_heating": trv_data.get("trv_any_heating", False),
            "trv_min_battery": trv_data.get("trv_min_battery"),
            "trv_low_battery": trv_data.get("trv_low_battery", False),
            "trv_stuck_valves": stuck_valves,
            # v3.0.0 – Vor-/Rücklauffühler am Heizkörper (measured, None without sensors)
            "radiator_flow_temp": rad_flow,
            "radiator_return_temp": rad_ret,
            "radiator_spread": round(rad_flow - rad_ret, 1) if rad_flow is not None else None,
            # v3.0.0 – Fußbodenheizung (Beta): duty/open/protection are set in Phase D
            "heating_type": floor_state["type"],
            "floor_on": floor_state["on"],
            "floor_only": floor_state["only"],
            "floor_temp": floor_state["temp"],
            "floor_temp_entity": floor_state["temp_entity"],
            "floor_duty": None,
            "floor_open": None,
            "floor_protect_active": False,
            "trv_suggested_offset": self.get_suggested_trv_offset(room_id),
            # Heating-automation backlog: "calling for heat but room isn't warming up"
            # watchdog - complements trv_stuck_valves (mechanical) with a thermal check
            "warmup_stall_active": warmup_stall.get("stalled", False),
            "warmup_stall_minutes_elapsed": warmup_stall.get("minutes_elapsed"),
            "warmup_stall_expected_minutes": warmup_stall.get("expected_minutes"),
            # Outdoor-regulated effective preset temps (for display in frontend)
            "comfort_temp_eff": comfort_eff,
            "eco_temp_eff": eco_eff,
            "sleep_temp_eff": sleep_eff,
            "away_temp_eff": away_eff,
            # Ensure night_setback is always present (meta may omit it for mode overrides)
            "night_setback": 0.0,
            # Fenster-Kaskade: Status ob dieser Raum gerade durch ein anderes Zimmer abgesenkt wird
            # Konsistent mit der Anwendungslogik oben: nur aktiv wenn kein eigenes Fenster offen und kein OFF-Modus
            "window_cascade_active": _cascade_info is not None and not window_open and room_mode not in (ROOM_MODE_OFF,),
            "window_cascade_offset": _cascade_info[0] if (_cascade_info and not window_open and room_mode not in (ROOM_MODE_OFF,)) else None,
            "window_cascade_source": _cascade_info[1] if (_cascade_info and not window_open and room_mode not in (ROOM_MODE_OFF,)) else None,
            # window_opened_at: Minuten seit dem Fenster geöffnet wurde (für Kaskaden-Countdown)
            "window_open_minutes": (
                round((_now_cascade - self._window_opened_at[room_id]).total_seconds() / 60.0, 1)
                if self._window_opened_at.get(room_id) is not None else None
            ),
            # HA schedule time blocks, pre-fetched async in _async_update_data before
            # the per-room loop (see _async_fetch_ha_schedule_blocks_by_room)
            "ha_schedule_blocks": ctx.get("ha_schedule_blocks_by_room", {}).get(room_id, {}),
            "schedule_suggestion": occupancy_mod.suggest(
                (self._occupancy.get(room_id) or {}).get("grid"), (self._occupancy.get(room_id) or {}).get("counts")),
            # v2.7.1 – why the room is in manual mode (None outside manual)
            "manual_trigger": self._manual_trigger.get(room_id) if self.get_room_mode(room_id) == ROOM_MODE_MANUAL else None,
            **meta,
        }

    def _update_phase_aggregate_and_runtime(self, room_data: Dict[str, dict], ctx: Dict[str, Any]) -> None:
        """Phase 5: aggregate per-room demand into system-wide state (total
        demand, heating-active, peak shaving), then update runtime/energy
        tracking and the per-room demand heatmap. Mutates room_data in place
        and adds its results to ctx.
        """
        summer_mode = ctx["summer_mode"]
        startup_grace_active = ctx["startup_grace_active"]

        cfg = self.get_config()
        # Sommerautomatik / Heizperiode: block heating if outdoor temp exceeds threshold or period
        # inactive (already computed once in phase 2 - _update_phase_outdoor_and_adjustments)
        heating_period_active = ctx["heating_period_active"]
        self._check_heating_period_notifications(room_data, summer_mode, heating_period_active)
        self._check_warmup_stall_notifications(room_data)
        self._check_window_reminders(room_data, ctx.get("outdoor_temp"))
        self._push_tick()
        try:
            self._check_repairs()
        except Exception:
            self._log_problem_once("repairs", "IHC: repair check failed")
        total_demand = self._controller.get_total_demand()
        rooms_demanding = self._controller.get_rooms_demanding()

        # There is no central boiler switch in TRV mode: "heating active" means
        # any room is currently heating, using the same signal hierarchy as
        # climate.hvac_action (valve position > TRV hvac_action > demand > 0).
        # A room boosted or safety-floor-overridden while Sommerautomatik/Heizperiode
        # would otherwise block heating still counts - both explicitly override that
        # gate below (see _update_phase_apply_trv_setpoints).
        any_boost_active = any(
            self.get_boost_remaining_minutes(rid) > 0 for rid in room_data.keys()
        )
        any_threshold_override_active = any(
            rd.get("source") == "temp_threshold_override" for rd in room_data.values()
        )
        # CONF_ROOM_IGNORE_HEATING_PERIOD rooms only bypass an inactive Heizperiode, not
        # Sommerautomatik - so this only counts when summer_mode isn't the active gate.
        any_ignore_period_heating = not summer_mode and any(
            rd.get("ignore_heating_period") and self._trv_room_is_heating(rd)
            for rd in room_data.values()
        )
        if startup_grace_active:
            any_room_heating = False
        elif summer_mode or not heating_period_active:
            any_room_heating = any_boost_active or any_threshold_override_active or any_ignore_period_heating
        else:
            any_room_heating = any(self._trv_room_is_heating(rd) for rd in room_data.values())

        self._update_boiler_relay(any_room_heating)
        try:
            self._update_flow_control(room_data, ctx.get("outdoor_temp"), any_room_heating, startup_grace_active)
        except Exception:
            self._log_problem_once("flow_control", "IHC: flow temperature control failed")

        # v1.8 – Peak Shaving: stagger room demand during the first N minutes after
        # heating starts (trigger: any room just went from idle to demanding heat).
        # peak_shaving_held_room_ids feeds _update_phase_apply_trv_setpoints, which
        # actually holds those rooms' TRVs back - capping "demand" here only changes
        # what the UI/heatmap report, it has no effect on the TRV command by itself.
        peak_shaving_active = False
        peak_shaving_held_room_ids: set = set()
        peak_shaving_enabled = bool(cfg.get(CONF_PEAK_SHAVING_ENABLED, DEFAULT_PEAK_SHAVING_ENABLED))
        if peak_shaving_enabled:
            if any_room_heating and not self._was_heating:
                self._heating_start_time = dt_util.utcnow()
            elif not any_room_heating:
                self._heating_start_time = None
            delay = int(cfg.get(CONF_PEAK_SHAVING_DELAY_MINUTES, DEFAULT_PEAK_SHAVING_DELAY_MINUTES))
            if (self._heating_start_time is not None and
                    (dt_util.utcnow() - self._heating_start_time).total_seconds() / 60 < delay):
                peak_shaving_active = True
                # Cap demand of lower-priority rooms (bottom 50%) at 30% during shaving window
                all_demanding = [
                    (rid, room_data[rid].get("demand", 0))
                    for rid in room_data
                    if room_data[rid].get("demand", 0) > 0
                ]
                all_demanding.sort(key=lambda x: -x[1])  # Sort by demand desc (highest first)
                cutoff = max(1, len(all_demanding) // 2)
                for i, (rid, _) in enumerate(all_demanding):
                    if i >= cutoff:
                        room_data[rid]["demand"] = min(room_data[rid]["demand"], 30.0)
                        peak_shaving_held_room_ids.add(rid)
        self._was_heating = any_room_heating

        # Track energy / runtime
        self._update_runtime_tracking(room_data)
        self._update_room_heat_energy(room_data, ctx.get("outdoor_temp"))

        # Add per-room runtime to room_data
        for room_id in room_data:
            room_data[room_id]["runtime_today_minutes"] = self.get_room_runtime_today_minutes(room_id)

        # v1.6 – Anforderungs-Heatmap: update EMA for current weekday + hour
        _now = dt_util.now()
        _weekday = _now.weekday()   # 0 = Monday … 6 = Sunday
        _hour = _now.hour
        for room_id, rdata in room_data.items():
            if room_id not in self._demand_heatmap:
                self._demand_heatmap[room_id] = [[0.0] * 24 for _ in range(7)]
            demand_now = float(rdata.get("demand", 0) or 0)
            old = self._demand_heatmap[room_id][_weekday][_hour]
            self._demand_heatmap[room_id][_weekday][_hour] = round(0.9 * old + 0.1 * demand_now, 1)
            rdata["demand_heatmap"] = [list(day) for day in self._demand_heatmap[room_id]]

        # Wärmebrücken-Erkennung: compare each room's learned cooling rate
        # against the rest of the home's (informational only, see room_logic.py)
        room_ids = list(room_data.keys())
        for room_id, rdata in room_data.items():
            rdata["thermal_bridge"] = self.get_thermal_bridge_status(room_id, room_ids)

        # Backlog 2026-11-02 – Decision-Sensor pro Zimmer: translate each room's raw
        # "source" into a human reason, explain why it isn't heating despite being below
        # target (if applicable), and fire EVENT_DECISION_CHANGED when the decision changes.
        global_suppressed_reason = None
        if startup_grace_active:
            global_suppressed_reason = "Start-Gnadenfrist aktiv (Sensoren initialisieren)"
        elif summer_mode:
            global_suppressed_reason = "Sommerautomatik aktiv"
        elif not heating_period_active:
            global_suppressed_reason = "Heizperiode inaktiv"
        for room_id, rdata in room_data.items():
            reason = "\U0001f512 Kindersicherung aktiv" if rdata.get("child_lock") else get_decision_reason(rdata.get("source"))
            rdata["reason"] = reason
            rdata["no_heat_reason"] = None if rdata.get("child_lock") else get_no_heat_reason(rdata, global_suppressed_reason)
            decision_key = (rdata.get("source"), rdata.get("target_temp"))
            last_decision = self._room_last_decision.get(room_id)
            if last_decision is not None and last_decision != decision_key:
                self.hass.bus.async_fire(EVENT_DECISION_CHANGED, {
                    "room_id": room_id,
                    "room_name": rdata.get("name", room_id),
                    "old_rule": last_decision[0],
                    "rule": decision_key[0],
                    "old_target": last_decision[1],
                    "target": decision_key[1],
                    "reason": reason,
                })
            self._room_last_decision[room_id] = decision_key

        ctx.update({
            "heating_period_active": heating_period_active,
            "total_demand": total_demand,
            "rooms_demanding": rooms_demanding,
            "any_room_heating": any_room_heating,
            "peak_shaving_active": peak_shaving_active,
            "peak_shaving_held_room_ids": peak_shaving_held_room_ids,
        })

    def _savings_price(self) -> Optional[float]:
        price = self._get_current_energy_price()
        if price is None:
            try:
                price = float(self.get_config().get(CONF_STATIC_ENERGY_PRICE) or 0) or None
            except (TypeError, ValueError):
                price = None
        return price

    def _update_savings(self, room_data: Dict[str, dict], outdoor_temp: Optional[float],
                        heating_season: bool) -> None:
        """v2.7 – accumulate what IHC saved this month (savings.py) and send the monthly
        report when the month changes."""
        now_ts = time.time()
        self._check_weekly_report()
        hours = 0.0 if self._savings_last_ts is None else min(0.1, max(0.0, (now_ts - self._savings_last_ts) / 3600))
        self._savings_last_ts = now_ts
        month = dt_util.now().strftime("%Y-%m")
        if self._savings_month.get("month") not in (None, month):
            self._finish_savings_month()
        if self._savings_month.get("month") != month:
            self._savings_month = {"month": month, "heat": {}, "consumption": 0.0}
        if not heating_season or hours <= 0:
            return
        for room in self.get_rooms():
            rid = room.get(CONF_ROOM_ID, "")
            rd = room_data.get(rid)
            if not rd or rd.get("child_lock"):
                continue
            kw = savings_mod.savings_kw(
                float(room.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW) or 0), rd.get("comfort_temp_eff"),
                rd.get("target_temp"), outdoor_temp, rd.get("source", ""), bool(rd.get("window_open")),
                bool(rd.get("afterheat_coasting")), rd.get("afterheat_overshoot"),
                float(rd.get("saving_offset") or 0.0),
            )
            if kw:
                self._savings_month["heat"] = savings_mod.add(self._savings_month.get("heat", {}), kw, hours)
                self._week["heat"] = savings_mod.add(self._week.get("heat", {}), kw, hours)

    def _add_month_consumption(self, kwh: float) -> None:
        """Called from the energy day roll-over with yesterday's final energy."""
        if not self._savings_month:
            self._savings_month = {"month": dt_util.now().strftime("%Y-%m"), "heat": {}, "consumption": 0.0}
        self._savings_month["consumption"] = round(self._savings_month.get("consumption", 0.0) + kwh, 3)
        self._week["consumption"] = round(self._week.get("consumption", 0.0) + kwh, 3)

    def _savings_final(self, heat: dict) -> dict:
        p = self._heating_params()
        eff = p["efficiency"] or 1.0
        return {c: round(v / eff * self._energy_calibration_factor, 2) for c, v in (heat or {}).items()}

    def _finish_savings_month(self) -> None:
        """Month is over: keep it as "previous month" and send the report."""
        done = dict(self._savings_month)
        prev = self._savings_prev
        self._savings_prev = done
        self._schedule_save()
        if not self.get_config().get(CONF_MONTHLY_REPORT_ENABLED, DEFAULT_MONTHLY_REPORT_ENABLED):
            return
        notes = []
        rd_all = (self.data or {}).get("rooms", {}) if isinstance(self.data, dict) else {}
        for rid, rd in rd_all.items():
            name = (self.get_room_config(rid) or {}).get(CONF_ROOM_NAME, rid)
            if rd.get("hydraulic_hint") == "too_little":
                notes.append(self._t(f"{name} bekommt zu wenig Heizwasser (Voreinstellung am Ventil höher)",
                                     f"{name} gets too little hot water (raise the valve preset)"))
            elif rd.get("hydraulic_hint") == "too_much":
                notes.append(self._t(f"{name} bekommt mehr Heizwasser als nötig (Voreinstellung kleiner)",
                                     f"{name} gets more hot water than needed (lower the valve preset)"))
            if rd.get("sensor_failed"):
                notes.append(self._t(f"Raumthermometer in {name} meldet nichts", f"Room thermometer in {name} is silent"))
        fr = self._flow_recommendation
        if fr:
            notes.append(self._t(
                f"Vorlauftemperatur etwa {fr['kelvin']} K {'senken' if fr['direction'] == 'down' else 'anheben'}",
                f"{'Lower' if fr['direction'] == 'down' else 'Raise'} the flow temperature by about {fr['kelvin']} K"))
        p = self._heating_params()
        en = not str(self.hass.config.language or "de").lower().startswith("de")
        text = savings_mod.month_report(
            done.get("month", ""), done.get("consumption"), done.get("heat", {}), p["efficiency"],
            self._energy_calibration_factor, self._savings_price(), (prev or {}).get("consumption"), notes, en=en)
        self._notify("monthly_report",
                     self._t(f"IHC Monatsbericht {done.get('month', '')}", f"IHC monthly report {done.get('month', '')}"),
                     text)
        self.hass.bus.async_fire(EVENT_MONTHLY_REPORT, {
            "month": done.get("month"), "consumption_kwh": done.get("consumption"),
            "saved_kwh": self._savings_final(done.get("heat", {})), "notes": notes,
        })

    def _savings_summary(self) -> dict:
        cur = self._savings_final(self._savings_month.get("heat", {}))
        prev = self._savings_final(self._savings_prev.get("heat", {}))
        price = self._savings_price()
        total = round(sum(cur.values()), 1)
        today = 0.0
        for room in self.get_rooms():
            rid = room.get(CONF_ROOM_ID, "")
            if rid:
                today += self._calculate_room_energy_today(room, rid)
        return {
            "month": self._savings_month.get("month"), "by_category": cur, "total_kwh": total,
            "total_eur": round(total * price, 2) if price else None,
            "consumption_kwh": round((self._savings_month.get("consumption") or 0.0) + today, 1),
            "prev_month": self._savings_prev.get("month"), "prev_total_kwh": round(sum(prev.values()), 1),
            "prev_consumption_kwh": self._savings_prev.get("consumption"),
        }

    def _apply_dewpoint_guard(self, room: dict, room_id: str, room_mode: str, meta: dict,
                              temp: Optional[float], rh: Optional[float],
                              outdoor: Optional[float], airing: bool) -> tuple:
        """v2.8 – Nebenraum-Modus. Returns (info, action): action is ok | ventilate |
        heat | sleep_wait | drying. Sends/clears the "please air the room" notification."""
        enabled = room.get(CONF_DEWPOINT_GUARD_ENABLED, DEFAULT_DEWPOINT_GUARD_ENABLED)
        shower = room.get(CONF_SHOWER_DETECTION_ENABLED, DEFAULT_SHOWER_DETECTION_ENABLED)
        if not enabled and not shower:
            self._dewpoint_state.pop(room_id, None)
            return None, "ok"
        now = time.time()
        name = room.get(CONF_ROOM_NAME, room_id)
        action, info = "ok", None
        if enabled:
            info = dewpoint_evaluate(temp, rh, outdoor, room.get(CONF_WINDOW_GLAZING, DEFAULT_WINDOW_GLAZING))
            src = meta.get("source", "")
            sleeping = bool(room.get(CONF_DEWPOINT_GUARD_SKIP_SLEEP, DEFAULT_DEWPOINT_GUARD_SKIP_SLEEP)) and (
                room_mode == ROOM_MODE_SLEEP or src in ("sleep", "ha_schedule_sleep")
                or meta.get("schedule_mode") == "sleep" or meta.get("ha_schedule_mode") == "sleep"
                or meta.get("off_mode") == "sleep")
            nobody = src in ("system_away", "system_vacation", "room_presence_away", "pir_absence")
            state, action = dewpoint_step(
                self._dewpoint_state.get(room_id), info, now, can_ventilate=not nobody,
                accumulated=self._mould_index.get(room_id, 0.0) >= 0.3,
                sleeping=sleeping, window_open=airing,
                ventilate_first=bool(room.get(CONF_DEWPOINT_GUARD_VENTILATE_FIRST,
                                              DEFAULT_DEWPOINT_GUARD_VENTILATE_FIRST)))
            self._dewpoint_state[room_id] = state
        if shower and rh is not None:
            buf = self._humidity_samples.setdefault(room_id, deque(maxlen=40))
            buf.append((now, float(rh)))
            while buf and now - buf[0][0] > SHOWER_WINDOW_MIN * 60 * 2:
                buf.popleft()
            if detect_shower(list(buf), now) and now >= self._drying_until.get(room_id, 0):
                # air first, then dry: the drying heat starts after a short airing window
                self._drying_until[room_id] = now + (15 + DRYING_MINUTES) * 60
                buf.clear()
                _LOGGER.info("IHC: %s – Duschen erkannt (Luftfeuchte steigt schnell)", name)
            until = self._drying_until.get(room_id, 0)
            if now < until and action == "ok":
                action = "ventilate" if until - now > DRYING_MINUTES * 60 else "drying"
                if airing:
                    action = "ok"
        if action == "ventilate" and room_id not in self._ventilate_notified:
            self._ventilate_notified.add(room_id)
            humid = self._week.setdefault("humid", {})
            humid[name] = humid.get(name, 0) + 1
            hum = f"{rh:.0f} %" if rh is not None else "?"
            self._notify(
                f"ventilate_{room_id}",
                self._t(f"IHC: {name} lüften", f"IHC: air {name}"),
                self._t(
                    f"In **{name}** ist die Luft feucht ({hum}). 5–10 Minuten Stoßlüften – sonst "
                    "wird es an Fenster und Ecken nass. Danach heizt IHC wenn nötig kurz nach.",
                    f"The air in **{name}** is humid ({hum}). Air the room for 5–10 minutes, "
                    "otherwise windows and corners get wet. IHC heats a little afterwards if needed."))
        elif action != "ventilate" and room_id in self._ventilate_notified:
            self._ventilate_notified.discard(room_id)
            self._dismiss(f"ventilate_{room_id}")
        return info, action

    # ── v2.8 helpers ──────────────────────────────────────────────────────
    def _update_load_shedding(self, cfg: dict) -> None:
        entity = cfg.get(CONF_LOAD_SHED_POWER_ENTITY) or ""
        limit = float(cfg.get(CONF_LOAD_SHED_LIMIT_W, DEFAULT_LOAD_SHED_LIMIT_W) or 0)
        power = None
        if entity and limit > 0:
            st = self.hass.states.get(entity)
            try:
                power = float(st.state) if st is not None else None
                if power is not None and (st.attributes.get("unit_of_measurement") or "").lower() == "kw":
                    power *= 1000
            except (TypeError, ValueError):
                power = None
        was = self._load_shed_active
        self._load_shed_active, self._load_shed_below_since = load_shed_mod.step(
            self._load_shed_active, self._load_shed_below_since, power, limit, time.monotonic())
        if self._load_shed_active != was:
            _LOGGER.info("IHC: Lastabwurf %s (Leistung %s W, Grenze %.0f W)",
                         "aktiv" if self._load_shed_active else "beendet", power, limit)
        # v3.0.0 – §14a EnWG: the grid operator dims the heat pump / heating rod
        dim_entity = cfg.get(CONF_GRID_DIMMING_ENTITY) or ""
        dim_state = self.hass.states.get(dim_entity) if dim_entity else None
        was_dimmed = self._grid_dimmed
        self._grid_dimmed = price_planner_mod.is_dimmed(dim_state.state if dim_state is not None else None)
        if self._grid_dimmed != was_dimmed:
            _LOGGER.info("IHC: §14a-Dimmung %s (%s)", "aktiv" if self._grid_dimmed else "beendet", dim_entity)

    def _solar_gain_now(self, room: dict) -> bool:
        cfg = self.get_config()
        if not cfg.get(CONF_SOLAR_GAIN_FORECAST_ENABLED, DEFAULT_SOLAR_GAIN_FORECAST_ENABLED):
            return False
        orientation = room.get(CONF_WINDOW_ORIENTATION, "")
        if not orientation:
            return False
        forecast = self._get_weather_forecast() or {}
        days = forecast.get("forecast") or []
        today = days[0].get("condition") if days else forecast.get("condition")
        if not solar_forecast_mod.sunny_day(today, bool(cfg.get(CONF_SOLAR_GAIN_INCLUDE_PARTLY,
                                                                 DEFAULT_SOLAR_GAIN_INCLUDE_PARTLY))):
            return False
        sun = self.hass.states.get(cfg.get(CONF_SUN_ENTITY, "sun.sun") or "sun.sun")
        if sun is None:
            return False
        return solar_forecast_mod.gain_expected(orientation, sun.attributes.get("azimuth"),
                                                sun.attributes.get("elevation"))

    def _update_occupancy(self, room: dict, room_id: str, room_presence_active: bool) -> None:
        """Fold per-hour room occupancy into the learning grid (rooms with a motion sensor
        or room presence entities only)."""
        pir = self._check_room_pir_presence(room) if room.get(CONF_PRESENCE_SENSOR) else None
        if pir is None and not room.get(CONF_ROOM_PRESENCE_ENTITIES):
            return
        occupied = bool(pir) if pir is not None else bool(room_presence_active)
        now = dt_util.now()
        key = f"{now.date().isoformat()}T{now.hour:02d}"
        st = self._occupancy.setdefault(room_id, {})
        if st.get("hour_key") not in (None, key):
            hk = st["hour_key"]
            try:
                from datetime import datetime as _dt
                d = _dt.fromisoformat(hk[:10])
                total = max(1, st.get("tot", 0))
                st["grid"], st["counts"] = occupancy_mod.update(
                    st.get("grid"), st.get("counts"), d.weekday(), int(hk[11:13]), st.get("occ", 0) / total)
                self._schedule_save()
            except (ValueError, TypeError):
                pass
            st["occ"], st["tot"] = 0, 0
        st["hour_key"] = key
        st["tot"] = st.get("tot", 0) + 1
        st["occ"] = st.get("occ", 0) + (1 if occupied else 0)

    def _update_room_science(self, room: dict, room_id: str, temp: Optional[float], rh: Optional[float],
                             outdoor: Optional[float], trv_data: dict, window_open: bool) -> dict:
        """v2.8 – mould index (surface humidity over time), RC model, setback advice."""
        out: dict = {}
        now = time.time()
        # mould index at the coldest wall spot (DIN 4108-2 corner, fRsi 0.70)
        if temp is not None and rh is not None and outdoor is not None:
            rh_s = surface_rh(temp, rh, outdoor)
            t_s = outdoor + CORNER_FRSI * (temp - outdoor)
            last = self._mould_last_ts.get(room_id)
            hours = 0.0 if last is None else min(0.25, max(0.0, (now - last) / 3600))
            self._mould_last_ts[room_id] = now
            idx = mould_step(self._mould_index.get(room_id, 0.0), rh_s, 0.0 < t_s < 50.0, hours)
            self._mould_index[room_id] = idx
            out.update(surface_rh=rh_s, mould_index=round(idx, 2), mould_level=mould_level(idx))
        # RC model, one sample per SAMPLE_MINUTES
        if temp is not None and outdoor is not None:
            valve = trv_data.get("trv_avg_valve")
            # v3.0.0 – u is the radiator's heat output share, not the raw valve opening: output
            # vs. opening is strongly concave (30 % open ≈ 50 % heat), a linear u made rooms that
            # usually heat half-open look much stronger than they are (optimum start, heat check)
            u = (heat_output_mod.valve_output_share(valve) if valve is not None
                 else (1.0 if trv_data.get("trv_any_heating") else 0.0))
            s_proxy = self._solar_proxy(room)
            flow, ret = self._current_flow_return(outdoor)
            factor = heat_output_mod.output_factor(flow, ret, temp)
            # v3.0.0 – clamp-on sensors at the radiator: its real output instead of the
            # estimate (u = measured share of the fully open output at this flow)
            rf, rr = self._room_radiator_temps(room)
            hp = self._heating_params()
            measured = (radiator_sensors_mod.measured_output(rf, rr, temp, hp["design_flow"], hp["spread"])
                        if rf is not None else None)
            if measured is not None:
                u, factor = measured["u"], measured["factor"]
            # v3.0.0 – floor actuators switch on/off in cycles: their heat input over the
            # interval is the share of time they were open, not the state at the sample
            cum_on = trv_data.get("floor_cum_on")
            sample = (now, temp, outdoor, u, s_proxy, window_open, factor,
                      valve is not None or measured is not None, cum_on)
            prev = self._thermal_last.get(room_id)
            if prev is None or len(prev) < 9:
                self._thermal_last[room_id] = sample
            elif now - prev[0] >= thermal_model_mod.SAMPLE_MINUTES * 60:
                u_prev = prev[3]
                if cum_on is not None and prev[8] is not None:
                    share = max(0.0, min(1.0, (cum_on - prev[8]) / max(1.0, now - prev[0])))
                    u_prev = max(share, u_prev if valve is not None else 0.0)
                if not window_open and not prev[5]:
                    self._thermal_models[room_id] = thermal_model_mod.update(
                        self._thermal_models.get(room_id), prev[1], temp, prev[2], u_prev, prev[4],
                        (now - prev[0]) / 3600)
                    if cum_on is None:   # radiator check only: EN 442 does not fit a floor
                        self._heat_conditions[room_id] = heat_load_mod.update_conditions(
                            self._heat_conditions.get(room_id), prev[6], u_prev, prev[7]
                        ) or self._heat_conditions.get(room_id)
                self._thermal_last[room_id] = sample
            model = self._thermal_models.get(room_id)
            p = thermal_model_mod.params(model)
            if p:
                out["thermal_model"] = dict(p, forecast_3h=thermal_model_mod.predict(model, temp, outdoor, u, s_proxy, 3))
                comfort_target = (self.data or {}).get("rooms", {}).get(room_id, {}).get("comfort_temp_eff")
                if comfort_target is not None:
                    w = thermal_model_mod.warmup_minutes(model, temp, comfort_target, outdoor)
                    if w is not None:
                        self._model_warmup[room_id] = w
                        out["model_warmup_minutes"] = w
        # setback advice from the time constant (RC model, else learned cooling rate)
        tau = (out.get("thermal_model") or {}).get("tau_h")
        if tau is None:
            rate = self.get_avg_cooling_rate(room_id)
            tau = 1.0 / rate if rate else None
        rooms = (self.data or {}).get("rooms", {})
        comfort = rooms.get(room_id, {}).get("comfort_temp_eff")
        lows = [rooms.get(room_id, {}).get(k) for k in ("eco_temp_eff", "sleep_temp_eff")]
        lows = [v for v in lows if v is not None]
        if tau and comfort is not None and lows:
            adv = setback_mod.advise(tau, comfort, outdoor, 8.0, comfort - min(lows), self._heating_params()["system"])
            if adv:
                out["setback_advice"] = adv
        return out

    # ── v3.0.0 heat-load and radiator check (hints only, see heat_load.py) ─────────
    def _heat_check_room(self, room: dict) -> dict:
        room_id = room.get(CONF_ROOM_ID, "")
        model = self._thermal_models.get(room_id) or {}
        theta = model.get("theta") or [0, 0, 0]
        params = {"a": theta[0], "b": theta[1], "n": model.get("n", 0)}
        p = self._heating_params()
        # what the room should reach on the coldest day: Wohlfühltemperatur + weather correction
        comfort = (self._get_room_preset_temps(room, heat_output_mod.DESIGN_OUTDOOR)[0]
                   + float(room.get(CONF_ROOM_OFFSET, 0.0) or 0.0))
        rated = float(room.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW) or 0.0)
        explicit = rated > 0 and rated != DEFAULT_RADIATOR_KW
        return heat_load_mod.check_room(
            params, self._heat_conditions.get(room_id), comfort, p["design_flow"], p["spread"],
            rated_kw=rated if explicit else None, area_m2=float(room.get(CONF_ROOM_QM, 0.0) or 0.0),
            model_samples_needed=thermal_model_mod.MIN_SAMPLES)

    def _update_heat_check(self, room_data: Dict[str, dict]) -> None:
        checks = {}
        for room in self.get_rooms():
            rid = room.get(CONF_ROOM_ID, "")
            if rid not in room_data:
                continue
            if self._is_floor_room(room):
                # EN 442 radiator physics do not apply to a floor; not part of the check
                room_data[rid]["heat_check"] = {"status": "floor"}
                continue
            checks[rid] = self._heat_check_room(room)
            room_data[rid]["heat_check"] = checks[rid]
        self._heat_check_summary = heat_load_mod.summarize(checks, self._heating_params()["design_flow"])

    def build_ask_answer(self, question: Optional[str] = None, topic: Optional[str] = None,
                         room: Optional[str] = None, language: Optional[str] = None) -> dict:
        """v3.0.0 – „Frag deine Heizung“: answer an everyday question from IHC's own data
        (ask.py). `room` may be an id, a name or a climate entity; `topic` skips the
        keyword detection (panel buttons)."""
        data = self.data if isinstance(self.data, dict) else {}
        rooms_data = data.get("rooms", {}) or {}
        outdoor = data.get("outdoor_temp")
        snaps = []
        for r in self.get_rooms():
            rid = r.get(CONF_ROOM_ID, "")
            rd = dict(rooms_data.get(rid) or {})
            cur, tgt = rd.get("current_temp"), rd.get("target_temp")
            eta = None
            if cur is not None and tgt is not None and outdoor is not None and cur < tgt:
                try:
                    eta = thermal_model_mod.warmup_minutes(self._thermal_models.get(rid), float(cur),
                                                           float(tgt), float(outdoor))
                except (TypeError, ValueError):
                    eta = None
            rd.update({
                "id": rid, "name": r.get(CONF_ROOM_NAME, rid),
                "heating": bool(rd) and self._trv_room_is_heating(rd),
                "eta_minutes": eta or None,
                "preheat_minutes": rd.get("learned_preheat_minutes") or rd.get("avg_warmup_minutes"),
                "comfort_temp": rd.get("comfort_temp_eff"),
                "deadband": float(r.get(CONF_DEADBAND, DEFAULT_DEADBAND)),
            })
            snaps.append(rd)
        house = {k: data.get(k) for k in (
            "outdoor_temp", "system_mode", "summer_mode", "heating_period_active", "startup_grace_active",
            "guest_mode_active", "energy_today_kwh", "energy_yesterday_kwh", "heating_runtime_today",
            "meter_today_kwh", "savings", "grid_dimming_active", "price_plan", "flow_control",
            "tariff_level")}
        house["price"] = self._savings_price()
        room_id = None
        if room:
            room_id = self.resolve_room_id(room)
            if room_id is None:
                room_id = ask_mod.find_room(str(room), snaps)
        lang = language or self.hass.config.language or "de"
        return ask_mod.answer(question, snaps, house, lang=lang, now=dt_util.now().replace(tzinfo=None),
                              topic=topic, room_id=room_id)

    def build_heat_check_report(self) -> dict:
        """Dienst heat_check_report: the check as data + a Markdown report for the installer."""
        p = self._heating_params()
        en = not str(self.hass.config.language or "de").lower().startswith("de")
        system_names = {
            "gas": ("Gas", "gas"), "oil": ("Öl", "oil"), "pellets": ("Pellets", "pellets"),
            "heatpump": ("Wärmepumpe", "heat pump"), "district": ("Fernwärme", "district heating"),
            "electric": ("Strom", "electric"),
        }
        rooms_data = (self.data or {}).get("rooms", {}) if isinstance(self.data, dict) else {}
        rows, checks, floor_rooms = [], {}, []
        for room in self.get_rooms():
            rid = room.get(CONF_ROOM_ID, "")
            if self._is_floor_room(room):
                floor_rooms.append(room.get(CONF_ROOM_NAME, rid))
                continue
            check = self._heat_check_room(room)
            checks[rid] = check
            rated = float(room.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW) or 0.0)
            explicit = rated > 0 and rated != DEFAULT_RADIATOR_KW
            hint = (rooms_data.get(rid) or {}).get("hydraulic_hint")
            rows.append({
                "id": rid, "name": room.get(CONF_ROOM_NAME, rid), "check": check,
                "radiator_kw": round(self._get_room_radiator_kw(room), 2) or None, "radiator_set": explicit,
                "area": float(room.get(CONF_ROOM_QM, 0.0) or 0.0) or None,
                "hint": {"too_little": self._t("bekommt zu wenig Heizwasser", "gets too little hot water"),
                         "too_much": self._t("bekommt mehr Heizwasser als nötig", "gets more hot water than needed"),
                         }.get(hint, ""),
            })
        summary = heat_load_mod.summarize(checks, p["design_flow"])
        meta = {
            "date": dt_util.now().strftime("%Y-%m-%d"),
            "system": system_names.get(p["system"], (p["system"], p["system"]))[1 if en else 0],
            "design_flow": p["design_flow"], "spread": p["spread"],
            "flow_basis": "sensor" if self.get_config().get(CONF_FLOW_TEMP_SENSOR) else "estimate",
            "floor_rooms": floor_rooms,
        }
        return {"summary": summary, "rooms": rows, "meta": meta,
                "markdown": heat_load_mod.report_markdown(rows, summary, meta, en=en)}

    def _solar_proxy(self, room: dict) -> float:
        orientation = room.get(CONF_WINDOW_ORIENTATION, "")
        if not orientation:
            return 0.0
        sun = self.hass.states.get(self.get_config().get(CONF_SUN_ENTITY, "sun.sun") or "sun.sun")
        if sun is None:
            return 0.0
        az, el = sun.attributes.get("azimuth"), sun.attributes.get("elevation")
        if az is None or el is None or el <= 0:
            return 0.0
        if not solar_forecast_mod.gain_expected(orientation, az, el, lookahead_hours=0):
            return 0.0
        wid = self._get_weather_entity_id()
        cond = (self.hass.states.get(wid).state if wid and self.hass.states.get(wid) else "") or ""
        cloud = 1.0 if cond in ("sunny", "clear-day", "clear") else 0.5 if cond == "partlycloudy" else 0.2
        import math as _m
        return round(_m.sin(_m.radians(el)) * cloud, 3)

    def get_outdoor_running_mean(self) -> Optional[float]:
        """v2.8 – EN 16798 running mean of the daily mean outdoor temperature (incl. today)."""
        days = [v for _, v in list(self._heating_period_daily_avg)]
        if self._heating_period_day_count:
            days.append(self._heating_period_day_sum / self._heating_period_day_count)
        return en16798_running_mean(days)

    def _curve_outdoor(self, outdoor_temp: Optional[float]) -> Optional[float]:
        """Outdoor temperature fed to the heating curve. Optionally damped like the building
        itself reacts: half the current value, half the EN 16798 running mean."""
        if outdoor_temp is None or not self.get_config().get(
                CONF_OUTDOOR_RUNNING_MEAN_ENABLED, DEFAULT_OUTDOOR_RUNNING_MEAN_ENABLED):
            return outdoor_temp
        rm = self.get_outdoor_running_mean()
        return outdoor_temp if rm is None else round((outdoor_temp + rm) / 2.0, 1)

    def resolve_room_id(self, value) -> Optional[str]:
        """v2.8 – a room id, its name ("Bad", case/umlaut-insensitive) or its climate
        entity id → room id. Lets voice commands and automations use plain names."""
        if not value:
            return None
        v = str(value).strip()
        rooms = self.get_rooms()
        if any(r.get(CONF_ROOM_ID) == v for r in rooms):
            return v

        def norm(x: str) -> str:
            x = str(x).lower().strip()
            for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
                x = x.replace(a, b)
            return "".join(ch for ch in x if ch.isalnum())
        if v.startswith("climate."):
            ent = self.hass.states.get(v)
            rid = ent.attributes.get("room_id") if ent is not None else None
            if rid:
                return rid
            v = v.split(".", 1)[1].removeprefix("ihc_")
        words = str(v).lower().split()
        while len(words) > 1 and words[0] in ("im", "in", "ins", "der", "dem", "den", "die", "das", "am",
                                              "beim", "vom", "the", "in the"):
            words = words[1:]                 # "im Bad", "in der Küche", "the kitchen"
        n = norm(" ".join(words))
        for r in rooms:
            if norm(r.get(CONF_ROOM_NAME, "")) == n:
                return r.get(CONF_ROOM_ID)
        for r in rooms:                       # "im Bad" / "Badezimmer" → contains
            rn = norm(r.get(CONF_ROOM_NAME, ""))
            if rn and (rn in n or n in rn):
                return r.get(CONF_ROOM_ID)
        return None

    async def async_copy_schedule(self, source_id: str, target_ids: list) -> int:
        """v2.8 – copy a room's schedules (IHC + HA schedule entities) to other rooms."""
        src = next((r for r in self.get_rooms() if r.get(CONF_ROOM_ID) == source_id), None)
        if src is None:
            return 0
        n = 0
        for tid in target_ids:
            if tid and tid != source_id:
                await self.async_update_room(tid, {
                    CONF_SCHEDULES: [dict(g) for g in src.get(CONF_SCHEDULES, [])],
                    CONF_HA_SCHEDULES: [dict(g) for g in src.get(CONF_HA_SCHEDULES, [])],
                })
                n += 1
        return n

    def get_schedule_suggestion(self, room_id: str):
        st = self._occupancy.get(room_id) or {}
        return occupancy_mod.suggest(st.get("grid"), st.get("counts"))

    def _apply_direct_valve(self, room: dict, rdata: dict) -> None:
        """v2.8 – set the max valve opening (Sonoff TRVZB etc.) from the control error."""
        if not room.get(CONF_DIRECT_VALVE_CONTROL, DEFAULT_DIRECT_VALVE_CONTROL):
            return
        value = valve_control_mod.opening(rdata.get("current_temp"), rdata.get("target_temp"))
        for eid in self._room_valve_entities(room):
            num = self._get_trv_capabilities(eid).get("valve_limit_entity")
            if not num or not valve_control_mod.should_send(value, self._valve_limit_last.get(num)):
                continue
            self._valve_limit_last[num] = value
            self.hass.async_create_task(self.hass.services.async_call(
                "number", "set_value", {"entity_id": num, "value": value}, context=self._ihc_context()))
        rdata["valve_limit"] = value

    def _check_weekly_report(self) -> None:
        now = dt_util.now()
        monday = (now.date() - timedelta(days=now.weekday())).isoformat()
        if not self._week.get("start"):
            self._week["start"] = monday
            return
        if self._week["start"] == monday or now.hour < 8:
            return
        week = self._week
        self._week = {"start": monday}
        if not self.get_config().get(CONF_WEEKLY_REPORT_ENABLED, DEFAULT_WEEKLY_REPORT_ENABLED):
            return
        saved = sum(self._savings_final(week.get("heat", {})).values())
        price = self._savings_price()
        cutoff = (now - timedelta(days=7)).isoformat()
        manual = sum(1 for e in self._manual_log if str(e.get("at", "")) >= cutoff and e.get("cause") != "ihc_panel")
        en = not str(self.hass.config.language or "de").lower().startswith("de")
        body = weekly_report_text(week.get("consumption"), saved, saved * price if price else None,
                                  week.get("humid", {}), manual, en=en)
        self.hass.bus.async_fire(EVENT_WEEKLY_REPORT, {"week_start": week["start"], "consumption_kwh": week.get("consumption"),
                                                       "saved_kwh": round(saved, 2), "humid": week.get("humid", {}),
                                                       "manual_changes": manual})
        self._notify("weekly_report", self._t("IHC: Wochenbericht", "IHC: weekly report"), body)

    def _update_afterheat(self, room_id: str, rdata: dict, frost_temp: float,
                          disturbed: bool, enabled: bool) -> Optional[float]:
        """v2.7 – Restwärme nutzen: learn how far the room keeps warming after the valve
        closes, and return a lowered setpoint while the room should coast on residual heat
        (None = send the normal target). Needs a room thermometer and a hardware heating
        signal (valve position or the TRV's hvac_action), see afterheat.py."""
        temp = rdata.get("room_sensor_temp")
        valve = rdata.get("trv_avg_valve")
        heating = valve > 8 if valve is not None else bool(rdata.get("trv_any_heating"))
        now = time.time()
        state = self._afterheat_state.setdefault(room_id, {})
        coasting = room_id in self._afterheat_coast
        # while coasting, IHC itself closed the valve: that is exactly the event to measure
        sample = afterheat_update_tracker(state, temp, now, heating, disturbed)
        if sample is not None:
            self._afterheat_samples[room_id] = afterheat_add_sample(self._afterheat_samples.get(room_id, []), sample)
            self._schedule_save()
        info = afterheat_learned(self._afterheat_samples.get(room_id, []))
        coast = None
        target = rdata.get("target_temp")
        # v2.7.1 – never on a hand-set temperature: the thermostat would show a lower value
        # than the one just set (and the change looked like it was ignored)
        if rdata.get("source") in ("manual", "boost", "temp_threshold_override"):
            enabled = False
        if enabled and info and not disturbed:
            coast = coast_step(self._afterheat_coast.get(room_id), temp, target, heating, info["overshoot"], now)
        if coast:
            self._afterheat_coast[room_id] = coast
        else:
            self._afterheat_coast.pop(room_id, None)
        if coast and not coasting:
            _LOGGER.debug("IHC: %s – Restwärme nutzen, Ventil früher zu (%.1f °C vor Soll %.1f °C)",
                          room_id, target - temp, target)
        rdata["afterheat_overshoot"] = info["overshoot"] if info else None
        rdata["afterheat_minutes"] = info["minutes"] if info else None
        rdata["afterheat_samples"] = len(self._afterheat_samples.get(room_id, []))
        rdata["afterheat_coasting"] = bool(coast)
        return coast_setpoint(temp, target, frost_temp) if coast else None

    def _update_phase_apply_trv_setpoints(self, room_data: Dict[str, dict], ctx: Dict[str, Any]) -> None:
        """Phase 6: send the computed setpoints to every room's TRVs (or turn
        them off / boost them), then run the periodic limescale-protection
        exercise. Each TRV self-regulates - we always send the desired target
        temp and the TRV opens/closes its own valve; setpoints are never
        suppressed based on aggregate demand since there is no central boiler.
        """
        cfg = ctx["cfg"]
        summer_mode = ctx["summer_mode"]
        heating_period_active = ctx["heating_period_active"]
        startup_grace_active = ctx["startup_grace_active"]

        # Determine if system OFF should turn valves off completely or frost-protect
        off_use_frost = bool(cfg.get(CONF_OFF_USE_FROST_PROTECTION, DEFAULT_OFF_USE_FROST_PROTECTION))
        system_is_off = (self._system_mode == SYSTEM_MODE_OFF)
        # AWAY/VACATION/GUEST/HEAT are system-wide overrides that outrank an individual
        # room's OFF setting (see _calculate_target_temp docstring: system mode is
        # priority 1, room mode incl. OFF is priority 2). Without this, a room a user
        # turned off individually would never react to "Abwesend"/"Urlaub"/"Heizen" etc.
        system_override_active = self._system_mode in (
            SYSTEM_MODE_AWAY, SYSTEM_MODE_VACATION, SYSTEM_MODE_GUEST, SYSTEM_MODE_HEAT,
        )

        # Apply TRV setpoints. Each TRV self-regulates — we always send the desired
        # target temp and the TRV opens/closes its own valve (current vs target).
        # Setpoints are NOT suppressed based on aggregate demand: there is no
        # central boiler here, TRVs decide themselves whether to heat.
        # Exception: room OFF, window open, system OFF, or summer mode → close TRV.
        # Startup grace: sensors are still coming up, so IHC sends nothing at all and the
        # thermostats keep the setpoint they already have (v2.7.3). It used to send frost
        # protection to every thermostat and the real target a minute later - every
        # restart/update meant two radio commands and a full close/open of each valve,
        # and the thermostats hold their last value on their own anyway.
        # v2.8 – minimum flow: heat pumps (defrost!) and many boilers need water flowing.
        # If no other room is heating, the chosen room keeps its valve slightly open.
        min_flow_room = cfg.get(CONF_MIN_FLOW_ROOM) or ""
        heating_allowed = not summer_mode and heating_period_active and not system_is_off
        others_heating = any(
            rd.get("demand", 0) > 0 and not rd.get("window_open") and rd.get("room_mode") != ROOM_MODE_OFF
            for rid, rd in room_data.items() if rid != min_flow_room)
        closes_this_cycle = 0
        for room in self.get_rooms():
            room_id = room.get(CONF_ROOM_ID, "")
            if not room_id or room_id not in room_data:
                continue
            if room_data[room_id].get("child_lock"):
                continue
            if startup_grace_active:
                continue  # already handled above
            rdata = room_data[room_id]
            is_flow_room = room_id == min_flow_room and heating_allowed
            self._sync_external_sensor(room, rdata.get("room_sensor_temp"))
            room_mode = rdata.get("room_mode", ROOM_MODE_AUTO)
            window_open = rdata.get("window_open", False)
            window_open_temp = float(room.get(CONF_WINDOW_OPEN_TEMP, DEFAULT_WINDOW_OPEN_TEMP))
            frost_temp = self._get_frost_protection_temp()
            heating_gated = summer_mode or (not heating_period_active and not rdata.get("ignore_heating_period"))
            should_be_off = (room_mode == ROOM_MODE_OFF and not system_override_active) or (system_is_off and not off_use_frost)
            if is_flow_room and not window_open:
                should_be_off = False          # the minimum-flow room is never switched off
            # v3.0.0 – Fußbodenheizung: actuators run their own time-proportional control;
            # Estrich-Schutz shuts the room while the floor/flow probe is above its limit
            floor_acts = bool(self._room_floor_actuators(room))
            outdoor = ctx.get("outdoor_temp")
            floor_limit = (float(room.get(CONF_FLOOR_MAX_TEMP, DEFAULT_FLOOR_MAX_TEMP) or 0.0)
                           if rdata.get("heating_type") == "floor" else 0.0)
            floor_protect = floor_mod.protect_step(
                self._floor_protect.get(room_id, False), rdata.get("floor_temp"), floor_limit)
            if floor_protect:
                if not self._floor_protect.get(room_id):
                    _LOGGER.warning("IHC: %s – Estrich-Schutz: %.1f °C am Bodenfühler (Grenze %.1f °C), Heizung zu",
                                    room.get(CONF_ROOM_NAME, room_id), rdata.get("floor_temp"), floor_limit)
                self._floor_protect[room_id] = True
            else:
                self._floor_protect.pop(room_id, None)
            rdata["floor_protect_active"] = floor_protect
            # v2.7 – Restwärme nutzen (learn always, coast only in the normal branch below);
            # not with floor actuators: their cycling is no "valve closed" event to learn from
            coast_target = self._update_afterheat(
                room_id, rdata, frost_temp,
                disturbed=window_open or should_be_off or heating_gated or floor_acts or floor_protect
                or self.get_boost_remaining_minutes(room_id) > 0
                or rdata.get("source") == "temp_threshold_override",
                enabled=bool(cfg.get(CONF_AFTERHEAT_ENABLED, DEFAULT_AFTERHEAT_ENABLED)) and not floor_acts,
            )
            # v2.7 – hydraulic balancing statistics (normal heating only)
            if not (window_open or should_be_off or heating_gated):
                valve = rdata.get("trv_avg_valve")
                cur, tgt = rdata.get("current_temp"), rdata.get("target_temp")
                self._hydraulic_stats[room_id] = hydraulic_update_stats(
                    self._hydraulic_stats.get(room_id), valve, valve is not None and valve > 8,
                    cur is not None and tgt is not None and cur < tgt - 0.5,
                ) or self._hydraulic_stats.get(room_id)
                if self._hydraulic_stats.get(room_id) is None:
                    self._hydraulic_stats.pop(room_id, None)
                # v3.0.0 – measured spread at the radiator (clamp-on sensors)
                if rdata.get("radiator_flow_temp") is not None:
                    spread_st = radiator_sensors_mod.update_stats(
                        self._spread_stats.get(room_id), rdata["radiator_flow_temp"],
                        rdata["radiator_return_temp"], rdata.get("current_temp"),
                    )
                    if spread_st is not None:
                        self._spread_stats[room_id] = spread_st
            if floor_protect:
                # Estrich-Schutz (Kapitel 15, Phase D 34b): thermostats and actuators shut
                self._turn_off_valve_entities(room)
                self._apply_floor_heating(room, rdata, "off")
            elif window_open and window_open_temp > 0 and not should_be_off and not heating_gated:
                # Window open but configured min-temp: hold at that temp (e.g. 15°C) instead of frost.
                # Only when the room would otherwise heat - this branch used to run first and
                # sent 15 °C to rooms that were switched off, in summer mode, or with system OFF.
                actual = max(window_open_temp, frost_temp)
                rdata["target_temp"] = actual
                self._set_valve_entities(room, actual)
                self._apply_floor_heating(room, rdata, "heat", actual, outdoor)
            elif window_open or should_be_off:
                # Turn TRV off (or frost-protect if off mode not supported by the device)
                if window_open:
                    rdata["target_temp"] = float(room.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
                self._turn_off_valve_entities(room)
                self._apply_floor_heating(room, rdata, "off")
            elif self.get_boost_remaining_minutes(room_id) > 0:
                # Boost active: an explicit, time-limited user request overrides
                # Sommerautomatik and an inactive Heizperiode (e.g. a quick warm-up
                # outside the heating season). It expires on its own via
                # _check_boost_expiry(), so it can't get stuck heating.
                # Try native HA boost preset first.
                # Fallback (TRV doesn't support boost preset): send max_temp so the
                # TRV opens the valve fully and heats as fast as possible.
                if not self._boost_valve_entities(room):
                    max_temp = float(room.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
                    self._set_valve_entities(room, max_temp)
                self._apply_floor_heating(room, rdata, "open")
            elif rdata.get("source") == "temp_threshold_override":
                # Safety floor (CONF_ROOM_TEMP_THRESHOLD): the room fell below its
                # configured minimum - same reasoning as boost above, this must not
                # be blocked by Sommerautomatik or an inactive Heizperiode either.
                trv_target = self._apply_aggressive_mode(room, rdata["target_temp"], rdata.get("current_temp"))
                self._set_valve_entities(room, trv_target)
                self._apply_floor_heating(room, rdata, "heat", rdata["target_temp"], outdoor)
            elif summer_mode or (not heating_period_active and not rdata.get("ignore_heating_period")):
                # Sommerautomatik or heating period disabled: turn TRVs off completely.
                # Setting frost temp keeps them in HEAT mode which misleads users.
                # Exception: rooms with CONF_ROOM_IGNORE_HEATING_PERIOD (e.g. a bathroom that
                # should stay heatable year-round) skip the Heizperiode part of this gate -
                # Sommerautomatik still applies, there's no point heating when it's genuinely hot.
                self._turn_off_valve_entities(room)
                self._apply_floor_heating(room, rdata, "off")
            else:
                # Always send the desired target – TRV decides whether to heat
                trv_target = self._apply_aggressive_mode(room, rdata["target_temp"], rdata.get("current_temp"))
                floor_target, floor_mode = rdata["target_temp"], "heat"
                if ctx.get("peak_shaving_active") and room_id in ctx.get("peak_shaving_held_room_ids", set()):
                    # Real load staggering: hold the valve mostly closed during the
                    # staggered-start window instead of sending the full setpoint, so
                    # lower-priority rooms don't all open at once with the high-
                    # priority ones. Only clamps when a current reading exists -
                    # fails open (full target) rather than risk under-heating a room
                    # whose sensor is unavailable.
                    current_temp = rdata.get("current_temp")
                    if current_temp is not None:
                        trv_target = min(trv_target, current_temp + PEAK_SHAVING_HOLD_MARGIN_C)
                        floor_target = min(floor_target, current_temp + PEAK_SHAVING_HOLD_MARGIN_C)
                if coast_target is not None and not is_flow_room:
                    # Restwärme nutzen: close the valve now, the radiator's residual heat
                    # brings the room to its target (Kapitel 15, Phase D 40a)
                    trv_target = min(trv_target, coast_target)
                if is_flow_room and not others_heating and rdata.get("current_temp") is not None:
                    # keep this valve a little open so water keeps flowing
                    trv_target = max(trv_target, round((rdata["current_temp"] + 1.0) * 2) / 2)
                    rdata["min_flow_active"] = True
                    floor_mode = "open"
                self._apply_floor_heating(room, rdata, floor_mode, floor_target, outdoor)
                # v2.8 – staggered closing: several valves closing in the same minute make the
                # boiler/heat pump short-cycle; at most MAX_CLOSES_PER_CYCLE close per cycle
                _last = self._stagger_last_target.get(room_id)
                if _last is not None and trv_target <= _last - 1.0:
                    if closes_this_cycle >= MAX_CLOSES_PER_CYCLE:
                        rdata["close_deferred"] = True
                        continue
                    closes_this_cycle += 1
                self._stagger_last_target[room_id] = trv_target
                self._set_valve_entities(room, trv_target)
                self._apply_direct_valve(room, rdata)

        # v2.7 – hydraulic balancing hints + flow temperature recommendation
        hyd_input = {
            rid: {**st, "warmup": room_data.get(rid, {}).get("avg_warmup_minutes")}
            for rid, st in self._hydraulic_stats.items() if rid in room_data
        }
        hints = balance_hints(hyd_input)
        for rid, rdata_h in room_data.items():
            rdata_h["hydraulic_hint"] = hints.get(rid)
            st = self._hydraulic_stats.get(rid)
            rdata_h["hydraulic_valve_avg"] = round(st["avg"]) if st else None
            rdata_h["hydraulic_hours"] = round(st["n"] / 60, 1) if st else 0
        self._flow_recommendation = flow_recommendation(hyd_input)
        # v3.0.0 – rooms with clamp-on sensors: the measured spread decides (replaces the
        # estimate from the valve position for that room)
        sensor_rooms = {r.get(CONF_ROOM_ID, "") for r in self.get_rooms()
                        if r.get(CONF_RADIATOR_FLOW_SENSOR) and r.get(CONF_RADIATOR_RETURN_SENSOR)}
        for rid in list(self._spread_stats):
            if rid not in sensor_rooms:
                self._spread_stats.pop(rid, None)    # sensors removed: forget their numbers
        hp = self._heating_params()
        self._spread_info = radiator_sensors_mod.hints(
            {rid: st for rid, st in self._spread_stats.items() if rid in room_data}, hp["spread"], hp["system"])
        for rid, rdata_h in room_data.items():
            info = self._spread_info.get(rid)
            rdata_h["spread_info"] = info
            rdata_h["hydraulic_basis"] = "measured" if info else (
                "valve" if rdata_h.get("hydraulic_valve_avg") is not None else None)
            if info:
                rdata_h["hydraulic_hint"] = info["hint"]
        self._update_heat_check(room_data)

        # v2.7 – Spar-Bilanz (only while heating would be needed at all)
        self._update_savings(room_data, ctx.get("outdoor_temp"),
                             heating_season=heating_period_active and not summer_mode)

        # Kalkschutz: periodisch Ventile bewegen um Verkalkungs-Festfressen zu verhindern
        self._run_limescale_protection(room_data)

        # Roadmap 2.1: passive solar heating/shading via Rollosteuerung (opt-in per room)
        self._update_solar_covers(
            room_data, ctx["outdoor_temp"],
            heating_season=heating_period_active and not summer_mode,
        )

    def _update_phase_energy_and_ventilation(self, room_data: Dict[str, dict], ctx: Dict[str, Any]) -> None:
        """Phase 7: per-room and total energy estimates, efficiency score,
        weather forecast, and ventilation advice (CO₂/humidity, plus the CO₂
        predictive ETA tracker). Mutates room_data in place and adds its
        results to ctx.
        """
        outdoor_temp = ctx["outdoor_temp"]
        price_eco_offset = ctx["price_eco_offset"]

        night_setback_active = self._is_night_setback_active()

        # Per-room energy calculation, summed for the global today/yesterday estimate
        # (no central boiler kW here - every room has its own radiator/HKV reading)
        rooms_list = self.get_rooms()
        for room in rooms_list:
            room_id = room.get(CONF_ROOM_ID, "")
            if room_id and room_id in room_data:
                room_data[room_id]["energy_today_kwh"] = self._calculate_room_energy_today(room, room_id)
                room_data[room_id]["energy_yesterday_kwh"] = self._calculate_room_energy_yesterday(room, room_id)
                room_data[room_id]["instant_power_w"] = self._calculate_room_instant_power_w(room, room_data[room_id])

        energy_today_kwh = round(
            sum(rd.get("energy_today_kwh", 0.0) for rd in room_data.values()), 2
        )
        energy_yesterday_kwh = round(
            sum(
                self._calculate_room_energy_yesterday(room, room.get(CONF_ROOM_ID, ""))
                for room in rooms_list
                if room.get(CONF_ROOM_ID, "")
            ),
            2,
        )

        efficiency_score = self.calculate_efficiency_score(outdoor_temp)

        # Weather forecast (multi-day)
        weather_forecast = self._get_weather_forecast()

        # Ventilation advice – compute per room now that outdoor_temp is known
        try:
            outdoor_humidity = self._get_outdoor_humidity()
            weather_condition = (weather_forecast.get("condition") if weather_forecast else None)
            energy_price_high = price_eco_offset < 0  # negative offset = expensive hour (reduces setpoint to save energy)
            for room in self.get_rooms():
                room_id = room.get(CONF_ROOM_ID, "")
                if not room_id or room_id not in room_data:
                    continue
                v_advice = self._calculate_ventilation_advice(
                    room=room,
                    current_temp=room_data[room_id].get("current_temp"),
                    outdoor_temp=outdoor_temp,
                    outdoor_humidity=outdoor_humidity,
                    weather_condition=weather_condition,
                    total_demand=ctx.get("total_demand"),
                    energy_price_high=energy_price_high,
                )
                room_data[room_id]["ventilation"] = v_advice
                room_data[room_id]["co2_ppm"] = v_advice["co2_ppm"] if v_advice else None

                # v1.8 – CO₂ predictive: update rate tracking + compute ETA
                co2_ppm_val = self._get_room_co2(room)
                if co2_ppm_val is not None:
                    self._update_co2_history(room_id, co2_ppm_val)
                    co2_eta = self._get_co2_ventilation_eta(room_id, room, co2_ppm_val)
                else:
                    co2_eta = None
                room_data[room_id]["co2_ventilation_eta_minutes"] = co2_eta
            outdoor_humidity_out = outdoor_humidity
        except Exception:
            self._log_problem_once("ventilation", "IHC: ventilation advice calculation failed")
            outdoor_humidity_out = None

        ctx.update({
            "night_setback_active": night_setback_active,
            "energy_today_kwh": energy_today_kwh,
            "energy_yesterday_kwh": energy_yesterday_kwh,
            "efficiency_score": efficiency_score,
            "weather_forecast": weather_forecast,
            "outdoor_humidity_out": outdoor_humidity_out,
        })

    def _price_plan_summary(self, room_data: Dict[str, dict]) -> Optional[dict]:
        """v3.0.0 – the next expensive stretch and which rooms pre-heat for it (None = off or no
        hourly prices / nothing expensive ahead)."""
        blk = self._price_block
        if not blk or self._price_block_at is None:
            return None
        at = self._price_block_at
        return {
            "start": (at + timedelta(hours=blk["start_h"])).isoformat(timespec="minutes"),
            "end": (at + timedelta(hours=blk["end_h"])).isoformat(timespec="minutes"),
            "hours": blk["hours"], "price": blk["price"], "now": blk["start_h"] <= 0,
            "source": self._price_source,
            "preheating": sorted(rid for rid, rd in room_data.items()
                                 if (rd.get("price_preheat") or {}).get("phase") == "preheat"),
            "waiting": sorted(rid for rid, rd in room_data.items()
                              if (rd.get("price_preheat") or {}).get("phase") == "waiting"),
        }

    def _build_update_result(self, room_data: Dict[str, dict], ctx: Dict[str, Any]) -> dict:
        """Phase 8: assemble the final coordinator.data dict that every entity
        reads from, including guest-mode countdown and the hourly energy-price
        forecast for the frontend chart.
        """
        cfg = ctx["cfg"]

        # Guest mode info
        guest_remaining_minutes = None
        if self._guest_mode_active and self._guest_mode_until:
            remaining = (self._guest_mode_until - datetime.now()).total_seconds() / 60
            guest_remaining_minutes = max(0, round(remaining))

        # v1.8 – Extract hourly price forecast for frontend display
        price_forecast: list = []
        price_entity = cfg.get(CONF_ENERGY_PRICE_ENTITY)
        if price_entity:
            _ps = self.hass.states.get(price_entity)
            if _ps and _ps.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                forecast_attr = cfg.get(CONF_PRICE_FORECAST_ATTRIBUTE, DEFAULT_PRICE_FORECAST_ATTRIBUTE)
                prices = self._normalize_price_list(_ps.attributes.get(forecast_attr, []))
                if prices:
                    # Hourly bars for the chart; 15-min lists are averaged per hour
                    per_hour = max(1, round(len(prices) / 24))
                    price_forecast = [
                        round(sum(prices[i:i + per_hour]) / len(prices[i:i + per_hour]), 4)
                        for i in range(0, len(prices), per_hour)
                    ][:25]

        return {
            "outdoor_temp": ctx["outdoor_temp"],
            # v2.6 – where the outdoor temp comes from, so the UI can explain it
            "outdoor_temp_source": self._outdoor_temp_source,
            # v2.6 energy model transparency
            "heating_system": self._heating_params()["system"],
            "heating_efficiency": self._heating_params()["efficiency"],
            "flow_temp_now": self._flow_temp_now,
            "flow_recommendation": self._flow_recommendation,
            "heat_check": self._heat_check_summary,
            "savings": self._savings_summary(),
            "manual_log": list(reversed(self._manual_log[-10:])),
            "load_shed_active": self._load_shed_active,
            "grid_dimming_active": self._grid_dimmed,
            "price_plan": self._price_plan_summary(room_data),
            "tariff_level": self._tariff_level_now(),
            "flow_control": self._flow_ctrl_info,
            "outdoor_running_mean": self.get_outdoor_running_mean(),
            "energy_calibration_factor": self._energy_calibration_factor,
            "meter_today_kwh": self._meter_today_kwh(),
            "weather_entity_effective": self._get_weather_entity_id(),
            "curve_target": ctx["curve_target"],
            "curve_correction": ctx["curve_correction"],
            "total_demand": ctx["total_demand"],
            "rooms_demanding": ctx["rooms_demanding"],
            "heating_active": ctx["any_room_heating"],
            "summer_mode": ctx["summer_mode"],
            "summer_mode_auto_active": ctx["summer_mode_auto_active"],
            "summer_mode_rolling_avg": ctx["summer_mode_rolling_avg"],
            "forecast_coldnight_active": ctx["forecast_coldnight_active"],
            "forecast_coldnight_min_temp": ctx.get("forecast_coldnight_min_temp"),
            "forecast_coldnight_days_ahead": ctx.get("forecast_coldnight_days_ahead"),
            "forecast_advance_hours": int(cfg.get(CONF_FORECAST_ADVANCE_HOURS, DEFAULT_FORECAST_ADVANCE_HOURS)),
            "startup_grace_active": ctx["startup_grace_active"],
            "heating_period_active": ctx["heating_period_active"],
            "heating_period_auto_active": ctx["heating_period_auto_active"],
            "heating_period_rolling_avg": ctx["heating_period_rolling_avg"],
            "night_setback_active": ctx["night_setback_active"],
            "presence_away_active": self._presence_away_active,
            "presence_away_pending": self._presence_away_pending_since is not None,
            "presence_away_pending_minutes_remaining": (
                max(0.0, int(cfg.get(CONF_PRESENCE_AWAY_DELAY_MINUTES, DEFAULT_PRESENCE_AWAY_DELAY_MINUTES))
                    - (dt_util.utcnow() - self._presence_away_pending_since).total_seconds() / 60)
                if self._presence_away_pending_since is not None else None
            ),
            "vacation_auto_active": self._vacation_auto_active,
            "vacation_range": self.get_vacation_range(),
            "return_preheat_active": self._return_preheat_active,
            "system_mode": self._system_mode,
            "guest_mode_active": self._guest_mode_active,
            "guest_remaining_minutes": guest_remaining_minutes,
            "heating_runtime_today": self.get_heating_runtime_today_minutes(),
            "heating_runtime_yesterday": self.get_heating_runtime_yesterday_minutes(),
            "energy_today_kwh": ctx["energy_today_kwh"],
            "energy_yesterday_kwh": ctx["energy_yesterday_kwh"],
            "cumulative_degree_days": round(self._cumulative_degree_days, 1),
            "efficiency_score": ctx["efficiency_score"],
            "solar_boost": ctx["solar_boost"],
            "cold_boost": ctx["cold_boost"],
            "solar_power": self._get_solar_power(),
            "battery_soc": self._get_battery_soc(),
            "energy_price": self._get_current_energy_price(),
            "energy_price_eco_offset": ctx["price_eco_offset"],
            "weather_forecast": ctx["weather_forecast"],
            "eta_preheat_minutes": ctx["eta_minutes"],          # v1.4 – ETA-based pre-heat
            "outdoor_humidity": ctx["outdoor_humidity_out"],
            # v1.8 – Holiday calendar
            "holiday_active": ctx["holiday_active"],
            "someone_home": self._check_presence(),   # v3.0.0 – plan-variant conditions in the panel
            "holiday_schedule_mode": ctx["holiday_schedule_mode"],
            # v1.8 – Peak Shaving
            "peak_shaving_active": ctx["peak_shaving_active"],
            # v1.8 – Hourly energy price forecast (Tibber/Nordpool)
            "price_forecast": price_forecast,
            "rooms": room_data,
            "groups": self.get_groups(),
            "debug": self._controller.get_debug_info(),
        }

    # ------------------------------------------------------------------
    # HA Schedule entity block reader
    # ------------------------------------------------------------------

    async def _async_get_ha_schedule_blocks(self, entity_id: str) -> list[dict]:
        """Read weekly time blocks from a HA schedule.* entity (Helper or YAML).

        Previous approach chased entity_registry.config_entry_id to tell YAML-
        defined schedules apart from UI/Helper-created ones and to locate the
        block data. That never worked: the schedule domain is a storage-
        collection helper (like input_boolean/timer/counter), not config-entry
        backed, so config_entry_id is always None regardless of origin -
        every schedule entity was silently misreported as "_yaml_defined".

        Correct approach (confirmed against home-assistant/core source):
        - `editable` is a standard capability attribute HA's helper domains
          publish on the entity state: True for Helper/UI-created, False for
          YAML-defined. Reliable, public, stable across versions.
        - The weekly blocks themselves are read via the schedule integration's
          own `schedule.get_schedule` entity service, which works identically
          for YAML- and Helper-created schedules (both live in the same
          EntityComponent) - no internal/private API needed.

        Returns IHC-compatible block list:
          [{"days": ["mon", "tue"], "periods": [{"start": "07:00", "end": "09:00"}]}]
        """
        state = self.hass.states.get(entity_id)
        if state is None:
            if entity_id not in self._ha_schedule_warned:
                self._ha_schedule_warned.add(entity_id)
                _LOGGER.warning("IHC: HA-Zeitplan '%s' nicht gefunden.", entity_id)
            return []

        if state.attributes.get("editable") is False:
            return [{"_yaml_defined": True}]

        # Full day names (HA default) and short variants (defensive, in case a
        # future/older core version's service response differs)
        DAY_MAP_FULL = {
            "monday": "mon", "tuesday": "tue", "wednesday": "wed",
            "thursday": "thu", "friday": "fri", "saturday": "sat", "sunday": "sun",
        }
        DAY_MAP_SHORT = {
            "mon": "mon", "tue": "tue", "wed": "wed",
            "thu": "thu", "fri": "fri", "sat": "sat", "sun": "sun",
        }
        try:
            response = await self.hass.services.async_call(
                "schedule", "get_schedule",
                {"entity_id": entity_id},
                blocking=True, return_response=True,
            )
            cfg: dict = (response or {}).get(entity_id, {})
        except Exception:  # noqa: BLE001 - schedule.get_schedule internals may shift between HA versions
            if entity_id not in self._ha_schedule_warned:
                self._ha_schedule_warned.add(entity_id)
                _LOGGER.warning(
                    "IHC: Fehler beim Lesen der HA-Zeitplan-Blöcke für '%s':", entity_id, exc_info=True
                )
            return []

        has_full  = any(k in cfg for k in DAY_MAP_FULL)
        has_short = any(k in cfg for k in DAY_MAP_SHORT)
        day_map = DAY_MAP_FULL if (has_full or not has_short) else DAY_MAP_SHORT

        # Collect periods, merging identical start/end times across days
        period_map: dict[tuple[str, str], list[str]] = {}
        for ha_day, ihc_day in day_map.items():
            for period in cfg.get(ha_day, []):
                # Support both "from"/"to" (HA default) and "start"/"end" variants
                raw_start = period.get("from") or period.get("start") or ""
                raw_end   = period.get("to")   or period.get("end")   or ""
                start = str(raw_start)[:5]  # "07:00:00" → "07:00"
                end   = str(raw_end)[:5]
                if not start or not end:
                    continue
                period_map.setdefault((start, end), []).append(ihc_day)

        blocks = [
            {"days": days, "periods": [{"start": s, "end": e}]}
            for (s, e), days in period_map.items()
        ]

        if not blocks and entity_id not in self._ha_schedule_warned:
            self._ha_schedule_warned.add(entity_id)
            _LOGGER.warning(
                "IHC: Keine Blöcke für '%s' gefunden. Bitte im HA-Helfer Zeitblöcke definieren.", entity_id
            )
        return blocks

    async def _async_fetch_ha_schedule_blocks_by_room(self) -> Dict[str, Dict[str, list]]:
        """Pre-fetch HA schedule.* weekly blocks for every room's configured
        ha_schedules entities once per update cycle (async, via the schedule
        integration's entity service). _process_room (synchronous) reads the
        result back out of ctx instead of fetching per-room itself.
        """
        result: Dict[str, Dict[str, list]] = {}
        for room in self.get_rooms():
            room_id = room.get(CONF_ROOM_ID, "")
            if not room_id:
                continue
            room_blocks: Dict[str, list] = {}
            for ha_sched in room.get(CONF_HA_SCHEDULES, []):
                entity_id = ha_sched.get("entity", "")
                if entity_id:
                    room_blocks[entity_id] = await self._async_get_ha_schedule_blocks(entity_id)
            result[room_id] = room_blocks
        return result

    # ------------------------------------------------------------------
    # Config management (add/remove/update rooms)
    # ------------------------------------------------------------------

    async def async_add_room(self, room_config: dict) -> str:
        """Add a new room. Returns the new room_id."""
        if not room_config.get(CONF_ROOM_ID):
            room_config[CONF_ROOM_ID] = str(uuid.uuid4())[:8]

        new_options = dict(self._config_entry.options)
        rooms = list(new_options.get(CONF_ROOMS, []))
        rooms.append(room_config)
        new_options[CONF_ROOMS] = rooms

        self.hass.config_entries.async_update_entry(
            self._config_entry, options=new_options
        )
        self._rebuild_from_config()
        await self.async_request_refresh()
        return room_config[CONF_ROOM_ID]

    async def async_add_rooms(self, room_configs: list) -> None:
        """v2.6 – add several rooms with a single options update (one reload)."""
        new_options = dict(self._config_entry.options)
        rooms = list(new_options.get(CONF_ROOMS, []))
        for room_config in room_configs:
            if not room_config.get(CONF_ROOM_ID):
                room_config[CONF_ROOM_ID] = str(uuid.uuid4())[:8]
            rooms.append(room_config)
        new_options[CONF_ROOMS] = rooms
        self.hass.config_entries.async_update_entry(self._config_entry, options=new_options)
        self._rebuild_from_config()
        await self.async_request_refresh()

    def build_backup(self) -> dict:
        """v3.0.0 – the complete configuration (settings, rooms, groups) as a backup
        that async_import_backup restores unchanged."""
        import json
        return {
            "ihc_backup": BACKUP_FORMAT,
            "exported_at": dt_util.now().isoformat(),
            # the update assistant notice belongs to this installation, not to its backup
            "config": json.loads(json.dumps(
                {k: v for k, v in self.get_config().items() if k != CONF_UPGRADE_NOTICE}, default=str)),
        }

    async def async_import_backup(self, backup: dict) -> int:
        """v3.0.0 – replace the whole configuration with a backup in ONE options update.

        Validates everything first and raises ValueError without changing anything if
        the backup is unusable. Room ids from the backup are kept, so restored rooms get
        their old entity ids back (automations keep working). Returns the room count.
        """
        cfg = backup.get("config") if isinstance(backup, dict) else None
        if not isinstance(cfg, dict):
            raise ValueError("no configuration in backup")
        rooms = cfg.get(CONF_ROOMS, [])
        if not isinstance(rooms, list) or not all(isinstance(r, dict) and r.get(CONF_ROOM_NAME) for r in rooms):
            raise ValueError("rooms are not valid")
        rooms = [dict(r) for r in rooms]
        seen: set = set()
        for room in rooms:
            rid = str(room.get(CONF_ROOM_ID) or "")
            if not rid or rid in seen:
                rid = str(uuid.uuid4())[:8]
            room[CONF_ROOM_ID] = rid
            seen.add(rid)
        new_options = dict(cfg)
        new_options[CONF_ROOMS] = rooms
        # v3.0.0 – keep this installation's update assistant notice, never take one from a file
        new_options.pop(CONF_UPGRADE_NOTICE, None)
        notice = self._config_entry.options.get(CONF_UPGRADE_NOTICE)
        if isinstance(notice, dict):
            new_options[CONF_UPGRADE_NOTICE] = notice
        for old in self.get_rooms():
            if old.get(CONF_ROOM_ID) not in seen:
                self._remove_room_entities(old.get(CONF_ROOM_ID))
        # No _suppress_reload: entities change, the entry reloads with the backup.
        self.hass.config_entries.async_update_entry(self._config_entry, options=new_options)
        return len(rooms)

    def _remove_room_entities(self, room_id) -> None:
        """Remove every registry entity of a room (unique ids {entry_id}_room_{room_id}*)."""
        try:
            registry = er.async_get(self.hass)
            entry_id = self._config_entry.entry_id
            room_uid_prefix = f"{entry_id}_room_{room_id}"
            entities_to_remove = [
                entity for entity in er.async_entries_for_config_entry(registry, entry_id)
                if entity.unique_id and entity.unique_id.startswith(room_uid_prefix)
            ]
            for entity_entry in entities_to_remove:
                registry.async_remove(entity_entry.entity_id)
                _LOGGER.debug("IHC: Removed entity %s for deleted room %s", entity_entry.entity_id, room_id)
        except Exception as exc:
            _LOGGER.warning("IHC: Could not clean up entities for room %s: %s", room_id, exc)

    async def async_remove_room(self, room_id: str) -> None:
        """Remove a room by ID and clean up all associated entities from the registry."""
        new_options = dict(self._config_entry.options)
        rooms = [r for r in new_options.get(CONF_ROOMS, []) if r.get(CONF_ROOM_ID) != room_id]
        new_options[CONF_ROOMS] = rooms
        self.hass.config_entries.async_update_entry(
            self._config_entry, options=new_options
        )
        self._room_modes.pop(room_id, None)
        self._room_manual_temps.pop(room_id, None)
        self._room_child_locks.pop(room_id, None)

        # Remove all HA entities associated with this room from the entity registry
        self._remove_room_entities(room_id)

        self._rebuild_from_config()
        await self.async_request_refresh()

    async def async_update_room(self, room_id: str, updates: dict) -> None:
        """Update a room's configuration (no entity changes → no reload needed)."""
        new_options = dict(self._config_entry.options)
        rooms = list(new_options.get(CONF_ROOMS, []))
        for i, room in enumerate(rooms):
            if room.get(CONF_ROOM_ID) == room_id:
                rooms[i] = {**room, **updates}
                break
        new_options[CONF_ROOMS] = rooms
        self._suppress_reload = True
        try:
            self.hass.config_entries.async_update_entry(
                self._config_entry, options=new_options
            )
        finally:
            self._suppress_reload = False
        self._rebuild_from_config()
        await self.async_request_refresh()

    async def async_dismiss_upgrade_notice(self) -> None:
        """v3.0.0 – the update assistant was read. The notice (with the old curve) stays,
        so the assistant can still be opened from the settings - it just doesn't pop up."""
        notice = self._config_entry.options.get(CONF_UPGRADE_NOTICE)
        if not isinstance(notice, dict) or notice.get("dismissed"):
            return
        new_options = dict(self._config_entry.options)
        new_options[CONF_UPGRADE_NOTICE] = {**notice, "dismissed": True}
        self._update_options_without_reload(new_options)
        await self.async_request_refresh()

    async def async_update_global_settings(self, updates: dict) -> None:
        """Update global settings (threshold, curve, etc.) – no entity changes → no reload."""
        new_options = dict(self._config_entry.options)
        new_options.update(updates)
        self._suppress_reload = True
        try:
            self.hass.config_entries.async_update_entry(
                self._config_entry, options=new_options
            )
        finally:
            self._suppress_reload = False
        self._rebuild_from_config()
        await self.async_request_refresh()
