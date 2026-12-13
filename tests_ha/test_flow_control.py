"""v3.0.0 (beta) – demand-driven flow temperature (flow_control.py) in a real HA core."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from .conftest import DOMAIN, cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")
LEAKY = {"theta": [0.05, 3.0, 0.3], "P": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "n": 200, "err2": 0.0}
COND = {"factor": 0.5, "n": 40, "valve": 40}


def heating_room(hass, rid, t, valve=60):
    trv(hass, f"climate.trv_{rid}", current=t, hvac_action="heating", valve_position=valve)
    temp_sensor(hass, f"sensor.t_{rid}", t)


def idle_room(hass, rid, t):
    trv(hass, f"climate.trv_{rid}", current=t, hvac_action="idle", valve_position=0)
    temp_sensor(hass, f"sensor.t_{rid}", t)


def flow_entity(hass, eid="number.boiler_flow", value="45", lo=20, hi=80, step=1):
    hass.states.async_set(eid, value, {"min": lo, "max": hi, "step": step})


async def setup(hass, setup_ihc, freezer, rooms=None, **opts):
    freezer.move_to(datetime(2026, 12, 10, 8, 0, tzinfo=BERLIN))
    temp_sensor(hass, "sensor.out", 0.0)
    options = dict(outdoor_temp_sensor="sensor.out", heating_system="gas", flow_control_enabled=True,
                   flow_control_entity="number.boiler_flow", flow_control_mode="setpoint",
                   flow_control_min=25, flow_control_max=0)
    options.update(opts)
    coord, hw = await setup_ihc(rooms or [room(temp_sensor="sensor.t_wz"),
                                          room("bad", "Bad", temp_sensor="sensor.t_bad", comfort_temp=23.0)],
                                **options)
    return coord, hw


def learned(coord, *rids):
    for rid in rids:
        coord._thermal_models[rid] = dict(LEAKY)
        coord._heat_conditions[rid] = dict(COND)


async def settle(hass, coord, freezer):
    """The set-up cycle already sent a value (nothing learned yet) - wait out the rate limit."""
    freezer.tick(timedelta(minutes=11))
    await cycle(hass, coord)


def sent(hw, eid="number.boiler_flow"):
    return [c["value"] for c in hw.of("number", "set_value", eid)]


def info(hass):
    return next(s for s in hass.states.async_all("sensor") if "flow_control" in s.attributes).attributes["flow_control"]


async def test_most_demanding_room_sets_the_flow(hass, setup_ihc, freezer):
    heating_room(hass, "wz", 21.3)
    heating_room(hass, "bad", 23.0)
    flow_entity(hass)
    coord, hw = await setup(hass, setup_ihc, freezer)
    learned(coord, "wz", "bad")
    await settle(hass, coord, freezer)
    fc = info(hass)
    assert fc["status"] == "active" and fc["leader"] == "bad" and fc["leader_name"] == "Bad"
    assert fc["basis"] == "model" and set(fc["rooms"]) == {"wz", "bad"}
    assert fc["rooms"]["bad"] > fc["rooms"]["wz"]
    assert sent(hw)[-1] == round(fc["target"]) and 35 <= sent(hw)[-1] < 60
    assert fc["flow"] == sent(hw)[-1]
    # the RC model / energy estimate now uses the flow IHC asked for
    assert coord._current_flow_return(0.0)[0] == pytest.approx(sent(hw)[-1])
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "status", "language": "de"},
                                          blocking=True, return_response=True)
    assert any(ln.startswith(f"Vorlauf {sent(hw)[-1]:.0f} °C – Bad") for ln in resp["lines"])


async def test_rate_limit_idle_and_restart(hass, setup_ihc, freezer):
    heating_room(hass, "wz", 21.3)
    idle_room(hass, "bad", 23.5)
    flow_entity(hass)
    coord, hw = await setup(hass, setup_ihc, freezer)
    learned(coord, "wz", "bad")
    await settle(hass, coord, freezer)
    first = sent(hw)[-1]
    n = len(sent(hw))
    # a little warmer outside: the water may cool, but not every cycle
    temp_sensor(hass, "sensor.out", 10.0)
    freezer.tick(timedelta(minutes=2))
    await cycle(hass, coord)
    assert len(sent(hw)) == n
    freezer.tick(timedelta(minutes=10))
    await cycle(hass, coord)
    assert len(sent(hw)) == n + 1 and sent(hw)[-1] < first

    # nobody heats any more → minimum
    idle_room(hass, "wz", 21.5)
    freezer.tick(timedelta(minutes=11))
    await cycle(hass, coord)
    assert info(hass)["status"] == "idle" and sent(hw)[-1] == 25
    # a room starts heating → sent at once, no 10-minute wait
    heating_room(hass, "wz", 21.3, valve=80)   # (a big temperature drop would look like an open window)
    freezer.tick(timedelta(minutes=1))
    await cycle(hass, coord)
    assert info(hass)["status"] == "active" and sent(hw)[-1] > 30
    # the last value is kept for a restart (no duplicate command afterwards)
    saved = coord._runtime_state_data()["flow_control"]
    assert saved["sent"] == sent(hw)[-1] and saved["mode"] == "setpoint" and saved["entity"] == "number.boiler_flow"


async def test_offset_mode_and_handing_back_when_switched_off(hass, setup_ihc, freezer):
    heating_room(hass, "wz", 21.3)
    idle_room(hass, "bad", 23.5)
    flow_entity(hass, "number.curve_shift", "0", lo=-10, hi=10, step=0.5)
    coord, hw = await setup(hass, setup_ihc, freezer, flow_control_entity="number.curve_shift",
                            flow_control_mode="offset")
    learned(coord, "wz")
    await settle(hass, coord, freezer)
    fc = info(hass)
    assert fc["mode"] == "offset"
    shift = sent(hw, "number.curve_shift")[-1]
    assert shift == pytest.approx(max(-10, min(10, round((fc["target"] - fc["curve"]) * 2) / 2)))
    assert fc["flow"] == pytest.approx(fc["curve"] + shift, abs=0.11)

    # no outdoor temperature any more: offset 0 = the heat source's own curve
    hass.states.async_set("sensor.out", "unavailable")
    freezer.tick(timedelta(minutes=35))
    await cycle(hass, coord)
    assert info(hass)["status"] == "fallback" and sent(hw, "number.curve_shift")[-1] == 0
    n = len(sent(hw, "number.curve_shift"))
    await cycle(hass, coord)
    assert len(sent(hw, "number.curve_shift")) == n

    temp_sensor(hass, "sensor.out", 0.0)
    await settle(hass, coord, freezer)
    assert sent(hw, "number.curve_shift")[-1] == shift          # back to the demand-driven shift
    await hass.services.async_call(DOMAIN, "update_global_settings", {"flow_control_enabled": False}, blocking=True)
    await hass.async_block_till_done()
    await cycle(hass, coord)
    assert sent(hw, "number.curve_shift")[-1] == 0              # back to the boiler's own curve
    assert info(hass) is None
    n = len(sent(hw, "number.curve_shift"))
    await cycle(hass, coord)
    assert len(sent(hw, "number.curve_shift")) == n            # only once


async def test_script_target_and_missing_outdoor(hass, setup_ihc, freezer):
    heating_room(hass, "wz", 20.0)
    idle_room(hass, "bad", 23.5)
    hass.states.async_set("script.set_flow", "off", {})
    script_calls = []
    hass.services.async_register("script", "turn_on", lambda call: script_calls.append(dict(call.data)))
    coord, hw = await setup(hass, setup_ihc, freezer, flow_control_entity="script.set_flow")
    await hass.async_block_till_done()
    calls = [c for c in script_calls if c.get("entity_id") == "script.set_flow"]
    assert calls, "script not called"
    var = calls[-1]["variables"]
    assert var["mode"] == "setpoint" and abs(var["value"] - var["flow_temperature"]) <= 0.5
    assert info(hass)["basis"] == "curve"                       # nothing learned yet → heating curve

    # outdoor sensor gone: setpoint mode keeps the last value, nothing new is sent
    hass.states.async_set("sensor.out", "unavailable")
    # (IHC keeps the last outdoor reading for 30 min, so wait past that)
    n = len(script_calls)
    freezer.tick(timedelta(minutes=35))
    await cycle(hass, coord)
    fc = info(hass)
    assert coord.data.get("outdoor_temp") is None
    assert fc["status"] == "fallback" and len(script_calls) == n


async def test_unavailable_entity_and_valve_trim(hass, setup_ihc, freezer):
    heating_room(hass, "wz", 19.0, valve=100)                  # wide open and 2 K too cold
    idle_room(hass, "bad", 23.5)
    flow_entity(hass, value="unavailable")
    coord, hw = await setup(hass, setup_ihc, freezer)
    await cycle(hass, coord)
    assert info(hass)["status"] == "unavailable" and sent(hw) == []

    flow_entity(hass)
    await cycle(hass, coord)
    base_flow = sent(hw)[-1]
    assert info(hass)["basis"] == "curve" and info(hass)["trim"] == 0
    for _ in range(2):
        freezer.tick(timedelta(minutes=10, seconds=5))
        await cycle(hass, coord)
    fc = info(hass)
    assert fc["trim"] == 2.0 and sent(hw)[-1] >= base_flow + 1


@pytest.fixture
def opentherm_gateway(hass):
    """A set-up OpenTherm Gateway plus recorders for its two services. The entry is marked
    not loaded again afterwards, so the test teardown does not try to unload the real integration."""
    from homeassistant.config_entries import ConfigEntryState
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    entries = []

    def make(gid="otgw", loaded=True):
        entry = MockConfigEntry(domain="opentherm_gw", title="Heizung",
                                data={"id": gid, "name": "Heizung", "device": "socket://otgw:6638"},
                                state=ConfigEntryState.LOADED if loaded else ConfigEntryState.NOT_LOADED)
        entry.add_to_hass(hass)
        entries.append(entry)
        calls = []
        for svc in ("set_control_setpoint", "set_central_heating_ovrd"):
            hass.services.async_register("opentherm_gw", svc, lambda call, s=svc: calls.append((s, dict(call.data))))
        return calls

    yield make
    for entry in entries:
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def gw_sent(calls, svc):
    key = "temperature" if svc == "set_control_setpoint" else "ch_override"
    return [d[key] for s, d in calls if s == svc]


async def test_opentherm_gateway_direct(hass, setup_ihc, freezer, opentherm_gateway):
    calls = opentherm_gateway()
    heating_room(hass, "wz", 21.3)
    idle_room(hass, "bad", 23.5)
    coord, hw = await setup(hass, setup_ihc, freezer, flow_control_target="opentherm_gw", flow_control_entity="",
                            flow_control_mode="offset")
    learned(coord, "wz")
    await settle(hass, coord, freezer)
    await hass.async_block_till_done()
    fc = info(hass)
    attrs = next(s for s in hass.states.async_all("sensor") if "flow_control" in s.attributes).attributes
    assert attrs["flow_control_gateways"] == [{"id": "otgw", "name": "Heizung"}]
    assert fc["kind"] == "opentherm_gw" and fc["gateway"] == "otgw" and fc["status"] == "active"
    assert fc["mode"] == "setpoint"                                 # the gateway takes absolute °C
    cs = gw_sent(calls, "set_control_setpoint")
    assert all(d["gateway_id"] == "otgw" for _, d in calls)
    assert cs[-1] == fc["flow"] and 30 < cs[-1] < 60
    assert gw_sent(calls, "set_central_heating_ovrd") == [True]
    assert hw.of("number", "set_value") == []

    # nobody needs heat: IHC switches central heating off (once), the set point stays
    idle_room(hass, "wz", 21.5)
    freezer.tick(timedelta(minutes=11))
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert info(hass)["status"] == "idle" and info(hass)["ch"] is False
    assert gw_sent(calls, "set_central_heating_ovrd") == [True, False]
    n = len(calls)
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert len(calls) == n
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "status", "language": "de"},
                                          blocking=True, return_response=True)
    assert any("OpenTherm Gateway ausgeschaltet" in ln for ln in resp["lines"])

    # a room heats again: central heating on at once
    heating_room(hass, "wz", 21.3, valve=80)
    freezer.tick(timedelta(minutes=1))
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert gw_sent(calls, "set_central_heating_ovrd")[-1] is True
    assert coord._runtime_state_data()["flow_control"]["gateway"] == "otgw"

    # switched off: set point 0 hands the boiler back to the thermostat – once
    await hass.services.async_call(DOMAIN, "update_global_settings", {"flow_control_enabled": False}, blocking=True)
    await hass.async_block_till_done()
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert gw_sent(calls, "set_control_setpoint")[-1] == 0 and info(hass) is None
    n = len(calls)
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert len(calls) == n


async def test_opentherm_gateway_missing(hass, setup_ihc, freezer, opentherm_gateway):
    calls = opentherm_gateway(loaded=False)
    heating_room(hass, "wz", 21.3)
    idle_room(hass, "bad", 23.5)
    coord, hw = await setup(hass, setup_ihc, freezer, flow_control_target="opentherm_gw", flow_control_entity="")
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert info(hass)["status"] == "unavailable" and calls == []
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "status", "language": "en"},
                                          blocking=True, return_response=True)
    assert "The OpenTherm Gateway is unavailable." in resp["lines"]
