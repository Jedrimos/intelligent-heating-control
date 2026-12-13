"""v3.0.0 – Vorausschauendes Heizen nach Strompreis – HA-free, unit-tested.

The hourly price logic (climate_adjustments._get_price_forecast_offset) reacts to the
current hour only: in an expensive hour it lowers every room by the eco offset, so the
heating stays off until the room has cooled that far – and if the expensive stretch is
long, it heats again at the expensive price.

This planner looks ahead: when an expensive stretch starts soon, each room is warmed up
a little beforehand – exactly enough that, with the heating off during the stretch, it
still ends no colder than the expensive-hour setpoint (target − eco offset). How fast a
room cools and warms comes from its learned RC model (thermal_model.py); without one a
cautious fallback is used (time constant 30 h, start 2 h before).

Prices: today's list (24 hourly or 96 quarter-hourly values, Tibber / Nordpool) and,
when published, tomorrow's from the matching attribute ("today_prices" →
"tomorrow_prices", "today" → "tomorrow", "raw_today" → "raw_tomorrow").
"""
from __future__ import annotations

import math
from typing import List, Optional

EXPENSIVE = 1.3          # ≥ 30 % above the average = expensive (same as the hourly logic)
HORIZON_H = 12.0         # look this far ahead
MIN_BLOCK_H = 1.0        # shorter expensive stretches are not worth storing heat for
MIN_GAIN = 1.15          # the stretch must cost at least 15 % more than heating now
FALLBACK_TAU_H = 30.0    # without a learned model: a typical room
FALLBACK_LEAD_H = 2.0
MAX_LEAD_H = 6.0
LEAD_MARGIN_H = 0.25


def tomorrow_attribute(attr: str) -> str:
    """The attribute holding tomorrow's prices for a 'today' attribute name."""
    attr = attr or "today_prices"
    return attr.replace("today", "tomorrow") if "today" in attr else "tomorrow_prices"


def slots_ahead(today: List[float], tomorrow: Optional[List[float]], now_minutes: float,
                horizon_h: float = HORIZON_H) -> list:
    """[(start_h, end_h, price, day_avg)] relative to now, beginning with the current slot
    (its start is ≤ 0), up to the horizon. Tomorrow's prices are appended when known.
    day_avg is the average of that slot's own day – the hourly logic judges each hour
    against it, so the planner calls exactly those hours expensive."""
    out = []
    if not today:
        return out
    now_h = now_minutes / 60.0
    step = 24.0 / len(today)
    avg_today = sum(today) / len(today)
    cur = min(len(today) - 1, int(now_h / step))
    for i in range(cur, len(today)):
        start = i * step - now_h
        if start >= horizon_h:
            return out
        out.append((round(start, 4), round(start + step, 4), float(today[i]), avg_today))
    if tomorrow:
        step_t = 24.0 / len(tomorrow)
        avg_tomorrow = sum(tomorrow) / len(tomorrow)
        base = 24.0 - now_h
        for j, price in enumerate(tomorrow):
            start = base + j * step_t
            if start >= horizon_h:
                break
            out.append((round(start, 4), round(start + step_t, 4), float(price), avg_tomorrow))
    return out


def next_expensive_block(slots: list) -> Optional[dict]:
    """The first contiguous stretch with price ≥ day average × EXPENSIVE: {start_h, end_h,
    hours, price} (price = its average). start_h ≤ 0 means we are in it right now."""
    if not slots:
        return None
    block = None
    for start, end, price, day_avg in slots:
        if day_avg > 0 and price >= day_avg * EXPENSIVE:
            if block is None:
                block = {"start_h": start, "end_h": end, "prices": [price]}
            elif abs(start - block["end_h"]) < 1e-6:
                block["end_h"] = end
                block["prices"].append(price)
        elif block is not None:
            break
    if block is None:
        return None
    hours = block["end_h"] - max(0.0, block["start_h"])
    return {"start_h": round(block["start_h"], 2), "end_h": round(block["end_h"], 2), "hours": round(hours, 2),
            "price": round(sum(block["prices"]) / len(block["prices"]), 4)}


def needed_boost(a: float, t_out: float, target: float, drop: float, hours: float) -> float:
    """K above the target at the start of the stretch so that, with no heating for `hours`,
    the room still ends at ≥ target − drop (1R1C cooling: T(t) = T_out + (T0 − T_out)·e^(−a·t))."""
    if hours <= 0 or a <= 0 or target - drop <= t_out:
        return 0.0
    need = t_out + (target - drop - t_out) * math.exp(a * hours)
    return max(0.0, need - target)


def lead_hours(a: float, b: Optional[float], t_out: float, target: float, boost: float) -> float:
    """Hours before the stretch to start: warm-up at full heat from the target to target +
    boost (RC model), else the fallback."""
    if boost <= 0:
        return 0.0
    if not b or b <= 0 or a <= 0:
        return FALLBACK_LEAD_H
    t_inf = t_out + b / a
    if t_inf <= target + boost + 0.2:
        return MAX_LEAD_H
    hours = math.log((t_inf - target) / (t_inf - target - boost)) / a
    return min(MAX_LEAD_H, hours + LEAD_MARGIN_H)


def plan_room(slots: list, model_theta: Optional[list], t_out: Optional[float],
              target: float, drop: float, max_boost: float) -> dict:
    """What one room should do now. {"boost": K (0 = nothing), "phase": None | "waiting" |
    "preheat" | "expensive", "block": next_expensive_block(), "lead_h", "learned"}."""
    result = {"boost": 0.0, "phase": None, "block": None, "lead_h": 0.0, "learned": bool(model_theta)}
    block = next_expensive_block(slots)
    if block is None or t_out is None or max_boost <= 0:
        return result
    result["block"] = block
    if block["start_h"] <= 0:
        result["phase"] = "expensive"        # the hourly logic lowers the setpoint now
        return result
    current_price = slots[0][2]
    if block["hours"] < MIN_BLOCK_H or block["price"] < current_price * MIN_GAIN:
        return result
    if model_theta:
        a, b = float(model_theta[0]), float(model_theta[1])
    else:
        a, b = 1.0 / FALLBACK_TAU_H, None
    boost = min(max_boost, needed_boost(a, t_out, target, drop, block["hours"]))
    if boost < 0.25:
        return result
    boost = min(max_boost, round(boost * 2) / 2 if boost >= 0.5 else 0.5)   # half-degree steps like the TRVs
    lead = lead_hours(a, b, t_out, target, boost)
    result["lead_h"] = round(lead, 2)
    if block["start_h"] > lead:
        result["phase"] = "waiting"
        return result
    result["phase"] = "preheat"
    result["boost"] = boost
    return result


def is_dimmed(state: Optional[str]) -> bool:
    """§14a EnWG: the grid operator's control signal (relay → binary_sensor/input_boolean)."""
    return str(state or "").strip().lower() in ("on", "true", "1", "dimmed", "active", "aktiv")
