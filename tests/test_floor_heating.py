"""Fußbodenheizung (floor_heating.py): controller, PWM, screed protection, actuators."""
import math

from custom_components.intelligent_heating_control import floor_heating as fh

MIN = 60.0
CYCLE = 20 * MIN


def run_pwm(duty, minutes, phase=0.0, start=0.0, state=None):
    """Simulate one-minute update cycles; return (open minutes, state, switch count)."""
    on_min, switches, last = 0, 0, None
    for m in range(minutes):
        on, state = fh.pwm_step(state, duty, start + m * MIN, CYCLE, phase_s=phase)
        on_min += on
        if last is not None and on != last:
            switches += 1
        last = on
    return on_min, state, switches


def test_feedforward_from_model_and_fallback():
    # model: a = 0.05/h, b = 1.25 K/h at full heat → 21 °C at 1 °C outside needs 80 %
    assert fh.feedforward(21, 1, a=0.05, b=1.25) == 80.0
    assert fh.feedforward(21, 30, a=0.05, b=1.25) == 0.0
    assert fh.feedforward(21, -40, a=0.05, b=1.25) == 100.0
    # no model yet: cautious guess, full design share at -12 °C
    assert fh.feedforward(21, -12) == fh.FALLBACK_SHARE * 100
    assert 0 < fh.feedforward(21, 5) < fh.feedforward(21, 0)
    assert fh.feedforward(21, None) == 0.0


def test_pwm_average_matches_duty():
    for duty in (10, 25, 50, 75, 90):
        on_min, _, _ = run_pwm(duty, 600)        # ten hours
        assert abs(on_min / 600 * 100 - duty) <= 4, duty


def test_pwm_short_pulses_are_carried_not_lost():
    # 10 % of 20 min = 2 min < minimum on-time 4 min: open 4 min every other cycle
    on_min, _, switches = run_pwm(10, 400)
    assert 36 <= on_min <= 44
    assert switches <= 22                         # no rattling every minute


def test_pwm_full_and_zero():
    on_min, _, switches = run_pwm(100, 120)
    assert on_min == 120 and switches == 0
    on_min, _, _ = run_pwm(0, 120)
    assert on_min == 0


def test_pwm_minimum_times():
    # every on- and off-phase lasts at least the minimum (apart from a full cycle)
    for duty in (22, 40, 79, 85):
        state, last, run, runs = None, None, 0, []
        for m in range(300):
            on, state = fh.pwm_step(state, duty, m * MIN, CYCLE)
            if last is not None and on != last:
                runs.append((last, run))
                run = 0
            run += 1
            last = on
        for was_on, length in runs[1:]:
            assert length >= fh.MIN_ON_MIN if was_on else length >= fh.MIN_OFF_MIN, (duty, runs)


def test_pwm_idle_room_starts_at_once_and_keeps_rhythm():
    phase = fh.phase_offset("bad", CYCLE)
    _, state, _ = run_pwm(0, 30, phase=phase)
    on, state = fh.pwm_step(state, 60, 30 * MIN, CYCLE, phase_s=phase)
    assert on                                     # no waiting for the next cycle
    assert (state["end"] - phase) % CYCLE == 0    # first cycle ends on the room's grid


def test_pwm_shuts_when_nothing_needed_but_finishes_fresh_pulse():
    on, st = fh.pwm_step(None, 50, 0, CYCLE)
    assert on
    on, st = fh.pwm_step(st, 0, 1 * MIN, CYCLE)
    assert on                                     # opened a minute ago: finish the minimum
    on, st = fh.pwm_step(st, 0, 5 * MIN, CYCLE)
    assert not on
    on, st = fh.pwm_step(st, 80, 6 * MIN, CYCLE)
    assert not on                                 # just shut: rests first
    on, st = fh.pwm_step(st, 80, 9 * MIN, CYCLE)
    assert on


def test_phase_offsets_spread_rooms():
    offsets = {fh.phase_offset(r, CYCLE) for r in ("bad", "kueche", "wohnen", "flur", "buero")}
    assert len(offsets) == 5
    assert all(0 <= o < CYCLE for o in offsets)


def test_controller_far_below_and_above():
    duty, st = fh.controller_step(None, 21.0, 18.5, 30.0, 0)
    assert duty == 100.0
    duty, st = fh.controller_step(st, 21.0, 22.2, 30.0, 60)
    assert duty == 0.0


def test_controller_holds_steady_state_with_feedforward():
    duty, _ = fh.controller_step(None, 21.0, 21.0, 35.0, 0)
    assert duty == 35.0                           # at target: exactly what the room needs


def test_controller_integral_fixes_wrong_feedforward_and_no_windup():
    st, now = None, 0.0
    for _ in range(600):                          # 10 h, 0.5 K too cold all the time
        duty, st = fh.controller_step(st, 21.0, 20.5, 10.0, now)
        now += 60
    assert abs(st["i"] - 40.0) < 0.5              # 8 %/(K·h) × 0.5 K × 10 h
    for _ in range(900):
        duty, st = fh.controller_step(st, 21.0, 20.5, 10.0, now)
        now += 60
    assert st["i"] == fh.I_MAX
    assert duty == 10.0 + fh.KP * 0.5 + fh.I_MAX
    # saturated output: the integral does not grow beyond what helps
    st = {"i": 0.0, "t": 0.0}
    for k in range(1, 200):
        duty, st = fh.controller_step(st, 21.0, 19.5, 95.0, k * 60.0)
    assert st["i"] == 0.0


def test_controller_resets_integral_after_long_idle():
    st = {"i": 30.0, "t": 0.0}
    st = fh.controller_idle(st, 100.0)
    _, st2 = fh.controller_step(st, 21.0, 21.0, 20.0, 100.0 + 7 * 3600)
    assert st2["i"] == 0.0
    st = fh.controller_idle({"i": 30.0, "t": 0.0}, 100.0)
    _, st3 = fh.controller_step(st, 21.0, 21.0, 20.0, 100.0 + 3600)
    assert st3["i"] == 30.0


def test_controller_without_room_temperature_runs_feedforward():
    duty, _ = fh.controller_step(None, 21.0, None, 42.0, 0)
    assert duty == 42.0


def test_simulated_screed_room_settles_without_big_overshoot():
    """1R1C room with a screed delay (heat reaches the air through a slow floor node)."""
    a, b = 0.04, 1.6                              # 1/h, K/h at full heat (air side)
    k_floor = 0.6                                 # 1/h floor → air coupling
    t_out, target = 0.0, 21.0
    t_air = t_floor = 18.0
    st_c = st_p = None
    temps = []
    for m in range(48 * 60):                      # two days, one-minute steps
        now = m * 60.0
        ff = fh.feedforward(target, t_out, a=a, b=b)
        duty, st_c = fh.controller_step(st_c, target, t_air, ff, now)
        on, st_p = fh.pwm_step(st_p, duty, now, CYCLE, phase_s=300)
        dt = 1 / 60
        # floor node is charged by the actuator, air by the floor
        t_floor += dt * (k_floor * 4 * ((on * (b / k_floor) + t_air) - t_floor))
        t_air += dt * (a * (t_out - t_air) + k_floor * (t_floor - t_air))
        temps.append(t_air)
    second_day = temps[24 * 60:]
    assert max(second_day) < target + 0.6
    assert min(second_day) > target - 0.6
    assert abs(sum(second_day) / len(second_day) - target) < 0.3
    assert not math.isnan(t_air)


def test_protect_step_hysteresis():
    assert fh.protect_step(False, 29.0, 29.0)
    assert fh.protect_step(True, 28.5, 29.0)      # stays shut until 1 K below
    assert not fh.protect_step(True, 27.9, 29.0)
    assert not fh.protect_step(False, 28.5, 29.0)
    assert not fh.protect_step(True, None, 29.0)  # no reading: no decision
    assert not fh.protect_step(False, 35.0, 0)


def test_actuator_commands_and_state():
    assert fh.actuator_command("switch", True) == ("switch", "turn_on")
    assert fh.actuator_command("switch", False) == ("switch", "turn_off")
    assert fh.actuator_command("switch", True, inverted=True) == ("switch", "turn_off")
    assert fh.actuator_command("input_boolean", False, inverted=True) == ("input_boolean", "turn_on")
    assert fh.actuator_command("valve", True, inverted=True) == ("valve", "open_valve")
    assert fh.actuator_command("valve", False) == ("valve", "close_valve")
    assert fh.actuator_is_open("switch", "on") is True
    assert fh.actuator_is_open("switch", "on", inverted=True) is False
    assert fh.actuator_is_open("valve", "opening") is True
    assert fh.actuator_is_open("valve", "closed") is False
    assert fh.actuator_is_open("switch", "unavailable") is None
