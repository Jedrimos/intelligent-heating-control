"""v2.9.0 – the room temperature curve is only the weather correction (0 at 10 °C outside).

No saved curve means the flat curve. An installation from before 2.9.0 that still has the
old default gets the flat curve once (config entry 1.1 -> 1.2); a curve the user sets, even
that old shape later on, stays as it is. The curve sensor shows the curve that is really used.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

from custom_components.intelligent_heating_control.const import (
    DEFAULT_HEATING_CURVE,
    DEFAULT_HEATING_CURVE_FLAT,
)
from custom_components.intelligent_heating_control.heating_curve import same_curve

from .conftest import STEEP_CURVE, cycle, room, temp_sensor, trv

BERLIN = ZoneInfo("Europe/Berlin")


async def _wz_comfort(hass, setup_ihc, freezer, **opts):
    freezer.move_to(datetime(2026, 11, 24, 12, 0, tzinfo=BERLIN))
    trv(hass, "climate.trv_wz")
    temp_sensor(hass, "sensor.t_wz", 19.0)
    temp_sensor(hass, "sensor.out", -10.0)
    coord, _hw = await setup_ihc([room(temp_sensor="sensor.t_wz", comfort_temp=21.0)],
                                 outdoor_temp_sensor="sensor.out", outdoor_temp_smoothing_minutes=0, **opts)
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    return coord


def _curve_sensor(hass):
    return next(s for s in hass.states.async_all("sensor")
                if "curve_points" in s.attributes and "weather_correction" in s.attributes)


async def test_no_saved_curve_uses_the_flat_curve(hass, setup_ihc, freezer):
    coord = await _wz_comfort(hass, setup_ihc, freezer)
    assert same_curve(coord.heating_curve_points(), DEFAULT_HEATING_CURVE_FLAT)
    assert coord.data["curve_correction"] == 1.0                    # flat: +1 K at -10 °C
    assert coord.data["rooms"]["wz"]["target_temp"] == 22.0         # 21 + 1
    st = _curve_sensor(hass)
    assert same_curve(st.attributes["curve_points"], DEFAULT_HEATING_CURVE_FLAT)
    assert st.attributes["reference_outdoor"] == 10.0


async def test_unchanged_old_default_is_replaced_by_the_flat_curve(hass, setup_ihc, freezer):
    coord = await _wz_comfort(hass, setup_ihc, freezer, heating_curve={"points": list(DEFAULT_HEATING_CURVE)})
    assert same_curve(coord.heating_curve_points(), DEFAULT_HEATING_CURVE_FLAT)
    assert coord.data["rooms"]["wz"]["target_temp"] == 22.0
    entry = hass.config_entries.async_entries("intelligent_heating_control")[0]
    assert entry.minor_version == 2                                   # migrated once ...
    assert same_curve(entry.options["heating_curve"]["points"], DEFAULT_HEATING_CURVE_FLAT)


async def test_old_shape_saved_after_the_migration_is_kept(hass, setup_ihc, freezer):
    """... so a user who deliberately saves the old steep shape later keeps it."""
    coord = await _wz_comfort(hass, setup_ihc, freezer, heating_curve={"points": list(DEFAULT_HEATING_CURVE)},
                              _minor_version=2)
    assert same_curve(coord.heating_curve_points(), DEFAULT_HEATING_CURVE)
    assert coord.data["rooms"]["wz"]["target_temp"] == 23.5          # 21 + (23.0 - 20.5)


async def test_own_curve_is_kept(hass, setup_ihc, freezer):
    coord = await _wz_comfort(hass, setup_ihc, freezer, heating_curve=STEEP_CURVE)
    assert same_curve(coord.heating_curve_points(), STEEP_CURVE["points"])
    assert coord.data["curve_correction"] == 2.5                    # 23.0 - 20.5
    assert coord.data["rooms"]["wz"]["target_temp"] == 23.5
