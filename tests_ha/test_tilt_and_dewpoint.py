"""v2.8 – tilted windows and the side-room dew-point guard, in a real HA core."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .conftest import cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


def at(freezer, hh=12, mm=0):
    t = datetime(2026, 11, 24, hh, mm, tzinfo=BERLIN)
    freezer.move_to(t)
    return t


async def test_three_state_handle_sensor_open_and_tilted_like_open(hass, setup_ihc, freezer):
    """A window handle sensor (open/tilted/closed) used to be never 'open' at all."""
    at(freezer)
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    hass.states.async_set("sensor.griff_wz", "closed")
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", window_sensors=["sensor.griff_wz"],
                                      window_reaction_time=0)])
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["window_open"] is False
    hass.states.async_set("sensor.griff_wz", "open")
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["window_open"] is True
    hass.states.async_set("sensor.griff_wz", "tilted")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["window_open"] is True and rd["window_state"] == "tilted"     # default: like open


async def test_tilted_reduce_lowers_target_and_long_tilt_counts_as_open(hass, setup_ihc, freezer):
    t = at(freezer)
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    # Homematic IP style: binary sensor "on" for open and tilted, detail in an attribute
    hass.states.async_set("binary_sensor.srh_wz", "off", {"window_state": "CLOSED"})
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", window_sensors=["binary_sensor.srh_wz"],
                                      window_reaction_time=0, window_tilt_mode="reduce",
                                      window_tilt_offset=3.0, window_tilt_open_after_minutes=30)])
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    normal = coord.data["rooms"]["wz"]["target_temp"]
    hass.states.async_set("binary_sensor.srh_wz", "on", {"window_state": "TILTED"})
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["window_open"] is False and rd["window_state"] == "tilted"
    assert rd["target_temp"] == normal - 3.0
    assert {"key": "tilt", "delta": -3.0} in rd["target_adjustments"]
    t += timedelta(minutes=31)
    freezer.move_to(t)
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["window_open"] is True                 # tilted too long
    hass.states.async_set("binary_sensor.srh_wz", "on", {"window_state": "OPEN"})
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["window_state"] == "open"


async def _guard_setup(hass, setup_ihc, freezer, rh=68, outdoor=3.0, **cfg):
    t = at(freezer)
    trv(hass, "climate.trv_bad")
    temp_sensor(hass, "sensor.t_bad", 16.0)
    temp_sensor(hass, "sensor.out", outdoor)
    hass.states.async_set("sensor.h_bad", str(rh), {"device_class": "humidity"})
    hass.states.async_set("binary_sensor.fenster_bad", "off")
    coord, hw = await setup_ihc(
        [room("bad", "Bad", temp_sensor="sensor.t_bad", humidity_sensor="sensor.h_bad",
              window_sensors=["binary_sensor.fenster_bad"], window_reaction_time=0,
              dewpoint_guard_enabled=True, window_glazing="double", eco_max_temp=15.5,
              absolute_min_temp=15.0, **cfg)],
        outdoor_temp_sensor="sensor.out", outdoor_temp_smoothing_minutes=0)
    return t, coord, hw


async def test_dewpoint_guard_reminds_first_then_heats_and_airing_resets(hass, setup_ihc, freezer):
    t, coord, hw = await _guard_setup(hass, setup_ihc, freezer)
    coord.set_room_mode("bad", "eco")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    base = rd["target_temp"]
    assert rd["dewpoint_guard"]["action"] == "ventilate" and rd["dewpoint_guard"]["status"] != "ok"
    assert any(c["notification_id"] == "ihc_ventilate_bad" for c in hw.of("persistent_notification", "create"))
    t += timedelta(minutes=31)
    freezer.move_to(t)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    # v2.8: only tight (not wet) and the surface has not been humid for long -> keep reminding
    assert rd["dewpoint_guard"]["action"] == "ventilate"
    coord._mould_index["bad"] = 0.5                          # humidity has accumulated (VTT index)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    assert rd["dewpoint_guard"]["action"] == "heat"
    assert rd["target_temp"] > base and any(a["key"] == "dewpoint" for a in rd["target_adjustments"])
    # someone airs the room -> guard starts over, reminder cleared
    hass.states.async_set("binary_sensor.fenster_bad", "on")
    await cycle(hass, coord)
    hass.states.async_set("binary_sensor.fenster_bad", "off")
    hass.states.async_set("sensor.h_bad", "45", {"device_class": "humidity"})
    coord._mould_index["bad"] = 0.0
    await cycle(hass, coord, 2)
    rd = coord.data["rooms"]["bad"]
    assert rd["dewpoint_guard"]["action"] == "ok" and rd["target_temp"] == base
    assert any(c["notification_id"] == "ihc_ventilate_bad" for c in hw.of("persistent_notification", "dismiss"))


async def test_dewpoint_guard_waits_while_sleeping_and_heats_directly_when_away(hass, setup_ihc, freezer):
    t, coord, hw = await _guard_setup(hass, setup_ihc, freezer)
    coord.set_room_mode("bad", "sleep")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    assert rd["dewpoint_guard"]["action"] == "sleep_wait"
    assert not any(a["key"] == "dewpoint" for a in rd["target_adjustments"])
    coord.set_room_mode("bad", "auto")
    coord.set_system_mode("away")
    await cycle(hass, coord, 2)
    rd = coord.data["rooms"]["bad"]
    assert rd["dewpoint_guard"]["action"] == "heat"          # nobody can air: heat right away


async def test_guard_replaces_flat_mold_boost(hass, setup_ihc, freezer):
    t, coord, hw = await _guard_setup(hass, setup_ihc, freezer, rh=75, outdoor=10.0)
    coord.set_room_mode("bad", "eco")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    assert (rd.get("mold") or {}).get("risk")                    # 75 % > 70 % threshold ...
    assert rd["dewpoint_guard"]["status"] == "ok"                # ... but the window stays dry
    assert not any(a["key"] in ("mold", "dewpoint") for a in rd["target_adjustments"])


async def test_shower_detection_reminds_then_dries(hass, setup_ihc, freezer):
    t = at(freezer)
    trv(hass, "climate.trv_bad")
    temp_sensor(hass, "sensor.t_bad", 20.0)
    hass.states.async_set("sensor.h_bad", "55", {"device_class": "humidity"})
    coord, hw = await setup_ihc([room("bad", "Bad", temp_sensor="sensor.t_bad", humidity_sensor="sensor.h_bad",
                                      shower_detection_enabled=True, comfort_temp=22.0,
                                      mold_protection_enabled=False)])
    coord.set_room_mode("bad", "eco")
    await cycle(hass, coord)
    base = coord.data["rooms"]["bad"]["target_temp"]
    t += timedelta(minutes=4)
    freezer.move_to(t)
    hass.states.async_set("sensor.h_bad", "78", {"device_class": "humidity"})
    await cycle(hass, coord)
    assert coord.data["rooms"]["bad"]["dewpoint_guard"]["action"] == "ventilate"
    t += timedelta(minutes=20)
    freezer.move_to(t)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["bad"]
    assert rd["dewpoint_guard"]["action"] == "drying" and rd["target_temp"] > base
    t += timedelta(minutes=40)
    freezer.move_to(t)
    await cycle(hass, coord)
    assert coord.data["rooms"]["bad"]["target_temp"] == base
