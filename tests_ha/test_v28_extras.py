"""v2.8 extras: sun forecast, load shedding, occupancy suggestion, direct valve control,
voice-friendly room names, copying schedules, weekly report – in a real HA core."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.intelligent_heating_control import occupancy
from custom_components.intelligent_heating_control.const import DOMAIN, EVENT_WEEKLY_REPORT

from .conftest import cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


def at(freezer, hh=10, mm=0, day=24):
    t = datetime(2026, 11, day, hh, mm, tzinfo=BERLIN)
    freezer.move_to(t)
    return t


async def test_sun_forecast_lowers_south_room_before_the_sun_arrives(hass, setup_ihc, freezer):
    at(freezer, 10)
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    hass.states.async_set("weather.home", "sunny", {"temperature": 5.0})
    hass.states.async_set("sun.sun", "above_horizon", {"azimuth": 140.0, "elevation": 12.0})
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", window_orientation="S")],
                                weather_entity="weather.home", solar_gain_forecast_enabled=True, solar_gain_offset=1.0)
    hw.forecast["weather.home"] = [{"datetime": "2026-11-24T00:00:00+01:00", "temperature": 8.0,
                                    "templow": 0.0, "condition": "sunny"}]
    coord._weather_forecast_cache = (None, [], 0.0)
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert {"key": "solar_forecast", "delta": -1.0} in rd["target_adjustments"]
    # cloudy day: no reduction
    hw.forecast["weather.home"][0]["condition"] = "cloudy"
    coord._weather_forecast_cache = (None, [], 0.0)
    await cycle(hass, coord)
    assert not any(a["key"] == "solar_forecast" for a in coord.data["rooms"]["wz"]["target_adjustments"])


async def test_load_shedding_with_hysteresis(hass, setup_ihc, freezer):
    t = at(freezer)
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    hass.states.async_set("sensor.power", "3000", {"unit_of_measurement": "W"})
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")], load_shed_power_entity="sensor.power",
                                load_shed_limit_w=8000, load_shed_offset=2.0)
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    normal = coord.data["rooms"]["wz"]["target_temp"]
    hass.states.async_set("sensor.power", "9.5", {"unit_of_measurement": "kW"})
    await cycle(hass, coord)
    assert coord.data["load_shed_active"] is True
    assert coord.data["rooms"]["wz"]["target_temp"] == normal - 2.0
    hass.states.async_set("sensor.power", "7600", {"unit_of_measurement": "W"})   # above 90 %: hold
    await cycle(hass, coord)
    assert coord.data["load_shed_active"] is True
    hass.states.async_set("sensor.power", "5000", {"unit_of_measurement": "W"})
    await cycle(hass, coord)
    coord._load_shed_below_since -= 200                                       # 2 min below 90 %
    await cycle(hass, coord)
    assert coord.data["load_shed_active"] is False
    assert coord.data["rooms"]["wz"]["target_temp"] == normal


async def test_occupancy_learning_and_suggestion_service(hass, setup_ihc, freezer):
    t = at(freezer, 10, 5)
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    hass.states.async_set("binary_sensor.pir_wz", "on")
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", presence_sensor="binary_sensor.pir_wz",
                                      presence_sensor_on_delay=0, presence_sensor_off_delay=0)])
    await cycle(hass, coord, 3)
    t += timedelta(hours=1)
    freezer.move_to(t)
    await cycle(hass, coord)
    grid = coord._occupancy["wz"]["grid"]
    assert grid[t.weekday()][10] == 1.0                      # 10:00–11:00 was occupied
    assert coord.data["rooms"]["wz"]["schedule_suggestion"] is None      # not enough weeks yet
    # pretend three weeks of evening use
    g = c = None
    for _ in range(3):
        for d in range(7):
            for h in range(24):
                g, c = occupancy.update(g, c, d, h, 1.0 if 18 <= h < 22 else 0.0)
    coord._occupancy["wz"].update(grid=g, counts=c)
    await hass.services.async_call(DOMAIN, "apply_schedule_suggestion", {"name": "Wohnzimmer"}, blocking=True)
    await hass.async_block_till_done()
    sched = next(r for r in coord.get_rooms() if r["id"] == "wz")["schedules"]
    assert sched == [{"days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
                      "periods": [{"start": "18:00", "end": "22:00", "mode": "comfort"}]}]


async def test_direct_valve_control_sets_max_opening(hass, setup_ihc, freezer):
    at(freezer)
    cfg = MockConfigEntry(domain="mqtt")
    cfg.add_to_hass(hass)
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=cfg.entry_id, identifiers={("mqtt", "trvzb")},
                                                 manufacturer="SONOFF", model="TRVZB", name="trvzb")
    reg = er.async_get(hass)
    for domain, obj in (("climate", "trv_wz"), ("number", "trv_wz_valve_opening_degree"),
                        ("number", "trv_wz_valve_closing_degree")):
        reg.async_get_or_create(domain, "mqtt", f"trvzb_{obj}", suggested_object_id=obj, device_id=dev.id, config_entry=cfg)
    trv(hass, "climate.trv_wz")
    hass.states.async_set("number.trv_wz_valve_opening_degree", "100", {"min": 0, "max": 100})
    hass.states.async_set("number.trv_wz_valve_closing_degree", "100", {"min": 0, "max": 100})
    temp_sensor(hass, "sensor.t_wz", 20.5)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", direct_valve_control=True)])
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord, 2)
    sets = hw.of("number", "set_value", "number.trv_wz_valve_opening_degree")
    assert sets and 10 <= sets[-1]["value"] <= 100
    assert not hw.of("number", "set_value", "number.trv_wz_valve_closing_degree")
    n = len(sets)
    await cycle(hass, coord, 2)                                   # unchanged -> no new commands
    assert len(hw.of("number", "set_value", "number.trv_wz_valve_opening_degree")) == n


async def test_room_names_work_in_services_and_copy_schedule(hass, setup_ihc, freezer):
    at(freezer)
    trv(hass, "climate.trv_wz")
    trv(hass, "climate.trv_bad")
    sched = [{"days": ["mon"], "periods": [{"start": "06:00", "end": "08:00", "mode": "comfort"}]}]
    coord, hw = await setup_ihc([room(schedules=sched), room("bad", "Badezimmer")])
    await cycle(hass, coord)
    await hass.services.async_call(DOMAIN, "set_room_mode", {"name": "badezimmer", "mode": "eco"}, blocking=True)
    assert coord.get_room_mode("bad") == "eco"
    await hass.services.async_call(DOMAIN, "feel", {"name": "im Bad", "feeling": "cold"}, blocking=True)
    assert coord._get_feel_temp_offset("bad") > 0
    await hass.services.async_call(DOMAIN, "copy_schedule", {"source": "Wohnzimmer", "targets": ["Badezimmer"]},
                                   blocking=True)
    await hass.async_block_till_done()
    assert next(r for r in coord.get_rooms() if r["id"] == "bad")["schedules"] == sched


async def test_weekly_report_on_monday(hass, setup_ihc, freezer):
    at(freezer, 12, day=26)                                       # Thursday
    trv(hass, "climate.trv_wz")
    coord, hw = await setup_ihc([room()], weekly_report_enabled=True)
    events = async_capture_events(hass, EVENT_WEEKLY_REPORT)
    await cycle(hass, coord)
    coord._week.update(consumption=42.0, humid={"Bad": 2})
    at(freezer, 9, day=30)                                        # next Monday, after 8:00
    await cycle(hass, coord)
    await hass.async_block_till_done()
    notes = [c for c in hw.of("persistent_notification", "create") if c["notification_id"] == "ihc_weekly_report"]
    assert notes and "42 kWh" in notes[0]["message"] and "Bad (2×)" in notes[0]["message"]
    assert events and events[0].data["consumption_kwh"] == 42.0
    await cycle(hass, coord)                                      # only once per week
    assert len([c for c in hw.of("persistent_notification", "create") if c["notification_id"] == "ihc_weekly_report"]) == 1
