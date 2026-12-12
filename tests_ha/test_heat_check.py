"""v3.0.0 – heat-load and radiator check: what IHC learns while a room heats, the result per
room and for the house, and the report for the heating installer."""
import pytest

from custom_components.intelligent_heating_control import heat_load
from custom_components.intelligent_heating_control.heat_output import output_factor, valve_output_share

from .conftest import DOMAIN, cycle, room, temp_sensor, trv


def learned(coord, room_id, rise, factor, valve=True):
    """Pretend the room has been heating for days: RC model + water-temperature average."""
    coord._thermal_models[room_id] = {"theta": [0.05, rise * 0.05, 0.0], "P": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                                      "n": 200, "err2": 0.0}
    coord._heat_conditions[room_id] = {"factor": factor, "n": 40, "valve": 40 if valve else 0}


async def test_learns_water_temperatures_with_output_share(hass, setup_ihc, freezer):
    trv(hass, "climate.trv_wz", current=19.0, hvac_action="heating", valve_position=60)
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", 5.0)
    coord, _ = await setup_ihc([room(temp_sensor="sensor.t_wz", comfort_temp=22.0)],
                               outdoor_temp_sensor="sensor.out")
    await cycle(hass, coord)
    # the model now gets the radiator's heat output share, not the raw valve opening
    assert coord._thermal_last["wz"][3] == pytest.approx(valve_output_share(60))
    freezer.tick(11 * 60)
    temp_sensor(hass, "sensor.t_wz", 19.3)
    await cycle(hass, coord)
    cond = coord._heat_conditions["wz"]
    assert cond["n"] == 1 and cond["valve"] == 1
    flow, ret = coord._current_flow_return(5.0)
    assert cond["factor"] == pytest.approx(output_factor(flow, ret, 19.0), abs=1e-3)
    st = hass.states.get("climate.ihc_wohnzimmer")
    assert st.attributes["heat_check"]["status"] == "learning"


async def test_learning_pauses_with_open_window(hass, setup_ihc, freezer):
    trv(hass, "climate.trv_wz", hvac_action="heating", valve_position=80)
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", 5.0)
    hass.states.async_set("binary_sensor.w", "on")
    coord, _ = await setup_ihc([room(temp_sensor="sensor.t_wz", window_sensors=["binary_sensor.w"],
                                     window_reaction_time=0)], outdoor_temp_sensor="sensor.out")
    await cycle(hass, coord)
    freezer.tick(11 * 60)
    await cycle(hass, coord)
    assert "wz" not in coord._heat_conditions


async def test_result_per_room_house_and_report(hass, setup_ihc):
    for rid in ("wz", "bad", "kz"):
        trv(hass, f"climate.trv_{rid}", hvac_action="idle", valve_position=0)
        temp_sensor(hass, f"sensor.t_{rid}", 20.0)
    temp_sensor(hass, "sensor.out", 5.0)
    coord, _ = await setup_ihc([
        room("wz", "Wohnzimmer", temp_sensor="sensor.t_wz", radiator_kw=2.5, room_qm=25.0),
        room("bad", "Bad", temp_sensor="sensor.t_bad", radiator_kw=1.2, room_qm=8.0, comfort_temp=23.0),
        room("kz", "Kinderzimmer", temp_sensor="sensor.t_kz"),
    ], outdoor_temp_sensor="sensor.out")
    f = 0.26
    learned(coord, "wz", 2500 * f / 25, f)       # 25 W/K, 2.5 kW → plenty
    learned(coord, "bad", 1200 * f / 40, f)      # 40 W/K, 1.2 kW → too small
    learned(coord, "kz", 6.0, f, valve=False)    # no valve signal → never "too small"
    await cycle(hass, coord)

    wz = hass.states.get("climate.ihc_wohnzimmer").attributes["heat_check"]
    bad = hass.states.get("climate.ihc_bad").attributes["heat_check"]
    kz = hass.states.get("climate.ihc_kinderzimmer").attributes["heat_check"]
    assert wz["status"] == "ok" and wz["flow_hp"] <= 50
    assert wz["comfort"] > 21.0                  # Wohlfühltemperatur + weather correction at −12 °C
    assert wz["heat_load_w"] == pytest.approx(25 * (wz["comfort"] + 12), abs=10)
    assert bad["status"] == "too_small" and bad["reach"] < 23
    assert kz["status"] == "unsure" and "heat_load_w" not in kz     # default radiator_kw = unknown

    summary = next(s for s in hass.states.async_all("sensor") if "heat_check" in s.attributes).attributes["heat_check"]
    assert summary["checked"] == 3 and summary["too_small"] == ["bad"] and summary["unsure"] == ["kz"]
    assert summary["worst_room"] == "bad" and summary["heat_pump"] == "upgrade"
    assert summary["heat_load_rooms"] == 2

    resp = await hass.services.async_call(DOMAIN, "heat_check_report", {}, blocking=True, return_response=True)
    md = resp["markdown"]
    assert md.startswith("# Heat load and radiator check")          # test HA speaks English
    assert "| Bad |" in md and "| Wohnzimmer |" in md and "| Kinderzimmer |" in md
    assert "enlarge radiators first" in md and "Bad needs" in md
    assert "estimated from heat source" in md
    assert resp["summary"]["worst_room"] == "bad"
    assert [r["id"] for r in resp["rooms"]] == ["wz", "bad", "kz"]


async def test_flow_sensor_is_the_basis_when_configured(hass, setup_ihc):
    trv(hass, "climate.trv_wz", hvac_action="idle", valve_position=0)
    temp_sensor(hass, "sensor.t_wz", 20.0)
    temp_sensor(hass, "sensor.out", 5.0)
    temp_sensor(hass, "sensor.flow", 45.0)
    coord, _ = await setup_ihc([room(temp_sensor="sensor.t_wz")], outdoor_temp_sensor="sensor.out",
                               flow_temp_sensor="sensor.flow")
    await cycle(hass, coord)
    resp = await hass.services.async_call(DOMAIN, "heat_check_report", {}, blocking=True, return_response=True)
    assert resp["meta"]["flow_basis"] == "sensor" and "measured (flow sensor)" in resp["markdown"]
    assert resp["rooms"][0]["check"]["status"] == "learning"
    assert resp["summary"] == heat_load.summarize({"wz": resp["rooms"][0]["check"]}, resp["meta"]["design_flow"])
