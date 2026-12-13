"""Energy tracking and runtime statistics mixin for IHC Coordinator."""
from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import Optional

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.util import dt as dt_util

from .const import (
    CONF_HKV_SENSOR,
    CONF_HKV_FACTOR,
    CONF_RADIATOR_KW,
    CONF_ROOM_QM,
    DEFAULT_HKV_FACTOR,
    DEFAULT_RADIATOR_KW,
    DEFAULT_ROOM_QM,
    CONF_BOILER_SWITCH_ENTITY,
    CONF_BOILER_MIN_ON_SECONDS,
    DEFAULT_BOILER_MIN_ON_SECONDS,
    CONF_BOILER_MIN_OFF_SECONDS,
    DEFAULT_BOILER_MIN_OFF_SECONDS,
    CONF_HEATING_SYSTEM,
    DEFAULT_HEATING_SYSTEM,
    CONF_HEATING_EFFICIENCY,
    CONF_DESIGN_FLOW_TEMP,
    CONF_FLOW_TEMP_SENSOR,
    CONF_ENERGY_METER_ENTITY,
    CONF_ROOM_ID,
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
)
from . import heat_output
from . import flow_control
from . import thermal_model

_LOGGER = logging.getLogger(__name__)


class EnergyManagerMixin:
    """Mixin for heating runtime tracking and energy estimation."""

    # ── v2.6 physical heat / energy model ──────────────────────────────────────
    def _heating_params(self) -> dict:
        cfg = self.get_config()
        system = cfg.get(CONF_HEATING_SYSTEM, DEFAULT_HEATING_SYSTEM)
        base = heat_output.HEATING_SYSTEMS.get(system, heat_output.HEATING_SYSTEMS["gas"])
        eff = float(cfg.get(CONF_HEATING_EFFICIENCY, 0) or 0) or base["efficiency"]
        design = float(cfg.get(CONF_DESIGN_FLOW_TEMP, 0) or 0) or base["flow"]
        return {"system": system, "efficiency": eff, "design_flow": design, "spread": base["spread"]}

    def _current_flow_return(self, outdoor_temp: Optional[float]) -> tuple:
        """Flow/return temperature now: real flow sensor if configured, else the design
        flow temperature weather-compensated by the outdoor temperature."""
        p = self._heating_params()
        flow = None
        sensor = self.get_config().get(CONF_FLOW_TEMP_SENSOR)
        if sensor:
            st = self.hass.states.get(sensor)
            if st is not None and st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    flow = float(st.state)
                except ValueError:
                    flow = None
        if flow is None:
            # v3.0.0 (Beta) – IHC sets the flow itself: the value it sent is the best estimate
            fc = getattr(self, "_flow_ctrl", None) or {}
            if fc.get("flow") is not None and (getattr(self, "_flow_ctrl_info", None) or {}).get("enabled"):
                flow = float(fc["flow"])
        if flow is None:
            flow = heat_output.weather_compensated_flow(p["design_flow"], outdoor_temp)
        share = max(0.3, (flow - 20.0) / max(1.0, p["design_flow"] - 20.0))
        return flow, flow - p["spread"] * min(1.0, share)

    def _update_room_heat_energy(self, room_data: dict, outdoor_temp: Optional[float]) -> None:
        """Integrate each room's estimated heat output (kW) over time → heat kWh today."""
        now = time.monotonic()
        last = getattr(self, "_energy_last_ts", None)
        self._energy_last_ts = now
        dt_h = 0.0 if last is None else min(300.0, max(0.0, now - last)) / 3600.0
        flow, ret = self._current_flow_return(outdoor_temp)
        self._flow_temp_now = round(flow, 1)
        rooms = {r.get(CONF_ROOM_ID, ""): r for r in self.get_rooms()}
        for room_id, rdata in room_data.items():
            room = rooms.get(room_id)
            if room is None:
                continue
            rf, rr = rdata.get("radiator_flow_temp"), rdata.get("radiator_return_temp")
            if rf is not None and rr is not None and rdata.get("current_temp") is not None:
                # v3.0.0 – clamp-on sensors: the radiator's measured output (valve included)
                hot = rf - rdata["current_temp"] >= 5.0
                power = (self._get_room_radiator_kw(room)
                         * heat_output.output_factor(rf, rr, rdata["current_temp"])) if hot else 0.0
            else:
                power = heat_output.room_heat_power_kw(
                    self._get_room_radiator_kw(room), rdata.get("trv_avg_valve"),
                    self._trv_room_is_heating(rdata), float(rdata.get("demand", 0) or 0),
                    flow, ret, rdata.get("current_temp"),
                )
            rdata["instant_power_w"] = round(power * 1000.0, 1)
            if dt_h > 0:
                self._room_heat_kwh_today[room_id] = self._room_heat_kwh_today.get(room_id, 0.0) + power * dt_h

    def _meter_reading_kwh(self) -> Optional[float]:
        entity = self.get_config().get(CONF_ENERGY_METER_ENTITY)
        st = self.hass.states.get(entity) if entity else None
        if st is None or st.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None
        try:
            return heat_output.meter_to_kwh(float(st.state), st.attributes.get("unit_of_measurement"))
        except ValueError:
            return None

    def _meter_today_kwh(self) -> Optional[float]:
        reading = self._meter_reading_kwh()
        if reading is None:
            return None
        if self._smart_meter_day_start is None or reading < self._smart_meter_day_start:
            self._smart_meter_day_start = reading
        return round(reading - self._smart_meter_day_start, 3)

    def _roll_energy_day(self) -> None:
        """At midnight: freeze today's per-room final energy as "yesterday" and, if a real
        meter is configured, learn a calibration factor (measured / estimated)."""
        estimated = 0.0
        self._room_final_kwh_yesterday = {}
        for room in self.get_rooms():
            rid = room.get(CONF_ROOM_ID, "")
            if not rid:
                continue
            value = self._calculate_room_energy_today(room, rid)
            self._room_final_kwh_yesterday[rid] = value
            estimated += value / max(0.01, self._energy_calibration_factor)
        measured = self._meter_today_kwh()
        if measured is not None and estimated > 0.5 and measured > 0:
            ratio = max(0.2, min(5.0, measured / estimated))
            self._energy_calibration_factor = round(0.5 * self._energy_calibration_factor + 0.5 * ratio, 3)
        self._room_heat_kwh_today = {}
        if hasattr(self, "_add_month_consumption"):
            self._add_month_consumption(sum(self._room_final_kwh_yesterday.values()))

    def _reset_runtime_if_new_day(self) -> None:
        today = dt_util.now().day
        if today != self._runtime_day:
            # A heating session running across midnight belongs partly to the old day:
            # close it now and restart it, otherwise the next stop credits the whole
            # session (incl. yesterday's hours) to today – "1472 min" at 21:53.
            now = datetime.now()
            if self._heating_started_at is not None:
                self._heating_runtime_today += (now - self._heating_started_at).total_seconds()
                self._heating_started_at = now
            for room_id, started in list(self._room_demand_started.items()):
                self._room_runtime_today[room_id] = (
                    self._room_runtime_today.get(room_id, 0.0) + (now - started).total_seconds()
                )
                self._room_demand_started[room_id] = now
            self._roll_energy_day()
            # Save today's runtime as yesterday before reset
            self._heating_runtime_yesterday = self._heating_runtime_today
            self._heating_runtime_today = 0.0
            self._room_runtime_yesterday = dict(self._room_runtime_today)
            self._room_runtime_today = {}
            self._runtime_day = today
            # Reset HKV day-start so sensor deltas are measured from midnight
            self._hkv_day_start = {}
            # Reset smart meter baseline
            self._smart_meter_day_start = None
            self.hass.async_create_task(self._async_save_runtime_state())

    @staticmethod
    def _trv_room_is_heating(rdata: dict) -> bool:
        """Decide if a TRV room is actively heating – same logic as climate.hvac_action.

        Priority:
          0. Floor actuator open (v3.0.0); a room with only actuators is idle when shut
          1. Valve position > 8 %  (most reliable, direct hardware signal)
          2. TRV reports hvac_action == "heating"
          3. IHC calculated demand > 0 (post-safety-gate)
          4. Fallback: no TRV state available → room below its setpoint
        """
        # v3.0.0 – floor actuators are a hardware signal of their own: open = heating
        floor_on = rdata.get("floor_on")
        if floor_on:
            return True
        if floor_on is not None and rdata.get("floor_only"):
            return False
        avg_valve = rdata.get("trv_avg_valve")
        if avg_valve is not None:
            return avg_valve > 8
        if rdata.get("trv_any_heating", False):
            return True
        if rdata.get("demand", 0.0) > 0:
            return True
        # Fallback (mirrors climate.py hvac_action): only for a TRV that reports nothing at
        # all. A TRV that reports its temperature (eq3 etc.) but no valve/hvac_action is
        # covered by trv_any_heating/demand above – counting "below target" here as well
        # ran the runtime all day for a room idling inside its deadband (17.6 vs 18.0).
        if rdata.get("trv_raw_temp") is not None:
            return False
        current = rdata.get("current_temp")
        target = rdata.get("target_temp")
        return current is not None and target is not None and current < target

    def _update_runtime_tracking(self, room_data: dict) -> None:
        """Track heating on-times for energy statistics.

        There is no central boiler switch in TRV mode, so "heating" is defined
        as "any room heating" using the same signal hierarchy as climate.hvac_action
        (_trv_room_is_heating), both globally and per room.
        """
        now = datetime.now()
        self._reset_runtime_if_new_day()

        global_heat = any(self._trv_room_is_heating(rd) for rd in room_data.values())
        if global_heat:
            if self._heating_started_at is None:
                self._heating_started_at = now
        else:
            if self._heating_started_at is not None:
                elapsed = (now - self._heating_started_at).total_seconds()
                self._heating_runtime_today += elapsed
                self._heating_started_at = None

        # Per-room demand runtime
        for room_id, rdata in room_data.items():
            room_heating = self._trv_room_is_heating(rdata)
            if room_heating:
                if room_id not in self._room_demand_started:
                    self._room_demand_started[room_id] = now
            else:
                started = self._room_demand_started.pop(room_id, None)
                if started is not None:
                    elapsed = (now - started).total_seconds()
                    self._room_runtime_today[room_id] = (
                        self._room_runtime_today.get(room_id, 0.0) + elapsed
                    )

    def _update_boiler_relay(self, any_room_heating: bool) -> None:
        """Optional: drive an external boiler/pump relay switch from the aggregate
        "any room heating" signal, with minimum on/off times so real hardware isn't
        short-cycled. Purely additive to the existing TRV-only control - TRVs keep
        doing all per-room regulation, this just also flips one extra switch for
        users whose heat source needs an explicit on/off call.
        """
        cfg = self.get_config()
        switch_entity = cfg.get(CONF_BOILER_SWITCH_ENTITY)
        if not switch_entity:
            return
        now = dt_util.utcnow()
        if self._boiler_state is None:
            # First cycle (fresh install or nothing persisted yet) - sync to the
            # switch's actual current state rather than guessing, so a restart
            # can't immediately flip real hardware before we know its history.
            state = self.hass.states.get(switch_entity)
            self._boiler_state = (state.state == "on") if state else any_room_heating
            self._boiler_last_change = now

        if any_room_heating == self._boiler_state:
            return
        min_seconds = (
            float(cfg.get(CONF_BOILER_MIN_OFF_SECONDS, DEFAULT_BOILER_MIN_OFF_SECONDS))
            if any_room_heating
            else float(cfg.get(CONF_BOILER_MIN_ON_SECONDS, DEFAULT_BOILER_MIN_ON_SECONDS))
        )
        elapsed = (now - self._boiler_last_change).total_seconds() if self._boiler_last_change else min_seconds
        if elapsed < min_seconds:
            return  # not yet - re-evaluated next cycle, no command sent
        service = "turn_on" if any_room_heating else "turn_off"
        self.hass.async_create_task(
            self.hass.services.async_call("switch", service, {"entity_id": switch_entity})
        )
        self._boiler_state = any_room_heating
        self._boiler_last_change = now
        self._schedule_save()

    # ── v3.0.0 (Beta) demand-driven flow temperature (see flow_control.py) ──────────
    def _flow_ctrl_write(self, entity: str, mode: str, value: float, flow: float) -> None:
        domain = entity.split(".", 1)[0]
        if domain == "script":
            self.hass.async_create_task(self.hass.services.async_call(
                "script", "turn_on", {"entity_id": entity, "variables": {
                    "flow_temperature": round(flow, 1), "value": value, "mode": mode}}))
        else:
            self.hass.async_create_task(self.hass.services.async_call(
                domain, "set_value", {"entity_id": entity, "value": value}))

    def opentherm_gateways(self) -> list:
        """OpenTherm Gateways set up in Home Assistant: [{"id", "name", "loaded"}]."""
        out = []
        for entry in self.hass.config_entries.async_entries("opentherm_gw"):
            gid = (entry.data or {}).get("id")
            if gid:
                out.append({"id": str(gid), "name": entry.title or str(gid),
                            "loaded": entry.state is ConfigEntryState.LOADED})
        return out

    def _otgw_call(self, service: str, data: dict) -> None:
        self.hass.async_create_task(self.hass.services.async_call("opentherm_gw", service, data))

    def _update_flow_control(self, room_data: dict, outdoor_temp: Optional[float],
                             any_room_heating: bool, startup_grace: bool) -> None:
        """Write the flow temperature the most demanding room needs (beta, opt-in)."""
        cfg = self.get_config()
        st = self._flow_ctrl
        entity = str(cfg.get(CONF_FLOW_CONTROL_ENTITY) or "").strip()
        target = cfg.get(CONF_FLOW_CONTROL_TARGET, DEFAULT_FLOW_CONTROL_TARGET)
        target = target if target in flow_control.TARGETS else DEFAULT_FLOW_CONTROL_TARGET
        otgw = target == "opentherm_gw"
        mode = cfg.get(CONF_FLOW_CONTROL_MODE, DEFAULT_FLOW_CONTROL_MODE)
        mode = mode if mode in flow_control.MODES else DEFAULT_FLOW_CONTROL_MODE
        if otgw:
            mode = "setpoint"          # the gateway takes an absolute control set point
        enabled = (bool(cfg.get(CONF_FLOW_CONTROL_ENABLED, DEFAULT_FLOW_CONTROL_ENABLED))
                   and (otgw or bool(entity)))
        p = self._heating_params()
        design = p["design_flow"]
        curve = round(flow_control.curve_flow(design, outdoor_temp), 1)
        now = dt_util.utcnow().timestamp()

        def _limits(ent_state):
            attrs = ent_state.attributes if ent_state is not None else {}
            return (flow_control.finite(attrs.get("min")), flow_control.finite(attrs.get("max")),
                    flow_control.finite(attrs.get("step")))

        if not enabled:
            # switched off (or entity removed): hand the heat source back to its own curve once
            old = st.get("entity")
            if st.get("target") == "opentherm_gw":
                gw_old = st.get("gateway")
                if (st.get("sent") not in (None, 0, 0.0) and gw_old
                        and self.hass.services.has_service("opentherm_gw", "set_control_setpoint")):
                    self._otgw_call("set_control_setpoint", {"gateway_id": gw_old, "temperature": 0})
                    _LOGGER.info("IHC: flow control off – OpenTherm Gateway %s back to the thermostat", gw_old)
            elif st.get("sent") is not None and old:
                ent_state = self.hass.states.get(old)
                if ent_state is not None and ent_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                    old_mode = st.get("mode") if st.get("mode") in flow_control.MODES else mode
                    value = flow_control.fallback_command(old_mode, curve, *_limits(ent_state))
                    self._flow_ctrl_write(old, old_mode, value, curve)
                    _LOGGER.info("IHC: flow control off – %s back to the heat source's curve (%s)", old, value)
            if st.get("sent") is not None or st.get("trim"):
                st.update(sent=None, flow=None, sent_at=None, trim=0.0, trim_at=None, heating=False,
                          ch=None)
                self._schedule_save()
            self._flow_ctrl_info = None
            return

        lo = float(cfg.get(CONF_FLOW_CONTROL_MIN, DEFAULT_FLOW_CONTROL_MIN) or DEFAULT_FLOW_CONTROL_MIN)
        hi = float(cfg.get(CONF_FLOW_CONTROL_MAX, DEFAULT_FLOW_CONTROL_MAX) or 0) or design
        gw = (flow_control.pick_gateway(self.opentherm_gateways(), str(cfg.get(CONF_FLOW_CONTROL_GATEWAY) or ""))
              if otgw else None)
        if ((st.get("target") or "entity") != target or st.get("mode") not in (None, mode)
                or (not otgw and st.get("entity") not in (None, entity))
                or (otgw and gw and st.get("gateway") not in (None, gw))):
            st.update(sent=None, sent_at=None, ch=None)     # new target: start fresh
        st["target"], st["mode"] = target, mode
        if otgw:
            if gw:
                st["gateway"] = gw
        else:
            st["entity"] = entity
        info = {"enabled": True, "kind": target, "entity": None if otgw else entity, "gateway": gw,
                "mode": mode, "min": lo, "max": max(lo, hi),
                "curve": curve, "trim": round(float(st.get("trim") or 0.0), 1), "sent": st.get("sent"),
                "flow": st.get("flow"), "status": "grace", "leader": None, "leader_name": None,
                "basis": None, "rooms": {}, "ch": st.get("ch")}
        self._flow_ctrl_info = info
        if startup_grace:
            return
        if otgw:
            if gw is None or not self.hass.services.has_service("opentherm_gw", "set_control_setpoint"):
                info["status"] = "unavailable"
                return
            ent_min = ent_max = step = None
        else:
            ent_state = self.hass.states.get(entity)
            if ent_state is None or ent_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                info["status"] = "unavailable"
                return
            ent_min, ent_max, step = _limits(ent_state)

        rooms = {}
        for rid, rd in room_data.items():
            heating = (any_room_heating and not rd.get("window_open")
                       and self._trv_room_is_heating(rd))
            model = self._thermal_models.get(rid)
            cond = self._heat_conditions.get(rid) or {}
            rooms[rid] = {
                "heating": heating, "temp": rd.get("current_temp"), "target": rd.get("target_temp"),
                "theta": model["theta"] if thermal_model.ready(model) else None,
                "cond_factor": cond.get("factor"), "cond_n": cond.get("n", 0),
                "floor": rd.get("heating_type") == "floor", "valve": rd.get("trv_avg_valve"),
            }
        heating_rooms = [r for r in rooms.values() if r["heating"]]
        trim = float(st.get("trim") or 0.0)
        trim_at = st.get("trim_at")
        if trim_at is None:
            st["trim_at"] = now
        else:
            new_trim = flow_control.trim_step(trim, heating_rooms, now - trim_at)
            if now - trim_at >= flow_control.TRIM_INTERVAL_S:
                st["trim_at"] = now
                if round(new_trim, 2) != round(trim, 2):
                    trim = round(new_trim, 2)
                    st["trim"] = trim
                    self._schedule_save()
        res = flow_control.target_flow(rooms, outdoor_temp, design, p["spread"], trim, lo, hi)
        leader = res.get("leader")
        info.update(status=res["status"], leader=leader, basis=res.get("basis"),
                    leader_name=(room_data.get(leader) or {}).get("name") if leader else None,
                    rooms=res.get("rooms") or {}, trim=round(trim, 1))
        started = res["heating"] and not st.get("heating")
        st["heating"] = res["heating"]
        if otgw:
            since = None if st.get("sent_at") is None else now - st["sent_at"]
            cmd = flow_control.otgw_commands(res["flow"], res["heating"], st.get("sent"), st.get("ch"),
                                             since, started)
            if cmd["cs"] is not None:
                self._otgw_call("set_control_setpoint", {"gateway_id": gw, "temperature": cmd["cs"]})
                st.update(sent=cmd["cs"], flow=cmd["cs"] or None, sent_at=now)
                if not cmd["cs"]:
                    st["ch"] = None             # back with the thermostat
                self._schedule_save()
                _LOGGER.debug("IHC: OpenTherm Gateway %s control set point → %s", gw, cmd["cs"])
            if cmd["ch"] is not None:
                self._otgw_call("set_central_heating_ovrd", {"gateway_id": gw, "ch_override": cmd["ch"]})
                st["ch"] = cmd["ch"]
                self._schedule_save()
            info.update(sent=st.get("sent"), flow=st.get("flow"), target=res["flow"], ch=st.get("ch"))
            return
        if res["flow"] is None:
            # no outdoor temperature: offset mode falls back to the heat source's curve
            if mode == "offset" and st.get("sent") != 0:
                value = flow_control.fallback_command(mode, curve, ent_min, ent_max, step)
                self._flow_ctrl_write(entity, mode, value, curve)
                st.update(sent=value, flow=None, sent_at=now)
                self._schedule_save()
            info.update(sent=st.get("sent"), flow=st.get("flow"))
            return
        value = flow_control.to_command(res["flow"], mode, curve, ent_min, ent_max, step)
        min_step = max(flow_control.MIN_STEP_K, step or 0.0)
        since = None if st.get("sent_at") is None else now - st["sent_at"]
        if flow_control.should_send(value, st.get("sent"), since, started, min_step):
            self._flow_ctrl_write(entity, mode, value, res["flow"])
            sent_flow = value if mode != "offset" else round(curve + value, 1)
            st.update(sent=value, flow=sent_flow, sent_at=now)
            self._schedule_save()
            _LOGGER.debug("IHC: flow temperature %s → %s (%s, leader %s)", entity, value, mode, leader)
        info.update(sent=st.get("sent"), flow=st.get("flow"), target=res["flow"])

    def get_heating_runtime_today_minutes(self) -> float:
        """Total heating runtime today in minutes (including current session)."""
        total = self._heating_runtime_today
        if self._heating_started_at is not None:
            total += (datetime.now() - self._heating_started_at).total_seconds()
        return round(total / 60.0, 1)

    def get_heating_runtime_yesterday_minutes(self) -> float:
        """Total heating runtime yesterday in minutes."""
        return round(self._heating_runtime_yesterday / 60.0, 1)

    def get_room_runtime_today_minutes(self, room_id: str) -> float:
        """Room heating demand runtime today in minutes."""
        total = self._room_runtime_today.get(room_id, 0.0)
        started = self._room_demand_started.get(room_id)
        if started is not None:
            total += (datetime.now() - started).total_seconds()
        return round(total / 60.0, 1)

    def get_room_runtime_yesterday_minutes(self, room_id: str) -> float:
        """Room heating demand runtime yesterday in minutes."""
        return round(self._room_runtime_yesterday.get(room_id, 0.0) / 60.0, 1)

    def reset_runtime_stats(self) -> None:
        """Reset today's heating runtime and energy statistics to zero."""
        if self._heating_started_at is not None:
            self._heating_started_at = datetime.now()  # restart session clock
        self._heating_runtime_today = 0.0
        self._room_runtime_today.clear()
        for room_id in list(self._room_demand_started.keys()):
            self._room_demand_started[room_id] = datetime.now()
        _LOGGER.info("IHC: Runtime and energy stats reset by user.")

    @staticmethod
    def _get_room_radiator_kw(room: dict) -> float:
        """Resolve a room's rated radiator power: explicit radiator_kw, or - if
        that's still at the default - a rough area-based estimate (65 W/m²)."""
        radiator_kw = float(room.get(CONF_RADIATOR_KW, DEFAULT_RADIATOR_KW))
        room_qm_e = float(room.get(CONF_ROOM_QM, DEFAULT_ROOM_QM))
        if room_qm_e > 0 and radiator_kw == DEFAULT_RADIATOR_KW:
            radiator_kw = round(room_qm_e * 0.065, 2)  # 65 W/m² → kW
        return radiator_kw

    def _calculate_room_instant_power_w(self, room: dict, rdata: dict) -> float:
        """Current heat output in W (computed in _update_room_heat_energy, v2.6 model)."""
        return float(rdata.get("instant_power_w", 0.0) or 0.0)

    def _calculate_room_energy_today(self, room: dict, room_id: str) -> float:
        """
        Calculate today's energy estimate for one room.

        Priority order:
          1. HKV sensor (Heizkostenverteiler) – most accurate for Mietwohnung.
             Reads the live sensor delta since midnight and multiplies by
             hkv_factor (kWh/Einheit from the annual billing statement).
          2. Runtime × radiator_kw – per-room thermal power × demand-open time.
             Works in both TRV mode (demand > 0 independent of boiler) and
             switch mode (runtime already gated on boiler-on).
        """
        # --- Option 1: HKV sensor ---
        hkv_entity = room.get(CONF_HKV_SENSOR, "")
        hkv_factor = float(room.get(CONF_HKV_FACTOR, DEFAULT_HKV_FACTOR))
        if hkv_entity:
            state = self.hass.states.get(hkv_entity)
            if state and state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    current_val = float(state.state)
                    day_start = self._hkv_day_start.get(room_id)
                    if day_start is None:
                        # First reading of the day – store as baseline
                        self._hkv_day_start[room_id] = current_val
                        return 0.0
                    if current_val < day_start:
                        # Counter went backwards (sensor reset / replacement) – recalibrate
                        _LOGGER.warning(
                            "IHC: HKV counter reset for room %s (was %.1f, now %.1f) – recalibrating baseline",
                            room_id, day_start, current_val,
                        )
                        self._hkv_day_start[room_id] = current_val
                        return 0.0
                    delta = current_val - day_start
                    return round(delta * hkv_factor, 3)
                except (ValueError, TypeError):
                    pass  # fall through to runtime estimate

        # --- Option 2 (v2.6): integrated heat output → final energy (gas/oil/electricity),
        # calibrated against a real meter if one is configured
        heat_kwh = self._room_heat_kwh_today.get(room_id, 0.0)
        final = heat_output.final_energy(heat_kwh, self._heating_params()["efficiency"])
        return round(final * self._energy_calibration_factor, 3)

    def _calculate_room_energy_yesterday(self, room: dict, room_id: str) -> float:
        """
        Estimate yesterday's energy for one room from its heating runtime.

        Unlike _calculate_room_energy_today, this cannot use the HKV sensor
        (that needs a live delta since midnight, not available for a past day)
        - it always uses runtime × radiator_kw.
        """
        # v2.6: the value frozen at midnight (same method as "today", incl. HKV/meter)
        return round(self._room_final_kwh_yesterday.get(room_id, 0.0), 3)

    def calculate_efficiency_score(self, outdoor_temp: Optional[float]) -> Optional[int]:
        """
        Calculate a daily heating efficiency score (0–100).

        Higher = more efficient. Based on the ratio of actual runtime to the
        expected runtime for the current outdoor temperature.

        Formula:
          expected_hours = max(0.5, (20 - outdoor_temp) / 5)   [h/day]
          actual_hours   = runtime_today_minutes / 60
          ratio          = expected_hours / actual_hours
          score          = clamp(round(ratio * 100), 0, 100)

        Interpretation:
          100 – heating exactly as long as expected for this outdoor temp
          >100 – heating less than expected (very efficient or house well insulated)
           <100 – heating more than expected (less efficient)
        Score is None if no outdoor temp or no runtime data yet.
        """
        if outdoor_temp is None:
            return None
        actual_h = self.get_heating_runtime_today_minutes() / 60.0
        if actual_h < 0.05:
            return None  # too early in the day for a meaningful score
        expected_h = max(0.5, (20.0 - outdoor_temp) / 5.0)
        ratio = expected_h / actual_h
        return min(100, max(0, round(ratio * 100)))
