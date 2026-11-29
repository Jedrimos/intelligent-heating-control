import math

import pytest

from custom_components.intelligent_heating_control import comfort_physics as cp
from custom_components.intelligent_heating_control import setback, thermal_model as tm


def test_operative_temperature_cold_walls():
    # mild day: hardly any difference; cold day + old windows: noticeably colder
    assert cp.operative(21.0, 12.0, "triple") == pytest.approx(20.8, abs=0.15)
    assert cp.operative(21.0, -10.0, "old_double") < 19.5
    assert cp.operative(21.0, 25.0) == 21.0                      # warmer outside: no correction
    # humidity only matters a little and only for dry air (PMV)
    assert cp.humidity_term(52) == 0 and cp.humidity_term(20) == pytest.approx(0.2)
    # the living room example (17.5 °C, 52 %, -3 °C, double): small boost, not 0.6 from humidity
    assert cp.comfort_boost(17.5, -3.0, 52, "double", 1.5) == pytest.approx(1.0, abs=0.35)
    assert cp.comfort_boost(21.0, 15.0, 52, "triple", 1.5) < 0.4


def test_surface_rh_and_mould_index():
    # DIN 4108-2 design case: fRsi 0.70 keeps the corner at <= 80 % for 20 °C / 50 % / -5 °C
    assert cp.surface_rh(20.0, 50.0, -5.0) == pytest.approx(80.6, abs=1.0)
    assert cp.surface_rh(20.0, 60.0, -5.0) > 90
    idx = 0.0
    for _ in range(24 * 7):
        idx = cp.mould_step(idx, 90.0, True, 1.0)
    assert idx == pytest.approx(1.0, abs=0.1)                   # ~1 point per week at 90 %
    assert cp.mould_level(idx) == "risk"
    # a short humid spell followed by dry days decays again
    idx2 = cp.mould_step(0.0, 95.0, True, 2.0)
    for _ in range(48):
        idx2 = cp.mould_step(idx2, 60.0, True, 1.0)
    assert idx2 == 0.0


def test_running_mean_en16798():
    assert cp.running_mean([5, 5, 5]) == 5
    rm = cp.running_mean([10, 10, 10, 0])                       # one cold day moves it only a bit
    assert rm == pytest.approx(8.0)
    assert cp.running_mean([]) is None


def test_setback_advisor():
    light = setback.advise(15, 20, 0, 8, 4, "gas")
    assert light["night_drop_k"] > 8 and light["recommended_k"] == 4 and light["note"] == "ok"
    heavy = setback.advise(80, 20, 0, 8, 4, "gas")
    assert heavy["night_drop_k"] < 2.0 and heavy["recommended_k"] <= 2.0 and heavy["note"] == "heavy"
    assert heavy["saving_pct"] < light["saving_pct"]
    hp = setback.advise(15, 20, 0, 8, 4, "heatpump")
    assert hp["recommended_k"] == 2.0 and hp["note"] == "heatpump"
    assert setback.advise(None, 20, 0, 8, 4) is None


def test_thermal_model_learns_simulated_room():
    a, b, c = 1 / 30.0, 3.0, 1.0                                # tau 30 h, 3 K/h heating, 1 K/h sun
    st, t, dt = None, 18.0, 1 / 6
    for i in range(600):
        u = 1.0 if (i // 18) % 2 == 0 else 0.0
        s = max(0.0, math.sin(i / 144 * 2 * math.pi))
        t_out = 2.0 + 3 * math.sin(i / 144 * 2 * math.pi)
        t_next = t + dt * (a * (t_out - t) + b * u + c * s)
        st = tm.update(st, t, t_next, t_out, u, s, dt)
        t = t_next
    p = tm.params(st)
    assert p["tau_h"] == pytest.approx(30, rel=0.15)
    assert p["heat_gain_kh"] == pytest.approx(3.0, rel=0.1)
    mins = tm.warmup_minutes(st, 18.0, 21.0, 2.0)
    assert 50 < mins < 90
    assert tm.predict(st, 20.0, 0.0, 0.0, 0.0, 3) < 20.0
    assert tm.params(tm.new_state()) is None
