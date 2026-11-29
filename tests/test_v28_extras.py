from custom_components.intelligent_heating_control import load_shedding, occupancy, solar_forecast, valve_control
from custom_components.intelligent_heating_control.weekly_report import text as weekly_text


def test_solar_gain_window():
    assert solar_forecast.sunny_day("sunny") and not solar_forecast.sunny_day("cloudy")
    assert solar_forecast.sunny_day("partlycloudy", include_partly=True)
    # south window, sun at 120° (morning): reaches 180° within 2 h (+45° tolerance)
    assert solar_forecast.gain_expected("S", 120, 15)
    assert not solar_forecast.gain_expected("S", 60, 10)        # too early
    assert not solar_forecast.gain_expected("S", 240, 20)       # sun already past
    assert not solar_forecast.gain_expected("S", 170, 2)        # too low
    assert not solar_forecast.gain_expected("", 170, 30)


def test_occupancy_suggestion():
    grid = counts = None
    for _ in range(3):
        for d in range(7):
            for h in range(24):
                used = (6 <= h < 8 or 18 <= h < 22) if d < 5 else (9 <= h < 23)
                grid, counts = occupancy.update(grid, counts, d, h, 1.0 if used else 0.0)
    sug = occupancy.suggest(grid, counts)
    assert len(sug) == 2
    wk = next(g for g in sug if "mon" in g["days"])
    assert wk["days"] == ["mon", "tue", "wed", "thu", "fri"]
    assert wk["periods"] == [{"start": "06:00", "end": "08:00", "mode": "comfort"},
                             {"start": "18:00", "end": "22:00", "mode": "comfort"}]
    assert occupancy.suggest(*occupancy.update(None, None, 0, 7, 1.0)) is None     # too little data


def test_valve_opening():
    assert valve_control.opening(20.0, 21.5) == 100
    assert valve_control.opening(21.0, 21.5) == 30
    assert valve_control.opening(21.4, 21.5) == 10                    # minimum while heating
    assert valve_control.opening(21.6, 21.5) == 0
    assert valve_control.opening(19.0, 21.5, heating_allowed=False) == 0
    assert valve_control.should_send(30, None) and not valve_control.should_send(30, 30)
    assert valve_control.should_send(40, 30) and not valve_control.should_send(None, 30)


def test_load_shedding_hysteresis():
    a, b = load_shedding.step(False, None, 9000, 8000, 0)
    assert a
    a, b = load_shedding.step(a, b, 7500, 8000, 10)             # below limit, above 90 %
    assert a and b is None
    a, b = load_shedding.step(a, b, 7000, 8000, 20)
    assert a and b == 20
    a, b = load_shedding.step(a, b, 7000, 8000, 20 + load_shedding.RELEASE_SECONDS)
    assert not a
    assert load_shedding.step(True, None, None, 8000, 0) == (False, None)


def test_weekly_text():
    t = weekly_text(84.0, 12.5, 3.75, {"Bad": 3, "Küche": 0}, 4)
    assert "84 kWh" in t and "12 kWh" in t and "3.75 €" in t and "Bad (3×)" in t and "4×" in t
    assert "Küche" not in t
    assert "Saved by IHC" in weekly_text(None, 1.0, None, {}, 0, en=True)
