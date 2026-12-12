"""v2.8 science: operative temperature, EN 16798 running mean, mould index, RC model, setback."""
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from homeassistant.helpers import issue_registry as ir

from custom_components.intelligent_heating_control import thermal_model
from custom_components.intelligent_heating_control.const import DOMAIN

from .conftest import STEEP_CURVE, cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


def at(freezer, hh=12, mm=0):
    t = datetime(2026, 11, 24, hh, mm, tzinfo=BERLIN)
    freezer.move_to(t)
    return t


async def test_felt_adjustment_does_not_double_count_the_heating_curve(hass, setup_ihc, freezer):
    """The curve already compensates cold walls - with an outdoor sensor and double glazing
    nothing is added. A fixed target (no curve) with old windows does get a boost."""
    at(freezer)
    trv(hass, "climate.trv_wz")
    trv(hass, "climate.trv_kz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.t_kz", 19.0)
    temp_sensor(hass, "sensor.out", -5.0)
    hass.states.async_set("input_number.kz_komfort", "21.0")
    coord, hw = await setup_ihc(
        [room(temp_sensor="sensor.t_wz", window_glazing="double"),
         room("kz", "Kinderzimmer", temp_sensor="sensor.t_kz", window_glazing="old_double",
              comfort_temp_entity="input_number.kz_komfort")],
        outdoor_temp_sensor="sensor.out", outdoor_temp_smoothing_minutes=0,
        felt_temp_adjustment_enabled=True, felt_temp_adjustment_max=1.5, heating_curve=STEEP_CURVE)
    coord.set_room_mode("wz", "comfort")
    coord.set_room_mode("kz", "comfort")
    await cycle(hass, coord)
    wz, kz = coord.data["rooms"]["wz"], coord.data["rooms"]["kz"]
    assert not any(a["key"] == "felt" for a in wz["target_adjustments"])
    assert any(a["key"] == "felt" and a["delta"] > 0 for a in kz["target_adjustments"])
    assert wz["felt_temperature"] < 19.0                     # cold walls: feels colder than 19


async def test_running_mean_damps_the_heating_curve(hass, setup_ihc, freezer):
    at(freezer)
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", -5.0)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")], outdoor_temp_sensor="sensor.out",
                                outdoor_temp_smoothing_minutes=0, outdoor_running_mean_enabled=True,
                                heating_curve=STEEP_CURVE)
    for d in range(5):
        coord._heating_period_daily_avg.append((f"2026-11-{18 + d}", 8.0))   # mild days before
    coord._heating_period_day_sum, coord._heating_period_day_count = 0.0, 0
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    damped = coord.data["rooms"]["wz"]["target_temp"]
    assert coord.data["outdoor_running_mean"] is not None
    coord._heating_period_daily_avg.clear()
    coord._heating_period_day_sum, coord._heating_period_day_count = 0.0, 0
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["target_temp"] > damped   # undamped -5 °C → warmer target


async def test_mould_index_grows_with_long_humidity_and_raises_repair(hass, setup_ihc, freezer):
    t = at(freezer)
    trv(hass, "climate.trv_bad")
    temp_sensor(hass, "sensor.t_bad", 19.0)
    temp_sensor(hass, "sensor.out", -5.0)
    hass.states.async_set("sensor.h_bad", "65", {"device_class": "humidity"})
    coord, hw = await setup_ihc([room("bad", "Bad", temp_sensor="sensor.t_bad", humidity_sensor="sensor.h_bad")],
                                outdoor_temp_sensor="sensor.out", outdoor_temp_smoothing_minutes=0)
    await cycle(hass, coord)
    for _ in range(8):                                        # 2 hours in 15 min steps
        t += timedelta(minutes=15)
        freezer.move_to(t)
        await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    assert rd["surface_rh"] > 80 and rd["mould_index"] > 0
    coord._mould_index["bad"] = 1.2
    await cycle(hass, coord)
    coord._startup_time -= timedelta(minutes=10)              # repairs wait 5 min after start
    coord._repair_check_counter = 0                           # ... and run every 5th cycle
    coord._check_repairs()
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, "mould_risk_bad") is None      # v2.8.6: no Repairs
    assert any(c["notification_id"] == "ihc_mould_risk_bad" for c in hw.of("persistent_notification", "create"))
    assert coord.data["rooms"]["bad"]["mould_level"] == "risk"


async def test_rc_model_and_setback_advice(hass, setup_ihc, freezer):
    at(freezer)
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", 0.0)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")], outdoor_temp_sensor="sensor.out",
                                outdoor_temp_smoothing_minutes=0, heating_system="heatpump", setback_limit_enabled=True)
    st, tt = None, 18.0
    for i in range(300):                                      # learned room: tau 25 h, 3 K/h
        u = 1.0 if (i // 18) % 2 == 0 else 0.0
        nxt = tt + (1 / 6) * ((0.0 - tt) / 25.0 + 3.0 * u)
        st = thermal_model.update(st, tt, nxt, 0.0, u, 0.0, 1 / 6)
        tt = nxt
    coord._thermal_models["wz"] = st
    coord.set_room_mode("wz", "eco")
    await cycle(hass, coord, 2)
    rd = coord.data["rooms"]["wz"]
    assert 20 < rd["thermal_model"]["tau_h"] < 30
    assert rd["model_warmup_minutes"] is not None
    assert rd["setback_advice"]["note"] == "heatpump" and rd["setback_advice"]["recommended_k"] <= 2.0
    comfort = rd["comfort_temp_eff"]
    assert rd["target_temp"] >= comfort - 2.0                 # eco limited to a flat heat-pump setback
    assert any(a["key"] == "setback_limit" for a in rd["target_adjustments"])
