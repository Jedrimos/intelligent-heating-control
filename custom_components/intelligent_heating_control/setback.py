"""Setback advisor (v2.8) – HA-free, unit-tested.

How deep should a room be lowered at night / while away? A room only cools as far as its
time constant allows: drop = (T_in - T_out) * (1 - exp(-hours / tau)). Setting the eco
target lower than that achieves nothing except a longer reheat. Heavy rooms (large tau)
save little; heat pumps lose efficiency when they must reheat fast (higher flow
temperature), so their setback is capped at 2 K (literature: setbacks of 5 °F or more can
increase heat-pump consumption).
"""
from __future__ import annotations

import math
from typing import Optional

HEAT_PUMP_CAP_K = 2.0
HEAVY_TAU_H = 60.0


def advise(tau_hours: Optional[float], t_in: float, t_out: Optional[float], setback_hours: float,
           configured_depth: float, heating_system: str = "gas") -> Optional[dict]:
    if not tau_hours or tau_hours <= 0 or t_out is None or t_in <= t_out or setback_hours <= 0:
        return None
    drop = (t_in - t_out) * (1 - math.exp(-setback_hours / tau_hours))
    useful = min(configured_depth, drop)
    heat_pump = heating_system in ("heatpump", "heat_pump")
    if heat_pump:
        useful = min(useful, HEAT_PUMP_CAP_K)
    # saved share of the period's heat loss: mean temperature reduction over the period
    mean_red = useful * (1 - tau_hours / setback_hours * (1 - math.exp(-setback_hours / tau_hours)))
    saving_pct = max(0.0, mean_red / (t_in - t_out) * setback_hours / 24 * 100)
    if heat_pump:
        note = "heatpump"
    elif tau_hours >= HEAVY_TAU_H:
        note = "heavy"
    elif configured_depth > drop + 0.5:
        note = "too_deep"
    else:
        note = "ok"
    return {"tau_h": round(tau_hours, 1), "night_drop_k": round(drop, 1),
            "recommended_k": round(useful * 2) / 2, "saving_pct": round(saving_pct, 1), "note": note}
