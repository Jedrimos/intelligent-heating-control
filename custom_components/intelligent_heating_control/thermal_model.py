"""Per-room grey-box thermal model (1R1C) learned online (v2.8) – HA-free, unit-tested.

    dT/dt = a·(T_out − T) + b·u + c·S

T room temperature, u heating share (0..1, valve opening or "heating"), S solar proxy
(0..1). a = 1/tau (loss), b = heating gain (K/h at full heat), c = solar gain (K/h).
Estimated with recursive least squares and a forgetting factor; used to predict the room
temperature and the warm-up time (optimum start), and as the time constant for the
setback advisor. Simple RC models perform almost as well as complex ones for predictive
control (IBPSA 2025, Energy & Buildings 2025).
"""
from __future__ import annotations

import math
from typing import List, Optional

FORGET = 0.995
MIN_SAMPLES = 36            # ≈ 6 h at one sample per 10 min
SAMPLE_MINUTES = 10


def new_state() -> dict:
    return {"theta": [0.02, 1.0, 0.5], "P": [[100.0, 0, 0], [0, 100.0, 0], [0, 0, 100.0]],
            "n": 0, "err2": 0.0}


def update(state: Optional[dict], t: float, t_next: float, t_out: float, u: float, s: float,
           hours: float) -> dict:
    """One RLS step from a sample pair (t → t_next over `hours`)."""
    st = state or new_state()
    if hours <= 0:
        return st
    y = (t_next - t) / hours
    x = [t_out - t, max(0.0, min(1.0, u)), max(0.0, min(1.0, s))]
    th, P = st["theta"], st["P"]
    Px = [sum(P[i][j] * x[j] for j in range(3)) for i in range(3)]
    denom = FORGET + sum(x[i] * Px[i] for i in range(3))
    k = [v / denom for v in Px]
    err = y - sum(th[i] * x[i] for i in range(3))
    th = [th[i] + k[i] * err for i in range(3)]
    P = [[(P[i][j] - k[i] * Px[j]) / FORGET for j in range(3)] for i in range(3)]
    # physical bounds: losses 0.002..0.5 /h (tau 2..500 h), no negative gains
    th = [min(0.5, max(0.002, th[0])), min(20.0, max(0.0, th[1])), min(10.0, max(0.0, th[2]))]
    n = st["n"] + 1
    err2 = st["err2"] + (err * err - st["err2"]) / min(n, 200)
    return {"theta": [round(v, 6) for v in th], "P": [[round(v, 8) for v in row] for row in P],
            "n": n, "err2": round(err2, 6)}


def ready(state: Optional[dict]) -> bool:
    return bool(state) and state.get("n", 0) >= MIN_SAMPLES


def params(state: Optional[dict]) -> Optional[dict]:
    if not ready(state):
        return None
    a, b, c = state["theta"]
    return {"tau_h": round(1 / a, 1), "heat_gain_kh": round(b, 2), "solar_gain_kh": round(c, 2),
            "rmse_kh": round(math.sqrt(max(0.0, state["err2"])), 3), "samples": state["n"]}


def predict(state: dict, t: float, t_out: float, u: float, s: float, hours: float) -> float:
    a, b, c = state["theta"]
    t_inf = t_out + (b * u + c * s) / a
    return round(t_inf + (t - t_inf) * math.exp(-a * hours), 1)


def warmup_minutes(state: Optional[dict], t: float, target: float, t_out: float) -> Optional[float]:
    """Minutes at full heat from t to target, None if unreachable / not learned."""
    if not ready(state) or target <= t:
        return 0.0 if ready(state) else None
    a, b, _ = state["theta"]
    t_inf = t_out + b / a
    if t_inf <= target + 0.2:
        return None
    return round(60 / a * math.log((t_inf - t) / (t_inf - target)), 0)


def forecast(state: dict, t: float, t_out: float, u: float, s: float, hours: List[float]) -> List[float]:
    return [predict(state, t, t_out, u, s, h) for h in hours]
