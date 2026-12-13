"""Demand-driven flow temperature (flow_control.py, beta)."""
import pytest

from custom_components.intelligent_heating_control import flow_control as fc
from custom_components.intelligent_heating_control.heat_output import output_factor

LEAKY = {"temp": 21.0, "target": 21.0, "theta": [0.05, 2.0, 0.3], "cond_factor": 0.5, "cond_n": 40}


def test_curve_flow_follows_outdoor_and_room_target():
    assert fc.curve_flow(60, -12) == pytest.approx(60.0)
    assert fc.curve_flow(60, 18) == pytest.approx(25 + 35 * 0.15)   # floor of the curve
    assert fc.curve_flow(60, 0, 23) == pytest.approx(fc.curve_flow(60, 0) + 3)
    assert fc.curve_flow(60, None) == pytest.approx(60.0)            # no outdoor: design flow


def test_room_flow_model_delivers_exactly_what_the_room_needs():
    res = fc.room_flow(LEAKY, 0.0, 60, 10)
    assert res["basis"] == "model"
    a, b = LEAKY["theta"][:2]
    need = LEAKY["cond_factor"] * a * (21.0 - 0.0) / b / fc.HEADROOM
    assert output_factor(res["flow"], res["flow"] - 10, 21.0) == pytest.approx(need, rel=1e-3)
    # warmer outside → cooler water; a room below its set point gets a warm-up margin
    assert fc.room_flow(LEAKY, 10.0, 60, 10)["flow"] < res["flow"] < fc.room_flow(LEAKY, -10.0, 60, 10)["flow"]
    cold = dict(LEAKY, temp=19.5)
    assert fc.room_flow(cold, 0.0, 60, 10)["flow"] > res["flow"]


def test_room_flow_needs_a_trusted_model_else_the_curve():
    assert fc.room_flow(dict(LEAKY, cond_n=3), 0, 60, 10)["basis"] == "curve"
    assert fc.room_flow(dict(LEAKY, theta=None), 0, 60, 10)["basis"] == "curve"
    # b/a = 200 K is not plausible (heat_load RISE_MAX) → curve
    assert fc.room_flow(dict(LEAKY, theta=[0.01, 2.0, 0]), 0, 60, 10)["basis"] == "curve"
    assert fc.room_flow({"temp": 20, "target": None}, 0, 60, 10) is None
    # a room the radiator cannot hold any more asks for the maximum
    weak = dict(LEAKY, theta=[0.2, 4.0, 0], cond_factor=0.8)
    assert fc.room_flow(weak, -15, 60, 10)["flow"] == fc.FLOW_ABS_MAX


def test_floor_heating_needs_at_least_floor_flow():
    res = fc.room_flow({"temp": 20, "target": 21, "floor": True}, 15, 60, 10)
    assert res["basis"] == "floor" and res["flow"] >= fc.FLOOR_FLOW


def test_target_flow_leader_trim_limits_and_idle():
    rooms = {
        "bad": dict(LEAKY, heating=True, target=23.0, temp=22.5),
        "wohn": dict(LEAKY, heating=True),
        "schlaf": dict(LEAKY, heating=False, target=26.0),   # not heating → ignored
    }
    res = fc.target_flow(rooms, 0.0, 60, 10, 0.0, 25, 70)
    assert res["status"] == "active" and res["leader"] == "bad" and res["basis"] == "model"
    assert set(res["rooms"]) == {"bad", "wohn"} and res["rooms"]["bad"] > res["rooms"]["wohn"]
    assert fc.target_flow(rooms, 0.0, 60, 10, 2.0, 25, 70)["flow"] == pytest.approx(res["flow"] + 2.0, abs=0.11)
    assert fc.target_flow(rooms, 0.0, 60, 10, 30.0, 25, 55)["flow"] == 55
    assert fc.target_flow(rooms, 0.0, 60, 10, -40.0, 25, 55)["flow"] == 25
    idle = fc.target_flow({"x": dict(LEAKY, heating=False)}, 0.0, 60, 10, 0.0, 25, 55)
    assert idle["status"] == "idle" and idle["flow"] == 25 and not idle["heating"]
    assert fc.target_flow(rooms, None, 60, 10, 0.0, 25, 55)["status"] == "fallback"


def test_trim_step_valve_feedback_and_fade():
    starved = [{"valve": 100, "temp": 19.0, "target": 21.0}]
    lazy = [{"valve": 20, "temp": 21.0, "target": 21.0}, {"valve": 30, "temp": 20.9, "target": 21.0}]
    assert fc.trim_step(0.0, starved, 60) == 0.0                     # not yet
    assert fc.trim_step(0.0, starved, fc.TRIM_INTERVAL_S) == fc.TRIM_STEP
    assert fc.trim_step(fc.TRIM_MAX, starved, 3600) == fc.TRIM_MAX
    assert fc.trim_step(0.0, lazy, 600) == -fc.TRIM_STEP
    # a room far below its set point stops the trim from going down
    assert fc.trim_step(0.0, lazy + [{"valve": 25, "temp": 19.0, "target": 21.0}], 600) == 0.0
    # nothing to correct: fade back towards 0, never past it
    assert fc.trim_step(3.0, [], 3600) == pytest.approx(3.0 - fc.TRIM_DECAY_KH)
    assert fc.trim_step(-0.2, [], 3600) == 0.0
    # rooms without valve signal do not count for "all valves barely open"
    assert fc.trim_step(0.0, [{"valve": None, "temp": 21, "target": 21}], 600) == 0.0


def test_to_command_setpoint_offset_and_entity_limits():
    assert fc.to_command(46.26, "setpoint", 40.0) == 46.5
    assert fc.to_command(46.26, "setpoint", 40.0, step=1) == 46
    assert fc.to_command(46.0, "offset", 40.0) == 6.0
    assert fc.to_command(46.0, "offset", 40.0, ent_min=-5, ent_max=5) == 5
    assert fc.to_command(20.0, "setpoint", 40.0, ent_min=30, ent_max=80) == 30
    assert fc.fallback_command("offset", 41.3) == 0
    assert fc.fallback_command("setpoint", 41.3) == 41.5


def test_should_send_rate_limit():
    assert fc.should_send(40, None, None, False)
    assert not fc.should_send(40.5, 40, 3600, False)                  # less than 1 K
    assert not fc.should_send(42, 40, 120, False)                     # too soon
    assert fc.should_send(42, 40, fc.MIN_INTERVAL_S, False)
    assert fc.should_send(45, 25, 30, True)                           # a room just started
    assert fc.should_send(42, 40, None, False)                        # after a restart


def test_finite_and_domain_helpers():
    assert fc.finite("1.5") == 1.5 and fc.finite("nan") is None and fc.finite(None) is None
    assert fc.is_number_domain("number.boiler") and fc.is_number_domain("input_number.x")
    assert not fc.is_number_domain("script.set_flow")


def test_pick_gateway():
    gws = [{"id": "otgw_keller", "loaded": False}, {"id": "otgw", "loaded": True}]
    assert fc.pick_gateway(gws) == "otgw"                     # first loaded one
    assert fc.pick_gateway(gws, "otgw") == "otgw"
    assert fc.pick_gateway(gws, "otgw_keller") is None        # configured but not loaded
    assert fc.pick_gateway(gws, "unbekannt") is None
    assert fc.pick_gateway([]) is None


def test_otgw_commands():
    # a room starts to heat: set point + central heating on
    assert fc.otgw_commands(46.2, True, None, None, None, True) == {"cs": 46.0, "ch": True}
    # small change, rate limited: nothing
    assert fc.otgw_commands(46.6, True, 46.0, True, 60, False) == {"cs": None, "ch": None}
    assert fc.otgw_commands(49.0, True, 46.0, True, fc.MIN_INTERVAL_S, False) == {"cs": 49.0, "ch": None}
    # nobody heats: central heating off once, set point stays
    assert fc.otgw_commands(25.0, False, 49.0, True, 60, False) == {"cs": None, "ch": False}
    assert fc.otgw_commands(25.0, False, 49.0, False, 60, False) == {"cs": None, "ch": None}
    # heat again after idle: set point (room started) and central heating back on
    assert fc.otgw_commands(44.0, True, 49.0, False, 60, True) == {"cs": 44.0, "ch": True}
    # before IHC took over, idle leaves the thermostat in control
    assert fc.otgw_commands(25.0, False, None, None, None, False) == {"cs": None, "ch": None}
    # no outdoor temperature: hand back once (0), then nothing
    assert fc.otgw_commands(None, True, 44.0, True, 60, False) == {"cs": 0.0, "ch": None}
    assert fc.otgw_commands(None, True, 0.0, None, 60, False) == {"cs": None, "ch": None}
    # limits of the gateway
    assert fc.otgw_commands(95.0, True, None, None, None, True)["cs"] == fc.OTGW_MAX
