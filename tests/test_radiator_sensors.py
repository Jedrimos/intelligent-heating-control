"""v3.0.0 – Vor-/Rücklauffühler am Heizkörper (radiator_sensors.py)."""
import pytest

from custom_components.intelligent_heating_control import radiator_sensors as rs
from custom_components.intelligent_heating_control.heat_output import output_factor


def test_plausible_and_heating():
    assert rs.plausible(55, 45) and rs.plausible("40.5", "41.0")   # small sensor error is fine
    assert not rs.plausible(45, 55)            # return clearly hotter: swapped sensors
    assert not rs.plausible(None, 40) and not rs.plausible("unknown", 40)
    assert not rs.plausible(120, 40) and not rs.plausible(40, 2)
    assert rs.is_heating(30, 21) and not rs.is_heating(24, 21)


def test_measured_output_rated_point_and_reference():
    # 75/65/20 is the rating: measured factor 1.0
    m = rs.measured_output(75, 65, 20, design_flow=75, spread=10)
    assert m["measured_factor"] == pytest.approx(1.0, abs=0.01)
    assert m["u"] == pytest.approx(1.0, abs=0.01)       # fully open at the design spread
    # a throttled radiator (return much colder) gives less heat than fully open
    m = rs.measured_output(55, 35, 20, design_flow=60, spread=10)
    full = output_factor(55, rs.full_open_return(55, 60, 10), 20)
    assert m["factor"] == pytest.approx(full)
    assert 0.3 < m["u"] < 0.9
    assert m["measured_factor"] == pytest.approx(output_factor(55, 35, 20), abs=1e-3)


def test_measured_output_cold_radiator_and_garbage():
    m = rs.measured_output(22, 21, 21, design_flow=60, spread=10)
    assert m["u"] == 0.0
    assert rs.measured_output(None, 40, 20, 60, 10) is None
    assert rs.measured_output(50, 40, None, 60, 10) is None


def test_update_stats_only_while_heating():
    s = None
    for _ in range(10):
        s = rs.update_stats(s, 22, 21, 21)      # cold radiator: nothing counted
    assert s is None
    for _ in range(200):
        s = rs.update_stats(s, 55, 40, 20)
    assert s["n"] == 200
    assert s["spread"] == pytest.approx(15, abs=0.1)
    assert s["flow"] == pytest.approx(55, abs=0.1) and s["ret"] == pytest.approx(40, abs=0.1)
    s2 = rs.update_stats(s, 45, 55, 20)          # swapped sensors: ignored
    assert s2 == s


def _stats(spread, ret=40.0, n=rs.MIN_SAMPLES):
    return {"spread": spread, "flow": ret + spread, "ret": ret, "n": n}


def test_hints_against_the_median_of_the_house():
    out = rs.hints({"a": _stats(10), "b": _stats(11), "c": _stats(25), "d": _stats(2)}, 10, "gas")
    assert out["c"]["hint"] == "too_little"         # cools the water a lot: starved
    assert out["d"]["hint"] == "too_much"           # water rushes through
    assert out["a"]["hint"] is None and out["b"]["hint"] is None
    assert out["a"]["reference"] == pytest.approx(10.5)
    assert out["c"]["hours"] == 2.0


def test_hints_single_room_uses_the_design_spread_and_needs_data():
    assert rs.hints({"a": _stats(30, n=rs.MIN_SAMPLES - 1)}, 10, "gas") == {}
    out = rs.hints({"a": _stats(30)}, 10, "gas")
    assert out["a"]["hint"] == "too_little" and out["a"]["reference"] == 10


def test_return_too_hot_for_condensing_and_heat_pump_spread():
    out = rs.hints({"a": _stats(10, ret=58), "b": _stats(10, ret=40)}, 10, "gas")
    assert out["a"]["return_hot"] and not out["b"]["return_hot"]
    out = rs.hints({"a": _stats(10, ret=58)}, 10, "district")
    assert not out["a"]["return_hot"]                # not a condensing boiler
    out = rs.hints({"a": _stats(10), "b": _stats(4)}, 5, "heatpump")
    assert out["a"]["hp_spread"] and not out["b"]["hp_spread"]
