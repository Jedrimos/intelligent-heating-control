"""Heat-load and radiator check (3.0.0) – HA-free, unit-tested.

Hints only: IHC never changes the radiators or the heat source.

The learned room model (thermal_model.py, dT/dt = a·(T_out − T) + b·u + c·S, u = radiator
output share) gives rise = b/a: how many kelvin above the outdoor temperature a room settles
with its radiators at full output, at the water temperatures it was heated with lately.
A radiator's output scales with the EN 442 output factor of the water temperatures, so

    rise on the design day = rise × factor(design flow) / factor(lately)

The room still reaches its comfort temperature on the coldest day if that is at least
comfort − design outdoor temperature. The radiator's rated power cancels out – the check
works without anyone knowing it. With a rated power the same numbers give the room's heat
load: H = P_full / rise (W/K), heat load = H × (comfort − design outdoor).

Rooms whose thermostat reports no valve opening are learned with "heating = full output",
which underestimates the radiator: there an "enough" is certain, a "too small" is not
(status "unsure").
"""
from __future__ import annotations

from typing import Optional

from .heat_output import DESIGN_OUTDOOR, output_factor

COND_ALPHA = 0.03        # memory of the water-temperature average (weighted by output share)
MIN_SHARE = 0.3          # output share that counts as "clearly heating"
MIN_HEATED = 12          # model samples (10 min each) clearly heating → about 2 h
VALVE_SHARE = 0.8        # share of those samples with a valve signal → "measured"
RISE_MIN, RISE_MAX = 2.0, 90.0   # plausible b/a in K, else the model is not trusted
TIGHT_K = 1.0            # less reserve than this on the design day = "tight"
HP_GOOD, HP_OK = 45.0, 55.0      # flow temperatures for a heat pump (good / still fine)
HP_SPREAD = 5.0          # heat pumps run with a small flow/return spread
FLOW_MAX = 90.0
W_PER_M2_PLAUSIBLE = (15.0, 200.0)

STATUSES_DONE = ("ok", "tight", "too_small", "unsure")


def update_conditions(state: Optional[dict], factor: float, share: float, has_valve: bool) -> Optional[dict]:
    """Running mean of the radiator output factor while the room heats. Weighted by the
    output share, because the model learns its heat gain mostly from those samples."""
    if share < MIN_SHARE or factor <= 0:
        return state
    s = dict(state or {"factor": round(factor, 4), "n": 0, "valve": 0})
    s["factor"] = round(s["factor"] + (factor - s["factor"]) * COND_ALPHA * min(1.0, share), 4)
    s["n"] = int(s.get("n", 0)) + 1
    s["valve"] = int(s.get("valve", 0)) + (1 if has_valve else 0)
    return s


def _reach(rise: float, factor: float, design_flow: float, spread: float) -> float:
    """Room temperature on the design day at full output: the T where the radiator output
    equals the losses. Output falls the warmer the room gets, so g(T) is decreasing and a
    bisection between the outdoor and the return temperature always converges."""
    def g(t: float) -> float:
        return DESIGN_OUTDOOR + rise * output_factor(design_flow, design_flow - spread, t) / factor - t
    lo, hi = DESIGN_OUTDOOR, max(DESIGN_OUTDOOR + 0.1, design_flow - spread)
    if g(lo) <= 0:
        return lo
    for _ in range(50):
        mid = (lo + hi) / 2
        if g(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def needed_flow(rise: float, factor: float, comfort: float, spread: float) -> Optional[int]:
    """Lowest flow temperature (°C, rounded up) that keeps the room at `comfort` on the
    design day; None if not even FLOW_MAX does."""
    target = (comfort - DESIGN_OUTDOOR) * factor / rise
    lo, hi = comfort + spread + 0.5, FLOW_MAX
    if output_factor(hi, hi - spread, comfort) < target:
        return None
    if output_factor(lo, lo - spread, comfort) >= target:
        return int(-(-lo // 1))
    for _ in range(40):
        mid = (lo + hi) / 2
        if output_factor(mid, mid - spread, comfort) >= target:
            hi = mid
        else:
            lo = mid
    return int(-(-hi // 1))


def check_room(model_params: Optional[dict], conditions: Optional[dict], comfort: Optional[float],
               design_flow: float, spread: float, rated_kw: Optional[float] = None,
               area_m2: Optional[float] = None, model_samples_needed: int = 36) -> dict:
    """Check one room. model_params: {"a", "b", "n"} of the RC model (n = samples)."""
    comfort = 20.0 if comfort is None else float(comfort)
    n_model = int((model_params or {}).get("n", 0))
    n_cond = int((conditions or {}).get("n", 0))
    if n_model < model_samples_needed or n_cond < MIN_HEATED:
        progress = min(n_model / max(1, model_samples_needed), n_cond / MIN_HEATED)
        return {"status": "learning", "progress": int(max(0.0, min(0.99, progress)) * 100)}
    a, b = float(model_params["a"]), float(model_params["b"])
    factor = float(conditions["factor"])
    rise = b / a if a > 0 else 0.0
    if not (RISE_MIN <= rise <= RISE_MAX) or factor <= 0:
        return {"status": "unclear", "rise": round(rise, 1)}
    measured = conditions.get("valve", 0) >= VALVE_SHARE * n_cond
    reach = _reach(rise, factor, design_flow, spread)
    margin = round(reach - comfort, 1)
    if margin >= TIGHT_K:
        status = "ok"
    elif not measured:
        status = "unsure"
    else:
        status = "tight" if margin >= 0 else "too_small"
    out = {
        "status": status, "measured": measured, "comfort": round(comfort, 1),
        "rise": round(rise, 1), "reach": round(reach, 1), "margin": margin,
        "flow_needed": needed_flow(rise, factor, comfort, spread),
        "flow_hp": needed_flow(rise, factor, comfort, HP_SPREAD),
    }
    if rated_kw and rated_kw > 0:
        loss = rated_kw * 1000.0 * factor / rise
        load = loss * (comfort - DESIGN_OUTDOOR)
        out["loss_w_per_k"] = round(loss, 1)
        out["heat_load_w"] = int(round(load / 10.0) * 10)
        if area_m2 and area_m2 > 0:
            per_m2 = load / area_m2
            out["w_per_m2"] = int(round(per_m2))
            out["plausible"] = W_PER_M2_PLAUSIBLE[0] <= per_m2 <= W_PER_M2_PLAUSIBLE[1]
    return out


def _flow_or_max(v: Optional[int]) -> float:
    return FLOW_MAX + 1 if v is None else float(v)


def summarize(checks: dict, design_flow: float) -> dict:
    """House-wide result from {room_id: check_room(...)}. Only rooms with a measured valve
    opening decide the flow temperature / heat-pump verdict."""
    done = {rid: c for rid, c in checks.items() if c.get("status") in STATUSES_DONE}
    learning = [rid for rid, c in checks.items() if c.get("status") == "learning"]
    out: dict = {"checked": len(done), "learning": len(learning),
                 "too_small": sorted(rid for rid, c in done.items() if c["status"] == "too_small"),
                 "tight": sorted(rid for rid, c in done.items() if c["status"] == "tight"),
                 "unsure": sorted(rid for rid, c in done.items() if c["status"] == "unsure")}
    measured = {rid: c for rid, c in done.items() if c.get("measured")}
    if measured:
        worst = max(measured, key=lambda r: (_flow_or_max(measured[r].get("flow_hp")), r))
        need_hp = measured[worst].get("flow_hp")
        out["worst_room"] = worst
        out["flow_hp"] = need_hp
        v = _flow_or_max(need_hp)
        out["heat_pump"] = "good" if v <= HP_GOOD else ("ok" if v <= HP_OK else "upgrade")
        out["over_45"] = sorted(r for r, c in measured.items() if _flow_or_max(c.get("flow_hp")) > HP_GOOD)
        out["over_55"] = sorted(r for r, c in measured.items() if _flow_or_max(c.get("flow_hp")) > HP_OK)
        need = max(_flow_or_max(c.get("flow_needed")) for c in measured.values())
        out["flow_needed"] = None if need > FLOW_MAX else int(need)
        if need <= FLOW_MAX and design_flow - need >= 5:
            out["flow_lower_k"] = int(design_flow - need)
    loads = [c["heat_load_w"] for c in done.values() if c.get("heat_load_w") is not None]
    if loads:
        out["heat_load_w"] = int(sum(loads))
        out["heat_load_rooms"] = len(loads)
    return out


def _fmt(v, unit="", digits=1, en=False):
    if v is None:
        return "–"
    s = f"{v:.{digits}f}" if isinstance(v, float) else str(v)
    if not en:
        s = s.replace(".", ",")
    return f"{s} {unit}".strip()


def report_markdown(rows: list, summary: dict, meta: dict, en: bool = False) -> str:
    """Report for the heating engineer. rows: [{"name", "radiator_kw", "radiator_set", "area",
    "hint", "check"}], meta: {"date", "system", "design_flow", "spread", "flow_basis", "floor_rooms"}."""
    t = (lambda de, e: e) if en else (lambda de, e: de)
    status_text = {
        "ok": t("reicht", "enough"), "tight": t("knapp", "tight"), "too_small": t("zu klein", "too small"),
        "unsure": t("unsicher", "uncertain"), "learning": t("wird gelernt", "learning"),
        "unclear": t("unklar", "unclear"),
    }
    names = {r["id"]: r["name"] for r in rows if r.get("id")}
    lines = [
        t("# Heizlast- und Heizkörper-Check", "# Heat load and radiator check"),
        "",
        t(f"Erstellt von Intelligent Heating Control am {meta.get('date', '')}.",
          f"Created by Intelligent Heating Control on {meta.get('date', '')}."),
        "",
        t("## Anlage", "## System"),
        "",
        t(f"- Wärmeerzeuger: {meta.get('system', '')}", f"- Heat source: {meta.get('system', '')}"),
        t(f"- Auslegung: {_fmt(DESIGN_OUTDOOR, '°C', 0, en)} außen, Vorlauf {_fmt(meta.get('design_flow'), '°C', 0, en)}, "
          f"Spreizung {_fmt(meta.get('spread'), 'K', 0, en)}",
          f"- Design point: {_fmt(DESIGN_OUTDOOR, '°C', 0, en)} outside, flow {_fmt(meta.get('design_flow'), '°C', 0, en)}, "
          f"spread {_fmt(meta.get('spread'), 'K', 0, en)}"),
        t("- Vorlauftemperatur: " + ("gemessen (Vorlauf-Sensor)" if meta.get("flow_basis") == "sensor"
                                       else "geschätzt aus Heizungsart und Auslegung"),
          "- Flow temperature: " + ("measured (flow sensor)" if meta.get("flow_basis") == "sensor"
                                     else "estimated from heat source and design point")),
        "",
        t("## Ergebnis", "## Result"),
        "",
    ]
    hp = summary.get("heat_pump")
    if hp:
        worst = names.get(summary.get("worst_room"), summary.get("worst_room", ""))
        need = summary.get("flow_hp")
        need_txt = _fmt(need, "°C", 0, en) if need is not None else t("über 90 °C", "above 90 °C")
        lines.append({
            "good": t(f"- **Wärmepumpe: gut geeignet.** Alle gemessenen Zimmer schaffen es an kalten Tagen mit höchstens {need_txt} Vorlauf.",
                      f"- **Heat pump: well suited.** All measured rooms manage on cold days with at most {need_txt} flow."),
            "ok": t(f"- **Wärmepumpe: geeignet** mit {need_txt} Vorlauf an kalten Tagen (bestimmt von {worst}). Mit größeren Heizkörpern in den unten genannten Zimmern reichen 45 °C.",
                    f"- **Heat pump: suitable** with {need_txt} flow on cold days (set by {worst}). With larger radiators in the rooms listed below, 45 °C is enough."),
            "upgrade": t(f"- **Wärmepumpe: erst Heizkörper vergrößern.** {worst} braucht an kalten Tagen {need_txt} Vorlauf.",
                         f"- **Heat pump: enlarge radiators first.** {worst} needs {need_txt} flow on cold days."),
        }[hp])
        if summary.get("over_45"):
            lines.append(t("- Brauchen mehr als 45 °C: ", "- Need more than 45 °C: ")
                         + ", ".join(names.get(r, r) for r in summary["over_45"]))
        if summary.get("over_55"):
            lines.append(t("- Brauchen mehr als 55 °C: ", "- Need more than 55 °C: ")
                         + ", ".join(names.get(r, r) for r in summary["over_55"]))
    else:
        lines.append(t("- Für eine Aussage zur Vorlauftemperatur braucht IHC Thermostate, die ihre Ventilöffnung melden, und einige Stunden Heizbetrieb.",
                       "- For a statement on the flow temperature IHC needs thermostats that report their valve opening, and a few hours of heating."))
    if summary.get("flow_lower_k"):
        lines.append(t(f"- Die Heizkurve könnte an kalten Tagen etwa {summary['flow_lower_k']} K niedriger liegen.",
                       f"- The heating curve could be about {summary['flow_lower_k']} K lower on cold days."))
    if summary.get("heat_load_w"):
        lines.append(t(f"- Heizlast der {summary['heat_load_rooms']} Zimmer mit bekannter Heizkörperleistung: "
                       f"{_fmt(summary['heat_load_w'] / 1000.0, 'kW', 1, en)} (ohne Flur, Treppenhaus und Zimmer ohne IHC)",
                       f"- Heat load of the {summary['heat_load_rooms']} rooms with known radiator output: "
                       f"{_fmt(summary['heat_load_w'] / 1000.0, 'kW', 1, en)} (without hallway, stairs and rooms without IHC)"))
    lines += [
        "",
        t("## Zimmer", "## Rooms"),
        "",
        t("| Zimmer | Wohlfühl | Heizkörper | Erreicht bei −12 °C | Ergebnis | Nötiger Vorlauf | Heizlast | W/m² | Hinweis |",
          "| Room | Comfort | Radiator | Reaches at −12 °C | Result | Flow needed | Heat load | W/m² | Note |"),
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        c = r.get("check") or {}
        kw = r.get("radiator_kw")
        rad = (_fmt(float(kw), "kW", 2, en) if kw else "–") + ("" if r.get("radiator_set") or not kw else t(" (geschätzt)", " (estimated)"))
        st = status_text.get(c.get("status"), "–")
        if c.get("status") == "learning":
            st += f" ({c.get('progress', 0)} %)"
        notes = [r["hint"]] if r.get("hint") else []
        if c.get("plausible") is False:
            notes.append(t("Heizkörperleistung prüfen", "check the radiator output"))
        lines.append("| " + " | ".join([
            str(r.get("name", "")).replace("|", "/"),
            _fmt(c.get("comfort", r.get("comfort")), "°C", 1, en),
            rad,
            _fmt(c.get("reach"), "°C", 1, en),
            st,
            (_fmt(c.get("flow_needed"), "°C", 0, en) if c.get("flow_needed") is not None
             else (t("über 90 °C", "above 90 °C") if c.get("status") in STATUSES_DONE else "–")),
            _fmt(c.get("heat_load_w"), "W", 0, en),
            _fmt(c.get("w_per_m2"), "", 0, en),
            "; ".join(notes) or "",
        ]) + " |")
    if meta.get("floor_rooms"):
        lines += ["", t("Fußbodenheizung, nicht Teil des Checks: ", "Underfloor heating, not part of the check: ")
                  + ", ".join(str(n).replace("|", "/") for n in meta["floor_rooms"])]
    lines += [
        "",
        t("## So rechnet IHC", "## How IHC calculates"),
        "",
        t("IHC lernt pro Zimmer, wie viele Kelvin über der Außentemperatur sich das Zimmer bei voll aufgedrehtem "
          "Heizkörper einpendelt, und rechnet das mit dem Heizkörper-Leistungsfaktor nach EN 442 auf den kältesten "
          "Tag um. Die Heizkörperleistung muss dafür nicht bekannt sein; mit ihr ergibt sich zusätzlich die Heizlast. "
          "Sonnen- und innere Wärme sind nicht eingerechnet. Das ersetzt keine Heizlastberechnung nach DIN EN 12831, "
          "ist aber ein guter, gemessener Anhaltspunkt.",
          "IHC learns for every room how many kelvin above the outdoor temperature the room settles with its radiator "
          "fully on, and scales that with the EN 442 radiator output factor to the coldest day. The radiator's rated "
          "output is not needed for this; with it, the heat load follows as well. Solar and internal gains are not "
          "included. This does not replace a heat load calculation to EN 12831, but it is a good, measured indication."),
        "",
    ]
    return "\n".join(lines)
