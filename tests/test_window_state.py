from custom_components.intelligent_heating_control.window_state import (
    CLOSED, OPEN, TILTED, classify, combine, effective_open,
)


def test_plain_contact_unchanged():
    assert classify("binary_sensor.fenster", "on") == OPEN
    assert classify("binary_sensor.fenster", "off") == CLOSED
    assert classify("binary_sensor.fenster", "unavailable") is None


def test_three_state_sensors():
    assert classify("sensor.griff", "tilted") == TILTED
    assert classify("sensor.griff", "gekippt") == TILTED
    assert classify("sensor.griff", "open") == OPEN
    assert classify("sensor.griff", "closed") == CLOSED
    # Homematic IP: binary on for open AND tilted, detail in an attribute
    assert classify("binary_sensor.hmip_srh", "on", {"window_state": "TILTED"}) == TILTED
    assert classify("binary_sensor.hmip_srh", "on", {"window_state": "OPEN"}) == OPEN
    assert classify("binary_sensor.hmip_srh", "off", {"window_state": "CLOSED"}) == CLOSED
    # separate tilt contact
    assert classify("binary_sensor.bad_fenster_kipp", "on") == TILTED


def test_combine_and_modes():
    assert combine([CLOSED, TILTED]) == TILTED
    assert combine([TILTED, OPEN]) == OPEN
    assert combine([None, None]) is None
    assert effective_open(TILTED, "open", 0, 0) is True
    assert effective_open(TILTED, "reduce", 10, 0) is False
    assert effective_open(TILTED, "ignore", 10, 30) is False
    assert effective_open(TILTED, "reduce", 31, 30) is True     # long tilt counts as open
    assert effective_open(OPEN, "ignore", 0, 0) is True
