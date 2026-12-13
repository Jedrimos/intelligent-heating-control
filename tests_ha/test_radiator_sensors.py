"""v3.0.0 – clamp-on flow/return sensors at the radiator: measured spread, output and
hydraulic hints in a real HA core."""
import pytest

from custom_components.intelligent_heating_control import radiator_sensors
from custom_components.intelligent_heating_control.heat_output import output_factor

from .conftest import DOMAIN, cycle, room, temp_sensor, trv


def sensors(hass, rid, flow, ret):
    temp_sensor(hass, f"sensor.vl_{rid}", flow)
    temp_sensor(hass, f"sensor.rl_{rid}", ret)


def with_sensors(rid="wz", name="Wohnzimmer", **cfg):
    return room(rid, name, temp_sensor=f"sensor.t_{rid}", radiator_flow_sensor=f"sensor.vl_{rid}",
                radiator_return_sensor=f"sensor.rl_{rid}", **cfg)


async def test_measured_temperatures_spread_and_power(hass, setup_ihc):
    trv(hass, "climate.trv_wz", hvac_action="heating", valve_position=40)
    temp_sensor(hass, "sensor.t_wz", 20.0)
    sensors(hass, "wz", 55.0, 43.0)
    temp_sensor(hass, "sensor.out", 5.0)
    coord, _ = await setup_ihc([with_sensors(radiator_kw=2.0)], outdoor_temp_sensor="sensor.out")
    await cycle(hass, coord, 2)
    a = hass.states.get("climate.ihc_wohnzimmer").attributes
    assert a["radiator_flow_temp"] == 55.0 and a["radiator_return_temp"] == 43.0
    assert a["radiator_spread"] == 12.0
    assert a["radiator_flow_sensor"] == "sensor.vl_wz" and a["radiator_return_sensor"] == "sensor.rl_wz"
    # measured output instead of the valve estimate
    assert a["instant_power_w"] == pytest.approx(2000 * output_factor(55.0, 43.0, 20.0), abs=1.0)
    # the RC model gets the measured heat output share
    hp = coord._heating_params()
    u = radiator_sensors.measured_output(55.0, 43.0, 20.0, hp["design_flow"], hp["spread"])["u"]
    assert coord._thermal_last["wz"][3] == pytest.approx(u)
    assert coord._spread_stats["wz"]["n"] >= 1
    # not enough heating time yet → no judgement, still learning
    assert a["spread_info"] is None


async def test_cold_radiator_gives_no_power(hass, setup_ihc):
    trv(hass, "climate.trv_wz", hvac_action="idle", valve_position=0)
    temp_sensor(hass, "sensor.t_wz", 21.0)
    sensors(hass, "wz", 23.0, 22.0)          # pipe barely above room temperature
    coord, _ = await setup_ihc([with_sensors(radiator_kw=2.0)])
    await cycle(hass, coord, 2)
    a = hass.states.get("climate.ihc_wohnzimmer").attributes
    assert a["instant_power_w"] == 0.0
    assert "wz" not in coord._spread_stats   # not heating → nothing to average


@pytest.mark.parametrize("flow,ret", [(35.0, 50.0), ("unavailable", 40.0), (150.0, 40.0)])
async def test_swapped_or_broken_sensors_are_ignored(hass, setup_ihc, flow, ret):
    trv(hass, "climate.trv_wz", hvac_action="heating", valve_position=60)
    temp_sensor(hass, "sensor.t_wz", 20.0)
    hass.states.async_set("sensor.vl_wz", str(flow), {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.rl_wz", str(ret), {"unit_of_measurement": "°C"})
    coord, _ = await setup_ihc([with_sensors(radiator_kw=2.0)])
    await cycle(hass, coord, 2)
    a = hass.states.get("climate.ihc_wohnzimmer").attributes
    assert a["radiator_flow_temp"] is None and a["radiator_spread"] is None
    assert "wz" not in coord._spread_stats
    assert a["instant_power_w"] > 0          # falls back to the valve estimate


async def test_measured_hints_replace_the_valve_estimate(hass, setup_ihc):
    rooms = [("wz", "Wohnzimmer"), ("bad", "Bad"), ("kz", "Kinderzimmer")]
    for rid, _ in rooms:
        trv(hass, f"climate.trv_{rid}", hvac_action="heating", valve_position=50)
        temp_sensor(hass, f"sensor.t_{rid}", 20.0)
    sensors(hass, "wz", 55.0, 45.0)
    sensors(hass, "bad", 55.0, 30.0)
    sensors(hass, "kz", 55.0, 53.0)
    coord, _ = await setup_ihc([with_sensors(rid, name) for rid, name in rooms])
    n = radiator_sensors.MIN_SAMPLES
    coord._spread_stats.update({
        "wz": {"spread": 10.0, "flow": 55.0, "ret": 45.0, "n": n},
        "bad": {"spread": 25.0, "flow": 55.0, "ret": 30.0, "n": n},
        "kz": {"spread": 2.0, "flow": 55.0, "ret": 53.0, "n": n},
    })
    await cycle(hass, coord)
    wz = hass.states.get("climate.ihc_wohnzimmer").attributes
    bad = hass.states.get("climate.ihc_bad").attributes
    kz = hass.states.get("climate.ihc_kinderzimmer").attributes
    assert bad["hydraulic_hint"] == "too_little" and bad["hydraulic_basis"] == "measured"
    assert kz["hydraulic_hint"] == "too_much" and kz["hydraulic_basis"] == "measured"
    assert wz["hydraulic_hint"] is None and wz["spread_info"]["reference"] == pytest.approx(10.0, abs=0.2)
    # gas boiler (default): return above 55 °C would be flagged – here not
    assert kz["spread_info"]["return_hot"] is False

    # "Frag deine Heizung" knows the measured problems
    resp = await hass.services.async_call(DOMAIN, "ask", {"question": "Ist alles in Ordnung?", "language": "de"},
                                          blocking=True, return_response=True)
    text = " ".join(resp["lines"])
    assert "Bad" in text


async def test_hot_return_and_heat_pump_spread(hass, setup_ihc):
    trv(hass, "climate.trv_wz", hvac_action="heating", valve_position=70)
    temp_sensor(hass, "sensor.t_wz", 20.0)
    sensors(hass, "wz", 70.0, 60.0)
    coord, _ = await setup_ihc([with_sensors()])
    coord._spread_stats["wz"] = {"spread": 10.0, "flow": 70.0, "ret": 60.0, "n": radiator_sensors.MIN_SAMPLES}
    await cycle(hass, coord)
    info = hass.states.get("climate.ihc_wohnzimmer").attributes["spread_info"]
    assert info["return_hot"] is True and info["hp_spread"] is False
    resp = await hass.services.async_call(DOMAIN, "ask", {"question": "Probleme im Wohnzimmer?", "language": "de"},
                                          blocking=True, return_response=True)
    assert "Brennwert" in " ".join(resp["lines"])

    await hass.services.async_call(DOMAIN, "update_global_settings", {"heating_system": "heatpump"}, blocking=True)
    await hass.async_block_till_done()
    await cycle(hass, coord)
    info = hass.states.get("climate.ihc_wohnzimmer").attributes["spread_info"]
    assert info["hp_spread"] is True and info["return_hot"] is False


async def test_update_room_sets_and_clears_sensors(hass, setup_ihc):
    trv(hass, "climate.trv_wz", hvac_action="heating", valve_position=40)
    temp_sensor(hass, "sensor.t_wz", 20.0)
    sensors(hass, "wz", 50.0, 40.0)
    coord, _ = await setup_ihc([room(temp_sensor="sensor.t_wz")])
    await hass.services.async_call(DOMAIN, "update_room", {
        "id": "wz", "radiator_flow_sensor": "sensor.vl_wz", "radiator_return_sensor": "sensor.rl_wz",
    }, blocking=True)
    await hass.async_block_till_done()
    r = next(x for x in coord.get_rooms() if x["id"] == "wz")
    assert r["radiator_flow_sensor"] == "sensor.vl_wz" and r["radiator_return_sensor"] == "sensor.rl_wz"
    await cycle(hass, coord)
    assert hass.states.get("climate.ihc_wohnzimmer").attributes["radiator_spread"] == 10.0
    coord._spread_stats["wz"] = {"spread": 10.0, "flow": 50.0, "ret": 40.0, "n": 5}

    await hass.services.async_call(DOMAIN, "update_room", {"id": "wz", "radiator_return_sensor": ""}, blocking=True)
    await hass.async_block_till_done()
    await cycle(hass, coord)
    assert hass.states.get("climate.ihc_wohnzimmer").attributes["radiator_spread"] is None
    assert "wz" not in coord._spread_stats   # sensor removed → its numbers are forgotten
