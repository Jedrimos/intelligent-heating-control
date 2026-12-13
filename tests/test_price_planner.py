"""v3.0.0 – price_planner: pre-heat before expensive hours, §14a signal."""
import math

import pytest

from custom_components.intelligent_heating_control import price_planner as pp


def day(base=0.25, expensive=(), cheap=(), high=0.50, low=0.12):
    return [high if h in expensive else low if h in cheap else base for h in range(24)]


def test_tomorrow_attribute():
    assert pp.tomorrow_attribute("today_prices") == "tomorrow_prices"
    assert pp.tomorrow_attribute("today") == "tomorrow"
    assert pp.tomorrow_attribute("raw_today") == "raw_tomorrow"
    assert pp.tomorrow_attribute("prices") == "tomorrow_prices"
    assert pp.tomorrow_attribute("") == "tomorrow_prices"


def test_slots_start_with_current_slot_and_reach_into_tomorrow():
    slots = pp.slots_ahead(day(), day(base=0.30), now_minutes=22 * 60 + 30)
    assert slots[0][:2] == (-0.5, 0.5)
    assert slots[1][:2] == (0.5, 1.5)
    assert slots[2][0] == pytest.approx(1.5) and slots[2][3] == pytest.approx(0.30)   # tomorrow, own average
    assert slots[-1][0] < pp.HORIZON_H
    # quarter hours
    q = pp.slots_ahead([0.2] * 96, None, now_minutes=10 * 60 + 20)
    assert q[0][0] == pytest.approx(-5 / 60, abs=1e-3) and q[0][1] - q[0][0] == pytest.approx(0.25)
    assert pp.slots_ahead([], None, 600) == []


def test_next_expensive_block_contiguous_and_against_its_own_day():
    prices = day(expensive=(17, 18, 19))
    slots = pp.slots_ahead(prices, None, now_minutes=14 * 60)
    b = pp.next_expensive_block(slots)
    assert b["start_h"] == pytest.approx(3.0) and b["end_h"] == pytest.approx(6.0) and b["hours"] == pytest.approx(3.0)
    assert b["price"] == pytest.approx(0.50)
    # already inside: start ≤ 0, hours = what is left
    b = pp.next_expensive_block(pp.slots_ahead(prices, None, now_minutes=18 * 60 + 30))
    assert b["start_h"] < 0 and b["hours"] == pytest.approx(1.5)
    # 0.40 would be expensive today (avg 0.25) but not tomorrow (avg 0.40) → no block tomorrow
    slots = pp.slots_ahead(day(), [0.40] * 24, now_minutes=20 * 60)
    assert pp.next_expensive_block(slots) is None
    assert pp.next_expensive_block([]) is None


def test_needed_boost_follows_the_cooling_curve():
    a = 1 / 20          # tau 20 h
    boost = pp.needed_boost(a, t_out=0.0, target=21.0, drop=1.0, hours=4)
    end = 0.0 + (21.0 + boost - 0.0) * math.exp(-a * 4)
    assert end == pytest.approx(20.0, abs=1e-6)
    assert pp.needed_boost(a, 0.0, 21.0, 2.0, 1) == 0.0           # cools less than allowed
    assert pp.needed_boost(a, 25.0, 21.0, 1.0, 4) == 0.0          # warm outside
    assert pp.needed_boost(1 / 100, 0.0, 21.0, 1.0, 4) < pp.needed_boost(1 / 10, 0.0, 21.0, 1.0, 4)


def test_lead_hours_from_the_model():
    # tau 20 h, full heat +3 K/h → about 0.33 h for +1 K, plus margin
    lead = pp.lead_hours(1 / 20, 3.0, 0.0, 21.0, 1.0)
    assert lead == pytest.approx(math.log((60 - 21) / (60 - 22)) * 20 + pp.LEAD_MARGIN_H, abs=1e-6)
    assert pp.lead_hours(1 / 20, None, 0.0, 21.0, 1.0) == pp.FALLBACK_LEAD_H
    assert pp.lead_hours(1 / 20, 0.5, 0.0, 21.0, 1.0) == pp.MAX_LEAD_H     # radiator barely gets there
    assert pp.lead_hours(1 / 20, 3.0, 0.0, 21.0, 0.0) == 0.0


def test_plan_room_waits_then_preheats():
    prices = day(expensive=(17, 18, 19, 20))
    theta = [1 / 12, 3.0, 0.5]           # leaky room
    far = pp.plan_room(pp.slots_ahead(prices, None, 12 * 60), theta, 0.0, 21.0, 2.0, 1.5)
    assert far["phase"] == "waiting" and far["boost"] == 0.0 and far["learned"]
    near = pp.plan_room(pp.slots_ahead(prices, None, 16 * 60 + 30), theta, 0.0, 21.0, 2.0, 1.5)
    assert near["phase"] == "preheat" and near["boost"] == 1.5 and near["block"]["hours"] == pytest.approx(4)
    inside = pp.plan_room(pp.slots_ahead(prices, None, 18 * 60), theta, 0.0, 21.0, 2.0, 1.5)
    assert inside["phase"] == "expensive" and inside["boost"] == 0.0


def test_plan_room_skips_when_not_worth_it():
    theta = [1 / 12, 3.0, 0.5]
    # well insulated room: 4 h cost less than the allowed 2 K
    calm = pp.plan_room(pp.slots_ahead(day(expensive=(17, 18, 19, 20)), None, 16 * 60 + 30),
                        [1 / 80, 3.0, 0.5], 0.0, 21.0, 2.0, 1.5)
    assert calm["phase"] is None and calm["boost"] == 0.0 and calm["block"] is not None
    # a single expensive half hour is not worth it
    q = [0.25] * 96
    q[68] = 0.60
    short = pp.plan_room(pp.slots_ahead(q, None, 16 * 60 + 30), theta, 0.0, 21.0, 2.0, 1.5)
    assert short["boost"] == 0.0
    # no forecast, no outdoor temperature, feature at 0 K
    assert pp.plan_room([], theta, 0.0, 21.0, 2.0, 1.5)["block"] is None
    slots = pp.slots_ahead(day(expensive=(17, 18, 19, 20)), None, 16 * 60 + 30)
    assert pp.plan_room(slots, theta, None, 21.0, 2.0, 1.5)["boost"] == 0.0
    assert pp.plan_room(slots, theta, 0.0, 21.0, 2.0, 0.0)["boost"] == 0.0


def test_plan_room_without_model_uses_cautious_fallback():
    slots = pp.slots_ahead(day(expensive=(17, 18, 19, 20, 21, 22)), None, 15 * 60 + 30)
    res = pp.plan_room(slots, None, -5.0, 21.0, 1.0, 1.5)
    assert res["learned"] is False and res["lead_h"] == pp.FALLBACK_LEAD_H and res["phase"] == "preheat"
    assert 0.5 <= res["boost"] <= 1.5 and res["boost"] * 2 == int(res["boost"] * 2)
    early = pp.plan_room(pp.slots_ahead(day(expensive=(17, 18, 19, 20, 21, 22)), None, 13 * 60), None, -5.0, 21.0, 1.0, 1.5)
    assert early["phase"] == "waiting"


def test_dimming_signal():
    for s in ("on", "ON", "true", "1", "dimmed", "aktiv"):
        assert pp.is_dimmed(s)
    for s in ("off", "unavailable", "", None, "0"):
        assert not pp.is_dimmed(s)
