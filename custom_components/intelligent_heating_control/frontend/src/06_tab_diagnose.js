/**
 * 06_tab_diagnose.js
 * IHC Frontend – Diagnose / Übersicht Tab
 * Contains: _renderDiagnose
 */
  // ── Übersicht (Diagnose) Tab ────────────────────────────────────────────────

  _renderDiagnose(content) {
    const g   = this._getGlobal();
    const dem = this._stSuffix("sensor", "ihc_gesamtanforderung") || { attributes: {} };
    const a   = dem.attributes;
    const systemSel = this._stSuffix("select", "ihc_systemmodus");
    const curMode   = systemSel ? systemSel.state : "auto";
    const rooms = this._getRoomData();
    const roomList = Object.values(rooms);

    const activeBadge = (label, cls = "") => `<span class="ihc-card-badge ${cls}">${label}</span>`;
    const fmt = (v, unit = "—") => (v !== null && v !== undefined && !isNaN(v)) ? `${v}${unit}` : "—";

    // Active flags
    const flags = [
      a.startup_grace_active    ? {icon:"⏳", label:`Startup-Gnadenfrist · Sensoren werden geladen`, cls:"warn"} : null,
      g.heating_active          ? {icon:"🔥", label:"Heizung aktiv",    cls:"warn"} : null,
      g.night_setback_active    ? {icon:"🌙", label:"Nachtabsenkung",    cls:""} : null,
      g.summer_mode             ? {icon:"☀️", label:"Sommer-Modus",      cls:"warn"} : null,
      g.presence_away_active    ? {icon:"🚶", label:"Anwesenheit: Abwesend", cls:"warn"} : null,
      g.guest_mode_active       ? {icon:"🎉", label:`Gäste-Modus${g.guest_remaining_minutes != null ? " · " + g.guest_remaining_minutes + "min" : ""}`, cls:"info"} : null,
      g.vacation_auto_active    ? {icon:"✈️", label:"Urlaubs-Modus",      cls:"info"} : null,
      g.return_preheat_active   ? {icon:"🏠", label:"Rückkehr-Vorheizen", cls:"info"} : null,
      g.solar_boost > 0         ? {icon:"⚡", label:`Solar-Boost +${g.solar_boost}°`, cls:"info"} : null,
      g.energy_price_eco_active ? {icon:"💶", label:"Preis-Eco aktiv",   cls:"warn"} : null,
      g.cold_boost > 0          ? {icon:"❄️", label:`Kälte-Boost +${g.cold_boost}°`, cls:""} : null,
      (g.eta_preheat_minutes != null && g.eta_preheat_minutes <= 90) ? {icon:"🕒", label:`ETA ${Math.round(g.eta_preheat_minutes)} min`, cls:"info"} : null,
    ].filter(Boolean);

    const flagsHtml = flags.length
      ? flags.map(f => `<span class="ihc-card-badge ${ihcEsc(f.cls)}" style="font-size:13px;padding:5px 12px">${ihcEsc(f.icon)} ${ihcEsc(f.label)}</span>`).join("")
      : `<span style="color:var(--secondary-text-color);font-size:13px">Keine aktiven Übersteuerungen</span>`;

    // Room status table
    const fmtT = v => (v != null && !isNaN(v)) ? parseFloat(v).toFixed(1) + " °C" : "—";
    // Check if any room has TRV or humidity data → show extra columns
    const hasTrvData = roomList.some(r => r.trv_raw_temp != null || (r.trv_avg_valve != null && r.trv_avg_valve > 0));
    const hasHumidity = roomList.some(r => r.trv_humidity != null || (r.mold && r.mold.humidity != null));
    const hasCo2 = roomList.some(r => r.co2_ppm > 0);
    const hasRuntime = roomList.some(r => r.runtime_today_minutes > 0);

    // ETA preheat section (only when enabled)
    const etaSection = (() => {
      if (!a.eta_preheat_enabled) return "";
      const presEntities = a.presence_entities || [];
      const isActive = g.eta_preheat_minutes != null && g.eta_preheat_minutes <= 90;

      // Read ETA from presence entity attributes directly
      const etaRows = presEntities.map(eid => {
        const st = this._hass?.states[eid];
        const name = st?.attributes?.friendly_name || eid;
        const arrStr = st?.attributes?.estimated_arrival_time;
        if (!arrStr) return { name, eid, mins: null, time: null };
        const arrival = new Date(arrStr);
        const mins = Math.round((arrival - new Date()) / 60000);
        if (mins < 0 || mins > 120) return { name, eid, mins: null, time: null };
        const time = arrival.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
        return { name, eid, mins, time };
      });

      const preheatingRooms = roomList.filter(r => r.source === "preheat");

      const rowsHtml = etaRows.map(r => `
        <tr>
          <td style="padding:5px 8px;border-bottom:1px solid var(--divider-color);font-weight:500">${this._esc(r.name)}</td>
          <td style="padding:5px 8px;border-bottom:1px solid var(--divider-color)">
            ${r.time ? ihcEsc(r.time) + " Uhr" : `<span style="color:var(--secondary-text-color)">keine ETA</span>`}
          </td>
          <td style="padding:5px 8px;border-bottom:1px solid var(--divider-color)">
            ${r.mins != null
              ? `<span style="font-weight:700;color:${r.mins <= 30 ? "#e53935" : r.mins <= 60 ? "#fb8c00" : "#43a047"}">~${ihcEsc(r.mins)} min</span>`
              : `<span style="color:var(--secondary-text-color);font-size:11px">außerhalb Fenster (0–120 min)</span>`}
          </td>
        </tr>`).join("");

      return `
      <details class="ihc-card" ${isActive ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🕒 ETA-Vorheizen
            ${isActive
              ? activeBadge(`Ankunft ~${Math.round(g.eta_preheat_minutes)} min`, "info")
              : ""}
          </span>
        </summary>
        <div class="ihc-card-body">
          <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
            Liest <code>estimated_arrival_time</code> aus den konfigurierten Anwesenheits-Entitäten.
            Benötigt <em>Google Maps Travel Time</em> oder <em>Waze Travel Time</em> in HA.
            IHC startet das Vorheizen wenn eine Ankunft ≤ 90 min bevorsteht.
          </p>
          ${etaRows.length ? `
          <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:14px">
            <thead>
              <tr style="color:var(--secondary-text-color);font-size:11px;text-transform:uppercase">
                <th style="text-align:left;padding:5px 8px;border-bottom:2px solid var(--divider-color)">Person</th>
                <th style="text-align:left;padding:5px 8px;border-bottom:2px solid var(--divider-color)">Ankunft</th>
                <th style="text-align:left;padding:5px 8px;border-bottom:2px solid var(--divider-color)">In Minuten</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>` : `
          <div style="color:var(--secondary-text-color);font-size:13px;margin-bottom:12px">
            Keine Person-Entitäten konfiguriert (→ Einstellungen → Anwesenheitserkennung).
          </div>`}
          ${preheatingRooms.length ? `
          <div style="font-size:12px;font-weight:600;margin-bottom:6px">🔥 Zimmer werden vorgeheizt:</div>
          <div style="display:flex;flex-wrap:wrap;gap:6px">
            ${preheatingRooms.map(r =>
              `<span style="background:color-mix(in srgb,#ef5350 15%,transparent);padding:3px 10px;border-radius:12px;font-size:12px">
                ⏱ ${this._esc(r.name)} → ${r.target_temp != null ? ihcEsc(r.target_temp) + " °C" : "—"}
              </span>`).join("")}
          </div>` : `
          <div style="font-size:12px;color:var(--secondary-text-color)">
            ℹ️ Kein Zimmer wird aktuell vorgeheizt.
            ${!isActive ? " Vorheizen startet sobald eine Ankunft ≤ 90 min erkannt wird." : ""}
          </div>`}
        </div>
      </details>`;
    })();

    const roomRows = roomList.map(r => {
      const demColor = this._demandColor(r.demand);
      const modeLabel = MODE_ICONS[r.room_mode] + " " + (MODE_LABELS[r.room_mode] || r.room_mode);
      // Show effective target temp for current mode
      let effTemp = null;
      if (r.room_mode === "comfort") effTemp = r.comfort_temp_eff;
      else if (r.room_mode === "eco")     effTemp = r.eco_temp_eff;
      else if (r.room_mode === "sleep")   effTemp = r.sleep_temp_eff;
      else if (r.room_mode === "away")    effTemp = r.away_temp_eff;
      const effHtml = effTemp != null ? `<span style="font-size:10px;color:var(--secondary-text-color);margin-left:2px">(→${parseFloat(effTemp).toFixed(1)})</span>` : "";

      // Humidity: dedicated room sensor first (matches the dashboard card and the
      // mold check), TRV reading only as fallback - the TRV sits at the radiator.
      const humidity = r.humidity != null ? r.humidity : (r.trv_humidity != null ? r.trv_humidity : (r.mold?.humidity ?? null));
      const moldRisk = r.mold && r.mold.risk;

      // Status cell: window, boost, anomaly, mold, CO2
      const statusParts = [];
      if (r.window_open)        statusParts.push("🪟 Fenster");
      if (r.boost_remaining > 0) statusParts.push(`⚡ Boost ${r.boost_remaining}min`);
      if (r.anomaly === "sensor_stuck") statusParts.push("⚠️ Sensor hängt");
      if (r.anomaly === "temp_drop")    statusParts.push("⚠️ Temp-Abfall");
      if (moldRisk)             statusParts.push(`💧 Schimmel!`);
      if (r.ventilation?.level === "urgent") statusParts.push("🪟❗ Lüften");

      return `<tr>
        <td style="font-weight:500;padding:6px 8px;border-bottom:1px solid var(--divider-color)">${this._esc(r.name)}</td>
        <td style="padding:6px 8px;border-bottom:1px solid var(--divider-color)">
          <div style="font-size:13px">${r.current_temp != null ? ihcEsc(r.current_temp) + " °C" : "—"}</div>
          ${r.trv_raw_temp != null && hasTrvData ? `<div style="font-size:10px;color:#e65100;margin-top:1px" title="TRV-Rohtemperatur">TRV: ${parseFloat(r.trv_raw_temp).toFixed(1)}°</div>` : ""}
        </td>
        <td style="padding:6px 8px;border-bottom:1px solid var(--divider-color)">${r.source === "system_off" ? "Aus" : (r.target_temp != null ? ihcEsc(r.target_temp) + " °C" : "—")}${effHtml}</td>
        <td style="padding:6px 8px;border-bottom:1px solid var(--divider-color)">
          <div style="display:flex;align-items:center;gap:6px">
            <div style="width:40px;height:7px;border-radius:4px;background:var(--divider-color)">
              <div style="width:${Math.min(r.demand,100)}%;height:100%;border-radius:4px;background:${ihcEsc(demColor)}"></div>
            </div>
            <span style="font-size:12px;color:${ihcEsc(demColor)};font-weight:600">${ihcEsc(r.demand)}%</span>
          </div>
          ${r.trv_avg_valve > 0 && hasTrvData ? `<div style="font-size:10px;color:#1565c0;margin-top:2px" title="Durchschn. Ventilöffnung">Ventil: ${Math.round(r.trv_avg_valve)}%</div>` : ""}
        </td>
        ${hasHumidity ? `<td style="padding:6px 8px;border-bottom:1px solid var(--divider-color);font-size:12px">
          ${humidity != null ? `<span style="${moldRisk ? "color:#c62828;font-weight:600" : "color:var(--secondary-text-color)"}" title="${moldRisk ? "⚠️ Schimmelrisiko!" : "Luftfeuchtigkeit"}">💧 ${Math.round(humidity)}%</span>` : "—"}
        </td>` : ""}
        ${hasCo2 ? `<td style="padding:6px 8px;border-bottom:1px solid var(--divider-color);font-size:12px">
          ${r.co2_ppm > 0 ? `<span style="color:${r.co2_ppm > (r.co2_threshold_bad || 1200) ? "#c62828" : r.co2_ppm > (r.co2_threshold_good || 800) ? "#fb8c00" : "#43a047"}" title="CO₂-Konzentration">🌬️ ${ihcEsc(r.co2_ppm)}</span>` : "—"}
          ${r.co2_ventilation_eta_minutes != null && r.co2_ventilation_eta_minutes <= 30
            ? `<div><span style="font-size:10px;padding:1px 4px;border-radius:6px;background:${r.co2_ventilation_eta_minutes <= 5 ? 'color-mix(in srgb,#ef5350 20%,transparent)' : 'color-mix(in srgb,#fb8c00 20%,transparent)'};color:var(--primary-text-color)" title="Geschätzte Zeit bis CO₂-Grenzwert">💨 ${r.co2_ventilation_eta_minutes <= 0 ? 'Jetzt!' : r.co2_ventilation_eta_minutes.toFixed(0) + ' min'}</span></div>`
            : ""}
        </td>` : ""}
        <td style="font-size:12px;padding:6px 8px;border-bottom:1px solid var(--divider-color)">${ihcEsc(modeLabel)}</td>
        <td style="font-size:12px;padding:6px 8px;border-bottom:1px solid var(--divider-color);color:var(--secondary-text-color)">${statusParts.length ? statusParts.join(" · ") : ""}</td>
        ${hasRuntime ? `<td style="font-size:11px;padding:6px 8px;border-bottom:1px solid var(--divider-color);color:var(--secondary-text-color)">${r.runtime_today_minutes > 0 ? `⏱ ${ihcEsc(r.runtime_today_minutes)} min` : ""}</td>` : ""}
      </tr>`;
    }).join("");

    content.innerHTML = `
      <!-- ── Systemmodus & Schnellsteuerung ────────────────── -->
      <details class="ihc-card" open>
        <summary>
          <span class="ihc-card-title">🏠 Betriebsmodus</span>
        </summary>
        <div class="ihc-card-body">
          <div class="form-group">
            <label class="form-label">System-Modus manuell setzen</label>
            <div class="form-row">
              <select class="form-select" id="diag-system-mode-select">
                ${Object.entries(SYSTEM_MODE_LABELS)
                  .map(([k, v]) => `<option value="${k}" ${curMode === k || curMode === v ? "selected" : ""}>${v}</option>`)
                  .join("")}
              </select>
              <button class="btn btn-primary" id="diag-set-system-mode">Setzen</button>
            </div>
          </div>
        </div>
      </details>

      <!-- ── Aktive Zustände ─────────────────────────────────── -->
      <details class="ihc-card" open>
        <summary>
          <span class="ihc-card-title">🔔 Aktive Zustände &amp; Overrides</span>
        </summary>
        <div class="ihc-card-body">
          <div style="display:flex;flex-wrap:wrap;gap:8px;padding:4px 0">
            ${flagsHtml}
          </div>
          ${g.guest_mode_active ? `
          <div style="margin-top:10px">
            <button class="btn btn-secondary" id="diag-deactivate-guest">✕ Gäste-Modus beenden</button>
          </div>` : ""}
        </div>
      </details>

      ${etaSection}

      <!-- ── Messwerte ───────────────────────────────────────── -->
      <details class="ihc-card" open>
        <summary>
          <span class="ihc-card-title">📡 Aktuelle Messwerte</span>
        </summary>
        <div class="ihc-card-body">
          <div class="settings-grid">
            <div class="settings-item">
              <label>Außentemperatur</label>
              <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${fmt(g.outdoor_temp, " °C")}</div>
            </div>
            <div class="settings-item">
              <label>Gesamtanforderung</label>
              <div style="font-size:22px;font-weight:700;color:${this._demandColor(g.total_demand ?? 0)}">${fmt(g.total_demand, " %")}</div>
            </div>
            <div class="settings-item">
              <label>Zimmer mit Anforderung</label>
              <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${ihcEsc(g.rooms_demanding)}</div>
            </div>
            ${g.curve_correction != null ? `
            <div class="settings-item">
              <label>Wetter-Korrektur (Raumtemperatur-Kurve)</label>
              <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${ihcEsc((g.curve_correction > 0 ? "+" : g.curve_correction < 0 ? "−" : "±") + Math.abs(g.curve_correction).toFixed(1))} K</div>
              <span class="form-hint">auf die Wohlfühltemperatur jedes Zimmers · 0 bei 10 °C draußen</span>
            </div>` : ""}
            ${g.solar_power != null ? `
            <div class="settings-item">
              <label>Solarleistung</label>
              <div style="font-size:22px;font-weight:700;color:#f9a825">${ihcEsc(g.solar_power)} W</div>
            </div>` : ""}
            ${g.energy_price != null ? `
            <div class="settings-item">
              <label>Aktueller Energiepreis</label>
              <div style="font-size:22px;font-weight:700;color:${g.energy_price_eco_active ? "#c62828" : "#43a047"}">${g.energy_price.toFixed(3)} €/kWh</div>
            </div>` : ""}
            ${g.outdoor_humidity != null ? `
            <div class="settings-item">
              <label>Außenluftfeuchtigkeit</label>
              <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${g.outdoor_humidity.toFixed(0)} %</div>
            </div>` : ""}
          </div>
        </div>
      </details>

      <!-- ── Heute & Gestern ────────────────────────────────── -->
      <details class="ihc-card" open>
        <summary>
          <span class="ihc-card-title">📊 Energie &amp; Laufzeit</span>
        </summary>
        <div class="ihc-card-body">
          <div class="settings-grid">
            <div class="settings-item">
              <label>Heizlaufzeit heute</label>
              <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${ihcEsc(g.heating_runtime_today)} min</div>
            </div>
            <div class="settings-item">
              <label>Energie heute</label>
              <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${this._kwh(g.energy_today_kwh)} kWh</div>
            </div>
            ${g.heating_runtime_yesterday > 0 ? `
            <div class="settings-item">
              <label>Laufzeit gestern</label>
              <div style="font-size:18px;font-weight:600;color:var(--secondary-text-color)">${ihcEsc(g.heating_runtime_yesterday)} min</div>
            </div>` : ""}
            ${g.energy_yesterday_kwh > 0 ? `
            <div class="settings-item">
              <label>Energie gestern</label>
              <div style="font-size:18px;font-weight:600;color:var(--secondary-text-color)">${this._kwh(g.energy_yesterday_kwh)} kWh</div>
            </div>` : ""}
            ${g.efficiency_score != null ? `
            <div class="settings-item">
              <label>Effizienz-Score</label>
              <div style="font-size:22px;font-weight:700;color:${g.efficiency_score >= 80 ? "#43a047" : g.efficiency_score >= 60 ? "#fb8c00" : "#e53935"}">${g.efficiency_score.toFixed(0)} / 100</div>
            </div>` : ""}
          </div>
          <div class="btn-row" style="margin-top:12px">
            <button class="btn btn-secondary" id="diag-reset-stats">🗑 Statistik zurücksetzen</button>
          </div>
        </div>
      </details>

      <!-- ── Spar-Bilanz (v2.7) ─────────────────────────────── -->
      ${(() => {
        const sv = g.savings;
        if (!sv) return "";
        const names = { window: "🪟 Fenster-Pausen", away: "🚶 Abwesenheit", vacation: "✈️ Urlaub",
          schedule: "🌙 Zeitplan & Nacht", saving: "💶 Spar-Regler", afterheat: "♨️ Restwärme" };
        const cats = Object.entries(sv.by_category || {}).filter(([, v]) => v >= 0.1).sort((a, b) => b[1] - a[1]);
        const max = cats.length ? cats[0][1] : 1;
        return `
      <details class="ihc-card" open>
        <summary><span class="ihc-card-title">💶 Spar-Bilanz (dieser Monat)</span></summary>
        <div class="ihc-card-body">
          <div style="display:flex;gap:24px;flex-wrap:wrap;margin-bottom:10px">
            <div><div style="font-size:11px;color:var(--secondary-text-color)">Durch IHC gespart</div>
              <div style="font-size:22px;font-weight:700;color:#43a047">${this._kwh(sv.total_kwh)} kWh${sv.total_eur != null ? ` <span style="font-size:15px">≈ ${sv.total_eur.toFixed(2)} €</span>` : ""}</div></div>
            <div><div style="font-size:11px;color:var(--secondary-text-color)">Verbrauch bisher</div>
              <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${this._kwh(sv.consumption_kwh)} kWh</div></div>
            ${sv.prev_month ? `<div><div style="font-size:11px;color:var(--secondary-text-color)">Vormonat gespart</div>
              <div style="font-size:18px;font-weight:600;color:var(--secondary-text-color)">${this._kwh(sv.prev_total_kwh)} kWh</div></div>` : ""}
          </div>
          ${cats.length ? cats.map(([c, v]) => `
            <div style="display:flex;align-items:center;gap:8px;font-size:13px;margin:3px 0">
              <span style="min-width:150px">${ihcEsc(names[c] || c)}</span>
              <div style="flex:1;height:8px;background:var(--divider-color);border-radius:4px;overflow:hidden">
                <div style="width:${Math.round(v / max * 100)}%;height:100%;background:#43a047"></div></div>
              <span style="min-width:70px;text-align:right">${this._kwh(v)} kWh</span>
            </div>`).join("") : `<div style="font-size:13px">Noch nichts gezählt – gezählt wird, sobald geheizt werden müsste.</div>`}
          <div class="form-hint" style="margin-top:8px">Verglichen mit einem Thermostat, das immer die Wohlfühltemperatur hält. Schätzung aus Heizkörperleistung und Außentemperatur.</div>
        </div>
      </details>`;
      })()}

      <!-- ── Raumphysik (v2.8) ─────────────────────────────── -->
      ${(() => {
        const rooms = roomList.filter(r => r.thermal_model || r.mould_index != null || r.setback_advice);
        if (!rooms.length) return "";
        const noteTxt = { ok: "passt", heavy: "schweres Zimmer – Absenkung bringt wenig", heatpump: "Wärmepumpe – flach absenken (max. 2 °C)", too_deep: "tiefer als das Zimmer nachts abkühlt" };
        const lvl = { ok: "✓", watch: "⚠️ beobachten", risk: "🍄 Gefahr" };
        return `
      <details class="ihc-card">
        <summary><span class="ihc-card-title">🔬 Raumphysik</span></summary>
        <div class="ihc-card-body">
          <div style="overflow-x:auto"><table class="diag-table" style="width:100%;font-size:12px">
            <tr><th>Zimmer</th><th>Zeitkonstante</th><th>Aufheizen auf Komfort</th><th>in 3 h</th><th>Ecke rF</th><th>Schimmel-Index</th><th>Absenkung</th></tr>
            ${rooms.map(r => { const m = r.thermal_model || {}; const sb = r.setback_advice || {}; return `<tr>
              <td>${ihcEsc(r.name)}</td>
              <td>${m.tau_h != null ? ihcEsc(m.tau_h) + " h" : (sb.tau_h != null ? ihcEsc(sb.tau_h) + " h" : "–")}</td>
              <td>${r.model_warmup_minutes != null ? ihcEsc(r.model_warmup_minutes) + " min" : "–"}</td>
              <td>${m.forecast_3h != null ? ihcEsc(m.forecast_3h) + " °C" : "–"}</td>
              <td>${r.surface_rh != null ? ihcEsc(r.surface_rh) + " %" : "–"}</td>
              <td>${r.mould_index != null ? ihcEsc(r.mould_index) + " " + ihcEsc(lvl[r.mould_level] || "") : "–"}</td>
              <td>${sb.recommended_k != null ? "max. " + ihcEsc(sb.recommended_k) + " °C · ≈" + ihcEsc(sb.saving_pct) + " % · " + ihcEsc(noteTxt[sb.note] || sb.note) : "–"}</td>
            </tr>`; }).join("")}
          </table></div>
          <div class="form-hint" style="margin-top:8px">Zeitkonstante = wie träge das Zimmer ist (aus einem gelernten Wärmemodell). Ecke rF = Feuchte an der kältesten Wandstelle (DIN 4108-2); Schimmel wächst erst, wenn sie lange über 80 % liegt (Index 0–6, finnisches VTT-Modell). Absenkung = wie tief Eco/Schlafen in 8 h sinnvoll ist.</div>
        </div>
      </details>`;
      })()}

      <!-- ── Manuelle Eingriffe (v2.7.1) ───────────────────── -->
      ${(g.manual_log || []).length ? `
      <details class="ihc-card">
        <summary><span class="ihc-card-title">✋ Manuelle Eingriffe (zuletzt)</span></summary>
        <div class="ihc-card-body">
          ${g.manual_log.map(t => `<div style="font-size:13px;margin:3px 0">${ihcEsc(this._manualCauseText(t, true))}</div>`).join("")}
          <div class="form-hint" style="margin-top:8px">„Am Thermostat gedreht“ = mehrere Schritte direkt am Gerät. „Am Thermostat oder in der Hersteller-App“ = ein einzelner Sprung ohne Home Assistant – das kann auch der Zeitplan oder die Fenstererkennung des Thermostats selbst sein.</div>
        </div>
      </details>` : ""}

      <!-- ── Zimmer-Status Tabelle ───────────────────────────── -->
      ${roomList.length ? `
      <details class="ihc-card" open>
        <summary>
          <span class="ihc-card-title">🚪 Zimmer-Status</span>
        </summary>
        <div class="ihc-card-body" style="overflow-x:auto">
          <table style="width:100%;border-collapse:collapse;font-size:13px">
            <thead>
              <tr style="color:var(--secondary-text-color);font-size:11px;text-transform:uppercase">
                <th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Zimmer</th>
                <th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Ist °C</th>
                <th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Soll °C</th>
                <th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Anforderung</th>
                ${hasHumidity ? `<th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Feuchte</th>` : ""}
                ${hasCo2 ? `<th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">CO₂ ppm</th>` : ""}
                <th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Modus</th>
                <th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Status</th>
                ${hasRuntime ? `<th style="text-align:left;padding:6px 8px;border-bottom:2px solid var(--divider-color)">Laufzeit</th>` : ""}
              </tr>
            </thead>
            <tbody>
              ${roomRows}
            </tbody>
          </table>
        </div>
      </details>` : ""}
    `;

    // ── v1.8 Energiepreis-Forecast Chart (Tibber/Nordpool) ────────────────────
    if (g.price_forecast && g.price_forecast.length > 0) {
      const prices = g.price_forecast;
      const currentHour = new Date().getHours();
      const maxP = Math.max(...prices);
      const minP = Math.min(...prices);
      const avgP = prices.reduce((a, b) => a + b, 0) / prices.length;
      const rangeP = maxP - minP || 0.01;
      const W = 560, H = 120, padL = 40, padR = 8, padT = 10, padB = 24;
      const barW = (W - padL - padR) / prices.length;
      const bars = prices.map((p, i) => {
        const barH = Math.max(2, ((p - minP) / rangeP) * (H - padT - padB));
        const y = padT + (H - padT - padB) - barH;
        const isCurrent = i === currentHour;
        const color = p > avgP * 1.3 ? "#ef5350" : p < avgP * 0.7 ? "#66bb6a" : "#fb8c00";
        const highlight = isCurrent ? `stroke="white" stroke-width="2"` : "";
        return `<rect x="${(padL + i * barW + 1).toFixed(1)}" y="${y.toFixed(1)}" width="${(barW - 2).toFixed(1)}" height="${barH.toFixed(1)}"
          fill="${ihcEsc(color)}" ${ihcEsc(highlight)} rx="2" opacity="${isCurrent ? 1 : 0.7}"
          title="${i}:00 – ${p.toFixed(3)} €/kWh"/>`;
      }).join("");
      const avgY = padT + (H - padT - padB) - ((avgP - minP) / rangeP) * (H - padT - padB);
      const xLabels = [0, 6, 12, 18, 23].map(i =>
        `<text x="${(padL + i * barW + barW / 2).toFixed(1)}" y="${ihcEsc(H - padB + 14)}" text-anchor="middle" font-size="9" fill="var(--secondary-text-color)">${i}:00</text>`
      ).join("");
      const priceCard = document.createElement("details");
      priceCard.className = "ihc-card";
      priceCard.open = true;
      priceCard.innerHTML = `
        <summary><span class="ihc-card-title">💶 Energiepreis-Verlauf (heute)</span></summary>
        <div class="ihc-card-body">
          <div style="font-size:12px;color:var(--secondary-text-color);margin-bottom:8px">
            Aktuell: <strong>${prices[currentHour] != null ? prices[currentHour].toFixed(3) + ' €/kWh' : '—'}</strong>
            · Ø: ${avgP.toFixed(3)} €/kWh
            · <span style="color:#ef5350">■</span> teuer &gt;130%
            · <span style="color:#fb8c00">■</span> normal
            · <span style="color:#66bb6a">■</span> günstig &lt;70%
          </div>
          <div style="overflow-x:auto">
            <svg viewBox="0 0 ${ihcEsc(W)} ${ihcEsc(H)}" style="width:100%;max-width:${ihcEsc(W)}px;height:${ihcEsc(H)}px">
              ${bars}
              <line x1="${ihcEsc(padL)}" y1="${avgY.toFixed(1)}" x2="${W - padR}" y2="${avgY.toFixed(1)}"
                stroke="var(--secondary-text-color)" stroke-width="1" stroke-dasharray="4,3" opacity="0.6"/>
              <text x="${padL - 4}" y="${(avgY + 4).toFixed(1)}" font-size="8" text-anchor="end" fill="var(--secondary-text-color)">Ø</text>
              ${xLabels}
            </svg>
          </div>
        </div>`;
      content.appendChild(priceCard);
    }

    const setSystemModeBtn = content.querySelector("#diag-set-system-mode");
    if (setSystemModeBtn) {
      setSystemModeBtn.addEventListener("click", () => {
        const mode = content.querySelector("#diag-system-mode-select").value;
        this._callService("set_system_mode", { mode });
        this._toast(`✓ Modus: ${SYSTEM_MODE_LABELS[mode] || mode}`);
      });
    }

    const deactivateGuest = content.querySelector("#diag-deactivate-guest");
    if (deactivateGuest) {
      deactivateGuest.addEventListener("click", () => {
        this._callService("deactivate_guest_mode", {});
        this._toast("✓ Gäste-Modus beendet");
      });
    }

    const resetStatsBtn = content.querySelector("#diag-reset-stats");
    if (resetStatsBtn) {
      resetStatsBtn.addEventListener("click", () => {
        this._showConfirmModal(
          "Statistik zurücksetzen?",
          "Laufzeit und Energiedaten für heute werden auf 0 gesetzt.",
          async () => {
            await this._callService("reset_stats", {});
            this._toast("✓ Statistik zurückgesetzt");
            setTimeout(() => this._renderTabContent(), 800);
          }
        );
      });
    }
  }

  // ── Analyse Tab (Heatmap + Lernkurve, kein Auto-Refresh) ──────────────────

  _renderAnalyse(content) {
    content.innerHTML = "";

    const rooms    = this._getRoomData();
    const roomList = Object.values(rooms);

    if (roomList.length === 0) {
      content.innerHTML = `<div class="info-box" style="margin-top:16px">Keine Zimmer konfiguriert.</div>`;
      return;
    }

    // Ensure selected room is valid; fall back to first room
    if (!this._analyseRoom || !rooms[this._analyseRoom]) {
      this._analyseRoom = roomList[0].entity_id;
    }
    const room = rooms[this._analyseRoom];

    // ── Room selector pills ──────────────────────────────────────────────────
    const selector = document.createElement("div");
    selector.style.cssText = "display:flex;flex-wrap:wrap;gap:8px;padding:12px 0 4px";
    selector.innerHTML = roomList.map(r => {
      const active = r.entity_id === this._analyseRoom;
      return `<button class="sysmode-pill${active ? " active-auto" : ""}" data-room="${ihcEsc(r.entity_id)}">${this._esc(r.name)}</button>`;
    }).join("");
    content.appendChild(selector);
    selector.querySelectorAll("[data-room]").forEach(btn =>
      btn.addEventListener("click", () => {
        this._analyseRoom = btn.dataset.room;
        this._renderAnalyse(content);
      })
    );

    // ── Hydraulik & Vorlauf (v2.7, house-wide) ───────────────────────────────
    {
      const g = this._getGlobal();
      const learned = roomList.filter(r => (r.hydraulic_hours || 0) >= 6);
      const hintRooms = roomList.filter(r => r.hydraulic_hint);
      const measured = roomList.filter(r => r.spread_info);
      const waitSensors = roomList.filter(r => r.radiator_flow_sensor && r.radiator_return_sensor && !r.spread_info);
      const fr = g.flow_recommendation;
      const sysName = { heatpump: "Wärmepumpe" }[g.heating_system] || "Kessel";
      const hyCard = document.createElement("div");
      hyCard.className = "card";
      hyCard.style.marginTop = "12px";
      hyCard.innerHTML = `
        <div class="card-title">🔧 Hydraulischer Abgleich &amp; Vorlauftemperatur</div>
        <div style="font-size:13px;color:var(--secondary-text-color);margin-bottom:8px">
          IHC vergleicht, wie weit die Ventile der Zimmer beim Heizen öffnen und wie schnell die Zimmer warm werden. Nur Hinweise – IHC verstellt hier nichts.
        </div>
        ${measured.length ? `
          <div style="font-size:13px;margin-bottom:6px">🌡️ <strong>Gemessen am Heizkörper</strong> <span>(Anlegefühler an Vor- und Rücklauf)</span></div>
          <div style="font-size:12px;color:var(--secondary-text-color);margin-bottom:4px"><span>${measured.length >= 2 ? "Vergleichswert (Mittel der gemessenen Zimmer):" : "Vergleichswert (Auslegung der Heizung):"}</span> <strong>${ihcEsc(measured[0].spread_info.reference)} K</strong></div>
          <table style="width:100%;border-collapse:collapse;font-size:12px;margin-bottom:8px">
            <tr style="color:var(--secondary-text-color)"><td>Zimmer</td><td style="text-align:right">Ø Vorlauf</td><td style="text-align:right">Ø Rücklauf</td><td style="text-align:right">Ø Spreizung</td></tr>
            ${measured.map(m => `<tr><td>${this._esc(m.name)}${m.spread_info.return_hot ? " 🔥" : ""}${m.spread_info.hp_spread ? " ♨️" : ""}</td><td style="text-align:right">${ihcEsc(m.spread_info.flow)} °C</td><td style="text-align:right">${ihcEsc(m.spread_info.ret)} °C</td><td style="text-align:right">${ihcEsc(m.spread_info.spread)} K</td></tr>`).join("")}
          </table>
          ${measured.some(m => m.spread_info.return_hot) ? `<div style="font-size:13px;margin:4px 0">🔥 Rücklauf über 55 °C – der Kessel kann dann kaum Brennwert nutzen. Vorlauftemperatur senken oder Voreinstellung kleiner stellen.</div>` : ""}
          ${measured.some(m => m.spread_info.hp_spread) ? `<div style="font-size:13px;margin:4px 0">♨️ Spreizung über 8 K – für die Wärmepumpe zu groß. Mehr Durchfluss senkt die nötige Vorlauftemperatur.</div>` : ""}` : ""}
        ${waitSensors.length ? `<div style="font-size:13px;margin-bottom:6px">⏳ <span>Anlegefühler werden eingelernt (etwa 2 Stunden Heizbetrieb):</span> ${waitSensors.map(w => `<strong>${this._esc(w.name)}</strong>`).join(", ")}</div>` : ""}
        ${learned.length < 2 && !measured.length ? `<div style="font-size:13px">Wird gelernt: braucht mindestens 2 Zimmer mit Ventilstellung und je 6 Stunden Heizbetrieb (bisher ${ihcEsc(learned.length)}).</div>` : `
          ${hintRooms.length ? hintRooms.map(r => `<div style="font-size:13px;margin:4px 0">${r.hydraulic_hint === "too_little"
              ? `🔺 <strong>${this._esc(r.name)}</strong>: bekommt zu wenig Heizwasser – Voreinstellung am Ventilunterteil höher stellen.${r.hydraulic_basis === "measured" ? " <span>(gemessen)</span>" : ""}`
              : `🔻 <strong>${this._esc(r.name)}</strong>: bekommt mehr als nötig – Voreinstellung am Ventilunterteil kleiner stellen.${r.hydraulic_basis === "measured" ? " <span>(gemessen)</span>" : ""}`}</div>`).join("")
            : `<div style="font-size:13px">✓ Die Zimmer werden gleichmäßig versorgt.</div>`}
          <div style="font-size:13px;margin-top:8px">${g.flow_control && g.flow_control.enabled
            ? `🌡️ <span>IHC regelt die Vorlauftemperatur selbst (Beta) – Einstellungen → Technik.</span>`
            : fr
            ? (fr.direction === "down"
              ? `🌡️ <strong>Vorlauftemperatur senken:</strong> Alle Zimmer werden mit halb offenen Ventilen warm – die Heizkurve am ${ihcEsc(sysName)} kann etwa <strong>${ihcEsc(fr.kelvin)} K</strong> tiefer. Spart Energie${g.heating_system === "heatpump" ? " (bei Wärmepumpen besonders viel)" : ""}.`
              : `🌡️ <strong>Vorlauftemperatur zu niedrig:</strong> Mehrere Zimmer bleiben trotz voll offener Ventile kalt – die Heizkurve am ${ihcEsc(sysName)} etwa <strong>${ihcEsc(fr.kelvin)} K</strong> anheben.`)
            : "🌡️ Vorlauftemperatur passt."}</div>
          ${learned.length ? `<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:8px">
            <tr style="color:var(--secondary-text-color)"><td>Zimmer</td><td style="text-align:right">Ø Ventil beim Heizen</td><td style="text-align:right">Ø Aufheizzeit</td></tr>
            ${learned.map(r => `<tr><td>${this._esc(r.name)}</td><td style="text-align:right">${ihcEsc(r.hydraulic_valve_avg)} %</td><td style="text-align:right">${r.avg_warmup_minutes != null ? Math.round(r.avg_warmup_minutes) + " min" : "–"}</td></tr>`).join("")}
          </table>` : ""}`}`;
      content.appendChild(hyCard);
    }

    // ── Heizkörper-Check für kalte Tage (v3.0.0, heat_load.py) ───────────────
    {
      const g = this._getGlobal();
      const hc = g.heat_check || {};
      const nameOf = id => (roomList.find(r => r.room_id === id) || {}).name || id;
      const names = ids => (ids || []).map(id => `<strong>${this._esc(nameOf(id))}</strong>`).join(", ");
      const deg = v => v == null ? "–" : `${Number(v).toFixed(1)} °C`;
      const ST = {
        ok: ["✓ reicht", "#2e7d32"], tight: ["knapp", "#ef6c00"], too_small: ["zu klein", "#c62828"],
        unsure: ["unsicher", "#ef6c00"], learning: ["wird gelernt", "var(--secondary-text-color)"],
        unclear: ["unklar", "var(--secondary-text-color)"],
      };
      const DONE = ["ok", "tight", "too_small", "unsure"];
      const checked = roomList.filter(r => r.heat_check && r.heat_check.status !== "floor");
      const floorRooms = roomList.filter(r => r.heat_check?.status === "floor");
      const verdict = {
        good: ["✅ Wärmepumpe: gut geeignet", "Alle gemessenen Zimmer werden auch mit höchstens 45 °C Vorlauf warm."],
        ok: ["🟡 Wärmepumpe: geeignet", "Bis 55 °C Vorlauf schaffen moderne Wärmepumpen gut. Mit größeren Heizkörpern in diesen Zimmern reichen 45 °C:"],
        upgrade: ["🔺 Wärmepumpe: erst Heizkörper vergrößern", "Über 55 °C Vorlauf arbeitet eine Wärmepumpe teuer. Diese Zimmer brauchen größere Heizkörper:"],
      }[hc.heat_pump];
      const verdictRooms = hc.heat_pump === "upgrade" ? hc.over_55 : hc.over_45;
      const noLoad = checked.some(r => DONE.includes(r.heat_check.status) && r.heat_check.heat_load_w == null);
      const hcCard = document.createElement("div");
      hcCard.className = "card heat-check";
      hcCard.style.marginTop = "12px";
      hcCard.innerHTML = `
        <div class="card-title">🔥 Heizkörper-Check für kalte Tage</div>
        <div style="font-size:13px;color:var(--secondary-text-color);margin-bottom:8px">
          Reicht jeder Heizkörper bei −12 °C draußen? Welche Vorlauftemperatur braucht das Haus – passt eine Wärmepumpe? IHC rechnet aus dem, was es beim Heizen gelernt hat. Nur Hinweise – IHC verstellt nichts.
        </div>
        ${!hc.checked ? `<div style="font-size:13px">Wird gelernt: IHC braucht pro Zimmer einige Stunden Heizbetrieb mit Raumthermometer und Außentemperatur.</div>` : `
          ${verdict ? `<div class="hc-verdict hc-${ihcEsc(hc.heat_pump)}">
              <div><strong>${ihcEsc(verdict[0])}</strong></div>
              <div class="hc-line"><span>Nötige Vorlauftemperatur an kalten Tagen:</span> <strong>${hc.flow_hp != null ? `${ihcEsc(hc.flow_hp)} °C` : "> 90 °C"}</strong>
                <span class="hc-dim">(<span>bestimmt von</span> ${names([hc.worst_room])})</span></div>
              <div class="hc-line"><span>${ihcEsc(verdict[1])}</span> ${hc.heat_pump !== "good" ? names(verdictRooms) : ""}</div>
            </div>`
            : `<div style="font-size:13px">Für die Aussage zur Vorlauftemperatur braucht IHC Thermostate, die ihre Ventilöffnung melden, und einige Stunden Heizbetrieb.</div>`}
          ${hc.too_small?.length ? `<div class="hc-line">🔺 <span>Heizkörper zu klein für kalte Tage:</span> ${names(hc.too_small)}</div>
            <div class="hc-line hc-dim">💡 Erst prüfen, ob das Zimmer genug Heizwasser bekommt (Karte oben), dann Heizkörper vergrößern oder die Vorlauftemperatur anheben.</div>` : ""}
          ${hc.tight?.length ? `<div class="hc-line">🟠 <span>Knapp an kalten Tagen:</span> ${names(hc.tight)}</div>` : ""}
          ${hc.unsure?.length ? `<div class="hc-line">❔ <span>Unsicher, weil das Thermostat keine Ventilöffnung meldet:</span> ${names(hc.unsure)}</div>` : ""}
          ${hc.flow_lower_k ? `<div class="hc-line">🌡️ <span>Heizkurve an kalten Tagen absenkbar um etwa</span> <strong>${ihcEsc(hc.flow_lower_k)} K</strong></div>` : ""}
          ${hc.heat_load_w ? `<div class="hc-line">🏠 <span>Heizlast der Zimmer mit eingetragener Heizkörperleistung:</span> <strong>${ihcEsc((hc.heat_load_w / 1000).toFixed(1))} kW</strong>
              ${hc.heat_load_rooms > 1 ? `<span class="hc-dim">(<span>${ihcEsc(hc.heat_load_rooms)} Zimmer</span>)</span>` : ""}</div>` : ""}
          <table class="hc-table">
            <tr><td>Zimmer</td><td>Bei −12 °C</td><td>Ergebnis</td><td>Nötiger Vorlauf</td><td>Heizlast</td></tr>
            ${checked.map(r => {
              const c = r.heat_check;
              const st = ST[c.status] || ["–", ""];
              const done = DONE.includes(c.status);
              return `<tr>
                <td>${this._esc(r.name)}</td>
                <td>${done ? ihcEsc(deg(c.reach)) : "–"}</td>
                <td><span style="color:${ihcEsc(st[1])};font-weight:600">${ihcEsc(st[0])}</span>${c.status === "learning" ? ` <span class="hc-dim">${ihcEsc(c.progress ?? 0)} %</span>` : ""}</td>
                <td>${done ? (c.flow_needed != null ? `${ihcEsc(c.flow_needed)} °C` : "> 90 °C") : "–"}</td>
                <td>${c.heat_load_w != null ? `${ihcEsc(c.heat_load_w)} W${c.plausible === false ? ` <span title="${ihcEsc(this._tr("Heizkörperleistung prüfen"))}">⚠️</span>` : ""}` : "–"}</td>
              </tr>`;
            }).join("")}
          </table>
          <div class="hc-line hc-dim">„Bei −12 °C“ = Raumtemperatur mit voll aufgedrehtem Heizkörper. Ziel ist die Wohlfühltemperatur des Zimmers mit Wetter-Zuschlag.</div>
          ${floorRooms.length ? `<div class="hc-line hc-dim">♨️ <span>Fußbodenheizung, nicht Teil des Checks:</span> ${floorRooms.map(r => this._esc(r.name)).join(", ")}</div>` : ""}
          ${noLoad ? `<div class="hc-line hc-dim">💡 Mit eingetragener Heizkörperleistung (Zimmer → Einstellungen) rechnet IHC auch die Heizlast in Watt.</div>` : ""}`}
        <div class="btn-row" style="margin-top:10px">
          <button class="btn btn-secondary" id="heat-check-report">📄 Bericht für den Heizungsbauer</button>
        </div>`;
      hcCard.querySelector("#heat-check-report").addEventListener("click", async () => {
        try {
          const res = await this._hass.callWS({
            type: "call_service", domain: DOMAIN, service: "heat_check_report",
            service_data: {}, return_response: true,
          });
          const md = res?.response?.markdown;
          if (typeof md !== "string") throw new Error("keine Daten");
          const url = URL.createObjectURL(new Blob([md], { type: "text/markdown" }));
          const link = document.createElement("a");
          link.href = url;
          link.download = `ihc_heizkoerper_check_${new Date().toISOString().slice(0, 10)}.md`;
          link.click();
          URL.revokeObjectURL(url);
          this._toast("✓ Bericht heruntergeladen");
        } catch (e) {
          this._toast("❌ Bericht fehlgeschlagen: " + (e.message || e));
        }
      });
      content.appendChild(hcCard);
    }

    // ── Heatmap card ─────────────────────────────────────────────────────────
    const hmCard = document.createElement("div");
    hmCard.className = "card";
    hmCard.style.marginTop = "12px";
    if (room.demand_heatmap && room.demand_heatmap.length === 7) {
      hmCard.innerHTML = `
        <div class="card-title">🔥 Anforderungs-Heatmap – ${this._esc(room.name)}</div>
        <div class="card-subtitle">
          Gleitender Durchschnitt (EMA) der Heizanforderung nach Wochentag und Uhrzeit.
          Wird über mehrere Wochen gelernt. Blau = niedrige, Rot = hohe Anforderung.
        </div>
        <div id="hm-analyse-grid"></div>`;
      content.appendChild(hmCard);
      hmCard.querySelector("#hm-analyse-grid").innerHTML =
        this._renderDemandHeatmapGrid(room.demand_heatmap);
    } else {
      hmCard.innerHTML = `
        <div class="card-title">🔥 Anforderungs-Heatmap – ${this._esc(room.name)}</div>
        <div style="color:var(--secondary-text-color);font-size:13px;padding:4px 0 8px">
          IHC sammelt Heatmap-Daten automatisch über mehrere Wochen. Noch keine Daten vorhanden.
        </div>`;
      content.appendChild(hmCard);
    }

    // ── Optimum Start – Lernkurve ────────────────────────────────────────────
    const warmupCurve  = room.warmup_curve  || [];
    const avgWarmupMin = room.avg_warmup_minutes;
    const learnedMin   = room.learned_preheat_minutes;
    const coolingRate  = room.avg_cooling_rate;

    const learnCard = document.createElement("div");
    learnCard.className = "card";
    learnCard.style.marginTop = "0";   // card already has margin-bottom

    const warmupRows = warmupCurve.map(pt => `
      <tr>
        <td style="padding:5px 12px;text-align:right">${pt.outdoor_temp > 0 ? "+" : ""}${ihcEsc(pt.outdoor_temp)} °C</td>
        <td style="padding:5px 12px;text-align:right;font-weight:600;color:var(--primary-color)">${pt.avg_minutes.toFixed(0)} min</td>
        <td style="padding:5px 12px;text-align:right;color:var(--secondary-text-color)">${ihcEsc(pt.samples)}×</td>
      </tr>`).join("");

    learnCard.innerHTML = `
      <div class="card-title">🧠 Optimum Start – Lernkurve</div>
      <div class="card-subtitle">
        IHC misst wie lange ${this._esc(room.name)} zum Aufheizen braucht und passt die Vorheizzeit automatisch an.
        Je mehr Daten gesammelt werden, desto präziser die Vorhersage.
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:20px;margin-bottom:${warmupCurve.length > 0 ? "16px" : "0"}">
        ${avgWarmupMin != null ? `
          <div style="min-width:140px">
            <div style="font-size:11px;color:var(--secondary-text-color);margin-bottom:2px">Ø Aufheizzeit</div>
            <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${avgWarmupMin.toFixed(0)} min</div>
            <div style="font-size:11px;color:var(--secondary-text-color)">ohne AT-Korrektur</div>
          </div>` : `
          <div style="color:var(--secondary-text-color);font-size:13px">
            Noch keine Aufheizzeit-Daten gesammelt.
          </div>`}
        ${learnedMin != null ? `
          <div style="min-width:140px">
            <div style="font-size:11px;color:var(--secondary-text-color);margin-bottom:2px">AT-korrigierte Vorheizzeit</div>
            <div style="font-size:22px;font-weight:700;color:var(--primary-color)">${learnedMin.toFixed(0)} min</div>
            <div style="font-size:11px;color:var(--secondary-text-color)">aktuell berechnet</div>
          </div>` : ""}
        ${coolingRate != null ? `
          <div style="min-width:140px">
            <div style="font-size:11px;color:var(--secondary-text-color);margin-bottom:2px">Abkühlrate</div>
            <div style="font-size:22px;font-weight:700;color:#42a5f5">${coolingRate.toFixed(3)}</div>
            <div style="font-size:11px;color:var(--secondary-text-color)">°C/h je °C Δ innen/außen</div>
          </div>` : ""}
      </div>
      ${warmupCurve.length > 0 ? `
        <table style="width:100%;border-collapse:collapse;font-size:13px">
          <thead>
            <tr style="border-bottom:2px solid var(--divider-color)">
              <th style="text-align:right;padding:5px 12px;font-weight:600;color:var(--secondary-text-color)">Außentemperatur</th>
              <th style="text-align:right;padding:5px 12px;font-weight:600;color:var(--secondary-text-color)">Ø Aufheizzeit</th>
              <th style="text-align:right;padding:5px 12px;font-weight:600;color:var(--secondary-text-color)">Messungen</th>
            </tr>
          </thead>
          <tbody>${warmupRows}</tbody>
        </table>` : ""}`;
    content.appendChild(learnCard);

    // ── Optimum Stop status ──────────────────────────────────────────────────
    if (room.optimum_stop_active) {
      const stopCard = document.createElement("div");
      stopCard.className = "card";
      stopCard.style.marginTop = "0";
      stopCard.innerHTML = `
        <div class="card-title">⏹ Optimum Stop aktiv</div>
        <div style="display:flex;flex-wrap:wrap;gap:20px">
          ${room.optimum_stop_minutes != null ? `
            <div>
              <div style="font-size:11px;color:var(--secondary-text-color)">Frühzeitige Abschaltung</div>
              <div style="font-size:20px;font-weight:700;color:#ffa726">${room.optimum_stop_minutes.toFixed(0)} min</div>
              <div style="font-size:11px;color:var(--secondary-text-color)">vor Zeitplan-Ende</div>
            </div>` : ""}
          ${room.optimum_stop_predicted != null ? `
            <div>
              <div style="font-size:11px;color:var(--secondary-text-color)">Vorhergesagte Temp. bei Plan-Ende</div>
              <div style="font-size:20px;font-weight:700;color:#ffa726">${room.optimum_stop_predicted.toFixed(1)} °C</div>
            </div>` : ""}
        </div>`;
      content.appendChild(stopCard);
    }

    // ── Restwärme nutzen (v2.7) ─────────────────────────────────────────────────
    {
      const ahCard = document.createElement("div");
      ahCard.className = "card";
      ahCard.style.marginTop = "0";
      const hasSensor = !!room.temp_sensor || (room.temp_sensors || []).length > 0;
      const g2 = this._getGlobal();
      ahCard.innerHTML = `
        <div class="card-title">♨️ Restwärme nutzen</div>
        <div style="font-size:13px;color:var(--secondary-text-color)">
          ${!g2.afterheat_enabled ? "Ausgeschaltet (Einstellungen → Temperaturen)."
            : !hasSensor ? "Braucht ein Raumthermometer – die Temperatur am Thermostat sitzt direkt am Heizkörper und sagt darüber nichts aus."
            : room.afterheat_overshoot != null
              ? `Nach dem Schließen des Ventils wird ${this._esc(room.name)} noch <strong>+${ihcEsc(room.afterheat_overshoot)} °C</strong> wärmer, Höhepunkt nach etwa <strong>${ihcEsc(room.afterheat_minutes)} min</strong> (${ihcEsc(room.afterheat_samples)} Messungen). IHC schließt das Ventil so viel früher.${room.afterheat_coasting ? " <strong>Gerade aktiv.</strong>" : ""}`
              : `Wird gelernt: ${ihcEsc(room.afterheat_samples)} von 3 Heizphasen gemessen.`}
        </div>`;
      content.appendChild(ahCard);
    }

    // ── Wärmebrücken-Erkennung ─────────────────────────────────────────────────
    if (room.thermal_bridge && room.thermal_bridge.suspected) {
      const bridgeCard = document.createElement("div");
      bridgeCard.className = "card";
      bridgeCard.style.marginTop = "0";
      bridgeCard.style.borderLeft = "4px solid #ef5350";
      bridgeCard.innerHTML = `
        <div class="card-title">🧱 Mögliche Wärmebrücke erkannt</div>
        <div style="font-size:13px;color:var(--secondary-text-color);margin-bottom:8px">
          ${this._esc(room.name)} kühlt ca. <strong>${ihcEsc(room.thermal_bridge.ratio)}×</strong> schneller aus als der
          Durchschnitt der übrigen Zimmer – ein Hinweis auf schlechte Dämmung, eine undichte
          Fensterdichtung oder eine ungedämmte Außenwandecke. Basiert auf der gelernten Abkühlrate
          (siehe oben) und ist rein informativ.
        </div>`;
      content.appendChild(bridgeCard);
    }

    // ── TRV-Offset-Kalibrierungsassistent ───────────────────────────────────────
    // The suggestion is measured while IDLE (radiator cold). Since 2.6 the default
    // offset (-2 °C) is warmth-dependent and already ~0 when idle, so it must be compared
    // with what is effective while idle - not with the configured -2 (which made every
    // room show a pointless "0 °C would be better" card). With the room sensor fed into
    // the thermostat the offset is not used at all.
    const DEFAULT_OFFSET = -2;
    const suggestedOffset = room.trv_suggested_offset;
    const currentOffset = room.trv_temp_offset ?? DEFAULT_OFFSET;
    const isAuto = currentOffset === DEFAULT_OFFSET;
    const idleEffective = isAuto ? 0 : currentOffset;
    const fmt = v => `${v > 0 ? "+" : ""}${v}`;
    if (suggestedOffset != null && !room.external_sensor_sync && Math.abs(suggestedOffset - idleEffective) >= 0.5) {
      const offsetCard = document.createElement("div");
      offsetCard.className = "card";
      offsetCard.style.marginTop = "0";
      offsetCard.innerHTML = `
        <div class="card-title">🎯 Thermostat-Temperatur korrigieren</div>
        <div style="font-size:13px;color:var(--secondary-text-color);margin-bottom:10px">
          Bei kaltem Heizkörper misst das Thermostat in ${this._esc(room.name)} im Mittel
          ${suggestedOffset === 0 ? "<strong>genauso</strong> wie das Raumthermometer." : `<strong>${Math.abs(suggestedOffset)} °C ${suggestedOffset < 0 ? "zu warm" : "zu kalt"}</strong> (verglichen mit dem Raumthermometer).`}
          ${isAuto
            ? "Die automatische Korrektur gleicht nur die Wärme des laufenden Heizkörpers aus – diese feste Abweichung nicht."
            : `Eingestellt ist eine feste Korrektur von ${fmt(currentOffset)} °C.`}
          Vorschlag: <strong>${fmt(suggestedOffset)} °C</strong>
          <span style="opacity:.75">(ermittelt aus vielen Messungen bei geschlossenem Fenster)</span>.
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-primary" id="apply-trv-offset">✓ ${fmt(suggestedOffset)} °C übernehmen</button>
          ${isAuto ? "" : `<button class="btn btn-secondary" id="auto-trv-offset">↺ Automatik (Standard)</button>`}
        </div>`;
      const save = async (value, msg) => {
        if (!room.room_id) { this._toast("Fehler: room_id fehlt"); return; }
        await this._callService("update_room", { id: room.room_id, trv_temp_offset: value });
        this._toast(msg);
      };
      offsetCard.querySelector("#apply-trv-offset").addEventListener("click", () =>
        save(suggestedOffset, `✓ Thermostat-Korrektur ${fmt(suggestedOffset)} °C übernommen`));
      offsetCard.querySelector("#auto-trv-offset")?.addEventListener("click", () =>
        save(DEFAULT_OFFSET, "✓ Automatische Thermostat-Korrektur wieder aktiv"));
      content.appendChild(offsetCard);
    }
  }

  // ── Einstellungen Tab ──────────────────────────────────────────────────────
