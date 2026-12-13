"""v3.0.0 – „Frag deine Heizung“ (ask.py): question → topic, room, answer."""
from datetime import datetime

import pytest

from custom_components.intelligent_heating_control import ask

NOW = datetime(2026, 12, 7, 9, 30)   # a Monday


def rooms():
    return [
        {"id": "r1", "name": "Bad", "current_temp": 19.2, "target_temp": 22.0, "heating": True,
         "eta_minutes": 35, "source": "schedule", "deadband": 0.5, "comfort_temp": 22.0,
         "energy_today_kwh": 1.24, "energy_yesterday_kwh": 2.0, "runtime_today_minutes": 95,
         "target_base": 21.5, "target_adjustments": [{"key": "solar", "delta": 0.5}]},
        {"id": "r2", "name": "Wohnzimmer", "current_temp": 20.9, "target_temp": 18.0, "heating": False,
         "source": "schedule_eco", "deadband": 0.5, "comfort_temp": 21.0,
         "next_period": {"start": "17:00", "end": "22:00", "mode": "comfort", "temperature": 21.0,
                         "days_ahead": 0},
         "preheat_minutes": 40, "energy_today_kwh": 0.4},
        {"id": "r3", "name": "Küche", "current_temp": 17.0, "target_temp": 21.0, "heating": False,
         "source": "heating_curve", "deadband": 0.5, "window_open": True, "window_open_minutes": 45,
         "trv_low_battery": True, "trv_min_battery": 12},
        {"id": "r4", "name": "Kinderzimmer Max", "current_temp": 20.0, "target_temp": 20.0,
         "heating": False, "source": "comfort", "deadband": 0.5},
    ]


HOUSE = {"outdoor_temp": 3.5, "system_mode": "auto", "summer_mode": False,
         "heating_period_active": True, "startup_grace_active": False,
         "energy_today_kwh": 3.1, "energy_yesterday_kwh": 5.4, "heating_runtime_today": 140,
         "meter_today_kwh": None, "price": 0.30,
         "savings": {"total_kwh": 12.5, "total_eur": 3.75, "consumption_kwh": 100.0,
                     "by_category": {"window": 4.0, "schedule": 8.5, "away": 0.0},
                     "prev_total_kwh": 20.0}}


@pytest.mark.parametrize("q,topic", [
    ("Warum ist es im Bad kalt?", "why"),
    ("Mir ist kühl im Wohnzimmer", "why"),
    ("Wann wird das Bad warm?", "when"),
    ("Wie lange dauert es noch?", "when"),
    ("Wie viel habe ich heute verbraucht?", "consumption"),
    ("Was kostet die Heizung heute?", "consumption"),
    ("Was hat IHC gespart?", "savings"),
    ("Ist alles in Ordnung?", "problems"),
    ("Was macht die Heizung gerade?", "status"),
    ("Hilfe", "help"),
    ("Why is the bathroom cold?", "why"),
    ("When will the living room be warm?", "when"),
    ("How much energy did I use today?", "consumption"),
    ("Is everything okay?", "problems"),
    ("What is the heating doing?", "status"),
    ("Pourquoi fait-il froid ?", "why"),
    ("Quand fera-t-il chaud ?", "when"),
    ("Hoeveel verbruik vandaag?", "consumption"),
    ("¿Por qué hace frío?", "why"),
    ("Perché fa freddo?", "why"),
    ("Dlaczego jest zimno?", "why"),
    ("Proč je zima?", "why"),
    ("Hvorfor er det koldt?", "why"),
    ("Varför är det kallt?", "why"),
    ("Kartoffelsalat", None),
])
def test_classify(q, topic):
    assert ask.classify(q) == topic


@pytest.mark.parametrize("q,rid", [
    ("Warum ist es im Bad kalt?", "r1"),
    ("im badezimmer zu kalt", "r1"),
    ("Wann ist die Kueche warm", "r3"),
    ("Wann ist die Kuche warm", "r3"),
    ("Was ist mit der KÜCHE los", "r3"),
    ("Wohnzimmer", "r2"),
    ("Ist Max sein Zimmer warm?", "r4"),
    ("Warum ist es so kalt?", None),
])
def test_find_room(q, rid):
    assert ask.find_room(q, rooms()) == rid


def test_normalize_folds_umlauts_and_accents():
    assert ask.normalize("Küche, Straße – Café!") == "kueche strasse cafe"


def test_why_explains_rule_adjustment_and_eta_in_german():
    res = ask.answer("Warum ist es im Bad kalt?", rooms(), HOUSE, "de", NOW)
    assert res["topic"] == "why" and res["room_id"] == "r1" and res["room"] == "Bad"
    text = res["answer"]
    assert "Bad: gerade 19,2 °C, Ziel 22,0 °C." in text
    assert "Laut Zeitplan ist gerade Heizzeit." in text
    assert "+0,5 K Sonnenstrom" in text
    assert "in etwa 35 min erreicht" in text


def test_why_in_english_uses_points():
    res = ask.answer("Why is Bad cold?", rooms(), HOUSE, "en", NOW)
    assert "Bad: 19.2 °C now, target 22.0 °C." in res["answer"]
    assert "about 35 min" in res["answer"]


def test_why_without_room_picks_the_coldest_room():
    res = ask.answer("Warum ist es so kalt?", rooms(), HOUSE, "de", NOW)
    assert res["room_id"] == "r3"          # 4 K below target
    assert "Das Fenster ist offen (seit 45 min)" in res["answer"]
    assert "Batterie im Thermostat schwach (12 %)." in res["answer"]


def test_why_without_room_and_nothing_cold_falls_back_to_status():
    rs = [dict(r, current_temp=r["target_temp"]) for r in rooms()]
    res = ask.answer("Warum?", rs, HOUSE, "de", NOW)
    assert res["topic"] == "status"


def test_when_heating_room_gives_eta():
    res = ask.answer("Wann ist das Bad warm?", rooms(), HOUSE, "de", NOW)
    assert "Bad heizt gerade auf 22,0 °C – fertig in etwa 35 min." in res["answer"]


def test_when_heating_without_model_uses_learned_warmup():
    rs = rooms()
    rs[0].update(eta_minutes=None, preheat_minutes=50)
    res = ask.answer("Wann ist das Bad warm?", rs, HOUSE, "de", NOW)
    assert "braucht es meist etwa 50 min" in res["answer"]
    rs[0].update(preheat_minutes=None)
    assert "lernt IHC noch" in ask.answer("Wann ist das Bad warm?", rs, HOUSE, "de", NOW)["answer"]


def test_when_eco_room_names_next_period_and_preheat():
    rs = rooms()
    rs[1]["current_temp"] = 18.0
    res = ask.answer("Wann wird das Wohnzimmer warm?", rs, HOUSE, "de", NOW)
    assert "die nächste Heizzeit beginnt heute um 17:00 Uhr" in res["answer"]
    assert "etwa 40 min vorher" in res["answer"]
    rs[1]["next_period"]["days_ahead"] = 2
    res = ask.answer("When will Wohnzimmer be warm?", rs, HOUSE, "en", NOW)
    assert "starts on Wednesday at 17:00" in res["answer"]


def test_when_room_already_warm():
    res = ask.answer("Wann ist das Wohnzimmer warm?", rooms(), HOUSE, "de", NOW)
    assert "ist es schon warm (20,9 °C)" in res["answer"]


def test_when_window_open_says_so():
    res = ask.answer("Wann ist die Küche warm?", rooms(), HOUSE, "de", NOW)
    assert "Das Fenster ist offen" in res["answer"]


def test_consumption_house_and_room_with_cost():
    res = ask.answer("Wie viel habe ich heute verbraucht?", rooms(), HOUSE, "de", NOW)
    assert "Heute etwa 3,1 kWh (≈ 0,93 €) (geschätzt)." in res["answer"]
    assert "Gestern: 5,4 kWh." in res["answer"]
    assert "Am meisten: Bad 1,2 kWh, Wohnzimmer 0,4 kWh." in res["answer"]
    res = ask.answer("Wie viel verbraucht das Bad?", rooms(), HOUSE, "de", NOW)
    assert "Bad: heute etwa 1,2 kWh (≈ 0,37 €)." in res["answer"]
    assert "Heute 1 Std. 35 min geheizt." in res["answer"]


def test_consumption_prefers_the_meter():
    house = dict(HOUSE, meter_today_kwh=4.0)
    res = ask.answer("How much did I use today?", rooms(), house, "en", NOW)
    assert res["lines"][0] == "Today 4.0 kWh by the meter (≈ 1.20 €)."


def test_savings():
    res = ask.answer("Was hat IHC gespart?", rooms(), HOUSE, "de", NOW)
    assert "etwa 12,5 kWh gespart (≈ 3,75 €)" in res["answer"]
    assert "etwa 11 %" in res["answer"]
    assert "Davon: Zeitplan 8,5 kWh, Fenster 4,0 kWh." in res["answer"]
    assert "Letzter Monat: 20,0 kWh gespart." in res["answer"]
    empty = dict(HOUSE, savings={"total_kwh": 0})
    assert "noch nichts Messbares" in ask.answer("gespart?", rooms(), empty, "de", NOW)["answer"]


def test_problems_house_and_single_room():
    res = ask.answer("Ist alles in Ordnung?", rooms(), HOUSE, "de", NOW)
    assert "Küche: Batterie im Thermostat schwach (12 %)." in res["lines"]
    assert "Küche: Fenster seit 45 min offen." in res["lines"]
    res = ask.answer("Ist im Bad alles in Ordnung?", rooms(), HOUSE, "de", NOW)
    assert res["answer"] == "Bad: alles in Ordnung."
    ok = [dict(r, window_open=False, trv_low_battery=False) for r in rooms()]
    assert ask.answer("Is everything okay?", ok, HOUSE, "en", NOW)["answer"].startswith("All good")


def test_status_overview():
    res = ask.answer("Was macht die Heizung gerade?", rooms(), HOUSE, "de", NOW)
    assert res["lines"][0] == "Draußen 3,5 °C, Modus Automatisch."
    assert "Es heizen: Bad." in res["lines"]
    assert "Fenster offen: Küche." in res["lines"]
    assert any("2 Hinweis(e)" in ln for ln in res["lines"])


def test_summer_gate_explains_why_nothing_heats():
    house = dict(HOUSE, summer_mode=True)
    rs = [dict(r, heating=False, window_open=False) for r in rooms()]
    res = ask.answer("Warum ist die Küche kalt?", rs, house, "de", NOW)
    assert "Sommerautomatik" in res["answer"]
    # a room that ignores the heating period is not blocked by an inactive season
    house = dict(HOUSE, heating_period_active=False)
    rs[2]["ignore_heating_period"] = True
    res = ask.answer("Warum ist die Küche kalt?", rs, house, "de", NOW)
    assert "Heizperiode" not in res["answer"]


def test_room_name_alone_explains_the_room():
    res = ask.answer("Kinderzimmer Max", rooms(), HOUSE, "de", NOW)
    assert res["topic"] == "why" and res["room_id"] == "r4"
    assert "fest auf Komfort" in res["answer"]


def test_unknown_question_offers_help():
    res = ask.answer("Kartoffelsalat", rooms(), HOUSE, "de", NOW)
    assert res["topic"] == "help"
    assert res["lines"][0] == "Das habe ich nicht verstanden."


def test_topic_and_room_override_from_buttons():
    res = ask.answer(None, rooms(), HOUSE, "de", NOW, topic="consumption", room_id="r2")
    assert res["room"] == "Wohnzimmer" and res["topic"] == "consumption"
    res = ask.answer("", rooms(), HOUSE, "de", NOW)
    assert res["topic"] == "status"


def test_boost_and_window_restore_and_unknown_source():
    rs = rooms()
    rs[0].update(source="boost", boost_remaining=25)
    assert "Boost läuft" in ask.answer("Bad", rs, HOUSE, "de", NOW)["answer"]
    assert "Noch 25 min." in ask.answer("Bad", rs, HOUSE, "de", NOW)["answer"]
    rs[0].update(source="schedule+window_restore")
    assert "wiederhergestellt" in ask.answer("Bad", rs, HOUSE, "de", NOW)["answer"]
    rs[0].update(source="something_new")
    assert "Regel: something_new." in ask.answer("Bad", rs, HOUSE, "de", NOW)["answer"]


def test_every_source_label_has_a_sentence():
    from custom_components.intelligent_heating_control.decision_reason import SOURCE_REASON_LABELS
    missing = [s for s in SOURCE_REASON_LABELS if s not in ask._SOURCE]
    assert not missing, missing


def test_price_plan_and_dimming_sentences():
    now = datetime(2026, 11, 24, 16, 30)
    rooms = [{"id": "wz", "name": "Wohnzimmer"}, {"id": "kz", "name": "Kinderzimmer"}]
    house = {"price_plan": {"start": "2026-11-24T17:00+01:00", "end": "2026-11-24T21:00+01:00",
                            "now": False, "preheating": ["wz"], "waiting": []}}
    lines = ask._price_lines(rooms, house, now, True)
    assert lines == ["Ab 17:00 wird Strom teuer – IHC heizt vorher etwas vor: Wohnzimmer."]
    house["price_plan"].update(preheating=[], waiting=["kz"], start="2026-11-25T01:00+01:00")
    assert "morgen 01:00" in ask._price_lines(rooms, house, now, True)[0]
    assert "tomorrow 01:00" in ask._price_lines(rooms, house, now, False)[0]
    house["price_plan"]["now"] = True
    assert ask._price_lines(rooms, house, now, True) == ["Strom ist gerade teuer (bis 21:00) – IHC heizt weniger."]
    lines = ask._price_lines(rooms, {"grid_dimming_active": True}, now, True)
    assert lines and "§14a" in lines[0]
    assert ask._price_lines(rooms, {}, now, True) == []
    # a room that pre-heats explains it in "why"
    room = {"id": "wz", "name": "Wohnzimmer", "current_temp": 21.3, "target_temp": 22.5, "source": "heating_curve",
            "price_preheat": {"phase": "preheat", "start": "2026-11-24T17:00+01:00", "boost": 1.5},
            "target_base": 21.0, "target_adjustments": [{"key": "price_preheat", "delta": 1.5}]}
    text = ask.answer("Warum ist es im Wohnzimmer so warm?", [room], {}, "de", now)["answer"]
    assert "Vorheizen vor teurem Strom" in text and "Ab 17:00 wird Strom teuer" in text


def test_flow_control_sentence():
    house = {"flow_control": {"enabled": True, "status": "active", "flow": 46.0, "leader_name": "Bad"}}
    assert ask._flow_line([], house, True) == "Vorlauf 46 °C – Bad braucht das wärmste Wasser."
    assert ask._flow_line([], house, False) == "Flow temperature 46 °C – Bad needs the warmest water."
    house["flow_control"].update(status="idle")
    assert "Untergrenze" in ask._flow_line([], house, True)
    assert ask._flow_line([], {"flow_control": {"enabled": False}}, True) is None
    assert ask._flow_line([], {}, True) is None
    house["flow_control"].update(status="active")
    text = ask.answer("Wie ist der Stand?", [], house, "de")["answer"]
    assert "Vorlauf 46 °C" in text


def test_flow_control_sentence_opentherm():
    fc = {"enabled": True, "kind": "opentherm_gw", "status": "idle", "ch": False}
    assert "ausgeschaltet" in ask._flow_line([], {"flow_control": fc}, True)
    fc["ch"] = None
    assert "Thermostat" in ask._flow_line([], {"flow_control": fc}, True)
    fc["status"] = "unavailable"
    assert ask._flow_line([], {"flow_control": fc}, False) == "The OpenTherm Gateway is unavailable."


def test_tariff_sentences():
    now = datetime(2026, 11, 24, 16, 0)
    house = {"price_plan": {"start": "2026-11-24T17:00+01:00", "end": "2026-11-24T20:00+01:00", "now": False,
                            "preheating": ["wz"], "waiting": [], "source": "tariff"}}
    rooms = [{"id": "wz", "name": "Wohnzimmer"}]
    assert ask._price_lines(rooms, house, now, True) == ["Ab 17:00 gilt der Hochtarif – IHC heizt vorher etwas vor: Wohnzimmer."]
    house["price_plan"]["now"] = True
    assert ask._price_lines(rooms, house, now, False) == ["The high tariff applies right now (until 20:00) – IHC heats less."]
    assert ask._price_lines([], {"tariff_level": "low"}, now, True) == ["Gerade gilt der Niedertarif – IHC speichert etwas Wärme."]
    assert ask._price_lines([], {"tariff_level": "normal"}, now, True) == []


# ── v3.0.0: answers in the ten panel languages ──────────────────────────────

from string import Formatter  # noqa: E402

from custom_components.intelligent_heating_control import ask_texts  # noqa: E402


def _fields(text):
    return sorted(f for _, f, _, _ in Formatter().parse(text) if f)


def test_every_text_has_all_languages_and_same_placeholders():
    tables = {"T": ask_texts.T, "SOURCE": ask_texts.SOURCE, "ADJ": ask_texts.ADJ,
              "CATEGORY": ask_texts.CATEGORY, "MODE": ask_texts.MODE}
    n = len(ask_texts.LANGS)
    for tname, table in tables.items():
        for key, row in table.items():
            assert len(row) == n, (tname, key)
            assert all(isinstance(x, str) and x.strip() for x in row), (tname, key)
            assert all(_fields(x) == _fields(row[0]) for x in row), (tname, key, row)
    for rows in (ask_texts.WEEKDAY_ON, ask_texts.HELP_QUESTIONS):
        assert all(len(r) == (n if rows is ask_texts.WEEKDAY_ON else 6) for r in rows)
    assert len(ask_texts.HELP_QUESTIONS) == n
    for row in (ask_texts.TODAY, ask_texts.TOMORROW, ask_texts.HELP_ROOM, ask_texts.OR, ask_texts.QUOTES):
        assert len(row) == n


def test_help_examples_are_understood_in_every_language():
    """The example questions IHC suggests must lead to the topic they stand for."""
    expected = ["why", "when", "consumption", "savings", "problems", "status"]
    for lg, qs in zip(ask_texts.LANGS, ask_texts.HELP_QUESTIONS):
        filled = [q.format(r="Bad") for q in qs]
        assert [ask.classify(q) for q in filled] == expected, lg
        assert ask.find_room(filled[0], rooms()) == "r1", lg
        assert ask.find_room(filled[1], rooms()) == "r1", lg


def test_language_codes_and_fallback():
    assert ask._lang("fr-FR") == "fr" and ask._lang("pt_BR") == "en" and ask._lang("ja") == "en"
    assert ask._lang(None) == "de" and ask._lang(True) == "de" and ask._lang(False) == "en"
    assert ask.answer("", rooms(), HOUSE, "nb", NOW)["language"] == "en"


def test_answers_in_other_languages():
    res = ask.answer("Bad : pourquoi fait-il froid ?", rooms(), HOUSE, "fr", NOW)
    assert res["topic"] == "why" and res["room_id"] == "r1" and res["language"] == "fr"
    assert "Bad : actuellement 19,2 °C, consigne 22,0 °C." in res["answer"]
    assert "+0,5 K solaire" in res["answer"]
    rs = rooms()
    rs[1]["current_temp"] = 17.5
    res = ask.answer("När blir det varmt i Wohnzimmer?", rs, HOUSE, "sv", NOW)
    assert "nästa värmetid börjar i dag kl. 17:00" in res["answer"]
    assert "IHC börjar ungefär 40 min tidigare" in res["answer"]
    rs[1]["next_period"]["days_ahead"] = 2
    res = ask.answer("Wohnzimmer: kiedy będzie ciepło?", rs, HOUSE, "pl", NOW)
    assert "w środę o 17:00" in res["answer"]
    res = ask.answer("Wohnzimmer: kdy bude teplo?", rs, HOUSE, "cs", NOW)
    assert "ve středu v 17:00" in res["answer"]
    assert "1 godz. 35 min" in ask.answer("", rooms(), HOUSE, "pl", NOW, topic="consumption", room_id="r1")["answer"]
    res = ask.answer("Er alt i orden?", rooms(), HOUSE, "da", NOW)
    assert res["topic"] == "problems" and "Küche: Lavt batteri i termostaten (12 %)." in res["lines"]
    res = ask.answer("Est-ce que tout va bien ?", rooms(), HOUSE, "fr", NOW)
    assert "Küche : Fenêtre ouverte depuis 45 min." in res["lines"]
    res = ask.answer("Wat doet de verwarming?", rooms(), HOUSE, "nl", NOW)
    assert res["lines"][0] == "Buiten 3,5 °C, modus automatisch."
    assert "Er zijn 2 melding(en) – vraag “Is alles in orde?”." in res["lines"]
    res = ask.answer("patata", rooms(), HOUSE, "es", NOW)
    assert res["lines"][0] == "Lo siento, no lo he entendido."
    assert res["lines"][1] == "Puedes preguntar, por ejemplo:"
    assert "«Baño: ¿por qué hace frío?»" in res["lines"][2] and " o «¿Qué hace la calefacción?»" in res["lines"][2]
    res = ask.answer("Quanto ha risparmiato IHC?", rooms(), HOUSE, "it", NOW)
    assert res["topic"] == "savings" and "IHC ha risparmiato circa 12,5 kWh" in res["answer"]
    assert "Corrisponde a circa 11 %" in res["answer"]


def test_price_and_flow_lines_in_other_languages():
    now = datetime(2026, 11, 24, 16, 0)
    plan = {"start": "2026-11-25T01:00:00", "end": "2026-11-25T04:00:00", "now": False,
            "preheating": ["r2"], "source": "tariff"}
    lines = ask._price_lines(rooms(), {"price_plan": plan}, now, "cs")
    assert lines == ["Začátek vysokého tarifu: zítra 01:00 – IHC předem trochu předtápí: Wohnzimmer."]
    fc = {"enabled": True, "status": "unavailable", "kind": "opentherm_gw"}
    assert ask._flow_line([], {"flow_control": fc}, "de") == "Das OpenTherm Gateway ist nicht erreichbar."
    assert ask._flow_line([], {"flow_control": fc}, "it") == "L'OpenTherm Gateway non è raggiungibile."
