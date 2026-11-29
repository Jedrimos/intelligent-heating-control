"""Indoor comfort physics (v2.8) – HA-free, unit-tested.

* Operative temperature (ISO 7730 / EN 16798): what people feel is roughly the mean of air
  temperature and mean radiant temperature. Cold walls and windows make a room feel colder
  than the thermometer says - that matters far more indoors than humidity.
* Humidity has only a small effect at 17-24 °C (PMV: roughly 0.1 K per 10 % RH), applied
  only for dry air.
* Surface humidity at the coldest wall spot (DIN 4108-2: fRsi >= 0.70) and a simplified,
  duration-based mould index after the Finnish VTT model: growth needs surface RH above
  ~80 % for a long time; short humid spells followed by dry periods do no harm.
* EN 16798 running mean outdoor temperature (alpha 0.8, daily means).
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

# centre-of-glass / wall temperature factors per glazing type (the wall factor assumes the
# insulation standard that usually goes with that glazing)
WINDOW_FACTORS = {"triple": 0.92, "double": 0.85, "old_double": 0.75, "single": 0.55}
WALL_FACTORS = {"triple": 0.95, "double": 0.91, "old_double": 0.86, "single": 0.80}
WINDOW_SHARE = 0.15          # share of the radiant view that is window
CORNER_FRSI = 0.70           # DIN 4108-2 minimum at thermal bridges / corners
RH_CRIT = 80.0
GROWTH_PER_H = 0.006         # ≈ 1 index point per week at 90 % surface RH
DECLINE_PER_H = 0.002        # VTT: decline is several times slower than growth
MOULD_MAX = 6.0
RUNNING_MEAN_ALPHA = 0.8


def mean_radiant(t_air: float, t_out: Optional[float], glazing: str = "double") -> float:
    if t_out is None or t_out >= t_air:
        return t_air
    fw = WINDOW_FACTORS.get(glazing, WINDOW_FACTORS["double"])
    fl = WALL_FACTORS.get(glazing, WALL_FACTORS["double"])
    window = t_out + fw * (t_air - t_out)
    wall = t_out + fl * (t_air - t_out)
    return WINDOW_SHARE * window + (1 - WINDOW_SHARE) * wall


def operative(t_air: float, t_out: Optional[float], glazing: str = "double") -> float:
    return round((t_air + mean_radiant(t_air, t_out, glazing)) / 2.0, 1)


def humidity_term(rh: Optional[float]) -> float:
    """Extra cooling sensation of dry air (K, >= 0)."""
    if rh is None or rh >= 40:
        return 0.0
    return round(min(0.3, (40 - rh) / 10 * 0.1), 2)


def felt(t_air: float, t_out: Optional[float], rh: Optional[float], glazing: str = "double") -> float:
    return round(operative(t_air, t_out, glazing) - humidity_term(rh), 1)


def comfort_boost(t_air: float, t_out: Optional[float], rh: Optional[float], glazing: str,
                  max_boost: float) -> float:
    """How much warmer the air must be so that it feels like the thermometer reading."""
    deficit = t_air - felt(t_air, t_out, rh, glazing)
    return round(max(0.0, min(max_boost, deficit)), 2)


def _psat(t: float) -> float:
    return 6.112 * math.exp(17.62 * t / (243.12 + t))


def surface_rh(t_air: float, rh: float, t_out: Optional[float], frsi: float = CORNER_FRSI) -> float:
    """Relative humidity right at a cold surface (corner / thermal bridge)."""
    if t_out is None or t_out >= t_air:
        return rh
    ts = t_out + frsi * (t_air - t_out)
    return round(min(100.0, rh * _psat(t_air) / _psat(ts)), 1)


def mould_step(index: float, rh_surface: Optional[float], t_surface_ok: bool, hours: float) -> float:
    """Advance the mould index by `hours`."""
    index = index or 0.0
    if rh_surface is None or hours <= 0:
        return index
    if t_surface_ok and rh_surface >= RH_CRIT:
        index += hours * GROWTH_PER_H * max(0.2, (rh_surface - 78.0) / 12.0)
    else:
        index -= hours * DECLINE_PER_H
    return round(min(MOULD_MAX, max(0.0, index)), 4)


def mould_level(index: float) -> str:
    if index >= 1.0:
        return "risk"
    if index >= 0.3:
        return "watch"
    return "ok"


def running_mean(daily_means: Sequence[float], alpha: float = RUNNING_MEAN_ALPHA) -> Optional[float]:
    """EN 16798 exponentially weighted running mean of daily mean outdoor temperatures
    (oldest first)."""
    vals = [v for v in daily_means if v is not None]
    if not vals:
        return None
    rm = vals[0]
    for v in vals[1:]:
        rm = (1 - alpha) * v + alpha * rm
    return round(rm, 1)
