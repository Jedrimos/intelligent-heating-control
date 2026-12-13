/**
 * 03_tab_dashboard.js
 * IHC Frontend – Dashboard / Übersicht Tab
 * Contains: _renderOverview()
 */

  // ── Übersicht Tab ──────────────────────────────────────────────────────────

  _renderOverview(content) {
    const g = this._getGlobal();
    const rooms = this._getRoomData();

    // Sort rooms: heating → window open → demanding → satisfied → off
    const sortedRooms = Object.values(rooms).sort((a, b) => {
      const priority = r => {
        if (r.window_open) return 1;
        if (r.trv_any_heating === true) return 0;
        if (r.room_mode === "off") return 4;
        if (r.demand === 0) return 3;
        return 2;
      };
      return priority(a) - priority(b);
    });

    const srcMap = {
      "heating_curve": "Raumtemperatur-Kurve", "schedule": "Zeitplan",
      "preheat": "⏱ Vorheizen", "comfort": "Komfort",
      "eco": "Eco", "sleep": "Schlafen",
      "system_away": "Sys. Abwesend", "system_vacation": "Urlaub",
      "system_heat": "🔥 Heizen erzwungen",
      "room_off": "Aus", "manual": "Manuell", "room_away": "Abwesend",
      "system_off": "⛔ Aus",
      "frost_protection": "❄ Frostschutz",
      "guest_mode": "🎉 Gäste",
      "room_presence_eco": "🚶 Eco (leer)",   // legacy – kept for old stored states
      "room_presence_away": "🚶 Abwesend",
      "ha_schedule": "📅 HA Zeitplan",
      "ha_schedule_eco": "📅 HA Zeitplan (Eco)",
      "ha_schedule_sleep": "📅 HA Zeitplan (Schlaf)",
      "ha_schedule_away": "📅 HA Zeitplan (Abwesend)",
      "schedule_eco": "📅 Zeitplan (Eco)",
      "schedule_sleep": "📅 Zeitplan (Schlaf)",
      "schedule_away": "📅 Zeitplan (Abwesend)",
    };

    // Which system modes fully override room modes? (must be defined before roomCards map)
    const OVERRIDE_MODES = ["away", "vacation", "off", "guest", "heat"];
    const systemOverrides = OVERRIDE_MODES.includes(g.system_mode);
    const overrideLabel = systemOverrides
      ? ({ away: "🚶 Abwesend", vacation: "✈️ Urlaub", off: "⛔ Aus", guest: "🎉 Gäste", heat: "🔥 Heizen erzwungen" }[g.system_mode] || g.system_mode)
      : null;

    const roomCards = sortedRooms.map(room => {
      const isHeating  = room.trv_any_heating === true;
      const isWindow   = room.window_open;
      const isOff      = room.room_mode === "off";
      const isSat      = !isOff && !isWindow && room.demand === 0;

      // Determine card left-border class based on state
      let cardStatusCls = "";
      if (isWindow) cardStatusCls = " window-open";
      else if (isOff) cardStatusCls = " off";
      else if (isHeating) cardStatusCls = " heating";
      else if (room.room_mode === "eco") cardStatusCls = " eco";
      else if (room.room_mode === "sleep") cardStatusCls = " sleep";
      else if (room.room_mode === "away") cardStatusCls = " away";
      else if (isSat) cardStatusCls = " satisfied";

      // Compact status badge (top right)
      const statusBadge = (() => {
        if (isWindow) return `<span class="badge badge-window">${room.window_state === "tilted" ? "🪟 gekippt" : "🪟 offen"}</span>`;
        if (room.window_state === "tilted") return `<span class="badge badge-window">🪟 gekippt</span>`;
        if (isOff)    return `<span class="badge badge-off">⛔ Aus</span>`;
        if (room.boost_remaining > 0)  return `<span class="badge badge-boost">⚡ ${ihcEsc(room.boost_remaining)}min</span>`;
        if (isHeating) return `<span class="badge badge-heat">🔥 Heizt</span>`;
        if (room.room_mode === "eco")   return `<span class="badge badge-eco">🌿 Eco</span>`;
        if (room.room_mode === "away")  return `<span class="badge badge-away">🚶 Abwesend</span>`;
        if (room.room_mode === "sleep") return `<span class="badge badge-sleep">🌙 Schlaf</span>`;
        if (isSat)     return `<span class="badge badge-ok">✓ OK</span>`;
        return "";
      })();

      const src = srcMap[room.source] || room.source;

      // Temp delta indicator
      const tempDiff = (room.current_temp !== null && room.target_temp !== null)
        ? room.target_temp - room.current_temp : null;
      const tempDiffStr = tempDiff !== null
        ? (tempDiff > 0.3 ? `<span style="color:#ef5350;font-size:10px;font-weight:700">↑${tempDiff.toFixed(1)}°</span>`
           : tempDiff < -0.3 ? `<span style="color:#66bb6a;font-size:10px;font-weight:700">↓${Math.abs(tempDiff).toFixed(1)}°</span>`
           : `<span style="color:#66bb6a;font-size:10px">≈</span>`)
        : "";

      const modeOptions = ["auto","comfort","eco","sleep","away","off","manual"].map(m =>
        `<option value="${ihcEsc(m)}" ${room.room_mode === m ? "selected" : ""}>${ihcEsc(MODE_ICONS[m] || "")} ${ihcEsc(MODE_LABELS[m])}</option>`
      ).join("");

      // Alert chips (compact, stacked)
      const alerts = [];
      if (systemOverrides) alerts.push(`<div class="room-alert alert-override">${ihcEsc(overrideLabel)} – Zimmermodus übersteuert</div>`);
      // Manual override: show prominent alert with reset time if known
      if (room.room_mode === "manual") {
        const resetStr = (room.next_period && room.next_period.start) ? ` · Reset: ${room.next_period.start} Uhr` : "";
        const manualTemp = room.manual_temp != null ? ` (${parseFloat(room.manual_temp).toFixed(1)}°C)` : "";
        alerts.push(`<div class="room-alert alert-warn" style="cursor:pointer" onclick="this.closest('.room-card').dispatchEvent(new CustomEvent('ihc-dismiss-manual',{bubbles:true,detail:{id:'${ihcEsc(room.room_id)}'}}))">✋ Manuell bedient${ihcEsc(manualTemp)}${ihcEsc(resetStr)} – <u>Auto wiederherstellen</u></div>`);
      }
      if (room.anomaly === "sensor_stuck") alerts.push(`<div class="room-alert alert-danger">⚠️ Sensor konstant – bitte prüfen</div>`);
      if (room.anomaly === "temp_drop")    alerts.push(`<div class="room-alert alert-warn">⚠️ Starker Temperaturabfall</div>`);
      // v2.8.6: ONE mould banner instead of up to four (humidity risk, VTT mould index,
      // humidity part of the ventilation advice, dew-point guard "please ventilate")
      const v = room.ventilation;
      const dg = room.dewpoint_guard;
      const isHumReason = r => /^Luftfeuchtigkeit |^⚠️ Außenluftfeuchte/.test(String(r));
      const ventHumid = !!(v && v.level !== "none" && (v.reasons || []).some(r => /\(Schimmelrisiko\)/.test(String(r))));
      const mouldRisk = room.mould_level === "risk";
      const showMould = !!((room.mold && room.mold.risk) || mouldRisk || ventHumid);
      if (showMould) {
        const hum = room.mold?.humidity ?? v?.room_humidity ?? room.humidity;
        const dew = room.mold?.dew_point;
        const outdoor = (v?.reasons || []).map(r => String(r).match(/^⚠️ Außenluftfeuchte hoch \((\d+)%\)$/)).find(Boolean);
        const strong = mouldRisk || (v && (v.level === "urgent" || v.level === "recommended")) || (dg && dg.action === "ventilate");
        const idxTitle = (mouldRisk && room.mould_index != null)
          ? ` title="Schimmel-Index ${ihcEsc((Math.round(Number(room.mould_index) * 10) / 10).toFixed(1))} von 6 – Ecken/Wärmebrücken seit längerem über 80 % Oberflächenfeuchte"` : "";
        const parts = [`<span${idxTitle}>${mouldRisk ? "🍄 Schimmelgefahr" : "💧 Schimmelrisiko"}</span>`];
        if (hum != null) parts.push(`<span>${ihcEsc(Math.round(Number(hum)))} % Luftfeuchte</span>`);
        if (dew != null) parts.push(`<span>Taupunkt ${ihcEsc(Number(dew).toFixed(1))} °C</span>`);
        parts.push(`<span>${(dg && dg.action === "ventilate") ? "bitte 5–10 min lüften" : "öfter lüften"}</span>`);
        if (outdoor) parts.push(`<span>Außenluft gerade feucht (${ihcEsc(outdoor[1])} %)</span>`);
        alerts.push(`<div class="room-alert ${strong ? "alert-warn" : "alert-info"}"><span style="display:block">${parts.join(" · ")}</span></div>`);
      }
      // Comfort extend: show which entity is keeping the room in comfort mode
      if (room.comfort_extend_active) {
        const ceEntries = (room.comfort_extend_entries && room.comfort_extend_entries.length > 0)
          ? room.comfort_extend_entries
          : (room.comfort_extend_entity ? [{entity: room.comfort_extend_entity, state: room.comfort_extend_state || "on"}] : []);
        const activeEntry = ceEntries.find(e => e.entity && this._hass?.states[e.entity]?.state === (e.state || "on"));
        const reason = activeEntry ? activeEntry.entity.split(".")[1] : "Bedingung";
        alerts.push(`<div class="room-alert alert-info">⏱ Komfort verlängert wegen: <strong>${ihcEsc(reason)}</strong></div>`);
      }
      if (room.trv_low_battery)            alerts.push(`<div class="room-alert alert-danger">🔋 TRV-Batterie schwach (${ihcEsc(room.trv_min_battery ?? '?')}%) – bitte tauschen</div>`);
      if (room.sensor_failed)              alerts.push(`<div class="room-alert alert-warn" title="Kein aktueller Wert vom Raumthermometer (Batterie? Funk?) – das Thermostat regelt mit seinem eigenen Fühler weiter">⚠️ Raumthermometer meldet nichts – Thermostat regelt selbst</div>`);
      if (room.afterheat_coasting)         alerts.push(`<div class="room-alert alert-info" title="Ventil früher zu – die Restwärme des Heizkörpers bringt den Raum auf Soll">♨️ Restwärme – Heizkörper heizt nach</div>`);
      if (room.window_state === "tilted" && !room.window_open && room.window_tilt_mode === "reduce")
        alerts.push(`<div class="room-alert alert-info">🪟 Fenster gekippt – ${ihcEsc(Number(room.window_tilt_offset ?? 3).toFixed(1))} °C abgesenkt</div>`);
      {
        if (dg && dg.action === "ventilate" && !showMould) alerts.push(`<div class="room-alert alert-warn" title="Taupunkt-Wächter">💧 Feuchte Luft – bitte 5–10 min lüften</div>`);
        else if (dg && dg.action === "heat") alerts.push(`<div class="room-alert alert-info" title="Fensterrand ${ihcEsc(dg.surface_temp)} °C, Taupunkt ${ihcEsc(dg.dew_point)} °C">💧 Heizt etwas nach, damit die Fenster trocken bleiben</div>`);
        else if (dg && dg.action === "drying") alerts.push(`<div class="room-alert alert-info">🚿 Trocknet nach dem Duschen</div>`);
        else if (dg && dg.action === "sleep_wait") alerts.push(`<div class="room-alert alert-info">💧 Feucht – morgens lüften (nachts kein Nachheizen)</div>`);
      }
      if (room.floor_protect_active)       alerts.push(`<div class="room-alert alert-danger" title="Der Boden- oder Vorlauffühler liegt über seiner Grenze – IHC öffnet erst wieder, wenn er 1 K kühler ist">🧱 Estrich-Schutz – Fußbodenheizung zu</div>`);
      if (room.min_flow_active)            alerts.push(`<div class="room-alert alert-info" title="Kein anderes Zimmer heizt – dieses Ventil bleibt für den Mindestdurchfluss leicht offen">🔧 Durchfluss-Zimmer – Ventil leicht offen</div>`);
      if (room.window_auto_detected)       alerts.push(`<div class="room-alert alert-info" title="Kein Fenstersensor - erkannt an einem plötzlichen Temperatursturz">🪟 Fenster offen erkannt (Temperatursturz) – Heizung pausiert</div>`);
      // Fenster-Kaskade: zeigt welches Zimmer diese Absenkung verursacht
      if (room.window_cascade_active) {
        const src = this._esc(room.window_cascade_source || "anderes Zimmer");
        const off = room.window_cascade_offset != null ? ` (–${parseFloat(room.window_cascade_offset).toFixed(1)} °C)` : "";
        alerts.push(`<div class="room-alert alert-info">🌊 Kaskade${ihcEsc(off)}: Fenster offen in <strong>${src}</strong></div>`);
      }
      // Fenster-Kaskade: zeigt Countdown wenn dieses Zimmer eine Kaskade auslösen wird
      if (room.window_open && !room.window_cascade_active && room.window_cascade_rooms && room.window_cascade_rooms.length > 0 && room.window_open_minutes != null) {
        const delay = room.window_cascade_delay_minutes ?? 30;
        const remaining = delay - room.window_open_minutes;
        if (remaining > 0 && remaining <= delay) {
          alerts.push(`<div class="room-alert alert-warn">🌊 Kaskade in ${remaining.toFixed(0)} min – andere Räume werden abgesenkt</div>`);
        }
      }
      // humidity reasons already live in the mould banner – only CO₂/price remain here
      const ventReasons = (v && v.reasons) ? v.reasons.filter(r => !(showMould && isHumReason(r))) : [];
      if (v && v.level !== "none" && !(showMould && ventReasons.length === 0)) {
        const icons = { urgent: "🪟❗", recommended: "🪟", possible: "🌬️" };
        const cls   = { urgent: "alert-danger", recommended: "alert-warn", possible: "alert-info" };
        const tip = ventReasons.length ? ventReasons.join(" · ") : v.level;
        const co2part = (v.co2_ppm != null && !ventReasons.some(r => String(r).startsWith("CO₂"))) ? ` · CO₂ ${v.co2_ppm}` : "";
        alerts.push(`<div class="room-alert ${ihcEsc(cls[v.level] || 'alert-info')}">${ihcEsc(icons[v.level] || "🌬️")} ${ihcEsc(tip)}${ihcEsc(co2part)}</div>`);
      }
      const alertsHtml = alerts.length ? `<div class="room-alerts">${alerts.join("")}</div>` : "";

      // TRV chips
      const hasTrvInfo = room.trv_raw_temp != null || (room.trv_avg_valve != null && room.trv_avg_valve > 0) || room.trv_humidity != null || room.trv_min_battery != null || room.humidity != null || room.felt_temperature != null;
      const batColor = room.trv_min_battery != null && room.trv_min_battery < 20 ? "#c62828" : room.trv_min_battery != null && room.trv_min_battery < 40 ? "#e65100" : "#2e7d32";
      const batBg    = room.trv_min_battery != null && room.trv_min_battery < 20 ? "#fce4ec" : room.trv_min_battery != null && room.trv_min_battery < 40 ? "#fff3e0" : "#e8f5e9";
      const batIcon  = room.trv_min_battery != null && room.trv_min_battery < 20 ? "🪫" : "🔋";
      const trvChips = hasTrvInfo ? `
        <div class="trv-chips">
          ${room.trv_raw_temp != null ? `<span class="trv-chip expert-only" style="background:#fff3e0;color:#e65100" title="TRV-Rohtemperatur">🌡️ TRV ${parseFloat(room.trv_raw_temp).toFixed(1)}°</span>` : ""}
          ${room.trv_avg_valve != null && room.trv_avg_valve > 0 ? `<span class="trv-chip expert-only" style="background:#e3f2fd;color:#1565c0" title="Ventilöffnung Ø">🔧 ${Math.round(room.trv_avg_valve)}%</span>` : ""}
          ${room.humidity != null ? `<span class="trv-chip" style="background:#e1f5fe;color:#0277bd" title="Raum-Luftfeuchtigkeit (Sensor)">💧 ${Math.round(room.humidity)}%</span>` : ""}
          ${room.trv_humidity != null ? `<span class="trv-chip ${room.humidity != null ? "expert-only" : ""}" style="background:#e8f5e9;color:#2e7d32" title="Luftfeuchtigkeit am Thermostat">💧 TRV ${Math.round(room.trv_humidity)}%</span>` : ""}
          ${room.felt_temperature != null ? (() => {
            // Emoji follows the direction of the deviation - a room that feels colder
            // than measured used to show the "hot face" emoji too.
            const felt = parseFloat(room.felt_temperature);
            const diff = room.current_temp != null ? felt - parseFloat(room.current_temp) : 0;
            const icon = diff <= -0.5 ? "🥶" : diff >= 0.5 ? "🥵" : "🙂";
            return `<span class="trv-chip" style="background:#fff8e1;color:#f57f17" title="Gefühlte Temperatur (Luftfeuchte berücksichtigt)">${ihcEsc(icon)} gefühlt ${felt.toFixed(1)}°</span>`;
          })() : ""}
          ${room.trv_min_battery != null ? `<span class="trv-chip ${room.trv_min_battery >= 40 ? "expert-only" : ""}" style="background:${ihcEsc(batBg)};color:${ihcEsc(batColor)}" title="TRV-Batterie (niedrigster Wert)">${ihcEsc(batIcon)} ${ihcEsc(room.trv_min_battery)}%</span>` : ""}
          ${room.trv_any_heating ? `<span class="trv-chip expert-only" style="background:#fce4ec;color:#c62828" title="TRV heizt aktiv">🔥</span>` : ""}
        </div>` : "";

      // Footer info
      const footerParts = [];
      const showRuntime = this._lsGet("ihc_show_runtime") !== "false";
      const showCosts   = this._lsGet("ihc_show_costs") !== "false";
      if (showRuntime && room.runtime_today_minutes > 0) footerParts.push(`⏱ ${room.runtime_today_minutes} min`);
      if (showCosts && room.energy_today_kwh > 0) footerParts.push(this._costStr(room.energy_today_kwh, g.static_energy_price));
      if (room.avg_warmup_minutes) footerParts.push(`Ø Aufheiz: ${Math.round(room.avg_warmup_minutes)} min`);
      if (room.next_period && !room.schedule_active) {
        const np = room.next_period;
        const npMode = np.mode && np.mode !== "manual" ? np.mode : null;
        const npTemp = npMode ? `(${npMode})` : (np.temperature != null ? `${np.temperature}°C` : "");
        // In manual mode: highlight as "Reset" instead of generic next-schedule info
        if (room.room_mode === "manual") {
          footerParts.push(`↩ Reset ${np.start} Uhr`);
        } else {
          footerParts.push(`📅 ${np.start}${npTemp ? " · " + npTemp : ""}`);
        }
      }

      return `
        <div class="room-card${ihcEsc(cardStatusCls)}">
          <div class="room-card-inner">
            ${alertsHtml}
            <div class="room-header">
              <div class="room-name">${this._esc(room.name)}</div>
              <div class="room-status-chips">${statusBadge}</div>
            </div>
            <div class="room-temp-row">
              <div class="room-temp-current">
                <div class="room-temp-big">
                  ${room.current_temp !== null ? parseFloat(room.current_temp).toFixed(1) : "—"}<span class="room-temp-unit-big">°</span>
                </div>
                <div class="room-temp-lbl">Ist</div>
              </div>
              <div style="display:flex;flex-direction:column;justify-content:flex-end;padding-bottom:4px;padding-left:4px">
                <svg width="14" height="14" viewBox="0 0 14 14" style="opacity:.35"><path d="M3 7h8M7 3l4 4-4 4" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </div>
              <div class="room-temp-target" style="padding-bottom:4px">
                <div class="room-temp-target-val">
                  ${room.source === "system_off" ? '<span style="font-size:15px;font-weight:700;color:#9e9e9e">Aus</span>'
                    : (room.target_temp !== null ? parseFloat(room.target_temp).toFixed(1) + '<span style="font-size:13px;font-weight:400;color:var(--secondary-text-color)">°</span>' : "—")}
                  ${tempDiffStr}
                </div>
                <div class="room-temp-target-lbl">Soll</div>
                ${this._targetBreakdown(room) ? `<div style="font-size:10px;color:var(--secondary-text-color);margin-top:2px" title="Warum dieser Sollwert">${ihcEsc(this._targetBreakdown(room))}</div>` : ""}
              </div>
              <div style="flex:1"></div>
              ${this._sparkline(room.temp_history, 60, 28)}
            </div>
            <div class="demand-wrap">
              <div class="demand-bar-bg">
                <div class="demand-bar" style="width:${ihcEsc(room.demand)}%;background:${this._demandColor(room.demand)}"></div>
              </div>
              <div class="demand-meta">
                <span style="font-weight:600;color:${this._demandColor(room.demand)}">${ihcEsc(room.demand)} %</span>
                <span>· ${src}</span>
                ${room.night_setback > 0 ? `<span>· 🌙 -${ihcEsc(room.night_setback)}°</span>` : ""}
                ${room.room_presence_active === false ? `<span>· 🚶 niemand da</span>` : ""}
                ${room.co2_ppm > 0 ? `<span>· CO₂ ${ihcEsc(room.co2_ppm)} ppm</span>` : ""}
              </div>
            </div>
            ${room.room_mode === "manual" && room.manual_trigger ? `<div style="font-size:11px;color:var(--secondary-text-color);margin:4px 0 2px" title="Warum Manuell">✋ ${ihcEsc(this._manualCauseText(room.manual_trigger))}</div>` : ""}
            ${trvChips}
            <div class="room-action-row">
              <select class="mode-select active-${ihcEsc(room.room_mode || 'auto')}" data-room-id="${ihcEsc(room.room_id)}">
                ${modeOptions}
              </select>
              ${room.boost_remaining > 0
                ? `<button class="btn-boost" data-room-id="${ihcEsc(room.room_id)}" data-action="boost-cancel" title="Boost beenden" style="background:#ff7043;color:white;border-color:#ff7043">⚡ ${ihcEsc(room.boost_remaining)}min ✕</button>`
                : `<button class="btn-boost" data-room-id="${ihcEsc(room.room_id)}" data-action="boost" title="Boost starten">⚡</button>`}
            </div>
            <div class="feel-row">
              <button class="feel-btn" data-room-id="${ihcEsc(room.room_id)}" data-feel="cold" title="+1 °C für 2 Stunden – IHC lernt mit">🥶 Mir ist kalt</button>
              <button class="feel-btn" data-room-id="${ihcEsc(room.room_id)}" data-feel="warm" title="−1 °C für 2 Stunden – IHC lernt mit">🥵 Mir ist warm</button>
              <button class="feel-btn ask-why" data-ask-topic="why" data-ask-room="${ihcEsc(room.room_id)}" data-ask-room-name="${ihcEsc(room.name)}" data-ask-label="Warum diese Temperatur?" title="Warum diese Temperatur?">💬</button>
            </div>
            ${(room.feel_temp_offset || room.feel_learned_offset || room.person_offset || room.wakeup_active) ? `<div class="feel-badge">${[
              room.feel_temp_offset ? `${room.feel_temp_offset > 0 ? "+" : ""}${ihcEsc(room.feel_temp_offset)} °C auf Wunsch${room.feel_temp_until ? ` bis ${new Date(room.feel_temp_until).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : ""}` : "",
              room.feel_learned_offset ? `${room.feel_learned_offset > 0 ? "+" : ""}${ihcEsc(room.feel_learned_offset)} °C gelernt` : "",
              room.person_offset ? `${room.person_offset > 0 ? "+" : ""}${ihcEsc(room.person_offset)} °C für die Anwesenden` : "",
              room.wakeup_active ? "⏰ warm aufwachen" : "",
            ].filter(Boolean).join(" · ")}${room.feel_temp_offset ? ` <a href="#" data-feel-reset="${ihcEsc(room.room_id)}">zurücksetzen</a>` : ""}</div>` : ""}
            ${footerParts.length ? `<div class="room-footer"><span class="room-footer-meta">${footerParts.join(" · ")}</span></div>` : ""}
          </div>
        </div>`;
    }).join("");

    // Build system banners (compact new style)
    const _demA = (this._stSuffix("sensor", "ihc_gesamtanforderung") || { attributes: {} }).attributes;
    const banners = [
      g.load_shed_active ? `<div class="system-banner warn">⚡ <strong>Lastabwurf aktiv</strong> – Hausleistung über der Grenze, alle Zimmer kurz etwas zurückgenommen</div>` : "",
      g.grid_dimming_active ? `<div class="system-banner warn">⚡ <strong>§14a: Netzbetreiber dimmt</strong> <span>– alle Zimmer etwas zurückgenommen, kein Vorheizen</span></div>` : "",
      g.price_plan && !g.price_plan.now && (g.price_plan.preheating || []).length ? (() => {
        const names = g.price_plan.preheating.map(id => (Object.values(rooms).find(x => x.room_id === id) || {}).name || id);
        return `<div class="system-banner preheat">💶 <strong>Vorheizen vor teurem Strom</strong> · <span>${g.price_plan.source === "tariff" ? "Hochtarif ab" : "teuer ab"}</span> <strong>${ihcEsc(this._clockOf(g.price_plan.start))}</strong> · ${names.map(n => this._esc(n)).join(", ")}</div>`;
      })() : "",
      _demA.startup_grace_active ? `<div class="system-banner warn">⏳ <strong>Startup-Gnadenfrist aktiv</strong> – Heizung gesperrt bis alle Sensoren geladen sind</div>` : "",
      // Sommermodus: mit zugeordnetem Schalter IMMER den aktuellen Status zeigen (an oder aus),
      // ohne Schalter nur wenn die Automatik gerade tatsächlich sperrt.
      g.summer_mode_entity_set
        ? (g.summer_mode
            ? `<div class="system-banner summer" style="display:flex;align-items:center;justify-content:space-between;gap:8px"><span>☀️ <strong>Sommermodus-Schalter: AN</strong> – Heizung gesperrt</span><button id="btn-disable-summer" style="flex-shrink:0;padding:4px 10px;border:none;border-radius:6px;background:rgba(0,0,0,0.15);color:inherit;cursor:pointer;font-size:12px;font-weight:600">❄️ Jetzt heizen</button></div>`
            : `<div class="system-banner" style="background:#2e7d3220;border-left-color:#2e7d32">❄️ <strong>Sommermodus-Schalter: AUS</strong> – Heizung freigegeben</div>`)
        : (g.summer_mode ? `<div class="system-banner summer" style="display:flex;align-items:center;justify-content:space-between;gap:8px"><span>☀️ <strong>Sommerautomatik aktiv</strong> – Heizung gesperrt</span><button id="btn-disable-summer" style="flex-shrink:0;padding:4px 10px;border:none;border-radius:6px;background:rgba(0,0,0,0.15);color:inherit;cursor:pointer;font-size:12px;font-weight:600">❄️ Jetzt heizen</button></div>` : ""),
      // Heizperiode: mit zugeordnetem Schalter IMMER den aktuellen Status zeigen,
      // ohne Schalter nur die Automatik-Zustände (inaktiv / kurzfristig reaktiviert).
      g.heating_period_entity_set
        ? (g.heating_period_active
            ? `<div class="system-banner" style="background:#2e7d3220;border-left-color:#2e7d32">🔥 <strong>Heizperiode-Schalter: AN</strong> – Heizung freigegeben</div>`
            : `<div class="system-banner summer">⏸ <strong>Heizperiode-Schalter: AUS</strong> – Heizung gesperrt · Boost pro Zimmer funktioniert trotzdem</div>`)
        : "",
      !g.heating_period_entity_set && !g.heating_period_active ? `<div class="system-banner summer">🍂 <strong>Heizperiode automatisch inaktiv</strong>${g.heating_period_rolling_avg != null ? ` – Ø ${ihcEsc(g.heating_period_rolling_avg)}°C` : ""} · Boost pro Zimmer funktioniert trotzdem</div>` : "",
      !g.heating_period_entity_set && g.heating_period_active && g.heating_period_auto_active === false ? `<div class="system-banner cold">🌡️ <strong>Heizperiode kurzfristig reaktiviert</strong> – kalter Tag vorhergesagt</div>` : "",
      g.forecast_coldnight_active ? (() => {
        const daysAhead = g.forecast_coldnight_days_ahead ?? 0;
        const when = daysAhead === 0 ? "heute Nacht" : daysAhead === 1 ? "morgen Nacht" : `in ${daysAhead} Tagen`;
        const temp = g.forecast_coldnight_min_temp ?? g.weather_forecast?.forecast_today_min;
        return `<div class="system-banner cold">❄️ <strong>Kälte ${ihcEsc(when)}</strong> – Heizung startet ${ihcEsc(g.forecast_advance_hours ?? 3)}h früher (${ihcEsc(temp)}°C erwartet)</div>`;
      })() : "",
      g.night_setback_active  ? `<div class="system-banner night">🌙 <strong>Nachtabsenkung aktiv</strong> – Temperaturen reduziert</div>` : "",
      g.presence_away_active  ? `<div class="system-banner away">🚶 <strong>Niemand zuhause</strong> – Abwesend-Modus aktiv</div>` : "",
      g.solar_boost > 0       ? `<div class="system-banner solar">🌞 <strong>Solar-Überschuss</strong>${g.solar_power != null ? " · " + ihcEsc(g.solar_power) + " W" : ""} · +${ihcEsc(g.solar_boost)}°C angehoben</div>` : "",
      g.cold_boost > 0        ? `<div class="system-banner cold">🥶 <strong>Kälteboost</strong> – alle Zimmer +${ihcEsc(g.cold_boost)}°C angehoben</div>` : "",
      g.energy_price_eco_active ? `<div class="system-banner price">💶 <strong>Hoher Strompreis</strong>${g.energy_price != null ? " · " + g.energy_price.toFixed(3) + " €/kWh" : ""} – Eco-Absenkung aktiv</div>` : "",
      g.vacation_auto_active  ? `<div class="system-banner vacation">✈️ <strong>Urlaubs-Modus aktiv</strong></div>` : "",
      g.return_preheat_active ? `<div class="system-banner preheat">🏠 <strong>Rückkehr-Vorheizung</strong> – Haus wird aufgeheizt</div>` : "",
      g.guest_mode_active     ? `<div class="system-banner guest">🎉 <strong>Gäste-Modus aktiv</strong>${g.guest_remaining_minutes != null ? ` · noch ${ihcEsc(g.guest_remaining_minutes)} min` : ""}</div>` : "",
      g.weather_forecast && g.weather_forecast.cold_warning ? `<div class="system-banner cold">🥶 <strong>Kältewarnung</strong> – Tiefst heute: ${ihcEsc(g.weather_forecast.forecast_today_min)}°C${g.weather_forecast.forecast_today_max != null ? ` / max. ${ihcEsc(g.weather_forecast.forecast_today_max)}°C` : ""}</div>` : "",
      g.eta_preheat_minutes != null && g.eta_preheat_minutes <= 90 ? `<div class="system-banner eta">🕒 <strong>ETA-Vorheizen</strong> – Ankunft in ~${Math.round(g.eta_preheat_minutes)} min</div>` : "",
    ].filter(Boolean).join("");

    // Hero section
    const trvActive = (g.rooms_demanding || 0) > 0;
    const heatingState = trvActive ? "🔥 Heizt gerade" : "✓ Bereit";
    const heatingCls   = trvActive ? "heating" : "ok";
    const demandNum    = g.total_demand != null ? `${g.total_demand} %` : "—";
    const demandCls    = (g.total_demand || 0) > 0 ? "warn" : "ok";

    // Quick system-mode pills
    const sysModes = [
      ["auto","⚙️","Automatisch"], ["heat","🔥","Heizen"],
      ["away","🚶","Abwesend"], ["vacation","✈️","Urlaub"], ["off","⛔","Aus"], ["guest","🎉","Gäste"],
    ];
    const modeDisplay = SYSTEM_MODE_LABELS[g.system_mode] || g.system_mode;

    const heroSection = `
      <div class="overview-hero">
        <div class="hero-card state-${ihcEsc(heatingCls)}">
          <div class="hero-label">Heizung</div>
          <div class="hero-value ${ihcEsc(heatingCls)}">${ihcEsc(heatingState)}</div>
          <div class="hero-sub">${g.rooms_demanding ? `${ihcEsc(g.rooms_demanding)} Zimmer ${g.rooms_demanding === 1 ? "wird" : "werden"} geheizt` : "Alle Zimmer sind warm genug"}</div>
        </div>
        <div class="hero-card state-${ihcEsc(demandCls)}">
          <div class="hero-label">Gesamtanforderung</div>
          <div class="hero-value ${ihcEsc(demandCls)}">${ihcEsc(demandNum)}</div>
          ${(() => {
            const showRuntime = this._lsGet("ihc_show_runtime") !== "false";
            const showCosts   = this._lsGet("ihc_show_costs") !== "false";
            if (!showRuntime && !showCosts) return "";
            const parts = [];
            if (showRuntime && g.heating_runtime_today > 0) parts.push(`⏱ ${g.heating_runtime_today} min`);
            if (showCosts && g.energy_today_kwh > 0) parts.push(this._costStr(g.energy_today_kwh, g.static_energy_price));
            return parts.length ? `<div class="hero-sub">${parts.join(" · ")}</div>` : "";
          })()}
        </div>
        <div class="hero-card">
          <div class="hero-label">Außen</div>
          <div class="hero-value" style="font-size:20px">
            ${g.outdoor_temp != null ? ihcEsc(g.outdoor_temp) + " °C" : "—"}
            ${g.curve_correction != null ? `<span style="font-size:13px;font-weight:400;color:var(--secondary-text-color);margin-left:4px" title="Wetter-Korrektur: so viel wärmer (+) oder kühler (−) als ihre Wohlfühltemperatur heizen die Zimmer gerade">→ ${ihcEsc((g.curve_correction > 0 ? "+" : g.curve_correction < 0 ? "−" : "±") + Math.abs(g.curve_correction).toFixed(1))} K</span>` : ""}
          </div>
          ${g.efficiency_score != null ? `<div class="hero-sub">Effizienz: <strong style="color:${g.efficiency_score >= 80 ? "#66bb6a" : g.efficiency_score >= 50 ? "#ffa726" : "#ef5350"}">${g.efficiency_score.toFixed(0)} %</strong></div>` : ""}
        </div>
      </div>
      <div class="system-mode-row">
        <span class="system-mode-label">Modus:</span>
        ${sysModes.map(([k, icon, label]) =>
          `<button class="sysmode-pill active-${g.system_mode === k ? k : ''}" data-sysmode="${k}"
            title="${label}">${ihcEsc(icon)} ${label}</button>`
        ).join("")}
      </div>`;

    // Secondary stats (weather + yesterday)
    const statsGrid = `
      <div class="status-grid">
        ${g.weather_forecast ? (() => {
          const fc = g.weather_forecast;
          const wc = WEATHER_CONDITIONS[fc.condition] || { label: fc.condition || "—", icon: "🌡️" };
          const fmt = v => (v == null || v === "" ? "–" : `${Math.sign(Number(v)) * Math.round(Math.abs(Number(v))) || 0}°`);
          let wdFmt = null;
          try { wdFmt = new Intl.DateTimeFormat(this._lang(), { weekday: "short" }); } catch (e) { /* old browser */ }
          const dayLabel = (d, i) => {
            if (i === 0) return "Heute";
            const dt = d.datetime ? new Date(d.datetime) : null;
            return dt && !isNaN(dt) && wdFmt ? wdFmt.format(dt).replace(/\.$/, "") : `+${i}`;
          };
          const fcDays = (fc.forecast || []).slice(0, 3).map((d, i) => {
            const dc = WEATHER_CONDITIONS[d.condition] || { icon: "🌡️", label: d.condition || "" };
            return `<div class="wx-day" title="${ihcEsc(dc.label || "")}">
              <span class="wx-day-label">${ihcEsc(dayLabel(d, i))}</span>
              <span class="wx-day-icon">${ihcEsc(dc.icon)}</span>
              <span class="wx-day-temp"><b>${ihcEsc(fmt(d.max))}</b> <span>${ihcEsc(fmt(d.min))}</span></span>
            </div>`;
          }).join("");
          const now = fc.current_temp != null ? fc.current_temp : g.outdoor_temp;
          return `<div class="status-item wx-tile" title="Wettervorhersage 3 Tage">
            <div class="wx-now">
              <div class="status-label">Wetter</div>
              <div class="wx-now-main"><span class="wx-now-icon">${ihcEsc(wc.icon)}</span>${now != null ? `<span class="wx-now-temp">${ihcEsc(fmt(now))}</span>` : ""}</div>
              <div class="wx-now-label">${ihcEsc(wc.label)}</div>
            </div>
            ${fcDays ? `<div class="wx-days">${fcDays}</div>` : ""}
          </div>`;
        })() : ""}
        ${g.solar_power != null ? `<div class="status-item">
          <div class="status-label">Solar</div>
          <div class="status-value" style="color:#f9a825">${ihcEsc(g.solar_power)} W</div>
          ${g.solar_boost > 0 ? `<div style="font-size:10px;color:#f9a825">+${ihcEsc(g.solar_boost)}°C Boost</div>` : ""}
        </div>` : ""}
        ${g.energy_price != null ? `<div class="status-item">
          <div class="status-label">Strompreis</div>
          <div class="status-value" style="color:${g.energy_price_eco_active ? "#ef5350" : "#66bb6a"}">${g.energy_price.toFixed(3)}</div>
          <div style="font-size:10px;color:var(--secondary-text-color)">€/kWh</div>
        </div>` : ""}
        ${g.heating_runtime_yesterday > 0 && this._lsGet("ihc_show_energy") !== "false" ? `<div class="status-item" title="Gestriger Verbrauch">
          <div class="status-label">Gestern</div>
          <div class="status-value ${g.energy_today_kwh > g.energy_yesterday_kwh ? "on" : "ok"}" style="font-size:13px">${this._costStr(g.energy_yesterday_kwh, g.static_energy_price)}</div>
        </div>` : ""}
        ${g.outdoor_humidity != null ? `<div class="status-item">
          <div class="status-label">Außenfeuchte</div>
          <div class="status-value">${g.outdoor_humidity.toFixed(0)} %</div>
        </div>` : ""}
      </div>`;

    // v3.0.0 – „Frag deine Heizung“: opens the ask modal (08_modals.js); a chip for the
    // room furthest below its target when one is clearly too cold
    const coldest = Object.values(rooms)
      .filter(r => r.current_temp != null && r.target_temp != null && !r.window_open
                   && r.target_temp - r.current_temp >= 1)
      .sort((a, b) => (b.target_temp - b.current_temp) - (a.target_temp - a.current_temp))[0];
    const askBar = `
      <div class="ask-bar">
        <button class="ask-open" data-ask-open>💬 <span>Frag deine Heizung …</span></button>
        <button class="set-chip" data-ask-topic="status">Was macht die Heizung gerade?</button>
        <button class="set-chip" data-ask-topic="problems">Ist alles in Ordnung?</button>
        ${coldest ? `<button class="set-chip" data-ask-topic="why" data-ask-room="${ihcEsc(coldest.room_id)}" data-ask-room-name="${ihcEsc(coldest.name)}">🥶 <span>${this._esc(coldest.name)}</span> – <span>Warum so kalt?</span></button>` : ""}
      </div>`;

    // v2.6 – first-run welcome: one click to a working setup
    if (Object.keys(rooms).length === 0) {
      const found = this._discoverRooms().filter(r => !r.exists);
      content.innerHTML = `
        <div class="card welcome">
          <div style="font-size:42px">🔥</div>
          <h2>Willkommen bei Intelligent Heating Control</h2>
          <p>Du brauchst nur deine Heizkörperthermostate – alles andere (Raumthermometer, Fensterkontakte, Feuchtesensoren …) ist optional und macht IHC nur noch genauer.</p>
          ${found.length
            ? `<p><b>${ihcEsc(found.length)} Zimmer mit Thermostaten</b> wurden in deinen Home-Assistant-Bereichen gefunden: ${found.slice(0, 6).map(r => this._esc(r.name)).join(", ")}${found.length > 6 ? " …" : ""}</p>`
            : `<p>Tipp: Weise deine Thermostate in Home Assistant einem Bereich zu – dann findet IHC sie automatisch.</p>`}
          <div class="btn-row">
            ${found.length ? `<button class="btn btn-primary" id="welcome-discover">🔍 Zimmer automatisch anlegen</button>` : ""}
            <button class="btn ${found.length ? "btn-secondary" : "btn-primary"}" id="welcome-add">+ Zimmer manuell anlegen</button>
          </div>
        </div>`;
      content.querySelector("#welcome-discover")?.addEventListener("click", () => this._showDiscoverRoomsModal());
      content.querySelector("#welcome-add")?.addEventListener("click", () => this._showAddRoomModal());
      return;
    }

    content.innerHTML = `

      ${banners}
      ${heroSection}
      ${statsGrid}
      ${askBar}
      <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.7px;color:var(--secondary-text-color);margin-bottom:10px">${ihcEsc(sortedRooms.length)} Zimmer</div>
      <div class="rooms-grid">${roomCards}</div>
    `;

    // Summer mode quick-disable button
    const btnDisableSummer = content.querySelector("#btn-disable-summer");
    if (btnDisableSummer) {
      btnDisableSummer.addEventListener("click", () => {
        this._callService("update_global_settings", { summer_mode_enabled: false });
        this._toast("☀️ Sommerautomatik deaktiviert – Heizung freigegeben");
        setTimeout(() => { if (this._activeTab === "overview" && !this._modalOpen) this._renderTabContent(); }, 400);
      });
    }

    // Sysmode-pill buttons (system mode quick-select in hero section)
    content.querySelectorAll(".sysmode-pill[data-sysmode]").forEach(btn => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.sysmode;
        // Optimistic UI: immediately highlight selected pill
        content.querySelectorAll(".sysmode-pill").forEach(b => { b.className = "sysmode-pill"; });
        btn.className = `sysmode-pill active-${mode}`;
        this._callService("set_system_mode", { mode }).then(() => {
          setTimeout(() => { if (this._activeTab === "overview" && !this._modalOpen) this._renderTabContent(); }, 400);
        });
        this._toast(`✓ Systemmodus: ${SYSTEM_MODE_LABELS[mode] || mode}`);
      });
    });

    // Mode select changes
    content.querySelectorAll(".mode-select[data-room-id]").forEach(sel => {
      sel.addEventListener("change", () => {
        const roomId = sel.dataset.roomId;
        if (!roomId) return;
        const m = sel.value;
        // Optimistic UI: update class immediately
        sel.className = `mode-select active-${m}`;
        this._callService("set_room_mode", { id: roomId, mode: m }).then(() => {
          setTimeout(() => { if (this._activeTab === "overview" && !this._modalOpen) this._renderTabContent(); }, 1200);
        });
        this._toast(`✓ Modus: ${MODE_LABELS[m] || m}`);
      });
    });

    this._bindAskButtons(content);

    // v2.6 – "Mir ist kalt / warm"
    content.querySelectorAll(".feel-btn[data-room-id]").forEach(btn => {
      btn.addEventListener("click", () => {
        const cold = btn.dataset.feel === "cold";
        this._callService("feel", { id: btn.dataset.roomId, feeling: btn.dataset.feel }).then(() => {
          setTimeout(() => { if (this._activeTab === "overview" && !this._modalOpen) this._renderTabContent(); }, 1200);
        });
        this._toast(cold ? "🥶 +1 °C für 2 Stunden – IHC merkt sich das" : "🥵 −1 °C für 2 Stunden – IHC merkt sich das");
      });
    });
    content.querySelectorAll("[data-feel-reset]").forEach(link => {
      link.addEventListener("click", e => {
        e.preventDefault();
        this._callService("feel", { id: link.dataset.feelReset, feeling: "reset" });
        this._toast("↩ Zurückgesetzt");
      });
    });

    // Boost buttons
    content.querySelectorAll(".btn-boost[data-room-id]").forEach(btn => {
      btn.addEventListener("click", () => {
        const roomId = btn.dataset.roomId;
        if (!roomId) return;
        const isCancel = btn.dataset.action === "boost-cancel";
        if (isCancel) {
          this._callService("boost_room", { id: roomId, cancel: true }).then(() => {
            setTimeout(() => { if (this._activeTab === "overview" && !this._modalOpen) this._renderTabContent(); }, 1200);
          });
          this._toast("✓ Boost beendet");
        } else {
          const rooms = this._getRoomData();
          const room  = Object.values(rooms).find(r => r.room_id === roomId);
          const dur  = room?.boost_default_duration || 60;
          this._callService("boost_room", { id: roomId, duration_minutes: dur }).then(() => {
            setTimeout(() => { if (this._activeTab === "overview" && !this._modalOpen) this._renderTabContent(); }, 1200);
          });
          this._toast(`⚡ Boost aktiviert (${dur} min)`);
        }
      });
    });
  }
