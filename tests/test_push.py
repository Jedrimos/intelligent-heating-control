"""v3.0.0 – push.py (HA-free): kinds, buttons, quiet hours, payloads."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "ihc_push", Path(__file__).resolve().parent.parent / "custom_components/intelligent_heating_control/push.py")
push = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(push)


def test_kind_and_room_of_keys():
    assert push.kind_of("window_open_wz") == "window" and push.room_of("window_open_wz") == "wz"
    assert push.kind_of("heating_period_blocked_bad_og") == "heating_period"
    assert push.room_of("heating_period_blocked_bad_og") == "bad_og"
    assert push.kind_of("weekly_report") == "reports" and push.room_of("weekly_report") is None
    assert push.kind_of("sensor_stale_wz") is None


def test_actions_round_trip():
    acts = push.actions_for("window", "window_open_wz", "wz", en=True)
    assert acts == [{"action": "IHC_SNOOZE__window_open_wz", "title": "Remind me in 30 min"}]
    assert push.parse_action(acts[0]["action"]) == ("SNOOZE", "window_open_wz")
    assert push.actions_for("heating_period", "heating_period_blocked_wz", "wz")[0]["action"] == "IHC_BOOST__wz"
    assert push.actions_for("manual", "manual_override_wz", "wz")[0]["title"] == "Zurück auf Auto"
    assert push.actions_for("mould", "mould_risk_wz", "wz") == []


def test_parse_action_rejects_everything_else():
    for bad in (None, 3, "", "OPEN_GARAGE", "IHC_", "IHC_BOOST", "IHC_BOOST__", "IHC_DROP__wz", "ihc_BOOST__wz"):
        assert push.parse_action(bad) is None


def test_quiet_hours():
    assert push.in_quiet_hours("23:30", "22:00", "07:00")
    assert push.in_quiet_hours("06:59", "22:00", "07:00")
    assert not push.in_quiet_hours("07:00", "22:00", "07:00")
    assert not push.in_quiet_hours("12:00", "22:00", "07:00")
    assert push.in_quiet_hours("13:00", "12:30", "14:00")
    assert not push.in_quiet_hours("23:00", "", "07:00")
    assert not push.in_quiet_hours("23:00", "22:00", "22:00")
    assert not push.in_quiet_hours("23:00", "nonsense", "07:00")


def test_valid_time():
    assert push.valid_time("") and push.valid_time("7:05") and push.valid_time("23:59")
    assert not push.valid_time("24:00") and not push.valid_time("12:60") and not push.valid_time("abc")


def test_service_and_tracker_names():
    assert push.service_name("notify.mobile_app_pixel_8") == "mobile_app_pixel_8"
    assert push.service_name(" mobile_app_x ") == "mobile_app_x"
    assert push.tracker_for("notify.mobile_app_pixel_8") == "device_tracker.pixel_8"
    assert push.tracker_for("telegram") is None


def test_payloads():
    p = push.payload("IHC: **Bad**", "In **Bad** ist `x` feucht", "ihc_ventilate_bad", [])
    assert p == {"title": "IHC: Bad", "message": "In Bad ist x feucht", "data": {"tag": "ihc_ventilate_bad", "group": "ihc"}}
    assert push.clear_payload("ihc_x") == {"message": "clear_notification", "data": {"tag": "ihc_x"}}
