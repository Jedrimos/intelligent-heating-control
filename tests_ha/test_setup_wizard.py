"""v3.0.0 – the panel's „Anlage einrichten“ assistant (_showSetupWizard in 08_modals.js) stores
everything with one update_global_settings call plus update_room per changed room. These are the
exact payloads the panel sends (checked in the browser); here they must land in a real HA core."""
from .conftest import DOMAIN, cycle, room, temp_sensor, trv


def demand_attrs(hass):
    return next(s for s in hass.states.async_all("sensor") if "design_flow_defaults" in s.attributes).attributes


async def _setup(hass, setup_ihc):
    for rid in ("wz", "bad"):
        trv(hass, f"climate.trv_{rid}")
        temp_sensor(hass, f"sensor.t_{rid}", 20.0)
    temp_sensor(hass, "sensor.out", 0.0)
    temp_sensor(hass, "sensor.vorlauf", 45.0)
    for eid in ("switch.heizungspumpe", "switch.fbh_bad"):
        hass.states.async_set(eid, "off")
    hass.states.async_set("number.boiler_vorlauf_soll", "50", {"min": 20, "max": 80, "step": 1})
    return await setup_ihc([room(temp_sensor="sensor.t_wz"),
                            room("bad", "Bad", temp_sensor="sensor.t_bad", valve_entity="climate.trv_bad",
                                 valve_entities=["climate.trv_bad"])],
                           outdoor_temp_sensor="sensor.out", heating_system="gas")


async def test_wizard_payload_sets_up_the_heating_system(hass, setup_ihc):
    coord, _ = await _setup(hass, setup_ihc)
    attrs = demand_attrs(hass)
    # the "don't know" choice shows the heat source's own design flow temperature
    assert attrs["design_flow_defaults"] == {"gas": 60, "oil": 65, "pellets": 65, "heatpump": 40,
                                             "district": 65, "electric": 55}

    await hass.services.async_call(DOMAIN, "update_global_settings", {
        "heating_system": "heatpump", "design_flow_temp": 50, "flow_temp_sensor": "sensor.vorlauf",
        "boiler_switch_entity": "switch.heizungspumpe", "flow_control_enabled": True,
        "flow_control_target": "entity", "flow_control_entity": "number.boiler_vorlauf_soll",
        "flow_control_mode": "setpoint", "flow_control_gateway": "",
    }, blocking=True)
    await hass.services.async_call(DOMAIN, "update_room", {
        "id": "bad", "heating_type": "floor", "floor_actuators": ["switch.fbh_bad"],
    }, blocking=True)
    await hass.async_block_till_done()
    await cycle(hass, coord)

    opts = hass.config_entries.async_entries(DOMAIN)[0].options
    assert opts["heating_system"] == "heatpump" and opts["design_flow_temp"] == 50
    assert opts["flow_temp_sensor"] == "sensor.vorlauf"
    assert opts["boiler_switch_entity"] == "switch.heizungspumpe"
    assert opts["flow_control_enabled"] is True and opts["flow_control_target"] == "entity"
    assert opts["flow_control_entity"] == "number.boiler_vorlauf_soll"
    bad = next(r for r in coord.get_rooms() if r["id"] == "bad")
    assert bad["heating_type"] == "floor" and bad["floor_actuators"] == ["switch.fbh_bad"]
    assert next(r for r in coord.get_rooms() if r["id"] == "wz").get("heating_type", "radiator") == "radiator"

    attrs = demand_attrs(hass)
    assert attrs["heating_system"] == "heatpump" and attrs["design_flow_temp"] == 50
    assert attrs["boiler_switch_entity"] == "switch.heizungspumpe"
    assert attrs["flow_control_enabled"] is True and attrs["flow_control_entity"] == "number.boiler_vorlauf_soll"
    assert coord.data["rooms"]["bad"]["heating_type"] == "floor"
    assert hass.states.get("climate.ihc_bad").attributes["floor_actuators"] == ["switch.fbh_bad"]


async def test_wizard_switching_things_off_again(hass, setup_ihc):
    """Automatic flow temperature, no relay, no flow control, floor room back to radiators –
    the flow-control target stays stored (the wizard leaves it out when switched off)."""
    coord, _ = await _setup(hass, setup_ihc)
    await hass.services.async_call(DOMAIN, "update_global_settings", {
        "heating_system": "gas", "design_flow_temp": 55, "flow_temp_sensor": "sensor.vorlauf",
        "boiler_switch_entity": "switch.heizungspumpe", "flow_control_enabled": True,
        "flow_control_target": "opentherm_gw", "flow_control_entity": "", "flow_control_mode": "setpoint",
        "flow_control_gateway": "otgw",
    }, blocking=True)
    await hass.services.async_call(DOMAIN, "update_room", {
        "id": "bad", "heating_type": "floor", "floor_actuators": ["switch.fbh_bad"]}, blocking=True)
    await hass.async_block_till_done()

    await hass.services.async_call(DOMAIN, "update_global_settings", {
        "heating_system": "oil", "design_flow_temp": 0, "flow_temp_sensor": "",
        "boiler_switch_entity": "", "flow_control_enabled": False,
    }, blocking=True)
    await hass.services.async_call(DOMAIN, "update_room", {"id": "bad", "heating_type": "radiator"}, blocking=True)
    await hass.async_block_till_done()
    await cycle(hass, coord)

    opts = hass.config_entries.async_entries(DOMAIN)[0].options
    assert opts["heating_system"] == "oil" and opts["design_flow_temp"] == 0
    assert opts["flow_temp_sensor"] == "" and opts["boiler_switch_entity"] == ""
    assert opts["flow_control_enabled"] is False
    assert opts["flow_control_target"] == "opentherm_gw" and opts["flow_control_gateway"] == "otgw"
    assert next(r for r in coord.get_rooms() if r["id"] == "bad")["heating_type"] == "radiator"
    assert coord.data["rooms"]["bad"]["heating_type"] == "radiator"
    attrs = demand_attrs(hass)
    assert attrs["heating_system"] == "oil" and attrs["flow_control_enabled"] is False
