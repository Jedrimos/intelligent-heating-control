"""v2.9 – IHC must not flood the recorder database.

The climate/sensor attributes are a live mirror for the panel (which never reads history).
Until 2.8 they were all recorded (a made-up `_attr_..._excluded_from_recorder` name had no
effect): ~6 KB per room per minute. Measured with the recorder's own serializer."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from homeassistant.components.recorder.db_schema import StateAttributes
from homeassistant.core import EVENT_STATE_CHANGED
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.intelligent_heating_control.climate import RECORDED_ATTRS, IHCRoomClimate

from .conftest import cycle, room, temp_sensor, trv


async def _run_hour(hass, setup_ihc, freezer):
    t = datetime(2026, 11, 24, 10, 0, tzinfo=ZoneInfo("Europe/Berlin"))
    freezer.move_to(t)
    for r in ("wz", "bad"):
        trv(hass, f"climate.trv_{r}", valve_position=30, hvac_action="heating")
        temp_sensor(hass, f"sensor.t_{r}", 19.5)
        hass.states.async_set(f"sensor.h_{r}", "55", {"device_class": "humidity"})
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", humidity_sensor="sensor.h_wz"),
                                 room("bad", "Bad", temp_sensor="sensor.t_bad", humidity_sensor="sensor.h_bad")])
    await cycle(hass, coord, 3)
    events = async_capture_events(hass, EVENT_STATE_CHANGED)
    for _ in range(60):
        t += timedelta(minutes=1)
        freezer.move_to(t)
        await cycle(hass, coord)
    return coord, [e for e in events if e.data["entity_id"].split(".")[1].startswith(("ihc", "intelligent"))]


async def test_every_climate_attribute_is_classified(hass, setup_ihc, freezer):
    coord, events = await _run_hour(hass, setup_ihc, freezer)
    ent = next(e for e in hass.data["entity_components"]["climate"].entities if isinstance(e, IHCRoomClimate))
    unknown = set(ent.extra_state_attributes) - RECORDED_ATTRS - IHCRoomClimate._unrecorded_attributes
    assert not unknown, f"add to RECORDED_ATTRS or _unrecorded_attributes in climate.py: {sorted(unknown)}"


async def test_recorder_stays_small(hass, setup_ihc, freezer):
    coord, events = await _run_hour(hass, setup_ihc, freezer)
    stored = [StateAttributes.shared_attrs_bytes_from_event(e, None) for e in events]
    assert max(len(b) for b in stored) < 1000                     # was ~6 KB per climate state
    # the recorder stores each distinct attribute set once
    assert sum(len(b) for b in set(stored)) < 20_000              # was > 1 MB per hour with 2 rooms
    climate = [e for e in events if e.data["entity_id"].startswith("climate.")]
    rec = StateAttributes.shared_attrs_bytes_from_event(climate[-1], None).decode()
    assert '"current_temperature"' in rec and '"temperature"' in rec   # HA thermostat history kept
    assert '"source"' in rec and "demand_heatmap" not in rec


async def test_learned_data_survives_a_reload(hass, setup_ihc, freezer):
    # v2.9: learning lives in .storage, not the recorder; a reload must save it first
    trv(hass, "climate.trv_wz")
    coord, hw = await setup_ihc([room()])
    await cycle(hass, coord)
    coord._mould_index["wz"] = 1.7                       # changed, no save requested
    entry = coord.config_entry
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    new = hass.data["intelligent_heating_control"][entry.entry_id]
    assert new is not coord and new._mould_index.get("wz") == 1.7


async def test_restart_with_active_boost_does_not_break_setup(hass, setup_ihc, freezer):
    # 2.8.0: a local "from datetime import datetime" inside async_load_runtime_state made
    # `datetime` unbound for the boost/guest restore -> IHC failed to start after a restart
    trv(hass, "climate.trv_wz")
    coord, hw = await setup_ihc([room()])
    await hass.services.async_call("intelligent_heating_control", "boost_room",
                                   {"id": "wz", "duration_minutes": 30}, blocking=True)
    entry = coord.config_entry
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    new = hass.data["intelligent_heating_control"][entry.entry_id]
    assert new.get_boost_remaining_minutes("wz") > 0


async def test_storage_drops_deleted_rooms_and_stays_bounded(hass, setup_ihc, freezer):
    import json
    trv(hass, "climate.trv_wz")
    coord, hw = await setup_ihc([room()])
    await cycle(hass, coord)
    coord._mould_index["gone"] = 3.0                     # learned data of a deleted room
    coord._temp_history["gone"] = [("x", 1.0)] * 168
    data = coord._runtime_state_data()
    assert "gone" not in data["mould_index"] and "gone" not in data["temp_history"]
    assert len(json.dumps(data, default=str)) < 40_000
