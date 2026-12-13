"""v3.0.0 – Fußbodenheizung (Beta): IHC switches the actuators of a floor room in cycles,
shuts them for the Estrich-Schutz, an open window, summer or a room switched off, opens them
for a boost, keeps the setback shallow and leaves the room out of the radiator check."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from .conftest import DOMAIN, cycle, room, temp_sensor, trv


def floor_room(room_id="wz", name="Wohnzimmer", actuators=("switch.fbh_wz",), **cfg):
    base = dict(temp_sensor=f"sensor.t_{room_id}", heating_type="floor", floor_actuators=list(actuators),
                valve_entities=[], valve_entity="")
    base.update(cfg)
    return room(room_id, name, **base)


def is_on(hass, eid="switch.fbh_wz"):
    return hass.states.get(eid).state == "on"


async def test_cold_room_opens_the_actuator(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "off")
    temp_sensor(hass, "sensor.t_wz", 18.0)
    coord, hw = await setup_ihc([floor_room()])
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    assert hw.of("switch", "turn_on", "switch.fbh_wz") and is_on(hass)
    rd = coord.data["rooms"]["wz"]
    assert rd["heating_type"] == "floor" and rd["floor_duty"] == 100 and rd["floor_open"] is True
    await cycle(hass, coord)
    st = hass.states.get("climate.ihc_wohnzimmer")
    assert st.attributes["heating_type"] == "floor" and st.attributes["floor_on"] is True
    assert st.attributes["hvac_action"] == "heating"
    assert coord.data["heating_active"]


async def test_warm_room_shuts_the_actuator(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "on")
    temp_sensor(hass, "sensor.t_wz", 22.5)
    coord, hw = await setup_ihc([floor_room()])
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    assert hw.of("switch", "turn_off", "switch.fbh_wz") and not is_on(hass)
    await cycle(hass, coord)
    assert hass.states.get("climate.ihc_wohnzimmer").attributes["hvac_action"] == "idle"


async def test_small_error_switches_in_cycles(hass, setup_ihc, freezer):
    freezer.move_to(datetime(2026, 12, 1, 8, 3, tzinfo=ZoneInfo("Europe/Berlin")))
    hass.states.async_set("switch.fbh_wz", "off")
    temp_sensor(hass, "sensor.t_wz", 20.6)
    temp_sensor(hass, "sensor.out", 10.0)                # curve reference point: target = 21.0
    coord, hw = await setup_ihc([floor_room()], outdoor_temp_sensor="sensor.out")
    coord.set_room_mode("wz", "comfort")
    states, duties = [], []
    for _ in range(80):
        await cycle(hass, coord)
        states.append(is_on(hass))
        duties.append(coord.data["rooms"]["wz"]["floor_duty"])
        freezer.tick(60)
    assert all(20 < d < 80 for d in duties)
    # the last three whole 20-minute cycles: open time matches the duty (± one minute per cycle)
    share = sum(states[20:]) / 60
    assert share == pytest.approx(sum(duties[20:]) / 60 / 100, abs=0.06), share
    # whole pulses, not a relay chattering every minute (20 min cycle, minimum times 4 min)
    switches = sum(1 for a, b in zip(states, states[1:]) if a != b)
    assert 2 <= switches <= 8, switches
    assert len(hw.of("switch", "turn_on", "switch.fbh_wz")) + len(hw.of("switch", "turn_off", "switch.fbh_wz")) == switches + (1 if states[0] else 0)


async def test_screed_protection_with_hysteresis(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "off")
    temp_sensor(hass, "sensor.t_wz", 18.0)
    temp_sensor(hass, "sensor.floor_wz", 30.0)
    coord, hw = await setup_ihc([floor_room(floor_temp_sensor="sensor.floor_wz", floor_max_temp=29.0)])
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["floor_protect_active"] and rd["floor_temp"] == 30.0 and rd["floor_temp_entity"] == "sensor.floor_wz"
    assert not hw.of("switch", "turn_on") and not is_on(hass)
    temp_sensor(hass, "sensor.floor_wz", 28.5)          # below the limit, not yet 1 K below
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["floor_protect_active"] and not is_on(hass)
    temp_sensor(hass, "sensor.floor_wz", 27.9)
    await cycle(hass, coord)
    assert not coord.data["rooms"]["wz"]["floor_protect_active"] and is_on(hass)


async def test_thermostat_floor_probe_shuts_the_thermostat(hass, setup_ihc):
    """A floor-heating thermostat with its own floor probe (attribute) – no actuators."""
    trv(hass, "climate.trv_bad", current=20.0, target=24.0, floor_temperature=34.5)
    temp_sensor(hass, "sensor.t_bad", 20.0)
    coord, hw = await setup_ihc([room("bad", "Bad", temp_sensor="sensor.t_bad", heating_type="floor",
                                      floor_max_temp=33.0, comfort_temp=24.0)])
    await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    assert rd["floor_protect_active"] and rd["floor_temp_entity"] == "climate.trv_bad"
    assert hw.of("climate", "set_hvac_mode", "climate.trv_bad")[-1]["hvac_mode"] == "off"


async def test_window_open_shuts_boost_opens(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "on")
    hass.states.async_set("binary_sensor.w", "on")
    temp_sensor(hass, "sensor.t_wz", 18.0)
    coord, _ = await setup_ihc([floor_room(window_sensors=["binary_sensor.w"], window_reaction_time=0)])
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord, 2)
    assert coord.data["rooms"]["wz"]["window_open"] and not is_on(hass)

    hass.states.async_set("binary_sensor.w", "off")
    temp_sensor(hass, "sensor.t_wz", 23.0)               # warm: normal control would keep it shut
    await cycle(hass, coord, 2)
    assert not is_on(hass)
    coord.set_room_boost("wz", 30)
    await cycle(hass, coord)
    assert is_on(hass) and coord.data["rooms"]["wz"]["floor_duty"] == 100


async def test_room_off_shuts(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "on")
    temp_sensor(hass, "sensor.t_wz", 18.0)
    coord, _ = await setup_ihc([floor_room()])
    coord.set_room_mode("wz", "off")
    await cycle(hass, coord)
    assert not is_on(hass)


async def test_setback_is_at_most_2_k(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "off")
    temp_sensor(hass, "sensor.t_wz", 20.0)
    trv(hass, "climate.trv_kz", current=20.0)
    temp_sensor(hass, "sensor.t_kz", 20.0)
    coord, _ = await setup_ihc([
        floor_room(comfort_temp=21.0, eco_offset=4.0, eco_max_temp=25.0),
        room("kz", "Kinderzimmer", temp_sensor="sensor.t_kz", comfort_temp=21.0, eco_offset=4.0, eco_max_temp=25.0),
    ])
    coord.set_room_mode("wz", "eco")
    coord.set_room_mode("kz", "eco")
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["target_temp"] == pytest.approx(19.0)
    assert coord.data["rooms"]["kz"]["target_temp"] == pytest.approx(17.0)    # radiator: unchanged


async def test_inverted_and_valve_actuators(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "on")          # normally open: power on = closed
    hass.states.async_set("valve.fbh_bad", "closed")
    temp_sensor(hass, "sensor.t_wz", 18.0)
    temp_sensor(hass, "sensor.t_bad", 18.0)
    coord, hw = await setup_ihc([
        floor_room(floor_actuator_inverted=True),
        floor_room("bad", "Bad", actuators=("valve.fbh_bad",)),
    ])
    coord.set_room_mode("wz", "comfort")
    coord.set_room_mode("bad", "comfort")
    await cycle(hass, coord)
    assert hw.of("switch", "turn_off", "switch.fbh_wz")   # opens it
    assert hw.of("valve", "open_valve", "valve.fbh_bad")
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["floor_on"] is True and coord.data["rooms"]["bad"]["floor_on"] is True


async def test_not_part_of_the_radiator_check(hass, setup_ihc):
    hass.states.async_set("switch.fbh_wz", "off")
    temp_sensor(hass, "sensor.t_wz", 20.0)
    trv(hass, "climate.trv_kz", current=20.0, hvac_action="idle", valve_position=0)
    temp_sensor(hass, "sensor.t_kz", 20.0)
    temp_sensor(hass, "sensor.out", 5.0)
    coord, _ = await setup_ihc([floor_room(), room("kz", "Kinderzimmer", temp_sensor="sensor.t_kz")],
                               outdoor_temp_sensor="sensor.out")
    await cycle(hass, coord)
    assert hass.states.get("climate.ihc_wohnzimmer").attributes["heat_check"] == {"status": "floor"}
    resp = await hass.services.async_call(DOMAIN, "heat_check_report", {}, blocking=True, return_response=True)
    assert [r["id"] for r in resp["rooms"]] == ["kz"]
    assert "Underfloor heating, not part of the check: Wohnzimmer" in resp["markdown"]


async def test_update_room_service_sets_floor_fields(hass, setup_ihc):
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 20.0)
    coord, _ = await setup_ihc([room(temp_sensor="sensor.t_wz")])
    await hass.services.async_call(DOMAIN, "update_room", {
        "id": "wz", "heating_type": "floor", "floor_actuators": "switch.a, switch.b",
        "floor_max_temp": 31, "floor_cycle_minutes": 30, "floor_actuator_inverted": True,
    }, blocking=True)
    await hass.async_block_till_done()
    r = next(x for x in coord.get_rooms() if x["id"] == "wz")
    assert r["heating_type"] == "floor" and r["floor_actuators"] == ["switch.a", "switch.b"]
    assert r["floor_max_temp"] == 31.0 and r["floor_cycle_minutes"] == 30 and r["floor_actuator_inverted"] is True
    await hass.services.async_call(DOMAIN, "update_room", {"id": "wz", "heating_type": "boiler"}, blocking=True)
    await hass.async_block_till_done()
    assert next(x for x in coord.get_rooms() if x["id"] == "wz")["heating_type"] == "floor"
