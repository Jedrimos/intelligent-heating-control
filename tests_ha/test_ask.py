"""v3.0.0 – „Frag deine Heizung“: the ask service answers from the running coordinator."""
import pytest
from homeassistant.exceptions import HomeAssistantError

from .conftest import DOMAIN, cycle, room, temp_sensor, trv


async def _ask(hass, **data):
    return await hass.services.async_call(DOMAIN, "ask", data, blocking=True, return_response=True)


async def _two_rooms(hass, setup_ihc):
    trv(hass, "climate.trv_bad", current=18.0, target=18.0)
    trv(hass, "climate.trv_wz", current=21.5, target=21.0)
    temp_sensor(hass, "sensor.t_bad", 18.0)
    temp_sensor(hass, "sensor.t_wz", 21.5)
    coord, hw = await setup_ihc([
        room("bad", "Bad", temp_sensor="sensor.t_bad", valve_entity="climate.trv_bad",
             valve_entities=["climate.trv_bad"]),
        room("wz", "Wohnzimmer", temp_sensor="sensor.t_wz", valve_entity="climate.trv_wz",
             valve_entities=["climate.trv_wz"]),
    ])
    coord.set_room_mode("bad", "comfort")
    coord.set_room_mode("wz", "comfort")
    await cycle(hass, coord)
    return coord


async def test_why_question_finds_the_room_and_explains_it(hass, setup_ihc):
    await _two_rooms(hass, setup_ihc)
    resp = await _ask(hass, question="Warum ist es im Badezimmer so kalt?", language="de")
    assert resp["topic"] == "why" and resp["room_id"] == "bad" and resp["room"] == "Bad"
    assert resp["lines"][0].startswith("Bad: gerade 18,0 °C, Ziel ")
    assert "Das Zimmer steht fest auf Komfort." in resp["answer"]
    assert "Die Heizung läuft" in resp["answer"]


async def test_english_answer_and_room_by_name(hass, setup_ihc):
    await _two_rooms(hass, setup_ihc)
    resp = await _ask(hass, topic="why", name="Wohnzimmer", language="en")
    assert resp["room_id"] == "wz"
    assert resp["lines"][0].startswith("Wohnzimmer: 21.5 °C now")


async def test_default_language_follows_home_assistant(hass, setup_ihc):
    await _two_rooms(hass, setup_ihc)
    hass.config.language = "de"
    resp = await _ask(hass, question="Ist alles in Ordnung?")
    assert resp["topic"] == "problems"
    assert resp["answer"] == "Alles in Ordnung – IHC hat keine Probleme gefunden."
    hass.config.language = "en"
    resp = await _ask(hass, question="Is everything okay?")
    assert resp["answer"].startswith("All good")


async def test_answers_in_the_other_panel_languages(hass, setup_ihc):
    """v3.0.0 – French, Polish, Swedish … from the panel's language; unknown → English."""
    await _two_rooms(hass, setup_ihc)
    resp = await _ask(hass, question="Bad : pourquoi fait-il froid ?", language="fr")
    assert resp["topic"] == "why" and resp["room_id"] == "bad" and resp["language"] == "fr"
    assert resp["lines"][0].startswith("Bad : actuellement 18,0 °C, consigne ")
    assert "La pièce est réglée en permanence sur confort." in resp["answer"]
    assert "Le chauffage fonctionne" in resp["answer"]
    resp = await _ask(hass, question="Co robi ogrzewanie?", language="pl")
    assert resp["topic"] == "status" and "Grzeją: Bad." in resp["lines"]
    resp = await _ask(hass, question="Är allt i sin ordning?", language="sv")
    assert resp["answer"] == "Allt i sin ordning – IHC hittade inga problem."
    hass.config.language = "cs"
    resp = await _ask(hass, question="Je všechno v pořádku?")
    assert resp["answer"] == "Všechno v pořádku – IHC nenašel žádné problémy."
    resp = await _ask(hass, topic="status", language="ja")
    assert resp["language"] == "en" and "Heating: Bad." in resp["lines"]


async def test_status_lists_the_heating_room(hass, setup_ihc):
    await _two_rooms(hass, setup_ihc)
    resp = await _ask(hass, question="Was macht die Heizung gerade?", language="de")
    assert resp["topic"] == "status"
    assert "Es heizen: Bad." in resp["lines"]


async def test_window_open_is_explained(hass, setup_ihc):
    trv(hass, "climate.trv_bad", current=18.0, target=18.0)
    temp_sensor(hass, "sensor.t_bad", 18.0)
    hass.states.async_set("binary_sensor.fenster_bad", "on")
    coord, hw = await setup_ihc([
        room("bad", "Bad", temp_sensor="sensor.t_bad", valve_entity="climate.trv_bad",
             valve_entities=["climate.trv_bad"], window_sensor="binary_sensor.fenster_bad",
             window_sensors=["binary_sensor.fenster_bad"], window_reaction_time=0),
    ])
    coord.set_room_mode("bad", "comfort")
    await cycle(hass, coord, 2)
    resp = await _ask(hass, question="Wann ist das Bad warm?", language="de")
    assert resp["topic"] == "when"
    assert "Das Fenster ist offen" in resp["answer"]


async def test_consumption_and_savings_answer(hass, setup_ihc):
    await _two_rooms(hass, setup_ihc)
    resp = await _ask(hass, question="Wie viel habe ich heute verbraucht?", language="de")
    assert resp["topic"] == "consumption" and "kWh" in resp["answer"]
    resp = await _ask(hass, question="Was hat IHC gespart?", language="de")
    assert resp["topic"] == "savings" and resp["answer"]


async def test_unknown_question_and_empty_call(hass, setup_ihc):
    await _two_rooms(hass, setup_ihc)
    resp = await _ask(hass, question="Kartoffelsalat", language="de")
    assert resp["topic"] == "help" and resp["lines"][0] == "Das habe ich nicht verstanden."
    with pytest.raises(HomeAssistantError):
        await _ask(hass)
