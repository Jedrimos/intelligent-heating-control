"""Fußbodenheizung (v3.0.0, Beta) – HA-free so it can be unit-tested.

A thermostatic radiator valve regulates itself; an underfloor heating actuator
(Stellantrieb, switched by a relay `switch.*` or exposed as `valve.*`) is only open or
shut. And a screed floor reacts in hours, not minutes: a two-point controller
(on below target, off above) overshoots by a degree or more and then undershoots.

What IHC does instead:

  * a heat share (duty, 0–100 %) from three parts
      - feed-forward: what the room needs to hold the target at this outdoor temperature,
        from the learned RC model (u = a·(T − T_out) / b), before that a cautious guess
        from the outdoor temperature;
      - P: a degree too cold adds KP %;
      - I: slowly corrects what the feed-forward gets wrong (anti-windup);
  * time-proportional switching (PWM): in each cycle (default 20 min) the actuator is
    open for duty × cycle. Thermal actuators need ~3 min to open, so very short pulses
    are carried over to the next cycle instead of being dropped;
  * a phase offset per room, so not every actuator in the house opens in the same minute;
  * Estrich-Schutz: a floor (or floor-circuit flow) sensor above its limit shuts the
    room until it is 1 K below the limit again.
"""
from __future__ import annotations

import zlib
from typing import Optional

DESIGN_OUTDOOR = -12.0
DEFAULT_CYCLE_MIN = 20
MIN_ON_MIN = 4.0           # thermal actuators take ~3 min to open
MIN_OFF_MIN = 4.0
KP = 40.0                  # % per K below target
KI = 8.0                   # % per K and hour
I_MIN, I_MAX = -40.0, 60.0
FALLBACK_SHARE = 0.7       # duty at the design outdoor temperature until the model is learned
FAR_BELOW_K = 2.0          # this much too cold → full heat (warm-up, preheat)
FAR_ABOVE_K = 1.0          # this much too warm → off, whatever the feed-forward says
MAX_DT_H = 0.1             # a pause in the update cycle must not integrate as one huge step
IDLE_RESET_H = 6.0         # off longer than this → the integral is stale, start fresh
PROTECT_HYSTERESIS_K = 1.0
DEFAULT_FLOOR_LIMIT = 29.0  # EN 1264: max. floor surface temperature in living areas
FLOOR_SETBACK_K = 2.0       # deeper setbacks only lengthen the reheat of a screed floor
STALL_MIN_MINUTES = 240     # "heats, but the room does not get warmer" – a floor needs hours


def feedforward(target: float, outdoor: Optional[float], a: Optional[float] = None,
                b: Optional[float] = None) -> float:
    """Heat share (%) that holds `target` at `outdoor` in steady state."""
    if outdoor is None:
        return 0.0
    if a and b and a > 0 and b > 0:
        return max(0.0, min(100.0, a * (target - outdoor) / b * 100.0))
    span = max(1.0, target - DESIGN_OUTDOOR)
    return max(0.0, min(1.0, (target - outdoor) / span)) * FALLBACK_SHARE * 100.0


def controller_step(state: Optional[dict], target: float, temp: Optional[float], ff: float,
                    now: float) -> tuple:
    """One PI step around the feed-forward. Returns (duty %, new state)."""
    st = dict(state or {})
    last = st.get("t")
    dt_h = 0.0 if last is None else max(0.0, min(MAX_DT_H, (now - last) / 3600.0))
    if st.get("off_since") is not None and now - st["off_since"] >= IDLE_RESET_H * 3600:
        st["i"] = 0.0
    st["t"] = now
    st["off_since"] = None
    if temp is None:            # no room temperature: run on the feed-forward alone
        return round(ff, 1), st
    err = target - temp
    i = float(st.get("i", 0.0))
    raw = ff + KP * err + i
    # integrate only while it can still help (no wind-up against a saturated output)
    if (raw < 100.0 or err < 0) and (raw > 0.0 or err > 0):
        i = max(I_MIN, min(I_MAX, i + KI * err * dt_h))
    st["i"] = i
    if err >= FAR_BELOW_K:
        duty = 100.0
    elif err <= -FAR_ABOVE_K:
        duty = 0.0
    else:
        duty = max(0.0, min(100.0, ff + KP * err + i))
    return round(duty, 1), st


def controller_idle(state: Optional[dict], now: float) -> dict:
    """Heating not allowed (window, off, summer …): remember since when."""
    st = dict(state or {})
    if st.get("off_since") is None:
        st["off_since"] = now
    st["t"] = None
    return st


def phase_offset(room_id: str, cycle_s: float) -> float:
    """Spread the rooms over the cycle, so actuators do not all open in the same minute."""
    return float(zlib.crc32(room_id.encode()) % max(1, int(cycle_s)))


def _grid_end(now: float, cycle_s: float, phase_s: float) -> float:
    return phase_s + (int((now - phase_s) // cycle_s) + 1) * cycle_s


def pwm_step(state: Optional[dict], duty: float, now: float, cycle_s: float,
             min_on_s: float = MIN_ON_MIN * 60, min_off_s: float = MIN_OFF_MIN * 60,
             phase_s: float = 0.0) -> tuple:
    """Time-proportional switching on a fixed grid per room (cycle_s, offset phase_s).
    Returns (actuator open?, new state).

    A room that was idle starts at once with a shortened first cycle up to the next grid
    point, so it neither waits a whole cycle nor loses its place in the house's rhythm.
    Pulses shorter than min_on_s are carried over; a shut actuator stays shut min_off_s."""
    st = dict(state or {})
    duty = max(0.0, min(100.0, float(duty or 0.0)))
    idle = st.get("idle", True)
    off_at = st.get("off_at")
    rested = off_at is None or now - off_at >= min_off_s
    if st.get("end") is None or now >= st["end"] or (idle and duty > 0 and rested):
        end = _grid_end(now, cycle_s, phase_s)
        if end - now < min_on_s + min_off_s:
            end += cycle_s                      # a very short first cycle joins the next one
        length = end - now
        carry = float(st.get("carry", 0.0)) if duty > 0 else 0.0
        want = duty / 100.0 * length + carry
        if duty <= 0 or want < min_on_s:
            on_s, carry = 0.0, (want if duty > 0 else 0.0)
        elif want > length - min_off_s:
            on_s, carry = length, max(-min_off_s, want - length)
        else:
            on_s, carry = want, 0.0
        was_on = bool(st.get("on"))
        start = now
        if not rested and not was_on:
            start = off_at + min_off_s          # just shut: open after its rest at the earliest
            on_s = min(on_s, max(0.0, end - start))
        st = {"start": start, "end": end, "on_s": on_s, "carry": carry, "idle": duty <= 0,
              "off_at": off_at, "on": was_on}
    since = now - st["start"]
    length = st["end"] - st["start"]
    on_s = float(st["on_s"])
    if duty <= 0:
        st["carry"], st["idle"] = 0.0, True
        if since < 0:
            on_s = 0.0
        elif since < on_s:
            on_s = max(since, min(on_s, min_on_s))   # shut now, but let a fresh pulse finish
    elif 0 <= since < on_s:
        # in the on-phase: a higher duty extends it (warm-up starts without waiting a cycle)
        on_s = max(on_s, min(length, duty / 100.0 * length))
    st["on_s"] = on_s
    is_on = 0 <= since < on_s
    if st.get("on") and not is_on:
        st["off_at"] = now
    st["on"] = is_on
    return is_on, st


def protect_step(active: bool, floor_temp: Optional[float], limit: Optional[float]) -> bool:
    """Estrich-Schutz with hysteresis. No reading → no protection decision (False)."""
    if floor_temp is None or not limit or limit <= 0:
        return False
    if floor_temp >= limit:
        return True
    return bool(active) and floor_temp > limit - PROTECT_HYSTERESIS_K


def actuator_command(domain: str, open_: bool, inverted: bool = False) -> tuple:
    """(service domain, service) that opens/shuts an actuator. `inverted` = normally-open
    actuator (stromlos offen): power on closes it."""
    energise = (not open_) if inverted else open_
    if domain == "valve":
        return "valve", ("open_valve" if open_ else "close_valve")
    return ("homeassistant" if domain not in ("switch", "input_boolean") else domain,
            "turn_on" if energise else "turn_off")


def actuator_is_open(domain: str, state: Optional[str], inverted: bool = False) -> Optional[bool]:
    """Is the actuator open, read from its entity state? None = unknown/unavailable."""
    if state in (None, "unknown", "unavailable"):
        return None
    if domain == "valve":
        if state in ("open", "opening"):
            return True
        if state in ("closed", "closing"):
            return False
        return None
    if state not in ("on", "off"):
        return None
    on = state == "on"
    return (not on) if inverted else on
