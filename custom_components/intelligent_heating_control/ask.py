"""v3.0.0 – „Frag deine Heizung“: answer everyday questions from IHC's own data.

No AI, no cloud: a question is matched against keywords (German, English and the eight
other panel languages), a room is found by its name, and the answer is assembled from the
numbers IHC already computes every cycle (target temperature and its rule, adjustments,
heating state, learned warm-up time, consumption, savings, hints).

Kept free of any `homeassistant.*` import so it can be unit-tested directly. The
coordinator (`build_ask_answer`) builds the room/house snapshots this module reads.

Answers come in the ten panel languages (de, en, fr, nl, es, it, pl, cs, da, sv); the texts
live in `ask_texts.py`. Any other language gets English.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Optional

from .ask_texts import (
    ADJ, CATEGORY, DECIMAL_COMMA, HELP_QUESTIONS, HELP_ROOM, HOUR, LANGS, MODE, OR, QUOTES, SOURCE, T,
    TODAY, TOMORROW, WEEKDAY_ON,
)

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
        "consum", "gastado", "zuzy", "spotreb", "forbruk", "wie viel geheizt", "how much"),
    "savings": (
        "gespart", "spart", "sparen", "einsparung", "ersparnis", "saved", "saving", "savings",
        "save", "economie", "economise", "econom", "bespaard", "besparing", "bespaar", "ahorro",
        "ahorrado", "ahorr", "risparmio", "risparmiato", "risparm", "oszczedn", "uspor", "usetril",
        "sparet", "besparelse", "sparat", "besparing", "zaoszcz", "oszczedz"),
    "when": (
        "wann", "wie lange", "bis wann", "when", "how long", "quand", "combien de temps", "wanneer",
        "hoe lang", "cuando", "cuanto tiempo", "quando", "quanto tempo", "kiedy", "jak dlugo", "kdy",
        "jak dlouho", "hvornar", "hvor lang", "nar", "hur lange"),
    "problems": (
        "problem", "probleme", "fehler", "storung", "kaputt", "defekt", "ordnung", "batterie",
        "warnung", "wrong", "issue", "issues", "broken", "battery", "okay", "alright", "fine",
        "panne", "probleem", "storing", "problema", "averia", "guasto", "awaria", "porucha",
        "fejl", "fel", "tout va bien", "in orde", "todo bien", "tutto a posto", "tutto ok",
        "w porzadku", "v poradku", "i orden", "ordning"),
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
            "a", "an", "of", "zimmer", "room", "le", "la", "les", "l", "du", "des", "de", "dans",
            "het", "el", "los", "las", "del", "en", "il", "lo", "nel", "nella", "w", "we", "v", "ve",
            "i", "pa"}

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

def _lang(lang) -> str:
    """Language code of the answer: one of `LANGS`, else English. True/False = de/en."""
    if lang is True:
        return "de"
    if lang is False:
        return "en"
    code = str(lang or "de").lower().replace("_", "-").split("-")[0]
    return code if code in LANGS else "en"


def _pick(lg, row) -> str:
    """The entry of a language tuple (English if empty)."""
    return row[LANGS.index(_lang(lg))] or row[1]


def _t(lg, key: str, **kw) -> str:
    text = _pick(lg, T[key])
    return text.format(**kw) if kw else text


def _num(v, lg, digits: int = 1) -> str:
    try:
        s = f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return "?"
    return s.replace(".", ",") if _lang(lg) in DECIMAL_COMMA else s


def _temp(v, lg) -> str:
    return f"{_num(v, lg)} °C"


def _minutes(m, lg) -> str:
    try:
        m = int(round(float(m)))
    except (TypeError, ValueError):
        return "?"
    if m < 60:
        return f"{m} min"
    h, rest = divmod(m, 60)
    unit = HOUR.get(_lang(lg), "h")
    return f"{h} {unit} {rest} min" if rest else f"{h} {unit}"


def _mode(m, lg) -> str:
    row = MODE.get(str(m or ""))
    return _pick(lg, row) if row else str(m or "")


# Kept as names for the tests and for anyone adding a rule: every `source` of
# decision_reason needs a sentence here (ask_texts.SOURCE).
_SOURCE = SOURCE
_ADJ = ADJ
_CATEGORY = CATEGORY


def _source_sentence(source, lg) -> str:
    src = str(source or "")
    restored = src.endswith("+window_restore")
    if restored:
        src = src[: -len("+window_restore")]
    row = _SOURCE.get(src)
    if row:
        text = _pick(lg, row)
    else:
        text = _t(lg, "rule", src=src) if src else ""
    if restored:
        text += " " + _t(lg, "restored")
    return text.strip()


def _adjustments(room: dict, lg) -> Optional[str]:
    adj = room.get("target_adjustments") or []
    parts = []
    for a in adj:
        try:
            d = float(a.get("delta") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if abs(d) < 0.05:
            continue
        row = _ADJ.get(a.get("key"))
        label = _pick(lg, row) if row else str(a.get("key"))
        parts.append(f"{'+' if d > 0 else '−'}{_num(abs(d), lg)} K {label}")
    if not parts:
        return None
    return _t(lg, "adjusted", list=", ".join(parts))


def _day_word(days_ahead, now: datetime, lg) -> str:
    try:
        d = int(days_ahead or 0)
    except (TypeError, ValueError):
        d = 0
    if d <= 0:
        return _pick(lg, TODAY)
    if d == 1:
        return _pick(lg, TOMORROW)
    return _pick(lg, WEEKDAY_ON[(now.weekday() + d) % 7])


def _at(iso, now: datetime, lg) -> Optional[str]:
    """'17:00' / 'morgen 01:00' / 'tomorrow 01:00' from an ISO time."""
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    days = (t.date() - now.date()).days
    clock = t.strftime("%H:%M")
    return clock if days <= 0 else f"{_day_word(days, now, lg)} {clock}"


def _price_lines(rooms: list, house: dict, now: datetime, lg) -> list:
    """§14a dimming, fixed tariff windows and the price planner (v3.0.0)."""
    lines = []
    if house.get("grid_dimming_active"):
        lines.append(_t(lg, "grid_dimming"))
    plan = house.get("price_plan")
    level = house.get("tariff_level")
    if not isinstance(plan, dict):
        if level == "high":
            lines.append(_t(lg, "tariff_high_now"))
        elif level == "low":
            lines.append(_t(lg, "tariff_low_now"))
        return lines
    tariff = plan.get("source") == "tariff"
    if plan.get("now"):
        end = _at(plan.get("end"), now, lg)
        lines.append(_t(lg, "tariff_high_until" if tariff else "price_high_until", end=end))
        return lines
    head = _t(lg, "tariff_high_from" if tariff else "price_high_from", start=_at(plan.get("start"), now, lg))
    names = {r.get("id"): r.get("name") for r in rooms}
    pre = [str(names.get(rid, rid)) for rid in plan.get("preheating") or []]
    if pre:
        lines.append(head + _t(lg, "preheat_rooms", rooms=", ".join(pre)))
    elif plan.get("waiting"):
        lines.append(head + _t(lg, "preheat_waiting"))
    return lines


def _next_period(room: dict, now: datetime, lg) -> Optional[str]:
    p = room.get("next_period")
    if not isinstance(p, dict) or not p.get("start"):
        return None
    mode = p.get("mode")
    what = _temp(p.get("temperature"), lg) if mode in (None, "", "manual") else _mode(mode, lg)
    return _t(lg, "next_period", day=_day_word(p.get("days_ahead"), now, lg), start=p["start"], what=what)


def _deadband(room: dict) -> float:
    try:
        return float(room.get("deadband") if room.get("deadband") is not None else 0.5)
    except (TypeError, ValueError):
        return 0.5


def _gate(house: dict, room: dict, lg) -> Optional[str]:
    """A house-wide reason why nothing heats (start-up, summer, heating period)."""
    if house.get("startup_grace_active"):
        return _t(lg, "startup")
    if house.get("summer_mode"):
        return _t(lg, "summer")
    if house.get("heating_period_active") is False and not room.get("ignore_heating_period"):
        return _t(lg, "season_off")
    return None


def _heating_state(room: dict, house: dict, lg) -> Optional[str]:
    cur, tgt = room.get("current_temp"), room.get("target_temp")
    if room.get("child_lock"):
        return _t(lg, "child_lock")
    if room.get("floor_protect_active"):
        return _t(lg, "floor_protect")
    if room.get("window_open"):
        mins = room.get("window_open_minutes")
        since = _t(lg, "window_since", dur=_minutes(mins, lg)) if mins else ""
        return _t(lg, "window_open", since=since)
    if room.get("source") in ("room_off", "system_off"):
        return None
    if room.get("heating"):
        eta = room.get("eta_minutes")
        if eta and cur is not None and tgt is not None and cur < tgt:
            return _t(lg, "heating_eta", dur=_minutes(eta, lg))
        return _t(lg, "heating_on")
    if cur is None or tgt is None:
        return None
    if cur >= tgt:
        return _t(lg, "too_warm" if cur >= tgt + 1.0 else "reached")
    gate = _gate(house, room, lg)
    if gate:
        return gate
    if room.get("afterheat_coasting"):
        return _t(lg, "coasting")
    if room.get("optimum_stop_active"):
        return _t(lg, "optimum_stop")
    if room.get("warmup_stall_active"):
        return _t(lg, "stall")
    if room.get("trv_stuck_valves"):
        return _t(lg, "stuck")
    if tgt - cur <= _deadband(room):
        return _t(lg, "deadband", k=_num(_deadband(room), lg))
    return _t(lg, "soon")


def room_hints(room: dict, lg) -> list:
    """Problems IHC knows about in one room (plain sentences)."""
    out = []
    if room.get("sensor_failed"):
        out.append(_t(lg, "sensor_failed"))
    if room.get("trv_low_battery"):
        bat = room.get("trv_min_battery")
        out.append(_t(lg, "battery", val=f" ({_num(bat, lg, 0)} %)" if bat is not None else ""))
    if room.get("warmup_stall_active"):
        out.append(_t(lg, "stall_hint"))
    if room.get("trv_stuck_valves"):
        out.append(_t(lg, "stuck"))
    mold = room.get("mold") or {}
    if isinstance(mold, dict) and mold.get("risk"):
        hum = mold.get("humidity")
        val = _t(lg, "humidity", pct=_num(hum, lg, 0)) if hum is not None else ""
        out.append(_t(lg, "mold", val=val))
    hc = room.get("heat_check") or {}
    if isinstance(hc, dict) and hc.get("status") == "too_small":
        out.append(_t(lg, "radiator_small"))
    if room.get("hydraulic_hint") == "too_little":
        out.append(_t(lg, "hydraulic"))
    spread = room.get("spread_info") or {}
    if isinstance(spread, dict) and spread.get("return_hot"):
        out.append(_t(lg, "return_hot", t=_temp(spread.get("ret"), lg)))
    if isinstance(spread, dict) and spread.get("hp_spread"):
        out.append(_t(lg, "hp_spread", k=_num(spread.get("spread"), lg, 1)))
    if room.get("window_open") and (room.get("window_open_minutes") or 0) >= 30:
        out.append(_t(lg, "window_long", dur=_minutes(room.get("window_open_minutes"), lg)))
    if room.get("floor_protect_active"):
        out.append(_t(lg, "floor_hint"))
    return out


# ── Answers per topic ────────────────────────────────────────────────────────

def _why(room: dict, house: dict, now: datetime, lg) -> list:
    name, cur, tgt = room.get("name", ""), room.get("current_temp"), room.get("target_temp")
    if cur is not None and tgt is not None:
        lines = [_t(lg, "why_now", name=name, cur=_temp(cur, lg), tgt=_temp(tgt, lg))]
    elif tgt is not None:
        lines = [_t(lg, "why_no_temp", name=name, tgt=_temp(tgt, lg))]
    else:
        lines = [_t(lg, "why_no_data", name=name)]
    src = _source_sentence(room.get("source"), lg)
    if src:
        if room.get("source") == "boost" and room.get("boost_remaining"):
            src += " " + _t(lg, "boost_left", dur=_minutes(room["boost_remaining"], lg))
        lines.append(src)
    adj = _adjustments(room, lg)
    if adj:
        lines.append(adj)
    pp = room.get("price_preheat")
    if isinstance(pp, dict) and pp.get("phase") == "preheat":
        lines.append(_t(lg, "price_preheat_room", start=_at(pp.get("start"), now, lg)))
    state = _heating_state(room, house, lg)
    if state:
        lines.append(state)
    nxt = _next_period(room, now, lg)
    if nxt and room.get("source") not in ("schedule", "ha_schedule", "boost", "comfort"):
        lines.append(nxt)
    lines += room_hints(room, lg)
    return lines


def _when(room: dict, house: dict, now: datetime, lg) -> list:
    name, cur, tgt = room.get("name", ""), room.get("current_temp"), room.get("target_temp")
    comfort = room.get("comfort_temp")
    lines = []
    if room.get("heating") and cur is not None and tgt is not None and cur < tgt:
        eta = room.get("eta_minutes")
        if eta:
            lines.append(_t(lg, "when_eta", name=name, tgt=_temp(tgt, lg), dur=_minutes(eta, lg)))
        elif room.get("preheat_minutes"):
            lines.append(_t(lg, "when_learned", name=name, tgt=_temp(tgt, lg),
                            dur=_minutes(room["preheat_minutes"], lg)))
        else:
            lines.append(_t(lg, "when_learning", name=name, tgt=_temp(tgt, lg)))
        return lines
    warm = comfort if comfort is not None else tgt
    if cur is not None and warm is not None and cur >= warm - _deadband(room):
        lines.append(_t(lg, "already_warm", name=name, cur=_temp(cur, lg)))
        return lines
    state = _heating_state(room, house, lg)
    if room.get("window_open") or room.get("child_lock") or _gate(house, room, lg):
        if state:
            lines.append(state)
        return lines
    p = room.get("next_period")
    if isinstance(p, dict) and p.get("start"):
        day = _day_word(p.get("days_ahead"), now, lg)
        pre = room.get("preheat_minutes")
        lines.append(_t(lg, "next_starts", name=name, day=day, start=p["start"]))
        if pre:
            lines.append(_t(lg, "preheat_before", dur=_minutes(pre, lg)))
    elif room.get("source") in ("room_off", "system_off", "frost_protection"):
        lines.append(_source_sentence(room.get("source"), lg))
    else:
        lines.append(_t(lg, "no_more_period", name=name, rule=_source_sentence(room.get("source"), lg)))
    lines.append(_t(lg, "boost_tip"))
    return lines


def _when_house(rooms: list, house: dict, lg) -> list:
    heating = [r for r in rooms if r.get("heating")]
    if not heating:
        return [_gate(house, {}, lg) or _t(lg, "none_heating_break")]
    lines = [_t(lg, "heating_now_head")]
    for r in heating:
        eta = r.get("eta_minutes")
        tail = _t(lg, "left_tail", dur=_minutes(eta, lg)) if eta else ""
        lines.append(f"{r.get('name')} → {_temp(r.get('target_temp'), lg)}{tail}.")
    return lines


def _consumption(room: Optional[dict], rooms: list, house: dict, lg) -> list:
    price = house.get("price")

    def cost(kwh):
        if not price or kwh is None:
            return ""
        try:
            return f" (≈ {_num(float(kwh) * float(price), lg, 2)} €)"
        except (TypeError, ValueError):
            return ""
    if room is not None:
        today, yday = room.get("energy_today_kwh"), room.get("energy_yesterday_kwh")
        rt = room.get("runtime_today_minutes")
        lines = [_t(lg, "room_today", name=room.get("name"), kwh=_num(today or 0, lg), cost=cost(today))]
        if yday is not None:
            lines.append(_t(lg, "yesterday", kwh=_num(yday, lg)))
        if rt:
            lines.append(_t(lg, "heated_today", dur=_minutes(rt, lg)))
        lines.append(_t(lg, "estimated_note"))
        return lines
    today, yday = house.get("energy_today_kwh"), house.get("energy_yesterday_kwh")
    meter = house.get("meter_today_kwh")
    if meter is not None:
        lines = [_t(lg, "meter_today", kwh=_num(meter, lg), cost=cost(meter))]
    else:
        lines = [_t(lg, "house_today", kwh=_num(today or 0, lg), cost=cost(today))]
    if yday is not None:
        lines.append(_t(lg, "yesterday", kwh=_num(yday, lg)))
    top = sorted((r for r in rooms if (r.get("energy_today_kwh") or 0) > 0.05),
                 key=lambda r: -(r.get("energy_today_kwh") or 0))[:3]
    if top:
        lines.append(_t(lg, "most", list=", ".join(
            f"{r.get('name')} {_num(r.get('energy_today_kwh'), lg)} kWh" for r in top)))
    rt = house.get("heating_runtime_today")
    if rt:
        lines.append(_t(lg, "house_runtime", dur=_minutes(rt, lg)))
    return lines


def _savings(house: dict, lg) -> list:
    s = house.get("savings") or {}
    total = s.get("total_kwh") or 0
    if total < 0.05:
        lines = [_t(lg, "no_savings")]
    else:
        eur = s.get("total_eur")
        money = f" (≈ {_num(eur, lg, 2)} €)" if eur else ""
        lines = [_t(lg, "saved_month", kwh=_num(total, lg), money=money)]
        cons = s.get("consumption_kwh")
        if cons:
            lines.append(_t(lg, "share", pct=round(100 * total / (total + cons))))
        cats = sorted(((k, v) for k, v in (s.get("by_category") or {}).items() if (v or 0) >= 0.05),
                      key=lambda x: -x[1])
        if cats:
            parts = []
            for k, v in cats:
                row = _CATEGORY.get(k)
                parts.append(f"{_pick(lg, row) if row else k} {_num(v, lg)} kWh")
            lines.append(_t(lg, "from_cats", list=", ".join(parts)))
    prev = s.get("prev_total_kwh")
    if prev:
        lines.append(_t(lg, "last_month", kwh=_num(prev, lg)))
    return lines


def _flow_line(rooms: list, house: dict, lg) -> Optional[str]:
    """v3.0.0 (Beta) – demand-driven flow temperature, if IHC sets it."""
    fc = house.get("flow_control") or {}
    if not fc.get("enabled"):
        return None
    flow = fc.get("flow") if fc.get("flow") is not None else fc.get("target")
    if fc.get("status") == "active" and flow is not None:
        who = fc.get("leader_name") or ""
        if who:
            return _t(lg, "flow_leader", flow=f"{flow:.0f}", who=who)
        return _t(lg, "flow_plain", flow=f"{flow:.0f}")
    otgw = fc.get("kind") == "opentherm_gw"
    if fc.get("status") == "idle":
        if otgw:
            return _t(lg, "otgw_ch_off" if fc.get("ch") is False else "otgw_idle")
        return _t(lg, "flow_min")
    if fc.get("status") == "unavailable":
        return _t(lg, "otgw_unavailable" if otgw else "flow_unavailable")
    return None


def _quoted_question(lg, index: int, room: Optional[str] = None) -> str:
    """One help example question in the language's quotes."""
    i = LANGS.index(_lang(lg))
    q = HELP_QUESTIONS[i][index].format(r=room or HELP_ROOM[i])
    return f"{QUOTES[i][0]}{q}{QUOTES[i][1]}"


def _status(rooms: list, house: dict, lg, now: Optional[datetime] = None) -> list:
    lines = []
    out = house.get("outdoor_temp")
    mode = house.get("system_mode")
    head = []
    if out is not None:
        head.append(_t(lg, "outside", t=_temp(out, lg)))
    if mode:
        head.append(_t(lg, "mode", mode=_mode(mode, lg)))
    if head:
        lines.append(", ".join(head) + ".")
    gate = _gate(house, {}, lg)
    if gate:
        lines.append(gate)
    if house.get("guest_mode_active"):
        lines.append(_t(lg, "guest_on"))
    lines += _price_lines(rooms, house, now or datetime.now(), lg)
    flow = _flow_line(rooms, house, lg)
    if flow:
        lines.append(flow)
    heating = [r.get("name") for r in rooms if r.get("heating")]
    if heating:
        lines.append(_t(lg, "heating_list", list=", ".join(heating)))
    elif not gate:
        lines.append(_t(lg, "none_heating"))
    windows = [r.get("name") for r in rooms if r.get("window_open")]
    if windows:
        lines.append(_t(lg, "windows_open", list=", ".join(windows)))
    boosts = [r for r in rooms if r.get("source") == "boost" or (r.get("boost_remaining") or 0) > 0]
    if boosts:
        lines.append(_t(lg, "boosts", list=", ".join(
            f"{r.get('name')} ({_minutes(r.get('boost_remaining'), lg)})" if r.get("boost_remaining")
            else str(r.get("name")) for r in boosts)))
    manual = [r.get("name") for r in rooms if r.get("room_mode") == "manual"]
    if manual:
        lines.append(_t(lg, "manual_list", list=", ".join(manual)))
    n = sum(len(room_hints(r, lg)) for r in rooms)
    if n:
        lines.append(_t(lg, "hints_count", n=n, q=_quoted_question(lg, 4)))
    return lines


def _problems(target: list, lg, one_room: bool) -> list:
    lines = []
    for r in target:
        hints = room_hints(r, lg)
        if hints:
            lines += [_t(lg, "room_line", name=r.get("name"), text=h) for h in hints]
    if not lines:
        if one_room and target:
            return [_t(lg, "room_all_good", name=target[0].get("name"))]
        return [_t(lg, "all_good")]
    return lines


def _help(lg, room_name: Optional[str] = None) -> list:
    i = LANGS.index(_lang(lg))
    qs = [_quoted_question(lg, n, room_name) for n in range(len(HELP_QUESTIONS[i]))]
    return [_t(lg, "help_intro"), ", ".join(qs[:-1]) + f" {OR[i]} " + qs[-1]]


def answer(question: Optional[str], rooms: list, house: dict, lang: Optional[str] = "de",
           now: Optional[datetime] = None, topic: Optional[str] = None,
           room_id: Optional[str] = None) -> dict:
    """The answer to one question.

    rooms: room snapshots (see coordinator.build_ask_answer), house: house snapshot.
    `topic`/`room_id` override what is read from the question (panel buttons).
    Returns {answer, lines, topic, room_id, room, language}.
    """
    lg = _lang(lang)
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
        lines = _why(room, house, now, lg)
    elif topic == "when":
        lines = _when(room, house, now, lg) if room is not None else _when_house(rooms, house, lg)
    elif topic == "consumption":
        lines = _consumption(room, rooms, house, lg)
    elif topic == "savings":
        lines = _savings(house, lg)
    elif topic == "problems":
        lines = _problems([room] if room is not None else rooms, lg, room is not None)
    elif topic == "status":
        lines = _why(room, house, now, lg) if room is not None else _status(rooms, house, lg, now)
    else:
        lines = _help(lg, room.get("name") if room else None)
        if not understood:
            lines.insert(0, _t(lg, "not_understood"))
    lines = [ln for ln in lines if ln]
    return {
        "answer": " ".join(lines),
        "lines": lines,
        "topic": topic,
        "room_id": room_id,
        "room": room.get("name") if room else None,
        "language": lg,
    }
