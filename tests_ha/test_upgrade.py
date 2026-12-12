"""v3.0.0 – update assistant: what changes for an installation updated from 2.x.

Up to 2.8 the curve value replaced every room's Wohlfühltemperatur; now it is only the
weather correction on top of it. The config entry migration 1.2 -> 1.3 keeps the curve
that applied before, the service upgrade_report shows per room "before -> now", and the
panel opens it once until dismiss_upgrade_notice.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

from custom_components.intelligent_heating_control.const import (
    DEFAULT_HEATING_CURVE,
    DEFAULT_HEATING_CURVE_FLAT,
    DOMAIN,
)
from custom_components.intelligent_heating_control.heating_curve import HeatingCurve, same_curve

from .conftest import cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")

# a real curve from a 2.8 installation: absolute targets, 19 °C at 10 °C outside
OLD_OWN_CURVE = {"points": [
    {"outdoor_temp": -15, "target_temp": 24.5}, {"outdoor_temp": -10, "target_temp": 23.5},
    {"outdoor_temp": -5, "target_temp": 21.5}, {"outdoor_temp": 0, "target_temp": 20.5},
    {"outdoor_temp": 5, "target_temp": 19.5}, {"outdoor_temp": 10, "target_temp": 19.0},
    {"outdoor_temp": 15, "target_temp": 18.5},
]}
EVERY_DAY = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


async def _setup(hass, setup_ihc, freezer, rooms=None, outdoor=0.0, **opts):
    freezer.move_to(datetime(2026, 11, 24, 12, 0, tzinfo=BERLIN))
    trv(hass, "climate.trv_wz"); trv(hass, "climate.trv_bad")
    temp_sensor(hass, "sensor.out", outdoor)
    if rooms is None:
        rooms = [room(comfort_temp=21.0), room("bad", "Bad", comfort_temp=18.0)]
    coord, _hw = await setup_ihc(rooms, outdoor_temp_sensor="sensor.out",
                                 outdoor_temp_smoothing_minutes=0, **opts)
    await cycle(hass, coord)
    return coord


async def _report(hass):
    return await hass.services.async_call(DOMAIN, "upgrade_report", {}, blocking=True, return_response=True)


def _entry(hass):
    return hass.config_entries.async_entries(DOMAIN)[0]


def _notice_attrs(hass):
    st = next(s for s in hass.states.async_all("sensor") if "upgrade_notice_pending" in s.attributes)
    return st.attributes["upgrade_notice_version"], st.attributes["upgrade_notice_pending"]


def _rooms(rep):
    return {x["room_id"]: x for x in rep["rooms"]}


async def test_own_curve_before_and_after(hass, setup_ihc, freezer):
    await _setup(hass, setup_ihc, freezer, heating_curve=OLD_OWN_CURVE)
    entry = _entry(hass)
    assert entry.minor_version == 3
    assert same_curve(entry.options["upgrade_notice"]["old_curve"], OLD_OWN_CURVE["points"])
    assert _notice_attrs(hass) == ("3.0.0", True)

    rep = await _report(hass)
    assert rep["available"] and rep["pending"] and rep["version"] == "3.0.0"
    assert rep["outdoor"] == 0.0
    assert rep["correction_now"] == 1.5 and rep["correction_cold"] == 4.5   # 20.5/23.5 - 19.0
    assert rep["steep"] is True and rep["curve_replaced"] is False
    r = _rooms(rep)
    # before: every room got the curve value; now each its own Wohlfühltemperatur + correction
    assert (r["wz"]["old_now"], r["wz"]["new_now"]) == (20.5, 22.5)
    assert (r["bad"]["old_now"], r["bad"]["new_now"]) == (20.5, 19.5)
    assert (r["wz"]["old_cold"], r["wz"]["new_cold"]) == (23.5, 25.5)
    assert (r["bad"]["old_cold"], r["bad"]["new_cold"]) == (23.5, 22.5)
    # with the curve unchanged, the curve value at 10 °C heats like before at any weather
    assert r["wz"]["comfort_like_before"] == 19.0 == r["bad"]["comfort_like_before"]
    assert r["wz"]["between"] is None                                    # no IHC week plan


async def test_old_default_curve_was_replaced(hass, setup_ihc, freezer):
    await _setup(hass, setup_ihc, freezer, heating_curve={"points": list(DEFAULT_HEATING_CURVE)})
    entry = _entry(hass)
    assert same_curve(entry.options["heating_curve"]["points"], DEFAULT_HEATING_CURVE_FLAT)
    # the notice keeps the curve that applied before the migration replaced it
    assert same_curve(entry.options["upgrade_notice"]["old_curve"], DEFAULT_HEATING_CURVE)
    rep = await _report(hass)
    assert rep["curve_replaced"] is True and rep["steep"] is False
    old = round(HeatingCurve(DEFAULT_HEATING_CURVE).get_target_temp(0.0), 1)
    assert _rooms(rep)["wz"]["old_now"] == old
    assert _rooms(rep)["wz"]["new_now"] == 21.5                          # 21 + flat 0.5


async def test_no_saved_curve_means_the_old_default_before(hass, setup_ihc, freezer):
    await _setup(hass, setup_ihc, freezer)
    assert same_curve(_entry(hass).options["upgrade_notice"]["old_curve"], DEFAULT_HEATING_CURVE)
    assert (await _report(hass))["curve_replaced"] is True


async def test_week_plan_between_periods(hass, setup_ihc, freezer):
    plan = [{"days": EVERY_DAY, "periods": [{"start": "06:00", "end": "08:00", "mode": "comfort"}]}]
    await _setup(hass, setup_ihc, freezer, rooms=[room(comfort_temp=21.0, schedules=plan)],
                 heating_curve=OLD_OWN_CURVE)
    between = _rooms(await _report(hass))["wz"]["between"]
    # before: comfort (curve value) between the periods; now Eco = comfort 22.5 - 3
    assert between == {"mode": "eco", "old": 20.5, "new": 19.5}


async def test_comfort_entity_changes_nothing(hass, setup_ihc, freezer):
    hass.states.async_set("input_number.wz_komfort", "20.0")
    await _setup(hass, setup_ihc, freezer, heating_curve=OLD_OWN_CURVE,
                 rooms=[room(comfort_temp=21.0, comfort_temp_entity="input_number.wz_komfort")])
    wz = _rooms(await _report(hass))["wz"]
    assert wz["comfort_entity"] == "input_number.wz_komfort"
    assert wz["old_now"] == wz["new_now"] == 20.0
    assert wz["comfort_like_before"] is None


async def test_new_installation_gets_no_notice(hass, setup_ihc, freezer):
    await _setup(hass, setup_ihc, freezer, _minor_version=3)
    assert "upgrade_notice" not in _entry(hass).options
    assert await _report(hass) == {"available": False}
    assert _notice_attrs(hass) == ("", False)


async def test_installation_without_rooms_gets_no_notice(hass, setup_ihc, freezer):
    await _setup(hass, setup_ihc, freezer, rooms=[])
    assert _entry(hass).minor_version == 3
    assert "upgrade_notice" not in _entry(hass).options


async def test_dismiss_keeps_the_report(hass, setup_ihc, freezer):
    await _setup(hass, setup_ihc, freezer, heating_curve=OLD_OWN_CURVE)
    await hass.services.async_call(DOMAIN, "dismiss_upgrade_notice", {}, blocking=True)
    await hass.async_block_till_done()
    assert _notice_attrs(hass) == ("3.0.0", False)
    rep = await _report(hass)
    assert rep["available"] and not rep["pending"]
    assert _rooms(rep)["wz"]["old_now"] == 20.5                          # old curve still known
    # saving a Wohlfühltemperatur from the assistant is a normal room update
    await hass.services.async_call(DOMAIN, "update_room", {"id": "bad", "comfort_temp": 19.0}, blocking=True)
    assert _rooms(await _report(hass))["bad"]["new_now"] == 20.5         # 19 + 1.5 = like before


async def test_backup_neither_carries_nor_drops_the_notice(hass, setup_ihc, freezer):
    await _setup(hass, setup_ihc, freezer, heating_curve=OLD_OWN_CURVE)
    backup = await hass.services.async_call(DOMAIN, "export_config", {}, blocking=True, return_response=True)
    assert "upgrade_notice" not in backup["config"]
    notice = dict(_entry(hass).options["upgrade_notice"])
    backup["config"]["upgrade_notice"] = {"version": "9.9.9", "old_curve": [], "dismissed": False}
    await hass.services.async_call(DOMAIN, "import_config", {"backup": backup}, blocking=True)
    await hass.async_block_till_done()
    assert _entry(hass).options["upgrade_notice"] == notice


async def test_entry_already_on_1_2_gets_the_notice_once(hass, setup_ihc, freezer):
    """An installation that ran a 3.0 development state (entry 1.2) gets the notice too,
    with the curve it has - and a notice that exists is never replaced."""
    await _setup(hass, setup_ihc, freezer, heating_curve=OLD_OWN_CURVE, _minor_version=2)
    notice = _entry(hass).options["upgrade_notice"]
    assert same_curve(notice["old_curve"], OLD_OWN_CURVE["points"]) and notice["dismissed"] is False
