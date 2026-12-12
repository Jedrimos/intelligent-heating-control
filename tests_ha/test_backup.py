"""v3.0.0 – backup download and restore (export_config with response, import_config).

The panel used to restore a backup by deleting every room and re-adding them one by one
from its own display data: one bad room left the installation without rooms, and room
fields the panel does not show were lost."""
import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.intelligent_heating_control.const import (
    DEFAULT_HEATING_CURVE,
    DEFAULT_HEATING_CURVE_FLAT,
    DOMAIN,
)
from custom_components.intelligent_heating_control.heating_curve import same_curve
from .conftest import room, trv

PLAN = [{"days": ["mon"], "periods": [{"start": "06:00", "end": "08:00", "mode": "comfort"}],
         "condition_type": "guest", "condition_replace": True}]


def _cfg(hass):
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    return {**entry.data, **entry.options}


async def _call(hass, service, data=None, **kw):
    return await hass.services.async_call(DOMAIN, service, data or {}, blocking=True, **kw)


async def test_backup_roundtrip_restores_settings_rooms_and_entities(hass, setup_ihc):
    trv(hass, "climate.trv_wz"); trv(hass, "climate.trv_k")
    await setup_ihc([room(schedules=PLAN, eco_offset=2.5, dewpoint_guard_enabled=True),
                     room("k", "Kueche")], away_temp=15.5)
    backup = await _call(hass, "export_config", return_response=True)
    assert backup["ihc_backup"] == 2
    assert [r["id"] for r in backup["config"]["rooms"]] == ["wz", "k"]

    await _call(hass, "update_global_settings", {"away_temp": 12.0})
    await _call(hass, "remove_room", {"id": "k"})
    await hass.async_block_till_done()
    assert hass.states.get("climate.ihc_kueche") is None

    await _call(hass, "import_config", {"backup": backup})
    await hass.async_block_till_done()
    cfg = _cfg(hass)
    assert cfg["away_temp"] == 15.5
    assert [r["id"] for r in cfg["rooms"]] == ["wz", "k"]
    wz = cfg["rooms"][0]
    # fields the panel never showed survive (they were lost with the old import)
    assert wz["schedules"] == PLAN and wz["eco_offset"] == 2.5 and wz["dewpoint_guard_enabled"] is True
    # same room ids -> same entity ids, automations keep working
    assert hass.states.get("climate.ihc_kueche") is not None


async def test_unusable_backup_changes_nothing(hass, setup_ihc):
    trv(hass, "climate.trv_wz")
    await setup_ihc([room()], away_temp=15.5)
    for bad in ({"config": {"rooms": [{"comfort_temp": 21}]}},      # room without name
                {"config": "nope"}, {}, "nope",
                {"config": {"rooms": [{"name": "x", "schedules": "x"}]}},
                {"config": {"rooms": [{"name": "x", "comfort_temp": "warm"}]}},
                {"config": {"rooms": [{"name": "x", "schedules": [{"periods": [{"start": 6}]}]}]}},
                {"config": {"rooms": [], "heating_curve": {"points": "x"}}},
                {"config": {"rooms": [], "groups": "x"}},
                {"global_settings": [], "rooms": []},
                {"global_settings": {}, "rooms": "x"}):
        with pytest.raises(HomeAssistantError):
            await _call(hass, "import_config", {"backup": bad})
    cfg = _cfg(hass)
    assert [r["id"] for r in cfg["rooms"]] == ["wz"] and cfg["away_temp"] == 15.5
    assert hass.states.get("climate.ihc_wohnzimmer") is not None


async def test_old_panel_backup_is_converted(hass, setup_ihc):
    """Backups made by the panel before 3.0.0: global_settings = raw sensor attributes,
    rooms = the panel's display objects (room_id, null values, runtime fields)."""
    trv(hass, "climate.trv_wz")
    await setup_ihc([room()])
    old = {"version": "1.2.0",
           "global_settings": {"away_temp": 14.0, "total_demand": 55, "rooms": "junk",
                               "heating_curve": {"points": list(DEFAULT_HEATING_CURVE)}},
           "rooms": [{"room_id": "b1", "name": "Bad", "comfort_temp": 22.5, "boost_temp": None,
                      "valve_entities": ["climate.trv_wz"], "current_temp": 20.1, "demand": 30}]}
    await _call(hass, "import_config", {"backup": old})
    await hass.async_block_till_done()
    cfg = _cfg(hass)
    assert cfg["away_temp"] == 14.0 and "total_demand" not in cfg
    assert same_curve(cfg["heating_curve"]["points"], DEFAULT_HEATING_CURVE_FLAT)   # old default
    assert [(r["id"], r["name"], r["comfort_temp"]) for r in cfg["rooms"]] == [("b1", "Bad", 22.5)]
    assert "demand" not in cfg["rooms"][0]
    assert hass.states.get("climate.ihc_wohnzimmer") is None
