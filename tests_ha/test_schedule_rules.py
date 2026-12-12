"""v2.9.0 – schedule rules: Wohlfühltemperatur per room, temperature outside the heating
times, plan variants, guest plan, calendar conditions, optimum stop."""
from .test_bugsweep import at, base
from .conftest import cycle, room

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def period(start, end, mode="comfort", **kw):
    return {"start": start, "end": end, "mode": mode, "temperature": 21.0, "offset": 0.0, **kw}


def outdoor(hass, v):
    hass.states.async_set("sensor.out", str(v), {"device_class": "temperature", "unit_of_measurement": "°C"})


async def test_wohlfuehltemperatur_of_each_room_is_used(hass, setup_ihc, freezer):
    """With an outdoor temperature every room heated to the curve value: a kitchen set to
    18 °C got the same 20.5 °C as the living room."""
    at(freezer, 12)
    base(hass); base(hass, "k")
    outdoor(hass, 10)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", comfort_temp=21.0),
                                 room("k", "Kueche", temp_sensor="sensor.t_k", comfort_temp=18.0)],
                                outdoor_temp_sensor="sensor.out")
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["comfort_temp_eff"] == 21.0
    assert coord.data["rooms"]["k"]["comfort_temp_eff"] == 18.0
    assert hw.last_temp("climate.trv_k") == 18.0
    assert coord.data["curve_correction"] == 0      # shown in the dashboard instead of the raw curve
    # colder outside: both get the same weather correction on top of their own value
    outdoor(hass, -10)
    await cycle(hass, coord)
    wz, k = coord.data["rooms"]["wz"]["comfort_temp_eff"], coord.data["rooms"]["k"]["comfort_temp_eff"]
    assert wz > 21.0 and round(wz - k, 2) == 3.0


async def test_outside_heating_times_room_drops_to_eco(hass, setup_ihc, freezer):
    """Outside the periods of a weekly plan the room fell through to the curve, i.e. comfort
    all day long - the plan saved nothing."""
    at(freezer, 12)
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz",
                                      schedules=[{"days": ALL, "periods": [period("06:00", "08:00")]}])])
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["source"] == "schedule_eco", rd["source"]
    assert rd["target_temp"] == rd["eco_temp_eff"] < rd["comfort_temp_eff"]
    at(freezer, 7)
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule"


async def test_day_without_a_plan_keeps_the_wohlfuehltemperatur(hass, setup_ihc, freezer):
    at(freezer, 12, day=28)      # Saturday 2026-11-28
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz",
                                      schedules=[{"days": ["mon"], "periods": [period("06:00", "08:00")]}])])
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "heating_curve"


async def test_outside_heating_times_away_is_not_eco(hass, setup_ihc, freezer):
    """The choice "Abwesend-Temperatur" for outside the heating times used to give eco."""
    at(freezer, 12)
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", ha_schedule_off_mode="away",
                                      schedules=[{"days": ALL, "periods": [period("06:00", "08:00")]}])])
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["source"] == "schedule_away", rd["source"]
    assert rd["target_temp"] == rd["away_temp_eff"]


async def test_conditional_group_wins_even_when_listed_below(hass, setup_ihc, freezer):
    at(freezer, 7)
    base(hass)
    hass.states.async_set("input_boolean.gaeste", "on")
    scheds = [{"days": ALL, "periods": [period("06:00", "09:00", "eco")]},
              {"days": ALL, "periods": [period("06:00", "09:00", "comfort")],
               "condition_entity": "input_boolean.gaeste", "condition_state": "on"}]
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", schedules=scheds)])
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["schedule_mode"] == "comfort"


async def test_plan_variant_replaces_the_normal_plan(hass, setup_ihc, freezer):
    """"When the kids are here there is another plan": the normal plan's periods must not
    keep heating in between."""
    at(freezer, 7)
    base(hass)
    hass.states.async_set("binary_sensor.kids_da", "on")
    scheds = [{"days": ALL, "periods": [period("06:00", "08:00")]},
              {"days": ALL, "periods": [period("09:00", "20:00")], "condition_entity": "binary_sensor.kids_da",
               "condition_state": "on", "condition_replace": True}]
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", schedules=scheds)])
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule_eco"     # 07:00 not in the kids plan
    at(freezer, 10)
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule"
    hass.states.async_set("binary_sensor.kids_da", "off")
    at(freezer, 7, day=25)
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule"          # normal plan again


async def test_last_night_is_not_cut_off_by_a_variant_starting_today(hass, setup_ihc, freezer):
    """Thursday 21:00-06:00 sleep; on Friday the kids variant replaces the normal plan. Friday
    03:00 is still Thursday night - the variant used to cut the night off at midnight."""
    at(freezer, 3, day=27)       # Friday 2026-11-27
    base(hass)
    hass.states.async_set("binary_sensor.kids_da", "on")
    scheds = [{"days": ["mon", "tue", "wed", "thu", "fri"], "periods": [period("21:00", "06:00", "sleep")]},
              {"days": ["fri", "sat", "sun"], "periods": [period("07:00", "20:30")],
               "condition_entity": "binary_sensor.kids_da", "condition_state": "on", "condition_replace": True}]
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", schedules=scheds)])
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["source"] == "schedule", rd["source"]
    assert rd["target_temp"] == rd["sleep_temp_eff"]
    at(freezer, 22, day=27)      # Friday night itself belongs to the kids plan: no sleep period
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule_eco"


async def test_guest_plan_is_used_in_guest_mode(hass, setup_ihc, freezer):
    at(freezer, 12)
    base(hass); base(hass, "k")
    guest = [{"days": ALL, "periods": [period("16:00", "23:00")], "condition_type": "guest", "condition_replace": True},
             {"days": ALL, "periods": [period("06:00", "08:00")]}]
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", schedules=guest),
                                 room("k", "Kueche", temp_sensor="sensor.t_k")])
    coord.activate_guest_mode(0)          # no time limit
    await hass.async_block_till_done()
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule_eco"     # guest plan: heats from 16:00
    assert coord.data["rooms"]["k"]["source"] == "guest_mode"        # no guest plan: comfort
    at(freezer, 17)
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule"


async def test_calendar_event_with_keyword_switches_the_plan(hass, setup_ihc, freezer):
    at(freezer, 10)
    base(hass)
    hass.states.async_set("calendar.familie", "on", {"message": "Kids Wochenende", "description": ""})
    scheds = [{"days": ALL, "periods": [period("06:00", "08:00")]},
              {"days": ALL, "periods": [period("09:00", "20:00")], "condition_entity": "calendar.familie",
               "condition_keyword": "kids", "condition_replace": True}]
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", schedules=scheds)])
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule"
    hass.states.async_set("calendar.familie", "on", {"message": "Zahnarzt", "description": ""})
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule_eco"


async def test_ha_schedule_variant_replaces_unconditional_entry(hass, setup_ihc, freezer):
    at(freezer, 10)
    base(hass)
    hass.states.async_set("schedule.normal", "on")
    hass.states.async_set("schedule.kids", "off")
    hass.states.async_set("binary_sensor.kids_da", "on")
    ha = [{"entity": "schedule.normal", "mode": "comfort"},
          {"entity": "schedule.kids", "mode": "comfort", "condition_entity": "binary_sensor.kids_da",
           "condition_state": "on", "condition_replace": True}]
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", ha_schedules=ha)])
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "ha_schedule_eco"
    hass.states.async_set("binary_sensor.kids_da", "off")
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "ha_schedule"


async def test_optimum_stop_keeps_the_current_target(hass, setup_ihc, freezer):
    """Optimum stop used to switch off whenever the room would coast down to the NEXT
    (lower) target - giving up comfort for the rest of the period. The first 2.9.0 fix
    measured from the target itself and could then never trigger: it only runs with
    demand > 0, i.e. below target - deadband. Checked in a real cycle, not by a direct call."""
    at(freezer, 21, 0)                                   # period 17-22: 60 min left
    base(hass, t=20.4)                                   # target 21, deadband 0.5 -> demand > 0
    outdoor(hass, 10)                                    # curve correction 0
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz",
                                      schedules=[{"days": ALL, "periods": [period("17:00", "22:00")]}])],
                                outdoor_temp_sensor="sensor.out", outdoor_temp_smoothing_minutes=0,
                                optimum_start_enabled=True)
    coord.get_avg_cooling_rate = lambda rid: 0.15        # fast: 1.6 K lost in the hour -> keep heating
    await cycle(hass, coord)
    wz = coord.data["rooms"]["wz"]
    assert wz["target_temp"] == 21.0
    assert wz["optimum_stop_active"] is False and wz["demand"] > 0
    coord.get_avg_cooling_rate = lambda rid: 0.005       # slow: ends at 20.4 - 0.05 >= 20.0 -> stop
    await cycle(hass, coord)
    wz = coord.data["rooms"]["wz"]
    assert wz["optimum_stop_active"] is True and wz["demand"] == 0


async def test_optimum_stop_ignores_a_period_on_another_day(hass, setup_ihc, freezer):
    """The successor used to be found by comparing clock strings: Wednesday's 22:00 period
    counted as the direct follow-up of Tuesday's period ending at 22:00, so the room seemed
    to stay warm and optimum stop never coasted. After Tuesday 22:00 the room drops to eco."""
    at(freezer, 21, 0)                                   # Tuesday, period 17-22: 60 min left
    base(hass, t=20.4)
    outdoor(hass, 10)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz", schedules=[
        {"days": ["tue"], "periods": [period("17:00", "22:00")]},
        {"days": ["wed"], "periods": [period("22:00", "23:00")]}])],
        outdoor_temp_sensor="sensor.out", outdoor_temp_smoothing_minutes=0,
        optimum_start_enabled=True)
    coord.get_avg_cooling_rate = lambda rid: 0.005
    await cycle(hass, coord)
    wz = coord.data["rooms"]["wz"]
    assert wz["optimum_stop_active"] is True and wz["demand"] == 0


async def test_plan_variant_saved_by_the_panel_survives_and_applies(hass, setup_ihc, freezer):
    """The panel saves groups with the new condition fields through update_room - they must
    be stored unchanged and used after the reload."""
    at(freezer, 10)
    base(hass)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")])
    hass.states.async_set("calendar.familie", "on", {"message": "Kids da", "description": ""})
    scheds = [{"days": ALL, "periods": [period("06:00", "08:00")]},
              {"name": "Kids da", "days": ALL, "periods": [period("09:00", "20:00")],
               "condition_type": "calendar", "condition_entity": "calendar.familie",
               "condition_state": "on", "condition_keyword": "kids", "condition_replace": True}]
    await hass.services.async_call("intelligent_heating_control", "update_room",
                                   {"id": "wz", "schedules": scheds, "ha_schedule_off_mode": "sleep"}, blocking=True)
    await hass.async_block_till_done()
    coord = hass.data["intelligent_heating_control"][hass.config_entries.async_entries("intelligent_heating_control")[0].entry_id]
    stored = coord.get_room_config("wz")["schedules"][1]
    assert stored["condition_type"] == "calendar" and stored["condition_replace"] is True
    assert stored["condition_keyword"] == "kids"
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule"
    hass.states.async_set("calendar.familie", "off", {"message": "", "description": ""})
    await cycle(hass, coord)
    assert coord.data["rooms"]["wz"]["source"] == "schedule_sleep"   # normal plan, 10:00 = outside
