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


# ── fixed tariff windows (v3.0.0) ─────────────────────────────────────────────────────
def test_parse_windows_and_bad_parts():
    ws = pp.parse_windows("17:00-20:00, Mo-Fr 06:00-08:00; 22:00–06:00\nSa-So 0-24")
    assert ws == [(None, 1020, 1200), (frozenset({0, 1, 2, 3, 4}), 360, 480), (None, 1320, 360),
                  (frozenset({5, 6}), 0, 1440)]
    assert pp.parse_windows("Fr-Mo 7-9")[0][0] == frozenset({4, 5, 6, 0})      # day range across the weekend
    assert pp.parse_windows("mon-fri 7:30-9")[0][1:] == (450, 540)
    assert pp.bad_windows("17:00-20:00, abends, 25-3, Mo-Xx 1-2, 5-5, 7:61-8") == [
        "abends", "25-3", "Mo-Xx 1-2", "5-5", "7:61-8"]
    assert pp.parse_windows("") == [] and pp.bad_windows("") == []


def test_in_windows_and_level():
    night = pp.parse_windows("Fr 22:00-06:00")
    assert pp.in_windows(night, 4, 23 * 60)            # Friday evening
    assert pp.in_windows(night, 5, 5 * 60)             # Saturday morning belongs to Friday's window
    assert not pp.in_windows(night, 4, 5 * 60)         # Friday morning belongs to Thursday – not listed
    high, low = pp.parse_windows("17-20"), pp.parse_windows("0-24")
    assert pp.tariff_level(high, low, 2, 18 * 60) == "high"     # high wins over low
    assert pp.tariff_level(high, low, 2, 9 * 60) == "low"
    assert pp.tariff_level(high, [], 2, 9 * 60) == "normal"


def test_tariff_slots_feed_the_planner():
    high, low = pp.parse_windows("17:00-20:00"), pp.parse_windows("22:00-06:00")
    slots = pp.tariff_slots(high, low, 2, 15 * 60 + 5)
    assert slots[0][0] < 0 and slots[0][2] == 1.0
    assert [(round(s, 2), round(e, 2), p) for s, e, p, _ in slots][:3] == [
        (-0.08, 1.92, 1.0), (1.92, 4.92, 1.5), (4.92, 6.92, 1.0)]
    assert all(avg == 1.0 for *_, avg in slots)
    blk = pp.next_expensive_block(slots)
    assert blk["start_h"] == pytest.approx(1.92, abs=0.01) and blk["hours"] == 3.0
    # inside the window the planner says "expensive" (the hourly logic lowers the setpoint)
    assert pp.plan_room(pp.tariff_slots(high, low, 2, 18 * 60), None, 0.0, 21.0, 0.5, 1.5)["phase"] == "expensive"
    # shortly before: pre-heat like before an expensive hourly stretch
    plan = pp.plan_room(pp.tariff_slots(high, low, 2, 16 * 60), [1 / 12, 3.0, 0.5], 0.0, 21.0, 0.5, 1.5)
    assert plan["phase"] == "preheat" and plan["boost"] > 0
    # weekend without the weekday window: nothing expensive ahead
    assert pp.next_expensive_block(pp.tariff_slots(pp.parse_windows("Mo-Fr 17-20"), [], 5, 15 * 60)) is None
    assert pp.tariff_slots([], [], 2, 600) == []
