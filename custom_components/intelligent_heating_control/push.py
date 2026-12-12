"""v3.0.0 – push to phones (Home Assistant companion app), HA-free helpers.

IHC's notifications (bell) can additionally go to phones as push messages through the
``notify.mobile_app_*`` services of the companion app. Each push carries a tag (the
notification id), so it can be removed from the phone again when the bell notification is
dismissed ("clear_notification"), and – where it makes sense – action buttons whose
``mobile_app_notification_action`` event the coordinator handles.

Everything here is pure: which kind a notification is, which buttons it gets, the quiet
hours and the payloads. The coordinator does the sending (coordinator._push*).
"""
from __future__ import annotations

import re
from typing import Optional

# Kinds the user can switch on/off, in the order the settings card lists them
KINDS = ("window", "ventilate", "mould", "heating_period", "warmup_stall", "manual", "reports")
DEFAULT_KINDS = ["window", "ventilate", "mould", "heating_period", "warmup_stall"]

# Notification key prefix (coordinator._notify key, without "ihc_") -> kind.
# The rest of the key is the room id (empty for reports).
_PREFIXES = (
    ("window_open_", "window"),
    ("ventilate_", "ventilate"),
    ("mould_risk_", "mould"),
    ("heating_period_blocked_", "heating_period"),
    ("warmup_stall_", "warmup_stall"),
    ("manual_override_", "manual"),
    ("weekly_report", "reports"),
    ("monthly_report", "reports"),
)

ACTION_PREFIX = "IHC_"
SNOOZE_MINUTES = 30
BOOST_MINUTES = 60
VERBS = ("BOOST", "AUTO", "SNOOZE")


def kind_of(key: str) -> Optional[str]:
    """The kind of a notification key, or None (not pushed)."""
    for prefix, kind in _PREFIXES:
        if key.startswith(prefix):
            return kind
    return None


def room_of(key: str) -> Optional[str]:
    """The room id inside a notification key, None for keys without a room."""
    for prefix, kind in _PREFIXES:
        if key.startswith(prefix):
            rest = key[len(prefix):]
            return rest or None
    return None


def action_id(verb: str, arg: str) -> str:
    return f"{ACTION_PREFIX}{verb}__{arg}"


def parse_action(action) -> Optional[tuple[str, str]]:
    """(verb, argument) of an IHC action id, None for anything else (other integrations'
    actions arrive on the same event)."""
    if not isinstance(action, str) or not action.startswith(ACTION_PREFIX):
        return None
    verb, sep, arg = action[len(ACTION_PREFIX):].partition("__")
    if not sep or verb not in VERBS or not arg:
        return None
    return verb, arg


def actions_for(kind: str, key: str, room_id: Optional[str], en: bool = False) -> list[dict]:
    """Buttons of a push: only actions that help right away and need no further input."""
    t = (lambda de, e: e) if en else (lambda de, e: de)
    if kind in ("window", "ventilate"):
        return [{"action": action_id("SNOOZE", key),
                 "title": t(f"In {SNOOZE_MINUTES} min erinnern", f"Remind me in {SNOOZE_MINUTES} min")}]
    if kind == "heating_period" and room_id:
        return [{"action": action_id("BOOST", room_id),
                 "title": t(f"{BOOST_MINUTES // 60} h heizen", f"Heat for {BOOST_MINUTES // 60} h")}]
    if kind == "manual" and room_id:
        return [{"action": action_id("AUTO", room_id), "title": t("Zurück auf Auto", "Back to auto")}]
    return []


_HM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _minutes(hm) -> Optional[int]:
    m = _HM.match(str(hm or "").strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def valid_time(hm) -> bool:
    """"HH:MM" (or empty = no quiet hours)."""
    return str(hm or "").strip() == "" or _minutes(hm) is not None


def in_quiet_hours(now_hm: str, start, end) -> bool:
    """Is it quiet time? start/end "HH:MM"; across midnight when start > end; empty or
    equal start/end = no quiet hours."""
    s, e, n = _minutes(start), _minutes(end), _minutes(now_hm)
    if s is None or e is None or n is None or s == e:
        return False
    return s <= n < e if s < e else (n >= s or n < e)


def service_name(target) -> str:
    """notify service name: "notify.mobile_app_x" and "mobile_app_x" both -> "mobile_app_x"."""
    t = str(target or "").strip()
    return t[len("notify."):] if t.startswith("notify.") else t


def tracker_for(service: str) -> Optional[str]:
    """The companion app's device tracker of a mobile_app notify service (same slug)."""
    s = service_name(service)
    return f"device_tracker.{s[len('mobile_app_'):]}" if s.startswith("mobile_app_") else None


def plain(text: str) -> str:
    """Phones show no Markdown: drop ** and backticks, keep the text."""
    return re.sub(r"\*\*(.+?)\*\*", r"\1", str(text or "")).replace("`", "")


def payload(title: str, message: str, tag: str, actions: list[dict]) -> dict:
    data: dict = {"tag": tag, "group": "ihc"}
    if actions:
        data["actions"] = actions
    return {"title": plain(title), "message": plain(message), "data": data}


def clear_payload(tag: str) -> dict:
    return {"message": "clear_notification", "data": {"tag": tag}}
