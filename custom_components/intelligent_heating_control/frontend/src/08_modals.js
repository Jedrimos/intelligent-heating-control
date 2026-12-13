/**
 * 08_modals.js
 * IHC Frontend – Modals
 * Contains: _showAddRoomModal (Schnellstart), _showDiscoverRoomsModal, _showConfirmModal,
 *           _showModal, _closeModal, _cleanupEntityPickers,
 *           _bindEntityListAdders, _makeHaSchedRow, _bindHaSchedAdder, _collectHaScheduleRows,
 *           _maybeShowUpgradeAssistant, _showUpgradeAssistant, _showSetupWizard (v3.0.0)
 */

  // ── Zimmer hinzufügen – Schnellstart (v2.6) ────────────────────────────────
  // Deliberately minimal: name, thermostat(s), optional sensors, comfort temp.
  // Every other setting has a sensible default and lives in the room's
  // ⚙️ Einstellungen tab afterwards - the old 130-field dialog scared beginners off.
  // Optional "Bereich übernehmen" pre-fills everything from a Home Assistant area.
  _showAddRoomModal(prefill = null) {
    const found = this._discoverRooms().filter(r => !r.exists);
    const p = prefill || {};
    const entityRow = (listId, domain, value, placeholder, first) => `
      <div class="entity-row">
        <input type="text" class="form-input" placeholder="${placeholder}" value="${this._esc(value || "")}"
          data-ep-domains="${domain}" autocomplete="off">
        ${first
          ? `<button class="btn btn-secondary btn-icon add-entity" data-list="${listId}" data-ep-domains="${domain}" title="Weiteres hinzufügen">+</button>`
          : `<button class="btn btn-danger btn-icon remove-entity">✕</button>`}
      </div>`;
    const rows = (listId, domain, values, placeholder) => {
      const v = values && values.length ? values : [""];
      return v.map((val, i) => entityRow(listId, domain, val, placeholder, i === 0)).join("");
    };
    this._showModal(`
      <div class="modal-title">+ Zimmer hinzufügen</div>
      <p class="modal-lead">Nur ein Name und ein Thermostat sind nötig – alles andere ist optional und kann später im Zimmer unter ⚙️ Einstellungen ergänzt werden.</p>

      ${found.length ? `
      <div class="form-group">
        <label class="form-label">🏠 Aus Home-Assistant-Bereich übernehmen</label>
        <select class="form-select" id="m-area">
          <option value="">– manuell eingeben –</option>
          ${found.map(r => `<option value="${this._esc(r.area_id)}" ${p.area_id === r.area_id ? "selected" : ""}>${this._esc(r.name)} (${ihcEsc(r.valves.length)} Thermostat${r.valves.length > 1 ? "e" : ""}${r.temp_sensor ? ", Thermometer" : ""}${r.windows.length ? ", Fenster" : ""})</option>`).join("")}
        </select>
        <span class="form-hint">Füllt die Felder unten mit den Geräten aus diesem Bereich.</span>
      </div>` : ""}

      <div class="form-group">
        <label class="form-label">Zimmername *</label>
        <input type="text" class="form-input full" id="m-name" placeholder="z.B. Wohnzimmer" value="${this._esc(p.name || "")}">
      </div>

      <div class="modal-section">
        <div class="modal-section-title">🔥 Thermostat(e) *</div>
        <div class="entity-list" id="valve-list">${rows("valve-list", "climate", p.valves, "climate.wohnzimmer")}</div>
        <span class="form-hint">Heizkörperthermostate (TRVs) dieses Zimmers. Mehrere möglich.</span>
      </div>

      <div class="form-group">
        <label class="form-label">🌡️ Raumthermometer <span class="opt">optional</span></label>
        <input type="text" class="form-input full" id="m-sensor" value="${this._esc(p.temp_sensor || "")}"
          placeholder="sensor.wohnzimmer_temperatur" data-ep-domains="sensor" autocomplete="off">
        <span class="form-hint">Ohne Thermometer nimmt IHC die Temperatur vom Thermostat.</span>
      </div>

      <div class="modal-section">
        <div class="modal-section-title">🪟 Fensterkontakte <span class="opt">optional</span></div>
        <div class="entity-list" id="window-list">${rows("window-list", "binary_sensor", p.windows, "binary_sensor.fenster_wohnzimmer")}</div>
        <span class="form-hint">Ohne Kontakt erkennt IHC offene Fenster automatisch an einem Temperatursturz.</span>
      </div>

      <div class="form-group">
        <label class="form-label">😊 Wohlfühltemperatur</label>
        <div class="comfort-pick">
          <input type="range" id="m-comfort-range" min="16" max="26" step="0.5" value="${ihcEsc(p.comfort_temp ?? 21)}">
          <span id="m-comfort-val">${(p.comfort_temp ?? 21).toFixed(1)} °C</span>
        </div>
        <span class="form-hint">Sparen, Schlafen und Abwesend werden automatisch daraus abgeleitet (−3 / −4 / −6 °C).</span>
      </div>
      <input type="hidden" id="m-humidity-sensor" value="${this._esc(p.humidity_sensor || "")}">

      <div class="btn-row">
        <button class="btn btn-primary" id="modal-confirm">Zimmer anlegen</button>
        <button class="btn btn-secondary modal-close-btn">Abbrechen</button>
      </div>
    `, async () => {
      const modal = this.shadowRoot.querySelector("#modal-root .modal");
      if (!modal) return;
      const name = modal.querySelector("#m-name")?.value.trim() || "";
      if (!name) { this._toast("❌ Bitte einen Zimmernamen eingeben"); return; }
      const valves  = [...modal.querySelectorAll("#valve-list input")].map(i => i.value.trim()).filter(Boolean);
      if (!valves.length) { this._toast("❌ Bitte mindestens ein Thermostat auswählen"); return; }
      const windows = [...modal.querySelectorAll("#window-list input")].map(i => i.value.trim()).filter(Boolean);
      await this._callService("add_room", {
        name,
        temp_sensor:     modal.querySelector("#m-sensor")?.value.trim() || "",
        valve_entity:    valves[0],
        valve_entities:  valves,
        window_sensor:   windows[0] || "",
        window_sensors:  windows,
        humidity_sensor: modal.querySelector("#m-humidity-sensor")?.value.trim() || "",
        comfort_temp:    parseFloat(modal.querySelector("#m-comfort-range")?.value) || 21.0,
      });
      this._closeModal();
      this._toast(`✓ „${name}“ angelegt – HA lädt die Entitäten neu`);
    });
    const modal = this.shadowRoot.querySelector("#modal-root .modal");
    const range = modal.querySelector("#m-comfort-range");
    range.addEventListener("input", () => {
      modal.querySelector("#m-comfort-val").textContent = `${parseFloat(range.value).toFixed(1)} °C`;
    });
    modal.querySelector("#m-area")?.addEventListener("change", e => {
      const r = found.find(x => x.area_id === e.target.value);
      const name = modal.querySelector("#m-name")?.value || "";
      const comfort = parseFloat(range.value) || 21;
      this._closeModal();
      this._showAddRoomModal(r
        ? { area_id: r.area_id, name: r.name, valves: r.valves, temp_sensor: r.temp_sensor, windows: r.windows, humidity_sensor: r.humidity_sensor, comfort_temp: comfort }
        : { name, comfort_temp: comfort });
    });
    this._bindEntityListAdders();
  }

  // ── Zimmer automatisch finden (v2.6) ────────────────────────────────────────
  _showDiscoverRoomsModal() {
    const all = this._discoverRooms();
    const found = all.filter(r => !r.exists);
    const line = (icon, items) => items.length
      ? `<div class="disc-line">${icon} ${items.map(e => this._esc(this._friendly(e))).join(", ")}</div>` : "";
    const body = found.length ? `
      <p class="modal-lead">IHC hat in deinen Home-Assistant-Bereichen diese Thermostate gefunden. Haken setzen und anlegen – fertig. Feintuning geht später im Zimmer.</p>
      <div class="disc-list">
        ${found.map((r, i) => `
          <label class="disc-item">
            <input type="checkbox" class="disc-check" data-idx="${i}" checked>
            <div class="disc-body">
              <div class="disc-name">${this._esc(r.name)}</div>
              ${line("🔥", r.valves)}
              ${line("🌡️", r.temp_sensor ? [r.temp_sensor] : [])}
              ${line("🪟", r.windows)}
              ${line("💧", r.humidity_sensor ? [r.humidity_sensor] : [])}
              ${!r.temp_sensor ? `<div class="disc-hint">Kein eigenes Thermometer – Temperatur kommt vom Thermostat.</div>` : ""}
              ${!r.windows.length ? `<div class="disc-hint">Kein Fensterkontakt – automatische Fenstererkennung übernimmt.</div>` : ""}
            </div>
          </label>`).join("")}
      </div>
      <div class="btn-row">
        <button class="btn btn-primary" id="modal-confirm">Ausgewählte Zimmer anlegen</button>
        <button class="btn btn-secondary modal-close-btn">Abbrechen</button>
      </div>` : `
      <p class="modal-lead">${all.length
        ? "Alle gefundenen Thermostate sind bereits einem IHC-Zimmer zugeordnet. 🎉"
        : "Keine Thermostate mit Bereich gefunden. Weise deine Thermostate in Home Assistant einem Bereich zu (Einstellungen → Geräte → Gerät → Bereich) oder lege das Zimmer manuell an."}</p>
      <div class="btn-row">
        <button class="btn btn-primary" id="disc-manual">+ Zimmer manuell anlegen</button>
        <button class="btn btn-secondary modal-close-btn">Schließen</button>
      </div>`;
    this._showModal(`<div class="modal-title">🔍 Zimmer automatisch finden</div>${body}`, async () => {
      const modal = this.shadowRoot.querySelector("#modal-root .modal");
      const picked = [...modal.querySelectorAll(".disc-check:checked")].map(cb => found[parseInt(cb.dataset.idx, 10)]);
      if (!picked.length) { this._toast("Nichts ausgewählt"); return; }
      await this._callService("add_rooms", {
        rooms: picked.map(r => ({
          name: r.name,
          valve_entity: r.valves[0],
          valve_entities: r.valves,
          temp_sensor: r.temp_sensor,
          window_sensor: r.windows[0] || "",
          window_sensors: r.windows,
          humidity_sensor: r.humidity_sensor,
        })),
      });
      this._closeModal();
      this._toast(`✓ ${picked.length} Zimmer angelegt – HA lädt die Entitäten neu`);
    });
    this.shadowRoot.querySelector("#disc-manual")?.addEventListener("click", () => {
      this._closeModal();
      this._showAddRoomModal();
    });
  }

  _showConfirmModal(title, body, onConfirm) {
    this._showModal(`
      <div class="modal-title">${title}</div>
      <p style="color:var(--secondary-text-color);font-size:14px;margin-bottom:16px">${body}</p>
      <div class="btn-row">
        <button class="btn btn-danger" id="modal-confirm">Löschen</button>
        <button class="btn btn-secondary modal-close-btn">Abbrechen</button>
      </div>
    `, onConfirm);
  }

  _showModal(html, onConfirm) {
    const root = this.shadowRoot.querySelector("#modal-root");
    root.innerHTML = `
      <div class="modal-backdrop">
        <div class="modal">
          <button class="modal-close">✕</button>
          ${html}
        </div>
      </div>`;

    this._modalOpen = true;

    const backdrop = root.querySelector(".modal-backdrop");
    backdrop.addEventListener("click", e => { if (e.target === backdrop) this._closeModal(); });
    root.querySelector(".modal-close").addEventListener("click", () => this._closeModal());
    root.querySelectorAll(".modal-close-btn").forEach(b =>
      b.addEventListener("click", () => this._closeModal())
    );
    const confirmBtn = root.querySelector("#modal-confirm");
    if (confirmBtn && onConfirm) confirmBtn.addEventListener("click", onConfirm);

    // Attach HA-style entity pickers to all entity inputs in the modal
    this._attachEntityPickers(root.querySelector(".modal"));
  }

  _closeModal() {
    // Clean up entity picker dropdowns from closed modal inputs
    const root = this.shadowRoot.querySelector("#modal-root");
    if (root) {
      root.querySelectorAll("input[data-ep-domains]").forEach(inp => inp._epCleanup?.());
      root.innerHTML = "";
    }
    this._modalOpen = false;
  }

  // ── Frag deine Heizung (v3.0.0) ─────────────────────────────────────────
  // Questions in everyday language → service "ask" (ask.py answers from IHC's own data).
  // A modal on purpose: the dashboard re-renders every 5 s, an open modal pauses that,
  // so a half-typed question and the conversation survive. The log lives in this._askLog
  // for the page session. Buttons anywhere: data-ask-open, or data-ask-topic (+ data-ask-room,
  // data-ask-room-name, data-ask-label) – wired by _bindAskButtons().
  _bindAskButtons(root) {
    if (!root) return;
    root.querySelectorAll("[data-ask-open], [data-ask-topic]").forEach(el => {
      el.addEventListener("click", e => {
        e.preventDefault();
        e.stopPropagation();
        if (!el.dataset.askTopic) { this._showAskModal(null); return; }
        let label = el.dataset.askLabel ? this._tr(el.dataset.askLabel)
          : (el.textContent || "").replace(/^[^\p{L}\d]+/u, "").trim();
        const name = el.dataset.askRoomName;
        if (name && !label.includes(name)) label = `${name} – ${label}`;
        this._showAskModal({ topic: el.dataset.askTopic, room: el.dataset.askRoom || null, label });
      });
    });
  }

  _showAskModal(first) {
    if (!Array.isArray(this._askLog)) this._askLog = [];
    const chips = [
      ["status", "📋 Was macht die Heizung gerade?"],
      ["problems", "✅ Ist alles in Ordnung?"],
      ["consumption", "⚡ Wie viel habe ich heute verbraucht?"],
      ["savings", "💶 Was hat IHC gespart?"],
      ["help", "❓ Was kann ich fragen?"],
    ];
    this._showModal(`
      <div class="modal-title">💬 Frag deine Heizung</div>
      <div class="ask-intro">Frag in Alltagssprache – nach einem Zimmer, dem Verbrauch oder ob alles in Ordnung ist.</div>
      <div class="ask-log" id="ask-log" data-no-tr></div>
      <form class="ask-form" id="ask-form">
        <input class="form-input" id="ask-q" type="text" autocomplete="off" enterkeyhint="send"
               placeholder="z. B. Warum ist es im Bad kalt?">
        <button class="btn btn-primary" type="submit">Fragen</button>
      </form>
      <div class="ask-chips">${chips.map(([t, l]) =>
        `<button class="set-chip" type="button" data-ask-chip="${ihcEsc(t)}">${ihcEsc(l)}</button>`).join("")}</div>
      <div class="ask-note">IHC antwortet aus seinen eigenen Daten – ohne Internet und ohne KI.</div>`);
    const root = this.shadowRoot.querySelector("#modal-root");
    const log = root.querySelector("#ask-log");
    const input = root.querySelector("#ask-q");
    const draw = () => {
      if (!log.isConnected) return;
      log.innerHTML = this._askLog.map(e => `
        <div class="ask-q">${ihcEsc(e.q)}</div>
        <div class="ask-a">${e.error ? `<span class="ask-err">${ihcEsc(e.error)}</span>`
          : Array.isArray(e.lines) ? e.lines.map(l => `<p>${ihcEsc(l)}</p>`).join("") : "…"}</div>`).join("");
      log.scrollTop = log.scrollHeight;
    };
    const ask = async (payload, label) => {
      const entry = { q: label || "…" };
      this._askLog.push(entry);
      if (this._askLog.length > 20) this._askLog.shift();
      draw();
      try {
        const res = await this._hass.callWS({
          type: "call_service", domain: DOMAIN, service: "ask",
          service_data: { ...payload, language: this._uiLang() }, return_response: true,
        });
        const resp = (res && res.response) || {};
        entry.lines = Array.isArray(resp.lines) && resp.lines.length ? resp.lines.map(String)
          : [String(resp.answer || "—")];
      } catch (e) {
        entry.error = `${this._tr("Keine Antwort")}: ${e && e.message ? e.message : e}`;
      }
      draw();
    };
    root.querySelector("#ask-form").addEventListener("submit", e => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q) return;
      input.value = "";
      ask({ question: q }, q);
    });
    root.querySelectorAll("[data-ask-chip]").forEach(b => b.addEventListener("click", () =>
      ask({ topic: b.dataset.askChip }, (b.textContent || "").replace(/^[^\p{L}\d]+/u, "").trim())));
    draw();
    if (first && first.topic) ask({ topic: first.topic, ...(first.room ? { id: first.room } : {}) }, first.label);
    else setTimeout(() => { if (input.isConnected) input.focus(); }, 60);
  }

  // ── Anlage einrichten (v3.0.0) ──────────────────────────────────────────
  // A guided walk through the settings that describe the heating system: heat generator,
  // radiators or floor heating per room, design flow temperature, boiler relay and flow
  // temperature control. Only existing settings – one update_global_settings call plus
  // update_room for rooms whose heating type or first floor actuator changed.
  _showSetupWizard() {
    const dem = this._stSuffix("sensor", "ihc_gesamtanforderung") || { attributes: {} };
    const a = dem.attributes || {};
    const rooms = Object.values(this._getRoomData())
      .sort((x, y) => String(x.name).localeCompare(String(y.name)));
    const defaults = a.design_flow_defaults || {};
    const gateways = Array.isArray(a.flow_control_gateways) ? a.flow_control_gateways : [];
    const SYSTEMS = [["gas", "🔥", "Gas"], ["oil", "🛢️", "Öl"], ["pellets", "🪵", "Pellets"],
                     ["heatpump", "♨️", "Wärmepumpe"], ["district", "🏙️", "Fernwärme"],
                     ["electric", "⚡", "Strom direkt"]];
    const FLOWS = [["35", "Fußbodenheizung"], ["45", "Große Heizkörper oder Wärmepumpe"],
                   ["55", "Neuere Heizkörper"], ["70", "Ältere Heizkörper, Altbau"]];
    const STEPS = ["🔥 Womit wird geheizt?", "♨️ Heizkörper oder Fußbodenheizung?",
                   "🌡️ Wie warm muss das Heizungswasser werden?", "🔌 Was darf IHC ansteuern?",
                   "✅ Zusammenfassung"];
    const design0 = Number(a.design_flow_temp) || 0;
    const w = {
      step: 0,
      system: a.heating_system || "gas",
      flow: design0 === 0 ? "0" : (FLOWS.some(([v]) => Number(v) === design0) ? String(design0) : "custom"),
      custom: design0 || "",
      flowSensor: a.flow_temp_sensor || "",
      rooms: Object.fromEntries(rooms.map(r => [r.room_id,
        { floor: r.heating_type === "floor", act: (r.floor_actuators || [])[0] || "" }])),
      boilerOn: !!a.boiler_switch_entity,
      boiler: a.boiler_switch_entity || "",
      fc: a.flow_control_enabled ? (a.flow_control_target === "opentherm_gw" ? "opentherm_gw" : "entity") : "off",
      fcEntity: a.flow_control_entity || "",
      fcMode: a.flow_control_mode === "offset" ? "offset" : "setpoint",
      fcGateway: a.flow_control_gateway || "",
    };
    const exists = eid => !eid || !!this._hass?.states?.[eid];
    const sysLabel = v => (SYSTEMS.find(x => x[0] === v) || SYSTEMS[0])[2];
    const autoFlow = () => defaults[w.system] != null ? Number(defaults[w.system]) : null;
    const designValue = () => w.flow === "0" ? 0 : (w.flow === "custom" ? parseFloat(w.custom) : Number(w.flow));
    const floorRooms = () => rooms.filter(r => w.rooms[r.room_id]?.floor);
    const recommended = () => {
      if (rooms.length && floorRooms().length === rooms.length) return "35";
      return w.system === "heatpump" ? "45" : null;
    };
    const sw = (attr, value, active, label) =>
      `<button type="button" class="upg-when ${active ? "active" : ""}" data-${attr}="${ihcEsc(value)}">${ihcEsc(label)}</button>`;

    const stepHtml = () => {
      if (w.step === 0) {
        return `<p class="wiz-lead">Damit rechnet IHC Verbrauch und Kosten und weiß, wie warm das Heizungswasser höchstens wird.</p>
          <div class="wiz-choices">${SYSTEMS.map(([v, ic, l]) => `
            <button type="button" class="wiz-choice ${w.system === v ? "active" : ""}" data-sys="${ihcEsc(v)}">
              <span class="wiz-ic">${ihcEsc(ic)}</span><span>${ihcEsc(l)}</span></button>`).join("")}</div>`;
      }
      if (w.step === 1) {
        if (!rooms.length) {
          return `<div class="upg-box">Noch keine Zimmer angelegt – das geht später im Zimmer unter ⚙️ Einstellungen.</div>`;
        }
        return `<p class="wiz-lead">Für jedes Zimmer: Heizkörper oder Fußbodenheizung? Eine Fußbodenheizung regelt IHC langsamer und senkt sie nachts höchstens 2 K ab.</p>
          ${rooms.map(r => {
            const st = w.rooms[r.room_id];
            const more = Math.max(0, (r.floor_actuators || []).length - 1);
            return `<div class="wiz-room" data-rid="${ihcEsc(r.room_id)}">
              <div class="wiz-room-head"><span class="wiz-room-name" data-no-tr>${ihcEsc(r.name)}</span>
                <div class="upg-switch">${sw("type", "radiator", !st.floor, "Heizkörper")}${sw("type", "floor", st.floor, "Fußbodenheizung")}</div></div>
              <div class="wiz-act" ${st.floor ? "" : "hidden"}>
                <input type="text" class="form-input wiz-act-in" value="${ihcEsc(st.act)}" placeholder="switch.fbh_bad"
                  data-ep-domains="switch,valve,input_boolean" autocomplete="off" aria-label="Stellantrieb">
                <span class="form-hint">Stellantrieb (optional) – leer lassen, wenn ein Thermostat die Fußbodenheizung regelt.</span>
                ${more ? `<span class="form-hint"><span>Weitere Stellantriebe im Zimmer:</span> <span>${ihcEsc(more)}</span></span>` : ""}
              </div></div>`;
          }).join("")}`;
      }
      if (w.step === 2) {
        const rec = recommended();
        const auto = autoFlow();
        const opt = (v, label, val) => `
          <button type="button" class="wiz-choice ${w.flow === v ? "active" : ""}" data-flow="${ihcEsc(v)}">
            <span>${ihcEsc(label)}</span>${rec === v ? ` <span class="wiz-rec">Empfohlen</span>` : ""}
            ${val != null ? `<span class="wiz-val">${ihcEsc(val)} °C</span>` : ""}</button>`;
        return `<p class="wiz-lead">Die Vorlauftemperatur an einem sehr kalten Tag (−12 °C). IHC braucht sie für Verbrauch, Heizkörper-Check und Vorlauf-Regelung. Sie steht oft in der Heizkurve des Wärmeerzeugers.</p>
          <div class="wiz-choices col">
            ${opt("0", "Weiß ich nicht – automatisch", auto)}
            ${FLOWS.map(([v, l]) => opt(v, l, v)).join("")}
            ${opt("custom", "Eigener Wert", null)}
          </div>
          <div class="settings-item wiz-box" ${w.flow === "custom" ? "" : "hidden"} style="margin-top:8px">
            <label>Vorlauf bei −12 °C (°C)</label>
            <input type="number" class="form-input" id="wiz-design" min="25" max="90" step="1" value="${ihcEsc(w.custom)}">
          </div>
          <div class="settings-item" style="margin-top:12px">
            <label>Vorlauf-Sensor (optional)</label>
            <input type="text" class="form-input" id="wiz-flow-sensor" value="${ihcEsc(w.flowSensor)}" placeholder="sensor.vorlauf" data-ep-domains="sensor" autocomplete="off">
          </div>`;
      }
      if (w.step === 3) {
        const gwHint = gateways.length
          ? `<span class="form-hint"><span>Gefunden:</span> ${gateways.map(gw => `<code>${ihcEsc(gw.id)}</code> (${ihcEsc(gw.name)})`).join(", ")}</span>`
          : `<span class="form-hint">Kein OpenTherm Gateway in Home Assistant gefunden.</span>`;
        return `<div class="wiz-q">Braucht dein Kessel oder deine Heizungspumpe ein Ein/Aus-Signal von IHC?</div>
          <div class="upg-switch">${sw("boiler", "0", !w.boilerOn, "Nein")}${sw("boiler", "1", w.boilerOn, "Ja")}</div>
          <span class="form-hint">Die meisten brauchen das nicht – die Thermostate regeln jedes Zimmer selbst.</span>
          <div class="settings-item wiz-box" id="wiz-boiler-box" ${w.boilerOn ? "" : "hidden"} style="margin-top:8px">
            <label>Kessel-/Pumpen-Schalter</label>
            <input type="text" class="form-input" id="wiz-boiler" value="${ihcEsc(w.boiler)}" placeholder="switch.heizungspumpe" data-ep-domains="switch" autocomplete="off">
            <span class="form-hint">IHC schaltet ihn ein, sobald ein Zimmer Wärme will – mit Mindestlaufzeit gegen Kurztakten.</span>
          </div>
          <div class="wiz-q">Soll IHC die Vorlauftemperatur nach Bedarf einstellen? (Beta)</div>
          <div class="upg-switch">${sw("fc", "off", w.fc === "off", "Nein")}${sw("fc", "entity", w.fc === "entity", "Entität oder Skript")}${sw("fc", "opentherm_gw", w.fc === "opentherm_gw", "OpenTherm Gateway (direkt)")}</div>
          ${w.fc === "off" && gateways.length ? `<span class="form-hint">💡 OpenTherm Gateway gefunden – IHC kann den Vorlauf direkt einstellen.</span>` : ""}
          <div class="wiz-box" ${w.fc === "entity" ? "" : "hidden"}>
            <div class="settings-item" style="margin-top:8px">
              <label>Ziel-Entität</label>
              <input type="text" class="form-input" id="wiz-fc-entity" value="${ihcEsc(w.fcEntity)}" placeholder="number.boiler_vorlauf_soll" data-ep-domains="number,input_number,script" autocomplete="off">
            </div>
            <div class="settings-item" style="margin-top:8px">
              <label>Art des Werts</label>
              <select class="form-select" id="wiz-fc-mode">
                <option value="setpoint" ${w.fcMode === "setpoint" ? "selected" : ""}>Vorlauf-Sollwert (°C)</option>
                <option value="offset" ${w.fcMode === "offset" ? "selected" : ""}>Verschiebung der Heizkurve (K)</option>
              </select>
            </div>
          </div>
          <div class="settings-item wiz-box" ${w.fc === "opentherm_gw" ? "" : "hidden"} style="margin-top:8px">
            <label>Gateway-ID</label>
            <input type="text" class="form-input" id="wiz-fc-gateway" value="${ihcEsc(w.fcGateway)}" placeholder="${ihcEsc(gateways[0]?.id || "")}" autocomplete="off">
            ${gwHint}
          </div>`;
      }
      const auto = autoFlow();
      const design = designValue();
      const floors = floorRooms();
      const row = (label, value) => `<tr><td>${ihcEsc(label)}</td><td>${value}</td></tr>`;
      return `<p class="wiz-lead">So richtet IHC deine Anlage ein. Alles lässt sich später in den Einstellungen ändern.</p>
        <table class="wiz-sum">
          ${row("Wärmeerzeuger", `<span>${ihcEsc(sysLabel(w.system))}</span>`)}
          ${row("Fußbodenheizung", floors.length ? `<span data-no-tr>${ihcEsc(floors.map(r => r.name).join(", "))}</span>` : `<span>keine</span>`)}
          ${row("Vorlauf bei −12 °C", design === 0
            ? `<span>automatisch</span>${auto != null ? ` <span>(${ihcEsc(auto)} °C)</span>` : ""}`
            : `<span>${ihcEsc(design)} °C</span>`)}
          ${row("Kessel-/Pumpen-Relais", w.boilerOn ? `<code>${ihcEsc(w.boiler)}</code>` : `<span>aus</span>`)}
          ${row("Vorlauf nach Bedarf", w.fc === "off" ? `<span>aus</span>`
            : w.fc === "opentherm_gw" ? `<span>OpenTherm Gateway</span>${w.fcGateway ? ` <code>${ihcEsc(w.fcGateway)}</code>` : ""}`
            : `<code>${ihcEsc(w.fcEntity)}</code>`)}
        </table>`;
    };

    // Reads the inputs of the current step into w; returns an error text or "".
    const collect = root => {
      const val = sel => (root.querySelector(sel)?.value || "").trim();
      if (w.step === 1) {
        for (const el of root.querySelectorAll(".wiz-room")) {
          const st = w.rooms[el.dataset.rid];
          if (st) st.act = (el.querySelector(".wiz-act-in")?.value || "").trim();
        }
        const bad = Object.values(w.rooms).find(st => st.floor && !exists(st.act));
        if (bad) return ["Diese Entität gibt es in Home Assistant nicht:", bad.act];
      } else if (w.step === 2) {
        w.custom = val("#wiz-design");
        w.flowSensor = val("#wiz-flow-sensor");
        const d = parseFloat(w.custom);
        if (w.flow === "custom" && (isNaN(d) || d < 25 || d > 90)) return ["Bitte einen Wert zwischen 25 und 90 °C eingeben.", ""];
        if (!exists(w.flowSensor)) return ["Diese Entität gibt es in Home Assistant nicht:", w.flowSensor];
      } else if (w.step === 3) {
        w.boiler = val("#wiz-boiler");
        w.fcEntity = val("#wiz-fc-entity");
        w.fcMode = val("#wiz-fc-mode") || w.fcMode;
        w.fcGateway = val("#wiz-fc-gateway");
        if (w.boilerOn && !w.boiler) return ["Bitte den Schalter für Kessel oder Pumpe auswählen.", ""];
        if (w.boilerOn && !exists(w.boiler)) return ["Diese Entität gibt es in Home Assistant nicht:", w.boiler];
        if (w.fc === "entity" && !w.fcEntity) return ["Bitte die Vorlauf-Entität auswählen.", ""];
        if (w.fc === "entity" && !exists(w.fcEntity)) return ["Diese Entität gibt es in Home Assistant nicht:", w.fcEntity];
      }
      return null;
    };

    const save = async btn => {
      btn.disabled = true;
      let ok = await this._callService("update_global_settings", {
        heating_system: w.system,
        design_flow_temp: designValue(),
        flow_temp_sensor: w.flowSensor,
        boiler_switch_entity: w.boilerOn ? w.boiler : "",
        flow_control_enabled: w.fc !== "off",
        ...(w.fc === "off" ? {} : {
          flow_control_target: w.fc,
          flow_control_entity: w.fcEntity,
          flow_control_mode: w.fcMode,
          flow_control_gateway: w.fcGateway,
        }),
      });
      for (const r of rooms) {
        const st = w.rooms[r.room_id];
        const wasFloor = r.heating_type === "floor";
        const acts = r.floor_actuators || [];
        if (st.floor === wasFloor && (!st.floor || st.act === (acts[0] || ""))) continue;
        const data = { id: r.room_id, heating_type: st.floor ? "floor" : "radiator" };
        if (st.floor) data.floor_actuators = [st.act, ...acts.slice(1)].filter(Boolean);
        ok = (await this._callService("update_room", data)) && ok;
      }
      btn.disabled = false;
      if (!ok) return;
      this._closeModal();
      this._toast("✓ Anlage gespeichert");
      if (this._activeTab === "settings" && !this._settingsHaveUnsaved?.()) this._renderTabContent();
    };

    this._showModal(`
      <div class="modal-title">🧰 Anlage einrichten</div>
      <div class="wiz-dots" id="wiz-dots"></div>
      <div class="wiz-title" id="wiz-title"></div>
      <div id="wiz-body"></div>
      <div class="wiz-err" id="wiz-err"></div>
      <div class="btn-row">
        <button class="btn btn-secondary" id="wiz-back"><span>Zurück</span></button>
        <button class="btn btn-primary" id="wiz-next"></button>
      </div>`);
    const root = this.shadowRoot.querySelector("#modal-root");
    const body = root.querySelector("#wiz-body");
    const err = root.querySelector("#wiz-err");
    const draw = () => {
      body.querySelectorAll("input[data-ep-domains]").forEach(inp => inp._epCleanup?.());
      root.querySelector("#wiz-dots").innerHTML = STEPS.map((_, i) =>
        `<span class="wiz-dot ${i < w.step ? "done" : i === w.step ? "active" : ""}"></span>`).join("");
      root.querySelector("#wiz-title").textContent = this._tr(STEPS[w.step]);
      body.innerHTML = stepHtml();
      err.textContent = "";
      // .btn sets display, so the hidden attribute alone would not hide it
      root.querySelector("#wiz-back").style.display = w.step === 0 ? "none" : "";
      root.querySelector("#wiz-next").innerHTML = w.step === STEPS.length - 1
        ? `<span>💾 Speichern</span>` : `<span>Weiter</span>`;
      this._attachEntityPickers(body);
      body.querySelectorAll("[data-sys]").forEach(b => b.addEventListener("click", () => {
        w.system = b.dataset.sys; draw();
      }));
      body.querySelectorAll(".wiz-room [data-type]").forEach(b => b.addEventListener("click", () => {
        collect(body);
        const st = w.rooms[b.closest(".wiz-room").dataset.rid];
        if (st) st.floor = b.dataset.type === "floor";
        draw();
      }));
      body.querySelectorAll("[data-flow]").forEach(b => b.addEventListener("click", () => {
        collect(body);
        w.flow = b.dataset.flow; draw();
      }));
      body.querySelectorAll("[data-boiler]").forEach(b => b.addEventListener("click", () => {
        collect(body);
        w.boilerOn = b.dataset.boiler === "1"; draw();
      }));
      body.querySelectorAll("[data-fc]").forEach(b => b.addEventListener("click", () => {
        collect(body);
        w.fc = b.dataset.fc; draw();
      }));
    };
    root.querySelector("#wiz-back").addEventListener("click", () => {
      collect(body);
      w.step = Math.max(0, w.step - 1); draw();
    });
    root.querySelector("#wiz-next").addEventListener("click", e => {
      const problem = collect(body);
      if (problem) {
        err.innerHTML = `<span>${ihcEsc(problem[0])}</span>${problem[1] ? ` <code>${ihcEsc(problem[1])}</code>` : ""}`;
        return;
      }
      if (w.step === STEPS.length - 1) { save(e.currentTarget); return; }
      w.step += 1; draw();
    });
    draw();
  }

  // ── Update-Assistent (v3.0.0) ───────────────────────────────────────────
  // After an update from 2.x: per room what it heated to before and what it heats to now
  // (the curve no longer replaces the Wohlfühltemperatur). Opens once by itself for an
  // admin; afterwards from Einstellungen → Sicherung. The numbers come from the backend
  // (service upgrade_report), the "ab jetzt" column is recomputed here while typing.

  async _maybeShowUpgradeAssistant() {
    if (this._upgradeAsked || this._modalOpen || !this._hass) return;
    const dem = this._stSuffix("sensor", "ihc_gesamtanforderung");
    if (!dem) return;                       // not loaded yet - the refresh tick tries again
    this._upgradeAsked = true;              // once per page load ("Später" = next visit)
    if (dem.attributes?.upgrade_notice_pending !== true) return;
    if (this._hass.user && this._hass.user.is_admin === false) return;   // can't save anyway
    await this._showUpgradeAssistant();
  }

  async _showUpgradeAssistant(keep = {}) {
    let rep;
    try {
      const res = await this._hass.callWS({
        type: "call_service", domain: DOMAIN, service: "upgrade_report",
        service_data: {}, return_response: true,
      });
      rep = res?.response;
    } catch (e) {
      this._toast("❌ Update-Bericht nicht verfügbar: " + (e.message || e));
      return;
    }
    if (!rep || !rep.available) {
      this._toast("ℹ️ Kein Update-Bericht – diese Installation wurde mit Version 3 eingerichtet.");
      return;
    }
    const num = v => (v === null || v === undefined || v === "" || !Number.isFinite(Number(v))) ? null : Number(v);
    const f1 = v => num(v) === null ? "–" : `${Number(v).toFixed(1)} °C`;
    const half = v => Math.round(v * 2) / 2;
    const rooms = Array.isArray(rep.rooms) ? rep.rooms : [];
    const outdoor = num(rep.outdoor);
    const cold = num(rep.cold_outdoor) ?? -10;
    const corr = { now: num(rep.correction_now) ?? 0, cold: num(rep.correction_cold) ?? 0 };
    let when = keep.when || "now";
    const MODE = { eco: "Eco", sleep: "Schlafen", away: "Abwesend" };

    const rowsHtml = rooms.map(x => {
      const id = ihcEsc(x.room_id);
      const val = keep.values && keep.values[x.room_id] !== undefined ? keep.values[x.room_id] : x.comfort_temp;
      const comfortCell = x.comfort_entity
        ? `<span class="upg-entity">🔗 ${ihcEsc(x.comfort_entity)}</span>`
        : `<input type="number" class="form-input upg-comfort" data-id="${id}" value="${ihcEsc(val)}"
             step="0.5" min="15" max="30" inputmode="decimal">`;
      return `<tr data-id="${id}">
        <td class="upg-name">${ihcEsc(x.name)}</td>
        <td>${comfortCell}</td>
        <td class="upg-old"></td>
        <td class="upg-new"></td>
      </tr>`;
    }).join("");

    const between = rooms.filter(x => x.between);
    const betweenHtml = between.length ? `
      <div class="upg-box">
        <strong>📅 Wochenplan spart jetzt:</strong> Zwischen den Zeiträumen gilt „Außerhalb der Heizzeiten“
        statt Komfort. Heute bei den gespeicherten Werten:
        <ul class="upg-list">${between.map(x => `<li>${ihcEsc(x.name)}: ${ihcEsc(MODE[x.between.mode] || "Eco")} ${ihcEsc(f1(x.between.new))} (bisher ${ihcEsc(f1(x.between.old))})</li>`).join("")}</ul>
        Ändern lässt sich das im Zimmer unter 📅 Zeitplan („Außerhalb der Heizzeiten“).
      </div>` : "";

    this._showModal(`
      <div class="modal-title">🎉 IHC ${ihcEsc(rep.version || "3.0.0")} – das ändert sich für dich</div>
      <p class="modal-lead">Jedes Zimmer heizt jetzt auf seine eigene Wohlfühltemperatur.
        Bis Version 2.8 bekam jedes Zimmer im Komfort denselben Wert aus der Raumtemperatur-Kurve –
        egal, was im Zimmer eingestellt war. Die Kurve gibt jetzt nur noch die Wetter-Korrektur dazu
        (bei 10 °C draußen: nichts).</p>
      <div class="upg-switch" role="tablist">
        <button class="upg-when" data-when="now">${outdoor === null ? "Heute" : `Heute (${ihcEsc(outdoor.toFixed(1))} °C draußen)`}</button>
        <button class="upg-when" data-when="cold">Bei ${ihcEsc(cold.toFixed(0))} °C draußen</button>
      </div>
      <div class="upg-scroll">
        <table class="upg-table">
          <thead><tr><th>Zimmer</th><th>Wohlfühltemperatur</th><th>bisher</th><th>ab jetzt</th></tr></thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
      <div class="form-hint">„bisher“ = Komfort bis Version 2.8, „ab jetzt“ = mit dieser Version. Die
        Wohlfühltemperatur lässt sich hier direkt ändern – „ab jetzt“ rechnet mit.${outdoor === null ? ` <span>Gerade gibt es keine Außentemperatur – dann gilt genau die Wohlfühltemperatur, wie bisher.</span>` : ""}</div>
      ${rep.curve_replaced ? `<div class="upg-box">📈 Deine Raumtemperatur-Kurve war noch die alte Standardkurve.
        IHC nutzt jetzt die flache Kurve: bei −10 °C draußen +1 K auf die Wohlfühltemperatur.</div>` : ""}
      ${rep.steep ? `<div class="upg-box warn">⚠️ <strong>Deine Kurve ist für 3.0 sehr steil:</strong> Bei ${ihcEsc(cold.toFixed(0))} °C draußen
        bekommt jedes Zimmer ${ihcEsc((corr.cold >= 0 ? "+" : "") + corr.cold.toFixed(1))} K auf seine Wohlfühltemperatur. Üblich sind +0,5 bis +1,5 K.
        <div><button class="btn btn-secondary" id="upg-flat">📉 Flache Kurve übernehmen</button></div></div>` : ""}
      ${betweenHtml}
      <div class="btn-row upg-actions">
        <button class="btn btn-secondary" id="upg-like-before" title="Trägt pro Zimmer die Wohlfühltemperatur ein, mit der es heute so warm wird wie bisher">↩ Wie bisher eintragen</button>
        <button class="btn btn-secondary modal-close-btn">Später</button>
        <button class="btn btn-primary" id="upg-done">✓ Passt so</button>
      </div>`);

    const root = this.shadowRoot.querySelector("#modal-root");
    const q = sel => root.querySelector(sel);
    const inputs = () => [...root.querySelectorAll(".upg-comfort")];
    const byId = Object.fromEntries(rooms.map(x => [String(x.room_id), x]));
    const changed = () => inputs().filter(inp => {
      const v = parseFloat(inp.value);
      return Number.isFinite(v) && Math.abs(v - Number(byId[inp.dataset.id]?.comfort_temp)) >= 0.05;
    });
    const paint = () => {
      root.querySelectorAll(".upg-when").forEach(b => b.classList.toggle("active", b.dataset.when === when));
      root.querySelectorAll("tbody tr").forEach(tr => {
        const x = byId[tr.dataset.id];
        if (!x) return;
        const oldV = num(when === "now" ? x.old_now : x.old_cold);
        let newV = num(when === "now" ? x.new_now : x.new_cold);
        const inp = tr.querySelector(".upg-comfort");
        if (inp) {
          const c = parseFloat(inp.value);
          const ok = Number.isFinite(c) && c >= 15 && c <= 30;
          inp.classList.toggle("invalid", !ok);
          if (ok) newV = Math.min(num(x.max) ?? 30, Math.max(num(x.floor) ?? 5, c + corr[when])) + (num(x.offset) ?? 0);
        }
        tr.querySelector(".upg-old").textContent = f1(oldV);
        const cell = tr.querySelector(".upg-new");
        const d = (newV !== null && oldV !== null) ? Math.round((newV - oldV) * 10) / 10 : null;
        const cls = d === null || Math.abs(d) < 0.25 ? "same" : (d < 0 ? "colder" : "warmer");
        const dTxt = d === null || Math.abs(d) < 0.25 ? "gleich" : `${d > 0 ? "+" : ""}${d.toFixed(1)} K`;
        cell.innerHTML = `${ihcEsc(f1(newV))}<span class="upg-diff ${ihcEsc(cls)}">${ihcEsc(dTxt)}</span>`;
      });
      const n = changed().length;
      q("#upg-done").textContent = n ? `✓ Speichern (${n}) & fertig` : "✓ Passt so";
    };
    root.querySelectorAll(".upg-when").forEach(b => b.addEventListener("click", () => { when = b.dataset.when; paint(); }));
    inputs().forEach(inp => inp.addEventListener("input", paint));
    q("#upg-like-before").addEventListener("click", () => {
      inputs().forEach(inp => {
        const v = num(byId[inp.dataset.id]?.comfort_like_before);
        if (v !== null) inp.value = Math.min(30, Math.max(15, half(v))).toFixed(1);
      });
      paint();
      this._toast("↩ Eingetragen – so heizen die Zimmer heute wie bisher. Noch nicht gespeichert.");
    });
    q("#upg-flat")?.addEventListener("click", async () => {
      const anchor = num(rep.curve_anchor) ?? 20.5;
      const points = CURVE_FLAT_K.map(([o, d]) => ({ outdoor_temp: o, target_temp: Math.round((anchor + d) * 10) / 10 }));
      if (!(await this._callService("update_global_settings", { heating_curve: { points } }))) return;
      this._toast("✓ Flache Kurve gespeichert");
      const values = Object.fromEntries(inputs().map(inp => [inp.dataset.id, inp.value]));
      this._showUpgradeAssistant({ when, values });   // fresh numbers for the new curve
    });
    q("#upg-done").addEventListener("click", async () => {
      const bad = inputs().filter(inp => inp.classList.contains("invalid"));
      if (bad.length) { this._toast("⚠️ Bitte die rot markierten Werte prüfen (15–30 °C)"); return; }
      const btn = q("#upg-done");
      btn.disabled = true;
      let ok = true;
      for (const inp of changed()) {
        ok = (await this._callService("update_room", { id: inp.dataset.id, comfort_temp: parseFloat(inp.value) })) && ok;
      }
      if (!ok) { btn.disabled = false; return; }
      if (rep.pending) await this._callService("dismiss_upgrade_notice", {});
      this._closeModal();
      this._toast("✓ Fertig – der Assistent bleibt unter Einstellungen → Sicherung erreichbar");
      this._renderTabContent();
    });
    paint();
  }

  // ── Schedule conditions / plan variants (v3.0.0) ───────────────────────
  // Shared by IHC schedule groups and HA schedule rows. Stored fields: condition_type,
  // condition_entity, condition_state, condition_keyword, condition_replace.

  _conditionTypeOf(entry = {}) {
    if (entry.condition_type) return entry.condition_type;
    const e = entry.condition_entity || "";
    return e ? (e.startsWith("calendar.") ? "calendar" : "entity") : "";
  }

  _conditionEditorHtml(entry = {}, replaceLabel = "Plan-Variante: ersetzt den normalen Plan (sonst ergänzt sie ihn)") {
    const type = this._conditionTypeOf(entry);
    const TYPES = [
      ["", "Immer (normaler Plan)"],
      ["entity", "Wenn eine Entität einen Zustand hat"],
      ["calendar", "Wenn ein Kalender-Termin läuft"],
      ["guest", "Wenn der Gäste-Modus an ist"],
      ["holiday", "An Feiertagen / in den Ferien"],
      ["home", "Wenn jemand zu Hause ist"],
      ["nobody_home", "Wenn niemand zu Hause ist"],
    ];
    const opts = TYPES.map(([v, l]) => `<option value="${ihcEsc(v)}" ${type === v ? "selected" : ""}>${ihcEsc(l)}</option>`).join("");
    const holidayCal = this._stSuffix("sensor", "ihc_gesamtanforderung")?.attributes?.holiday_calendar;
    const holidayHint = !holidayCal
      ? `<div class="form-hint cond-holiday-hint" style="display:${type === "holiday" ? "block" : "none"}">💡 Dafür unter ⚙️ Einstellungen einen Feiertags-/Ferienkalender wählen.</div>` : "";
    return `
      <div class="cond-editor">
        <select class="form-select cond-type" style="width:100%">${opts}</select>
        <div class="cond-entity-wrap" style="display:${type === "entity" ? "flex" : "none"};gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px">
          <input type="text" class="form-input cond-entity" style="flex:2;min-width:160px" autocomplete="off"
            placeholder="input_boolean.gaeste" value="${ihcEsc(type === "entity" ? (entry.condition_entity || "") : "")}"
            data-ep-domains="input_boolean,binary_sensor,person,device_tracker,switch,sensor,input_select,group,zone">
          <span style="font-size:12px;color:var(--secondary-text-color)">Zustand =</span>
          <input type="text" class="form-input cond-state" style="width:90px" placeholder="on"
            value="${ihcEsc(entry.condition_state || "on")}" title="Mehrere Zustände mit Komma: home,on">
        </div>
        <div class="cond-cal-wrap" style="display:${type === "calendar" ? "flex" : "none"};gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px">
          <input type="text" class="form-input cond-calendar" style="flex:2;min-width:160px" autocomplete="off"
            placeholder="calendar.familie" value="${ihcEsc(type === "calendar" ? (entry.condition_entity || "") : "")}"
            data-ep-domains="calendar">
          <input type="text" class="form-input cond-keyword" style="flex:1;min-width:110px"
            placeholder="Stichwort, z. B. Kids" value="${ihcEsc(entry.condition_keyword || "")}">
        </div>
        ${holidayHint}
        <label class="cond-replace-wrap" style="display:${type ? "flex" : "none"};gap:6px;align-items:center;margin-top:6px;font-size:12px">
          <input type="checkbox" class="cond-replace" ${entry.condition_replace ? "checked" : ""}>
          <span>${ihcEsc(replaceLabel)}</span>
        </label>
      </div>`;
  }

  /** Reads the condition fields of one .cond-editor into a clean object (no empty keys). */
  _collectCondition(root) {
    const ed = root.querySelector(".cond-editor");
    const out = { condition_type: "", condition_entity: "", condition_state: "", condition_keyword: "", condition_replace: false };
    if (!ed) return out;
    const type = ed.querySelector(".cond-type").value;
    if (!type) return out;
    out.condition_type = type;
    out.condition_replace = ed.querySelector(".cond-replace").checked;
    if (type === "entity") {
      out.condition_entity = ed.querySelector(".cond-entity").value.trim();
      out.condition_state = ed.querySelector(".cond-state").value.trim() || "on";
      if (!out.condition_entity) out.condition_type = "";
    } else if (type === "calendar") {
      out.condition_entity = ed.querySelector(".cond-calendar").value.trim();
      out.condition_keyword = ed.querySelector(".cond-keyword").value.trim();
      out.condition_state = "on";
      if (!out.condition_entity) out.condition_type = "";
    }
    if (!out.condition_type) out.condition_replace = false;
    return out;
  }

  /** Writes a collected condition into an entry object: sets used fields, drops the rest. */
  _applyCondition(entry, cond) {
    for (const k of ["condition_type", "condition_entity", "condition_state", "condition_keyword", "condition_replace"]) {
      if (cond[k]) entry[k] = cond[k]; else delete entry[k];
    }
    return entry;
  }

  /** Shows the inputs that belong to the chosen condition type; onChange(cond) on every edit. */
  _bindConditionEditor(root, onChange) {
    const ed = root.querySelector(".cond-editor");
    if (!ed) return;
    const sync = () => {
      const type = ed.querySelector(".cond-type").value;
      ed.querySelector(".cond-entity-wrap").style.display = type === "entity" ? "flex" : "none";
      ed.querySelector(".cond-cal-wrap").style.display = type === "calendar" ? "flex" : "none";
      ed.querySelector(".cond-replace-wrap").style.display = type ? "flex" : "none";
      const hh = ed.querySelector(".cond-holiday-hint");
      if (hh) hh.style.display = type === "holiday" ? "block" : "none";
      if (onChange) onChange(this._collectCondition(root));
    };
    ed.querySelectorAll("select, input").forEach(el => {
      el.addEventListener("change", sync);
      if (el.type === "text") el.addEventListener("input", sync);
    });
    this._attachEntityPickers(ed);
  }

  /** Client-side mirror of the backend's condition check (status display only):
   *  null = no condition, otherwise true/false. */
  _conditionMet(entry = {}, sim = null) {
    const type = this._conditionTypeOf(entry);
    if (!type) return null;
    // "Was wäre wenn" (week plan views): a condition the user switched on/off there
    if (sim) {
      const key = this._conditionKey(entry);
      if (key in sim) return type === "nobody_home" ? !sim[key] : !!sim[key];
    }
    const g = this._getGlobal();
    if (type === "guest") return g.system_mode === "guest";
    if (type === "holiday") return !!g.holiday_active;
    if (type === "home") return g.someone_home !== false;
    if (type === "nobody_home") return g.someone_home === false;
    const st = this._hass?.states?.[entry.condition_entity || ""];
    if (!st) return false;
    const kw = (entry.condition_keyword || "").trim().toLowerCase();
    if ((entry.condition_entity || "").startsWith("calendar.") && kw) {
      const text = `${st.attributes?.message || ""} ${st.attributes?.description || ""}`.toLowerCase();
      return st.state === "on" && text.includes(kw);
    }
    const wanted = String(entry.condition_state || "on").split(",").map(x => x.trim()).filter(Boolean);
    return (wanted.length ? wanted : ["on"]).includes(st.state);
  }

  /** Mirror of schedule_manager.pick_schedule_groups: groups that apply (on weekday index
   *  0 = Monday, null = no days, HA schedules), met conditions first, variants replace. */
  _pickScheduleGroups(groups, weekdayIdx = null, sim = null) {
    const variants = [], extra = [], always = [];
    for (const g of groups || []) {
      const c = this._conditionMet(g, sim);
      if (c === null) always.push(g);
      else if (c) (g.condition_replace ? variants : extra).push(g);
    }
    const dayKey = weekdayIdx == null ? null : DAY_KEYS[weekdayIdx];
    const covers = variants.some(g => dayKey == null || ((g.days || []).includes(dayKey) && (g.periods || []).length));
    return covers ? [...variants, ...extra] : [...extra, ...always, ...variants];
  }

  /** One key per thing a condition asks about, for the "Was wäre wenn" switches: "home"
   *  and "nobody_home" share one ("Jemand zu Hause"), the others are kept apart. */
  _conditionKey(entry = {}) {
    const type = this._conditionTypeOf(entry);
    if (type === "home" || type === "nobody_home") return "home";
    if (type === "calendar") return `cal|${entry.condition_entity || ""}|${(entry.condition_keyword || "").trim().toLowerCase()}`;
    if (type === "entity") return `ent|${entry.condition_entity || ""}|${entry.condition_state || "on"}`;
    return type;
  }

  /** The conditions used by the plans of these rooms (IHC groups + HA schedules), once
   *  each: [{key, label, now}] – now = whether it is met at the moment. */
  _planConditions(rooms) {
    const out = new Map();
    for (const room of rooms) {
      for (const g of [...(room.schedules || []), ...(room.ha_schedules || [])]) {
        if (!this._conditionTypeOf(g)) continue;
        const key = this._conditionKey(g);
        if (out.has(key)) continue;
        const probe = key === "home" ? { condition_type: "home" } : g;
        out.set(key, { key, label: this._conditionLabel(probe), now: this._conditionMet(probe) === true });
      }
    }
    return [...out.values()];
  }

  /** Short text for a condition, e.g. "📅 calendar.familie: „Kids“" (status lines). */
  _conditionLabel(entry = {}) {
    const type = this._conditionTypeOf(entry);
    switch (type) {
      case "guest": return "🎉 Gäste-Modus";
      case "holiday": return "🎌 Feiertag / Ferien";
      case "home": return "🏠 Jemand zu Hause";
      case "nobody_home": return "🚶 Niemand zu Hause";
      case "calendar": return `📅 ${entry.condition_entity || ""}${entry.condition_keyword ? ` „${entry.condition_keyword}“` : ""}`;
      case "entity": return `${entry.condition_entity || ""} = ${entry.condition_state || "on"}`;
      default: return "Immer";
    }
  }

  // ── HA Schedule row helpers ─────────────────────────────────────────────

  /** Renders a single HA schedule row and returns its element. */
  _makeHaSchedRow(entry = {}) {
    const row = document.createElement("div");
    row.className = "ha-sched-row";
    row.style.cssText = "padding:8px;border:1px solid var(--divider-color);border-radius:8px;margin-bottom:8px";
    row.innerHTML = `
      <div style="display:grid;grid-template-columns:1fr auto auto;gap:6px;align-items:center">
        <input type="text" class="form-input hs-entity" placeholder="schedule.zimmer"
          data-ep-domains="schedule" autocomplete="off" value="${ihcEsc(entry.entity || '')}">
        <select class="form-select hs-mode" style="min-width:90px">
          <option value="comfort" ${(entry.mode||'comfort')==='comfort'?'selected':''}>Komfort</option>
          <option value="eco"     ${entry.mode==='eco'    ?'selected':''}>Eco</option>
          <option value="sleep"   ${entry.mode==='sleep'  ?'selected':''}>Schlaf</option>
          <option value="away"    ${entry.mode==='away'   ?'selected':''}>Abwesend</option>
        </select>
        <button class="btn btn-danger btn-icon hs-remove" title="Entfernen">✕</button>
      </div>
      <div class="form-label" style="margin:6px 0 4px">🔀 Wann gilt dieser Zeitplan?</div>
      ${this._conditionEditorHtml(entry, "Plan-Variante: ersetzt die Zeitpläne ohne Bedingung (sonst ergänzt sie sie)")}`;
    row.querySelector(".hs-remove").addEventListener("click", () => row.remove());
    // Attach pickers/toggles after row is appended (caller must ensure DOM is ready)
    setTimeout(() => { this._attachEntityPickers(row); this._bindConditionEditor(row); }, 0);
    return row;
  }

  /** Attaches the "add" button for HA schedule rows. Call after modal renders. */
  _bindHaSchedAdder(existingEntries, listId, addBtnId) {
    setTimeout(() => {
      const list = this.shadowRoot.querySelector(`#${listId}`);
      if (!list) return;
      // Render pre-existing entries
      existingEntries.forEach(entry => list.appendChild(this._makeHaSchedRow(entry)));
      const btn = this.shadowRoot.querySelector(`#${addBtnId}`);
      if (btn) btn.addEventListener("click", () => list.appendChild(this._makeHaSchedRow()));
    }, 50);
  }

  /** Binds the add/remove buttons for sleep-temperature-profile point rows. */
  _bindSleepProfileAdder(listId, addBtnId) {
    setTimeout(() => {
      const list = this.shadowRoot.querySelector(`#${listId}`);
      if (!list) return;
      list.querySelectorAll(".remove-sp-point").forEach(btn => {
        btn.addEventListener("click", () => btn.closest(".sp-row").remove());
      });
      const addBtn = this.shadowRoot.querySelector(`#${addBtnId}`);
      if (addBtn) {
        addBtn.addEventListener("click", () => {
          const row = document.createElement("div");
          row.className = "entity-row sp-row";
          row.innerHTML = `
            <input type="time" class="form-input" style="max-width:110px" data-sp-field="time" value="">
            <input type="number" class="form-input" style="max-width:90px" data-sp-field="temp" placeholder="°C" step="0.5" min="5" max="30">
            <button class="btn btn-danger btn-icon remove-sp-point">✕</button>`;
          row.querySelector(".remove-sp-point").addEventListener("click", () => row.remove());
          list.appendChild(row);
        });
      }
    }, 50);
  }

  /** Collects HA schedule rows from a modal container into an array. */
  _collectHaScheduleRows(modal) {
    return [...modal.querySelectorAll(".ha-sched-row")]
      .map(row => {
        const entity = row.querySelector(".hs-entity").value.trim();
        if (!entity) return null;
        const entry = { entity, mode: row.querySelector(".hs-mode").value };
        return this._applyCondition(entry, this._collectCondition(row));
      })
      .filter(Boolean);
  }

  // ── Service Calls ──────────────────────────────────────────────────────────
