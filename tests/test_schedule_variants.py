"""v3.0.0 – plan variants and day coverage (schedule_manager.pick_schedule_groups)."""
from custom_components.intelligent_heating_control.schedule_manager import (
    group_covers_day, pick_schedule_groups,
)

WD = ["mon", "tue", "wed", "thu", "fri"]
P = [{"start": "06:00", "end": "08:00", "mode": "comfort"}]
NORMAL = {"name": "normal", "days": WD + ["sat", "sun"], "periods": P}
KIDS = {"name": "kids", "days": ["sat", "sun"], "periods": P, "condition_entity": "input_boolean.kids",
        "condition_replace": True}
EXTRA = {"name": "homeoffice", "days": WD, "periods": P, "condition_entity": "input_boolean.ho"}
MON, SAT = 0, 5


def cond_from(met):
    def cond(g):
        if not g.get("condition_entity"):
            return None
        return g["name"] in met
    return cond


def names(groups):
    return [g["name"] for g in groups]


def test_without_conditions_everything_applies():
    assert names(pick_schedule_groups([NORMAL], cond_from(set()), MON)) == ["normal"]


def test_unmet_conditional_groups_are_dropped():
    assert names(pick_schedule_groups([NORMAL, KIDS, EXTRA], cond_from(set()), SAT)) == ["normal"]


def test_met_extra_group_comes_first_and_keeps_the_normal_plan():
    # listed below the normal plan, but it must win where both have a period
    assert names(pick_schedule_groups([NORMAL, EXTRA], cond_from({"homeoffice"}), MON)) == ["homeoffice", "normal"]


def test_variant_replaces_the_normal_plan_on_the_days_it_covers():
    assert names(pick_schedule_groups([NORMAL, KIDS], cond_from({"kids"}), SAT)) == ["kids"]


def test_variant_does_not_touch_days_it_does_not_cover():
    assert names(pick_schedule_groups([NORMAL, KIDS], cond_from({"kids"}), MON))[:1] == ["normal"]


def test_variant_without_days_replaces_always():
    # HA schedule entities have no days: weekday None = the variant always covers
    ha_normal = {"name": "normal", "entity": "schedule.a"}
    ha_kids = {"name": "kids", "entity": "schedule.b", "condition_entity": "x", "condition_replace": True}
    assert names(pick_schedule_groups([ha_normal, ha_kids], cond_from({"kids"}), None)) == ["kids"]
    assert names(pick_schedule_groups([ha_normal, ha_kids], cond_from(set()), None)) == ["normal"]


def test_group_covers_day_needs_periods():
    assert group_covers_day(NORMAL, MON)
    assert not group_covers_day(KIDS, MON)
    assert not group_covers_day({"days": WD, "periods": []}, MON)


# ── overnight periods and plan variants (ScheduleManager tail_schedules) ──────
from datetime import datetime  # noqa: E402

from custom_components.intelligent_heating_control.schedule_manager import ScheduleManager  # noqa: E402

NIGHT = {"name": "normal", "days": WD, "periods": [
    {"start": "21:00", "end": "06:00", "mode": "sleep"},
    {"start": "06:00", "end": "08:00", "mode": "comfort"},
]}
KIDS_FRI = {"name": "kids", "days": ["fri", "sat", "sun"], "condition_entity": "input_boolean.kids",
            "condition_replace": True, "periods": [{"start": "07:00", "end": "20:30", "mode": "comfort"}]}
FRI_0300 = datetime(2026, 12, 11, 3, 0)   # a Friday
FRI_2200 = datetime(2026, 12, 11, 22, 0)
SAT_0300 = datetime(2026, 12, 12, 3, 0)


def mgr_at(now, groups, met):
    cond = cond_from(met)
    return ScheduleManager(pick_schedule_groups(groups, cond, now.weekday()),
                           tail_schedules=pick_schedule_groups(groups, cond, (now.weekday() - 1) % 7))


def test_last_night_belongs_to_yesterdays_plan_even_if_a_variant_starts_today():
    # Thursday 21:00-06:00 sleep; on Friday the kids variant replaces the normal plan -
    # Friday 03:00 is still Thursday night
    p = mgr_at(FRI_0300, [NIGHT, KIDS_FRI], {"kids"}).get_active_period(FRI_0300)
    assert p and p["mode"] == "sleep"


def test_replaced_plan_does_not_start_its_night_on_the_variant_day():
    # Friday 22:00: the normal plan's Friday night is replaced by the variant
    assert mgr_at(FRI_2200, [NIGHT, KIDS_FRI], {"kids"}).get_active_period(FRI_2200) is None


def test_replaced_day_leaves_no_tail_into_the_next_morning():
    # Saturday 03:00: Friday was the kids' plan (no night period) - no normal-plan tail
    assert mgr_at(SAT_0300, [NIGHT, KIDS_FRI], {"kids"}).get_active_period(SAT_0300) is None


def test_without_tail_schedules_the_old_single_list_rule_applies():
    p = ScheduleManager([NIGHT]).get_active_period(FRI_0300)
    assert p and p["mode"] == "sleep"
