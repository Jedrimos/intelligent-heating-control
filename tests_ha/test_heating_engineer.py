"""v2.8 heating-engineer safety items: minimum-flow room and staggered valve closing."""
from datetime import datetime
from zoneinfo import ZoneInfo

from .conftest import cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


async def test_min_flow_room_stays_open_when_nothing_else_heats(hass, setup_ihc, freezer):
    freezer.move_to(datetime(2026, 11, 24, 10, 0, tzinfo=BERLIN))
    for rid, t in (("wz", 22.0), ("flur", 21.5)):
        trv(hass, f"climate.trv_{rid}")
        temp_sensor(hass, f"sensor.t_{rid}", t)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz"),
                                 room("flur", "Flur", temp_sensor="sensor.t_flur", comfort_temp=19.0)],
                                min_flow_room="flur", window_auto_detect_enabled=False)
    coord.set_room_mode("wz", "comfort")
    coord.set_room_mode("flur", "comfort")
    await cycle(hass, coord, 2)
    rd = coord.data["rooms"]["flur"]
    assert rd["min_flow_active"] is True
    assert hw.last_temp("climate.trv_flur") >= 22.5        # current 21.5 + 1 → valve slightly open
    # another room starts heating → the flow room goes back to its normal target
    temp_sensor(hass, "sensor.t_wz", 18.0)
    await cycle(hass, coord, 2)
    assert not coord.data["rooms"]["flur"].get("min_flow_active")
    assert hw.last_temp("climate.trv_flur") == 19.0


async def test_min_flow_room_is_not_switched_off(hass, setup_ihc, freezer):
    freezer.move_to(datetime(2026, 11, 24, 10, 0, tzinfo=BERLIN))
    trv(hass, "climate.trv_flur")
    temp_sensor(hass, "sensor.t_flur", 20.0)
    coord, hw = await setup_ihc([room("flur", "Flur", temp_sensor="sensor.t_flur")], min_flow_room="flur")
    coord.set_room_mode("flur", "off")
    await cycle(hass, coord, 2)
    assert not hw.of("climate", "set_hvac_mode", "climate.trv_flur") or \
        hw.of("climate", "set_hvac_mode", "climate.trv_flur")[-1]["hvac_mode"] != "off"


async def test_at_most_two_valves_close_per_cycle(hass, setup_ihc, freezer):
    freezer.move_to(datetime(2026, 11, 24, 10, 0, tzinfo=BERLIN))
    ids = ["a", "b", "c", "d"]
    for rid in ids:
        trv(hass, f"climate.trv_{rid}", current=19.0, target=20.0)
        temp_sensor(hass, f"sensor.t_{rid}", 19.0)
    coord, hw = await setup_ihc([room(rid, rid.upper(), temp_sensor=f"sensor.t_{rid}", comfort_temp=22.0)
                                 for rid in ids])
    for rid in ids:
        coord.set_room_mode(rid, "comfort")
    await cycle(hass, coord, 2)
    assert all(hw.last_temp(f"climate.trv_{rid}") == 22.0 for rid in ids)
    coord.set_system_mode("away")                       # every room drops at once (one refresh)
    await hass.async_block_till_done()
    lowered = [rid for rid in ids if hw.last_temp(f"climate.trv_{rid}") < 22.0]
    assert len(lowered) == 2
    assert sum(1 for rid in ids if coord.data["rooms"][rid].get("close_deferred")) == 2
    assert all(coord.data["rooms"][rid].get("close_deferred") for rid in ids if rid not in lowered)
    await cycle(hass, coord)
    assert all(hw.last_temp(f"climate.trv_{rid}") < 22.0 for rid in ids)
