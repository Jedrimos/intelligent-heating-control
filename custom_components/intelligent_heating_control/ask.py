"""v3.0.0 – „Frag deine Heizung“: answer everyday questions from IHC's own data.

No AI, no cloud: a question is matched against keywords (German, English and the eight
other panel languages), a room is found by its name, and the answer is assembled from the
numbers IHC already computes every cycle (target temperature and its rule, adjustments,
heating state, learned warm-up time, consumption, savings, hints).

Kept free of any `homeassistant.*` import so it can be unit-tested directly. The
coordinator (`build_ask_answer`) builds the room/house snapshots this module reads.

Answers are German for a German UI and English otherwise – the same rule as the backend
notifications (`coordinator._t`).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Optional

TOPICS = ("why", "when", "consumption", "savings", "status", "problems", "help")

# Keyword lists per topic, already normalised (lower case, no accents/umlauts). A word of
# four or more letters also matches longer words ("verbrauch" → "verbrauchte"); shorter
# ones only match whole words. Entries with a space match as a phrase.
_KEYWORDS: dict[str, tuple[str, ...]] = {
    "consumption": (
        "verbrauch", "verbraucht", "kwh", "kosten", "kostet", "energie", "consumption", "consume",
        "used", "use", "cost", "costs", "energy", "consommation", "consomme", "cout", "coute",
        "verbruik", "verbruikt", "consumo", "gasto", "cuesta", "costa", "zuzycie", "koszt",
        "kosztuje", "spotreba", "stoji", "forbrug", "brugt", "koster", "forbrukning", "kostar",
        "wie viel geheizt", "how much"),
    "savings": (
        "gespart", "spart", "sparen", "einsparung", "ersparnis", "saved", "saving", "savings",
        "save", "economie", "economise", "econom", "bespaard", "besparing", "bespaar", "ahorro",
        "ahorrado", "ahorr", "risparmio", "risparmiato", "risparm", "oszczedn", "uspor", "usetril",
        "sparet", "besparelse", "sparat", "besparing"),
    "when": (
        "wann", "wie lange", "bis wann", "when", "how long", "quand", "combien de temps", "wanneer",
        "hoe lang", "cuando", "cuanto tiempo", "quando", "quanto tempo", "kiedy", "jak dlugo", "kdy",
        "jak dlouho", "hvornar", "hvor lang", "nar", "hur lange"),
    "problems": (
        "problem", "probleme", "fehler", "storung", "kaputt", "defekt", "ordnung", "batterie",
        "warnung", "wrong", "issue", "issues", "broken", "battery", "okay", "alright", "fine",
        "panne", "probleem", "storing", "problema", "averia", "guasto", "awaria", "porucha",
        "fejl", "fel"),
    "why": (
        "warum", "wieso", "weshalb", "kalt", "kuhl", "kuehl", "heiss", "zu warm", "why", "cold",
        "chilly", "hot", "too warm", "pourquoi", "froid", "chaud", "waarom", "koud", "por que",
        "porque", "frio", "calor", "perche", "freddo", "caldo", "dlaczego", "zimno", "goraco",
        "proc", "zima", "chladno", "horko", "hvorfor", "koldt", "varfor", "kallt"),
    "status": (
        "macht", "status", "passiert", "lauft", "laeuft", "heizt", "uberblick", "ueberblick",
        "doing", "going on", "overview", "running", "heating", "fait", "etat", "statut", "doet",
        "hace", "estado", "stato", "robi", "stan", "dela", "stav", "laver", "gor"),
    "help": (
        "hilfe", "help", "was kannst", "what can", "aide", "hulp", "ayuda", "aiuto", "pomoc",
        "napoveda", "hjaelp", "hjalp"),
}
# Order matters: "Wann wird es im Bad warm?" is a when-question even though "warm" is
# also a why-word; "Warum heizt das Bad nicht?" is a why-question although "heizt" is a
# status word.
_ORDER = ("consumption", "savings", "when", "problems", "why", "status", "help")

_FILLERS = {"im", "in", "ins", "der", "dem", "den", "die", "das", "am", "beim", "vom", "the",
            "a", "an", "of", "zimmer", "room"}

_FOLD = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "ø": "o", "æ": "ae",
                       "ł": "l", "đ": "d", "œ": "oe"})


def normalize(text) -> str:
    """Lower case, umlauts folded (ä → ae), other accents removed, punctuation → spaces."""
    t = str(text or "").lower().translate(_FOLD)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _variants(word: str) -> set:
    """German umlauts are typed both ways ("kühl" / "kuehl" / "kuhl")."""
    return {word, word.replace("ae", "a").replace("oe", "o").replace("ue", "u")}


def _matches(norm: str, words: list, keyword: str) -> bool:
    if " " in keyword:
        return f" {keyword} " in f" {norm} "
    for w in words:
        for v in _variants(w):
            if v == keyword or (len(keyword) >= 4 and v.startswith(keyword)):
                return True
    return False


def classify(question) -> Optional[str]:
    """The topic of a question, or None when nothing fits."""
    norm = normalize(question)
    words = norm.split()
    for topic in _ORDER:
        if any(_matches(norm, words, kw) for kw in _KEYWORDS[topic]):
            return topic
    return None


def _collapse(s: str) -> str:
    """"kueche" and "kuche" (Küche typed without umlaut) compare equal."""
    return s.replace("ae", "a").replace("oe", "o").replace("ue", "u")


def find_room(question, rooms: list) -> Optional[str]:
    """Room id whose name appears in the question (longest name first), else None.

    `rooms` is a list of {"id", "name"}. "Bad" also finds "im Badezimmer"; "Kinderzimmer
    Max" is also found by "Max" when no other room has that word.
    """
    norm = _collapse(normalize(question))
    if not norm:
        return None
    words = [w for w in norm.split() if w not in _FILLERS]
    named = sorted(((_collapse(normalize(r.get("name", ""))), r.get("id")) for r in rooms if r.get("id")),
                   key=lambda x: -len(x[0]))
    for name, rid in named:
        if name and f" {name} " in f" {norm} ":
            return rid
    for name, rid in named:
        core = " ".join(w for w in name.split() if w not in _FILLERS) or name
        if len(core) >= 3 and " " not in core and any(
                w.startswith(core) or (len(w) >= 4 and core.startswith(w) and len(w) >= len(core) - 2)
                for w in words):
            return rid
    # multi-word names: a word only this room has ("Kinderzimmer Max" → "Max")
    counts: dict = {}
    for name, _ in named:
        for w in set(name.split()):
            counts[w] = counts.get(w, 0) + 1
    for name, rid in named:
        parts = name.split()
        if len(parts) > 1 and any(len(p) >= 3 and p not in _FILLERS and counts.get(p) == 1 and p in words
                                  for p in parts):
            return rid
    return None


# ── Text building blocks ─────────────────────────────────────────────────────

def _de(lang: Optional[str]) -> bool:
    return str(lang or "de").lower().startswith("de")


def _num(v, de: bool, digits: int = 1) -> str:
    try:
        s = f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return "?"
    return s.replace(".", ",") if de else s


def _temp(v, de: bool) -> str:
    return f"{_num(v, de)} °C"


def _minutes(m, de: bool) -> str:
    try:
        m = int(round(float(m)))
    except (TypeError, ValueError):
        return "?"
    if m < 60:
        return f"{m} min"
    h, rest = divmod(m, 60)
    if de:
        return f"{h} Std. {rest} min" if rest else f"{h} Std."
    return f"{h} h {rest} min" if rest else f"{h} h"


_MODE = {
    "comfort": ("Komfort", "comfort"), "eco": ("Eco", "eco"), "sleep": ("Schlafen", "sleep"),
    "away": ("Abwesend", "away"), "off": ("Aus", "off"), "auto": ("Automatisch", "automatic"),
    "manual": ("Manuell", "manual"), "heat": ("Heizen", "heat"), "vacation": ("Urlaub", "vacation"),
    "guest": ("Gäste", "guests"),
}


def _mode(m, de: bool) -> str:
    pair = _MODE.get(str(m or ""))
    return (pair[0] if de else pair[1]) if pair else str(m or "")


_WEEKDAYS = (("Montag", "Monday"), ("Dienstag", "Tuesday"), ("Mittwoch", "Wednesday"),
             ("Donnerstag", "Thursday"), ("Freitag", "Friday"), ("Samstag", "Saturday"),
             ("Sonntag", "Sunday"))

# Rule that decided the target temperature (room_logic._calculate_target_temp) → sentence.
_SOURCE = {
    "frost_protection": ("Die Heizung ist aus und hält nur den Frostschutz.",
                         "Heating is off and only keeps frost protection."),
    "system_off": ("Die Heizung ist für das ganze Haus ausgeschaltet.",
                   "Heating is switched off for the whole house."),
    "system_away": ("Das Haus steht auf Abwesend – deshalb die Abwesend-Temperatur.",
                    "The house is set to away – so it uses the away temperature."),
    "system_vacation": ("Urlaub – das Haus wird nur leicht temperiert.",
                        "Vacation – the house is only kept mildly warm."),
    "guest_mode": ("Gäste-Modus – das Zimmer hält die Wohlfühltemperatur.",
                   "Guest mode – the room keeps its comfort temperature."),
    "system_heat": ("Das Haus steht auf Heizen – alle Zimmer bekommen die Wohlfühltemperatur.",
                    "The house is set to heat – every room gets its comfort temperature."),
    "temp_threshold_override": ("Das Zimmer war unter seiner Mindestschwelle – IHC heizt zur Sicherheit.",
                                "The room fell below its minimum threshold – IHC heats for safety."),
    "holiday_comfort": ("Heute ist Feiertag oder Ferien – das Zimmer bekommt die Wohlfühltemperatur.",
                        "Today is a holiday – the room gets its comfort temperature."),
    "room_presence_away": ("Im Zimmer ist gerade niemand – deshalb abgesenkt.",
                           "Nobody is in the room – so it is turned down."),
    "pir_absence": ("Der Bewegungsmelder hat länger niemanden gesehen – deshalb abgesenkt.",
                    "The motion sensor has not seen anyone for a while – so it is turned down."),
    "room_off": ("Das Zimmer ist ausgeschaltet.", "The room is switched off."),
    "room_away": ("Das Zimmer steht auf Abwesend.", "The room is set to away."),
    "boost": ("Boost läuft – das Zimmer heizt kurz kräftiger.", "Boost is on – the room heats harder for a while."),
    "comfort": ("Das Zimmer steht fest auf Komfort.", "The room is fixed to comfort."),
    "eco": ("Das Zimmer steht fest auf Eco (abgesenkt).", "The room is fixed to eco (turned down)."),
    "sleep": ("Das Zimmer steht fest auf Schlafen.", "The room is fixed to sleep."),
    "manual": ("Die Temperatur wurde von Hand eingestellt.", "The temperature was set by hand."),
    "comfort_extended": ("Die Wohlfühlzeit wurde verlängert, weil noch jemand da ist.",
                         "Comfort time was extended because someone is still there."),
    "ha_schedule": ("Ein Zeitplan aus Home Assistant ist gerade aktiv.",
                    "A Home Assistant schedule is active right now."),
    "ha_schedule_eco": ("Gerade ist keine Heizzeit im Zeitplan – deshalb Eco.",
                        "No heating time in the schedule right now – so eco."),
    "ha_schedule_sleep": ("Gerade ist keine Heizzeit im Zeitplan – deshalb Schlafen.",
                          "No heating time in the schedule right now – so sleep."),
    "ha_schedule_away": ("Gerade ist keine Heizzeit im Zeitplan – deshalb Abwesend.",
                         "No heating time in the schedule right now – so away."),
    "schedule_eco": ("Gerade ist keine Heizzeit im Zeitplan – deshalb Eco.",
                     "No heating time in the schedule right now – so eco."),
    "schedule_sleep": ("Gerade ist keine Heizzeit im Zeitplan – deshalb Schlafen.",
                       "No heating time in the schedule right now – so sleep."),
    "schedule_away": ("Gerade ist keine Heizzeit im Zeitplan – deshalb Abwesend.",
                      "No heating time in the schedule right now – so away."),
    "preheat": ("IHC heizt schon vor, damit es zur nächsten Heizzeit warm ist.",
                "IHC is pre-heating so the room is warm for the next heating time."),
    "wakeup": ("Warm aufwachen: IHC heizt vor dem Wecker vor.", "Warm wake-up: IHC pre-heats before the alarm."),
    "schedule": ("Laut Zeitplan ist gerade Heizzeit.", "The schedule says it is heating time."),
    "heating_curve": ("Kein Zeitplan aktiv – das Zimmer hält seine Wohlfühltemperatur, an das Wetter angepasst.",
                      "No schedule active – the room keeps its comfort temperature, adjusted to the weather."),
}

_ADJ = {
    "solar": ("Sonnenstrom", "solar"), "price": ("Strompreis", "energy price"),
    "mold": ("Schimmelschutz", "mould protection"), "cold": ("Kälteprognose", "cold forecast"),
    "co2": ("CO₂-Vorheizen", "CO₂ pre-heat"), "felt": ("gefühlt", "felt"),
    "preset_max": ("Maximum", "maximum"), "saving": ("Spar-Regler", "saving dial"),
    "feel": ("Wärmeempfinden", "comfort feedback"), "window_restore": ("Fenster-Wiederherstellung", "window restore"),
    "cascade": ("Fenster-Kaskade", "window cascade"), "tilt": ("Fenster gekippt", "window tilted"),
    "dewpoint": ("Taupunkt-Wächter", "dew-point guard"), "drying": ("Trocknen", "drying"),
    "solar_forecast": ("Sonnenprognose", "sun forecast"), "load_shed": ("Lastabwurf", "load shedding"),
    "setback_limit": ("Absenkung begrenzt", "setback limited"),
    "price_preheat": ("Vorheizen vor teurem Strom", "pre-heating before expensive power"),
    "grid_dimming": ("§14a-Dimmung", "§14a dimming"),
}

_CATEGORY = {
    "window": ("Fenster", "windows"), "away": ("Abwesenheit", "away"), "vacation": ("Urlaub", "vacation"),
    "schedule": ("Zeitplan", "schedule"), "saving": ("Spar-Regler", "saving dial"),
    "afterheat": ("Restwärme", "residual heat"),
}


def _source_sentence(source, de: bool) -> str:
    src = str(source or "")
    restored = src.endswith("+window_restore")
    if restored:
        src = src[: -len("+window_restore")]
    pair = _SOURCE.get(src)
    if pair:
        text = pair[0] if de else pair[1]
    else:
        text = (f"Regel: {src}." if de else f"Rule: {src}.") if src else ""
    if restored:
        text += (" Nach dem Lüften wurde der Wert von vorher wiederhergestellt." if de
                 else " After airing, the previous value was restored.")
    return text.strip()


def _adjustments(room: dict, de: bool) -> Optional[str]:
    adj = room.get("target_adjustments") or []
    parts = []
    for a in adj:
        try:
            d = float(a.get("delta") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if abs(d) < 0.05:
            continue
        pair = _ADJ.get(a.get("key"))
        label = (pair[0] if de else pair[1]) if pair else str(a.get("key"))
        parts.append(f"{'+' if d > 0 else '−'}{_num(abs(d), de)} K {label}")
    if not parts:
        return None
    return ("Dazu kommt: " if de else "Adjusted by: ") + ", ".join(parts) + "."


def _day_word(days_ahead, now: datetime, de: bool) -> str:
    try:
        d = int(days_ahead or 0)
    except (TypeError, ValueError):
        d = 0
    if d <= 0:
        return "heute" if de else "today"
    if d == 1:
        return "morgen" if de else "tomorrow"
    pair = _WEEKDAYS[(now.weekday() + d) % 7]
    return ("am " + pair[0]) if de else ("on " + pair[1])


def _at(iso, now: datetime, de: bool) -> Optional[str]:
    """'17:00' / 'morgen 01:00' / 'tomorrow 01:00' from an ISO time."""
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    days = (t.date() - now.date()).days
    clock = t.strftime("%H:%M")
    return clock if days <= 0 else f"{_day_word(days, now, de)} {clock}"


def _price_lines(rooms: list, house: dict, now: datetime, de: bool) -> list:
    """§14a dimming, fixed tariff windows and the price planner (v3.0.0)."""
    lines = []
    if house.get("grid_dimming_active"):
        lines.append("Der Netzbetreiber dimmt gerade (§14a) – IHC nimmt die Zimmer etwas zurück." if de
                     else "The grid operator is dimming right now (§14a) – IHC turns the rooms down a little.")
    plan = house.get("price_plan")
    level = house.get("tariff_level")
    if not isinstance(plan, dict):
        if level == "high":
            lines.append("Gerade gilt der Hochtarif – IHC heizt weniger." if de
                         else "The high tariff applies right now – IHC heats less.")
        elif level == "low":
            lines.append("Gerade gilt der Niedertarif – IHC speichert etwas Wärme." if de
                         else "The low tariff applies right now – IHC stores a little heat.")
        return lines
    tariff = plan.get("source") == "tariff"
    if plan.get("now"):
        end = _at(plan.get("end"), now, de)
        if tariff:
            lines.append(f"Gerade gilt der Hochtarif (bis {end}) – IHC heizt weniger." if de
                         else f"The high tariff applies right now (until {end}) – IHC heats less.")
        else:
            lines.append(f"Strom ist gerade teuer (bis {end}) – IHC heizt weniger." if de
                         else f"Power is expensive right now (until {end}) – IHC heats less.")
        return lines
    start = _at(plan.get("start"), now, de)
    if tariff:
        head = f"Ab {start} gilt der Hochtarif" if de else f"The high tariff starts at {start}"
    else:
        head = f"Ab {start} wird Strom teuer" if de else f"Power gets expensive from {start}"
    names = {r.get("id"): r.get("name") for r in rooms}
    pre = [str(names.get(rid, rid)) for rid in plan.get("preheating") or []]
    if pre:
        lines.append(head + (" – IHC heizt vorher etwas vor: " if de else " – IHC pre-heats a little beforehand: ")
                     + ", ".join(pre) + ".")
    elif plan.get("waiting"):
        lines.append(head + (" – IHC heizt rechtzeitig vorher etwas vor." if de
                             else " – IHC will pre-heat a little in time."))
    return lines


def _next_period(room: dict, now: datetime, de: bool) -> Optional[str]:
    p = room.get("next_period")
    if not isinstance(p, dict) or not p.get("start"):
        return None
    mode = p.get("mode")
    what = _temp(p.get("temperature"), de) if mode in (None, "", "manual") else _mode(mode, de)
    day = _day_word(p.get("days_ahead"), now, de)
    if de:
        return f"Nächste Heizzeit: {day} ab {p['start']} Uhr ({what})."
    return f"Next heating time: {day} from {p['start']} ({what})."


def _deadband(room: dict) -> float:
    try:
        return float(room.get("deadband") if room.get("deadband") is not None else 0.5)
    except (TypeError, ValueError):
        return 0.5


def _gate(house: dict, room: dict, de: bool) -> Optional[str]:
    """A house-wide reason why nothing heats (start-up, summer, heating period)."""
    if house.get("startup_grace_active"):
        return ("IHC ist gerade erst gestartet und wartet kurz auf alle Sensoren." if de
                else "IHC has just started and waits a moment for all sensors.")
    if house.get("summer_mode"):
        return ("Sommerautomatik – draußen ist es warm genug, die Heizung bleibt aus." if de
                else "Summer mode – it is warm enough outside, heating stays off.")
    if house.get("heating_period_active") is False and not room.get("ignore_heating_period"):
        return ("Die Heizperiode ist gerade aus – deshalb heizt IHC nicht." if de
                else "The heating season is off right now – so IHC does not heat.")
    return None


def _heating_state(room: dict, house: dict, de: bool) -> Optional[str]:
    cur, tgt = room.get("current_temp"), room.get("target_temp")
    if room.get("child_lock"):
        return ("Die Kindersicherung ist an – IHC verstellt in diesem Zimmer nichts." if de
                else "Child lock is on – IHC does not change anything in this room.")
    if room.get("floor_protect_active"):
        return ("Der Estrich-Schutz hat die Fußbodenheizung abgeschaltet – der Boden ist zu warm." if de
                else "Screed protection switched the floor heating off – the floor is too warm.")
    if room.get("window_open"):
        mins = room.get("window_open_minutes")
        since = (f" (seit {_minutes(mins, de)})" if de else f" (for {_minutes(mins, de)})") if mins else ""
        return (f"Das Fenster ist offen{since} – so lange bleibt die Heizung aus." if de
                else f"The window is open{since} – heating stays off until it is closed.")
    if room.get("source") in ("room_off", "system_off"):
        return None
    if room.get("heating"):
        eta = room.get("eta_minutes")
        if eta and cur is not None and tgt is not None and cur < tgt:
            return (f"Die Heizung läuft – das Ziel ist in etwa {_minutes(eta, de)} erreicht." if de
                    else f"Heating is on – the target should be reached in about {_minutes(eta, de)}.")
        return "Die Heizung läuft gerade." if de else "Heating is on right now."
    if cur is None or tgt is None:
        return None
    if cur >= tgt:
        if cur >= tgt + 1.0:
            return ("Es ist wärmer als nötig – die Heizung ist aus. Wahrscheinlich Sonne, Kochen oder Wärme aus Nachbarräumen." if de
                    else "It is warmer than needed – heating is off. Probably sun, cooking or heat from next door.")
        return "Das Ziel ist erreicht – die Heizung ruht." if de else "The target is reached – heating is resting."
    gate = _gate(house, room, de)
    if gate:
        return gate
    if room.get("afterheat_coasting"):
        return ("Der Heizkörper ist noch warm – IHC nutzt die Restwärme und lässt das Ventil schon zu." if de
                else "The radiator is still warm – IHC uses the residual heat and keeps the valve closed.")
    if room.get("optimum_stop_active"):
        return ("Die Wärme reicht voraussichtlich bis zum Ende der Heizzeit – IHC heizt nicht mehr nach." if de
                else "The heat should last until the end of the heating time – IHC does not top up.")
    if room.get("warmup_stall_active"):
        return ("Das Thermostat will heizen, aber das Zimmer wird nicht wärmer – Ventil oder Heizkörper prüfen." if de
                else "The thermostat wants heat but the room is not warming up – check the valve or radiator.")
    if room.get("trv_stuck_valves"):
        return "Ein Ventil sitzt vermutlich fest." if de else "A valve is probably stuck."
    if tgt - cur <= _deadband(room):
        return (f"Die Temperatur liegt im Toleranzbereich ({_num(_deadband(room), de)} K) – IHC heizt erst etwas später." if de
                else f"The temperature is within the tolerance ({_num(_deadband(room), de)} K) – IHC heats a little later.")
    return "Gleich wird nachgeheizt." if de else "Heating will start shortly."


def room_hints(room: dict, de: bool) -> list:
    """Problems IHC knows about in one room (plain sentences)."""
    out = []
    if room.get("sensor_failed"):
        out.append("Das Raumthermometer meldet sich nicht – IHC nutzt die Temperatur des Thermostats." if de
                   else "The room thermometer is not reporting – IHC uses the thermostat temperature.")
    if room.get("trv_low_battery"):
        bat = room.get("trv_min_battery")
        val = f" ({_num(bat, de, 0)} %)" if bat is not None else ""
        out.append(f"Batterie im Thermostat schwach{val}." if de else f"Thermostat battery low{val}.")
    if room.get("warmup_stall_active"):
        out.append("Heizt, wird aber nicht wärmer – Ventil oder Heizkörper prüfen." if de
                   else "Heating but not warming up – check the valve or radiator.")
    if room.get("trv_stuck_valves"):
        out.append("Ein Ventil sitzt vermutlich fest." if de else "A valve is probably stuck.")
    mold = room.get("mold") or {}
    if isinstance(mold, dict) and mold.get("risk"):
        hum = mold.get("humidity")
        val = f" (Luftfeuchte {_num(hum, de, 0)} %)" if de and hum is not None else (
            f" (humidity {_num(hum, de, 0)} %)" if hum is not None else "")
        out.append(f"Schimmelgefahr{val} – bitte lüften." if de else f"Mould risk{val} – please air the room.")
    hc = room.get("heat_check") or {}
    if isinstance(hc, dict) and hc.get("status") == "too_small":
        out.append("Der Heizkörper reicht an sehr kalten Tagen vermutlich nicht." if de
                   else "The radiator is probably too small for very cold days.")
    if room.get("hydraulic_hint") == "too_little":
        out.append("Bekommt im Vergleich zu wenig Wärme – hydraulischer Abgleich empfohlen." if de
                   else "Gets too little heat compared to the others – hydraulic balancing recommended.")
    spread = room.get("spread_info") or {}
    if isinstance(spread, dict) and spread.get("return_hot"):
        out.append(f"Rücklauf am Heizkörper {_temp(spread.get('ret'), de)} – zu heiß, der Kessel nutzt kaum Brennwert." if de
                   else f"Radiator return {_temp(spread.get('ret'), de)} – too hot, the boiler hardly condenses.")
    if isinstance(spread, dict) and spread.get("hp_spread"):
        out.append(f"Spreizung am Heizkörper {_num(spread.get('spread'), de, 1)} K – zu groß für die Wärmepumpe." if de
                   else f"Radiator spread {_num(spread.get('spread'), de, 1)} K – too large for the heat pump.")
    if room.get("window_open") and (room.get("window_open_minutes") or 0) >= 30:
        out.append(f"Fenster seit {_minutes(room.get('window_open_minutes'), de)} offen." if de
                   else f"Window open for {_minutes(room.get('window_open_minutes'), de)}.")
    if room.get("floor_protect_active"):
        out.append("Estrich-Schutz aktiv – der Boden ist zu warm." if de
                   else "Screed protection active – the floor is too warm.")
    return out


# ── Answers per topic ────────────────────────────────────────────────────────

def _why(room: dict, house: dict, now: datetime, de: bool) -> list:
    name, cur, tgt = room.get("name", ""), room.get("current_temp"), room.get("target_temp")
    if cur is not None and tgt is not None:
        lines = [f"{name}: gerade {_temp(cur, de)}, Ziel {_temp(tgt, de)}." if de
                 else f"{name}: {_temp(cur, de)} now, target {_temp(tgt, de)}."]
    elif tgt is not None:
        lines = [f"{name}: Ziel {_temp(tgt, de)}, aber keine Raumtemperatur." if de
                 else f"{name}: target {_temp(tgt, de)}, but no room temperature."]
    else:
        lines = [f"{name}: noch keine Daten." if de else f"{name}: no data yet."]
    src = _source_sentence(room.get("source"), de)
    if src:
        if room.get("source") == "boost" and room.get("boost_remaining"):
            src += (f" Noch {_minutes(room['boost_remaining'], de)}." if de
                    else f" {_minutes(room['boost_remaining'], de)} left.")
        lines.append(src)
    adj = _adjustments(room, de)
    if adj:
        lines.append(adj)
    pp = room.get("price_preheat")
    if isinstance(pp, dict) and pp.get("phase") == "preheat":
        start = _at(pp.get("start"), now, de)
        lines.append(f"Ab {start} wird Strom teuer – das Zimmer wird vorher etwas wärmer und kommt dann ohne Heizen durch." if de
                     else f"Power gets expensive from {start} – the room gets a little warmer beforehand and then lasts without heating.")
    state = _heating_state(room, house, de)
    if state:
        lines.append(state)
    nxt = _next_period(room, now, de)
    if nxt and room.get("source") not in ("schedule", "ha_schedule", "boost", "comfort"):
        lines.append(nxt)
    lines += room_hints(room, de)
    return lines


def _when(room: dict, house: dict, now: datetime, de: bool) -> list:
    name, cur, tgt = room.get("name", ""), room.get("current_temp"), room.get("target_temp")
    comfort = room.get("comfort_temp")
    lines = []
    if room.get("heating") and cur is not None and tgt is not None and cur < tgt:
        eta = room.get("eta_minutes")
        if eta:
            lines.append(f"{name} heizt gerade auf {_temp(tgt, de)} – fertig in etwa {_minutes(eta, de)}." if de
                         else f"{name} is heating to {_temp(tgt, de)} – done in about {_minutes(eta, de)}.")
        elif room.get("preheat_minutes"):
            pre = room["preheat_minutes"]
            lines.append(f"{name} heizt gerade auf {_temp(tgt, de)} – zum Aufheizen braucht es meist etwa {_minutes(pre, de)}." if de
                         else f"{name} is heating to {_temp(tgt, de)} – warming up usually takes about {_minutes(pre, de)}.")
        else:
            lines.append(f"{name} heizt gerade auf {_temp(tgt, de)}; wie lange das dauert, lernt IHC noch." if de
                         else f"{name} is heating to {_temp(tgt, de)}; IHC is still learning how long that takes.")
        return lines
    warm = comfort if comfort is not None else tgt
    if cur is not None and warm is not None and cur >= warm - _deadband(room):
        lines.append(f"Im Zimmer {name} ist es schon warm ({_temp(cur, de)})." if de
                     else f"{name} is already warm ({_temp(cur, de)}).")
        return lines
    state = _heating_state(room, house, de)
    if room.get("window_open") or room.get("child_lock") or _gate(house, room, de):
        if state:
            lines.append(state)
        return lines
    p = room.get("next_period")
    if isinstance(p, dict) and p.get("start"):
        day = _day_word(p.get("days_ahead"), now, de)
        pre = room.get("preheat_minutes")
        lines.append(f"{name}: die nächste Heizzeit beginnt {day} um {p['start']} Uhr." if de
                     else f"{name}: the next heating time starts {day} at {p['start']}.")
        if pre:
            lines.append(f"IHC fängt etwa {_minutes(pre, de)} vorher an, damit es pünktlich warm ist." if de
                         else f"IHC starts about {_minutes(pre, de)} earlier so it is warm on time.")
    elif room.get("source") in ("room_off", "system_off", "frost_protection"):
        lines.append(_source_sentence(room.get("source"), de))
    else:
        lines.append(f"{name} hat keinen weiteren Zeitraum im Plan – gerade gilt: {_source_sentence(room.get('source'), de)}" if de
                     else f"{name} has no further period in its schedule – right now: {_source_sentence(room.get('source'), de)}")
    lines.append("Sofort warm? Starte einen Boost für das Zimmer." if de
                 else "Want it warm right away? Start a boost for the room.")
    return lines


def _when_house(rooms: list, house: dict, de: bool) -> list:
    heating = [r for r in rooms if r.get("heating")]
    if not heating:
        gate = _gate(house, {}, de)
        return [gate or ("Gerade heizt kein Zimmer – alle sind warm genug oder in einer Pause." if de
                         else "No room is heating right now – all are warm enough or in a break.")]
    lines = ["Gerade heizen:" if de else "Heating right now:"]
    for r in heating:
        eta = r.get("eta_minutes")
        tail = (f" (noch etwa {_minutes(eta, de)})" if de else f" (about {_minutes(eta, de)} left)") if eta else ""
        lines.append(f"{r.get('name')} → {_temp(r.get('target_temp'), de)}{tail}.")
    return lines


def _consumption(room: Optional[dict], rooms: list, house: dict, de: bool) -> list:
    price = house.get("price")

    def cost(kwh):
        if not price or kwh is None:
            return ""
        try:
            return f" (≈ {_num(float(kwh) * float(price), de, 2)} €)"
        except (TypeError, ValueError):
            return ""
    if room is not None:
        today, yday = room.get("energy_today_kwh"), room.get("energy_yesterday_kwh")
        rt = room.get("runtime_today_minutes")
        lines = [f"{room.get('name')}: heute etwa {_num(today or 0, de)} kWh{cost(today)}." if de
                 else f"{room.get('name')}: about {_num(today or 0, de)} kWh today{cost(today)}."]
        if yday is not None:
            lines.append(f"Gestern: {_num(yday, de)} kWh." if de else f"Yesterday: {_num(yday, de)} kWh.")
        if rt:
            lines.append(f"Heute {_minutes(rt, de)} geheizt." if de else f"Heated for {_minutes(rt, de)} today.")
        lines.append("Geschätzt aus Heizzeit und Heizkörperleistung." if de
                     else "Estimated from heating time and radiator output.")
        return lines
    today, yday = house.get("energy_today_kwh"), house.get("energy_yesterday_kwh")
    meter = house.get("meter_today_kwh")
    lines = []
    if meter is not None:
        lines.append(f"Heute laut Zähler {_num(meter, de)} kWh{cost(meter)}." if de
                     else f"Today {_num(meter, de)} kWh by the meter{cost(meter)}.")
    else:
        lines.append(f"Heute etwa {_num(today or 0, de)} kWh{cost(today)} (geschätzt)." if de
                     else f"About {_num(today or 0, de)} kWh today{cost(today)} (estimated).")
    if yday is not None:
        lines.append(f"Gestern: {_num(yday, de)} kWh." if de else f"Yesterday: {_num(yday, de)} kWh.")
    top = sorted((r for r in rooms if (r.get("energy_today_kwh") or 0) > 0.05),
                 key=lambda r: -(r.get("energy_today_kwh") or 0))[:3]
    if top:
        lst = ", ".join(f"{r.get('name')} {_num(r.get('energy_today_kwh'), de)} kWh" for r in top)
        lines.append(("Am meisten: " if de else "Most: ") + lst + ".")
    rt = house.get("heating_runtime_today")
    if rt:
        lines.append(f"Irgendein Zimmer hat heute {_minutes(rt, de)} geheizt." if de
                     else f"Some room was heating for {_minutes(rt, de)} today.")
    return lines


def _savings(house: dict, de: bool) -> list:
    s = house.get("savings") or {}
    total = s.get("total_kwh") or 0
    if total < 0.05:
        lines = ["Diesen Monat hat IHC noch nichts Messbares gespart – gezählt wird nur in der Heizsaison." if de
                 else "No measurable savings this month yet – IHC only counts during the heating season."]
    else:
        eur = s.get("total_eur")
        money = f" (≈ {_num(eur, de, 2)} €)" if eur else ""
        lines = [f"Diesen Monat hat IHC etwa {_num(total, de)} kWh gespart{money}." if de
                 else f"IHC saved about {_num(total, de)} kWh this month{money}."]
        cons = s.get("consumption_kwh")
        if cons:
            share = round(100 * total / (total + cons))
            lines.append(f"Das sind etwa {share} % von dem, was ohne IHC nötig gewesen wäre." if de
                         else f"That is about {share} % of what would have been needed without IHC.")
        cats = sorted(((k, v) for k, v in (s.get("by_category") or {}).items() if (v or 0) >= 0.05),
                      key=lambda x: -x[1])
        if cats:
            parts = []
            for k, v in cats:
                pair = _CATEGORY.get(k)
                parts.append(f"{(pair[0] if de else pair[1]) if pair else k} {_num(v, de)} kWh")
            lines.append(("Davon: " if de else "From: ") + ", ".join(parts) + ".")
    prev = s.get("prev_total_kwh")
    if prev:
        lines.append(f"Letzter Monat: {_num(prev, de)} kWh gespart." if de
                     else f"Last month: {_num(prev, de)} kWh saved.")
    return lines


def _flow_line(rooms: list, house: dict, de: bool) -> Optional[str]:
    """v3.0.0 (Beta) – demand-driven flow temperature, if IHC sets it."""
    fc = house.get("flow_control") or {}
    if not fc.get("enabled"):
        return None
    flow = fc.get("flow") if fc.get("flow") is not None else fc.get("target")
    if fc.get("status") == "active" and flow is not None:
        who = fc.get("leader_name") or ""
        if de:
            return f"Vorlauf {flow:.0f} °C – {who} braucht das wärmste Wasser." if who else f"Vorlauf {flow:.0f} °C."
        return f"Flow temperature {flow:.0f} °C – {who} needs the warmest water." if who else f"Flow temperature {flow:.0f} °C."
    otgw = fc.get("kind") == "opentherm_gw"
    if fc.get("status") == "idle":
        if otgw:
            if fc.get("ch") is False:
                return ("Kein Zimmer braucht Wärme – IHC hat den Heizbetrieb am OpenTherm Gateway ausgeschaltet."
                        if de else "No room needs heat – IHC switched central heating off at the OpenTherm Gateway.")
            return ("Kein Zimmer braucht Wärme – der Thermostat behält die Kontrolle am OpenTherm Gateway."
                    if de else "No room needs heat – the thermostat keeps control of the OpenTherm Gateway.")
        return ("Vorlauf auf der Untergrenze – kein Zimmer braucht Wärme." if de
                else "Flow temperature at its minimum – no room needs heat.")
    if fc.get("status") == "unavailable":
        if otgw:
            return ("Das OpenTherm Gateway ist nicht erreichbar." if de
                    else "The OpenTherm Gateway is unavailable.")
        return ("Die Vorlauf-Entität ist nicht erreichbar." if de
                else "The flow temperature entity is unavailable.")
    return None


def _status(rooms: list, house: dict, de: bool, now: Optional[datetime] = None) -> list:
    lines = []
    out = house.get("outdoor_temp")
    mode = house.get("system_mode")
    head = []
    if out is not None:
        head.append(f"Draußen {_temp(out, de)}" if de else f"Outside {_temp(out, de)}")
    if mode:
        head.append(f"Modus {_mode(mode, de)}" if de else f"mode {_mode(mode, de)}")
    if head:
        lines.append(", ".join(head) + ".")
    gate = _gate(house, {}, de)
    if gate:
        lines.append(gate)
    if house.get("guest_mode_active"):
        lines.append("Gäste-Modus ist an." if de else "Guest mode is on.")
    lines += _price_lines(rooms, house, now or datetime.now(), de)
    flow = _flow_line(rooms, house, de)
    if flow:
        lines.append(flow)
    heating = [r.get("name") for r in rooms if r.get("heating")]
    if heating:
        lines.append(("Es heizen: " if de else "Heating: ") + ", ".join(heating) + ".")
    elif not gate:
        lines.append("Gerade heizt kein Zimmer." if de else "No room is heating right now.")
    windows = [r.get("name") for r in rooms if r.get("window_open")]
    if windows:
        lines.append(("Fenster offen: " if de else "Window open: ") + ", ".join(windows) + ".")
    boosts = [r for r in rooms if r.get("source") == "boost" or (r.get("boost_remaining") or 0) > 0]
    if boosts:
        lines.append(("Boost: " if de else "Boost: ") + ", ".join(
            f"{r.get('name')} ({_minutes(r.get('boost_remaining'), de)})" if r.get("boost_remaining")
            else str(r.get("name")) for r in boosts) + ".")
    manual = [r.get("name") for r in rooms if r.get("room_mode") == "manual"]
    if manual:
        lines.append(("Von Hand eingestellt: " if de else "Set by hand: ") + ", ".join(manual) + ".")
    n = sum(len(room_hints(r, de)) for r in rooms)
    if n:
        lines.append(f"Es gibt {n} Hinweis(e) – frag „Ist alles in Ordnung?“." if de
                     else f"There are {n} hint(s) – ask “Is everything okay?”.")
    return lines


def _problems(target: list, de: bool, one_room: bool) -> list:
    lines = []
    for r in target:
        hints = room_hints(r, de)
        if hints:
            lines += [f"{r.get('name')}: {h}" for h in hints]
    if not lines:
        if one_room and target:
            return [f"{target[0].get('name')}: alles in Ordnung." if de else f"{target[0].get('name')}: all good."]
        return ["Alles in Ordnung – IHC hat keine Probleme gefunden." if de else "All good – IHC found no problems."]
    return lines


def _help(de: bool, room_name: Optional[str] = None) -> list:
    r = room_name or ("Bad" if de else "the bathroom")
    if de:
        return ["Du kannst zum Beispiel fragen:",
                f"„Warum ist es im {r} kalt?“, „Wann ist das {r} warm?“, „Wie viel habe ich heute verbraucht?“, "
                "„Was hat IHC gespart?“, „Ist alles in Ordnung?“ oder „Was macht die Heizung gerade?“"]
    return ["You can ask, for example:",
            f"“Why is {r} cold?”, “When will {r} be warm?”, “How much did I use today?”, "
            "“What did IHC save?”, “Is everything okay?” or “What is the heating doing?”"]


def answer(question: Optional[str], rooms: list, house: dict, lang: Optional[str] = "de",
           now: Optional[datetime] = None, topic: Optional[str] = None,
           room_id: Optional[str] = None) -> dict:
    """The answer to one question.

    rooms: room snapshots (see coordinator.build_ask_answer), house: house snapshot.
    `topic`/`room_id` override what is read from the question (panel buttons).
    Returns {answer, lines, topic, room_id, room}.
    """
    de = _de(lang)
    now = now or datetime.now()
    q = question or ""
    if topic not in TOPICS:
        topic = classify(q) if q.strip() else None
    if room_id is None and q.strip():
        room_id = find_room(q, rooms)
    room = next((r for r in rooms if r.get("id") == room_id), None)
    if room is None:
        room_id = None
    understood = True
    if topic is None:
        if room is not None:
            topic = "why"
        elif q.strip():
            topic, understood = "help", False
        else:
            topic = "status"

    if topic == "why" and room is None:
        # "Warum ist es so kalt?" without a room: the room furthest below its target
        cold = [r for r in rooms if r.get("current_temp") is not None and r.get("target_temp") is not None
                and r["target_temp"] - r["current_temp"] > 0.5]
        if cold:
            room = max(cold, key=lambda r: r["target_temp"] - r["current_temp"])
            room_id = room.get("id")
        else:
            topic = "status"

    if topic == "why":
        lines = _why(room, house, now, de)
    elif topic == "when":
        lines = _when(room, house, now, de) if room is not None else _when_house(rooms, house, de)
    elif topic == "consumption":
        lines = _consumption(room, rooms, house, de)
    elif topic == "savings":
        lines = _savings(house, de)
    elif topic == "problems":
        lines = _problems([room] if room is not None else rooms, de, room is not None)
    elif topic == "status":
        lines = _why(room, house, now, de) if room is not None else _status(rooms, house, de, now)
    else:
        lines = _help(de, room.get("name") if room else None)
        if not understood:
            lines.insert(0, "Das habe ich nicht verstanden." if de else "Sorry, I did not understand that.")
    lines = [ln for ln in lines if ln]
    return {
        "answer": " ".join(lines),
        "lines": lines,
        "topic": topic,
        "room_id": room_id,
        "room": room.get("name") if room else None,
    }
