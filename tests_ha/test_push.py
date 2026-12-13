"""v3.0.0 – push to phones (companion app): which notifications go out, quiet hours,
action buttons, only-at-home, removing the push again, the test service."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from homeassistant.exceptions import HomeAssistantError

from .conftest import DOMAIN, cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


def at(freezer, hh, mm=0, day=24):
    freezer.move_to(datetime(2026, 11, day, hh, mm, tzinfo=BERLIN))


def phones(hass, hw, *names):
    for n in names:
        hass.services.async_register("notify", n, hw._record("notify", n))


def pushes(hw, phone="mobile_app_anna"):
    return [c for c in hw.of("notify", phone) if c.get("message") != "clear_notification"]


def clears(hw, phone="mobile_app_anna"):
    return [c for c in hw.of("notify", phone) if c.get("message") == "clear_notification"]


async def window_setup(hass, setup_ihc, **opts):
    trv(hass, "climate.trv_wz", hvac_action="idle", valve_position=0)
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", 3.0)
    hass.states.async_set("binary_sensor.w", "off")
    opts.setdefault("push_targets", ["mobile_app_anna"])
    coord, hw = await setup_ihc(
        [room(temp_sensor="sensor.t_wz", window_sensors=["binary_sensor.w"], window_reaction_time=0)],
        outdoor_temp_sensor="sensor.out", window_reminder_minutes=10, **opts)
    phones(hass, hw, "mobile_app_anna")
    return coord, hw


async def open_window_long(hass, coord, freezer):
    hass.states.async_set("binary_sensor.w", "on")
    await cycle(hass, coord)
    freezer.tick(11 * 60)
    await cycle(hass, coord)
    await hass.async_block_till_done()


async def test_window_push_with_snooze_button_and_clear(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc)
    await open_window_long(hass, coord, freezer)
    sent = pushes(hw)
    assert len(sent) == 1
    p = sent[0]
    assert p["title"].startswith("IHC: ") and "Wohnzimmer" in p["title"]   # test HA speaks English
    assert "**" not in p["message"] and "Wohnzimmer" in p["message"]
    assert p["data"]["tag"] == "ihc_window_open_wz"
    assert [a["action"] for a in p["data"]["actions"]] == ["IHC_SNOOZE__window_open_wz"]
    # the bell notification is still created as before
    assert [c for c in hw.of("persistent_notification", "create") if c["notification_id"] == "ihc_window_open_wz"]
    await cycle(hass, coord)
    assert len(pushes(hw)) == 1, "one push per opening"
    hass.states.async_set("binary_sensor.w", "off")
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert clears(hw) == [{"message": "clear_notification", "data": {"tag": "ihc_window_open_wz"}}]


async def test_snooze_button_reminds_again(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc)
    await open_window_long(hass, coord, freezer)
    hass.bus.async_fire("mobile_app_notification_action", {"action": "IHC_SNOOZE__window_open_wz"})
    await hass.async_block_till_done()
    freezer.tick(10 * 60)
    await cycle(hass, coord)
    assert len(pushes(hw)) == 1, "not before the 30 minutes"
    freezer.tick(21 * 60)
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert len(pushes(hw)) == 2


async def test_quiet_hours_hold_the_push_until_morning(hass, setup_ihc, freezer):
    at(freezer, 23)
    coord, hw = await window_setup(hass, setup_ihc)   # default quiet time 22:00–07:00
    await open_window_long(hass, coord, freezer)
    assert pushes(hw) == []
    assert [c for c in hw.of("persistent_notification", "create") if c["notification_id"] == "ihc_window_open_wz"], \
        "the bell shows it right away"
    at(freezer, 7, 1, day=25)
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert len(pushes(hw)) == 1


async def test_window_closed_during_quiet_hours_sends_nothing(hass, setup_ihc, freezer):
    at(freezer, 23)
    coord, hw = await window_setup(hass, setup_ihc, push_kinds=["window"])
    await open_window_long(hass, coord, freezer)
    hass.states.async_set("binary_sensor.w", "off")
    await cycle(hass, coord)
    at(freezer, 8, day=25)
    await cycle(hass, coord)
    await hass.async_block_till_done()
    assert pushes(hw) == [] and clears(hw) == []


async def test_no_quiet_hours_when_empty(hass, setup_ihc, freezer):
    at(freezer, 23)
    coord, hw = await window_setup(hass, setup_ihc, push_quiet_start="", push_quiet_end="")
    await open_window_long(hass, coord, freezer)
    assert len(pushes(hw)) == 1


async def test_kind_switched_off_is_not_pushed(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc, push_kinds=["mould"])
    await open_window_long(hass, coord, freezer)
    assert pushes(hw) == []


async def test_without_phones_nothing_is_pushed(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc, push_targets=[])
    await open_window_long(hass, coord, freezer)
    assert hw.of("notify", "mobile_app_anna") == []


async def test_removed_phone_is_skipped(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc, push_targets=["mobile_app_anna", "mobile_app_old"])
    await open_window_long(hass, coord, freezer)
    assert len(pushes(hw)) == 1   # and no error for the phone that is gone


async def test_only_home_uses_the_phones_tracker(hass, setup_ihc, freezer):
    at(freezer, 12)
    hass.states.async_set("device_tracker.anna", "not_home")
    hass.states.async_set("device_tracker.ben", "home")
    coord, hw = await window_setup(hass, setup_ihc, push_targets=["mobile_app_anna", "mobile_app_ben"],
                                   push_only_home=True)
    phones(hass, hw, "mobile_app_ben")
    await open_window_long(hass, coord, freezer)
    assert pushes(hw, "mobile_app_anna") == []
    assert len(pushes(hw, "mobile_app_ben")) == 1


async def test_back_to_auto_button(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc, push_kinds=["manual"])
    coord.set_room_mode("wz", "manual")
    coord._notify("manual_override_wz", "IHC: Manueller Eingriff – Wohnzimmer", "**Wohnzimmer** wurde …")
    await hass.async_block_till_done()
    p = pushes(hw)[-1]
    assert [a["action"] for a in p["data"]["actions"]] == ["IHC_AUTO__wz"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": "IHC_AUTO__wz"})
    await hass.async_block_till_done()
    assert coord.get_room_mode("wz") == "auto"
    assert [c for c in hw.of("persistent_notification", "dismiss") if c["notification_id"] == "ihc_manual_override_wz"]
    assert clears(hw)[-1]["data"]["tag"] == "ihc_manual_override_wz"


async def test_heating_season_push_has_boost_button(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc)
    coord._notify("heating_period_blocked_wz", "IHC: Heizperiode blockiert Wohnzimmer", "…")
    await hass.async_block_till_done()
    p = pushes(hw)[-1]
    assert [a["action"] for a in p["data"]["actions"]] == ["IHC_BOOST__wz"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": "IHC_BOOST__wz"})
    await hass.async_block_till_done()
    assert coord.get_boost_remaining_minutes("wz") > 50


async def test_foreign_and_unknown_actions_are_ignored(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc)
    for action in ("OPEN_GARAGE", "IHC_BOOST__nope", "IHC_DELETE__wz", "IHC_BOOST__", None):
        hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()
    assert coord.get_boost_remaining_minutes("wz") == 0
    assert coord.get_room_mode("wz") == "auto"


async def test_push_test_service(hass, setup_ihc, freezer):
    at(freezer, 23)   # the test ignores quiet hours
    coord, hw = await window_setup(hass, setup_ihc)
    res = await hass.services.async_call(DOMAIN, "push_test", {"targets": ["notify.mobile_app_anna", "mobile_app_old"]},
                                         blocking=True, return_response=True)
    assert res == {"sent": ["mobile_app_anna"], "missing": ["mobile_app_old"]}
    assert pushes(hw)[-1]["data"]["tag"] == "ihc_push_test"
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(DOMAIN, "push_test", {"targets": ["mobile_app_old"]}, blocking=True)


async def test_push_settings_are_checked_and_normalised(hass, setup_ihc, freezer):
    at(freezer, 12)
    coord, hw = await window_setup(hass, setup_ihc)
    for bad in ({"push_quiet_start": "25:00"}, {"push_kinds": ["window", "spam"]}, {"push_targets": "mobile_app_anna"}):
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(DOMAIN, "update_global_settings", bad, blocking=True)
    await hass.services.async_call(DOMAIN, "update_global_settings", {
        "push_targets": ["notify.mobile_app_anna", " "], "push_kinds": ["window"], "push_quiet_start": "",
        "push_quiet_end": "", "push_only_home": True}, blocking=True)
    await cycle(hass, coord)
    cfg = coord.get_config()
    assert cfg["push_targets"] == ["mobile_app_anna"] and cfg["push_kinds"] == ["window"]
    st = next(s for s in hass.states.async_all("sensor") if "push_targets" in s.attributes)
    assert st.attributes["push_targets"] == ["mobile_app_anna"]
    assert st.attributes["push_only_home"] is True and st.attributes["push_quiet_start"] == ""
