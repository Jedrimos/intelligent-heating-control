"""Repo-wide bug sweep (3.0.0): mode logic that silently overrode the user's choice."""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from .conftest import cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


def at(freezer, hh, mm=0, day=24, month=11):
    freezer.move_to(datetime(2026, month, day, hh, mm, tzinfo=BERLIN))


def base(hass, rid="wz", t=19.0):
    trv(hass, f"climate.trv_{rid}", hvac_action="idle", valve_position=0)
    temp_sensor(hass, f"sensor.t_{rid}", t)


async def test_manual_survives_ha_schedule_appearing_after_restart(hass, setup_ihc, freezer):
    """A schedule helper that loads after IHC (or flips to unavailable and back) is not a
    schedule change - manual mode used to be reset to auto right after every restart."""
    at(freezer, 12)
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz",
                                      ha_schedules=[{"entity": "schedule.wz", "mode": "comfort"}])])
    coord.set_room_manual_temp("wz", 23.0)
    await cycle(hass, coord)
    freezer.tick(60)
    hass.states.async_set("schedule.wz", "off")          # helper finishes loading late
    await cycle(hass, coord)
    assert coord.get_room_mode("wz") == "manual"
    freezer.tick(60)
    hass.states.async_set("schedule.wz", "unavailable")  # helper reload
    await cycle(hass, coord)
    freezer.tick(60)
    hass.states.async_set("schedule.wz", "off")
    await cycle(hass, coord)
    assert coord.get_room_mode("wz") == "manual"
    freezer.tick(60)
    hass.states.async_set("schedule.wz", "on")           # a real schedule change
    await cycle(hass, coord)
    assert coord.get_room_mode("wz") == "auto"


async def test_manual_system_mode_is_kept_when_someone_comes_home(hass, setup_ihc, freezer):
    """Auto-away switched the house to AWAY; the user then chose OFF by hand. Coming home
    used to switch it back to AUTO anyway."""
    at(freezer, 12)
    base(hass)
    hass.states.async_set("person.a", "not_home")
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")], presence_entities=["person.a"])
    await cycle(hass, coord)
    assert coord.get_system_mode() == "away"
    coord.set_system_mode("off")
    await hass.async_block_till_done()
    hass.states.async_set("person.a", "home")
    await cycle(hass, coord, 2)
    assert coord.get_system_mode() == "off"


async def test_guest_mode_is_kept_when_someone_comes_home(hass, setup_ihc, freezer):
    """Guest mode switched on during auto-away (it sets the mode directly, not via
    set_system_mode). Arrival used to replace it with AUTO while guest mode stayed flagged."""
    at(freezer, 12)
    base(hass)
    hass.states.async_set("person.a", "not_home")
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")], presence_entities=["person.a"])
    await cycle(hass, coord)
    assert coord.get_system_mode() == "away"
    coord.activate_guest_mode(4)
    await hass.async_block_till_done()
    hass.states.async_set("person.a", "home")
    await cycle(hass, coord, 2)
    assert coord.get_system_mode() == "guest"
    assert coord._presence_away_active is False


async def test_auto_away_still_ends_on_arrival(hass, setup_ihc, freezer):
    at(freezer, 12)
    base(hass)
    hass.states.async_set("person.a", "not_home")
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")], presence_entities=["person.a"])
    await cycle(hass, coord)
    assert coord.get_system_mode() == "away"
    coord.set_system_mode("away")   # re-selecting the active mode changes nothing
    await hass.async_block_till_done()
    hass.states.async_set("person.a", "home")
    await cycle(hass, coord)
    assert coord.get_system_mode() == "auto"


async def test_vacation_return_preheat_does_not_flip_every_cycle(hass, setup_ihc, freezer, caplog):
    """Inside the return pre-heat window the vacation assistant switched back to vacation
    every cycle and the pre-heat right back to auto: two writes + two log lines a minute."""
    at(freezer, 12, day=24)
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")],
                                vacation_start="2026-11-20", vacation_end="2026-11-25",
                                vacation_return_preheat_days=2)
    caplog.set_level(logging.INFO)
    await cycle(hass, coord, 3)
    assert coord.get_system_mode() == "auto"
    assert caplog.text.count("switching to vacation mode") <= 1   # once on entry, not every cycle
    assert caplog.text.count("switching to AUTO for pre-heating") <= 1
    # after the trip the next vacation must still switch on
    at(freezer, 12, day=27)
    await cycle(hass, coord)
    await coord.async_update_global_settings({"vacation_start": "2026-12-01", "vacation_end": "2026-12-10"})
    await hass.async_block_till_done()
    coord = next(iter(hass.data["intelligent_heating_control"].values()))
    at(freezer, 12, day=3, month=12)
    await cycle(hass, coord)
    assert coord.get_system_mode() == "vacation"


async def test_vacation_picked_again_by_hand_still_ends_automatically(hass, setup_ihc, freezer):
    """A guest evening during an automatic vacation, then "Urlaub" again by hand: the house
    used to stay in vacation after the trip and the return pre-heat never ran."""
    at(freezer, 12, day=22)
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")],
                                vacation_start="2026-11-20", vacation_end="2026-11-27",
                                vacation_return_preheat_days=2)
    await cycle(hass, coord)
    assert coord.get_system_mode() == "vacation"
    coord.set_system_mode("guest")
    await cycle(hass, coord)
    coord.set_system_mode("vacation")
    await cycle(hass, coord)
    at(freezer, 12, day=26)                              # 1 day before the end -> pre-heat
    await cycle(hass, coord)
    assert coord.get_system_mode() == "auto"
    at(freezer, 12, day=28)
    await cycle(hass, coord)
    assert coord.get_system_mode() == "auto"


async def test_early_return_from_vacation_is_respected(hass, setup_ihc, freezer):
    """Back early: choosing "Auto" inside the vacation range used to be undone a minute
    later; a hand-picked mode used to be replaced by auto when the range ended."""
    at(freezer, 12, day=24)
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")],
                                vacation_start="2026-11-20", vacation_end="2026-11-28")
    await cycle(hass, coord)
    assert coord.get_system_mode() == "vacation"
    coord.set_system_mode("auto")
    await cycle(hass, coord, 2)
    assert coord.get_system_mode() == "auto"
    coord.set_system_mode("heat")
    at(freezer, 12, day=29)
    await cycle(hass, coord)
    assert coord.get_system_mode() == "heat"
