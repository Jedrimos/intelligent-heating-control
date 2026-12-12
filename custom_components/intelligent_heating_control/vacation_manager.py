"""Vacation mode management mixin for IHC Coordinator."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Optional

from homeassistant.util import dt as dt_util

from .const import (
    CONF_VACATION_START,
    CONF_VACATION_END,
    CONF_VACATION_CALENDAR,
    CONF_VACATION_CALENDAR_KEYWORD,
    CONF_VACATION_RETURN_PREHEAT_DAYS,
    DEFAULT_VACATION_CALENDAR_KEYWORD,
    DEFAULT_VACATION_RETURN_PREHEAT_DAYS,
    SYSTEM_MODE_AUTO,
    SYSTEM_MODE_AWAY,
    SYSTEM_MODE_VACATION,
)

_LOGGER = logging.getLogger(__name__)


class VacationManagerMixin:
    """Mixin for vacation date range management and calendar integration."""

    def _update_vacation_auto_mode(self) -> None:
        """
        Auto-switch to VACATION mode when the current date is within the configured
        vacation date range, and restore AUTO when the range ends.
        Respects manual mode changes: only activates/deactivates if system is in AUTO
        (or already in auto-vacation).
        """
        cfg = self.get_config()
        start_str = cfg.get(CONF_VACATION_START, "")
        end_str = cfg.get(CONF_VACATION_END, "")
        if not start_str or not end_str:
            return  # no vacation range configured

        try:
            vac_start = date.fromisoformat(start_str)
            vac_end = date.fromisoformat(end_str)
        except ValueError:
            return

        today = dt_util.now().date()
        in_vacation = vac_start <= today <= vac_end

        # Allow activation from AUTO or presence-triggered AWAY (so airport-departure doesn't block it).
        # v2.9.0 – not again for a range the user left by hand (back early), and not while
        # the return pre-heat runs: that switched vacation back on every cycle, only for the
        # pre-heat to switch it off again (two writes and two log lines a minute for days).
        can_activate = (
            self._system_mode == SYSTEM_MODE_AUTO
            or (self._system_mode == SYSTEM_MODE_AWAY and self._presence_away_active)
        ) and not self._return_preheat_active and self._vacation_range_key() != self._vacation_dismissed_range
        if in_vacation and can_activate:
            _LOGGER.info("IHC: Vacation range active (%s–%s) – switching to vacation mode", start_str, end_str)
            self._system_mode = SYSTEM_MODE_VACATION
            self._vacation_auto_active = True
            self._presence_away_active = False  # vacation supersedes presence-away
            self.hass.async_create_task(self._async_save_runtime_state())

        elif not in_vacation and self._vacation_auto_active:
            _LOGGER.info("IHC: Vacation range ended – restoring auto mode")
            self._system_mode = SYSTEM_MODE_AUTO
            self._vacation_auto_active = False
            self.hass.async_create_task(self._async_save_runtime_state())

    def _today_in_vacation_range(self) -> bool:
        """True if today lies inside the configured vacation date range."""
        cfg = self.get_config()
        try:
            vac_start = date.fromisoformat(cfg.get(CONF_VACATION_START, "") or "")
            vac_end = date.fromisoformat(cfg.get(CONF_VACATION_END, "") or "")
        except ValueError:
            return False
        return vac_start <= dt_util.now().date() <= vac_end

    def _vacation_range_key(self) -> str:
        cfg = self.get_config()
        return f"{cfg.get(CONF_VACATION_START, '')}|{cfg.get(CONF_VACATION_END, '')}"

    def set_vacation_range(self, start: str, end: str) -> None:
        """Store vacation start/end dates and immediately evaluate."""
        self.hass.async_create_task(self.async_update_global_settings({
            CONF_VACATION_START: start,
            CONF_VACATION_END: end,
        }))

    def clear_vacation_range(self) -> None:
        """Clear vacation date range and restore auto mode if in auto-vacation."""
        if self._vacation_auto_active:
            self._system_mode = SYSTEM_MODE_AUTO
            self._vacation_auto_active = False
        self.hass.async_create_task(self.async_update_global_settings({
            CONF_VACATION_START: "",
            CONF_VACATION_END: "",
        }))

    def get_vacation_range(self) -> dict:
        """Return the configured vacation date range."""
        cfg = self.get_config()
        return {
            "start": cfg.get(CONF_VACATION_START, ""),
            "end": cfg.get(CONF_VACATION_END, ""),
            "active": self._vacation_auto_active,
        }

    def _update_vacation_return_preheat(self) -> None:
        """
        Roadmap 2.0 – Rückkehr-Vorheizung.
        Switch from VACATION mode to AUTO N days before the configured vac_end date.
        This allows the house to be warm when residents return from vacation.
        """
        cfg = self.get_config()
        preheat_days = int(cfg.get(CONF_VACATION_RETURN_PREHEAT_DAYS, DEFAULT_VACATION_RETURN_PREHEAT_DAYS))
        end_str = cfg.get(CONF_VACATION_END, "")
        try:
            vac_end = date.fromisoformat(end_str) if end_str and preheat_days > 0 else None
        except ValueError:
            vac_end = None
        if vac_end is None:
            self._return_preheat_active = False   # feature off / range cleared
            return
        today = dt_util.now().date()
        days_until_return = (vac_end - today).days
        # Activate pre-heat if within preheat_days before end AND system is currently in vacation
        if 0 <= days_until_return < preheat_days and self._system_mode == SYSTEM_MODE_VACATION and self._vacation_auto_active:
            _LOGGER.info("IHC: Vacation return in %d days – switching to AUTO for pre-heating", days_until_return)
            self._system_mode = SYSTEM_MODE_AUTO
            self._vacation_auto_active = False
            self._return_preheat_active = True
            self.hass.async_create_task(self._async_save_runtime_state())
        elif self._return_preheat_active and not 0 <= days_until_return < preheat_days:
            # Outside the pre-heat window again (dates changed, or the trip is over): reset,
            # otherwise the flag stayed set forever and blocked the next vacation.
            self._return_preheat_active = False

    async def _async_check_vacation_calendar(self) -> None:
        """
        Auto-detect vacation periods from a HA calendar entity.

        Calls 'calendar.get_events' for the next 30 days and searches for
        events whose summary contains CONF_VACATION_CALENDAR_KEYWORD (default: "urlaub").
        If found, updates vacation_start/end in config options automatically.
        """
        cfg = self.get_config()
        cal_entity = cfg.get(CONF_VACATION_CALENDAR)
        if not cal_entity:
            return
        today_yday = dt_util.now().timetuple().tm_yday
        if self._vac_calendar_last_check == today_yday:
            return

        keyword = cfg.get(CONF_VACATION_CALENDAR_KEYWORD, DEFAULT_VACATION_CALENDAR_KEYWORD).lower()
        today = dt_util.now().date()
        end_date = today + timedelta(days=30)
        try:
            result = await self.hass.services.async_call(
                "calendar", "get_events",
                {
                    "entity_id": cal_entity,
                    "start_date_time": today.isoformat() + "T00:00:00",
                    "end_date_time": end_date.isoformat() + "T23:59:59",
                },
                blocking=True,
                return_response=True,
            )
        except Exception as err:  # noqa: BLE001
            # Not marked as checked: right after an HA restart the calendar integration is
            # often not loaded yet - retry on the next cycle instead of tomorrow.
            _LOGGER.debug("Vacation calendar check failed (retrying next cycle): %s", err)
            return
        self._vac_calendar_last_check = today_yday

        events = (result or {}).get(cal_entity, {}).get("events", [])
        for event in events:
            summary = event.get("summary", "").lower()
            if keyword in summary:
                start_str = str(event.get("start", ""))[:10]
                end_raw   = str(event.get("end", ""))
                end_str   = end_raw[:10]
                # All-day calendar events report `end` as EXCLUSIVE (the day after
                # the last vacation day, per iCal/HA convention) — a pure date string
                # (no "T" time component) always means an all-day event. Subtract one
                # day so the inclusive vac_start <= today <= vac_end check is correct.
                if len(end_raw) == 10 and end_str:
                    try:
                        end_str = (date.fromisoformat(end_str) - timedelta(days=1)).isoformat()
                    except ValueError:
                        pass
                if start_str and end_str:
                    if start_str != cfg.get(CONF_VACATION_START) or end_str != cfg.get(CONF_VACATION_END):
                        _LOGGER.info("Vacation calendar: found '%s' → %s – %s", summary, start_str, end_str)
                        new_opts = dict(self._config_entry.options)
                        new_opts[CONF_VACATION_START] = start_str
                        new_opts[CONF_VACATION_END]   = end_str
                        self._suppress_reload = True
                        try:
                            self.hass.config_entries.async_update_entry(self._config_entry, options=new_opts)
                        finally:
                            # Was never reset: every later options-flow change (e.g. a room
                            # added in HA's own dialog) then silently skipped its reload.
                            self._suppress_reload = False
                return  # first match wins
