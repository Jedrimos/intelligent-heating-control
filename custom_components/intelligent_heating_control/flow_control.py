"""Demand-driven flow temperature (3.0.0, beta) – HA-free, unit-tested.

The room that needs the warmest water sets the flow temperature of the heat source.
IHC writes it to a `number.*`/`input_number.*` (OpenTherm Gateway, EMS-ESP, ebusd,
heat-pump integrations) or hands it to a `script.*`, either as an absolute set point
or as a shift of the generator's own heating curve.

Per heating room:
  * learned room model (thermal_model.py: dT/dt = a·(T_out − T) + b·u + c·S, u = output
    share at the water temperatures of the last heating hours, whose EN 442 output factor
    the heat check keeps in `conditions["factor"]`): the output factor the radiator must
    deliver to hold the room (plus a gentle warm-up of up to 1 K/h when it is below its
    set point) is  F = factor · (a·(T − T_out) + rate) / b  at full valve. IHC aims for
    HEADROOM of that, so the valve keeps some room to regulate, and solves EN 442 for the
    lowest flow temperature that delivers it;
  * no model yet: the heat source's own weather-compensated curve, shifted by the room's
    set point (a 23 °C bathroom needs a bit more than a 20 °C bedroom);
  * floor heating: at least FLOOR_FLOW (its mixer needs warm enough water).

On top, a valve feedback trim: a room that is too cold with its valve wide open raises the
flow by TRIM_STEP every TRIM_INTERVAL, all valves barely open lowers it. The trim fades
back towards 0 when neither happens, so a cold morning does not keep the water hot all day.

The result is clamped to the configured limits and only sent when it moved at least
MIN_STEP_K and MIN_INTERVAL_S passed (or a room just started to heat). Without an outdoor
temperature or while IHC is disabled the heat source falls back to its own curve
(offset 0, or the curve value as set point).

OpenTherm Gateway (target "opentherm_gw"): IHC overrides the control set point the boiler
gets (opentherm_gw.set_control_setpoint). That makes IHC the software thermostat – the
gateway switches central heating on with the override – so IHC also switches it off while no
room heats (set_central_heating_ovrd) and hands everything back to the thermostat with
set point 0 (no outdoor temperature, switched off). See otgw_commands().
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

from .heat_output import DESIGN_OUTDOOR, output_factor, weather_compensated_flow

HEADROOM = 0.85            # aim for 85 % of the full-valve output → valves stay regulating
MAX_RATE_KH = 1.0          # warm-up rate IHC plans for a room below its set point
FLOOR_FLOW = 35.0          # °C – floor heating circuits mix down from at least this
FLOW_ABS_MAX = 90.0
RISE_MIN, RISE_MAX = 2.0, 90.0   # plausible b/a (K), as in heat_load.py
MIN_COND = 12              # heated model samples before the model is trusted (heat_load.MIN_HEATED)

TRIM_STEP = 1.0            # K per adjustment
TRIM_MAX = 10.0            # K
TRIM_INTERVAL_S = 600      # one trim step per 10 min at most
TRIM_DECAY_KH = 0.5        # K per hour back towards 0 when nothing calls for a trim
STARVED_VALVE = 90.0       # % – valve wide open …
STARVED_BELOW = 0.5        # … and the room this far below its set point → too cold water
IDLE_VALVE = 35.0          # % – all heating valves below this → water warmer than needed
IDLE_BELOW = 0.3           # … unless a room is this far below its set point

MIN_STEP_K = 1.0
MIN_INTERVAL_S = 600

MODES = ("setpoint", "offset")
TARGETS = ("entity", "opentherm_gw")

# OpenTherm Gateway (opentherm_gw.set_control_setpoint): 0 hands control back to the thermostat
OTGW_MIN, OTGW_MAX, OTGW_STEP = 10.0, 90.0, 0.5


def _solve_flow(f_req: float, room: float, spread: float) -> Optional[float]:
    """Lowest flow (°C) whose EN 442 output factor at `room` reaches f_req; None above FLOW_ABS_MAX."""
    lo, hi = room + spread + 0.5, FLOW_ABS_MAX
    if f_req <= 0:
        return lo
    if output_factor(hi, hi - spread, room) < f_req:
        return None
    if output_factor(lo, lo - spread, room) >= f_req:
        return lo
    for _ in range(40):
        mid = (lo + hi) / 2
        if output_factor(mid, mid - spread, room) >= f_req:
            hi = mid
        else:
            lo = mid
    return hi


def curve_flow(design_flow: float, t_out: Optional[float], target: float = 20.0) -> float:
    """The heat source's weather-compensated curve, shifted by the room set point."""
    return weather_compensated_flow(design_flow, t_out) + (target - 20.0)


def room_flow(room: dict, t_out: float, design_flow: float, spread: float) -> Optional[dict]:
    """Flow temperature one heating room needs right now.

    room: {"temp", "target", "theta": [a, b, c] | None, "cond_factor", "cond_n", "floor"}.
    Returns {"flow", "basis": "model"|"curve"|"floor"} or None if nothing sensible."""
    target = room.get("target")
    temp = room.get("temp")
    if target is None:
        return None
    if room.get("floor"):
        return {"flow": max(FLOOR_FLOW, curve_flow(min(design_flow, FLOOR_FLOW + 5), t_out, target)),
                "basis": "floor"}
    theta = room.get("theta")
    factor = room.get("cond_factor")
    if (theta and temp is not None and factor and factor > 0
            and int(room.get("cond_n") or 0) >= MIN_COND):
        a, b = float(theta[0]), float(theta[1])
        rise = b / a if a > 0 else 0.0
        if RISE_MIN <= rise <= RISE_MAX:
            rate = max(0.0, min(MAX_RATE_KH, target - temp))
            f_req = factor * (a * max(0.0, temp - t_out) + rate) / b / HEADROOM
            flow = _solve_flow(f_req, temp, spread)
            return {"flow": FLOW_ABS_MAX if flow is None else flow, "basis": "model"}
    return {"flow": curve_flow(design_flow, t_out, target), "basis": "curve"}


def trim_step(trim: float, rooms: List[dict], dt_s: float) -> float:
    """Valve feedback: + when a room is too cold with its valve wide open, − when all
    heating valves are barely open; otherwise fade back towards 0."""
    with_valve = [r for r in rooms if r.get("valve") is not None]
    starved = any(
        r["valve"] >= STARVED_VALVE and r.get("temp") is not None and r.get("target") is not None
        and r["temp"] < r["target"] - STARVED_BELOW for r in with_valve)
    idle = bool(with_valve) and all(r["valve"] <= IDLE_VALVE for r in with_valve) and not any(
        r.get("temp") is not None and r.get("target") is not None and r["temp"] < r["target"] - IDLE_BELOW
        for r in rooms)
    if dt_s < TRIM_INTERVAL_S:
        return trim
    if starved:
        return min(TRIM_MAX, trim + TRIM_STEP)
    if idle:
        return max(-TRIM_MAX, trim - TRIM_STEP)
    fade = TRIM_DECAY_KH * min(dt_s, 3600.0) / 3600.0
    if trim > 0:
        return max(0.0, trim - fade)
    return min(0.0, trim + fade)


def target_flow(rooms: Dict[str, dict], t_out: Optional[float], design_flow: float, spread: float,
                trim: float, lo: float, hi: float) -> dict:
    """The flow temperature for the whole house.

    rooms: {room_id: room dict as for room_flow, plus "heating": bool, "valve": % | None}.
    Returns {"flow", "heating", "leader", "basis", "rooms": {rid: flow}, "status"}."""
    hi = max(lo, hi)
    if t_out is None:
        return {"flow": None, "heating": False, "leader": None, "basis": None, "rooms": {},
                "status": "fallback"}
    heating = {rid: r for rid, r in rooms.items() if r.get("heating")}
    per: Dict[str, float] = {}
    basis: Dict[str, str] = {}
    for rid, r in heating.items():
        res = room_flow(r, t_out, design_flow, spread)
        if res is not None:
            per[rid] = round(res["flow"], 1)
            basis[rid] = res["basis"]
    if not per:
        return {"flow": round(lo, 1), "heating": False, "leader": None, "basis": None, "rooms": {},
                "status": "idle"}
    leader = max(per, key=per.get)
    flow = max(lo, min(hi, per[leader] + trim))
    return {"flow": round(flow, 1), "heating": True, "leader": leader, "basis": basis[leader],
            "rooms": per, "status": "active"}


def to_command(flow: float, mode: str, curve: float, ent_min: Optional[float] = None,
               ent_max: Optional[float] = None, step: Optional[float] = None) -> float:
    """The value to write: the flow itself (setpoint) or its distance to the heat source's
    curve (offset), clamped to the entity's own limits and rounded to its step."""
    value = flow if mode != "offset" else flow - curve
    st = step if step and step > 0 else 0.5
    value = round(round(value / st) * st, 2)
    if ent_min is not None:
        value = max(float(ent_min), value)
    if ent_max is not None:
        value = min(float(ent_max), value)
    return value


def fallback_command(mode: str, curve: float, ent_min: Optional[float] = None,
                     ent_max: Optional[float] = None, step: Optional[float] = None) -> float:
    """What IHC leaves behind when it stops: offset 0, or the curve as set point."""
    return to_command(curve, mode, curve, ent_min, ent_max, step)


def should_send(value: float, last: Optional[float], since_s: Optional[float], started: bool,
                min_step: float = MIN_STEP_K) -> bool:
    """Rate limit: the first value always; afterwards only a change of at least min_step,
    not more often than MIN_INTERVAL_S – unless a room just started to heat."""
    if last is None:
        return True
    if abs(value - last) < min_step - 1e-9:
        return False
    if started:
        return True
    return since_s is None or since_s >= MIN_INTERVAL_S


def pick_gateway(gateways: List[dict], wanted: str = "") -> Optional[str]:
    """The OpenTherm Gateway to use: the configured id if it is loaded, else (no id given)
    the first loaded one. gateways: [{"id", "name", "loaded"}]."""
    loaded = [str(g["id"]) for g in gateways if g.get("id") and g.get("loaded")]
    wanted = (wanted or "").strip()
    if wanted:
        return wanted if wanted in loaded else None
    return loaded[0] if loaded else None


def otgw_commands(flow: Optional[float], heating: bool, sent: Optional[float], ch: Optional[bool],
                  since_s: Optional[float], started: bool) -> dict:
    """What to send to an OpenTherm Gateway this cycle.

    flow: the house flow temperature (None = no outdoor temperature), heating: a room heats,
    sent: last control set point IHC wrote (0/None = the thermostat is in control),
    ch: last central-heating override IHC wrote. Returns {"cs": °C | 0 | None,
    "ch": True | False | None} – None = leave as it is."""
    taken_over = sent not in (None, 0, 0.0)
    if flow is None:
        # no outdoor temperature: give the boiler back to the thermostat (once)
        return {"cs": 0.0 if taken_over else None, "ch": None}
    if not heating:
        # nobody needs heat: switch central heating off – but only once IHC is in control
        return {"cs": None, "ch": False if taken_over and ch is not False else None}
    value = to_command(flow, "setpoint", flow, OTGW_MIN, OTGW_MAX, OTGW_STEP)
    cs = value if should_send(value, sent if taken_over else None, since_s, started) else None
    return {"cs": cs, "ch": True if ch is not True else None}


def design_reference(design_flow: float) -> float:
    """Flow of the heat source's curve on the design day (for the UI)."""
    return round(weather_compensated_flow(design_flow, DESIGN_OUTDOOR), 1)


def is_number_domain(entity_id: str) -> bool:
    return entity_id.split(".", 1)[0] in ("number", "input_number")


def finite(v) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None
