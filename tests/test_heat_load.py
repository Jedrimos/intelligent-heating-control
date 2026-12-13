"""Heat-load and radiator check (heat_load.py)."""
from custom_components.intelligent_heating_control import heat_load as hl
from custom_components.intelligent_heating_control.heat_output import DESIGN_OUTDOOR, output_factor

F_LATELY = output_factor(41.4, 36.05, 21.0)       # weather-compensated gas boiler at +5 °C outside
F_DESIGN = output_factor(60.0, 50.0, 21.0)


def model(rise, n=100):
    a = 0.05
    return {"a": a, "b": rise * a, "n": n}


def cond(factor=F_LATELY, n=50, valve=None):
    return {"factor": factor, "n": n, "valve": n if valve is None else valve}


def room_for(loss_w_per_k, rated_kw, factor=F_LATELY):
    """Physical room: radiator rated_kw, heat loss coefficient W/K → what IHC would learn."""
    return model(rated_kw * 1000 * factor / loss_w_per_k)


def test_conditions_only_while_clearly_heating():
    assert hl.update_conditions(None, 0.3, 0.1, True) is None
    s = None
    for _ in range(20):
        s = hl.update_conditions(s, 0.3, 1.0, True)
    s = hl.update_conditions(s, 0.3, 0.5, False)
    assert s["n"] == 21 and s["valve"] == 20 and abs(s["factor"] - 0.3) < 1e-6
    s2 = hl.update_conditions(s, 0.6, 1.0, True)
    assert 0.3 < s2["factor"] < 0.32           # slow running mean


def test_learning_progress_until_model_and_heating_hours():
    c = hl.check_room(model(20, n=18), cond(n=12), 21, 60, 10)
    assert c == {"status": "learning", "progress": 50}
    c = hl.check_room(model(20), cond(n=3), 21, 60, 10)
    assert c["status"] == "learning" and c["progress"] == 25
    assert hl.check_room(None, None, 21, 60, 10)["status"] == "learning"


def test_room_exactly_at_the_limit_needs_the_design_flow():
    rise = (21 - DESIGN_OUTDOOR) * F_LATELY / F_DESIGN
    c = hl.check_room(model(rise), cond(), 21, 60, 10)
    assert abs(c["margin"]) <= 0.1 and abs(c["reach"] - 21) <= 0.1
    assert c["flow_needed"] in (60, 61)
    assert c["status"] in ("tight", "too_small")


def test_physical_example_radiator_too_small_and_heat_load():
    # 1.5 kW radiator, 40 W/K → heat load 40 × 33 K = 1320 W, but 60/50 gives only ~900 W
    c = hl.check_room(room_for(40, 1.5), cond(), 21, 60, 10, rated_kw=1.5, area_m2=20)
    assert c["status"] == "too_small" and c["measured"]
    assert c["reach"] < 21 and c["margin"] < -1
    assert c["heat_load_w"] == 1320 and c["loss_w_per_k"] == 40.0
    assert c["w_per_m2"] == 66 and c["plausible"]
    assert c["flow_needed"] == 72 and c["flow_hp"] < c["flow_needed"]   # smaller spread → warmer on average


def test_rated_power_cancels_out_of_the_verdict():
    # the same room, someone entered the radiator 2× too big: same verdict, heat load 2×
    m = room_for(40, 1.5)
    a = hl.check_room(m, cond(), 21, 60, 10, rated_kw=1.5)
    b = hl.check_room(m, cond(), 21, 60, 10, rated_kw=3.0)
    c = hl.check_room(m, cond(), 21, 60, 10)
    assert a["margin"] == b["margin"] == c["margin"] and a["flow_needed"] == c["flow_needed"]
    assert b["heat_load_w"] == 2 * a["heat_load_w"] and "heat_load_w" not in c


def test_big_radiator_heat_pump_ready():
    c = hl.check_room(room_for(25, 2.5), cond(), 21, 60, 10, rated_kw=2.5, area_m2=1)
    assert c["status"] == "ok" and c["margin"] >= 1
    assert c["flow_hp"] <= 45
    assert c["plausible"] is False             # 825 W on 1 m² – the radiator value is off


def test_without_valve_signal_never_too_small():
    short = hl.check_room(room_for(40, 1.5), cond(valve=0), 21, 60, 10)
    assert short["status"] == "unsure" and not short["measured"]
    ample = hl.check_room(room_for(20, 2.5), cond(valve=0), 21, 60, 10)
    assert ample["status"] == "ok"


def test_implausible_model_is_not_trusted():
    assert hl.check_room(model(0.5), cond(), 21, 60, 10)["status"] == "unclear"
    assert hl.check_room(model(150), cond(), 21, 60, 10)["status"] == "unclear"


def test_needed_flow_monotonic_and_unreachable():
    lo = hl.needed_flow(30, F_LATELY, 21, 5)
    hi = hl.needed_flow(15, F_LATELY, 21, 5)
    assert lo < hi
    assert hl.needed_flow(3, F_LATELY, 21, 5) is None


def test_summary_verdicts():
    good = hl.check_room(room_for(25, 2.5), cond(), 21, 60, 10, rated_kw=2.5)
    mid = hl.check_room(room_for(25, 1.6), cond(), 21, 60, 10)
    bad = hl.check_room(room_for(40, 1.2), cond(), 21, 60, 10, rated_kw=1.2)
    unsure = hl.check_room(room_for(40, 0.8), cond(valve=0), 21, 60, 10)
    learning = hl.check_room(model(20, n=5), cond(), 21, 60, 10)

    s = hl.summarize({"a": good}, 60)
    assert s["heat_pump"] == "good" and s["worst_room"] == "a" and s["over_45"] == []
    assert s["flow_lower_k"] >= 5 and s["heat_load_w"] == good["heat_load_w"]

    s = hl.summarize({"a": good, "b": mid}, 60)
    assert s["heat_pump"] == "ok" and s["worst_room"] == "b" and s["over_45"] == ["b"]

    s = hl.summarize({"a": good, "b": mid, "c": bad, "d": unsure, "e": learning}, 60)
    assert s["heat_pump"] == "upgrade" and s["worst_room"] == "c"
    assert s["over_55"] == ["c"] and s["too_small"] == ["c"] and s["unsure"] == ["d"]
    assert s["checked"] == 4 and s["learning"] == 1
    assert s["heat_load_rooms"] == 2 and "flow_lower_k" not in s

    s = hl.summarize({"d": unsure}, 60)             # no measured room → no verdict
    assert "heat_pump" not in s and s["unsure"] == ["d"]


def test_report_markdown():
    good = hl.check_room(room_for(25, 2.5), cond(), 21, 60, 10, rated_kw=2.5, area_m2=20)
    bad = hl.check_room(room_for(40, 1.2), cond(), 21, 60, 10)
    rows = [{"id": "a", "name": "Wohn|zimmer", "check": good, "radiator_kw": 2.5, "radiator_set": True, "hint": ""},
            {"id": "b", "name": "Bad", "check": bad, "radiator_kw": 1.3, "radiator_set": False,
             "hint": "bekommt zu wenig Heizwasser"},
            {"id": "c", "name": "Büro", "check": {"status": "learning", "progress": 40}}]
    s = hl.summarize({r["id"]: r["check"] for r in rows}, 60)
    meta = {"date": "2026-12-12", "system": "Gas", "design_flow": 60, "spread": 10, "flow_basis": "estimate"}
    de = hl.report_markdown(rows, s, meta)
    assert "# Heizlast- und Heizkörper-Check" in de and "Wohn/zimmer" in de
    assert "erst Heizkörper vergrößern" in de and "Bad braucht" in de
    assert "1,30 kW (geschätzt)" in de and "wird gelernt (40 %)" in de
    assert "bekommt zu wenig Heizwasser" in de and "geschätzt aus Heizungsart" in de
    assert de.count("\n| ") == 4                    # header + 3 rooms
    en = hl.report_markdown(rows, s, dict(meta, flow_basis="sensor"), en=True)
    assert "# Heat load and radiator check" in en and "enlarge radiators first" in en
    assert "measured (flow sensor)" in en and "Heizkörper" not in en
