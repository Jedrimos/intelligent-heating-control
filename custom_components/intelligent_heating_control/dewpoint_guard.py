"""Dew-point guard for rarely used rooms ("Nebenraum-Modus", v2.8) – HA-free, unit-tested.

A room gets wet windows / mould not because it is "cold" but because its coldest surface
(usually the glass edge and the window frame) drops below the dew point of the room air.
That surface temperature follows from inside and outside temperature and the temperature
factor fRsi of the window (DIN 4108-2 uses the same factor for walls):

    T_surface = T_out + fRsi * (T_in - T_out)

Warming the air does not change its dew point (same water content), so the room
temperature that keeps the coldest spot `margin` above the dew point is

    T_needed = T_out + (T_dew + margin - T_out) / fRsi

The guard therefore heats exactly as much as needed instead of a fixed 17 °C - and lets a
room stay cooler while the air is dry.
"""
from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple

# coldest-spot temperature factor (glass edge / frame), conservative values
GLAZING_FACTORS = {
    "triple": 0.75,        # 3-fach-Verglasung, warme Kante
    "double": 0.60,        # 2-fach-Wärmeschutzglas (ab ca. 1995)
    "old_double": 0.45,    # alte 2-fach-Isolierverglasung, Alu-Randverbund
    "single": 0.30,        # Einfachglas
}
DEFAULT_GLAZING = "double"
MARGIN_K = 1.0             # keep the coldest spot at least 1 K above the dew point
MAX_RAISE_K = 2.5          # never raise the room more than this above its normal target
VENTILATE_GRACE_MIN = 30   # "Lüften vor Heizen": wait this long for someone to air the room
DRYING_MINUTES = 30        # after a shower: heat this long to dry the room
DRYING_RAISE_K = 1.5       # ... by this much (capped at the comfort temperature)
SHOWER_RISE = 8.0          # % RH within SHOWER_WINDOW_MIN = someone is showering
SHOWER_WINDOW_MIN = 10.0
SHOWER_MIN_RH = 65.0


def dew_point(temp: float, rh: float) -> float:
    """Magnus formula (°C)."""
    rh = min(100.0, max(1.0, rh))
    a, b = 17.62, 243.12
    g = math.log(rh / 100.0) + a * temp / (b + temp)
    return b * g / (a - g)


def surface_temp(t_in: float, t_out: float, glazing: str = DEFAULT_GLAZING) -> float:
    f = GLAZING_FACTORS.get(glazing, GLAZING_FACTORS[DEFAULT_GLAZING])
    return t_out + f * (t_in - t_out)


def evaluate(t_in: Optional[float], rh: Optional[float], t_out: Optional[float],
             glazing: str = DEFAULT_GLAZING, margin: float = MARGIN_K) -> Optional[dict]:
    """Current state: surface temp, dew point, margin, room temp needed. None without data
    or when it is not colder outside than inside (no condensation on the inside then)."""
    if t_in is None or rh is None or t_out is None or t_out >= t_in:
        return None
    f = GLAZING_FACTORS.get(glazing, GLAZING_FACTORS[DEFAULT_GLAZING])
    td = dew_point(t_in, rh)
    ts = surface_temp(t_in, t_out, glazing)
    needed = t_out + (td + margin - t_out) / f
    gap = ts - td
    status = "ok" if gap >= margin else ("risk" if gap >= 0 else "wet")
    return {"surface_temp": round(ts, 1), "dew_point": round(td, 1), "margin": round(gap, 1),
            "needed_temp": round(needed, 1), "status": status}


def guard_target(target: float, info: Optional[dict], max_raise: float = MAX_RAISE_K) -> float:
    """Target raised just enough for the coldest spot to stay dry (capped)."""
    if not info or info["status"] == "ok":
        return target
    return round(max(target, min(info["needed_temp"], target + max_raise)), 1)


def detect_shower(samples: Sequence[Tuple[float, float]], now: float) -> bool:
    """samples = [(timestamp_s, rh)]; a fast humidity rise to a high level = shower."""
    recent = [(t, h) for t, h in samples if now - t <= SHOWER_WINDOW_MIN * 60]
    if len(recent) < 2:
        return False
    low = min(h for _, h in recent)
    last = recent[-1][1]
    return last >= SHOWER_MIN_RH and last - low >= SHOWER_RISE


def step(state: Optional[dict], info: Optional[dict], now: float, *, can_ventilate: bool,
         sleeping: bool, ventilate_first: bool, window_open: bool,
         accumulated: bool = True) -> Tuple[dict, str]:
    """Decide what to do this cycle. Returns (new_state, action) where action is
    ok | ventilate (reminder, wait) | heat | sleep_wait (only remember, act after sleep)."""
    st = dict(state or {})
    if window_open:
        st.pop("risk_since", None)          # someone is airing - start over afterwards
        return st, "ok"
    if not info or info["status"] == "ok":
        st.pop("risk_since", None)
        if st.pop("pending_after_sleep", False) and not sleeping:
            return st, "ok"
        return st, "ok"
    if sleeping:
        st["pending_after_sleep"] = True
        return st, "sleep_wait"
    if st.pop("pending_after_sleep", False):
        st["risk_since"] = now              # sleep over: remind to air first
    st.setdefault("risk_since", now)
    if ventilate_first and can_ventilate and info["status"] != "wet" \
            and now - st["risk_since"] < VENTILATE_GRACE_MIN * 60:
        return st, "ventilate"
    # v2.8: a margin that is merely tight (not yet wet) only matters when the surface has
    # been humid for long (mould index, VTT) - otherwise keep reminding, don't heat
    if info["status"] != "wet" and not accumulated and can_ventilate:
        return st, "ventilate"
    return st, "heat"
