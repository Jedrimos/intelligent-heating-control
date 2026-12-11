"""v2.6 energy model: integrated heat output, efficiency/COP, meter calibration."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from .conftest import cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


def at(freezer, hh, mm=0, day=24):
    freezer.move_to(datetime(2026, 11, day, hh, mm, tzinfo=BERLIN))


async def _run_hour(hass, coord, freezer):
    for _ in range(60):
        freezer.tick(60)
        await cycle(hass, coord)


@pytest.mark.parametrize("system,expected_range", [
    ("heatpump", (0.03, 0.12)),   # ~0.2 kW heat / JAZ 3.5  → well below the old 1.5 kWh
    ("gas", (0.25, 0.6)),         # ~47 °C flow at 0 °C outside → ~0.34 kW heat / 0.92
])
async def test_one_hour_of_heating(hass, setup_ihc, freezer, system, expected_range):
    at(freezer, 12)
    trv(hass, "climate.trv_wz", current=19.0, hvac_action="heating", valve_position=40)
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", 0.0)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", radiator_kw=1.5)],
                                outdoor_temp_sensor="sensor.out", heating_system=system)
    await cycle(hass, coord)
    await _run_hour(hass, coord, freezer)
    kwh = coord.data["rooms"]["wz"]["energy_today_kwh"]
    lo, hi = expected_range
    assert lo < kwh < hi, (system, kwh)
    assert coord.data["rooms"]["wz"]["instant_power_w"] > 0


async def test_meter_calibration_and_yesterday(hass, setup_ihc, freezer):
    at(freezer, 21, 30)
    trv(hass, "climate.trv_wz", current=19.0, hvac_action="heating", valve_position=80)
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", -5.0)
    hass.states.async_set("sensor.gas", "1000.0", {"unit_of_measurement": "m³"})
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", radiator_kw=1.5)],
                                outdoor_temp_sensor="sensor.out", heating_system="gas",
                                energy_meter_entity="sensor.gas")
    await cycle(hass, coord)
    await _run_hour(hass, coord, freezer)
    await _run_hour(hass, coord, freezer)  # 21:30-23:30
    at(freezer, 23, 59)
    await cycle(hass, coord)
    estimated = coord.data["rooms"]["wz"]["energy_today_kwh"]
    assert estimated > 0.5
    # the real meter measured 0.2 m³ (≈ 2.06 kWh) - IHC's estimate was lower
    hass.states.async_set("sensor.gas", "1000.2", {"unit_of_measurement": "m³"})
    at(freezer, 0, 1, day=25)
    await cycle(hass, coord)
    assert coord._energy_calibration_factor > 1.0
    assert coord.data["rooms"]["wz"]["energy_yesterday_kwh"] == pytest.approx(estimated, rel=0.05)
    assert coord.data["rooms"]["wz"]["energy_today_kwh"] < 0.1


async def test_runtime_session_across_midnight_is_split(hass, setup_ihc, freezer):
    """A heating session running over midnight must not credit yesterday's hours to
    today (seen in the field: "⏱ 1472 min" at 21:53)."""
    at(freezer, 22)
    trv(hass, "climate.trv_wz", current=19.0, hvac_action="heating", valve_position=60)
    temp_sensor(hass, "sensor.t_wz", 19.0)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")])
    await cycle(hass, coord)
    for _ in range(24):              # 22:00 → 02:00, heating the whole time
        freezer.tick(600)
        await cycle(hass, coord)
    trv(hass, "climate.trv_wz", current=21.0, hvac_action="idle", valve_position=0)
    await cycle(hass, coord)
    today = coord.get_heating_runtime_today_minutes()
    yesterday = coord.get_heating_runtime_yesterday_minutes()
    assert 105 <= today <= 125, today
    assert 110 <= yesterday <= 130, yesterday
    assert 105 <= coord.get_room_runtime_today_minutes("wz") <= 125


async def test_runtime_not_counted_inside_deadband_without_valve_signal(hass, setup_ihc, freezer):
    """eq3-style TRV: reports its temperature, but no valve position or hvac_action.
    A room idling just below target inside the deadband (demand 0) is not heating –
    climate.hvac_action already said "idle", the runtime counter still ran all day."""
    at(freezer, 6)
    hass.states.async_set("climate.trv_wz", "heat", {
        "current_temperature": 18.5, "temperature": 18.0,
        "hvac_modes": ["off", "heat"], "min_temp": 5, "max_temp": 30,
    })
    temp_sensor(hass, "sensor.t_wz", 17.8)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", comfort_temp=18.0,
                                      eco_offset=0.0, sleep_offset=0.0, deadband=0.5)])
    await cycle(hass, coord)
    for _ in range(12):
        freezer.tick(600)
        await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["demand"] == 0, rd["demand"]
    assert rd["current_temp"] < rd["target_temp"], (rd["current_temp"], rd["target_temp"])
    assert coord.get_room_runtime_today_minutes("wz") == 0
    assert coord.get_heating_runtime_today_minutes() == 0
