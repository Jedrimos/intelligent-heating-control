import pytest

from custom_components.intelligent_heating_control.dewpoint_guard import (
    VENTILATE_GRACE_MIN, detect_shower, dew_point, evaluate, guard_target, step,
)


def test_dew_point_magnus():
    assert dew_point(17.2, 64) == pytest.approx(10.3, abs=0.2)
    assert dew_point(20.0, 50) == pytest.approx(9.3, abs=0.2)


def test_bathroom_example_old_vs_modern_glazing():
    # 17.2 °C, 64 %, -3 °C outside: the edge of an older window is below the dew point
    old = evaluate(17.2, 64, -3.0, "old_double")
    assert old["status"] == "wet" and old["needed_temp"] > 17.2
    tri = evaluate(17.2, 64, -3.0, "triple")
    assert tri["status"] == "ok"
    # dry air: even 15.5 °C stays dry with modern double glazing
    assert evaluate(15.5, 45, -3.0, "double")["status"] == "ok"


def test_guard_target_is_capped_and_only_raises():
    info = evaluate(17.0, 70, -5.0, "old_double")
    t = guard_target(17.0, info)
    assert 17.0 < t <= 19.5
    assert guard_target(17.0, evaluate(17.0, 40, 5.0, "double")) == 17.0
    assert guard_target(17.0, None) == 17.0


def test_shower_detection():
    s = [(0, 55.0), (120, 58.0), (300, 70.0)]
    assert detect_shower(s, 300)
    assert not detect_shower([(0, 66.0), (300, 68.0)], 300)        # slow rise
    assert not detect_shower([(0, 40.0), (300, 50.0)], 300)        # not humid enough


def test_ventilate_first_then_heat_and_sleep():
    risk = {"status": "risk", "needed_temp": 18.0}
    st, a = step(None, risk, 0, can_ventilate=True, sleeping=False, ventilate_first=True, window_open=False)
    assert a == "ventilate"
    st, a = step(st, risk, VENTILATE_GRACE_MIN * 60 + 1, can_ventilate=True, sleeping=False,
                 ventilate_first=True, window_open=False)
    assert a == "heat"
    # nobody home: heat directly
    assert step(None, risk, 0, can_ventilate=False, sleeping=False, ventilate_first=True,
                window_open=False)[1] == "heat"
    # at night only remember, remind after sleep
    st, a = step(None, risk, 0, can_ventilate=True, sleeping=True, ventilate_first=True, window_open=False)
    assert a == "sleep_wait" and st["pending_after_sleep"]
    st, a = step(st, risk, 100, can_ventilate=True, sleeping=False, ventilate_first=True, window_open=False)
    assert a == "ventilate"
    # airing resets
    st, a = step(st, risk, 200, can_ventilate=True, sleeping=False, ventilate_first=True, window_open=True)
    assert a == "ok" and "risk_since" not in st
