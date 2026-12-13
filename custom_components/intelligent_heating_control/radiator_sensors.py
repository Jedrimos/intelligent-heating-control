"""v3.0.0 – Vor-/Rücklauffühler am Heizkörper (clamp-on sensors) – HA-free, unit-tested.

With the flow and the return temperature measured at a room's radiator, IHC no longer has
to guess the water temperatures:

* Output: the EN 442 output factor of the measured flow/return/room temperatures is the
  radiator's real output relative to its rating (75/65/20). It feeds the RC model (and so
  the heat check and optimum start) and the consumption estimate.
* Hydraulic balance: in a balanced system every radiator cools the water by a similar
  amount (the spread). A radiator with a much larger spread gets too little water – it
  cools a trickle down a lot; one with a tiny spread gets far more than it needs and
  "steals" water from the others. Measured, this replaces the estimate from the valve
  position (hydraulics.py).
* Condensing boilers only condense with the return below about 55 °C; heat pumps want a
  small spread.

Hints only – IHC never changes the hydraulics or the heat source.
"""
from __future__ import annotations

from statistics import median
from typing import Optional

from .heat_output import output_factor

MIN_HOT = 5.0            # K: flow at least this much above the room = the radiator heats
MIN_SAMPLES = 120        # heating minutes (one sample per minute) before a room counts
EMA_ALPHA = 1.0 / 120.0  # about two heating hours of memory
TOO_LITTLE_FACTOR = 1.6  # spread this many times the reference …
TOO_LITTLE_EXTRA = 6.0   # … and at least this many K above it = too little water
TOO_MUCH_FACTOR = 0.5    # spread at most half the reference …
TOO_MUCH_MAX = 4.0       # … and at most this many K = far more water than needed
RETURN_HOT = 55.0        # °C: above this a condensing boiler hardly condenses
HP_SPREAD_MAX = 8.0      # K: a heat pump wants a small spread
CONDENSING = ("gas", "oil")


def _num(v) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None   # NaN → None


def plausible(flow, ret) -> bool:
    """Both readings are numbers in a water range and the return is not clearly hotter."""
    f, r = _num(flow), _num(ret)
    return f is not None and r is not None and 5.0 <= f <= 95.0 and 5.0 <= r <= 95.0 and f >= r - 1.5


def is_heating(flow, room) -> bool:
    f, t = _num(flow), _num(room)
    return f is not None and t is not None and f - t >= MIN_HOT


def full_open_return(flow: float, design_flow: float, spread: float) -> float:
    """Return temperature a fully open radiator would have at this flow (same estimate the
    whole-house model uses: the design spread, smaller at low flow temperatures)."""
    share = max(0.3, (flow - 20.0) / max(1.0, design_flow - 20.0))
    return flow - spread * min(1.0, share)


def measured_output(flow, ret, room, design_flow: float, spread: float) -> Optional[dict]:
    """{u, factor, measured_factor} from the measured temperatures, None if implausible.

    measured_factor: the radiator's output now, relative to its rating.
    factor: what it would give fully open at this flow (the same unit as the estimated
    factor of rooms without sensors), u = measured / factor (0…1, the heat output share).
    In the heat check the reference cancels out: only the measured output counts.
    """
    if not plausible(flow, ret) or _num(room) is None:
        return None
    f, r, t = float(flow), float(ret), float(room)
    meas = output_factor(f, r, t) if f - t > 0.5 else 0.0
    ref = output_factor(f, full_open_return(f, design_flow, spread), t)
    if ref <= 0 or not is_heating(f, t):
        return {"u": 0.0, "factor": ref, "measured_factor": round(meas, 4)}
    return {"u": round(max(0.0, min(1.0, meas / ref)), 4), "factor": ref, "measured_factor": round(meas, 4)}


def update_stats(stats: Optional[dict], flow, ret, room) -> Optional[dict]:
    """Running averages of spread, flow and return while the radiator heats (once a minute)."""
    if not plausible(flow, ret) or not is_heating(flow, room):
        return stats
    f, r = float(flow), float(ret)
    s = dict(stats or {"spread": round(f - r, 2), "flow": round(f, 2), "ret": round(r, 2), "n": 0})
    for key, val in (("spread", f - r), ("flow", f), ("ret", r)):
        s[key] = round(s[key] + (val - s[key]) * EMA_ALPHA * (4 if s["n"] < 30 else 1), 2)
    s["n"] = int(s.get("n", 0)) + 1
    return s


def hints(stats: dict, design_spread: float, system: str) -> dict:
    """stats: {room_id: update_stats()} → {room_id: {"hint", "return_hot", "hp_spread",
    "spread", "reference"}} for every room with enough data. hint: "too_little" |
    "too_much" | None. The reference is the median spread of the measured rooms (two or
    more), else the heat source's design spread."""
    ok = {rid: s for rid, s in (stats or {}).items() if s and s.get("n", 0) >= MIN_SAMPLES}
    if not ok:
        return {}
    ref = median(s["spread"] for s in ok.values()) if len(ok) >= 2 else float(design_spread)
    out = {}
    for rid, s in ok.items():
        sp = float(s["spread"])
        hint = None
        if sp >= max(ref * TOO_LITTLE_FACTOR, ref + TOO_LITTLE_EXTRA):
            hint = "too_little"
        elif sp <= min(ref * TOO_MUCH_FACTOR, TOO_MUCH_MAX):
            hint = "too_much"
        out[rid] = {
            "hint": hint,
            "return_hot": system in CONDENSING and float(s.get("ret", 0)) >= RETURN_HOT,
            "hp_spread": system == "heatpump" and sp > HP_SPREAD_MAX,
            "spread": round(sp, 1),
            "flow": round(float(s.get("flow", 0)), 1),
            "ret": round(float(s.get("ret", 0)), 1),
            "reference": round(ref, 1),
            "hours": round(s.get("n", 0) / 60, 1),
        }
    return out
