/**
 * 02_utils.js
 * IHC Frontend – Utility / Helper Methods
 * Contains: _st, _getRoomData, _getGlobal, _fmt, _demandColor, _sparkline,
 *           _callService, _kwh, _costStr, _toast,
 *           _entityOptions, _attachEntityPickers, _cleanupEntityPickers,
 *           _renderPresenceCheckboxes,
 *           _bindEntityListAdders, _makeHaSchedRow, _bindHaSchedAdder, _collectHaScheduleRows
 * These are all non-tab helper methods that belong to IHCPanel.
 */

// NOTE: These methods are defined on IHCPanel.prototype below the class body
// to keep this file self-contained as a logical fragment.
// When build.py concatenates the files, they are inserted INSIDE the class
// via the 09_main.js class body that uses Object.assign or prototype extension.
//
// ACTUALLY: build.py simply concatenates all files.  The class declaration in
// 09_main.js OPENS the class brace, and all method files (02-08) are placed
// BETWEEN the opening brace (in 09_main.js) and the closing brace + registration
// (also in 09_main.js).  This file is a raw JS fragment – NOT a standalone module.

  // ── Data Helpers ───────────────────────────────────────────────────────────

  _st(entityId) {
    return this._hass ? this._hass.states[entityId] : null;
  }

  // "17:00" / "morgen 01:00" from an ISO time (v3.0.0, price planner)
  _clockOf(iso) {
    const t = new Date(iso);
    if (isNaN(t)) return "";
    const clock = `${String(t.getHours()).padStart(2, "0")}:${String(t.getMinutes()).padStart(2, "0")}`;
    const today = new Date();
    const days = Math.round((new Date(t.getFullYear(), t.getMonth(), t.getDate()) - new Date(today.getFullYear(), today.getMonth(), today.getDate())) / 86400000);
    return days >= 1 ? `${this._uiLang() === "de" ? "morgen" : "tomorrow"} ${clock}` : clock;
  }

  // Escapes a value for safe insertion into innerHTML (text content or quoted
  // attribute). Entity friendly_name/state come from HA state objects, which
  // can contain arbitrary characters (renamed entities, free-text states) -
  // never interpolate them into HTML without this.
  _esc(value) {
    if (value == null) return "";
    return String(value).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  // localStorage can throw (privacy mode, restricted webviews in the companion
  // app, blocked site data). A throw here used to abort the whole tab render
  // and leave the panel blank - these wrappers fail soft instead.
  _lsGet(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }

  _lsSet(key, value) {
    try { window.localStorage.setItem(key, value); } catch (e) { /* ignore */ }
  }

  // ── English UI (v2.6) ──────────────────────────────────────────────────────
  // The panel is written in German. For every other HA language the rendered DOM is
  // translated in place (text nodes + placeholder/title/aria-label) from the generated
  // dictionary (frontend/i18n/en.py): exact match → match without leading emoji/symbols →
  // patterns for texts with numbers/names → word fallback for longer sentences.
  _lang() {
    const h = this._hass;
    return String((h && ((h.locale && h.locale.language) || h.language)) || "de").toLowerCase();
  }

  _i18nActive() {
    return typeof IHC_I18N_EN !== "undefined" && !this._lang().startsWith("de");
  }

  // 2-letter UI language: "de" (no translation), one of IHC_I18N_LANGS, else "en"
  _uiLang() {
    const l = this._lang().slice(0, 2);
    if (l === "de") return "de";
    return (typeof IHC_I18N_LANGS !== "undefined" && IHC_I18N_LANGS[l]) ? l : "en";
  }

  // scope "lang" = only the further language (fr, nl, …), "en" = only English
  _trCore(norm, scope) {
    if (scope === "lang") {
      const lang = this._uiLang();
      if (lang === "en" || lang === "de") return null;
      const dict = IHC_I18N_LANGS[lang];
      if (Object.prototype.hasOwnProperty.call(dict, norm)) return dict[norm];
      for (const [re, rep] of (IHC_I18N_LANG_PATTERNS[lang] || [])) {
        if (re.test(norm)) return norm.replace(re, rep);
      }
      return null;
    }
    if (Object.prototype.hasOwnProperty.call(IHC_I18N_EN, norm)) return IHC_I18N_EN[norm];
    for (const [re, rep] of IHC_I18N_EN_PATTERNS) {
      if (re.test(norm)) {
        const days = { Mo: "Mon", Di: "Tue", Mi: "Wed", Do: "Thu", Fr: "Fri", Sa: "Sat", So: "Sun" };
        return norm.replace(re, rep).replace(/^(Mo|Di|Mi|Do|Fr|Sa|So)\b/, d => days[d]);
      }
    }
    return null;
  }

  _tr(text) {
    // German UI = no translation (also for direct calls such as confirm(this._tr(...)))
    if (!text || !this._i18nActive() || !/[A-Za-zÄÖÜäöüß]/.test(text)) return text;
    const m = text.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const lead = m[1], trail = m[3];
    const norm = m[2].replace(/\s+/g, " ");
    // strip leading emoji / symbols / punctuation ("🔥 Heizen", "· Zeitplan", "+ Punkt")
    const pm = norm.match(/^([^\p{L}„"(]+)([\s\S]+)$/u);
    const lookup = scope => {
      let o = this._trCore(norm, scope);
      if (o == null && pm) {
        const core = this._trCore(pm[2], scope);
        if (core != null) o = pm[1] + core;
      }
      return o;
    };
    // the chosen language first (with and without the leading icon), English only after that –
    // otherwise an English entry with icon ("🍄 Schimmelgefahr") beats the French one without
    let out = lookup("lang");
    if (out == null) out = lookup("en");
    if (out == null && norm.split(" ").length >= 3 && this._uiLang() === "en") {
      // word fallback only for sentences - short texts are often user room names
      out = norm;
      for (const [de, en] of IHC_I18N_EN_WORDS) {
        out = out.replace(new RegExp(`(?<![\\p{L}])${de.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\p{L}])`, "gu"), en);
      }
      if (out === norm) out = null;
    }
    return out == null ? text : lead + out + trail;
  }

  _translateTree(root) {
    if (!root || !this._i18nActive()) return;
    const skip = new Set(["STYLE", "SCRIPT", "CODE", "TEXTAREA"]);
    // user-given room/area names are never translated ("Gäste-WC" stays "Gäste-WC")
    const names = new Set([
      ...Object.values(this._getRoomData()).map(r => r.name),
      ...Object.values((this._hass && this._hass.areas) || {}).map(a => a.name),
    ].filter(Boolean).map(x => String(x).trim()));
    const isName = t => {
      const core = t.trim().replace(/^[^\p{L}]+/u, "").replace(/[:\s]+$/, "");
      return names.has(t.trim()) || names.has(core);
    };
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = tw.nextNode())) {
      if (n.parentNode && skip.has(n.parentNode.nodeName)) continue;
      if (n._ihcTr === n.nodeValue) continue;
      // v3.0.0 – answers from the backend are already in the UI language ("Frag deine Heizung")
      if (n.parentElement && n.parentElement.closest("[data-no-tr]")) { n._ihcTr = n.nodeValue; continue; }
      if (isName(n.nodeValue)) { n._ihcTr = n.nodeValue; continue; }
      const t = this._tr(n.nodeValue);
      if (t !== n.nodeValue) n.nodeValue = t;
      n._ihcTr = n.nodeValue;
    }
    root.querySelectorAll("[placeholder],[title],[aria-label]").forEach(el => {
      for (const a of ["placeholder", "title", "aria-label"]) {
        const v = el.getAttribute(a);
        if (v && el[`_ihcTr_${a}`] !== v) {
          const t = this._tr(v);
          if (t !== v) el.setAttribute(a, t);
          el[`_ihcTr_${a}`] = el.getAttribute(a);
        }
      }
    });
  }

  // ── Einfach/Experte (v2.6) ─────────────────────────────────────────────────
  _uiMode() {
    return this._lsGet("ihc_ui_mode") === "expert" ? "expert" : "simple";
  }

  _setUiMode(mode) {
    this._lsSet("ihc_ui_mode", mode);
    this.classList.toggle("ui-simple", mode === "simple");
  }

  // ── Automatic room discovery from HA areas (v2.6) ──────────────────────────
  // Groups thermostats, temperature/humidity sensors and window contacts by their
  // HA area (entity area, else device area). Every area with at least one
  // thermostat that IHC doesn't manage yet becomes a ready-to-create room.
  _discoverRooms() {
    const h = this._hass;
    if (!h || !h.areas || !h.entities) return [];
    const rooms = Object.values(this._getRoomData());
    const used = new Set();
    rooms.forEach(r => [
      ...(r.valve_entities || []), ...(r.window_sensors || []), r.temp_sensor, r.humidity_sensor,
    ].forEach(e => e && used.add(e)));
    const existingNames = new Set(rooms.map(r => (r.name || "").toLowerCase()));
    const deviceOf = eid => h.entities[eid]?.device_id || null;
    const areaOf = eid => {
      const ent = h.entities[eid];
      if (!ent) return null;
      return ent.area_id || (ent.device_id && h.devices?.[ent.device_id]?.area_id) || null;
    };
    const byArea = {};
    for (const [eid, st] of Object.entries(h.states)) {
      const ent = h.entities[eid];
      if (!ent || ent.hidden || ent.entity_category) continue;
      if (ent.platform === "intelligent_heating_control" || used.has(eid)) continue;
      const area = areaOf(eid);
      if (!area) continue;
      const domain = eid.split(".")[0];
      const dc = st.attributes?.device_class;
      const a = byArea[area] || (byArea[area] = { valves: [], temps: [], windows: [], humidity: [] });
      if (domain === "climate") a.valves.push(eid);
      else if (domain === "sensor" && dc === "temperature") a.temps.push(eid);
      else if (domain === "sensor" && dc === "humidity") a.humidity.push(eid);
      else if (domain === "binary_sensor" && (dc === "window" || dc === "opening")) a.windows.push(eid);
    }
    return Object.entries(byArea)
      .filter(([, a]) => a.valves.length > 0)
      .map(([areaId, a]) => {
        // A thermostat's own built-in temperature/humidity entity is not a room sensor -
        // IHC reads that from the TRV anyway. Prefer a separate device.
        const valveDevices = new Set(a.valves.map(deviceOf).filter(Boolean));
        const pick = list => list.find(e => !valveDevices.has(deviceOf(e))) || "";
        const name = h.areas[areaId]?.name || areaId;
        return {
          area_id: areaId, name,
          valves: a.valves.sort(),
          temp_sensor: pick(a.temps),
          humidity_sensor: pick(a.humidity),
          windows: a.windows.sort(),
          exists: existingNames.has(name.toLowerCase()),
        };
      })
      .sort((x, y) => x.name.localeCompare(y.name));
  }

  _friendly(eid) {
    const st = this._hass?.states?.[eid];
    return st?.attributes?.friendly_name || eid;
  }

  // ── Thermostat-Fähigkeiten (v2.6) ───────────────────────────────────────────
  _renderTrvCapabilities(room) {
    const caps = room.trv_capabilities || [];
    if (!caps.length) return "";
    const anyExternal = caps.some(c => c.external_sensor);
    const hasSensor = !!room.temp_sensor || (room.temp_sensors || []).length > 0;
    const yes = "✓", no = "–";
    const rows = caps.map(c => `
      <div class="trv-cap">
        <div class="trv-cap-name">${this._esc(this._friendly(c.entity))}
          ${c.manufacturer || c.model ? `<span class="trv-cap-model">${this._esc([c.manufacturer, c.model].filter(Boolean).join(" "))}</span>` : ""}</div>
        <div class="trv-cap-list">
          <span title="Ventilstellung">${c.valve_source ? ihcEsc(yes) : ihcEsc(no)} Ventilstellung</span>
          <span title="Externer Raumfühler-Eingang">${c.external_sensor ? ihcEsc(yes) : ihcEsc(no)} Raumfühler-Eingang</span>
          <span>${c.supports_off ? ihcEsc(yes) : ihcEsc(no)} Aus-Modus</span>
          <span>${c.supports_boost ? ihcEsc(yes) : ihcEsc(no)} Boost</span>
          ${c.step ? `<span>Schritt ${ihcEsc(c.step)} °C</span>` : ""}
        </div>
        ${(c.quirks || []).map(q => `<div class="form-hint">💡 ${this._esc(q)}</div>`).join("")}
      </div>`).join("");
    return `
      <div class="trv-caps">
        <div class="trv-caps-title">🔎 IHC hat erkannt</div>
        ${rows}
        ${anyExternal ? `
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:8px">
            <input type="checkbox" id="rs-external-sync" ${room.external_sensor_sync ? "checked" : ""} ${hasSensor ? "" : "disabled"}>
            🌡️ Raumfühler ins Thermostat übertragen
          </label>
          <span class="form-hint">${hasSensor
            ? "Das Thermostat regelt dann mit der echten Raumtemperatur statt mit seinem Fühler am heißen Heizkörper – genauer, keine Korrekturwerte nötig."
            : "Dafür zuerst oben einen Temperatursensor für das Zimmer eintragen."}</span>` : ""}
      </div>`;
  }

  // ── "Was nutzt dieses Zimmer?" (v2.6) ──────────────────────────────────────
  // Plain-language list of what IHC does automatically for a room and which
  // optional sensor would improve it. Same component for every sensor budget.
  _renderRoomCapabilities(room) {
    const g = this._getGlobal();
    const hasTrv = (room.valve_entities || []).length > 0;
    const isFloor = room.heating_type === "floor";
    const floorActs = isFloor ? (room.floor_actuators || []) : [];
    const hasTemp = !!room.temp_sensor || (room.temp_sensors || []).length > 0;
    const hasWindow = (room.window_sensors || []).length > 0;
    const autoWindow = g.window_auto_detect_enabled !== false;
    const hasHumidity = !!room.humidity_sensor || room.trv_humidity != null;
    const hasPresence = (room.room_presence_entities || []).length > 0 || !!room.presence_sensor;
    const hasSchedule = (room.schedules || []).length > 0 || (room.ha_schedules || []).length > 0;
    const row = (ok, icon, title, text) => `
      <div class="cap-row ${ok === true ? "cap-ok" : ok === "auto" ? "cap-auto" : "cap-tip"}">
        <span class="cap-icon">${icon}</span>
        <div><div class="cap-title">${title}</div><div class="cap-text">${text}</div></div>
      </div>`;
    return `
      <div class="card cap-card">
        <div class="card-title">🧭 Was IHC in diesem Zimmer nutzt</div>
        ${floorActs.length ? row(true, "♨️", "Fußbodenheizung (Beta)",
          `${floorActs.map(e => this._esc(this._friendly(e))).join(", ")} – IHC öffnet die Stellantriebe im Takt, so lange das Zimmer Wärme braucht.`) : ""}
        ${hasTrv || !floorActs.length ? row(hasTrv, "🔥", hasTrv ? "Thermostat verbunden" : "Kein Thermostat",
          hasTrv ? `${(room.valve_entities || []).map(e => this._esc(this._friendly(e))).join(", ")} – IHC stellt die Solltemperatur ein, das Thermostat regelt selbst.`
                 : (isFloor ? "Ohne Thermostat oder Stellantrieb kann IHC hier nichts steuern. Unter „Heizkörper oder Fußbodenheizung“ die Stellantriebe hinzufügen."
                            : "Ohne Thermostat kann IHC hier nichts steuern. Unter „Thermostate / TRVs“ hinzufügen.")) : ""}
        ${isFloor ? row(room.floor_temp_entity ? true : false, "🧱",
          room.floor_temp_entity ? "Estrich-Schutz" : "Kein Bodenfühler",
          room.floor_temp_entity
            ? `<span>Über </span><span>${this._esc(String(room.floor_max_temp))} °C</span><span> am Fühler schließt IHC die Heizung des Zimmers.</span>`
            : "💡 Ein Bodenfühler (oder der des Fußbodenheizungs-Thermostats) schützt den Estrich vor zu heißem Wasser.") : ""}
        ${row(hasTemp ? true : "auto", "🌡️", hasTemp ? "Eigener Temperatursensor" : "Temperatur vom Thermostat",
          hasTemp ? "Misst die echte Raumtemperatur – am genauesten."
                  : "💡 Tipp: Ein Raumthermometer (ab ~10 €) misst genauer als das Thermostat direkt am Heizkörper.")}
        ${row(hasWindow ? true : (autoWindow ? "auto" : false), "🪟",
          hasWindow ? "Fenstersensor" : (autoWindow ? "Fenster: automatische Erkennung" : "Keine Fenstererkennung"),
          hasWindow ? "Heizung pausiert sofort, wenn das Fenster offen ist."
                    : (autoWindow ? "IHC erkennt offene Fenster an einem plötzlichen Temperatursturz. 💡 Ein Fensterkontakt reagiert schneller."
                                  : "💡 In den Einstellungen die sensorlose Fenstererkennung einschalten oder einen Fensterkontakt hinzufügen."))}
        ${row(hasSchedule ? true : "auto", "📅", hasSchedule ? "Zeitplan aktiv" : "Kein Zeitplan",
          hasSchedule ? "Heizt nach deinem Wochenplan." : "Heizt nach Raumtemperatur-Kurve/Wohlfühltemperatur. 💡 Unter „📅 Zeitplan“ Heizzeiten festlegen und Energie sparen.")}
        ${row(hasHumidity ? true : false, "💧", hasHumidity ? "Luftfeuchte bekannt" : "Keine Luftfeuchte",
          hasHumidity ? "Schimmelschutz und Lüftungsempfehlung sind aktiv." : "💡 Ein Feuchtesensor aktiviert Schimmelschutz und Lüftungsempfehlung.")}
        ${(() => {
          const hasCovers = (room.cover_entities || []).length > 0;
          const coverAuto = hasCovers && (room.solar_passive_heat || room.solar_passive_cool);
          return row(coverAuto ? true : false, "🪟",
            coverAuto ? "Rollläden automatisch" : hasCovers ? "Rollläden verbunden, Automatik aus" : "Keine Rollläden",
            coverAuto ? "Nachts dämmen, Sonnenwärme nutzen, bei Hitze beschatten (wie Loxone)."
                      : hasCovers ? "💡 Unter „Rollläden automatisch steuern“ einschalten – spart Heizenergie."
                                  : "Optional: Rollläden zuordnen – nachts geschlossen sparen sie Wärme, tagsüber holen sie Sonnenwärme rein.");
        })()}
        ${room.external_sensor_sync ? row(true, "🌡️", "Raumfühler im Thermostat", "Das Thermostat regelt mit der echten Raumtemperatur.") : ""}
        ${room.wakeup_enabled ? row(true, "⏰", "Warm aufwachen", "Warm, wenn der Handy-Wecker klingelt.") : ""}
        ${room.heat_check?.status === "too_small" ? row(false, "🔥", "Heizkörper zu klein für kalte Tage", "💡 Bei −12 °C draußen wird es hier voraussichtlich nicht warm genug. Details und ein Bericht für den Heizungsbauer: Tab „Analyse“ → Heizkörper-Check.") : ""}
        ${room.radiator_flow_sensor && room.radiator_return_sensor ? row(true, "🌡️", "Vor- und Rücklauf gemessen", "Anlegefühler am Heizkörper: IHC misst die Spreizung und die abgegebene Wärme, statt sie aus der Ventilöffnung zu schätzen.") : ""}
        ${room.hydraulic_hint === "too_little" && room.hydraulic_basis === "measured" ? row(false, "🔧", "Bekommt zu wenig Heizwasser", "💡 Laut Vor- und Rücklauf kühlt das Wasser hier viel stärker ab als in den anderen Zimmern – Voreinstellung am Ventilunterteil höher stellen (hydraulischer Abgleich).") : ""}
        ${room.hydraulic_hint === "too_much" && room.hydraulic_basis === "measured" ? row(false, "🔧", "Bekommt mehr Heizwasser als nötig", "💡 Laut Vor- und Rücklauf läuft das Wasser hier fast ungekühlt durch – Voreinstellung am Ventilunterteil kleiner stellen, dann bleibt mehr für die anderen Zimmer.") : ""}
        ${room.hydraulic_hint === "too_little" && room.hydraulic_basis !== "measured" ? row(false, "🔧", "Bekommt zu wenig Heizwasser", "💡 Ventil oft ganz offen und trotzdem zu kalt – Voreinstellung am Ventilunterteil höher stellen (hydraulischer Abgleich).") : ""}
        ${room.hydraulic_hint === "too_much" && room.hydraulic_basis !== "measured" ? row(false, "🔧", "Bekommt mehr Heizwasser als nötig", "💡 Ventil öffnet kaum – Voreinstellung am Ventilunterteil kleiner stellen, dann bleibt mehr für die anderen Zimmer.") : ""}
        ${room.spread_info?.return_hot ? row(false, "🔥", "Rücklauf zu heiß für Brennwert", "💡 Das Wasser kommt hier über 55 °C zurück – der Kessel kann dann kaum Brennwert nutzen. Vorlauftemperatur senken oder Voreinstellung kleiner stellen.") : ""}
        ${room.spread_info?.hp_spread ? row(false, "♨️", "Spreizung zu groß für die Wärmepumpe", "💡 Wärmepumpen arbeiten am besten mit kleiner Spreizung (unter 8 K). Mehr Durchfluss (Voreinstellung höher, Pumpe) senkt die nötige Vorlauftemperatur.") : ""}
        ${room.afterheat_overshoot ? row(true, "♨️", `Restwärme: +${room.afterheat_overshoot} °C`, "Der Heizkörper heizt so viel nach – IHC schließt das Ventil entsprechend früher.") : ""}
        ${room.feel_learned_offset ? row(true, "🧠", `Gelernt: ${room.feel_learned_offset > 0 ? "+" : ""}${room.feel_learned_offset} °C um diese Zeit`, "Aus deinen „Mir ist kalt/warm“-Rückmeldungen gelernt.") : ""}
        ${row(hasPresence ? true : false, "👤", hasPresence ? "Anwesenheit im Zimmer" : "Keine Zimmer-Anwesenheit",
          hasPresence ? "Senkt ab, wenn niemand im Zimmer ist." : "Optional: Bewegungsmelder oder Personen zuordnen, um leere Zimmer abzusenken.")}
      </div>`;
  }

  // Some HA versions prepend the device name to the auto-generated object_id
  // (e.g. "sensor.intelligent_heating_control_ihc_gesamtanforderung" instead of
  // "sensor.ihc_gesamtanforderung"), depending on entity registry history.
  // Try the short id first, then fall back to any entity of the right domain
  // whose object_id ends with the expected suffix.
  _stSuffix(domain, suffix) {
    if (!this._hass) return null;
    const exact = this._hass.states[`${domain}.${suffix}`];
    if (exact) return exact;
    const id = Object.keys(this._hass.states).find(
      (eid) => eid.startsWith(`${domain}.`) && eid.endsWith(suffix)
    );
    return id ? this._hass.states[id] : null;
  }

  // v2.7.1 – plain-text explanation of the target: "20.5 + 0.5 gefühlt"
  // (base from the schedule/mode/curve plus every adjustment on top of it). "" = none.
  _targetBreakdown(room) {
    const adj = Array.isArray(room && room.target_adjustments) ? room.target_adjustments : [];
    if (!adj.length || room.target_base == null) return "";
    // labels picked here (not via the DOM translator): the text starts with a number
    const labels = this._uiLang() === "de" ? {
      solar: "Sonnenstrom", price: "Strompreis", mold: "Schimmelschutz", cold: "Kälteprognose",
      co2: "CO₂-Vorheizen", felt: "gefühlt", preset_max: "Maximum", saving: "Spar-Regler",
      feel: "Wärmeempfinden", window_restore: "Fenster-Wiederherstellung", cascade: "Fenster-Kaskade",
      tilt: "Fenster gekippt", dewpoint: "Taupunkt-Wächter", drying: "Trocknen",
      solar_forecast: "Sonnenprognose", load_shed: "Lastabwurf", setback_limit: "Absenkung begrenzt",
      price_preheat: "Vorheizen vor teurem Strom", grid_dimming: "§14a-Dimmung",
    } : {
      solar: "solar", price: "energy price", mold: "mould protection", cold: "cold forecast",
      co2: "CO₂ pre-heat", felt: "felt", preset_max: "maximum", saving: "saving dial",
      feel: "comfort feedback", window_restore: "window restore", cascade: "window cascade",
      tilt: "window tilted", dewpoint: "dew-point guard", drying: "drying",
      solar_forecast: "sun forecast", load_shed: "load shedding", setback_limit: "setback limited",
      price_preheat: "pre-heating before expensive power", grid_dimming: "§14a dimming",
    };
    const parts = adj.map(x => {
      const d = Number(x.delta) || 0;
      return `${d >= 0 ? "+" : "−"} ${Math.abs(d).toFixed(1)} ${labels[x.key] || x.key}`;
    });
    return `${Number(room.target_base).toFixed(1)} ${parts.join(" ")}`;
  }

  // v2.7.1 – plain text: why a room went to manual, e.g. "06:44 · am Thermostat gedreht · 17.0 → 18.0 °C"
  _manualCauseText(t, withRoom = false) {
    if (!t || !t.cause) return "";
    const de = this._uiLang() === "de";
    const n = t.name ? ` (${t.name})` : "";
    const txt = de ? {
      ha_user: "in Home Assistant" + n, automation: t.name ? `durch „${t.name}“` : "durch eine Automation",
      device: "am Thermostat gedreht", device_or_app: "am Thermostat oder in der Hersteller-App",
      ihc_panel: "in IHC eingestellt",
    } : {
      ha_user: "in Home Assistant" + n, automation: t.name ? `by “${t.name}”` : "by an automation",
      device: "turned on the thermostat", device_or_app: "on the thermostat or in the manufacturer app",
      ihc_panel: "set in IHC",
    };
    let time = "";
    try { const d = new Date(t.at); if (!isNaN(d)) time = d.toLocaleString(de ? "de-DE" : "en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: (this._hass && this._hass.config && this._hass.config.time_zone) || undefined }); } catch (e) { /* ignore */ }
    const temps = t.from != null && t.to != null ? ` · ${Number(t.from).toFixed(1)} → ${Number(t.to).toFixed(1)} °C` : "";
    return [withRoom ? t.room : "", time, txt[t.cause] || t.cause].filter(Boolean).join(" · ") + temps;
  }

  _getRoomData() {
    if (!this._hass) return {};
    const rooms = {};
    Object.entries(this._hass.states).forEach(([entityId, state]) => {
      if (!entityId.startsWith("climate.ihc_")) return;
      const name = (state.attributes.friendly_name || entityId).replace(/^IHC\s*/i, "");
      rooms[entityId] = {
        entity_id: entityId,
        room_id: state.attributes.room_id || "",
        name,
        current_temp: state.attributes.current_temperature ?? null,
        target_temp: state.attributes.temperature ?? null,
        hvac_action: state.attributes.hvac_action || "",
        preset: state.attributes.preset_mode || "auto",
        demand: state.attributes.demand || 0,
        window_open: state.attributes.window_open || false,
        window_auto_detected: state.attributes.window_auto_detected === true,
        // v2.6 – fields the panel used but never mapped from the climate attributes.
        // Room settings showed them empty and SAVING wiped them (covers, sleep profile,
        // extra temperature sensors); mold/CO2/ventilation alerts never appeared.
        cover_entities:          state.attributes.cover_entities || [],
        window_orientation:      state.attributes.window_orientation || "",
        lux_sensor:              state.attributes.lux_sensor || "",
        solar_passive_heat:      state.attributes.solar_passive_heat === true,
        solar_passive_cool:      state.attributes.solar_passive_cool === true,
        solar_evening_privacy_enabled:  state.attributes.solar_evening_privacy_enabled === true,
        solar_glare_protection_enabled: state.attributes.solar_glare_protection_enabled === true,
        sleep_temp_profile:      state.attributes.sleep_temp_profile || [],
        temp_sensors:            state.attributes.temp_sensors || [],
        mold:                    state.attributes.mold || null,
        co2_ppm:                 state.attributes.co2_ppm ?? null,
        ventilation:             state.attributes.ventilation || null,
        room_presence_active:    state.attributes.room_presence_active ?? null,
        thermal_bridge:          state.attributes.thermal_bridge || null,
        trv_suggested_offset:    state.attributes.trv_suggested_offset ?? null,
        manual_temp:             state.attributes.manual_temp ?? null,
        // v2.6 comfort + TRV capabilities
        ignore_heating_period:   state.attributes.ignore_heating_period === true,
        wakeup_enabled:          state.attributes.wakeup_enabled === true,
        wakeup_active:           state.attributes.wakeup_active === true,
        person_offset:           state.attributes.person_offset ?? 0,
        feel_temp_offset:        state.attributes.feel_temp_offset ?? 0,
        feel_temp_until:         state.attributes.feel_temp_until || null,
        feel_learned_offset:     state.attributes.feel_learned_offset ?? 0,
        feel_learned_profile:    state.attributes.feel_learned_profile || [],
        external_sensor_sync:    state.attributes.external_sensor_sync === true,
        trv_capabilities:        state.attributes.trv_capabilities || [],
        // Rollladen-Automatik live status (was never mapped -> badge never showed)
        solar_cover_active:     state.attributes.solar_cover_active === true,
        solar_cover_position:   state.attributes.solar_cover_position ?? null,
        solar_cover_reason:     state.attributes.solar_cover_reason || null,
        solar_cover_overridden: state.attributes.solar_cover_overridden === true,
        room_mode: state.attributes.room_mode || "auto",
        schedule_active: state.attributes.schedule_active || false,
        source: state.attributes.source || "",
        boost_remaining: state.attributes.boost_remaining || 0,
        night_setback: state.attributes.night_setback || 0,
        runtime_today_minutes: 0,
        temp_history: [],
        target_history: [],
        // Room config (from climate entity extra_state_attributes)
        temp_sensor: state.attributes.temp_sensor || "",
        valve_entities: state.attributes.valve_entities || [],
        window_sensors: state.attributes.window_sensors || [],
        comfort_temp: state.attributes.comfort_temp ?? 21,
        away_temp_room: state.attributes.away_temp_room ?? 16,
        eco_offset: state.attributes.eco_offset ?? 3,
        sleep_offset: state.attributes.sleep_offset ?? 4,
        away_offset: state.attributes.away_offset ?? 6,
        eco_max_temp: state.attributes.eco_max_temp ?? 21,
        sleep_max_temp: state.attributes.sleep_max_temp ?? 19,
        away_max_temp: state.attributes.away_max_temp ?? 18,
        ha_schedule_off_mode: state.attributes.ha_schedule_off_mode ?? "eco",
        comfort_temp_eff: state.attributes.comfort_temp_eff ?? null,
        eco_temp_eff: state.attributes.eco_temp_eff ?? null,
        sleep_temp_eff: state.attributes.sleep_temp_eff ?? null,
        away_temp_eff: state.attributes.away_temp_eff ?? null,
        room_offset: state.attributes.room_offset ?? 0,
        deadband: state.attributes.deadband ?? 0.5,
        schedules: state.attributes.schedules || [],
        ha_schedules: state.attributes.ha_schedules || [],
        next_period: state.attributes.next_period || null,
        anomaly: state.attributes.anomaly || null,
        // Energy
        radiator_kw: state.attributes.radiator_kw ?? 1.0,
        hkv_sensor: state.attributes.hkv_sensor || "",
        hkv_factor: state.attributes.hkv_factor ?? 0.083,
        energy_today_kwh: state.attributes.energy_today_kwh ?? 0,
        // Presence (per-room)
        room_presence_entities: state.attributes.room_presence_entities || [],
        // Humidity & mold
        humidity_sensor: state.attributes.humidity_sensor || "",
        mold_protection_enabled: state.attributes.mold_protection_enabled !== false,
        // Boost config
        boost_default_duration: state.attributes.boost_default_duration ?? 60,
        boost_temp: state.attributes.boost_temp ?? 0,
        // HA schedule blocks (from schedule.* entity config entries)
        ha_schedule_blocks: state.attributes.ha_schedule_blocks || {},
        // Per-room advanced settings
        absolute_min_temp: state.attributes.absolute_min_temp ?? 15,
        room_qm: state.attributes.room_qm ?? 0,
        room_preheat_minutes: state.attributes.room_preheat_minutes ?? -1,
        window_reaction_time: state.attributes.window_reaction_time ?? 30,
        window_close_delay: state.attributes.window_close_delay ?? 0,
        // TRV sensor data integration
        trv_temp_weight:      state.attributes.trv_temp_weight ?? 0,
        trv_temp_offset:      state.attributes.trv_temp_offset ?? -2,
        trv_min_send_interval: state.attributes.trv_min_send_interval ?? 0,
        trv_calibrations:     state.attributes.trv_calibrations ?? {},
        temp_calibration:     state.attributes.temp_calibration ?? 0,
        trv_raw_temp:         state.attributes.trv_raw_temp ?? null,
        trv_humidity:         state.attributes.trv_humidity ?? null,
        humidity:             state.attributes.humidity ?? null,
        felt_temperature:     state.attributes.felt_temperature ?? null,
        target_base:          state.attributes.target_base ?? null,
        target_adjustments:   state.attributes.target_adjustments || [],
        manual_trigger:       state.attributes.manual_trigger || null,
        trv_avg_valve:        state.attributes.trv_avg_valve ?? null,
        trv_any_heating:      state.attributes.trv_any_heating === true,
        trv_min_battery:      state.attributes.trv_min_battery ?? null,
        trv_low_battery:      state.attributes.trv_low_battery === true,
        trv_stuck_valves:     state.attributes.trv_stuck_valves ?? [],
        // Mold protection details
        mold_humidity_threshold: state.attributes.mold_humidity_threshold ?? 70,
        // CO2 config
        co2_sensor:            state.attributes.co2_sensor || "",
        co2_threshold_good:    state.attributes.co2_threshold_good ?? 800,
        co2_threshold_bad:     state.attributes.co2_threshold_bad ?? 1200,
        co2_ventilation_eta_minutes: state.attributes.co2_ventilation_eta_minutes ?? null,
        co2_preheat_boost:     state.attributes.co2_preheat_boost === true,
        // PIR presence sensor
        presence_sensor:            state.attributes.presence_sensor || "",
        presence_sensor_on_delay:   state.attributes.presence_sensor_on_delay ?? 300,
        presence_sensor_off_delay:  state.attributes.presence_sensor_off_delay ?? 300,
        pir_presence:               state.attributes.pir_presence ?? null,
        // Window settings
        window_open_temp:     state.attributes.window_open_temp ?? 0,
        window_restore_mode:  state.attributes.window_restore_mode || "schedule",
        window_state:         state.attributes.window_state || "closed",
        window_tilt_mode:     state.attributes.window_tilt_mode || "open",
        window_tilt_offset:   state.attributes.window_tilt_offset ?? 3,
        window_tilt_open_after_minutes: state.attributes.window_tilt_open_after_minutes ?? 0,
        dewpoint_guard_enabled: state.attributes.dewpoint_guard_enabled === true,
        window_glazing:       state.attributes.window_glazing || "double",
        dewpoint_guard_skip_sleep: state.attributes.dewpoint_guard_skip_sleep !== false,
        dewpoint_guard_ventilate_first: state.attributes.dewpoint_guard_ventilate_first !== false,
        shower_detection_enabled: state.attributes.shower_detection_enabled === true,
        dewpoint_guard:       state.attributes.dewpoint_guard || null,
        direct_valve_control: state.attributes.direct_valve_control === true,
        valve_limit:          state.attributes.valve_limit ?? null,
        schedule_suggestion:  state.attributes.schedule_suggestion || null,
        surface_rh:           state.attributes.surface_rh ?? null,
        mould_index:          state.attributes.mould_index ?? null,
        mould_level:          state.attributes.mould_level || null,
        thermal_model:        state.attributes.thermal_model || null,
        heat_check:           state.attributes.heat_check || null,
        model_warmup_minutes: state.attributes.model_warmup_minutes ?? null,
        setback_advice:       state.attributes.setback_advice || null,
        min_flow_active:      state.attributes.min_flow_active === true,
        // v3.0.0 – Fußbodenheizung (Beta)
        heating_type:         state.attributes.heating_type || "radiator",
        floor_actuators:      state.attributes.floor_actuators || [],
        floor_actuator_inverted: state.attributes.floor_actuator_inverted === true,
        floor_temp_sensor:    state.attributes.floor_temp_sensor || "",
        floor_max_temp:       state.attributes.floor_max_temp ?? 29,
        floor_cycle_minutes:  state.attributes.floor_cycle_minutes ?? 20,
        floor_on:             state.attributes.floor_on ?? null,
        floor_open:           state.attributes.floor_open ?? null,
        floor_duty:           state.attributes.floor_duty ?? null,
        floor_feedforward:    state.attributes.floor_feedforward ?? null,
        floor_temp:           state.attributes.floor_temp ?? null,
        floor_temp_entity:    state.attributes.floor_temp_entity || "",
        floor_protect_active: state.attributes.floor_protect_active === true,
        // Temperature threshold & dynamic entities
        room_temp_threshold:  state.attributes.room_temp_threshold ?? 0,
        comfort_temp_entity:  state.attributes.comfort_temp_entity || "",
        eco_temp_entity:      state.attributes.eco_temp_entity || "",
        // Comfort extend
        comfort_extend_entries: state.attributes.comfort_extend_entries ?? [],
        comfort_extend_entity:  state.attributes.comfort_extend_entity || "",
        comfort_extend_state:   state.attributes.comfort_extend_state || "on",
        comfort_extend_active:  state.attributes.comfort_extend_active === true,
        // Aggressive mode
        aggressive_mode_enabled: state.attributes.aggressive_mode_enabled === true,
        aggressive_mode_range:   state.attributes.aggressive_mode_range ?? 2,
        aggressive_mode_offset:  state.attributes.aggressive_mode_offset ?? 3,
        // Runtime status
        optimum_stop_active:     state.attributes.optimum_stop_active === true,
        afterheat_overshoot:     state.attributes.afterheat_overshoot ?? null,
        afterheat_minutes:       state.attributes.afterheat_minutes ?? null,
        afterheat_samples:       state.attributes.afterheat_samples ?? 0,
        afterheat_coasting:      state.attributes.afterheat_coasting === true,
        sensor_failed:           state.attributes.sensor_failed === true,
        hydraulic_hint:          state.attributes.hydraulic_hint || null,
        hydraulic_valve_avg:     state.attributes.hydraulic_valve_avg ?? null,
        hydraulic_hours:         state.attributes.hydraulic_hours ?? 0,
        radiator_flow_sensor:    state.attributes.radiator_flow_sensor || "",
        radiator_return_sensor:  state.attributes.radiator_return_sensor || "",
        radiator_flow_temp:      state.attributes.radiator_flow_temp ?? null,
        radiator_return_temp:    state.attributes.radiator_return_temp ?? null,
        radiator_spread:         state.attributes.radiator_spread ?? null,
        spread_info:             state.attributes.spread_info || null,
        hydraulic_basis:         state.attributes.hydraulic_basis || null,
        price_preheat:           state.attributes.price_preheat || null,
        optimum_stop_minutes:    state.attributes.optimum_stop_minutes ?? null,
        optimum_stop_predicted:  state.attributes.optimum_stop_predicted ?? null,
        ha_schedule_entity:      state.attributes.ha_schedule_entity || "",
        ha_schedule_mode:        state.attributes.ha_schedule_mode || "",
        // Temperature limits
        min_temp:                state.attributes.min_temp ?? 5,
        max_temp:                state.attributes.max_temp ?? 30,
        // Demand heatmap & learning data
        demand_heatmap:          state.attributes.demand_heatmap ?? [],
        avg_warmup_minutes:      state.attributes.avg_warmup_minutes ?? null,
        learned_preheat_minutes: state.attributes.learned_preheat_minutes ?? null,
        avg_cooling_rate:        state.attributes.avg_cooling_rate ?? null,
        warmup_curve:            state.attributes.warmup_curve ?? [],
        // Fenster-Kaskade
        window_cascade_active:   state.attributes.window_cascade_active === true,
        window_cascade_offset:   state.attributes.window_cascade_offset ?? null,
        window_cascade_source:   state.attributes.window_cascade_source ?? null,
        window_open_minutes:     state.attributes.window_open_minutes ?? null,
        // Kaskaden-Konfiguration (zum Vorbelegen der Einstellungen)
        window_cascade_rooms:    state.attributes.window_cascade_rooms ?? [],
        window_cascade_delay_minutes: state.attributes.window_cascade_delay_minutes ?? 30,
        window_cascade_offset_cfg:    state.attributes.window_cascade_offset_cfg ?? 3.0,
      };
    });
    // Enrich from demand sensors
    Object.entries(this._hass.states).forEach(([entityId, state]) => {
      if (!entityId.startsWith("sensor.ihc_") || !entityId.endsWith("_anforderung")) return;
      const baseName = entityId.replace("sensor.ihc_", "").replace("_anforderung", "");
      const climateId = `climate.ihc_${baseName}`;
      if (rooms[climateId]) {
        rooms[climateId].demand = parseFloat(state.state) || 0;
        if (state.attributes.current_temp !== undefined)
          rooms[climateId].current_temp = state.attributes.current_temp;
        if (state.attributes.room_mode !== undefined)
          rooms[climateId].room_mode = state.attributes.room_mode;
        if (state.attributes.window_open !== undefined)
          rooms[climateId].window_open = state.attributes.window_open;
        if (state.attributes.source !== undefined)
          rooms[climateId].source = state.attributes.source;
        if (state.attributes.night_setback !== undefined)
          rooms[climateId].night_setback = state.attributes.night_setback;
        if (state.attributes.temp_history !== undefined)
          rooms[climateId].temp_history = state.attributes.temp_history;
        if (state.attributes.target_history !== undefined)
          rooms[climateId].target_history = state.attributes.target_history;
        if (state.attributes.avg_warmup_minutes !== undefined)
          rooms[climateId].avg_warmup_minutes = state.attributes.avg_warmup_minutes;
        if (state.attributes.room_presence_active !== undefined)
          rooms[climateId].room_presence_active = state.attributes.room_presence_active;
        if (state.attributes.mold !== undefined)
          rooms[climateId].mold = state.attributes.mold;
        if (state.attributes.ventilation !== undefined)
          rooms[climateId].ventilation = state.attributes.ventilation;
        if (state.attributes.co2_ppm !== undefined)
          rooms[climateId].co2_ppm = state.attributes.co2_ppm;
      }
    });
    // Enrich runtime from runtime sensors
    Object.entries(this._hass.states).forEach(([entityId, state]) => {
      if (!entityId.startsWith("sensor.ihc_") || !entityId.endsWith("_laufzeit_heute")) return;
      const baseName = entityId.replace("sensor.ihc_", "").replace("_laufzeit_heute", "");
      const climateId = `climate.ihc_${baseName}`;
      if (rooms[climateId]) {
        rooms[climateId].runtime_today_minutes = parseFloat(state.state) || 0;
      }
    });
    return rooms;
  }

  _getGlobal() {
    const dem  = this._stSuffix("sensor", "ihc_gesamtanforderung");
    const sw   = this._stSuffix("switch", "ihc_heizung_aktiv");
    const sel  = this._stSuffix("select", "ihc_systemmodus");
    const ct   = this._stSuffix("sensor", "ihc_heizkurven_zieltemperatur");
    const ot   = this._stSuffix("sensor", "ihc_aussentemperatur");
    const rt   = this._stSuffix("sensor", "ihc_heizlaufzeit_heute");
    const egy  = this._stSuffix("sensor", "ihc_energie_heute");
    const a    = dem ? (dem.attributes || {}) : {};
    const ea   = egy ? (egy.attributes || {}) : {};
    return {
      total_demand:              dem ? parseFloat(dem.state) || 0 : null,
      // v2.6 – automatic fallbacks, shown in plain language in the UI
      window_auto_detect_enabled: a.window_auto_detect_enabled !== false,
      afterheat_enabled:         a.afterheat_enabled !== false,
      battery_soc:               ea.battery_soc != null ? parseFloat(ea.battery_soc) : null,
      outdoor_temp_source:       a.outdoor_temp_source || null,
      flow_temp_now:             a.flow_temp_now ?? null,
      flow_recommendation:       a.flow_recommendation || null,
      heat_check:                a.heat_check || {},
      heating_system:            a.heating_system || "gas",
      savings:                   a.savings || null,
      manual_log:                a.manual_log || [],
      load_shed_active:          a.load_shed_active === true,
      grid_dimming_active:       a.grid_dimming_active === true,
      price_plan:                a.price_plan || null,
      tariff_level:              a.tariff_level || null,
      flow_control:              a.flow_control || null,
      weather_entity_effective:  a.weather_entity_effective || null,
      presence_entities:         a.presence_entities || [],
      heating_active:            sw  ? sw.state === "on" : (a.heating_active || false),
      system_mode:               (sel && SYSTEM_MODE_LABEL_TO_KEY[sel.state]) || a.system_mode || "—",
      curve_target:              ct  ? (isNaN(parseFloat(ct.state)) ? null : parseFloat(ct.state)) : null,
      curve_correction:          ct && typeof ct.attributes?.weather_correction === "number" ? ct.attributes.weather_correction : null,
      outdoor_temp:              ot  ? (isNaN(parseFloat(ot.state)) ? null : parseFloat(ot.state)) : null,
      rooms_demanding:           a.rooms_demanding || 0,
      summer_mode:               a.summer_mode || false,
      summer_mode_entity_set:    !!a.summer_mode_entity,
      heating_period_active:     a.heating_period_active !== false,
      heating_period_auto_active: a.heating_period_auto_active !== false,
      heating_period_rolling_avg: a.heating_period_rolling_avg != null ? parseFloat(a.heating_period_rolling_avg) : null,
      heating_period_entity_set: !!a.heating_period_entity,
      forecast_coldnight_active: a.forecast_coldnight_active || false,
      forecast_coldnight_min_temp: a.forecast_coldnight_min_temp ?? null,
      forecast_coldnight_days_ahead: a.forecast_coldnight_days_ahead ?? null,
      forecast_advance_hours:    a.forecast_advance_hours ?? 3,
      night_setback_active:      a.night_setback_active || false,
      presence_away_active:      a.presence_away_active || false,
      heating_runtime_today:     rt  ? parseFloat(rt.state) || 0 : (a.heating_runtime_today || 0),
      heating_runtime_yesterday: a.heating_runtime_yesterday || 0,
      energy_today_kwh:          egy ? parseFloat(egy.state) || 0 : 0,
      energy_yesterday_kwh:      ea.energy_yesterday_kwh || 0,
      solar_boost:               ea.solar_boost || 0,
      solar_power:               ea.solar_power != null ? parseFloat(ea.solar_power) : null,
      energy_price:              ea.energy_price != null ? parseFloat(ea.energy_price) : null,
      energy_price_eco_active:   ea.energy_price_eco_active || false,
      vacation_auto_active:      a.vacation_auto_active || false,
      return_preheat_active:     a.return_preheat_active || false,
      efficiency_score:          a.efficiency_score != null ? parseFloat(a.efficiency_score) : null,
      guest_mode_active:         a.guest_mode_active || false,
      guest_remaining_minutes:   a.guest_remaining_minutes != null ? a.guest_remaining_minutes : null,
      weather_forecast:          a.weather_forecast || null,
      cold_boost:                ea.cold_boost != null ? parseFloat(ea.cold_boost) : 0,
      eta_preheat_minutes:       ea.eta_preheat_minutes != null ? parseFloat(ea.eta_preheat_minutes) : null,
      outdoor_humidity:          a.outdoor_humidity != null ? parseFloat(a.outdoor_humidity) : null,
      static_energy_price:       a.static_energy_price != null ? parseFloat(a.static_energy_price) : null,
      groups:                    a.groups || [],
      // v1.8 – Holiday calendar + Peak Shaving
      holiday_active:            a.holiday_active || false,
      someone_home:              a.someone_home !== false,
      peak_shaving_active:       a.peak_shaving_active || false,
      // v1.8 – Hourly price forecast (from IHC Energie heute sensor)
      price_forecast:            ea.price_forecast || [],
    };
  }

  _fmt(v, unit = "") {
    return v !== null && v !== undefined && !isNaN(v) ? `${v}${unit}` : "—";
  }

  _demandColor(d) {
    if (d >= 80) return "#e53935";
    if (d >= 60) return "#fb8c00";
    if (d >= 30) return "#fdd835";
    return "#43a047";
  }

  // Roadmap 1.1 – mini SVG sparkline for temperature history
  _sparkline(history, w = 80, h = 24) {
    if (!history || history.length < 2) return "";
    const vals = history.map(p => p.v);
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const range = max - min || 1;
    const pts = vals.map((v, i) => {
      const x = (i / (vals.length - 1)) * w;
      const y = h - ((v - min) / range) * (h - 4) - 2;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(" ");
    return `<svg width="${w}" height="${ihcEsc(h)}" viewBox="0 0 ${w} ${ihcEsc(h)}" style="display:block;overflow:visible">
      <polyline points="${ihcEsc(pts)}" fill="none" stroke="var(--primary-color)" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>
    </svg>`;
  }

  // ── Service Calls ──────────────────────────────────────────────────────────

  // v3.0.0: returns true on success, false after showing the error – callers toast
  // "saved" only when it really was saved.
  async _callService(service, data) {
    if (!this._hass) return false;
    try {
      await this._hass.callService(DOMAIN, service, data);
      return true;
    } catch (e) {
      console.error("IHC service error:", service, e);
      this._toast("❌ Fehler: " + (e.message || "Unbekannt"));
      return false;
    }
  }

  // ── Energy correction factor ────────────────────────────────────────────────
  // Applies the user-set calibration factor (stored in localStorage) to kWh values.
  _kwh(raw) {
    const factor = parseFloat(this._lsGet("ihc_energy_factor") || "1") || 1;
    return Math.round(raw * factor * 10) / 10;
  }

  // Returns the "costs" display string: "X kWh" or "X kWh · Y €" if static price configured.
  // price = optional override (from room radiator_kw etc), falls back to global static_energy_price.
  _costStr(rawKwh, staticPrice) {
    const kwh = this._kwh(rawKwh);
    const parts = [`~${kwh} kWh`];
    const price = staticPrice ?? (parseFloat(this._lsGet("ihc_static_price") || "") || null);
    if (price && kwh > 0) parts.push(`≈ ${(kwh * price).toFixed(2)} €`);
    return parts.join(" · ");
  }

  // ── Toast ──────────────────────────────────────────────────────────────────

  _toast(msg, ms = 3000) {
    const root = this.shadowRoot.querySelector("#toast-root");
    if (!root) return;
    if (this._toastTimeout) clearTimeout(this._toastTimeout);
    // plain text only (HACS review 2026-11-24) - callers pass raw names, never HTML
    const div = document.createElement("div");
    div.className = "toast";
    div.textContent = msg == null ? "" : String(msg);
    root.replaceChildren(div);
    this._toastTimeout = setTimeout(() => { root.innerHTML = ""; }, ms);
  }

  // ── Helper: legacy datalist options (kept for fallback) ─────────────────────
  _entityOptions(domains) {
    if (!this._hass) return "";
    return Object.keys(this._hass.states)
      .filter(id => !domains.length || domains.some(d => id.startsWith(d + ".")))
      .sort()
      .map(id => {
        const state = this._hass.states[id];
        const name  = state?.attributes?.friendly_name;
        const label = name && name !== id ? `${name} – ${id}` : id;
        return `<option value="${this._esc(id)}" label="${this._esc(label)}">`;
      })
      .join("");
  }

  // ── HA-style entity picker (attaches to inputs with data-ep-domains) ─────────
  _attachEntityPickers(root) {
    if (!this._hass) return;
    root.querySelectorAll("input[data-ep-domains]").forEach(input => {
      // Wrap input in .ep-wrap if not already done
      if (input.parentElement.classList.contains("ep-wrap")) return;
      const domains = (input.dataset.epDomains || "").split(",").map(d => d.trim()).filter(Boolean);

      const wrap = document.createElement("div");
      wrap.className = "ep-wrap";
      input.parentNode.insertBefore(wrap, input);
      wrap.appendChild(input);

      // Append dropdown to shadow root so it isn't clipped by modal overflow
      const dropdown = document.createElement("div");
      dropdown.className = "ep-dropdown";
      dropdown.style.display = "none";
      this.shadowRoot.appendChild(dropdown);

      // Tag dropdown with a unique key so it can be cleaned up when the section is re-rendered
      const _cleanup = () => { dropdown.remove(); };
      input._epCleanup = _cleanup;

      let focusedIdx = -1;

      const domainBadge = (id) => {
        const d = id.split(".")[0];
        const cls = ["sensor","climate","switch","binary_sensor","weather","number","input_boolean","person","device_tracker"].includes(d)
          ? `ep-d-${d}` : "ep-d-other";
        return `<span class="ep-badge ${ihcEsc(cls)}">${ihcEsc(d)}</span>`;
      };

      const stateLabel = (state) => {
        const s = state.state;
        if (!s || s === "unavailable" || s === "unknown") return "";
        const u = state.attributes?.unit_of_measurement || "";
        return `<span class="ep-state">${this._esc(s)}${u ? " " + this._esc(u) : ""}</span>`;
      };

      const positionDropdown = () => {
        const rect = input.getBoundingClientRect();
        const dropW = Math.max(rect.width, 420);
        const maxLeft = window.innerWidth - dropW - 8;
        dropdown.style.top   = (rect.bottom + 2) + "px";
        dropdown.style.left  = Math.min(rect.left, maxLeft) + "px";
        dropdown.style.width = dropW + "px";
      };

      const renderDropdown = () => {
        const q = input.value.toLowerCase();
        const entries = Object.entries(this._hass.states)
          .filter(([id]) => !domains.length || domains.some(d => id.startsWith(d + ".")))
          .filter(([id, s]) => {
            if (!q) return true;
            return id.toLowerCase().includes(q) || (s.attributes?.friendly_name || "").toLowerCase().includes(q);
          })
          .sort(([a], [b]) => a.localeCompare(b))
          .slice(0, 60);

        focusedIdx = -1;
        if (!entries.length) {
          dropdown.innerHTML = `<div class="ep-empty">Keine Entitäten gefunden</div>`;
        } else {
          dropdown.innerHTML = entries.map(([id, state]) => {
            const name = state.attributes?.friendly_name;
            return `<div class="ep-item" data-value="${this._esc(id)}">
              ${domainBadge(id)}
              <div class="ep-info">
                <div class="ep-name">${this._esc(name || id)}</div>
                <div class="ep-id">${this._esc(id)}</div>
              </div>
              ${stateLabel(state)}
            </div>`;
          }).join("");

          dropdown.querySelectorAll(".ep-item").forEach(item => {
            item.addEventListener("mousedown", e => {
              e.preventDefault();
              input.value = item.dataset.value;
              dropdown.style.display = "none";
              input.dispatchEvent(new Event("change", { bubbles: true }));
            });
          });
        }
        positionDropdown();
        dropdown.style.display = "";
      };

      const hideDropdown = () => { dropdown.style.display = "none"; focusedIdx = -1; };

      input.addEventListener("focus", renderDropdown);
      input.addEventListener("blur",  () => setTimeout(hideDropdown, 200));
      input.addEventListener("input", renderDropdown);

      input.addEventListener("keydown", e => {
        const items = dropdown.querySelectorAll(".ep-item");
        if (!items.length) return;
        if (e.key === "ArrowDown") {
          e.preventDefault();
          focusedIdx = Math.min(focusedIdx + 1, items.length - 1);
          items.forEach((it, i) => it.classList.toggle("ep-focused", i === focusedIdx));
          items[focusedIdx]?.scrollIntoView({ block: "nearest" });
        } else if (e.key === "ArrowUp") {
          e.preventDefault();
          focusedIdx = Math.max(focusedIdx - 1, 0);
          items.forEach((it, i) => it.classList.toggle("ep-focused", i === focusedIdx));
        } else if (e.key === "Enter" && focusedIdx >= 0) {
          e.preventDefault();
          input.value = items[focusedIdx].dataset.value;
          hideDropdown();
          input.dispatchEvent(new Event("change", { bubbles: true }));
        } else if (e.key === "Escape") {
          hideDropdown();
        }
      });
    });
  }

  _cleanupEntityPickers(container) {
    container?.querySelectorAll("input[data-ep-domains]").forEach(inp => inp._epCleanup?.());
  }

  // ── Helper: Presence checkboxes from HA states ──────────────────────────────
  _renderPresenceCheckboxes(currentEntities) {
    if (!this._hass) return "";

    const homeStates = new Set(["home", "on"]);
    const mkChip = id => {
      const state = this._hass.states[id];
      const label = state?.attributes?.friendly_name || id;
      const isHome = homeStates.has((state?.state || "").toLowerCase());
      const checked = currentEntities.includes(id) ? "checked" : "";
      const dot = isHome
        ? `<span style="width:7px;height:7px;border-radius:50%;background:#43a047;flex-shrink:0"></span>`
        : `<span style="width:7px;height:7px;border-radius:50%;background:#bdbdbd;flex-shrink:0"></span>`;
      return `<label style="display:flex;align-items:center;gap:7px;font-size:13px;cursor:pointer;
          padding:6px 10px;border:1px solid var(--divider-color);border-radius:8px;
          background:${checked ? "var(--primary-color,#03a9f4)1a" : "transparent"}">
        <input type="checkbox" class="presence-cb" value="${this._esc(id)}" ${ihcEsc(checked)} style="margin:0">
        ${dot}
        <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${this._esc(label)}</span>
        <span style="font-size:10px;color:var(--secondary-text-color);flex-shrink:0">${!state ? "fehlt" : isHome ? "zuhause" : "weg"}</span>
      </label>`;
    };

    const persons  = Object.keys(this._hass.states).filter(id => id.startsWith("person.")).sort();
    const trackers = Object.keys(this._hass.states).filter(id => id.startsWith("device_tracker.")).sort();
    const booleans = Object.keys(this._hass.states).filter(id => id.startsWith("input_boolean.")).sort();

    // v3.0.0: entries that are configured but not listed above (other domains such as
    // binary_sensor/group, or an entity that is missing right now) stay visible and
    // ticked - before, saving the presence card silently dropped them.
    const listed = new Set([...persons, ...trackers, ...booleans]);
    const others = (currentEntities || []).filter(id => id && !listed.has(id));

    if (!persons.length && !trackers.length && !booleans.length && !others.length)
      return "<em style='color:var(--secondary-text-color);font-size:12px'>Keine person.* / device_tracker.* Entitäten gefunden</em>";

    const section = (title, ids) => ids.length === 0 ? "" : `
      <div style="font-size:11px;font-weight:600;color:var(--secondary-text-color);
          text-transform:uppercase;letter-spacing:.5px;margin:10px 0 5px">${title}</div>
      <div style="display:flex;flex-direction:column;gap:4px">${ids.map(mkChip).join("")}</div>`;

    // Device-trackers get a collapse toggle if more than 5
    let trackerBlock = "";
    if (trackers.length > 0) {
      const shown  = trackers.slice(0, 5);
      const hidden = trackers.slice(5);
      trackerBlock = `
        <div style="font-size:11px;font-weight:600;color:var(--secondary-text-color);
            text-transform:uppercase;letter-spacing:.5px;margin:10px 0 5px">Geräte (device_tracker)</div>
        <div style="display:flex;flex-direction:column;gap:4px">${shown.map(mkChip).join("")}</div>
        ${hidden.length ? `
          <div id="tracker-overflow" style="display:none;flex-direction:column;gap:4px">${hidden.map(mkChip).join("")}</div>
          <button type="button" id="tracker-toggle"
            style="margin-top:6px;font-size:12px;color:var(--primary-color);background:none;border:none;cursor:pointer;padding:2px 0;text-align:left">
            ▸ ${ihcEsc(hidden.length)} weitere Geräte anzeigen
          </button>` : ""}`;
    }

    return section("Personen", persons) + trackerBlock + section("Schalter (input_boolean)", booleans)
      + section("Weitere eingetragene", others);
  }

  /** Binds "+"-buttons that add entity rows to entity-list containers. */
  _bindEntityListAdders() {
    setTimeout(() => {
      this.shadowRoot.querySelectorAll(".add-entity").forEach(btn => {
        btn.addEventListener("click", () => {
          const listId    = btn.dataset.list;
          const epDomains = btn.dataset.epDomains || "";
          const list      = this.shadowRoot.querySelector(`#${listId}`);
          if (!list) return;
          const placeholder = btn.closest(".entity-row").querySelector("input").placeholder;
          const row = document.createElement("div");
          row.className = "entity-row";
          row.innerHTML = `
            <input type="text" class="form-input" placeholder="${ihcEsc(placeholder)}"
              ${epDomains ? `data-ep-domains="${ihcEsc(epDomains)}"` : ""} autocomplete="off">
            <button class="btn btn-danger btn-icon remove-entity">✕</button>`;
          list.appendChild(row);
          row.querySelector(".remove-entity").addEventListener("click", () => row.remove());
          // Attach entity picker to the new input
          if (epDomains) this._attachEntityPickers(row);
        });
      });
      // Also bind remove-entity buttons already in DOM (pre-filled rows)
      this.shadowRoot.querySelectorAll(".remove-entity").forEach(btn => {
        if (!btn._bound) {
          btn._bound = true;
          btn.addEventListener("click", () => btn.closest(".entity-row").remove());
        }
      });
    }, 30);
  }

  // ── v1.6 Anforderungs-Heatmap helper ──────────────────────────────────────

  /**
   * Renders a 7×24 demand heatmap grid.
   * @param {Array} heatmap  7×24 float grid (weekday × hour, 0-100)
   * @param {string} title   optional heading
   * @returns {string} HTML string
   */
  _renderDemandHeatmapGrid(heatmap, title = "") {
    if (!heatmap || heatmap.length !== 7) return "";
    const WDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
    const demColor = v => {
      if (!v || v < 1) return "var(--secondary-background-color,#f5f5f5)";
      const t = Math.min(1, v / 100);
      const r = Math.round(30  + t * 200);
      const g = Math.round(100 - t * 60);
      const b = Math.round(200 - t * 180);
      return `rgb(${r},${g},${b})`;
    };
    const hourHeaders = Array.from({length: 24}, (_, h) =>
      `<div style="font-size:8px;text-align:center;color:var(--secondary-text-color);flex:1;min-width:0">${h % 3 === 0 ? ihcEsc(h) + "" : ""}</div>`
    ).join("");
    const rows = heatmap.map((day, di) => {
      const cells = day.map((v, h) =>
        `<div title="${ihcEsc(WDAYS[di])} ${ihcEsc(h)}:00 – ${Math.round(v)}%" style="flex:1;height:18px;background:${demColor(v)};border-radius:2px;margin:1px;min-width:0"></div>`
      ).join("");
      return `<div style="display:flex;align-items:center;gap:0;margin-bottom:1px">
        <div style="width:22px;font-size:9px;color:var(--secondary-text-color);flex-shrink:0">${ihcEsc(WDAYS[di])}</div>
        <div style="display:flex;flex:1;gap:0">${cells}</div>
      </div>`;
    }).join("");
    return `
      ${title ? `<div style="font-size:11px;font-weight:700;margin-bottom:6px;color:var(--secondary-text-color)">${title}</div>` : ""}
      <div style="display:flex;margin-left:22px;margin-bottom:2px">${hourHeaders}</div>
      ${rows}
      <div style="margin-top:4px;display:flex;gap:6px;align-items:center;font-size:10px;color:var(--secondary-text-color)">
        <span>0%</span>
        <div style="flex:1;height:5px;border-radius:3px;background:linear-gradient(to right,rgb(30,100,200),rgb(200,80,20),rgb(230,40,20))"></div>
        <span>100%</span>
      </div>`;
  }

  // ── HA Schedule row helpers ─────────────────────────────────────────────
  // NOTE: _makeHaSchedRow, _bindHaSchedAdder, _collectHaScheduleRows are
  // defined in 08_modals.js (authoritative versions). Do not duplicate here.

  // ── Multi-sensor room temp rows (shared by Add/Edit-Room modal + the room-detail
  // inline settings tab, so all three stay in sync automatically instead of three
  // separate copies drifting apart) ───────────────────────────────────────────

  /** One row's HTML for the temp_sensors list editor. */
  _tempSensorRowHtml(entry, isFirst, addBtnId) {
    const e = entry || {};
    return `
      <div class="entity-row ts-row">
        <input type="text" class="form-input" placeholder="sensor.ecke (zusätzlich)" style="flex:2"
          value="${ihcEsc(e.sensor || '')}" data-ts-field="sensor" data-ep-domains="sensor" autocomplete="off">
        <input type="text" class="form-input" placeholder="binary_sensor.pir (optional)" style="flex:2;max-width:180px"
          value="${ihcEsc(e.presence_entity || '')}" data-ts-field="presence_entity"
          data-ep-domains="binary_sensor,person,device_tracker,input_boolean" autocomplete="off">
        <input type="number" class="form-input" placeholder="1.0" style="max-width:65px"
          value="${ihcEsc(e.weight ?? '')}" data-ts-field="weight" step="0.1" min="0.1" max="10">
        ${isFirst
          ? `<button class="btn btn-secondary btn-icon" id="${addBtnId}">+</button>`
          : `<button class="btn btn-danger btn-icon remove-ts-row">✕</button>`}
      </div>`;
  }

  /** Full list HTML (at least one empty row) for the temp_sensors editor. */
  _renderTempSensorRows(entries, addBtnId) {
    const rows = (entries && entries.length > 0) ? entries : [null];
    return rows.map((e, i) => this._tempSensorRowHtml(e, i === 0, addBtnId)).join("");
  }

  /** Binds add/remove buttons for a temp_sensors list (shadowRoot-scoped, like _bindSleepProfileAdder). */
  _bindTempSensorsAdder(listId, addBtnId) {
    setTimeout(() => {
      const list = this.shadowRoot.querySelector(`#${listId}`);
      if (!list) return;
      list.querySelectorAll(".remove-ts-row").forEach(btn => {
        btn.addEventListener("click", () => btn.closest(".ts-row").remove());
      });
      const addBtn = this.shadowRoot.querySelector(`#${addBtnId}`);
      if (addBtn) {
        addBtn.addEventListener("click", () => {
          const row = document.createElement("div");
          row.className = "entity-row ts-row";
          row.innerHTML = this._tempSensorRowHtml(null, false, addBtnId).trim();
          list.appendChild(row);
          row.querySelector(".remove-ts-row")?.addEventListener("click", () => row.remove());
          this._attachEntityPickers(row);
        });
      }
    }, 50);
  }

  /** Collects temp_sensors rows from a container into [{sensor, presence_entity?, weight?}]. */
  _collectTempSensorRows(container, listId) {
    return [...container.querySelectorAll(`#${listId} .ts-row`)]
      .map(row => {
        const sensor = row.querySelector('[data-ts-field="sensor"]')?.value.trim() || "";
        const presence = row.querySelector('[data-ts-field="presence_entity"]')?.value.trim() || "";
        const weight = parseFloat(row.querySelector('[data-ts-field="weight"]')?.value);
        const entry = { sensor };
        if (presence) entry.presence_entity = presence;
        if (!isNaN(weight) && weight > 0) entry.weight = weight;
        return entry;
      })
      .filter(e => e.sensor);
  }
