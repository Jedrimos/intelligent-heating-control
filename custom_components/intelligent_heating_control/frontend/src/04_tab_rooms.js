/**
 * 04_tab_rooms.js
 * IHC Frontend – Rooms Tab
 * Contains: _renderRooms, _renderRoomDetail, _renderRoomScheduleInline, _renderRoomCalendarInline,
 *           _roomUnsavedParts, _markRoomDirty, _clearRoomDirty, _paintRoomUnsaved,
 *           _discardRoomEdits, _confirmLeaveRoom (v3.0.0)
 */
  _renderRooms(content) {
    const rooms = this._getRoomData();
    const roomList = Object.values(rooms);

    // If a room is selected → show detail view
    if (this._selectedRoom && rooms[this._selectedRoom]) {
      this._renderRoomDetail(rooms[this._selectedRoom], content);
      return;
    }
    this._selectedRoom = null;

    const list = roomList.map(room => {
      const schedCount = room.schedules?.length || 0;
      const haSchedCount = room.ha_schedules?.length || 0;
      const schedBadge = schedCount > 0
        ? `<span style="font-size:10px;background:#e8f5e9;color:#2e7d32;padding:1px 6px;border-radius:8px;font-weight:600">IHC ${ihcEsc(schedCount)}</span>`
        : haSchedCount > 0
        ? `<span style="font-size:10px;background:#e3f2fd;color:#1565c0;padding:1px 6px;border-radius:8px;font-weight:600">HA ${ihcEsc(haSchedCount)}</span>`
        : "";
      const demandBar = room.demand > 0
        ? `<span style="font-size:10px;background:color-mix(in srgb,#ef5350 15%,transparent);color:var(--primary-text-color);padding:1px 6px;border-radius:8px;font-weight:600">🔥 ${Math.round(room.demand)}%</span>`
        : "";
      return `
      <div class="room-list-item" data-action="open" data-id="${ihcEsc(room.entity_id)}" style="cursor:pointer"
           title="Klicken für Zeitplan, Verlauf &amp; Details">
        <div class="room-list-left" style="pointer-events:none">
          <div class="room-list-name" style="display:flex;align-items:center;gap:8px">
            ${this._esc(room.name)} ${schedBadge} ${demandBar}
          </div>
          <div class="room-list-meta">
            ${ihcEsc(MODE_ICONS[room.room_mode] || "⚙️")} ${ihcEsc(MODE_LABELS[room.room_mode] || room.room_mode)}
            · ${room.current_temp !== null ? ihcEsc(room.current_temp) + " °C → " + (ihcEsc(room.target_temp ?? "—")) + " °C" : "kein Sensor"}
            ${room.window_open ? " · 🪟 Fenster offen" : ""}
            ${room.window_cascade_active ? ` · 🌊 Kaskade –${ihcEsc(room.window_cascade_offset?.toFixed(1) ?? '?')}°C` : ""}
            ${room.co2_preheat_boost ? ` · 💨 CO₂-Vorheizboost` : ""}
          </div>
        </div>
      </div>`;
    }).join("");

    // v3.0.0 – second view: the week plan of all rooms side by side
    const view = roomList.length ? (this._lsGet("ihc_rooms_view") || "list") : "list";
    const toggle = roomList.length ? `
        <div class="wk-viewtoggle">
          <button class="wk-view${view === "list" ? " active" : ""}" data-view="list">🚪 Zimmer</button>
          <button class="wk-view${view === "week" ? " active" : ""}" data-view="week">🗓️ Wochenplan</button>
        </div>` : "";
    const bindToggle = () => content.querySelectorAll("[data-view]").forEach(btn => btn.addEventListener("click", () => {
      this._lsSet("ihc_rooms_view", btn.dataset.view);
      this._renderRooms(content);
    }));
    if (view === "week") {
      content.innerHTML = `
      <div class="card">
        <div class="card-title wk-title">🗓️ Wochenplan aller Zimmer ${toggle}</div>
        <div id="wk-body"></div>
      </div>`;
      bindToggle();
      this._renderWeekPlan(roomList, content.querySelector("#wk-body"), content);
      return;
    }

    content.innerHTML = `
      <div class="card">
        <div class="card-title wk-title">🚪 Zimmer verwalten ${toggle}</div>
        <div id="room-list">
          ${list || '<div style="color:var(--secondary-text-color);padding:8px">Noch keine Zimmer.</div>'}
        </div>
        <div class="btn-row">
          <button class="btn btn-primary" id="discover-rooms-btn" title="Thermostate und Sensoren aus deinen Home-Assistant-Bereichen übernehmen">🔍 Zimmer automatisch finden</button>
          <button class="btn btn-secondary" id="add-room-btn">+ Zimmer manuell</button>
        </div>
      </div>`;

    bindToggle();
    content.querySelector("#add-room-btn").addEventListener("click", () => this._showAddRoomModal());
    content.querySelector("#discover-rooms-btn").addEventListener("click", () => this._showDiscoverRoomsModal());

    // Clicking the room row opens the detail view
    content.querySelectorAll("[data-action='open']").forEach(row => {
      row.addEventListener("click", e => {
        this._selectedRoom = row.dataset.id;
        this._selectedRoomTab = this._selectedRoomTab || "schedule";
        this._renderRooms(content);
      });
    });

  }

  /** v3.0.0 – week plan of all rooms: one weekday, rooms × hours, coloured by the temperature
   *  the plan asks for (same computation as the room's week view, see _roomPlanGrid). */
  _renderWeekPlan(roomList, body, content) {
    const sim = this._planSim || {};
    const now = new Date();
    const todayIdx = (now.getDay() + 6) % 7, nowH = now.getHours();
    const di = this._weekDay ?? todayIdx;
    const g = this._getGlobal();
    const plans = new Map(roomList.map(room => [room.entity_id, this._roomPlanGrid(room, sim)]));

    const dayChips = DAYS.map((d, i) =>
      `<button class="wk-day${i === di ? " active" : ""}${i === todayIdx ? " today" : ""}" data-day="${ihcEsc(i)}"
        title="${ihcEsc(i === todayIdx ? "Heute" : "")}">${ihcEsc(d)}</button>`).join("");
    const hours = Array.from({ length: 24 }, (_, h) => `<div class="wk-h">${h % 3 === 0 ? ihcEsc(h) : ""}</div>`).join("");

    const rows = roomList.map(room => {
      const plan = plans.get(room.entity_id);
      const mode = room.room_mode || "auto";
      const paused = mode !== "auto";
      const cells = plan.cells[di].map((cell, h) => {
        const look = this._planCellLook(cell);
        const isNow = di === todayIdx && h === nowH;
        return `<div class="wk-cell ${ihcEsc(look.cls)}${isNow ? " now" : ""}" data-room="${ihcEsc(room.entity_id)}" data-h="${ihcEsc(h)}"
          title="${ihcEsc(look.title)}" style="background:${ihcEsc(look.bg)};opacity:${ihcEsc(look.opacity)}"><span>${ihcEsc(look.label)}</span></div>`;
      }).join("");
      const flags = [];
      if (paused) flags.push(`<span class="wk-flag" title="${ihcEsc("Der Plan gilt erst wieder auf Auto")}">⏸ ${ihcEsc(MODE_LABELS[mode] || mode)}</span>`);
      if (plan.usesHa) flags.push(`<span class="wk-flag">🏠 HA</span>`);
      return `<div class="wk-row${paused ? " paused" : ""}">
        <button class="wk-name" data-open="${ihcEsc(room.entity_id)}" title="${ihcEsc("Wochenansicht dieses Zimmers öffnen")}">
          <span class="wk-name-txt">${this._esc(room.name)}</span>${flags.join("")}
        </button>
        <div class="wk-cells">${cells}</div>
      </div>`;
    }).join("");

    const notes = [];
    const sm = g.system_mode;
    if (["off", "away", "vacation"].includes(sm)) {
      notes.push(`Systemmodus „${this._tr(SYSTEM_MODE_LABELS[sm] || sm)}“ ist aktiv – er hat Vorrang vor allen Plänen.`);
    } else if (sm === "guest") {
      notes.push("Gäste-Modus ist aktiv: Zimmer mit Gäste-Plan folgen ihm, alle anderen halten die Gäste-Temperatur.");
    }
    if (g.summer_mode || g.heating_period_active === false) {
      notes.push("Gerade ist Heizpause (Sommer oder Heizperiode aus) – die Thermostate bleiben zu, bis wieder geheizt wird.");
    }

    body.innerHTML = `
      <div class="form-hint" style="margin-bottom:10px">So heizt IHC jedes Zimmer laut Plan – farbig nach Temperatur. Tippe auf ein Feld für Details, auf einen Namen für die Woche des Zimmers.</div>
      <div class="wk-days">${dayChips}</div>
      ${this._planSimChips(roomList)}
      ${notes.map(n => `<div class="form-hint wk-note"><span aria-hidden="true">ℹ️</span> ${ihcEsc(n)}</div>`).join("")}
      <div class="wk-grid">
        <div class="wk-row wk-head"><div class="wk-name"></div><div class="wk-cells">${hours}</div></div>
        ${rows}
      </div>
      <div class="wk-detail" id="wk-detail">Tippe auf ein Feld für Details.</div>
      <div class="wk-legend">
        <span>Kalt</span><span class="wk-scale"></span><span>Warm</span>
        <span class="wk-lg"><i class="wk-sw off"></i>Blass: außerhalb der Heizzeiten</span>
        <span class="wk-lg"><i class="wk-sw curve"></i>Halb blass: kein Zeitplan – Wohlfühltemperatur</span>
      </div>`;

    const rerender = () => this._renderWeekPlan(roomList, body, content);
    body.querySelectorAll("[data-day]").forEach(btn => btn.addEventListener("click", () => {
      this._weekDay = Number(btn.dataset.day);
      rerender();
    }));
    this._bindPlanSimChips(body, rerender);
    body.querySelectorAll("[data-open]").forEach(btn => btn.addEventListener("click", () => {
      this._selectedRoom = btn.dataset.open;
      this._selectedRoomTab = "calendar";
      this._renderRooms(content);
    }));
    const detail = body.querySelector("#wk-detail");
    body.querySelectorAll(".wk-cell[data-room]").forEach(el => el.addEventListener("click", () => {
      body.querySelectorAll(".wk-cell.picked").forEach(x => x.classList.remove("picked"));
      el.classList.add("picked");
      const room = roomList.find(r => r.entity_id === el.dataset.room);
      const h = Number(el.dataset.h);
      const cell = plans.get(el.dataset.room)?.cells[di][h];
      if (!room || !cell) return;
      const look = this._planCellLook(cell);
      const hh = (x) => String(x).padStart(2, "0") + ":00";
      const time = cell.start ? `${cell.start}–${cell.end}` : `${hh(h)}–${hh(h + 1)}`;
      detail.innerHTML = `<b>${this._esc(room.name)}</b> · <span>${ihcEsc(DAYS[di])}</span> ${ihcEsc(time)} · <span>${ihcEsc(look.title)}</span>${cell.src ? ` · <span class="wk-src">${this._esc(cell.src)}</span>` : ""}`;
    }));
  }

  // ── Unsaved room edits (v3.0.0) ──────────────────────────────────────────
  // The week plan is edited in a buffer (_editingSchedules) - it counts as unsaved when it
  // differs from the snapshot taken when it was loaded. Form fields (room settings, HA
  // schedules) are only in the page, so they are marked dirty on input. Leaving the room,
  // the tab or the page asks first instead of dropping the changes silently.

  _roomUnsavedParts() {
    const out = [];
    const rooms = this._getRoomData();
    for (const [id, buf] of Object.entries(this._editingSchedules || {})) {
      const base = (this._schedBase || {})[id];
      const off = (this._schedOffEdit || {})[id];
      const savedOff = rooms[id]?.ha_schedule_off_mode || "eco";
      if ((base !== undefined && JSON.stringify(buf) !== base) || (off !== undefined && off !== savedOff)) {
        out.push({ part: "sched", label: "Zeitplan", room: rooms[id]?.name || "" });
      }
    }
    const LABELS = { settings: "Einstellungen", ha_sched: "HA-Zeitpläne" };
    for (const [part, name] of Object.entries(this._roomDirty || {})) {
      out.push({ part, label: LABELS[part] || part, room: name });
    }
    return out;
  }

  _markRoomDirty(part, room) {
    this._roomDirty = this._roomDirty || {};
    this._roomDirty[part] = room?.name || "";
    this._paintRoomUnsaved();
  }

  _clearRoomDirty(part) {
    if (this._roomDirty) delete this._roomDirty[part];
    this._paintRoomUnsaved();
  }

  _paintRoomUnsaved() {
    const parts = new Set(this._roomUnsavedParts().map(p => p.part));
    this.shadowRoot.querySelectorAll("[data-unsaved]").forEach(el => { el.hidden = !parts.has(el.dataset.unsaved); });
  }

  /** Drop unsaved room edits. keepSchedule: only the form fields (a sub-tab switch keeps
   *  the week-plan buffer). Clean buffers go too, so the room is read fresh next time. */
  _discardRoomEdits({ keepSchedule = false } = {}) {
    if (!keepSchedule) {
      this._editingSchedules = {};
      this._schedBase = {};
      this._schedOffEdit = {};
    }
    this._roomDirty = {};
  }

  /** true = go ahead (nothing unsaved, or the user agreed to drop it). */
  _confirmLeaveRoom({ keepSchedule = false } = {}) {
    const parts = this._roomUnsavedParts().filter(p => !(keepSchedule && p.part === "sched"));
    if (parts.length) {
      const list = parts.map(p => `${this._tr(p.label)} (${p.room})`).join(", ");
      if (!confirm(this._tr(`Nicht gespeichert: ${list}. Trotzdem verlassen?`))) return false;
    }
    this._discardRoomEdits({ keepSchedule });
    return true;
  }

  _renderRoomDetail(room, content) {
    const tab = this._selectedRoomTab || "schedule";
    content.innerHTML = `
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:16px;flex-wrap:wrap">
        <button class="btn btn-secondary" id="back-to-rooms" style="padding:6px 12px;font-size:12px">← Zurück</button>
        <span style="font-size:18px;font-weight:700">${this._esc(room.name)}</span>
        <span style="font-size:13px;color:var(--secondary-text-color)">
          ${room.current_temp != null ? ihcEsc(room.current_temp) + " °C" : "—"}
          → ${room.source === "system_off" ? "Aus" : (room.target_temp != null ? ihcEsc(room.target_temp) + " °C" : "—")}
          · ${ihcEsc(MODE_ICONS[room.room_mode] || "")} ${ihcEsc(MODE_LABELS[room.room_mode] || room.room_mode)}
        </span>
        ${room.room_mode === "manual" && room.manual_trigger ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#9c27b0 15%,transparent);color:var(--primary-text-color)" title="Warum Manuell">✋ ${ihcEsc(this._manualCauseText(room.manual_trigger))}</span>` : ""}
        ${this._targetBreakdown(room) ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#78909c 15%,transparent);color:var(--primary-text-color)" title="Warum dieser Sollwert">🎯 ${ihcEsc(this._targetBreakdown(room))}</span>` : ""}
        ${room.trv_raw_temp != null ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#fb8c00 15%,transparent);color:var(--primary-text-color)" title="TRV-Eigentemperatur (am Heizkörper gemessen, vor Korrektur)">🌡️ TRV ${ihcEsc(room.trv_raw_temp)} °C</span>` : ""}
        ${room.trv_avg_valve != null ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#42a5f5 15%,transparent);color:var(--primary-text-color)" title="Durchschnittliche TRV-Ventilöffnung">🔧 Ventil ${ihcEsc(room.trv_avg_valve)} %</span>` : ""}
        ${room.trv_any_heating ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#ef5350 15%,transparent);color:var(--primary-text-color)" title="Mindestens ein TRV meldet aktives Heizen">🔥 TRV heizt</span>` : ""}
        ${room.price_preheat?.phase === "preheat" ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#1565c0 12%,transparent);color:var(--primary-text-color)" title="Vor einer teuren Phase etwas vorheizen">💶 +${ihcEsc(Number(room.price_preheat.boost).toFixed(1))} °C · <span>teuer ab</span> ${ihcEsc(this._clockOf(room.price_preheat.start))}</span>` : ""}
        ${room.radiator_flow_temp != null && room.radiator_return_temp != null ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#ef5350 12%,transparent);color:var(--primary-text-color)" title="Anlegefühler am Heizkörper: Vorlauf → Rücklauf (Spreizung)">♨️ ${ihcEsc(Number(room.radiator_flow_temp).toFixed(1))} → ${ihcEsc(Number(room.radiator_return_temp).toFixed(1))} °C · Δ ${ihcEsc(room.radiator_spread != null ? Number(room.radiator_spread).toFixed(1) : "–")} K</span>` : ""}
        ${room.trv_min_battery != null ? (() => { const lw = room.trv_min_battery < 20; const med = room.trv_min_battery < 40; const bg = lw ? "color-mix(in srgb,#ef5350 15%,transparent)" : med ? "color-mix(in srgb,#fb8c00 15%,transparent)" : "color-mix(in srgb,#66bb6a 15%,transparent)"; const ico = lw ? "🪫" : "🔋"; return `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:${ihcEsc(bg)};color:var(--primary-text-color)" title="TRV-Batterie (niedrigster Wert aller TRVs)">${ihcEsc(ico)} ${ihcEsc(room.trv_min_battery)}%</span>`; })() : ""}
        ${room.room_mode === "manual" && room.next_period ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#9c27b0 15%,transparent);color:var(--primary-text-color)" title="Automatischer Reset beim nächsten Zeitplan-Eintrag">↩ Reset ${ihcEsc(room.next_period.start)} Uhr</span>` : ""}
        ${(room.room_temp_threshold > 0) ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#29b6f6 15%,transparent);color:var(--primary-text-color)" title="Mindesttemperatur-Schwelle aktiv: heizt immer wenn Raumtemp darunter fällt">🌡 Min ${ihcEsc(room.room_temp_threshold)}°C</span>` : ""}
        ${room.source === "temp_threshold_override" ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#29b6f6 25%,transparent);color:var(--primary-text-color)" title="Heizung aktiv wegen Mindesttemperatur-Schwelle">🌡 Schwelle aktiv</span>` : ""}
        ${room.afterheat_coasting ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#ff7043 20%,transparent);color:var(--primary-text-color)" title="Ventil früher zu – die Restwärme des Heizkörpers bringt den Raum auf Soll">♨️ Restwärme</span>` : ""}
        ${room.optimum_stop_active ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#66bb6a 20%,transparent);color:var(--primary-text-color)" title="Optimum Stop: Thermische Masse reicht aus – Heizung pausiert, Raum kühlt auf nächsten Zeitplan-Sollwert">🌿 Coasting${room.optimum_stop_minutes != null ? ' – ' + room.optimum_stop_minutes.toFixed(0) + ' min' : ''}</span>` : ""}
        ${room.presence_sensor ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:${room.pir_presence === false ? "color-mix(in srgb,#ef5350 15%,transparent)" : room.pir_presence === true ? "color-mix(in srgb,#66bb6a 15%,transparent)" : "color-mix(in srgb,#78909c 15%,transparent)"};color:var(--primary-text-color)" title="PIR: ${ihcEsc(room.presence_sensor)}">${room.pir_presence === false ? "🚶 Niemand da" : room.pir_presence === true ? "🏃 Bewegung" : "👁 PIR konfiguriert"}</span>` : ""}
        ${room.source === "pir_absence" ? `<span style="font-size:11px;padding:2px 7px;border-radius:8px;background:color-mix(in srgb,#ef5350 25%,transparent);color:var(--primary-text-color)" title="Abwesend-Temperatur wegen PIR-Abwesenheit aktiv">🚶 PIR abwesend</span>` : ""}
      </div>
      <div class="ask-row">
        ${[["why", "💬 Warum diese Temperatur?"], ["when", "⏱ Wann wird es warm?"],
           ["consumption", "⚡ Wie viel verbraucht?"], ["problems", "✅ Alles in Ordnung?"]].map(([t, l]) =>
          `<button class="set-chip" data-ask-topic="${ihcEsc(t)}" data-ask-room="${ihcEsc(room.room_id)}" data-ask-room-name="${ihcEsc(room.name)}">${ihcEsc(l)}</button>`).join("")}
      </div>
      <div class="tabs" style="margin-bottom:16px">
        <div class="tab ${tab === "schedule" ? "active" : ""}" data-subtab="schedule">📅 Zeitplan</div>
        <div class="tab ${tab === "calendar" ? "active" : ""}" data-subtab="calendar">🗓️ Wochenansicht</div>
        <div class="tab ${tab === "history" ? "active" : ""}" data-subtab="history">📈 Verlauf</div>
        <div class="tab ${tab === "settings" ? "active" : ""}" data-subtab="settings">⚙️ Einstellungen</div>
      </div>
      <div id="room-detail-content"></div>`;

    this._bindAskButtons(content.querySelector(".ask-row"));
    content.querySelector("#back-to-rooms").addEventListener("click", () => {
      if (!this._confirmLeaveRoom()) return;
      this._selectedRoom = null;
      this._renderRooms(content);
    });
    content.querySelectorAll("[data-subtab]").forEach(t => {
      t.addEventListener("click", () => {
        // the week-plan buffer survives a sub-tab switch, form fields don't
        if (t.dataset.subtab !== tab && !this._confirmLeaveRoom({ keepSchedule: true })) return;
        this._selectedRoomTab = t.dataset.subtab;
        this._renderRoomDetail(room, content);
      });
    });

    const detailContent = content.querySelector("#room-detail-content");
    if (tab === "schedule") this._renderRoomScheduleInline(room, detailContent);
    else if (tab === "history") this._renderRoomHistory(room, detailContent);
    else if (tab === "settings") this._renderRoomDetailSettings(room, detailContent, content);
    else this._renderRoomCalendarInline(room, detailContent);
  }

  // v3.0.0 – Fußbodenheizung (Beta): heating type, actuators, floor probe, live status
  _renderFloorHeatingSettings(room) {
    const isFloor = room.heating_type === "floor";
    const acts = (room.floor_actuators || []).length ? room.floor_actuators : [""];
    const DOMAINS = "switch,valve,input_boolean";
    const rows = acts.map((e, i) => `
      <div class="entity-row">
        <input type="text" class="form-input" value="${ihcEsc(e)}" placeholder="switch.fbh_bad (optional)"
          data-ep-domains="${ihcEsc(DOMAINS)}" autocomplete="off">
        ${i === 0
          ? `<button class="btn btn-secondary btn-icon add-entity" data-list="rs-floor-list" data-ep-domains="${ihcEsc(DOMAINS)}">+</button>`
          : `<button class="btn btn-danger btn-icon remove-entity">✕</button>`}
      </div>`).join("");
    const live = isFloor && (room.floor_actuators || []).length;
    const duty = room.floor_duty;
    const status = live ? `
      <div class="floor-status ${room.floor_protect_active ? "floor-protect" : ""}">
        ${room.floor_protect_active
          ? `<span>🧱 Estrich-Schutz: Heizung zu, bis der Fühler 1 K unter der Grenze ist</span>`
          : `<span>${room.floor_on ? "♨️ Stellantrieb offen" : "⏸ Stellantrieb zu"}</span>`}
        ${duty != null && !room.floor_protect_active ? `<span class="floor-sep">·</span><span>Wärmeanteil </span><span>${ihcEsc(Math.round(duty))} %</span>` : ""}
        ${room.floor_temp != null ? `<span class="floor-sep">·</span><span>Fühler </span><span>${ihcEsc(Number(room.floor_temp).toFixed(1))} °C</span>` : ""}
      </div>` : "";
    const autoProbe = room.floor_temp_entity && !room.floor_temp_sensor
      ? `<span class="form-hint"><span>Gefunden: </span><span>${this._esc(this._friendly(room.floor_temp_entity))}</span></span>` : "";
    return `
      <details class="modal-collapsible" ${isFloor ? "open" : ""}>
        <summary class="modal-section-title">♨️ Heizkörper oder Fußbodenheizung</summary>
        <div class="form-group">
          <label class="form-label">Wie wird das Zimmer beheizt?</label>
          <select class="form-select" id="rs-heating-type">
            <option value="radiator" ${isFloor ? "" : "selected"}>Heizkörper</option>
            <option value="floor" ${isFloor ? "selected" : ""}>Fußbodenheizung (Beta)</option>
          </select>
        </div>
        <div id="rs-floor-block" ${isFloor ? "" : "hidden"}>
          <div class="form-hint" style="margin-bottom:8px">Ein Estrich braucht Stunden zum Aufheizen. IHC öffnet die Stellantriebe deshalb im Takt – so lange, wie das Zimmer Wärme braucht – und senkt höchstens 2 K ab. Thermostate der Fußbodenheizung trägst du oben unter „Thermostate / TRVs“ ein.</div>
          ${status}
          <label class="form-label">Stellantriebe (Schalter oder Ventile)</label>
          <div class="entity-list" id="rs-floor-list">${rows}</div>
          <div class="settings-grid" style="margin-top:8px">
            <div class="settings-item">
              <label>Bodenfühler (optional)</label>
              <input type="text" class="form-input" id="rs-floor-sensor" value="${ihcEsc(room.floor_temp_sensor || "")}"
                placeholder="sensor.bad_boden" data-ep-domains="sensor" autocomplete="off">
              <span class="form-hint">Boden- oder Vorlauffühler der Fußbodenheizung. Leer: der Bodenfühler des Thermostats, falls vorhanden.</span>
              ${autoProbe}
            </div>
            <div class="settings-item">
              <label>Estrich-Schutz: Grenze (°C)</label>
              <input type="number" class="form-input" id="rs-floor-max" value="${ihcEsc(room.floor_max_temp ?? 29)}" min="0" max="60" step="0.5">
              <span class="form-hint">Boden 29 °C, Bad 33 °C, Anlegefühler am Vorlauf 45 °C. 0 = aus. Ersetzt nicht den Sicherheits-Temperaturbegrenzer der Anlage.</span>
            </div>
            <div class="settings-item expert-only ${(room.floor_cycle_minutes ?? 20) !== 20 ? "in-use" : ""}">
              <label>Takt (min)</label>
              <input type="number" class="form-input" id="rs-floor-cycle" value="${ihcEsc(room.floor_cycle_minutes ?? 20)}" min="10" max="60" step="5">
              <span class="form-hint">So lang ist ein Schaltzyklus. Kürzere Pulse als 4 min sammelt IHC für den nächsten Takt.</span>
            </div>
            <div class="settings-item expert-only ${room.floor_actuator_inverted ? "in-use" : ""}">
              <label class="toggle-label"><input type="checkbox" id="rs-floor-inverted" ${room.floor_actuator_inverted ? "checked" : ""}> Stellantriebe stromlos offen</label>
              <span class="form-hint">Nur für NO-Antriebe: Einschalten schließt sie. Die meisten Antriebe sind stromlos geschlossen.</span>
            </div>
          </div>
        </div>
      </details>`;
  }

  _renderRoomDetailSettings(room, container, fullContent) {
    const valveRows = room.valve_entities && room.valve_entities.length > 0
      ? room.valve_entities.map((e, i) => `
          <div class="entity-row">
            <input type="text" class="form-input" value="${ihcEsc(e)}"
              data-ep-domains="climate" autocomplete="off" placeholder="climate.entity">
            ${i === 0
              ? `<button class="btn btn-secondary btn-icon add-entity" data-list="rs-valve-list" data-ep-domains="climate">+</button>`
              : `<button class="btn btn-danger btn-icon remove-entity">✕</button>`}
          </div>`).join("")
      : `<div class="entity-row">
           <input type="text" class="form-input" placeholder="climate.entity (optional)"
             data-ep-domains="climate" autocomplete="off">
           <button class="btn btn-secondary btn-icon add-entity" data-list="rs-valve-list" data-ep-domains="climate">+</button>
         </div>`;

    const windowRows = room.window_sensors && room.window_sensors.length > 0
      ? room.window_sensors.map((e, i) => `
          <div class="entity-row">
            <input type="text" class="form-input" value="${ihcEsc(e)}"
              data-ep-domains="binary_sensor" autocomplete="off" placeholder="binary_sensor.fenster">
            ${i === 0
              ? `<button class="btn btn-secondary btn-icon add-entity" data-list="rs-window-list" data-ep-domains="binary_sensor">+</button>`
              : `<button class="btn btn-danger btn-icon remove-entity">✕</button>`}
          </div>`).join("")
      : `<div class="entity-row">
           <input type="text" class="form-input" placeholder="binary_sensor.fenster (optional)"
             data-ep-domains="binary_sensor" autocomplete="off">
           <button class="btn btn-secondary btn-icon add-entity" data-list="rs-window-list" data-ep-domains="binary_sensor">+</button>
         </div>`;

    const ROOM_MODES_SELECT = ["auto","comfort","eco","sleep","away","off","manual"].map(m =>
      `<option value="${ihcEsc(m)}" ${room.room_mode === m ? "selected" : ""}>${ihcEsc(MODE_ICONS[m] || "")} ${ihcEsc(MODE_LABELS[m] || m)}</option>`
    ).join("");

    container.innerHTML = `
      ${this._renderRoomCapabilities(room)}
      <div class="card" style="margin-bottom:12px">
        <div class="card-title">⚙️ Einstellungen – ${this._esc(room.name)}</div>
        <div class="simple-hint">🧩 Einfache Ansicht: nur die wichtigsten Einstellungen. Alles Weitere (Kalibrierung, Rollladen, Kaskade …) über <b>🛠️ Experte</b> oben rechts.</div>

        <div class="form-group">
          <label class="form-label">Zimmer-Modus</label>
          <select class="form-select" id="rs-mode">${ROOM_MODES_SELECT}</select>
        </div>

        <div class="form-group">
          <label class="form-label">Temperatursensor</label>
          <input type="text" class="form-input full" id="rs-sensor"
            value="${ihcEsc(room.temp_sensor || '')}" placeholder="sensor.temp"
            data-ep-domains="sensor" autocomplete="off">
        </div>

        <details class="modal-collapsible expert-only" ${room.temp_sensors && room.temp_sensors.length > 0 ? "open" : ""}>
          <summary class="modal-section-title">🌡️ Zusätzliche Temperatursensoren <span style="font-weight:400;font-size:10px">(optional, pro Raumteil)</span></summary>
          <div id="rs-temp-sensors-list">
            ${this._renderTempSensorRows(room.temp_sensors || [], "rs-add-ts")}
          </div>
          <span class="form-hint">Werden mit dem Temperatursensor oben zu einem gewichteten Mittelwert kombiniert. Mit Belegungs-Entity zählt der Sensor im gerade genutzten Bereich stärker.</span>
        </details>

        <details class="modal-collapsible" open>
          <summary class="modal-section-title">🔥 Thermostate / TRVs</summary>
          <div class="entity-list" id="rs-valve-list">${valveRows}</div>
          ${this._renderTrvCapabilities(room)}
        </details>

        ${this._renderFloorHeatingSettings(room)}

        <details class="modal-collapsible">
          <summary class="modal-section-title">🪟 Fenstersensoren</summary>
          <div class="entity-list" id="rs-window-list">${windowRows}</div>
          <div class="settings-grid" style="margin-top:8px">
            <div class="settings-item">
              <label>Reaktionszeit (s)</label>
              <input type="number" class="form-input" id="rs-window-reaction-time"
                value="${ihcEsc(room.window_reaction_time ?? 30)}" step="5" min="0" max="300">
            </div>
            <div class="settings-item">
              <label>Wiederaufnahme nach Schließen (s)</label>
              <input type="number" class="form-input" id="rs-window-close-delay"
                value="${ihcEsc(room.window_close_delay ?? 0)}" step="5" min="0" max="600">
            </div>
            <div class="settings-item">
              <label>Sollwert nach Fenster schließen</label>
              <select class="form-select" id="rs-window-restore-mode">
                <option value="schedule" ${(room.window_restore_mode || 'schedule') === 'schedule' ? 'selected' : ''}>Zeitplan (Standard)</option>
                <option value="previous" ${room.window_restore_mode === 'previous' ? 'selected' : ''}>Vorherigen Sollwert wiederherstellen</option>
              </select>
              <span class="form-hint">„Vorherig" merkt sich den Sollwert vor dem Öffnen</span>
            </div>
            <div class="settings-item">
              <label>Fenster gekippt</label>
              <select class="form-select" id="rs-window-tilt-mode">
                <option value="open" ${(room.window_tilt_mode || "open") === "open" ? "selected" : ""}>Wie offen (Heizung aus)</option>
                <option value="reduce" ${room.window_tilt_mode === "reduce" ? "selected" : ""}>Temperatur absenken</option>
                <option value="ignore" ${room.window_tilt_mode === "ignore" ? "selected" : ""}>Ignorieren (wie zu)</option>
              </select>
              <span class="form-hint">Nur für Sensoren, die Kippen melden (z. B. Fenstergriff-Sensoren)</span>
            </div>
            <div class="settings-item">
              <label>Absenkung bei gekipptem Fenster (°C)</label>
              <input type="number" class="form-input" id="rs-window-tilt-offset"
                value="${ihcEsc(room.window_tilt_offset ?? 3)}" step="0.5" min="0.5" max="8">
            </div>
            <div class="settings-item">
              <label>Länger gekippt zählt als offen (min)</label>
              <input type="number" class="form-input" id="rs-window-tilt-open-after"
                value="${ihcEsc(room.window_tilt_open_after_minutes ?? 0)}" step="5" min="0" max="240">
              <span class="form-hint">0 = aus. Dauerkippen ist der größte Energiefresser</span>
            </div>
          </div>
        </details>

        <details class="modal-collapsible expert-only"${(room.window_cascade_rooms && room.window_cascade_rooms.length > 0) ? ' open' : ''}>
          <summary class="modal-section-title">🌊 Fenster-Kaskade</summary>
          <div style="font-size:12px;color:var(--secondary-text-color);margin-bottom:12px">
            Wenn dieses Zimmer zu lange gelüftet wird, senkt IHC automatisch die Heizung in anderen Räumen ab.
            Nützlich bei offenen Wohnungen wo Kaltluft in Nachbarzimmer zieht.
          </div>
          ${(() => {
            const allRooms = this._getRoomData();
            const otherRooms = Object.values(allRooms).filter(r => r.room_id !== room.room_id);
            const currentCascadeRooms = room.window_cascade_rooms || [];
            const roomCheckboxes = otherRooms.map(r => `
              <label style="display:flex;align-items:center;gap:8px;padding:4px 0;cursor:pointer">
                <input type="checkbox" class="cascade-room-check" value="${ihcEsc(r.room_id)}"
                  ${currentCascadeRooms.includes(r.room_id) ? 'checked' : ''}>
                <span style="font-size:13px">${this._esc(r.name)}</span>
              </label>`).join('');
            return `
              <div style="margin-bottom:12px">
                <label style="font-size:12px;font-weight:600;display:block;margin-bottom:6px">Betroffene Räume (werden abgesenkt):</label>
                <div style="padding:8px 12px;border-radius:8px;background:var(--secondary-background-color);max-height:180px;overflow-y:auto">
                  ${otherRooms.length > 0 ? roomCheckboxes : '<span style="font-size:12px;color:var(--secondary-text-color)">Keine anderen Räume vorhanden</span>'}
                </div>
              </div>`;
          })()}
          <div class="settings-grid">
            <div class="settings-item">
              <label>Verzögerung (min)</label>
              <input type="number" class="form-input" id="rs-cascade-delay"
                value="${ihcEsc(room.window_cascade_delay_minutes ?? 30)}" step="5" min="5" max="120">
              <span class="form-hint">Fenster muss mindestens so lange offen sein</span>
            </div>
            <div class="settings-item">
              <label>Absenkung (°C)</label>
              <input type="number" class="form-input" id="rs-cascade-offset"
                value="${(room.window_cascade_offset_cfg ?? 3.0).toFixed(1)}" step="0.5" min="0.5" max="10">
              <span class="form-hint">Zieltemperatur in anderen Räumen wird um diesen Wert reduziert</span>
            </div>
          </div>
          ${room.window_cascade_active ? `
          <div style="padding:8px 12px;border-radius:8px;background:color-mix(in srgb,#42a5f5 12%,transparent);font-size:12px;margin-top:8px">
            🌊 Dieser Raum wird gerade kaskadengesenkt durch: <strong>${this._esc(room.window_cascade_source || "?")}</strong>
            (–${ihcEsc(room.window_cascade_offset?.toFixed(1) ?? '?')} °C)
          </div>` : ''}
        </details>

        <details class="modal-collapsible" open>
          <summary class="modal-section-title">🌡️ Temperaturen</summary>
          <div class="settings-grid">
            <div class="settings-item">
              <label>😊 Wohlfühltemperatur (°C)</label>
              <input type="number" class="form-input" id="rs-comfort"
                value="${ihcEsc(room.comfort_temp ?? 21)}" step="0.5" min="15" max="30">
            </div>
            <div class="settings-item">
              <label>🚶 Wenn niemand da ist (°C)</label>
              <input type="number" class="form-input" id="rs-away-temp-room"
                value="${ihcEsc(room.away_temp_room ?? 16)}" step="0.5" min="10" max="22">
            </div>
            <div class="settings-item expert-only">
              <label>Eco Abzug (°C)</label>
              <input type="number" class="form-input" id="rs-eco-offset"
                value="${ihcEsc(room.eco_offset ?? 3)}" step="0.5" min="0" max="10">
            </div>
            <div class="settings-item expert-only">
              <label>Eco Maximum (°C)</label>
              <input type="number" class="form-input" id="rs-eco-max"
                value="${ihcEsc(room.eco_max_temp ?? 21)}" step="0.5" min="10" max="28">
            </div>
            <div class="settings-item expert-only">
              <label>Schlaf Abzug (°C)</label>
              <input type="number" class="form-input" id="rs-sleep-offset"
                value="${ihcEsc(room.sleep_offset ?? 4)}" step="0.5" min="0" max="10">
            </div>
            <div class="settings-item expert-only">
              <label>Schlaf Maximum (°C)</label>
              <input type="number" class="form-input" id="rs-sleep-max"
                value="${ihcEsc(room.sleep_max_temp ?? 19)}" step="0.5" min="10" max="25">
            </div>
            <div class="settings-item expert-only" style="grid-column:1/-1">
              <label>🌙 Schlaf-Temperaturprofil <span style="font-weight:400;font-size:10px">(optional – überschreibt Schlaf-Abzug wenn gesetzt)</span></label>
              <div id="rs-sleep-profile-list">
                ${(() => {
                  const points = (room.sleep_temp_profile && room.sleep_temp_profile.length > 0) ? room.sleep_temp_profile : [{ time: "22:00", temp: "" }];
                  return points.map((p, i) => `
                    <div class="entity-row sp-row">
                      <input type="time" class="form-input" style="max-width:110px" data-sp-field="time" value="${ihcEsc(p.time || '')}">
                      <input type="number" class="form-input" style="max-width:90px" data-sp-field="temp" placeholder="°C" step="0.5" min="5" max="30" value="${ihcEsc(p.temp ?? '')}">
                      ${i === 0
                        ? `<button class="btn btn-secondary btn-icon" id="rs-add-sp-point">+</button>`
                        : `<button class="btn btn-danger btn-icon remove-sp-point">✕</button>`}
                    </div>`).join("");
                })()}
              </div>
              <span class="form-hint">Uhrzeit · Temperatur – z.B. 22:00/19°C, 02:00/16°C, 06:00/18°C. Leer lassen für den festen Schlaf-Abzug oben.</span>
            </div>
            <div class="settings-item expert-only">
              <label>Abwesend Abzug (°C)</label>
              <input type="number" class="form-input" id="rs-away-offset"
                value="${ihcEsc(room.away_offset ?? 6)}" step="0.5" min="0" max="15">
            </div>
            <div class="settings-item expert-only">
              <label>Abwesend Maximum (°C)</label>
              <input type="number" class="form-input" id="rs-away-max"
                value="${ihcEsc(room.away_max_temp ?? 18)}" step="0.5" min="5" max="22">
            </div>
          </div>
          <span class="form-hint simple-only-hint">Sparen, Schlafen und Abwesend werden automatisch aus der Wohlfühltemperatur abgeleitet – im Expertenmodus einzeln einstellbar.</span>
        </details>

        <details class="modal-collapsible expert-only">
          <summary class="modal-section-title">📐 Erweitert & Grenzen</summary>
          <div class="settings-grid">
            <div class="settings-item">
              <label>Zimmer-Offset (°C)</label>
              <input type="number" class="form-input" id="rs-offset"
                value="${ihcEsc(room.room_offset ?? 0)}" step="0.5" min="-5" max="5">
            </div>
            <div class="settings-item">
              <label>Totband (°C)</label>
              <input type="number" class="form-input" id="rs-deadband"
                value="${ihcEsc(room.deadband ?? 0.5)}" step="0.1" min="0.1" max="2">
            </div>
            <div class="settings-item">
              <label>Absolute Mindesttemperatur (°C)</label>
              <input type="number" class="form-input" id="rs-absolute-min-temp"
                value="${ihcEsc(room.absolute_min_temp ?? 15)}" step="0.5" min="5" max="25">
            </div>
            <div class="settings-item">
              <label>HA Klimaregler – Min.-Temperatur (°C)</label>
              <input type="number" class="form-input" id="rs-min-temp"
                value="${ihcEsc(room.min_temp ?? 5)}" step="0.5" min="4" max="15">
              <span class="form-hint">Untergrenze des Temperatur-Schiebereglers im HA Climate-Baustein</span>
            </div>
            <div class="settings-item">
              <label>HA Klimaregler – Max.-Temperatur (°C)</label>
              <input type="number" class="form-input" id="rs-max-temp"
                value="${ihcEsc(room.max_temp ?? 30)}" step="0.5" min="20" max="35">
              <span class="form-hint">Obergrenze des Temperatur-Schiebereglers im HA Climate-Baustein</span>
            </div>
            <div class="settings-item">
              <label>Sensor-Kalibrierungsoffset (°C)</label>
              <input type="number" class="form-input" id="rs-temp-calibration"
                value="${ihcEsc(room.temp_calibration ?? 0)}" step="0.1" min="-5" max="5">
              <span class="form-hint">Korrigiert einen zu warm/kalt messenden Temperatursensor</span>
            </div>
            <div class="settings-item">
              <label>Zimmergröße (m²)</label>
              <input type="number" class="form-input" id="rs-room-qm"
                value="${ihcEsc(room.room_qm ?? 0)}" step="1" min="0" max="200">
            </div>
            <div class="settings-item">
              <label>Vorheizzeit (min, -1 = global)</label>
              <input type="number" class="form-input" id="rs-room-preheat"
                value="${ihcEsc(room.room_preheat_minutes ?? -1)}" step="1" min="-1" max="120">
            </div>
          </div>
        </details>

        <details class="modal-collapsible" ${room.humidity_sensor || room.co2_sensor ? "open" : ""}>
          <summary class="modal-section-title">🌬️ Lüftung &amp; Schimmelschutz</summary>
          <div class="settings-grid">
            <div class="settings-item">
              <label>Feuchtigkeitssensor</label>
              <input type="text" class="form-input" id="rs-humidity-sensor"
                value="${ihcEsc(room.humidity_sensor || '')}" placeholder="sensor.feuchte"
                data-ep-domains="sensor" autocomplete="off">
            </div>
            <div class="settings-item">
              <label>Schimmelschutz</label>
              <select class="form-select" id="rs-mold-protection">
                <option value="true" ${room.mold_protection_enabled !== false ? "selected" : ""}>Aktiviert</option>
                <option value="false" ${room.mold_protection_enabled === false ? "selected" : ""}>Deaktiviert</option>
              </select>
            </div>
            <div class="settings-item">
              <label>Schimmelschutz-Schwelle (%)</label>
              <input type="number" class="form-input" id="rs-mold-humidity-threshold"
                value="${ihcEsc(room.mold_humidity_threshold ?? 70)}" step="1" min="50" max="95">
            </div>
            <div class="settings-item">
              <label>CO₂-Sensor</label>
              <input type="text" class="form-input" id="rs-co2-sensor"
                value="${ihcEsc(room.co2_sensor || '')}" placeholder="sensor.co2"
                data-ep-domains="sensor" autocomplete="off">
            </div>
            <div class="settings-item">
              <label>CO₂ Gut-Schwelle (ppm)</label>
              <input type="number" class="form-input" id="rs-co2-threshold-good"
                value="${ihcEsc(room.co2_threshold_good ?? 800)}" step="50" min="400" max="1000">
            </div>
            <div class="settings-item">
              <label>CO₂ Lüften-Schwelle (ppm)</label>
              <input type="number" class="form-input" id="rs-co2-threshold-bad"
                value="${ihcEsc(room.co2_threshold_bad ?? 1200)}" step="50" min="800" max="2000">
            </div>
          </div>
        </details>

        <details class="modal-collapsible" ${room.dewpoint_guard_enabled || room.shower_detection_enabled ? "open" : ""}>
          <summary class="modal-section-title">🏠 Nebenraum-Modus (Bad, WC, Küche, Schlafzimmer)</summary>
          <div class="form-hint" style="margin-bottom:8px">Statt pauschal warm zu halten heizt IHC nur so viel, dass Fenster und Ecken trocken bleiben – an trockenen Tagen darf das Zimmer kühler sein. Braucht einen Feuchtigkeitssensor. „Nie kälter als“ ist die absolute Mindesttemperatur unter „Erweitert &amp; Grenzen“.</div>
          <div class="settings-grid">
            <div class="settings-item">
              <label class="toggle-label"><input type="checkbox" id="rs-dewpoint-guard" ${room.dewpoint_guard_enabled ? "checked" : ""}> Taupunkt-Wächter</label>
              <span class="form-hint">Ersetzt im Zimmer den pauschalen Schimmelschutz (+1 °C)</span>
            </div>
            <div class="settings-item">
              <label>Fensterart</label>
              <select class="form-select" id="rs-window-glazing">
                <option value="triple" ${room.window_glazing === "triple" ? "selected" : ""}>3-fach-Verglasung</option>
                <option value="double" ${(room.window_glazing || "double") === "double" ? "selected" : ""}>2-fach-Wärmeschutzglas (ab ca. 1995)</option>
                <option value="old_double" ${room.window_glazing === "old_double" ? "selected" : ""}>Alte 2-fach-Verglasung</option>
                <option value="single" ${room.window_glazing === "single" ? "selected" : ""}>Einfachglas</option>
              </select>
            </div>
            <div class="settings-item">
              <label class="toggle-label"><input type="checkbox" id="rs-dewpoint-skip-sleep" ${room.dewpoint_guard_skip_sleep !== false ? "checked" : ""}> Nicht nachheizen während der Schlafenszeit</label>
              <span class="form-hint">Nachts nur merken, morgens ans Lüften erinnern</span>
            </div>
            <div class="settings-item">
              <label class="toggle-label"><input type="checkbox" id="rs-dewpoint-ventilate-first" ${room.dewpoint_guard_ventilate_first !== false ? "checked" : ""}> Erst ans Lüften erinnern, dann heizen</label>
            </div>
            <div class="settings-item">
              <label class="toggle-label"><input type="checkbox" id="rs-shower-detection" ${room.shower_detection_enabled ? "checked" : ""}> Duscherkennung</label>
              <span class="form-hint">Steigt die Luftfeuchte schnell: Lüften-Hinweis, danach 30 min trocken heizen</span>
            </div>
          </div>
        </details>

        <details class="modal-collapsible" ${room.hkv_sensor || room.radiator_flow_sensor || room.radiator_return_sensor || (room.radiator_kw && room.radiator_kw !== 1.0) ? "open" : ""}>
          <summary class="modal-section-title">⚡ Heizkörper &amp; Verbrauch</summary>
          <div class="settings-grid">
            <div class="settings-item">
              <label>Heizkörper-Nennleistung (kW, alle zusammen)</label>
              <input type="number" class="form-input" id="rs-radiator-kw"
                value="${ihcEsc(room.radiator_kw ?? 1.0)}" step="0.05" min="0.1" max="10.0">
              <span class="form-hint">Steht auf dem Typenschild/Datenblatt (bei 75/65/20 °C). Unbekannt? Rechner rechts nutzen.</span>
            </div>
            <div class="settings-item">
              <label>🧮 Aus Größe schätzen</label>
              <div style="display:flex;gap:6px;flex-wrap:wrap">
                <select class="form-select" id="rs-rad-type" style="flex:1;min-width:80px" title="Typ: Anzahl Platten/Lamellen (auf der Seite zählen)">
                  ${[["10","Typ 10"],["11","Typ 11"],["20","Typ 20"],["21","Typ 21"],["22","Typ 22"],["33","Typ 33"]].map(([v,l]) => `<option value="${ihcEsc(v)}" ${v === "22" ? "selected" : ""}>${ihcEsc(l)}</option>`).join("")}
                </select>
                <input type="number" class="form-input" id="rs-rad-h" placeholder="Höhe mm" value="600" style="max-width:90px">
                <input type="number" class="form-input" id="rs-rad-l" placeholder="Länge mm" value="1000" style="max-width:90px">
                <button class="btn btn-secondary" id="rs-rad-calc" type="button">übernehmen</button>
              </div>
              <span class="form-hint">Typ 22 = 2 Platten + 2 Lamellenreihen (häufigster Heizkörper). Mehrere Heizkörper: Werte addieren.</span>
            </div>
            <div class="settings-item expert-only">
              <label>HKV-Sensor</label>
              <input type="text" class="form-input" id="rs-hkv-sensor"
                value="${ihcEsc(room.hkv_sensor || '')}" placeholder="sensor.hkv"
                data-ep-domains="sensor" autocomplete="off">
            </div>
            <div class="settings-item expert-only">
              <label>HKV-Faktor (kWh/Einheit)</label>
              <input type="number" class="form-input" id="rs-hkv-factor"
                value="${ihcEsc(room.hkv_factor ?? 0.083)}" step="0.001" min="0.001" max="1.0">
            </div>
            <div class="settings-item expert-only">
              <label>Vorlauf-Anlegefühler am Heizkörper</label>
              <input type="text" class="form-input" id="rs-rad-flow-sensor"
                value="${ihcEsc(room.radiator_flow_sensor || '')}" placeholder="sensor.heizkoerper_vorlauf"
                data-ep-domains="sensor" autocomplete="off">
              <span class="form-hint">Am Zulauf oben, direkt am Ventil. Mit Rücklauf misst IHC Spreizung und Wärmeabgabe.</span>
            </div>
            <div class="settings-item expert-only">
              <label>Rücklauf-Anlegefühler am Heizkörper</label>
              <input type="text" class="form-input" id="rs-rad-return-sensor"
                value="${ihcEsc(room.radiator_return_sensor || '')}" placeholder="sensor.heizkoerper_ruecklauf"
                data-ep-domains="sensor" autocomplete="off">
              <span class="form-hint">Am Ablauf unten (Rücklaufverschraubung). Sind Vor- und Rücklauf vertauscht, ignoriert IHC die Werte.</span>
            </div>
          </div>
        </details>

        <details class="modal-collapsible expert-only" ${room.room_presence_entities?.length ? "open" : ""}>
          <summary class="modal-section-title">👤 Anwesenheit</summary>
          <div class="settings-item">
            <input type="text" class="form-input full" id="rs-presence-entities"
              value="${(room.room_presence_entities || []).join(', ')}"
              placeholder="person.max, device_tracker.handy"
              data-ep-domains="person,device_tracker,input_boolean,binary_sensor" autocomplete="off">
            <span class="form-hint">Leer = immer anwesend</span>
          </div>
        </details>

        <details class="modal-collapsible" ${room.boost_default_duration !== 60 ? "open" : ""}>
          <summary class="modal-section-title">⚡ Boost</summary>
          <p style="margin:0 0 8px;font-size:0.85em;color:var(--secondary-text-color)">
            Aktiviert den nativen HA-Boost-Modus auf den TRVs des Zimmers für die gewünschte Dauer,
            oder eine feste Zieltemperatur wenn unten gesetzt.
          </p>
          <div class="settings-grid">
            <div class="settings-item">
              <label>Boost-Dauer (min)</label>
              <input type="number" class="form-input" id="rs-boost-dur"
                value="${ihcEsc(room.boost_default_duration ?? 60)}" min="5" max="480" step="5">
            </div>
            <div class="settings-item">
              <label>Boost-Zieltemperatur (°C)</label>
              <input type="number" class="form-input" id="rs-boost-temp"
                value="${ihcEsc(room.boost_temp ?? 0)}" min="0" max="30" step="0.5" placeholder="0 = Komfort-Temperatur">
              <span class="form-hint">0 = deaktiviert, nutzt stattdessen die Komfort-Temperatur.</span>
            </div>
          </div>
          <div class="form-row" style="gap:8px;margin-top:8px">
            <button class="btn btn-secondary" id="rs-boost-btn">⚡ Boost starten</button>
            ${room.boost_remaining > 0 ? `<button class="btn btn-danger" id="rs-boost-cancel-btn">✕ Boost beenden (${ihcEsc(room.boost_remaining)} min)</button>` : ""}
          </div>
        </details>

        <details class="modal-collapsible expert-only" ${(room.trv_temp_weight > 0 || room.trv_min_send_interval > 0 || (room.trv_temp_offset ?? -2) !== -2) ? "open" : ""}>
          <summary class="modal-section-title">🌡️ TRV-Sensor &amp; Kalibrierung</summary>
          <div class="settings-grid">
            <div class="settings-item">
              <label>TRV-Temperaturanteil (0–0.5)</label>
              <input type="number" class="form-input" id="rs-trv-temp-weight"
                value="${ihcEsc(room.trv_temp_weight ?? 0)}" min="0" max="0.5" step="0.05">
            </div>
            <div class="settings-item">
              <label>TRV-Temperaturkorrektur (°C)</label>
              <input type="number" class="form-input" id="rs-trv-temp-offset"
                value="${ihcEsc(room.trv_temp_offset ?? -2)}" min="-10" max="5" step="0.5">
              <span class="form-hint">−2 = automatisch: gleicht nur die Wärme des laufenden Heizkörpers aus. Jeder andere Wert gilt fest. Vorschlag aus Messungen: Analyse-Tab.</span>
            </div>
            <div class="settings-item">
              <label>🔋 Min. Sendeintervall (s)</label>
              <input type="number" class="form-input" id="rs-trv-min-send-interval"
                value="${ihcEsc(room.trv_min_send_interval ?? 0)}" min="0" max="1800" step="60">
            </div>
            ${(room.direct_valve_control || (room.trv_capabilities || []).some(c => c.valve_limit)) ? `
            <div class="settings-item">
              <label class="toggle-label"><input type="checkbox" id="rs-direct-valve" ${room.direct_valve_control ? "checked" : ""}> 🎚 Direkte Ventilsteuerung</label>
              <span class="form-hint">IHC gibt die Ventilöffnung aus der Regelabweichung vor (Thermostate mit einstellbarer Öffnung, z. B. Sonoff TRVZB)${room.valve_limit != null ? ` – gerade ${ihcEsc(room.valve_limit)} %` : ""}</span>
            </div>` : ""}
            <div class="settings-item" style="grid-column:1/-1">
              <label>Per-TRV-Kalibrierung (JSON)</label>
              <textarea class="form-input" id="rs-trv-calibrations" rows="3"
                placeholder='{"climate.trv_name": -2.0}'
                style="font-family:monospace;font-size:11px">${room.trv_calibrations ? ihcEsc(JSON.stringify(room.trv_calibrations, null, 0)) : ""}</textarea>
            </div>
          </div>
        </details>

        <details class="modal-collapsible expert-only" ${room.aggressive_mode_enabled ? "open" : ""}>
          <summary class="modal-section-title">⚡ Aggressiver Modus</summary>
          <div class="settings-grid">
            <div class="settings-item" style="grid-column:1/-1">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="rs-aggressive-mode" ${room.aggressive_mode_enabled ? "checked" : ""}>
                Aggressiver Modus aktivieren (für träge TRVs)
              </label>
            </div>
            <div class="settings-item">
              <label>Aktivierungsbereich (°C unter Soll)</label>
              <input type="number" class="form-input" id="rs-aggressive-range"
                value="${ihcEsc(room.aggressive_mode_range ?? 2)}" step="0.5" min="0.5" max="5">
            </div>
            <div class="settings-item">
              <label>Überhöhung (°C über Soll)</label>
              <input type="number" class="form-input" id="rs-aggressive-offset"
                value="${ihcEsc(room.aggressive_mode_offset ?? 3)}" step="0.5" min="0.5" max="8">
            </div>
          </div>
        </details>

        <details class="modal-collapsible expert-only" ${(room.window_open_temp > 0 || room.room_temp_threshold > 0) ? "open" : ""}>
          <summary class="modal-section-title">🌡️ Temperaturschwellen</summary>
          <div class="settings-grid">
            <div class="settings-item">
              <label>Mindesttemperatur-Schwelle (°C)</label>
              <input type="number" class="form-input" id="rs-room-temp-threshold"
                value="${ihcEsc(room.room_temp_threshold ?? 0)}" step="0.5" min="0" max="25" placeholder="0 = deaktiviert">
              <span class="form-hint">Heizt immer wenn Raumtemp darunter fällt (0 = deaktiviert)</span>
            </div>
            <div class="settings-item">
              <label>Fenster-Mindesttemperatur (°C)</label>
              <input type="number" class="form-input" id="rs-window-open-temp"
                value="${ihcEsc(room.window_open_temp ?? 0)}" step="0.5" min="0" max="22" placeholder="0 = Frostschutz">
              <span class="form-hint">Temperatur bei offenem Fenster (0 = Frostschutz 7°C)</span>
            </div>
            <div class="settings-item" style="grid-column:1/-1">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="rs-ignore-heating-period" ${room.ignore_heating_period ? "checked" : ""}>
                Heizperiode für dieses Zimmer ignorieren
              </label>
              <span class="form-hint">Zimmer heizt auch außerhalb der Heizperiode nach Zeitplan (z. B. Bad). Die Sommerautomatik gilt weiterhin.</span>
            </div>
          </div>
        </details>

        <details class="modal-collapsible" ${room.wakeup_enabled ? "open" : ""}>
          <summary class="modal-section-title">⏰ Warm aufwachen</summary>
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:8px">
            <input type="checkbox" id="rs-wakeup-enabled" ${room.wakeup_enabled ? "checked" : ""}>
            Zimmer ist warm, wenn der Handy-Wecker klingelt
          </label>
          <span class="form-hint">Nutzt den Wecker aus der Home-Assistant-App (sensor.*_next_alarm) – auch wenn er jeden Tag anders steht. Ideal für Schlafzimmer und Bad. Vor- und Nachlaufzeit unter Einstellungen → Komfort.</span>
        </details>

        <details class="modal-collapsible expert-only" ${room.presence_sensor ? "open" : ""}>
          <summary class="modal-section-title">👁 PIR-Sensor (Zimmerpräsenz)</summary>
          <div class="settings-grid">
            <div class="settings-item" style="grid-column:1/-1">
              <label>PIR-Sensor Entity</label>
              <input type="text" class="form-input full" id="rs-presence-sensor"
                value="${ihcEsc(room.presence_sensor || '')}" placeholder="binary_sensor.bewegung"
                data-ep-domains="binary_sensor" autocomplete="off">
              <span class="form-hint">Bewegungsmelder für Zimmer-Anwesenheit (optional)</span>
            </div>
            <div class="settings-item">
              <label>Einschaltverzögerung (s)</label>
              <input type="number" class="form-input" id="rs-presence-sensor-on-delay"
                value="${ihcEsc(room.presence_sensor_on_delay ?? 300)}" step="30" min="0" max="3600">
            </div>
            <div class="settings-item">
              <label>Ausschaltverzögerung (s)</label>
              <input type="number" class="form-input" id="rs-presence-sensor-off-delay"
                value="${ihcEsc(room.presence_sensor_off_delay ?? 300)}" step="30" min="0" max="3600">
            </div>
          </div>
        </details>

        <details class="modal-collapsible expert-only" ${(room.comfort_temp_entity || room.eco_temp_entity) ? "open" : ""}>
          <summary class="modal-section-title">🔗 Dynamische Sollwert-Entitäten</summary>
          <div class="settings-grid">
            <div class="settings-item" style="grid-column:1/-1">
              <label>Komfort-Sollwert Entity</label>
              <input type="text" class="form-input full" id="rs-comfort-temp-entity"
                value="${ihcEsc(room.comfort_temp_entity || '')}" placeholder="input_number.komfort_soll"
                data-ep-domains="input_number,sensor" autocomplete="off">
              <span class="form-hint">input_number.* oder sensor.* für dynamischen Komfort-Sollwert</span>
            </div>
            <div class="settings-item" style="grid-column:1/-1">
              <label>Eco-Sollwert Entity</label>
              <input type="text" class="form-input full" id="rs-eco-temp-entity"
                value="${ihcEsc(room.eco_temp_entity || '')}" placeholder="input_number.eco_soll"
                data-ep-domains="input_number,sensor" autocomplete="off">
              <span class="form-hint">input_number.* oder sensor.* für dynamischen Eco-Sollwert</span>
            </div>
          </div>
        </details>

        <details class="modal-collapsible expert-only" ${(room.comfort_extend_entries?.length > 0 || room.comfort_extend_entity) ? "open" : ""}>
          <summary class="modal-section-title">⏱️ Komfort-Verlängerung
            ${room.comfort_extend_active ? '<span style="color:#43a047;font-size:11px;margin-left:6px">● aktiv</span>' : ''}
          </summary>
          <div style="font-size:12px;color:var(--secondary-text-color);margin-bottom:8px">
            Heizung bleibt im Komfortmodus solange eine der folgenden Bedingungen zutrifft.
          </div>

          ${(() => {
            // Live status of each configured entry (like HA schedule status)
            const entries = (room.comfort_extend_entries && room.comfort_extend_entries.length > 0)
              ? room.comfort_extend_entries
              : (room.comfort_extend_entity ? [{entity: room.comfort_extend_entity, state: room.comfort_extend_state || "on"}] : []);
            if (entries.length === 0) return "";
            const statusRows = entries.map(entry => {
              if (!entry.entity) return "";
              const entityState = this._hass?.states[entry.entity];
              const currentState = entityState?.state ?? "?";
              const isActive = currentState === (entry.state || "on");
              const dot = isActive
                ? `<span style="color:#66bb6a;font-weight:700">● AN</span>`
                : `<span style="color:#9e9e9e">● AUS</span>`;
              const badge = isActive
                ? `<span style="background:#1b5e20;color:#a5d6a7;font-size:10px;padding:2px 6px;border-radius:10px;font-weight:700;margin-left:6px">▶ AKTIV</span>`
                : "";
              return `
                <div style="padding:6px 10px;border-radius:8px;margin-bottom:4px;
                  background:${isActive ? "rgba(27,94,32,0.15)" : "var(--secondary-background-color)"};
                  border:1px solid ${isActive ? "#388e3c" : "var(--divider-color)"}">
                  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                    ${dot}
                    <span style="font-size:12px;font-weight:600;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${this._esc(entry.entity)}</span>
                    <span style="font-size:11px;color:var(--secondary-text-color)">= ${this._esc(entry.state || "on")}</span>
                    <span style="font-size:11px;opacity:.6">(ist: ${this._esc(currentState)})</span>
                    ${badge}
                  </div>
                </div>`;
            }).filter(Boolean).join("");
            return statusRows ? `<div style="margin-bottom:10px">${statusRows}</div>` : "";
          })()}

          <div style="font-size:12px;color:var(--secondary-text-color);margin-bottom:6px">
            Konfiguration: entity_id · zustand (z.B. <code>media_player.tv · playing</code>)
          </div>
          <div id="rs-comfort-extend-list">
            ${(() => {
              const entries = (room.comfort_extend_entries && room.comfort_extend_entries.length > 0)
                ? room.comfort_extend_entries
                : (room.comfort_extend_entity ? [{entity: room.comfort_extend_entity, state: room.comfort_extend_state || "on"}] : []);
              if (entries.length > 0) {
                return entries.map((entry, i) => `
                  <div class="entity-row comfort-extend-row">
                    <input type="text" class="form-input" placeholder="entity_id"
                      value="${ihcEsc(entry.entity || '')}" autocomplete="off" data-ce-field="entity"
                      data-ep-domains="media_player,switch,binary_sensor,input_boolean,person,device_tracker">
                    <input type="text" class="form-input" style="max-width:100px" placeholder="zustand"
                      value="${ihcEsc(entry.state || 'on')}" autocomplete="off" data-ce-field="state">
                    ${i === 0
                      ? `<button class="btn btn-secondary btn-icon" id="rs-add-comfort-extend">+</button>`
                      : `<button class="btn btn-danger btn-icon remove-comfort-extend">✕</button>`}
                  </div>`).join("");
              } else {
                return `
                  <div class="entity-row comfort-extend-row">
                    <input type="text" class="form-input" placeholder="entity_id" value="" autocomplete="off" data-ce-field="entity"
                      data-ep-domains="media_player,switch,binary_sensor,input_boolean,person,device_tracker">
                    <input type="text" class="form-input" style="max-width:100px" placeholder="on" value="on" autocomplete="off" data-ce-field="state">
                    <button class="btn btn-secondary btn-icon" id="rs-add-comfort-extend">+</button>
                  </div>`;
              }
            })()}
          </div>
          <span class="form-hint">Optional. Beispiel: media_player.wohnzimmer / playing · binary_sensor.jemand_zuhause / on</span>
        </details>

        <details class="modal-collapsible" ${room.solar_passive_heat || room.solar_passive_cool ? "open" : ""}>
          <summary class="modal-section-title">🪟 Rollläden automatisch steuern
            ${room.solar_cover_active ? `<span class="badge" style="background:#f9a825;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">${this._esc(({ night_insulation: "🌙 nachts zu (Wärmedämmung)", evening_privacy: "🌙 Privatsphäre", morning_hold: "🌅 zu, bis die Sonne kommt", glare: "📺 Blendschutz", shade: "😎 Beschattung (zu warm)", solar_gain: "☀️ offen – Sonnenwärme", daylight: "🔆 offen – Tageslicht", weather_protection: "🌬️ Sturm-/Regenschutz", wind_hold: "🌬️ Wind – bleibt, wie er ist" }[room.solar_cover_reason]) || "Aktiv")} · ${ihcEsc(room.solar_cover_position)}%</span>` : ""}
            ${room.solar_cover_overridden ? `<span class="badge" style="background:#9e9e9e;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">✋ von Hand verstellt – IHC wartet</span>` : ""}
          </summary>
          <div style="font-size:12px;color:var(--secondary-text-color);margin:8px 0 12px">
            Wie bei Loxone: in der Heizsaison nachts zu (spart Wärme), morgens zu bis die Sonne auf die Fassade
            kommt, dann Sonnenwärme nutzen – beschattet wird erst, wenn das Zimmer wirklich zu warm wird. Im Sommer
            vorsorglich beschatten. Von Hand verstellte Rollläden lässt IHC eine Weile in Ruhe.
            Braucht die Rollläden und die Himmelsrichtung des Fensters.
          </div>
          <div class="settings-item" style="grid-column:1/-1;margin-bottom:10px">
            <label>Rolladen-Entitäten (mehrere möglich)</label>
            <div class="entity-list" id="rs-cover-list">
              ${(() => {
                const covers = (room.cover_entities && room.cover_entities.length > 0) ? room.cover_entities : [""];
                return covers.map((c, i) => `
                  <div class="entity-row">
                    <input type="text" class="form-input" value="${ihcEsc(c)}" placeholder="cover.wohnzimmer (optional)"
                      data-ep-domains="cover" autocomplete="off">
                    ${i === 0
                      ? `<button class="btn btn-secondary btn-icon add-entity" data-list="rs-cover-list" data-ep-domains="cover">+</button>`
                      : `<button class="btn btn-danger btn-icon remove-entity">✕</button>`}
                  </div>`).join("");
              })()}
            </div>
          </div>
          <div class="settings-grid">
            <div class="settings-item">
              <label>Fensterausrichtung</label>
              <select class="form-select" id="rs-window-orientation">
                <option value="" ${!room.window_orientation ? "selected" : ""}>– keine –</option>
                ${[["N", "Nord"], ["NE", "Nordost"], ["E", "Ost"], ["SE", "Südost"], ["S", "Süd"], ["SW", "Südwest"], ["W", "West"], ["NW", "Nordwest"]].map(([o, l]) =>
                  `<option value="${o}" ${room.window_orientation === o ? "selected" : ""}>${ihcEsc(l)}</option>`).join("")}
              </select>
            </div>
            <div class="settings-item">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                <input type="checkbox" id="rs-solar-passive-heat" ${room.solar_passive_heat ? "checked" : ""}>
                ☀️ Sonnenwärme nutzen + nachts dämmen
              </label>
            </div>
            <div class="settings-item">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                <input type="checkbox" id="rs-solar-passive-cool" ${room.solar_passive_cool ? "checked" : ""}>
                😎 Beschatten, wenn zu warm
              </label>
            </div>
            <div class="settings-item">
              <label>Lux-Sensor (optional)</label>
              <input type="text" class="form-input" id="rs-lux-sensor" value="${this._esc(room.lux_sensor || "")}"
                placeholder="sensor.wohnzimmer_helligkeit" data-ep-domains="sensor" autocomplete="off">
              <span class="form-hint">Verschärft den Sonnenwinkel-Check um eine Helligkeits-Hysterese.</span>
            </div>
            <div class="settings-item">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                <input type="checkbox" id="rs-solar-evening-privacy" ${room.solar_evening_privacy_enabled ? "checked" : ""}>
                🌙 Abendliche Privatsphäre-Schließung
              </label>
            </div>
            <div class="settings-item">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                <input type="checkbox" id="rs-solar-glare-protection" ${room.solar_glare_protection_enabled ? "checked" : ""}>
                📺 Blendschutz-Zone (TV/Bildschirm)
              </label>
            </div>
          </div>
        </details>

        <div class="btn-row" style="margin-top:16px">
          <span class="unsaved-chip" data-unsaved="settings" hidden>✏️ Nicht gespeichert</span>
          <button class="btn btn-primary" id="rs-save-btn">💾 Einstellungen speichern</button>
        </div>

        <details style="margin-top:24px;border:1px solid var(--error-color,#b00020);border-radius:8px;padding:0">
          <summary style="padding:12px 16px;cursor:pointer;font-weight:600;color:var(--error-color,#b00020);list-style:none;display:flex;align-items:center;gap:8px">
            🗑 Zimmer löschen
          </summary>
          <div style="padding:0 16px 16px">
            <p style="font-size:13px;color:var(--secondary-text-color);margin:12px 0 8px">
              Diese Aktion entfernt das Zimmer und alle zugehörigen Entitäten dauerhaft.<br>
              Gib zur Bestätigung den Zimmernamen ein:
              <strong>${this._esc(room.name)}</strong>
            </p>
            <input type="text" class="form-input" id="rs-delete-confirm-name"
              placeholder="Zimmernamen eingeben…" autocomplete="off"
              style="margin-bottom:10px">
            <button class="btn btn-danger" id="rs-delete-btn" disabled>Zimmer endgültig löschen</button>
          </div>
        </details>
      </div>`;

    // Bind entity list adders (re-uses the existing helper)
    container.querySelectorAll(".add-entity").forEach(btn => {
      btn.addEventListener("click", () => {
        const listId = btn.dataset.list;
        const list = container.querySelector(`#${listId}`);
        if (!list) return;
        const domains = btn.dataset.epDomains || "";
        const row = document.createElement("div");
        row.className = "entity-row";
        row.innerHTML = `
          <input type="text" class="form-input" placeholder="${ihcEsc(domains.split(",")[0])}.entity"
            data-ep-domains="${ihcEsc(domains)}" autocomplete="off">
          <button class="btn btn-danger btn-icon remove-entity">✕</button>`;
        list.appendChild(row);
        row.querySelector(".remove-entity").addEventListener("click", () => row.remove());
        if (domains) this._attachEntityPickers(row);
      });
    });
    container.querySelectorAll(".remove-entity").forEach(btn => {
      btn.addEventListener("click", () => btn.closest(".entity-row")?.remove());
    });

    // Comfort-extend list: add + remove buttons
    container.querySelector("#rs-add-comfort-extend")?.addEventListener("click", () => {
      const list = container.querySelector("#rs-comfort-extend-list");
      const row = document.createElement("div");
      row.className = "entity-row comfort-extend-row";
      row.innerHTML = `
        <input type="text" class="form-input" placeholder="entity_id" value="" autocomplete="off" data-ce-field="entity"
          data-ep-domains="media_player,switch,binary_sensor,input_boolean,person,device_tracker">
        <input type="text" class="form-input" style="max-width:100px" placeholder="on" value="on" autocomplete="off" data-ce-field="state">
        <button class="btn btn-danger btn-icon remove-comfort-extend">✕</button>`;
      list.appendChild(row);
      row.querySelector(".remove-comfort-extend").addEventListener("click", () => row.remove());
      this._attachEntityPickers(row);
    });
    container.querySelectorAll(".remove-comfort-extend").forEach(btn => {
      btn.addEventListener("click", () => btn.closest(".comfort-extend-row").remove());
    });

    // Boost buttons
    const boostBtn = container.querySelector("#rs-boost-btn");
    if (boostBtn) {
      boostBtn.addEventListener("click", () => {
        const dur = parseInt(container.querySelector("#rs-boost-dur")?.value, 10) || 60;
        this._callService("boost_room", { id: room.room_id, duration_minutes: dur });
        this._toast(`⚡ Boost ${dur} min für ${room.name}`);
      });
    }
    const boostCancelBtn = container.querySelector("#rs-boost-cancel-btn");
    if (boostCancelBtn) {
      boostCancelBtn.addEventListener("click", () => {
        this._callService("boost_room", { id: room.room_id, cancel: true });
        this._toast(`✓ Boost beendet`);
      });
    }

    // v2.6 – radiator size → rated output (same table as heat_output.py)
    container.querySelector("#rs-rad-calc")?.addEventListener("click", () => {
      const perM = { "10": 640, "11": 900, "20": 1050, "21": 1250, "22": 1650, "33": 2350 }[container.querySelector("#rs-rad-type").value];
      const h = parseFloat(container.querySelector("#rs-rad-h").value), l = parseFloat(container.querySelector("#rs-rad-l").value);
      if (!perM || !(h > 0) || !(l > 0)) { this._toast("⚠️ Höhe und Länge in mm eingeben"); return; }
      const kw = Math.round(perM * (l / 1000) * Math.pow(h / 600, 0.85) / 10) / 100;
      const input = container.querySelector("#rs-radiator-kw");
      const add = parseFloat(input.value) > 0 && parseFloat(input.value) !== 1 && confirm("Zu vorhandenem Wert addieren (mehrere Heizkörper)?");
      input.value = add ? (Math.round((parseFloat(input.value) + kw) * 100) / 100) : kw;
      this._toast(`≈ ${kw} kW – jetzt speichern`);
    });

    // v3.0.0 – remember unsaved edits (the delete confirmation is not a setting)
    const markSettings = e => { if (e.target.id !== "rs-delete-confirm-name") this._markRoomDirty("settings", room); };
    container.addEventListener("input", markSettings);
    container.addEventListener("change", markSettings);
    const heatingType = container.querySelector("#rs-heating-type");
    heatingType?.addEventListener("change", () => {
      const block = container.querySelector("#rs-floor-block");
      if (block) block.hidden = heatingType.value !== "floor";
    });
    container.addEventListener("click", e => {
      const b = e.target.closest("button");
      if (b && container.contains(b) && !["rs-save-btn", "rs-delete-btn"].includes(b.id)) this._markRoomDirty("settings", room);
    });

    // Save button
    container.querySelector("#rs-save-btn").addEventListener("click", async () => {
      const mode   = container.querySelector("#rs-mode").value;
      const valves  = [...container.querySelectorAll("#rs-valve-list input")].map(i => i.value.trim()).filter(Boolean);
      const windows = [...container.querySelectorAll("#rs-window-list input")].map(i => i.value.trim()).filter(Boolean);
      const covers  = [...container.querySelectorAll("#rs-cover-list input")].map(i => i.value.trim()).filter(Boolean);
      const floorActs = [...container.querySelectorAll("#rs-floor-list input")].map(i => i.value.trim()).filter(Boolean);
      const floorMax = parseFloat(container.querySelector("#rs-floor-max")?.value);
      const floorCycle = parseInt(container.querySelector("#rs-floor-cycle")?.value, 10);
      if (!(await this._callService("set_room_mode", { id: room.room_id, mode }))) return;
      const saved = await this._callService("update_room", {
        id: room.room_id,
        temp_sensor:              container.querySelector("#rs-sensor")?.value.trim() || "",
        temp_sensors:             this._collectTempSensorRows(container, "rs-temp-sensors-list"),
        valve_entity:             valves[0] || "",
        valve_entities:           valves,
        window_sensor:            windows[0] || "",
        window_sensors:           windows,
        room_ignore_heating_period: container.querySelector("#rs-ignore-heating-period")?.checked === true,
        wakeup_enabled:           container.querySelector("#rs-wakeup-enabled")?.checked === true,
        trv_external_sensor_sync: container.querySelector("#rs-external-sync")?.checked === true,
        comfort_temp:             parseFloat(container.querySelector("#rs-comfort")?.value),
        away_temp_room:           parseFloat(container.querySelector("#rs-away-temp-room")?.value) || 16.0,
        eco_offset:               parseFloat(container.querySelector("#rs-eco-offset")?.value),
        eco_max_temp:             parseFloat(container.querySelector("#rs-eco-max")?.value),
        sleep_offset:             parseFloat(container.querySelector("#rs-sleep-offset")?.value),
        sleep_max_temp:           parseFloat(container.querySelector("#rs-sleep-max")?.value),
        sleep_temp_profile: [...container.querySelectorAll("#rs-sleep-profile-list .sp-row")]
          .map(r => ({ time: r.querySelector('[data-sp-field="time"]')?.value || "", temp: parseFloat(r.querySelector('[data-sp-field="temp"]')?.value) }))
          .filter(p => p.time && !isNaN(p.temp)),
        away_offset:              parseFloat(container.querySelector("#rs-away-offset")?.value),
        away_max_temp:            parseFloat(container.querySelector("#rs-away-max")?.value),
        room_offset:              parseFloat(container.querySelector("#rs-offset")?.value),
        deadband:                 parseFloat(container.querySelector("#rs-deadband")?.value),
        absolute_min_temp:        parseFloat(container.querySelector("#rs-absolute-min-temp")?.value) || 15,
        min_temp:                 parseFloat(container.querySelector("#rs-min-temp")?.value) || 5,
        max_temp:                 parseFloat(container.querySelector("#rs-max-temp")?.value) || 30,
        temp_calibration:         parseFloat(container.querySelector("#rs-temp-calibration")?.value ?? "0") || 0,
        room_qm:                  parseFloat(container.querySelector("#rs-room-qm")?.value) || 0,
        room_preheat_minutes:     parseInt(container.querySelector("#rs-room-preheat")?.value ?? "-1", 10),
        window_reaction_time:     parseInt(container.querySelector("#rs-window-reaction-time")?.value, 10) || 30,
        window_close_delay:       parseInt(container.querySelector("#rs-window-close-delay")?.value, 10) || 0,
        humidity_sensor:          container.querySelector("#rs-humidity-sensor")?.value.trim() || "",
        mold_protection_enabled:  container.querySelector("#rs-mold-protection")?.value === "true",
        mold_humidity_threshold:  parseFloat(container.querySelector("#rs-mold-humidity-threshold")?.value) || 70,
        co2_sensor:               container.querySelector("#rs-co2-sensor")?.value.trim() || "",
        co2_threshold_good:       parseInt(container.querySelector("#rs-co2-threshold-good")?.value, 10) || 800,
        co2_threshold_bad:        parseInt(container.querySelector("#rs-co2-threshold-bad")?.value, 10) || 1200,
        radiator_kw:              parseFloat(container.querySelector("#rs-radiator-kw")?.value) || 1.0,
        hkv_sensor:               container.querySelector("#rs-hkv-sensor")?.value.trim() || "",
        radiator_flow_sensor:     container.querySelector("#rs-rad-flow-sensor")?.value.trim() || "",
        radiator_return_sensor:   container.querySelector("#rs-rad-return-sensor")?.value.trim() || "",
        hkv_factor:               parseFloat(container.querySelector("#rs-hkv-factor")?.value) || 0.083,
        room_presence_entities:   (container.querySelector("#rs-presence-entities")?.value || "")
                                    .split(",").map(s => s.trim()).filter(Boolean),
        boost_default_duration:   parseInt(container.querySelector("#rs-boost-dur")?.value, 10) || 60,
        boost_temp:               parseFloat(container.querySelector("#rs-boost-temp")?.value) || 0,
        trv_temp_weight:          parseFloat(container.querySelector("#rs-trv-temp-weight")?.value) || 0,
        trv_temp_offset:          parseFloat(container.querySelector("#rs-trv-temp-offset")?.value ?? "-2"),
        trv_min_send_interval:    parseInt(container.querySelector("#rs-trv-min-send-interval")?.value, 10) || 0,
        trv_calibrations:         (() => { try { const v = container.querySelector("#rs-trv-calibrations")?.value.trim(); return v ? JSON.parse(v) : {}; } catch { return {}; } })(),
        presence_sensor:          container.querySelector("#rs-presence-sensor")?.value.trim() || "",
        presence_sensor_on_delay: parseInt(container.querySelector("#rs-presence-sensor-on-delay")?.value, 10) || 0,
        presence_sensor_off_delay: parseInt(container.querySelector("#rs-presence-sensor-off-delay")?.value, 10) || 0,
        window_open_temp:         parseFloat(container.querySelector("#rs-window-open-temp")?.value) || 0,
        window_restore_mode:      container.querySelector("#rs-window-restore-mode")?.value || "schedule",
        window_tilt_mode:         container.querySelector("#rs-window-tilt-mode")?.value || "open",
        window_tilt_offset:       parseFloat(container.querySelector("#rs-window-tilt-offset")?.value) || 3,
        window_tilt_open_after_minutes: parseInt(container.querySelector("#rs-window-tilt-open-after")?.value, 10) || 0,
        dewpoint_guard_enabled:   !!container.querySelector("#rs-dewpoint-guard")?.checked,
        window_glazing:           container.querySelector("#rs-window-glazing")?.value || "double",
        dewpoint_guard_skip_sleep: container.querySelector("#rs-dewpoint-skip-sleep")?.checked !== false,
        dewpoint_guard_ventilate_first: container.querySelector("#rs-dewpoint-ventilate-first")?.checked !== false,
        shower_detection_enabled: !!container.querySelector("#rs-shower-detection")?.checked,
        ...(container.querySelector("#rs-direct-valve") ? { direct_valve_control: !!container.querySelector("#rs-direct-valve").checked } : {}),
        room_temp_threshold:      parseFloat(container.querySelector("#rs-room-temp-threshold")?.value) || 0,
        comfort_temp_entity:      container.querySelector("#rs-comfort-temp-entity")?.value.trim() || "",
        eco_temp_entity:          container.querySelector("#rs-eco-temp-entity")?.value.trim() || "",
        comfort_extend_entries: [...container.querySelectorAll("#rs-comfort-extend-list .comfort-extend-row")]
          .map(row => ({
            entity: row.querySelector('[data-ce-field="entity"]')?.value.trim() || "",
            state:  row.querySelector('[data-ce-field="state"]')?.value.trim()  || "on",
          }))
          .filter(e => e.entity),
        comfort_extend_entity: "",
        comfort_extend_state:  "on",
        cover_entities:           covers,
        window_orientation:       container.querySelector("#rs-window-orientation")?.value || "",
        solar_passive_heat:       container.querySelector("#rs-solar-passive-heat")?.checked === true,
        solar_passive_cool:       container.querySelector("#rs-solar-passive-cool")?.checked === true,
        lux_sensor:               container.querySelector("#rs-lux-sensor")?.value.trim() || "",
        solar_evening_privacy_enabled: container.querySelector("#rs-solar-evening-privacy")?.checked === true,
        solar_glare_protection_enabled: container.querySelector("#rs-solar-glare-protection")?.checked === true,
        aggressive_mode_enabled:  container.querySelector("#rs-aggressive-mode")?.checked === true,
        aggressive_mode_range:    parseFloat(container.querySelector("#rs-aggressive-range")?.value ?? "2") || 2.0,
        aggressive_mode_offset:   parseFloat(container.querySelector("#rs-aggressive-offset")?.value ?? "3") || 3.0,
        window_cascade_rooms:     [...container.querySelectorAll(".cascade-room-check:checked")].map(cb => cb.value),
        window_cascade_delay_minutes: parseInt(container.querySelector("#rs-cascade-delay")?.value, 10) || 30,
        window_cascade_offset:    parseFloat(container.querySelector("#rs-cascade-offset")?.value) || 3.0,
        heating_type:             container.querySelector("#rs-heating-type")?.value || "radiator",
        floor_actuators:          floorActs,
        floor_temp_sensor:        container.querySelector("#rs-floor-sensor")?.value.trim() || "",
        floor_max_temp:           isNaN(floorMax) ? (room.floor_max_temp ?? 29) : Math.max(0, Math.min(60, floorMax)),
        floor_cycle_minutes:      isNaN(floorCycle) ? (room.floor_cycle_minutes ?? 20) : Math.max(10, Math.min(60, floorCycle)),
        floor_actuator_inverted:  container.querySelector("#rs-floor-inverted")?.checked === true,
      });
      if (!saved) return;
      this._clearRoomDirty("settings");
      this._toast(`✓ ${room.name} gespeichert`);
    });

    // Delete confirmation: enable button only when name matches exactly
    const deleteNameInput = container.querySelector("#rs-delete-confirm-name");
    const deleteBtn = container.querySelector("#rs-delete-btn");
    if (deleteNameInput && deleteBtn) {
      deleteNameInput.addEventListener("input", () => {
        deleteBtn.disabled = deleteNameInput.value.trim() !== room.name;
      });
      deleteBtn.addEventListener("click", async () => {
        if (deleteNameInput.value.trim() !== room.name) return;
        await this._callService("remove_room", { id: room.room_id });
        this._selectedRoom = null;
        this._toast(`✓ Zimmer „${room.name}" gelöscht`);
        this._renderRooms(fullContent);
      });
    }

    // Activate the HA-style entity picker dropdown for every field tagged with
    // data-ep-domains above (valve/window lists, sensors, comfort/eco temp
    // entities, presence entities, comfort-extend, cover list) – was never
    // wired up here.
    this._attachEntityPickers(container);
    // Add/remove buttons for the sleep-temperature-profile point rows (shared
    // helper also used by the Add/Edit-Room modal).
    this._bindSleepProfileAdder("rs-sleep-profile-list", "rs-add-sp-point");
    this._bindTempSensorsAdder("rs-temp-sensors-list", "rs-add-ts");
  }

  _renderRoomScheduleInline(room, container) {
    const selId = room.entity_id;
    if (!this._editingSchedules[selId]) {
      const existing = room.schedules;
      if (Array.isArray(existing)) {
        // Respect whatever is saved – empty array means user cleared all schedules
        this._editingSchedules[selId] = JSON.parse(JSON.stringify(existing));
      } else {
        // Truly new room (schedules field absent) – add helpful defaults
        this._editingSchedules[selId] = [
          { days: ["mon","tue","wed","thu","fri"],
            periods: [{ start:"06:30", end:"08:00", mode:"comfort", temperature:22.0, offset:0.0 },
                      { start:"17:00", end:"22:00", mode:"comfort", temperature:22.0, offset:0.0 }] },
          { days: ["sat","sun"],
            periods: [{ start:"08:00", end:"23:00", mode:"comfort", temperature:22.0, offset:0.0 }] },
        ];
      }
    }
    // v3.0.0 – snapshot of the buffer as loaded: differs from the buffer = not saved yet
    this._schedBase = this._schedBase || {};
    this._schedOffEdit = this._schedOffEdit || {};
    if (this._schedBase[selId] === undefined) this._schedBase[selId] = JSON.stringify(this._editingSchedules[selId]);
    const schedules = this._editingSchedules[selId];
    // "Außerhalb der Heizzeiten" survives a re-render of the editor (adding a period etc.)
    const offMode = this._schedOffEdit[selId] ?? (room.ha_schedule_off_mode || "eco");

    const schedBlocks = schedules.map((sched, si) => {
      const schedName  = sched.name || "";
      const condType   = this._conditionTypeOf(sched);
      const condMet    = this._conditionMet(sched);
      const roleBadge  = !condType ? ""
        : `<span style="font-size:11px;padding:2px 8px;border-radius:10px;margin-left:8px;
             background:${condMet ? "rgba(76,175,80,.18)" : "var(--secondary-background-color)"};
             color:${condMet ? "#66bb6a" : "var(--secondary-text-color)"}">
             ${sched.condition_replace ? "🔀 Plan-Variante" : "➕ Zusatz"} · ${condMet ? "gilt gerade" : "gilt gerade nicht"}</span>`;
      const dayChips = DAY_KEYS.map((key, i) =>
        `<span class="day-chip ${sched.days.includes(key) ? "selected" : ""}"
              data-sched="${ihcEsc(si)}" data-day="${ihcEsc(key)}">${ihcEsc(DAYS[i])}</span>`
      ).join("");
      const PERIOD_MODES = [
        { value: "comfort", label: "☀️ Komfort" },
        { value: "eco",     label: "🌿 Eco" },
        { value: "sleep",   label: "🌙 Schlaf" },
        { value: "away",    label: "🚶 Abwesend" },
        { value: "manual",  label: "✏️ Manuell" },
      ];
      const periodRows = sched.periods.map((p, pi) => {
        const pMode = p.mode || "manual";
        const isManual = pMode === "manual";
        const modeOpts = PERIOD_MODES.map(m =>
          `<option value="${ihcEsc(m.value)}" ${pMode === m.value ? "selected" : ""}>${ihcEsc(m.label)}</option>`
        ).join("");
        return `
        <div class="period-row">
          <input type="time" class="form-input" value="${ihcEsc(p.start)}"
            data-sched="${ihcEsc(si)}" data-period="${ihcEsc(pi)}" data-field="start">
          <input type="time" class="form-input" value="${ihcEsc(p.end)}"
            data-sched="${ihcEsc(si)}" data-period="${ihcEsc(pi)}" data-field="end">
          <div style="display:flex;gap:4px;align-items:center">
            <select class="form-select" style="flex:1"
              data-sched="${ihcEsc(si)}" data-period="${ihcEsc(pi)}" data-field="mode">${modeOpts}</select>
            <input type="number" class="form-input period-temp-input" value="${ihcEsc(p.temperature ?? 21)}"
              step="0.5" min="10" max="30" placeholder="°C" style="width:60px;display:${isManual ? "block" : "none"}"
              data-sched="${ihcEsc(si)}" data-period="${ihcEsc(pi)}" data-field="temperature">
          </div>
          <input type="number" class="form-input" value="${ihcEsc(p.offset ?? 0)}"
            step="0.5" min="-3" max="3"
            data-sched="${ihcEsc(si)}" data-period="${ihcEsc(pi)}" data-field="offset" placeholder="±°C" title="Offset ±°C" style="width:100%">
          <button class="btn btn-danger btn-icon"
            data-action="del-period" data-sched="${ihcEsc(si)}" data-period="${ihcEsc(pi)}">✕</button>
        </div>`;
      }).join("");
      return `
        <div class="sched-block">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
            <strong style="font-size:14px">Gruppe ${ihcEsc(si + 1)}${roleBadge}</strong>
            <button class="btn btn-danger" style="font-size:12px;padding:4px 10px"
              data-action="del-sched" data-sched="${ihcEsc(si)}">Gruppe löschen</button>
          </div>
          <div style="margin-bottom:8px">
            <div class="form-label" style="margin-bottom:4px">Name (optional)</div>
            <input type="text" class="form-input" style="width:100%"
              placeholder="z.B. Normal, Kids da, Gäste…"
              data-sched="${ihcEsc(si)}" data-sched-field="name" value="${ihcEsc(schedName)}">
          </div>
          <div class="sched-cond" data-sched="${ihcEsc(si)}" style="margin-bottom:10px;padding:8px 10px;background:var(--secondary-background-color);border-radius:6px;border:1px solid var(--divider-color)">
            <div class="form-label" style="margin-bottom:6px">🔀 Wann gilt diese Gruppe?</div>
            ${this._conditionEditorHtml(sched, "Plan-Variante: ersetzt an ihren Tagen den normalen Plan (sonst ergänzt sie ihn)")}
          </div>
          <div style="margin-bottom:12px">
            <div class="form-label" style="margin-bottom:6px">Aktive Tage:</div>
            <div class="day-chips">${dayChips}</div>
          </div>
          <div class="period-header">
            <span>Von</span><span>Bis</span><span>Modus / Temp</span><span>Offset</span><span></span>
          </div>
          ${periodRows}
          <button class="btn btn-secondary" style="font-size:12px;margin-top:6px"
            data-action="add-period" data-sched="${ihcEsc(si)}">+ Zeitraum</button>
        </div>`;
    }).join("");

    // v2.8 – schedule suggestion from learned occupancy + copy schedule to rooms/groups
    const _sug = Array.isArray(room.schedule_suggestion) ? room.schedule_suggestion : null;
    const _dayNames = { mon: "Mo", tue: "Di", wed: "Mi", thu: "Do", fri: "Fr", sat: "Sa", sun: "So" };
    const _sugHtml = _sug ? `
      <div class="card" style="border-left:3px solid var(--primary-color)">
        <div class="card-title">💡 Zeitplan-Vorschlag aus der Belegung</div>
        <div class="form-hint" style="margin-bottom:6px">So wird dieses Zimmer laut Bewegungsmelder/Anwesenheit der letzten Wochen genutzt:</div>
        ${_sug.map(g => `<div style="font-size:13px;margin:2px 0"><strong>${ihcEsc(g.days.map(d => _dayNames[d] || d).join(", "))}</strong>: ${ihcEsc(g.periods.map(pp => pp.start + "–" + pp.end).join(", "))}</div>`).join("")}
        <div class="btn-row"><button class="btn btn-primary" id="apply-schedule-suggestion">✓ Vorschlag übernehmen</button></div>
      </div>` : "";
    const _otherRooms = Object.values(this._getRoomData()).filter(r => r.room_id && r.room_id !== room.room_id);
    const _groups = (this._getGlobal().groups || []);
    const _copyHtml = (_otherRooms.length || _groups.length) ? `
      <div class="card expert-only">
        <div class="card-title">📋 Zeitplan übertragen</div>
        <div class="settings-grid">
          <div class="settings-item">
            <label>Auf</label>
            <select class="form-select" id="copy-schedule-target">
              ${_groups.map(g => `<option value="group:${ihcEsc(g.group_id || g.id || "")}">👥 ${ihcEsc(g.group_name || g.name || "")}</option>`).join("")}
              ${_otherRooms.map(r => `<option value="room:${ihcEsc(r.room_id)}">${ihcEsc(r.name)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="form-hint">Überschreibt den Zeitplan des Ziels mit dem gespeicherten Zeitplan dieses Zimmers.</div>
        <div class="btn-row"><button class="btn btn-secondary" id="copy-schedule-btn">📋 Übertragen</button></div>
      </div>` : "";
    container.innerHTML = `${_sugHtml}${_copyHtml}
      <div class="card">
        <div class="info-box">
          <div>Wähle pro Zeitraum einen Modus (Komfort / Eco / Schlaf / Abwesend): Dann gilt die
          Temperatur dieses Zimmers, und IHC passt sie ans Wetter an. ✏️ Manuell = feste
          Gradzahl, ohne Wetteranpassung.</div>
          <div style="margin-top:6px">Eine Gruppe mit Bedingung (z. B. „Kids da“, Gäste, Kalender-Termin) gilt nur dann – als
          Plan-Variante ersetzt sie an ihren Tagen den normalen Plan.</div>
        </div>
        ${(room.ha_schedules || []).length ? `<div class="info-box" style="margin-top:8px;border-color:#e65100">
          ⚠️ Dieses Zimmer nutzt HA-Zeitpläne (unten). Solange welche eingetragen sind, wird dieser Wochenplan nicht verwendet.
        </div>` : ""}
        ${schedules.some(sc => (sc.periods || []).some(p => (p.mode || "manual") === "manual")) ? `<div class="form-hint" style="margin-top:8px">
          💡 Zeiträume mit ✏️ Manuell heizen auf eine feste Gradzahl. Mit einem Modus folgen sie der Wohlfühltemperatur und dem Wetter.
        </div>` : ""}
        <div class="form-group" style="margin-top:10px">
          <label class="form-label">🌙 Außerhalb der Heizzeiten</label>
          <select class="form-select" id="sched-off-mode" style="width:100%;max-width:100%">
            <option value="eco"   ${offMode === "eco"   ? "selected" : ""}>🌿 Eco-Temperatur</option>
            <option value="sleep" ${offMode === "sleep" ? "selected" : ""}>🌙 Schlaf-Temperatur</option>
            <option value="away"  ${offMode === "away"  ? "selected" : ""}>🚶 Abwesend-Temperatur</option>
          </select>
          <div class="form-hint">Gilt an Tagen, für die der Plan Zeiträume hat, zwischen den Zeiträumen. Tage ganz ohne Plan heizen auf die Wohlfühltemperatur.</div>
        </div>
        <div class="form-group" style="margin-top:10px">
          <label class="form-label">⚡ Vorlage übernehmen</label>
          <select class="form-select" id="sched-template" style="width:100%;max-width:100%">
            <option value="">– Vorlage wählen (ersetzt den Plan unten) –</option>
            ${SCHEDULE_TEMPLATES.map(t => `<option value="${ihcEsc(t.id)}">${ihcEsc(t.label)}</option>`).join("")}
          </select>
          <div class="form-hint">Danach nach Belieben anpassen und speichern.</div>
        </div>
        <div id="sched-editor">${schedBlocks || '<div style="color:var(--secondary-text-color);padding:8px">Noch kein Zeitplan – oben eine Vorlage wählen oder unten auf + Gruppe klicken.</div>'}</div>
        <div class="btn-row">
          <button class="btn btn-secondary" id="add-sched-btn">+ Gruppe hinzufügen</button>
          <span class="unsaved-chip" data-unsaved="sched" hidden>✏️ Nicht gespeichert</span>
          <button class="btn btn-primary" id="save-sched-btn">💾 Zeitpläne speichern</button>
        </div>
      </div>`;

    // repaint the "not saved" chips after every edit (handlers below run first). The editor
    // re-renders into the same container, so bind only once.
    if (!container._ihcUnsavedBound) {
      container._ihcUnsavedBound = true;
      for (const ev of ["input", "change", "click"]) {
        container.addEventListener(ev, () => requestAnimationFrame(() => this._paintRoomUnsaved()));
      }
    }
    container.querySelector("#sched-off-mode")?.addEventListener("change", e => {
      this._schedOffEdit[selId] = e.target.value;
    });

    container.querySelector("#apply-schedule-suggestion")?.addEventListener("click", async () => {
      if (!(await this._callService("apply_schedule_suggestion", { id: room.room_id }))) return;
      delete this._editingSchedules[room.entity_id];
      delete this._schedBase[room.entity_id];
      this._toast("✓ Zeitplan-Vorschlag übernommen");
    });
    container.querySelector("#copy-schedule-btn")?.addEventListener("click", async () => {
      const v = container.querySelector("#copy-schedule-target")?.value || "";
      const data = { source: room.room_id };
      if (v.startsWith("group:")) data.group_id = v.slice(6); else data.targets = [v.slice(5)];
      await this._callService("copy_schedule", data);
      this._toast("✓ Zeitplan übertragen");
    });

    container.querySelectorAll(".day-chip").forEach(chip => {
      chip.addEventListener("click", () => {
        const si = parseInt(chip.dataset.sched, 10);
        const day = chip.dataset.day;
        const sched = this._editingSchedules[selId][si];
        if (sched.days.includes(day)) sched.days = sched.days.filter(d => d !== day);
        else sched.days.push(day);
        chip.classList.toggle("selected", sched.days.includes(day));
      });
    });

    container.querySelectorAll("[data-field]").forEach(inp => {
      inp.addEventListener("change", () => {
        const si = parseInt(inp.dataset.sched, 10);
        const pi = parseInt(inp.dataset.period, 10);
        const field = inp.dataset.field;
        let val;
        if (field === "start" || field === "end" || field === "mode") {
          val = inp.value;
        } else {
          val = parseFloat(inp.value);
        }
        this._editingSchedules[selId][si].periods[pi][field] = val;

        // When mode changes: show/hide the manual temperature input
        if (field === "mode") {
          const row = inp.closest(".period-row");
          const tempInp = row?.querySelector(".period-temp-input");
          if (tempInp) tempInp.style.display = val === "manual" ? "block" : "none";
        }
      });
    });

    // Schedule-level fields (name)
    container.querySelectorAll("[data-sched-field]").forEach(inp => {
      inp.addEventListener("input", () => {
        const si = parseInt(inp.dataset.sched, 10);
        const field = inp.dataset.schedField;
        this._editingSchedules[selId][si][field] = inp.value.trim();
      });
    });
    // v3.0.0 – condition / plan variant per group
    container.querySelectorAll(".sched-cond").forEach(box => {
      const si = parseInt(box.dataset.sched, 10);
      this._bindConditionEditor(box, cond => this._applyCondition(this._editingSchedules[selId][si], cond));
    });

    container.querySelectorAll("[data-action='del-period']").forEach(btn => {
      btn.addEventListener("click", () => {
        const si = parseInt(btn.dataset.sched, 10);
        const pi = parseInt(btn.dataset.period, 10);
        this._editingSchedules[selId][si].periods.splice(pi, 1);
        this._renderRoomScheduleInline(room, container);
      });
    });

    container.querySelectorAll("[data-action='del-sched']").forEach(btn => {
      btn.addEventListener("click", () => {
        this._editingSchedules[selId].splice(parseInt(btn.dataset.sched, 10), 1);
        this._renderRoomScheduleInline(room, container);
      });
    });

    container.querySelectorAll("[data-action='add-period']").forEach(btn => {
      btn.addEventListener("click", () => {
        const si = parseInt(btn.dataset.sched, 10);
        this._editingSchedules[selId][si].periods.push(
          { start: "07:00", end: "09:00", mode: "comfort", temperature: 21.0, offset: 0.0 }
        );
        this._renderRoomScheduleInline(room, container);
      });
    });

    container.querySelector("#sched-template").addEventListener("change", e => {
      const tpl = SCHEDULE_TEMPLATES.find(t => t.id === e.target.value);
      if (!tpl) return;
      this._editingSchedules[selId] = JSON.parse(JSON.stringify(tpl.schedules));
      this._renderRoomScheduleInline(room, container);
      this._toast(`📋 Vorlage übernommen – jetzt „Zeitpläne speichern“ klicken`);
    });

    container.querySelector("#add-sched-btn").addEventListener("click", () => {
      this._editingSchedules[selId].push({ days: ["mon"], periods: [
        { start: "07:00", end: "09:00", mode: "comfort", temperature: 21.0, offset: 0.0 }
      ]});
      this._renderRoomScheduleInline(room, container);
    });

    container.querySelector("#save-sched-btn").addEventListener("click", async () => {
      const roomId = room.room_id;
      if (!roomId) { this._toast("Fehler: room_id fehlt"); return; }
      const saved = await this._callService("update_room", {
        id: roomId,
        schedules: this._editingSchedules[selId],
        ha_schedule_off_mode: container.querySelector("#sched-off-mode")?.value || "eco",
      });
      // keep the edits when saving failed - they used to be thrown away here
      if (!saved) return;
      // Clear buffer so next open re-reads from saved HA state
      delete this._editingSchedules[selId];
      delete this._schedBase[selId];
      delete this._schedOffEdit[selId];
      this._paintRoomUnsaved();
      this._toast(`✓ Zeitpläne für „${room.name}" gespeichert`);
    });

    // ── HA Schedules (schedule.* entities) ────────────────────────────────
    // Build live status HTML for configured HA schedules
    const haSchedsConfig = room.ha_schedules || [];
    const HA_MODE_LABELS = { comfort: "☀️ Komfort", eco: "🌿 Eco", sleep: "🌙 Schlaf", away: "🚶 Abwesend" };
    const activeSchedEntity = room.ha_schedule_entity || "";  // currently winning schedule entity
    const currentSource = room.source || "";

    const haStatusRows = haSchedsConfig.map(s => {
      const schedState = this._hass?.states[s.entity];
      const schedOn = schedState?.state === "on";
      const condEntity = s.condition_entity || "";
      const condRes = this._conditionMet(s);
      const condMet = condRes !== false;
      const isWinning = schedOn && condMet && s.entity === activeSchedEntity;
      const condState = condEntity ? this._hass?.states[condEntity]?.state : null;

      const schedDot = schedOn
        ? `<span style="color:#66bb6a;font-weight:700">● AN</span>`
        : `<span style="color:#9e9e9e">● AUS</span>`;
      const condBadge = condRes !== null
        ? `<span style="font-size:11px;color:${condMet ? "#66bb6a" : "#ef5350"}">${condMet ? "✅" : "❌"} <span>${this._esc(this._conditionLabel(s))}</span>${condState != null ? ` <span style="opacity:.6">(ist: ${this._esc(condState)})</span>` : ""}${s.condition_replace ? "<span> · 🔀 Plan-Variante</span>" : ""}</span>`
        : `<span style="font-size:11px;color:var(--secondary-text-color)">Immer aktiv</span>`;
      const winBadge = isWinning
        ? `<span style="background:#1b5e20;color:#a5d6a7;font-size:10px;padding:2px 6px;border-radius:10px;font-weight:700;margin-left:6px">▶ AKTIV</span>`
        : "";

      return `
        <div style="padding:8px 10px;border-radius:8px;margin-bottom:6px;
          background:${isWinning ? "rgba(27,94,32,0.15)" : "var(--secondary-background-color)"};
          border:1px solid ${isWinning ? "#388e3c" : "var(--divider-color)"}">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            ${schedDot}
            <span style="font-size:12px;font-weight:600;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${this._esc(s.entity)}</span>
            <span style="font-size:11px;color:var(--secondary-text-color);flex-shrink:0">${ihcEsc(HA_MODE_LABELS[s.mode] || s.mode)}</span>
            ${winBadge}
          </div>
          <div style="margin-top:4px">${condBadge}</div>
        </div>`;
    }).join("");

    const haStatusSection = haSchedsConfig.length > 0 ? `
      <div style="margin-bottom:14px">
        <div style="font-size:12px;font-weight:600;margin-bottom:8px">📡 Aktueller Status</div>
        ${haStatusRows}
        ${currentSource.startsWith("ha_schedule_") ? `
          <div style="font-size:11px;color:var(--secondary-text-color);padding:6px 10px;background:var(--secondary-background-color);border-radius:6px;margin-top:4px">
            ⏸ Kein Zeitplan aktiv → Fallback: <strong>${ihcEsc(HA_MODE_LABELS[room.ha_schedule_off_mode] || room.ha_schedule_off_mode)}</strong>
          </div>` : ""}
      </div>` : "";

    const haSchedCard = document.createElement("div");
    haSchedCard.className = "card";
    haSchedCard.style.marginTop = "16px";
    haSchedCard.innerHTML = `
      <div class="card-title">🏠 HA Zeitpläne (schedule.*)</div>
      <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 12px">
        Verbindet <strong>schedule.*</strong>-Helfer mit diesem Zimmer. Wenn aktiv, übernimmt IHC den
        gewählten Temperaturmodus. Erstellen: HA → Einstellungen → Helfer → Zeitplan.
      </p>
      ${haStatusSection}
      <div class="settings-item" style="margin-bottom:14px">
        <label style="font-weight:600">Außerhalb der Heizzeiten (kein HA-Zeitplan an)</label>
        <select class="form-select" id="rs-ha-sched-off-mode" style="margin-top:4px">
          <option value="eco"   ${(room.ha_schedule_off_mode || 'eco') === 'eco'   ? 'selected' : ''}>🌿 Eco-Temperatur</option>
          <option value="sleep" ${(room.ha_schedule_off_mode || 'eco') === 'sleep' ? 'selected' : ''}>🌙 Schlaf-Temperatur</option>
          <option value="away"  ${(room.ha_schedule_off_mode || 'eco') === 'away'  ? 'selected' : ''}>🚶 Abwesend-Temperatur</option>
        </select>
        <span class="form-hint">Modus wenn kein schedule.* gerade eingeschaltet ist</span>
      </div>
      <details style="margin-bottom:10px">
        <summary style="font-size:12px;font-weight:600;cursor:pointer;color:var(--secondary-text-color);padding:4px 0">
          ⚙️ Zeitpläne bearbeiten (${ihcEsc(haSchedsConfig.length)} konfiguriert)
        </summary>
        <div style="margin-top:10px">
          <div style="font-size:11px;color:var(--secondary-text-color);margin-bottom:6px">
            Entität (schedule.*) + Modus · darunter: wann dieser Zeitplan gilt
          </div>
          <div id="rs-ha-sched-list"></div>
          <div class="btn-row" style="margin-top:10px;flex-wrap:wrap;gap:6px">
            <button class="btn btn-secondary" id="rs-add-ha-sched">+ Zeitplan hinzufügen</button>
            <span class="unsaved-chip" data-unsaved="ha_sched" hidden>✏️ Nicht gespeichert</span>
            <button class="btn btn-primary"   id="rs-save-ha-sched">💾 HA Zeitpläne speichern</button>
          </div>
        </div>
      </details>`;
    container.appendChild(haSchedCard);

    // Pre-populate existing HA schedule rows
    const haSchedList = haSchedCard.querySelector("#rs-ha-sched-list");
    (room.ha_schedules || []).forEach(entry => haSchedList.appendChild(this._makeHaSchedRow(entry)));

    haSchedCard.querySelector("#rs-add-ha-sched").addEventListener("click", () =>
      haSchedList.appendChild(this._makeHaSchedRow()));
    const markHa = () => this._markRoomDirty("ha_sched", room);
    haSchedCard.addEventListener("input", markHa);
    haSchedCard.addEventListener("change", markHa);
    haSchedCard.addEventListener("click", e => {
      const b = e.target.closest("button");
      if (b && b.id !== "rs-save-ha-sched") markHa();
    });

    haSchedCard.querySelector("#rs-save-ha-sched").addEventListener("click", async () => {
      const ha_schedules = this._collectHaScheduleRows(haSchedCard);
      const ha_schedule_off_mode = haSchedCard.querySelector("#rs-ha-sched-off-mode").value;
      const saved = await this._callService("update_room", {
        id: room.room_id,
        ha_schedules,
        ha_schedule_off_mode,
      });
      if (!saved) return;
      this._clearRoomDirty("ha_sched");
      this._toast(`✓ HA Zeitpläne für „${room.name}" gespeichert`);
    });
    this._paintRoomUnsaved();   // e.g. back from the week view with an unsaved plan
  }

  // ── Week plan (v3.0.0) ───────────────────────────────────────────────────
  // One computation for the room's week view and the week plan of all rooms, with the
  // backend's rules (room_logic, stages 16–18): linked HA schedules replace the IHC plan,
  // plan variants replace the normal plan per day, an overnight period's tail belongs to the
  // day it started, gaps on a planned day = "Außerhalb der Heizzeiten", a day without any
  // plan = Wohlfühltemperatur. Room/system modes and short-lived boosts are not part of it.

  /** 7×24 cells (0 = Monday) of what the room's plan does each hour. sim = "Was wäre wenn"
   *  condition switches ({key: bool}, see _conditionKey). Cell kinds: "period" (a planned
   *  time: mode + temp), "off" (outside the heating times), "curve" (no plan that day →
   *  Wohlfühltemperatur), "unknown" (HA schedule whose times IHC cannot read).
   *  temp is null when the backend has not sent the room's temperatures yet. */
  _roomPlanGrid(room, sim = null) {
    const r1 = (v) => Math.round(v * 10) / 10;
    const lo = Number(room.min_temp ?? 5), hi = Number(room.max_temp ?? 30);
    const offset = Number(room.room_offset) || 0;
    const base = { comfort: room.comfort_temp_eff ?? room.comfort_temp, eco: room.eco_temp_eff,
                   sleep: room.sleep_temp_eff, away: room.away_temp_eff };
    // Same as the backend: preset (+ period offset) + room offset, within min/max of the room
    const tempOf = (mode, p = null) => {
      const b = mode === "manual" ? (p?.temperature ?? null) : base[mode];
      if (b == null || isNaN(b)) return null;
      return r1(Math.min(hi, Math.max(lo, Number(b) + (parseFloat(p?.offset) || 0) + offset)));
    };
    const offMode = room.ha_schedule_off_mode || "eco";
    const offCell = { kind: "off", mode: offMode, temp: tempOf(offMode) };
    const curveCell = { kind: "curve", mode: "comfort", temp: tempOf("comfort") };
    const span = (p) => {
      const [sh, sm] = String(p.start || "0:0").split(":").map(Number);
      const [eh, em] = String(p.end || "0:0").split(":").map(Number);
      return [sh * 60 + (sm || 0), eh * 60 + (em || 0)];
    };
    const allScheds = room.schedules || [];
    const haCfg = room.ha_schedules || [];
    const haBlocks = room.ha_schedule_blocks || {};
    const yamlEntityIds = new Set(Object.entries(haBlocks)
      .filter(([, b]) => Array.isArray(b) && b.some(x => x._yaml_defined)).map(([eid]) => eid));
    const out = { cells: [], usesHa: haCfg.length > 0, ihcIgnored: false, haUnknown: false,
                  yamlEntityIds, allScheds,
                  haGrids: Object.keys(haBlocks).filter(eid => !yamlEntityIds.has(eid)).map(eid => ({
                    entityId: eid, mode: (haCfg.find(h => h.entity === eid) || {}).mode || "comfort" })) };

    if (out.usesHa) {
      // Backend: pick_schedule_groups(ha_schedules, …, weekday None), first entity that is on wins
      out.ihcIgnored = allScheds.length > 0;
      const picked = this._pickScheduleGroups(haCfg, null, sim).filter(h => h.entity);
      out.cells = DAY_KEYS.map(dayKey => Array.from({ length: 24 }, (_, h) => {
        const t = h * 60;
        for (const entry of picked) {
          const blocks = haBlocks[entry.entity];
          if (!Array.isArray(blocks) || !blocks.length || yamlEntityIds.has(entry.entity)) {
            out.haUnknown = true;
            return { kind: "unknown", src: entry.entity };
          }
          for (const b of blocks) {
            if (!(b.days || []).includes(dayKey)) continue;
            for (const p of (b.periods || [])) {
              let [sMin, eMin] = span(p);
              if (eMin <= sMin) eMin = 1440;            // HA schedules end at 24:00 at the latest
              if (t >= sMin && t < eMin) {
                const mode = entry.mode || "comfort";
                return { kind: "period", mode, temp: tempOf(mode), src: entry.entity, start: p.start, end: p.end };
              }
            }
          }
        }
        return offCell;
      }));
      return out;
    }

    if (!allScheds.length) {
      out.cells = DAY_KEYS.map(() => Array.from({ length: 24 }, () => curveCell));
      return out;
    }
    const pickedFor = DAY_KEYS.map((_, di) => this._pickScheduleGroups(allScheds, di, sim));
    const groupName = (g) => g.name || `Gruppe ${allScheds.indexOf(g) + 1}`;
    const periodCell = (g, p) => {
      const mode = p.mode || "manual";
      return { kind: "period", mode, temp: tempOf(mode, p), src: groupName(g), start: p.start, end: p.end };
    };
    out.cells = DAY_KEYS.map((dayKey, di) => {
      const prevKey = DAY_KEYS[(di + 6) % 7];
      const today = pickedFor[di], yesterday = pickedFor[(di + 6) % 7];
      const covered = today.some(g => (g.days || []).includes(dayKey) && (g.periods || []).length);
      return Array.from({ length: 24 }, (_, h) => {
        const t = h * 60;
        for (const g of today) {
          if (!(g.days || []).includes(dayKey)) continue;
          for (const p of (g.periods || [])) {
            const [sMin, eMin] = span(p);
            if (sMin <= eMin ? (t >= sMin && t < eMin) : t >= sMin) return periodCell(g, p);
          }
        }
        // last night's part of an overnight period comes from yesterday's groups
        for (const g of yesterday) {
          if (!(g.days || []).includes(prevKey)) continue;
          for (const p of (g.periods || [])) {
            const [sMin, eMin] = span(p);
            if (sMin > eMin && t < eMin) return periodCell(g, p);
          }
        }
        return covered ? offCell : curveCell;
      });
    });
    return out;
  }

  /** How a plan cell is drawn: {bg, opacity, label, title, cls}. */
  _planCellLook(cell) {
    const MODE = {
      comfort: { label: "Komfort",  color: "rgba(255,152,0,0.35)" },
      eco:     { label: "Eco",      color: "rgba(76,175,80,0.35)" },
      sleep:   { label: "Schlafen", color: "rgba(33,150,243,0.35)" },
      away:    { label: "Abwesend", color: "rgba(158,158,158,0.35)" },
      manual:  { label: "Manuell",  color: "rgba(156,39,176,0.30)" },
    };
    const tempToColor = (temp) => {
      const t = Math.max(0, Math.min(1, (temp - 14) / 10));
      return `rgb(${Math.round(30 + t * 200)},${Math.round(100 - t * 60)},${Math.round(200 - t * 180)})`;
    };
    // The title is put together from pieces translated here (this._tr = no-op in German):
    // one pattern per mode would be needed otherwise
    const m = MODE[cell.mode] || MODE.comfort;
    const modeTxt = this._tr(m.label);
    if (cell.kind === "unknown") {
      return { bg: "var(--secondary-background-color, #eee)", opacity: "1", label: "?", cls: "unknown",
               title: this._tr("HA-Zeitplan – Zeiten nicht lesbar") };
    }
    const temp = cell.temp;
    const bg = temp != null ? tempToColor(temp) : m.color;
    const txt = temp != null ? `${temp} °C` : modeTxt;
    if (cell.kind === "off") {
      return { bg, opacity: "0.45", label: "", cls: "off", title: `${txt} · ${this._tr("außerhalb der Heizzeiten")} (${modeTxt})` };
    }
    if (cell.kind === "curve") {
      return { bg, opacity: "0.7", label: "", cls: "curve", title: `${txt} · ${this._tr("kein Zeitplan – Wohlfühltemperatur")}` };
    }
    return { bg, opacity: "1", label: temp != null ? String(temp) : modeTxt[0], cls: "period", title: `${modeTxt} · ${txt}` };
  }

  /** "Was wäre wenn" switches for the conditions of these rooms' plans. */
  _planSimChips(rooms) {
    const conds = this._planConditions(rooms);
    if (!conds.length) return "";
    const sim = this._planSim || {};
    const changed = conds.some(c => c.key in sim && !!sim[c.key] !== c.now);
    return `<div class="wk-sim">
      <span class="wk-sim-title">Was wäre wenn …</span>
      ${conds.map(c => {
        const on = c.key in sim ? !!sim[c.key] : c.now;
        return `<button class="wk-chip${on ? " on" : ""}${c.key in sim && on !== c.now ? " changed" : ""}" data-sim="${ihcEsc(c.key)}"
          data-now="${c.now ? "1" : "0"}" title="${ihcEsc(on ? "Gilt – antippen zum Ausschalten" : "Gilt nicht – antippen zum Einschalten")}">${on ? "✓" : "✗"} <span>${this._esc(c.label)}</span></button>`;
      }).join("")}
      ${changed ? `<button class="wk-chip reset" data-sim-reset>↺ Wie jetzt</button>` : ""}
    </div>`;
  }

  /** Wires the "Was wäre wenn" chips: rerender() is called after each change. */
  _bindPlanSimChips(container, rerender) {
    container.querySelectorAll("[data-sim]").forEach(btn => btn.addEventListener("click", () => {
      this._planSim = this._planSim || {};
      const key = btn.dataset.sim, now = btn.dataset.now === "1";
      const on = key in this._planSim ? !!this._planSim[key] : now;
      if (!on === now) delete this._planSim[key]; else this._planSim[key] = !on;
      rerender();
    }));
    container.querySelector("[data-sim-reset]")?.addEventListener("click", () => { this._planSim = {}; rerender(); });
  }

  _renderRoomCalendarInline(room, container) {
    const HOURS = Array.from({ length: 24 }, (_, h) => h);
    const sim = this._planSim || {};
    const plan = this._roomPlanGrid(room, sim);
    const allScheds = plan.allScheds;
    const haBlocks = room.ha_schedule_blocks || {};
    const haSchedsCfg = room.ha_schedules || [];
    const yamlEntityIds = plan.yamlEntityIds;
    const haGrids = plan.haGrids;
    const isGroupActive = (sched) => !plan.ihcIgnored && this._conditionMet(sched, sim) !== false;
    const HA_MODE_STYLE = {
      comfort: { label: "Komfort", color: "rgba(255,152,0,0.35)" },
      eco:     { label: "Eco",     color: "rgba(76,175,80,0.35)"  },
      sleep:   { label: "Schlaf",  color: "rgba(33,150,243,0.35)" },
      away:    { label: "Abwesend",color: "rgba(158,158,158,0.35)"},
    };

    const cols = HOURS.map((_, h) =>
      `<div style="font-size:9px;text-align:center;color:var(--secondary-text-color);width:${100/24}%;min-width:0">${h % 3 === 0 ? ihcEsc(h) + "h" : ""}</div>`
    ).join("");

    const now = new Date();
    const todayIdx = (now.getDay() + 6) % 7, nowH = now.getHours();
    const rows = DAY_KEYS.map((dayKey, di) => {
      const cells = HOURS.map(h => {
        const look = this._planCellLook(plan.cells[di][h]);
        const isNow = di === todayIdx && h === nowH;
        return `<div title="${ihcEsc(look.title)}" style="flex:1;height:22px;background:${ihcEsc(look.bg)};opacity:${ihcEsc(look.opacity)};border-radius:2px;margin:1px;display:flex;align-items:center;justify-content:center;font-size:8px;color:rgba(0,0,0,0.55);font-weight:600${isNow ? ";outline:2px solid var(--primary-text-color);outline-offset:-1px" : ""}">${ihcEsc(look.label)}</div>`;
      }).join("");
      return `<div style="display:flex;align-items:center;gap:0;margin-bottom:1px">
        <div style="width:24px;font-size:10px;color:var(--secondary-text-color);flex-shrink:0;${di === todayIdx ? "font-weight:700" : ""}">${ihcEsc(DAYS[di])}</div>
        <div style="display:flex;flex:1;gap:0">${cells}</div>
      </div>`;
    }).join("");

    const notes = [];
    if (plan.ihcIgnored) notes.push("Solange HA-Zeitpläne verknüpft sind, nutzt IHC nur diese – die IHC-Zeitplan-Gruppen ruhen.");
    if ((room.room_mode || "auto") !== "auto") {
      notes.push(`Das Zimmer steht gerade auf „${this._tr(MODE_LABELS[room.room_mode] || room.room_mode)}“ – der Plan gilt erst wieder auf Auto.`);
    }
    const notesHtml = notes.map(n => `<div class="form-hint wk-note"><span aria-hidden="true">ℹ️</span> ${ihcEsc(n)}</div>`).join("");

    // IHC schedule group legend (shows name + condition status)
    const schedLegend = allScheds.length > 0 ? `
      <div style="margin-top:10px;padding-top:8px;border-top:1px solid var(--divider-color)">
        <div style="font-size:11px;font-weight:700;margin-bottom:6px;color:var(--secondary-text-color)">IHC Zeitplan-Gruppen</div>
        ${allScheds.map((s, i) => {
          const active = isGroupActive(s);
          const name = s.name || `Gruppe ${ihcEsc(i + 1)}`;
          const cond = plan.ihcIgnored
            ? `<span style="font-size:10px;color:#9e9e9e">Ruht – HA-Zeitpläne haben Vorrang</span>`
            : this._conditionTypeOf(s)
            ? `<span style="font-size:10px;color:${active ? "#66bb6a" : "#9e9e9e"}">${active ? "✓" : "✗"} <span>${ihcEsc(this._conditionLabel(s))}</span>${s.condition_replace ? "<span> · 🔀 Plan-Variante</span>" : ""}</span>`
            : `<span style="font-size:10px;color:#66bb6a">Immer aktiv</span>`;
          return `<div style="display:flex;align-items:center;gap:8px;margin-bottom:3px;opacity:${active ? "1" : "0.55"}">
            <span style="font-size:11px;font-weight:600">${this._esc(name)}</span>
            ${cond}
          </div>`;
        }).join("")}
      </div>` : "";

    const haLegend = haGrids.length > 0 ? `
      <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--divider-color)">
        <div style="font-size:11px;font-weight:700;margin-bottom:6px;color:var(--secondary-text-color)">🏠 Verknüpfte HA-Zeitpläne</div>
        ${haGrids.map(hg => {
          const s = HA_MODE_STYLE[hg.mode] || HA_MODE_STYLE.comfort;
          const cnt = haBlocks[hg.entityId]?.filter(b => !b._yaml_defined).length ?? 0;
          return `<div style="display:flex;align-items:center;gap:8px;margin-bottom:4px;flex-wrap:wrap">
            <div style="width:14px;height:14px;border-radius:3px;background:${ihcEsc(s.color)};border:1px solid rgba(0,0,0,0.15)"></div>
            <span style="font-size:11px;font-weight:600">${ihcEsc(hg.entityId)}</span>
            <span style="font-size:10px;color:var(--secondary-text-color)"><span>${ihcEsc(s.label)}</span> · <span>${ihcEsc(cnt)} Blöcke</span></span>
            ${cnt > 0 ? `<button class="btn btn-secondary" style="font-size:10px;padding:2px 8px"
              data-action="import-ha-sched" data-room-id="${ihcEsc(room.room_id)}"
              data-entity="${ihcEsc(hg.entityId)}" data-blocks='${ihcEsc(JSON.stringify(haBlocks[hg.entityId]))}'>📥 Als IHC-Zeitplan importieren</button>`
              : `<span style="font-size:10px;color:#e53935">⚠️ Keine Blöcke gelesen</span>`}
          </div>`;
        }).join("")}
      </div>` : "";

    const yamlBanner = yamlEntityIds.size > 0 ? `
      <div style="margin-top:8px;padding:8px 12px;background:#fff8e1;border:1px solid #f9a825;border-radius:8px;font-size:11px;line-height:1.5">
        <strong>ℹ️ YAML-Zeitpläne erkannt:</strong>
        ${[...yamlEntityIds].map(eid => `<code>${ihcEsc(eid)}</code>`).join(", ")}<br>
        Diese Zeitpläne wurden via <strong>YAML</strong> angelegt. Die Wochenansicht ist nur für Zeitpläne verfügbar die
        im HA-UI erstellt wurden (Einstellungen → Helfer → Zeitplan).
        Die <strong>Heizfunktion</strong> arbeitet trotzdem korrekt – nur die visuelle Übersicht fehlt.<br>
        <em>Lösung: Zeitplan im HA-UI neu erstellen und den YAML-Eintrag entfernen.</em>
      </div>` : "";

    const haSchedsConfigured = haSchedsCfg.length > 0;
    const haBlocksEmpty = haGrids.length === 0 && yamlEntityIds.size === 0;
    const haNoBlocksHint = haSchedsConfigured && haBlocksEmpty
      ? `<div style="font-size:11px;color:#e65100;margin-top:6px;padding:6px 8px;background:color-mix(in srgb,#e65100 10%,transparent);border-radius:6px">
          ⚠️ HA-Zeitpläne konfiguriert, aber keine Blöcke lesbar.
          Stelle sicher, dass die Entitäten existieren und als UI-Helfer (nicht YAML) im HA angelegt wurden.
         </div>` : "";

    const noHint = allScheds.length === 0 && haGrids.length === 0 && yamlEntityIds.size === 0 && !haSchedsConfigured
      ? `<div style="font-size:11px;color:var(--secondary-text-color);margin-top:8px">
          Kein Zeitplan — wechsle zum Tab <strong>📅 Zeitplan</strong> um einen zu erstellen.
         </div>` : "";

    container.innerHTML = `
      <div class="card">
        <div class="info-box" style="margin-bottom:12px">
          Farbig nach Temperatur (blau = kalt → rot = warm). Blass = außerhalb der Heizzeiten, halb blass = an dem Tag kein Zeitplan (Wohlfühltemperatur).
        </div>
        ${this._planSimChips([room])}
        ${notesHtml}
        <div style="display:flex;margin-left:24px;margin-bottom:2px">${cols}</div>
        ${rows}
        <div style="margin-top:6px;display:flex;gap:6px;align-items:center;font-size:10px;color:var(--secondary-text-color)">
          <span>Kalt</span>
          <div style="flex:1;height:6px;border-radius:3px;background:linear-gradient(to right,rgb(30,100,200),rgb(200,80,20),rgb(230,40,20))"></div>
          <span>Warm</span>
        </div>
        ${schedLegend}
        ${haLegend}
        ${yamlBanner}
        ${haNoBlocksHint}
        ${noHint}
      </div>`;

    this._bindPlanSimChips(container, () => this._renderRoomCalendarInline(room, container));

    container.querySelectorAll("[data-action='import-ha-sched']").forEach(btn => {
      btn.addEventListener("click", async () => {
        const roomId = btn.dataset.roomId;
        let blocks;
        try { blocks = JSON.parse(btn.dataset.blocks); } catch { return; }
        if (!blocks.length) return;
        // v3.0.0 – import with the HA schedule's own mode (comfort/eco/…), not a fixed
        // temperature: the blocks then follow the room's Wohlfühltemperatur and the weather
        const mode = ((room.ha_schedules || []).find(h => h.entity === btn.dataset.entity) || {}).mode || "comfort";
        const schedules = blocks.map(b => ({
          days: b.days,
          periods: (b.periods || []).map(p => ({ start: p.start, end: p.end, mode, temperature: 21.0, offset: 0 })),
        }));
        await this._callService("update_room", { id: roomId, schedules });
        this._toast(`✓ Importiert – prüfe Tab Zeitplan`);
        delete this._editingSchedules[room.entity_id];
        delete (this._schedBase || {})[room.entity_id];
        setTimeout(() => {
          const tc = this.shadowRoot.querySelector("#tab-content");
          if (tc) this._renderRoomDetail(room, tc);
        }, 1200);
      });
    });
  }

  _renderRoomHistory(room, container) {
    const history = room.temp_history || [];

    if (history.length < 2) {
      container.innerHTML = `<div class="card"><div style="padding:24px;color:var(--secondary-text-color);text-align:center">
        Noch zu wenig Daten – Verlauf wird stündlich aufgezeichnet (max. 7 Tage).
      </div></div>`;
      return;
    }

    const vals  = history.map(p => p.v);
    const times = history.map(p => p.t);

    // Target history – align timestamps with actual history for x-positioning
    const targetHistory = room.target_history || [];
    const tgtMap = {};
    targetHistory.forEach(p => { tgtMap[p.t] = p.v; });
    // Build parallel array: for each actual reading, find closest target value
    const tgtVals = times.map(t => tgtMap[t] ?? null);
    const hasTgtHistory = tgtVals.some(v => v !== null);

    // Combined min/max across both series for a shared Y scale
    const allVals = [...vals, ...tgtVals.filter(v => v !== null)];
    const minV = Math.min(...allVals) - 0.5;
    const maxV = Math.max(...allVals) + 0.5;
    const range = maxV - minV || 1;

    // Chart dimensions
    const W = 560, H = 200, padL = 38, padR = 12, padT = 14, padB = 36;
    const cW = W - padL - padR;
    const cH = H - padT - padB;

    const xOf = i => padL + (i / (vals.length - 1)) * cW;
    const yOf = v => padT + cH - ((v - minV) / range) * cH;

    // Ist-Verlauf (blau)
    const pts = vals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(" ");

    // Soll-Verlauf (orange) – als Stufenlinie (Zeitplan ändert sich abrupt)
    let tgtPolyline = "";
    if (hasTgtHistory) {
      const segments = [];
      let seg = [];
      tgtVals.forEach((v, i) => {
        if (v !== null) {
          seg.push(`${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`);
        } else if (seg.length) {
          segments.push(seg.join(" "));
          seg = [];
        }
      });
      if (seg.length) segments.push(seg.join(" "));
      tgtPolyline = segments.map(s =>
        `<polyline points="${ihcEsc(s)}" fill="none" stroke="#fb8c00" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round" opacity="0.85"/>`
      ).join("");
    }

    // Y-axis labels (4 ticks)
    const yTicks = [0, 0.33, 0.67, 1].map(f => {
      const v = minV + f * range;
      const y = yOf(v).toFixed(1);
      return `<line x1="${padL - 3}" y1="${ihcEsc(y)}" x2="${ihcEsc(padL)}" y2="${ihcEsc(y)}" stroke="var(--divider-color)" stroke-width="1"/>
              <text x="${padL - 5}" y="${ihcEsc(parseFloat(y) + 4)}" text-anchor="end" font-size="9" fill="var(--secondary-text-color)">${v.toFixed(1)}</text>`;
    }).join("");

    // X-axis labels
    const xLabels = [];
    const step = Math.max(1, Math.floor(vals.length / 7));
    for (let i = 0; i < vals.length; i += step) {
      const t = times[i] || "";
      let label = t;
      try {
        const d = new Date(t);
        const dayNames = ["So","Mo","Di","Mi","Do","Fr","Sa"];
        label = `${dayNames[d.getDay()]} ${String(d.getHours()).padStart(2,"0")}:${String(d.getMinutes()).padStart(2,"0")}`;
      } catch(_) { /* keep raw */ }
      xLabels.push(`<text x="${xOf(i).toFixed(1)}" y="${ihcEsc(H - padB + 14)}" text-anchor="middle" font-size="9" fill="var(--secondary-text-color)">${ihcEsc(label)}</text>`);
    }

    // Current value dot + label
    const lastVal = vals[vals.length - 1];
    const lastX   = xOf(vals.length - 1).toFixed(1);
    const lastY   = yOf(lastVal).toFixed(1);
    // Current target dot
    const lastTgt = tgtVals.slice().reverse().find(v => v !== null);
    const lastTgtDot = (hasTgtHistory && lastTgt != null) ? (() => {
      const lastTgtIdx = tgtVals.length - 1 - [...tgtVals].reverse().findIndex(v => v !== null);
      const tx = xOf(lastTgtIdx).toFixed(1);
      const ty = yOf(lastTgt).toFixed(1);
      return `<circle cx="${ihcEsc(tx)}" cy="${ihcEsc(ty)}" r="3.5" fill="#fb8c00" stroke="white" stroke-width="1.5"/>
              <text x="${ihcEsc(parseFloat(tx) + 6)}" y="${ihcEsc(parseFloat(ty) + 4)}" font-size="10" font-weight="600" fill="#fb8c00">${lastTgt.toFixed(1)} °C</text>`;
    })() : "";

    const svg = `
      <svg viewBox="0 0 ${ihcEsc(W)} ${ihcEsc(H)}" style="width:100%;max-width:${ihcEsc(W)}px;height:${ihcEsc(H)}px;display:block;overflow:visible" aria-label="Temperaturverlauf ${this._esc(room.name)}">
        <rect x="${ihcEsc(padL)}" y="${ihcEsc(padT)}" width="${ihcEsc(cW)}" height="${ihcEsc(cH)}" fill="var(--card-background-color,#fafafa)" rx="4" opacity="0.5"/>
        ${[0, 0.33, 0.67, 1].map(f => {
          const y = yOf(minV + f * range).toFixed(1);
          return `<line x1="${ihcEsc(padL)}" y1="${ihcEsc(y)}" x2="${W - padR}" y2="${ihcEsc(y)}" stroke="var(--divider-color)" stroke-width="0.5" opacity="0.6"/>`;
        }).join("")}
        <line x1="${ihcEsc(padL)}" y1="${ihcEsc(padT)}" x2="${ihcEsc(padL)}" y2="${ihcEsc(padT + cH)}" stroke="var(--divider-color)" stroke-width="1"/>
        ${yTicks}
        <line x1="${ihcEsc(padL)}" y1="${ihcEsc(padT + cH)}" x2="${W - padR}" y2="${ihcEsc(padT + cH)}" stroke="var(--divider-color)" stroke-width="1"/>
        ${xLabels.join("")}
        <!-- Soll-Verlauf (orange) -->
        ${tgtPolyline}
        <!-- Ist-Verlauf (blau) -->
        <polyline points="${ihcEsc(pts)}" fill="none" stroke="var(--primary-color)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
        <!-- Endpunkte -->
        <circle cx="${ihcEsc(lastX)}" cy="${ihcEsc(lastY)}" r="4" fill="var(--primary-color)" stroke="white" stroke-width="1.5"/>
        <text x="${ihcEsc(parseFloat(lastX) + 7)}" y="${ihcEsc(parseFloat(lastY) + 4)}" font-size="10" font-weight="600" fill="var(--primary-color)">${lastVal.toFixed(1)} °C</text>
        ${lastTgtDot}
      </svg>`;

    const minStr = Math.min(...vals).toFixed(1);
    const maxStr = Math.max(...vals).toFixed(1);
    const avgStr = (vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(1);

    container.innerHTML = `
      <div class="card">
        <div class="card-title">📈 Temperaturverlauf – ${this._esc(room.name)}</div>
        <div style="padding:4px 0 12px;overflow-x:auto">${svg}</div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:8px">
          <span style="font-size:11px;display:flex;align-items:center;gap:4px">
            <svg width="20" height="4"><line x1="0" y1="2" x2="20" y2="2" stroke="var(--primary-color)" stroke-width="2"/></svg>
            Ist-Temperatur
          </span>
          ${hasTgtHistory ? `<span style="font-size:11px;display:flex;align-items:center;gap:4px">
            <svg width="20" height="4"><line x1="0" y1="2" x2="20" y2="2" stroke="#fb8c00" stroke-width="2"/></svg>
            Soll-Temperatur
          </span>` : ""}
        </div>
        <div style="display:flex;gap:24px;padding:4px 0 8px;flex-wrap:wrap">
          <div style="font-size:12px;color:var(--secondary-text-color)"><span style="font-weight:600;color:var(--primary-text-color)">Min:</span> ${ihcEsc(minStr)} °C</div>
          <div style="font-size:12px;color:var(--secondary-text-color)"><span style="font-weight:600;color:var(--primary-text-color)">Max:</span> ${ihcEsc(maxStr)} °C</div>
          <div style="font-size:12px;color:var(--secondary-text-color)"><span style="font-weight:600;color:var(--primary-text-color)">Ø:</span> ${ihcEsc(avgStr)} °C</div>
          <div style="font-size:12px;color:var(--secondary-text-color)"><span style="font-weight:600;color:var(--primary-text-color)">Messpunkte:</span> ${ihcEsc(vals.length)}</div>
          ${lastTgt != null ? `<div style="font-size:12px;color:#fb8c00"><span style="font-weight:600">Soll aktuell:</span> ${lastTgt.toFixed(1)} °C</div>` : ""}
        </div>
        <div style="font-size:11px;color:var(--secondary-text-color);padding-top:4px">Stündliche Messung · max. 7 Tage Verlauf</div>
      </div>`;

    // v1.6 – Anforderungs-Heatmap pro Zimmer
    if (room.demand_heatmap && room.demand_heatmap.length === 7) {
      const heatmapCard = document.createElement("div");
      heatmapCard.className = "card";
      heatmapCard.style.marginTop = "16px";
      heatmapCard.innerHTML = `
        <div class="card-title">🔥 Anforderungs-Heatmap</div>
        <div style="font-size:12px;color:var(--secondary-text-color);margin-bottom:12px">
          Gleitender Durchschnitt der Heizanforderung nach Wochentag und Uhrzeit (EMA, lernt über mehrere Wochen).
        </div>
        <div id="hm-${ihcEsc(room.room_id)}"></div>`;
      container.appendChild(heatmapCard);
      const gridContainer = heatmapCard.querySelector(`#hm-${room.room_id}`);
      gridContainer.innerHTML = this._renderDemandHeatmapGrid(room.demand_heatmap);
    }

    // Optimum Start – Lernkurve + Thermische Masse (always visible)
    const warmupCurve = room.warmup_curve || [];
    const learnedMin = room.learned_preheat_minutes;
    const coolingRate = room.avg_cooling_rate;
    const avgWarmupMin = room.avg_warmup_minutes;  // flat average, always available
    {
      const learnCard = document.createElement("div");
      learnCard.className = "card";
      learnCard.style.marginTop = "16px";

      // Build warmup curve table rows
      let warmupRows = "";
      if (warmupCurve.length > 0) {
        warmupRows = warmupCurve.map(pt => `
          <tr>
            <td style="padding:3px 8px;text-align:right">${pt.outdoor_temp > 0 ? "+" : ""}${ihcEsc(pt.outdoor_temp)} °C</td>
            <td style="padding:3px 8px;text-align:right">${pt.avg_minutes.toFixed(0)} min</td>
            <td style="padding:3px 8px;text-align:right;color:var(--secondary-text-color)">${ihcEsc(pt.samples)}×</td>
          </tr>`).join("");
      }

      // Detect if outdoor sensor seems to be missing (no curve data and no cooling rate)
      const noOutdoorData = warmupCurve.length === 0 && coolingRate == null && avgWarmupMin != null;

      learnCard.innerHTML = `
        <div class="card-title">🧠 Lernkurve – Optimum Start & Thermische Masse</div>
        <div style="font-size:12px;color:var(--secondary-text-color);margin-bottom:12px">
          IHC misst wie lange der Raum benötigt um den Sollwert zu erreichen (Aufheizrate) und wie schnell er abkühlt.
          Die detaillierte Kurve nach Außentemperatur wird für die automatische Vorheizzeit genutzt.
        </div>
        ${avgWarmupMin != null ? `
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
            <span style="font-size:13px">⏱ Ø Aufheizzeit (einfach):</span>
            <span style="font-size:15px;font-weight:700;color:var(--primary-color)">${avgWarmupMin.toFixed(0)} min</span>
            <span style="font-size:11px;color:var(--secondary-text-color)">(ohne Außentemperatur-Korrektur)</span>
          </div>` : ""}
        ${learnedMin != null ? `
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px">
            <span style="font-size:13px">📐 Vorheizzeit (gelernt + AT-korrigiert):</span>
            <span style="font-size:15px;font-weight:700;color:var(--primary-color)">${learnedMin.toFixed(0)} min</span>
          </div>` : ""}
        ${coolingRate != null ? `
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px">
            <span style="font-size:13px">❄️ Abkühlrate:</span>
            <span style="font-size:15px;font-weight:700;color:#42a5f5">${coolingRate.toFixed(3)} °C/h je °C Δ (innen/außen)</span>
          </div>` : ""}
        ${room.optimum_stop_active ? `
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;padding:8px 12px;border-radius:8px;background:color-mix(in srgb,#66bb6a 12%,transparent)">
            <span style="font-size:13px">🌿 Optimum Stop aktiv:</span>
            <span style="font-size:13px;font-weight:600;color:#43a047">
              Heizung pausiert – Raum kühlt in ${room.optimum_stop_minutes != null ? room.optimum_stop_minutes.toFixed(0) + ' min' : '?'} auf
              ${room.optimum_stop_predicted != null ? room.optimum_stop_predicted.toFixed(1) + ' °C' : '?'} (prognostiziert)
            </span>
          </div>` : (coolingRate != null ? `
          <div style="font-size:11px;color:var(--secondary-text-color);margin-bottom:8px">
            🌿 Optimum Stop: Abkühlrate bekannt – IHC prüft bei jedem Zeitplan-Wechsel ob Heizung früher ausgeschaltet werden kann.
          </div>` : "")}
        ${noOutdoorData ? `
          <div style="padding:10px 12px;border-radius:8px;background:color-mix(in srgb,#ff9800 12%,transparent);font-size:12px;margin-bottom:8px">
            ⚠️ Kein Außentemperatursensor konfiguriert oder verfügbar – die detaillierte Aufheizkurve und die Abkühlrate
            können nicht berechnet werden. Bitte einen Außensensor in den <strong>Globaleinstellungen</strong> eintragen.
          </div>` : ""}
        ${warmupCurve.length > 0 ? `
          <div style="font-size:12px;font-weight:600;margin-bottom:6px">Aufheizkurve nach Außentemperatur</div>
          <div style="overflow-x:auto">
            <table style="width:100%;border-collapse:collapse;font-size:12px">
              <thead>
                <tr style="border-bottom:1px solid var(--divider-color)">
                  <th style="padding:3px 8px;text-align:right;color:var(--secondary-text-color)">Außen</th>
                  <th style="padding:3px 8px;text-align:right;color:var(--secondary-text-color)">Ø Aufheizzeit</th>
                  <th style="padding:3px 8px;text-align:right;color:var(--secondary-text-color)">Messungen</th>
                </tr>
              </thead>
              <tbody>${warmupRows}</tbody>
            </table>
          </div>` : (avgWarmupMin == null ? `
          <div style="padding:16px;text-align:center;color:var(--secondary-text-color);font-size:12px">
            Noch keine Lernkurven-Daten – IHC sammelt beim nächsten Aufheizzyklus (mind. 2 min Aufheizphase) erste Messungen.
          </div>` : "")}`;
      container.appendChild(learnCard);
    }
  }

