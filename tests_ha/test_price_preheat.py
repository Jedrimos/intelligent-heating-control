"""v3.0.0 – pre-heating before expensive power (price_planner.py) and §14a dimming, in a real
HA core with a frozen clock (Europe/Berlin)."""
from datetime import datetime
from zoneinfo import ZoneInfo

from .conftest import DOMAIN, cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")
LEAKY = {"theta": [1 / 12, 3.0, 0.5], "P": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "n": 200, "err2": 0.0}


def at(freezer, hh, mm=0, day=24):
    freezer.move_to(datetime(2026, 11, day, hh, mm, tzinfo=BERLIN))


def prices(expensive=(17, 18, 19, 20), base=0.25, high=0.55):
    return [high if h in expensive else base for h in range(24)]


def base(hass, rid="wz", t=21.0):
    trv(hass, f"climate.trv_{rid}", current=t, hvac_action="idle", valve_position=0)
    temp_sensor(hass, f"sensor.t_{rid}", t)


async def setup(hass, setup_ihc, rooms=None, today=None, tomorrow=None, **opts):
    temp_sensor(hass, "sensor.out", 0.0)
    attrs = {"today_prices": today if today is not None else prices()}
    if tomorrow is not None:
        attrs["tomorrow_prices"] = tomorrow
    hass.states.async_set("sensor.price", "0.25", attrs)
    options = dict(energy_price_entity="sensor.price", energy_price_eco_offset=2.0,
                   price_preheat_enabled=True, price_preheat_max_k=1.5, outdoor_temp_sensor="sensor.out")
    options.update(opts)
    coord, hw = await setup_ihc(rooms or [room(temp_sensor="sensor.t_wz")], **options)
    return coord, hw


def adj(rd, key):
    return next((a["delta"] for a in rd.get("target_adjustments") or [] if a["key"] == key), None)


async def test_preheats_shortly_before_the_expensive_stretch(hass, setup_ihc, freezer):
    at(freezer, 16, 30)
    base(hass)
    coord, hw = await setup(hass, setup_ihc)
    coord._thermal_models["wz"] = dict(LEAKY)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "price_preheat") == 1.5
    pp = hass.states.get("climate.ihc_wohnzimmer").attributes["price_preheat"]
    assert pp["phase"] == "preheat" and pp["boost"] == 1.5 and pp["learned"] is True
    assert pp["start"].startswith("2026-11-24T17:00") and pp["hours"] == 4
    assert hw.last_temp("climate.trv_wz") >= rd["target_base"] + 1.5 - 0.25
    plan = next(s for s in hass.states.async_all("sensor") if "price_plan" in s.attributes).attributes["price_plan"]
    assert plan["preheating"] == ["wz"] and plan["now"] is False and plan["start"].startswith("2026-11-24T17:00")

    # "Ist alles in Ordnung?" / "Was macht die Heizung?" mention it
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "status", "language": "de"},
                                          blocking=True, return_response=True)
    assert any("Ab 17:00 wird Strom teuer" in ln and "Wohnzimmer" in ln for ln in resp["lines"])
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "why", "name": "Wohnzimmer", "language": "de"},
                                          blocking=True, return_response=True)
    assert "Vorheizen vor teurem Strom" in resp["answer"]


async def test_waits_far_ahead_and_lowers_inside(hass, setup_ihc, freezer):
    at(freezer, 12)
    base(hass)
    coord, _ = await setup(hass, setup_ihc)
    coord._thermal_models["wz"] = dict(LEAKY)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "price_preheat") is None and rd["price_preheat"]["phase"] == "waiting"
    at(freezer, 18)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert rd["price_preheat"] is None and adj(rd, "price") == -2.0
    assert coord.data["price_plan"]["now"] is True


async def test_off_by_default_and_not_in_setback_rooms(hass, setup_ihc, freezer):
    at(freezer, 16, 30)
    base(hass)
    base(hass, "sz")
    coord, _ = await setup(hass, setup_ihc, rooms=[room(temp_sensor="sensor.t_wz"),
                                                   room("sz", "Schlafzimmer", temp_sensor="sensor.t_sz")],
                           price_preheat_enabled=False)
    coord._thermal_models["wz"] = dict(LEAKY)
    await cycle(hass, coord)
    assert adj(coord.data["rooms"]["wz"], "price_preheat") is None
    assert coord.data["price_plan"] is None

    await hass.services.async_call(DOMAIN, "update_global_settings", {"price_preheat_enabled": True}, blocking=True)
    await hass.async_block_till_done()
    await hass.services.async_call(DOMAIN, "set_room_mode", {"id": "sz", "mode": "eco"}, blocking=True)
    coord._thermal_models["wz"] = dict(LEAKY)
    coord._thermal_models["sz"] = dict(LEAKY)
    await cycle(hass, coord)
    assert adj(coord.data["rooms"]["wz"], "price_preheat") == 1.5
    assert adj(coord.data["rooms"]["sz"], "price_preheat") is None      # eco room keeps its set-back


async def test_tomorrows_prices_and_fallback_without_model(hass, setup_ihc, freezer):
    at(freezer, 22, 30)
    base(hass)
    coord, _ = await setup(hass, setup_ihc, today=prices(expensive=()),
                           tomorrow=prices(expensive=(0, 1, 2)), energy_price_eco_offset=0.5)
    await cycle(hass, coord)
    pp = coord.data["rooms"]["wz"]["price_preheat"]
    assert pp["phase"] == "preheat" and pp["learned"] is False and pp["start"].startswith("2026-11-25T00:00")
    assert adj(coord.data["rooms"]["wz"], "price_preheat") == 1.5
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "status", "language": "de"},
                                          blocking=True, return_response=True)
    assert any("morgen 00:00" in ln for ln in resp["lines"])


async def test_grid_dimming_lowers_and_blocks_extra_heat(hass, setup_ihc, freezer):
    at(freezer, 16, 30)
    base(hass)
    hass.states.async_set("binary_sensor.dimm", "off")
    hass.states.async_set("sensor.power", "500", {"unit_of_measurement": "W"})
    coord, _ = await setup(hass, setup_ihc, grid_dimming_entity="binary_sensor.dimm", grid_dimming_offset=1.0,
                           load_shed_power_entity="sensor.power", load_shed_limit_w=3000, load_shed_offset=2.0)
    coord._thermal_models["wz"] = dict(LEAKY)
    await cycle(hass, coord)
    assert adj(coord.data["rooms"]["wz"], "price_preheat") == 1.5 and not coord.data["grid_dimming_active"]

    hass.states.async_set("binary_sensor.dimm", "on")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "price_preheat") is None and adj(rd, "grid_dimming") == -1.0
    assert hass.states.get("sensor.ihc_gesamtanforderung").attributes["grid_dimming_active"] is True
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "status", "language": "de"},
                                          blocking=True, return_response=True)
    assert any("§14a" in ln for ln in resp["lines"])

    # load shedding at the same time: the larger reduction, not both
    hass.states.async_set("sensor.power", "4000", {"unit_of_measurement": "W"})
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "load_shed") == -2.0 and adj(rd, "grid_dimming") is None

    # dimming ends, load shedding gone (its release delay runs on the monotonic clock)
    hass.states.async_set("binary_sensor.dimm", "off")
    hass.states.async_set("sensor.power", "500", {"unit_of_measurement": "W"})
    coord._load_shed_active = False
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "grid_dimming") is None and adj(rd, "load_shed") is None
    assert adj(rd, "price_preheat") == 1.5


async def test_cheap_hour_boost_suppressed_while_dimmed(hass, setup_ihc, freezer):
    at(freezer, 3)
    base(hass)
    hass.states.async_set("binary_sensor.dimm", "on")
    cheap = prices(expensive=())
    cheap[3] = 0.10
    coord, _ = await setup(hass, setup_ihc, today=cheap, grid_dimming_entity="binary_sensor.dimm",
                           price_preheat_enabled=False)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "price") is None and adj(rd, "grid_dimming") == -1.0


async def test_fixed_tariff_windows_without_hourly_prices(hass, setup_ihc, freezer):
    """HT/NT tariff or §14a module 3: no price sensor, only fixed windows (Tue 24 Nov 2026)."""
    at(freezer, 16, 30)
    base(hass)
    temp_sensor(hass, "sensor.out", 0.0)
    coord, hw = await setup_ihc([room(temp_sensor="sensor.t_wz")], outdoor_temp_sensor="sensor.out",
                                energy_price_eco_offset=2.0, price_preheat_enabled=True, price_preheat_max_k=1.5,
                                tariff_high_windows="17:00-20:00", tariff_low_windows="Mo-Fr 22:00-06:00")
    coord._thermal_models["wz"] = dict(LEAKY)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "price_preheat") == 1.5 and rd["price_preheat"]["phase"] == "preheat"
    attrs = next(s for s in hass.states.async_all("sensor") if "price_plan" in s.attributes).attributes
    plan = attrs["price_plan"]
    assert plan["source"] == "tariff" and plan["start"].startswith("2026-11-24T17:00")
    assert plan["end"].startswith("2026-11-24T20:00") and attrs["tariff_level"] == "normal"
    resp = await hass.services.async_call(DOMAIN, "ask", {"topic": "status", "language": "de"},
                                          blocking=True, return_response=True)
    assert any("Ab 17:00 gilt der Hochtarif" in ln and "Wohnzimmer" in ln for ln in resp["lines"])

    # in the high-tariff window: eco reduction, the planner says "now"
    at(freezer, 18)
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "price") == -2.0 and rd["price_preheat"] is None
    assert coord.data["price_plan"]["now"] is True and coord.data["tariff_level"] == "high"
    # low tariff (Tuesday night): cheap → heat boost
    at(freezer, 23)
    await cycle(hass, coord)
    assert coord.data["tariff_level"] == "low" and adj(coord.data["rooms"]["wz"], "price") == 1.0
    # Saturday night: the low-tariff window is Mo-Fr only (Friday's reaches into Saturday morning)
    at(freezer, 23, day=28)
    await cycle(hass, coord)
    assert coord.data["tariff_level"] == "normal" and adj(coord.data["rooms"]["wz"], "price") is None


async def test_hourly_prices_win_over_tariff_windows(hass, setup_ihc, freezer):
    at(freezer, 10, 30)
    base(hass)
    coord, _ = await setup(hass, setup_ihc, tariff_high_windows="10:00-12:00")
    await cycle(hass, coord)
    rd = coord.data["rooms"]["wz"]
    assert adj(rd, "price") is None                      # 10:30 is a normal hour in the price list
    assert coord.data["price_plan"]["source"] == "prices"
    assert coord.data["price_plan"]["start"].startswith("2026-11-24T17:00")
