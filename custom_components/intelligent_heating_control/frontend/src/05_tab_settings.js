/**
 * 05_tab_settings.js
 * IHC Frontend – Settings Tab
 * Contains: _renderSettings, _initSettingsUx, _settingsSaved, _confirmLeaveSettings,
 *           _renderGroupsSection, _showGroupEditModal
 *
 * v3.0.0 – sorted into sections (Grundlagen, Heizsaison, Alltag, Komfort, Sparen & Energie,
 * Technik, Sicherung) with quick navigation, search and an "unsaved changes" bar. Every
 * card is a <details class="ihc-card set-card"> with exactly one .card-save button.
 */
  _renderSettings(content) {
    const dem = this._stSuffix("sensor", "ihc_gesamtanforderung") || { attributes: {} };
    const a   = dem.attributes;
    const g   = this._getGlobal();

    // Note: settings tab is never auto-refreshed by set hass() so values won't reset while typing.
    // Helpers: show badge in summary when a section has an active state
    const activeBadge = (label, cls = "") => `<span class="ihc-card-badge ${cls}">${label}</span>`;
    // v3.0.0 – push to phones: the companion app's notify services (+ saved ones that are gone)
    const pushTargets = Array.isArray(a.push_targets) ? a.push_targets : [];
    const pushKinds = Array.isArray(a.push_kinds) ? a.push_kinds : ["window", "ventilate", "mould", "heating_period", "warmup_stall"];
    const notifyServices = Object.keys(this._hass?.services?.notify || {}).filter(sv => sv.startsWith("mobile_app_"));
    const pushPhones = [...new Set([...notifyServices, ...pushTargets])].map(sv => {
      const tracker = this._hass?.states?.[`device_tracker.${sv.replace(/^mobile_app_/, "")}`];
      return { service: sv, name: tracker?.attributes?.friendly_name || sv.replace(/^mobile_app_/, "").replace(/_/g, " "),
               missing: !notifyServices.includes(sv) };
    });
    const PUSH_KINDS = [
      ["window", "🪟 Fenster zu lange offen", "Knopf: „In 30 min erinnern“"],
      ["ventilate", "💧 Lüften, weil die Luft feucht ist", "Knopf: „In 30 min erinnern“"],
      ["mould", "🍄 Schimmelgefahr", ""],
      ["heating_period", "❄️ Zimmer will heizen, aber Heizpause", "Knopf: „1 h heizen“"],
      ["warmup_stall", "🐢 Zimmer wird nicht warm", ""],
      ["manual", "✋ Thermostat von Hand verstellt", "Knopf: „Zurück auf Auto“"],
      ["reports", "📊 Wochen- und Monatsbericht", ""],
    ];
    const hasEnergy = !!(a.solar_entity || a.energy_price_entity || a.tariff_high_windows || a.tariff_low_windows);
    const hasCovers = Object.values(this._getRoomData()).some(r => (r.cover_entities || []).length > 0);

    // v2.6 – plain-language status of every automatic fallback, so people with few
    // sensors see what IHC already does for them, and what an extra sensor would add.
    const src = g.outdoor_temp_source || "";
    const outdoorTxt = src.startsWith("sensor:")
      ? `Außensensor <b>${this._esc(this._friendly(src.slice(7)))}</b>`
      : src.startsWith("weather:")
        ? `automatisch aus der Wettervorhersage <b>${this._esc(this._friendly(src.slice(8)))}</b> 💡 ein Außenthermometer ist genauer`
        : `nicht verfügbar – bitte einen Außensensor oder eine Wetter-Integration (z. B. Met.no) einrichten`;
    const autoCard = `
      <div class="card auto-card">
        <div class="card-title">🤖 Was IHC automatisch macht</div>
        <div class="auto-row"><span>🌡️ Außentemperatur</span><span>${outdoorTxt}</span></div>
        <div class="auto-row"><span>🌦️ Wettervorhersage</span><span>${g.weather_entity_effective ? `<b>${this._esc(this._friendly(g.weather_entity_effective))}</b> – für Kälteprognose &amp; Frühstart` : "keine Wetter-Entität gefunden"}</span></div>
        <div class="auto-row"><span>🪟 Fenster ohne Sensor</span><span>${g.window_auto_detect_enabled ? "werden am Temperatursturz erkannt ✓" : "nicht erkannt (einschaltbar unter Alltag → Fenster)"}</span></div>
        <div class="auto-row"><span>♨️ Restwärme</span><span>${g.afterheat_enabled ? "wird pro Zimmer gelernt – Ventil schließt früher ✓" : "aus (einschaltbar unter Sparen → Heizkosten sparen)"}</span></div>
        <div class="auto-row"><span>🍂 Heizperiode</span><span>${a.heating_period_entity ? "per eigenem Schalter gesteuert" : (a.heating_period_auto_enabled !== false ? "startet/endet automatisch nach Außentemperatur ✓" : "immer aktiv")}</span></div>
        <div class="auto-row"><span>🚶 Abwesenheit</span><span>${(() => {
          const eff = a.presence_entities_effective || [];
          if ((a.presence_entities || []).length) return `über ${ihcEsc(eff.length)} eingetragene Person(en)/Tracker ✓`;
          if (eff.length) return `automatisch über ${eff.map(e => this._esc(this._friendly(e))).join(", ")} ✓ (mind. 20 min Verzögerung)`;
          return "keine Person mit Standort gefunden – 💡 mit der HA-Companion-App senkt IHC automatisch ab, wenn niemand zu Hause ist";
        })()}</span></div>
        <div class="auto-row"><span>💧 Außenfeuchte</span><span>${a.outdoor_humidity_sensor ? "eigener Sensor ✓" : (g.weather_entity_effective ? "aus der Wettervorhersage" : "nicht verfügbar")}</span></div>
      </div>`;

    const saving = parseFloat(a.saving_offset ?? 0) || 0;
    // v2.6 – Komfort
    const persons = Object.keys(this._hass?.states || {}).filter(e => e.startsWith("person.")).sort();
    const prefs = Array.isArray(a.person_preferences) ? a.person_preferences : [];
    const prefOffset = p => { const f = prefs.find(x => x.person === p); return f ? Number(f.offset) || 0 : 0; };
    const alarms = a.wakeup_alarm_entities_effective || [];
    const systems = [["gas", "🔥 Gas"], ["oil", "🛢️ Öl"], ["pellets", "🪵 Pellets"], ["heatpump", "♨️ Wärmepumpe"], ["district", "🏙️ Fernwärme"], ["electric", "⚡ Strom direkt"]];

    content.innerHTML = `
      <div class="set-nav">
        <input type="search" class="form-input set-search" id="set-search" placeholder="🔎 Einstellung suchen …" autocomplete="off" aria-label="Einstellung suchen">
        <div class="set-chips">
          <button class="set-chip" data-sec="sec-basics">🏠 Grundlagen</button>
          <button class="set-chip" data-sec="sec-season">🍂 Heizsaison</button>
          <button class="set-chip" data-sec="sec-daily">🏡 Alltag</button>
          <button class="set-chip" data-sec="sec-comfort">🛋️ Komfort</button>
          <button class="set-chip" data-sec="sec-energy">💶 Sparen &amp; Energie</button>
          <button class="set-chip" data-sec="sec-tech">🔧 Technik</button>
          <button class="set-chip" data-sec="sec-backup">💾 Sicherung</button>
        </div>
      </div>
      <div class="set-search-note" id="set-search-empty" hidden>Keine passende Einstellung gefunden.</div>
      <div class="set-search-note" id="set-search-more" hidden>Weitere Treffer in der Expertenansicht – oben rechts auf 🛠️ Experte umschalten.</div>
      ${autoCard}
      <div class="simple-hint">🧩 Einfache Ansicht: Profi-Funktionen (Energiepreise, Solar, Rollläden, Kalkschutz, Kessel-Relais …) sind ausgeblendet – oben rechts auf <b>🛠️ Experte</b> umschalten.</div>

      <!-- ══ Grundlagen ═══════════════════════════════════════════════ -->
      <section class="set-section" id="sec-basics">
        <div class="set-section-head"><h2>🏠 Grundlagen</h2><p>Einmal einrichten: deine Heizung, woher IHC die Außentemperatur bekommt und die Temperaturen für Sonderfälle.</p></div>

        <details class="ihc-card set-card" id="card-heating" open>
          <summary><div class="set-sum"><span class="ihc-card-title">🔥 Meine Heizung</span><span class="ihc-card-sub">Heizungsart und Zähler – damit Verbrauch und Kosten stimmen.</span></div></summary>
          <div class="ihc-card-body">
            <div class="wiz-entry">
              <span>Neu hier oder unsicher? Der Assistent fragt Schritt für Schritt nach Heizungsart, Fußbodenheizung, Vorlauf, Kessel-Relais und Vorlauf-Regelung.</span>
              <button class="btn btn-secondary" id="open-setup-wizard" type="button">🧰 Anlage einrichten</button>
            </div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Heizungsart</label>
                <select class="form-select" id="heating-system">
                  ${systems.map(([v, l]) => `<option value="${ihcEsc(v)}" ${(a.heating_system || "gas") === v ? "selected" : ""}>${l}</option>`).join("")}
                </select>
                <span class="form-hint">Damit rechnet IHC Wärme in das um, was du bezahlst (Gas-kWh bzw. Strom-kWh).${g.flow_temp_now != null ? ` Vorlauf jetzt geschätzt: ${ihcEsc(g.flow_temp_now)} °C.` : ""}</span>
              </div>
              <div class="settings-item expert-only">
                <label>Wirkungsgrad bzw. JAZ (0 = automatisch)</label>
                <input type="number" class="form-input" id="heating-efficiency" min="0" max="7" step="0.05" value="${ihcEsc(a.heating_efficiency ?? 0)}">
                <span class="form-hint">Gas ≈ 0,92 · Öl ≈ 0,88 · Wärmepumpe: Jahresarbeitszahl (z. B. 3,5)</span>
              </div>
              <div class="settings-item expert-only">
                <label>Vorlauftemperatur bei −12 °C außen (0 = automatisch)</label>
                <input type="number" class="form-input" id="design-flow-temp" min="0" max="90" step="1" value="${ihcEsc(a.design_flow_temp ?? 0)}">
              </div>
              <div class="settings-item expert-only">
                <label>Vorlauf-Sensor (optional)</label>
                <input type="text" class="form-input" id="flow-temp-sensor" value="${this._esc(a.flow_temp_sensor || "")}" data-ep-domains="sensor" autocomplete="off">
              </div>
              <div class="settings-item">
                <label>Echter Zähler (optional)</label>
                <input type="text" class="form-input" id="energy-meter-entity" value="${this._esc(a.energy_meter_entity || "")}" placeholder="sensor.gaszaehler" data-ep-domains="sensor" autocomplete="off">
                <span class="form-hint">Gaszähler (m³ oder kWh), Wärmemengen- oder Wärmepumpen-Stromzähler. IHC gleicht seine Zimmer-Schätzung täglich daran an${a.energy_calibration_factor && a.energy_calibration_factor !== 1 ? ` (aktuell × ${ihcEsc(a.energy_calibration_factor)})` : ""}. Hinweis: Zählt der Zähler Warmwasser mit, wird das anteilig den Zimmern zugerechnet.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-heating">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card" id="card-weather" open>
          <summary><div class="set-sum"><span class="ihc-card-title">🌦️ Außentemperatur &amp; Wetter</span><span class="ihc-card-sub">Außenthermometer und Wettervorhersage – beides optional, IHC sucht sich sonst selbst etwas.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item">
                <label>Außentemperatur-Sensor</label>
                <input type="text" class="form-input" id="outdoor-sensor"
                  placeholder="sensor.aussensensor"
                  value="${ihcEsc(a.outdoor_temp_sensor ?? '')}" data-ep-domains="sensor" autocomplete="off">
                <span class="form-hint">Für Raumtemperatur-Kurve, Sommerautomatik und Heizperiode. <b>Leer lassen geht auch:</b> dann nimmt IHC automatisch die Temperatur aus der Wettervorhersage.</span>
              </div>
              <div class="settings-item">
                <label>Wettervorhersage-Entität</label>
                <input type="text" class="form-input" id="weather-entity"
                  placeholder="leer = automatisch erste Wetter-Entität"
                  value="${ihcEsc(a.weather_entity ?? '')}" data-ep-domains="weather" autocomplete="off">
                <span class="form-hint">Wetter-Entität aus HA (z.B. <code>weather.forecast_home</code> von Met.no). Leer = IHC nimmt automatisch die erste vorhandene. Für Kälteprognose, Frühstart und 3-Tage-Vorschau.</span>
              </div>
              <div class="settings-item expert-only">
                <label>Außentemperatur-Glättung (Minuten)</label>
                <input type="number" class="form-input" id="outdoor-smoothing" min="0" max="60" step="5" value="${ihcEsc(a.outdoor_temp_smoothing_minutes ?? 30)}">
                <span class="form-hint">Gleitender Mittelwert über die letzten N Minuten (0 = aus). Verhindert dass schnelle Sonne/Wolken-Wechsel die Raumtemperatur-Kurve und die TRVs oszillieren lassen. Empfohlen: 20–30 Minuten.</span>
              </div>
              <div class="settings-item expert-only">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                  <input type="checkbox" id="outdoor-running-mean" ${a.outdoor_running_mean_enabled ? "checked" : ""}>
                  🌡 Gedämpfte Außentemperatur (EN 16798)
                </label>
                <span class="form-hint">Raumtemperatur-Kurve rechnet mit dem Mittel aus aktueller Temperatur und Mehrtagesmittel${a.outdoor_running_mean != null ? ` (gerade ${ihcEsc(a.outdoor_running_mean)} °C)` : ""} – ein kalter Abend dreht nicht gleich alles hoch.</span>
              </div>
              <div class="settings-item expert-only">
                <label>Sonnen-Entität</label>
                <input type="text" class="form-input" id="sun-entity" placeholder="sun.sun" value="${ihcEsc(a.sun_entity ?? 'sun.sun')}" data-ep-domains="sun" autocomplete="off">
                <span class="form-hint">Wird für die Nacht-Erkennung genutzt. Standard <code>sun.sun</code> ist in HA immer vorhanden.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-hardware-settings">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card" id="card-temps" open>
          <summary><div class="set-sum"><span class="ihc-card-title">🌡️ Temperaturen für Sonderfälle</span><span class="ihc-card-sub">Abwesend, Urlaub, Frostschutz – und was „Aus“ für die Thermostate bedeutet.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item">
                <label>Abwesend-Temperatur (°C)</label>
                <input type="number" class="form-input" id="away-temp" min="5" max="25" step="0.5" value="${ihcEsc(a.away_temp ?? 16)}">
                <span class="form-hint">Globale Mindesttemperatur wenn niemand zuhause ist (Anwesenheitserkennung aktiv oder Systemmodus = Abwesend).</span>
              </div>
              <div class="settings-item">
                <label>Urlaubs-Temperatur (°C)</label>
                <input type="number" class="form-input" id="vacation-temp" min="5" max="20" step="0.5" value="${ihcEsc(a.vacation_temp ?? 14)}">
                <span class="form-hint">Niedrige Grundtemperatur für den Urlaubs-Modus – spart Energie und verhindert trotzdem Frostschäden.</span>
              </div>
              <div class="settings-item">
                <label>Frostschutz-Temperatur (°C)</label>
                <input type="number" class="form-input" id="frost-temp" min="4" max="15" step="0.5" value="${ihcEsc(a.frost_protection_temp ?? 7)}">
                <span class="form-hint">Absolute Untergrenze für Abwesend- und Urlaubsmodus. Im Modus „Aus" wird dieser Wert nur genutzt wenn die Option unten aktiviert ist.</span>
              </div>
              <div class="settings-item expert-only">
                <label>Verhalten bei Modus „Aus"</label>
                <select class="form-select" id="off-use-frost">
                  <option value="false" ${!a.off_use_frost_protection ? "selected" : ""}>🔴 Thermostate wirklich ausschalten</option>
                  <option value="true" ${a.off_use_frost_protection ? "selected" : ""}>❄️ Frostschutz-Temperatur halten</option>
                </select>
                <span class="form-hint">
                  <strong>🔴 Ausschalten (Standard):</strong> IHC setzt die Thermostate auf „Aus" (hvac_mode=off). Empfohlen für die meisten Geräte.<br>
                  <strong>❄️ Frostschutz:</strong> Thermostate bleiben an und halten die Frostschutz-Temperatur. Für Geräte die keinen Off-Modus unterstützen.
                </span>
              </div>
              <div class="settings-item">
                <label>✋ Von Hand verstellt – zurück auf den Plan nach (min)</label>
                <input type="number" class="form-input" id="manual-override-timeout" min="0" max="480" step="5" value="${ihcEsc(a.manual_override_timeout_minutes ?? 0)}">
                <span class="form-hint">Ein von Hand verstellter Wert gilt bis zum nächsten Zeitplan-Wechsel – mit einer Zeit hier höchstens so lange. 0 = nur beim Zeitplan-Wechsel.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-temp-settings">💾 Speichern</button></div>
          </div>
        </details>
      </section>

      <!-- ══ Heizsaison ═══════════════════════════════════════════════ -->
      <section class="set-section" id="sec-season">
        <div class="set-section-head"><h2>🍂 Heizsaison</h2><p>Wann überhaupt geheizt wird: Sommerpause, Heizperiode und Kälteeinbrüche.</p></div>

        <details class="ihc-card set-card" id="card-season" open>
          <summary><div class="set-sum"><span class="ihc-card-title">☀️ Sommerpause &amp; Heizperiode
              ${g.summer_mode ? activeBadge("☀️ Sommer aktiv","warn") : ""}
              ${!g.heating_period_active ? activeBadge("🍂 Heizperiode inaktiv","warn") : ""}
            </span><span class="ihc-card-sub">Ist es draußen warm genug, bleibt die Heizung aus – ganz automatisch.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item">
                <label>Sommerautomatik</label>
                <select class="form-select" id="summer-enabled">
                  <option value="false" ${!a.summer_mode_enabled ? "selected" : ""}>Deaktiviert</option>
                  <option value="true" ${a.summer_mode_enabled ? "selected" : ""}>Aktiviert</option>
                </select>
                <span class="form-hint">Sperrt die Heizung automatisch sobald es draußen warm genug ist – kein manuelles Abschalten nötig.</span>
              </div>
              <div class="settings-item">
                <label>Sommer-Schwelle (°C)</label>
                <input type="number" class="form-input" id="summer-threshold" min="10" max="30" step="0.5" value="${ihcEsc(a.summer_threshold ?? 18)}">
                <span class="form-hint">Ab dieser Außentemperatur wird die Heizung gesperrt (Sommerautomatik muss aktiviert sein).</span>
              </div>
              <div class="settings-item expert-only" style="grid-column:1/-1">
                <label>Sommermodus-Entity (externer Schalter)
                  ${a.summer_mode_entity ? `<span class="badge" style="background:#ff9800;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">Extern gesteuert</span>` : ""}
                </label>
                <input type="text" class="form-input full" id="s-summer-mode-entity"
                  value="${ihcEsc(a.summer_mode_entity || '')}" placeholder="input_boolean.sommermodus"
                  data-ep-domains="input_boolean,binary_sensor" autocomplete="off">
                <span class="form-hint">Optional: Überschreibt die Temperatur-Automatik. ON = Sommer aktiv (Heizung gesperrt), OFF = Heizung freigegeben. Ideal für Automationen oder einen physischen Schalter.</span>
              </div>
              <div class="settings-item expert-only">
                <label>Sommerautomatik-Hysterese</label>
                <select class="form-select" id="summer-hysteresis-enabled">
                  <option value="true" ${a.summer_mode_hysteresis_enabled !== false ? "selected" : ""}>Aktiviert (empfohlen)</option>
                  <option value="false" ${a.summer_mode_hysteresis_enabled === false ? "selected" : ""}>Deaktiviert (Momentanwert)</option>
                </select>
                <span class="form-hint">
                  Gleitendes Mehrtage-Mittel statt Momentanwert – vermeidet Flip-Flop an Grenztagen.
                  ${a.summer_mode_rolling_avg != null
                    ? `<br>Aktuelles Ø (${ihcEsc(a.summer_mode_hysteresis_days ?? 3)} Tage): <strong>${ihcEsc(a.summer_mode_rolling_avg)}°C</strong> → ${a.summer_mode_auto_active ? "Sommerautomatik aktiv" : "Sommerautomatik inaktiv"}`
                    : ""}
                </span>
              </div>
              <div class="settings-item expert-only">
                <label>Hysterese-Band (°C) / Fenstergröße (Tage)</label>
                <div style="display:flex;gap:8px">
                  <input type="number" class="form-input" id="summer-hysteresis-band" min="0.5" max="10" step="0.5" value="${ihcEsc(a.summer_mode_hysteresis_band ?? 2)}" title="Band unter der Sommer-Schwelle" style="flex:1">
                  <input type="number" class="form-input" id="summer-hysteresis-days" min="1" max="14" step="1" value="${ihcEsc(a.summer_mode_hysteresis_days ?? 3)}" title="Fenstergröße in Tagen" style="flex:1">
                </div>
                <span class="form-hint">Band: °C unter der Sommer-Schwelle, ab der wieder deaktiviert wird. Fenstergröße: Tage für das gleitende Mittel.</span>
              </div>
              <div class="settings-item expert-only" style="grid-column:1/-1">
                <label>Heizperiode-Entity (optional – manuelle Übersteuerung)
                  ${a.heating_period_active === false ? `<span class="badge" style="background:#ff9800;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">⏸ Inaktiv</span>` : a.heating_period_active ? `<span class="badge" style="background:#4caf50;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">✓ Aktiv</span>` : ""}
                  ${!a.heating_period_entity ? `<span class="badge" style="background:#2196f3;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">🤖 Automatik aktiv</span>` : ""}
                </label>
                <input type="text" class="form-input full" id="s-heating-period-entity"
                  value="${ihcEsc(a.heating_period_entity || '')}" placeholder="Leer lassen für automatische Erkennung"
                  data-ep-domains="input_boolean,binary_sensor" autocomplete="off">
                <span class="form-hint">Optional: Entity (input_boolean.* oder binary_sensor.*) die die Heizperiode manuell steuert und die Automatik übersteuert. <strong>Leer lassen (empfohlen):</strong> IHC entscheidet selbst.</span>
              </div>
              <div class="settings-item">
                <label>Automatische Heizperioden-Erkennung</label>
                <select class="form-select" id="hp-auto-enabled">
                  <option value="true" ${a.heating_period_auto_enabled !== false ? "selected" : ""}>Aktiviert (empfohlen)</option>
                  <option value="false" ${a.heating_period_auto_enabled === false ? "selected" : ""}>Deaktiviert (ohne Entity: immer an)</option>
                </select>
                <span class="form-hint">
                  Greift nur wenn oben keine (verfügbare) Entity gesetzt ist. Entscheidet anhand eines
                  gleitenden Mehrtage-Mittels der Außentemperatur (Hysterese) + Kälteprognose-Frühstart –
                  damit ein einzelner kalter Tag in der Übergangszeit nicht ausgesperrt bleibt.
                  ${a.heating_period_rolling_avg != null
                    ? `<br>Aktuelles Ø (${ihcEsc(a.heating_period_auto_days ?? 3)} Tage): <strong>${ihcEsc(a.heating_period_rolling_avg)}°C</strong> → ${a.heating_period_auto_active !== false ? "Heizperiode aktiv" : "Heizperiode inaktiv"}`
                    : `<br><em>Noch nicht genug Tages-Historie gesammelt – bis dahin bleibt die Heizperiode sicherheitshalber aktiv.</em>`}
                </span>
              </div>
              <div class="settings-item expert-only">
                <label>Grenze aktiv / inaktiv (°C Ø-Außentemp.)</label>
                <div style="display:flex;gap:8px">
                  <input type="number" class="form-input" id="hp-auto-low" min="-10" max="20" step="0.5" value="${ihcEsc(a.heating_period_auto_low_temp ?? 12)}" title="Darunter: aktiv" style="flex:1">
                  <input type="number" class="form-input" id="hp-auto-high" min="-5" max="25" step="0.5" value="${ihcEsc(a.heating_period_auto_high_temp ?? 16)}" title="Darüber: inaktiv" style="flex:1">
                </div>
                <span class="form-hint">Links: darunter aktiviert die Automatik die Heizperiode. Rechts: darüber deaktiviert sie sie. Dazwischen bleibt der letzte Zustand (Hysterese, kein Flattern).</span>
              </div>
              <div class="settings-item expert-only">
                <label>Fenstergröße gleitendes Mittel (Tage)</label>
                <input type="number" class="form-input" id="hp-auto-days" min="1" max="14" step="1" value="${ihcEsc(a.heating_period_auto_days ?? 3)}">
                <span class="form-hint">Größer = träger/stabiler, kleiner = reagiert schneller auf einen Wetterumschwung.</span>
              </div>
              <div class="settings-item expert-only" style="grid-column:1/-1">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="hp-notify-enabled" ${a.heating_period_notify_enabled !== false ? "checked" : ""}>
                  Benachrichtigen statt still sperren
                </label>
                <span class="form-hint">Meldet sich, wenn ein Zimmer eigentlich heizen würde, die Heizperiode das aber gerade verhindert (Sommerautomatik-Blocks lösen bewusst keine Benachrichtigung aus).</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-season">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-forecast" ${a.forecast_coldnight_enabled ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">❄️ Kälteprognose – Frühstart
              ${(() => { const fc = g.weather_forecast; const active = g.forecast_coldnight_active || (a.forecast_coldnight_enabled && fc && fc.forecast_today_min != null && fc.forecast_today_min <= (a.forecast_coldnight_temp ?? 8)); const t = g.forecast_coldnight_min_temp ?? fc?.forecast_today_min; return active ? `<span class="badge" style="background:#29b6f6;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">❄️ Aktiv${t != null ? ` – ${ihcEsc(t)}°C` : ""}</span>` : ""; })()}
            </span><span class="ihc-card-sub">Kommt eine kalte Nacht, startet die Heizung früher und die Sommerpause wird ausgesetzt.</span></div></summary>
          <div class="ihc-card-body">
            <p class="set-lead">Fällt die Vorhersage für die Nacht unter die Kälteschwelle, setzt IHC die Sommerpause für heute aus und heizt früher vor. Nutzt die Wettervorhersage aus Grundlagen → Außentemperatur &amp; Wetter.</p>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Kälteprognose-Frühstart</label>
                <select class="form-select" id="s-forecast-coldnight-enabled">
                  <option value="false" ${!a.forecast_coldnight_enabled ? "selected" : ""}>Deaktiviert</option>
                  <option value="true" ${a.forecast_coldnight_enabled ? "selected" : ""}>Aktiviert</option>
                </select>
              </div>
              <div class="settings-item">
                <label>Kälteschwelle Nacht (°C)</label>
                <input type="number" class="form-input" id="s-forecast-coldnight-temp"
                  min="-10" max="20" step="0.5" value="${ihcEsc(a.forecast_coldnight_temp ?? 8)}">
                <span class="form-hint">Unter dieser Nachttemperatur-Prognose wird der Frühstart ausgelöst.</span>
              </div>
              <div class="settings-item">
                <label>Frühstart-Vorlaufzeit (Stunden)</label>
                <input type="number" class="form-input" id="s-forecast-advance-hours"
                  min="1" max="8" step="1" value="${ihcEsc(a.forecast_advance_hours ?? 3)}">
                <span class="form-hint">Um wie viele Stunden früher soll die Heizung anspringen. Empfehlung: 2–4 Stunden.</span>
              </div>
              <div class="settings-item">
                <label>Vorschau-Tage</label>
                <input type="number" class="form-input" id="s-forecast-lookahead-days"
                  min="1" max="3" step="1" value="${ihcEsc(a.forecast_lookahead_days ?? 1)}">
                <span class="form-hint">1 = nur heute Nacht (bisheriges Verhalten). 2–3 reagieren schon auf einen Kälteeinbruch, der erst in 1–2 Tagen kommt.</span>
              </div>
              <div class="settings-item expert-only">
                <label>Kältewarnung ab (°C)</label>
                <input type="number" class="form-input" id="weather-cold-threshold"
                  step="0.5" value="${ihcEsc(a.weather_cold_threshold ?? 0)}">
                <span class="form-hint">Banner erscheint wenn die vorhergesagte Tiefsttemperatur diesen Wert unterschreitet (0 = deaktiviert).</span>
              </div>
              <div class="settings-item expert-only">
                <label>Kälteboost (°C)</label>
                <input type="number" class="form-input" id="weather-cold-boost"
                  step="0.5" min="0" max="5" value="${ihcEsc(a.weather_cold_boost ?? 0)}">
                <span class="form-hint">Bei Kältewarnung werden alle Zimmer um diesen Wert zusätzlich aufgeheizt (0 = kein Boost).</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-forecast-settings">💾 Speichern</button></div>
          </div>
        </details>
      </section>

      <!-- ══ Alltag ═══════════════════════════════════════════════════ -->
      <section class="set-section" id="sec-daily">
        <div class="set-section-head"><h2>🏡 Alltag</h2><p>Anwesenheit, Nacht, Urlaub, Gäste und Fenster – IHC richtet sich nach eurem Tagesablauf.</p></div>

        <details class="ihc-card set-card" id="card-presence" ${(a.presence_entities || []).length ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🚶 Anwesenheit
              ${g.presence_away_active ? activeBadge("Abwesend","warn") : (a.presence_entities || []).length ? activeBadge("Aktiv") : ""}
            </span><span class="ihc-card-sub">Ist niemand zu Hause, senkt IHC auf die Abwesend-Temperatur ab.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">
              Wähle die Personen oder Geräte aus die überwacht werden sollen. Wenn <strong>alle</strong> ausgewählten Personen abwesend sind,
              schaltet IHC automatisch auf den <em>Abwesend-Modus</em> – die Heizung spart Energie.
              Sobald jemand wieder <code>home</code> ist, schaltet IHC zurück auf Normal.
              Tipp: Nutze <code>person.*</code>-Entitäten statt einzelner Geräte – zuverlässiger.
            </div>
            <div id="presence-entity-list" style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:10px">
              ${this._renderPresenceCheckboxes(a.presence_entities || [])}
            </div>
            <span class="form-hint">Aktuell ${g.presence_away_active ? "🚶 niemand zuhause" : "✓ jemand zuhause"}</span>
            <div class="settings-item" style="margin-top:10px">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="presence-auto-persons" ${a.presence_auto_persons !== false ? "checked" : ""}>
                🤖 Ohne Auswahl automatisch alle HA-Personen nutzen
              </label>
              <span class="form-hint">Gilt nur, solange oben niemand ausgewählt ist.</span>
            </div>
            <div class="settings-grid" style="margin-top:12px">
              <div class="settings-item">
                <label>Auto-Away Verzögerung (min)</label>
                <div style="display:flex;align-items:center;gap:8px">
                  <input type="range" id="s-presence-away-delay" min="0" max="120" step="5" value="${ihcEsc(a.presence_away_delay_minutes ?? 0)}" style="flex:1">
                  <span id="s-presence-away-delay-val" style="min-width:42px;text-align:right">${ihcEsc(a.presence_away_delay_minutes ?? 0)} min</span>
                </div>
                <span class="form-hint">Wie lange alle Personen abwesend sein müssen bevor IHC auf Abwesend-Modus schaltet. 0 = sofort.</span>
              </div>
              <div class="settings-item">
                <label>Ankunfts-Verzögerung (min)</label>
                <div style="display:flex;align-items:center;gap:8px">
                  <input type="range" id="s-presence-arrive-delay" min="0" max="30" step="1" value="${ihcEsc(a.presence_arrive_delay_minutes ?? 0)}" style="flex:1">
                  <span id="s-presence-arrive-delay-val" style="min-width:42px;text-align:right">${ihcEsc(a.presence_arrive_delay_minutes ?? 0)} min</span>
                </div>
                <span class="form-hint">Wartezeit nach Ankunft bevor Komfortmodus aktiv wird (0 = sofort).</span>
              </div>
            </div>
            <details class="ihc-card" style="margin-top:12px;box-shadow:none;border:1px solid var(--divider-color)" ${a.eta_preheat_enabled ? "open" : ""}>
              <summary style="padding:10px 12px">
                <span class="ihc-card-title" style="font-size:13px">🕒 ETA-Vorheizen
                  ${g.eta_preheat_minutes != null && g.eta_preheat_minutes <= (a.eta_preheat_threshold_minutes ?? 90)
                    ? activeBadge(`Ankunft ~${Math.round(g.eta_preheat_minutes)} min`, "info") : ""}
                </span>
              </summary>
              <div class="ihc-card-body" style="padding-top:8px">
                <div class="info-box" style="margin-bottom:10px">
                  Wenn eine der oben konfigurierten Personen bald nach Hause kommt, heizt IHC die Zimmer
                  automatisch vor – auch wenn gerade kein Zeitplan aktiv ist.<br>
                  <strong>Benötigt:</strong> <em>Google Maps Travel Time</em> oder <em>Waze Travel Time</em>
                  Integration in HA (liefert <code>estimated_arrival_time</code> auf <code>person.*</code>-Entitäten).
                </div>
                <div class="settings-grid">
                  <div class="settings-item">
                    <label>ETA-Vorheizen</label>
                    <select class="form-select" id="eta-preheat-enabled">
                      <option value="false" ${!a.eta_preheat_enabled ? "selected" : ""}>Deaktiviert</option>
                      <option value="true"  ${a.eta_preheat_enabled  ? "selected" : ""}>Aktiviert</option>
                    </select>
                  </div>
                  <div class="settings-item">
                    <label>Vorheizen ab (min vor Ankunft)</label>
                    <input type="number" class="form-input" id="eta-preheat-threshold"
                      min="10" max="120" step="5" value="${ihcEsc(a.eta_preheat_threshold_minutes ?? 90)}">
                    <span class="form-hint">Vorheizen startet wenn Ankunft ≤ diesem Wert (Standard: 90 min)</span>
                  </div>
                </div>
                ${a.eta_preheat_enabled ? (() => {
                  const entities = a.presence_entities || [];
                  const arrivals = entities.map(eid => {
                    const st = this._hass?.states[eid];
                    if (!st) return null;
                    const t = st.attributes?.estimated_arrival_time;
                    if (!t) return null;
                    const arrival = new Date(t);
                    const mins = Math.round((arrival - new Date()) / 60000);
                    if (mins < 0 || mins > (a.eta_preheat_threshold_minutes ?? 90)) return null;
                    const name = st.attributes?.friendly_name || eid;
                    const time = arrival.toLocaleTimeString('de-DE', {hour:'2-digit', minute:'2-digit'});
                    return `<div style="font-size:11px;color:#1565c0;margin-top:4px">⏱ ${this._esc(name)}: ~${ihcEsc(mins)} min (${ihcEsc(time)} Uhr)</div>`;
                  }).filter(Boolean);
                  if (!arrivals.length) return `<div style="font-size:11px;color:var(--secondary-text-color);margin-top:6px">Kein ETA erkannt im konfigurierten Fenster</div>`;
                  return `<div style="margin-top:8px;padding:8px;background:#e3f2fd;border-radius:8px;border:1px solid #1565c0">${arrivals.join("")}</div>`;
                })() : ""}
              </div>
            </details>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-presence-settings">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card" id="card-night" ${a.night_setback_enabled || a.preheat_minutes ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🌙 Nacht &amp; Vorheizen
              ${g.night_setback_active ? activeBadge("🌙 Aktiv") : ""}
            </span><span class="ihc-card-sub">Nachts etwas kühler, morgens rechtzeitig warm.</span></div></summary>
          <div class="ihc-card-body">
            ${g.night_setback_active ? `<div class="info-box" style="background:#e3f2fd;border-color:#1565c0;">🌙 Nachtabsenkung ist gerade <strong>aktiv</strong></div>` : ""}
            <div class="settings-grid">
              <div class="settings-item">
                <label>Nachtabsenkung</label>
                <select class="form-select" id="night-setback-enabled">
                  <option value="false" ${!a.night_setback_enabled ? "selected" : ""}>Deaktiviert</option>
                  <option value="true" ${a.night_setback_enabled ? "selected" : ""}>Aktiviert</option>
                </select>
                <span class="form-hint">Senkt alle Zimmertemperaturen nachts automatisch ab um Energie zu sparen.</span>
              </div>
              <div class="settings-item">
                <label>Absenkungsbetrag (°C)</label>
                <input type="number" class="form-input" id="night-setback-offset" min="0.5" max="6" step="0.5" value="${ihcEsc(a.night_setback_offset ?? 2)}">
                <span class="form-hint">Um diesen Betrag werden alle Zieltemperaturen in der Nacht reduziert.</span>
              </div>
              <div class="settings-item">
                <label>Vorheiz-Vorlaufzeit (min)</label>
                <input type="number" class="form-input" id="preheat-minutes" min="0" max="120" step="5" value="${ihcEsc(a.preheat_minutes ?? 0)}">
                <span class="form-hint">Heizung startet so viele Minuten <em>vor</em> dem Zeitplan-Beginn – damit das Zimmer schon warm ist wenn du aufstehst. 0 = deaktiviert.</span>
              </div>
              <div class="settings-item expert-only">
                <label>Vorheizzeit lernen <span style="font-weight:400;font-size:10px">(adaptiv)</span></label>
                <select class="form-select" id="adaptive-preheat-enabled">
                  <option value="true"  ${a.adaptive_preheat_enabled !== false ? "selected" : ""}>Aktiviert</option>
                  <option value="false" ${a.adaptive_preheat_enabled === false  ? "selected" : ""}>Deaktiviert – nur feste Vorlaufzeit</option>
                </select>
                <span class="form-hint">IHC misst, wie lange jedes Zimmer zum Aufheizen braucht, und passt die Vorheiz-Vorlaufzeit pro Zimmer an. Braucht eine Vorheiz-Vorlaufzeit über 0 min.${a.adaptive_preheat_enabled !== false && a.preheat_minutes > 0 ? ` Aktuell: Basiswert ${ihcEsc(a.preheat_minutes)} min.` : ""}</span>
              </div>
              <div class="settings-item expert-only">
                <label>Optimum Start <span style="font-weight:400;font-size:10px">(lernt Aufheizrate je Außentemperatur)</span></label>
                <select class="form-select" id="optimum-start-enabled">
                  <option value="false" ${!a.optimum_start_enabled ? "selected" : ""}>Deaktiviert</option>
                  <option value="true"  ${a.optimum_start_enabled  ? "selected" : ""}>Aktiviert</option>
                </select>
                <span class="form-hint">
                  IHC misst bei jedem Aufheizzyklus wie lange der Raum braucht – getrennt nach Außentemperatur.
                  Bei −5 °C draußen wird länger vorgeheizt als bei +10 °C.
                  Ergebnisse sichtbar im Zimmer-Detail → Verlauf → Lernkurve.
                  Ersetzt das klassische adaptive Vorheizen sobald genug Messungen vorliegen.
                </span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-night-settings">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card" id="card-vacation" ${g.vacation_auto_active || a.vacation_start || a.vacation_calendar || a.holiday_calendar ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">✈️ Urlaub &amp; Feiertage
              ${g.vacation_auto_active ? activeBadge("Aktiv","info") : ""}
              ${g.return_preheat_active ? activeBadge("Vorheizen","info") : ""}
              ${g.holiday_active ? activeBadge("📅 Feiertag","info") : ""}
            </span><span class="ihc-card-sub">Urlaubszeitraum oder Urlaubskalender, Feiertage und Ferien.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">Im Urlaub hält IHC die Urlaubs-Temperatur – im eingetragenen Zeitraum oder solange im Urlaubskalender ein passender Termin läuft.</div>
            ${g.vacation_auto_active ? `<div class="info-box" style="background:#e3f2fd;border-color:#1565c0;">✈️ Automatischer Urlaubs-Modus ist <strong>aktiv</strong></div>` : ""}
            <div class="settings-grid">
              <div class="settings-item">
                <label>Urlaub von</label>
                <input type="date" class="form-input" id="vacation-start" value="${ihcEsc(a.vacation_start || "")}">
              </div>
              <div class="settings-item">
                <label>Urlaub bis (inkl.)</label>
                <input type="date" class="form-input" id="vacation-end" value="${ihcEsc(a.vacation_end || "")}">
              </div>
              <div class="settings-item">
                <label>Rückkehr-Vorheizung (Tage)</label>
                <input type="number" class="form-input" id="vacation-return-preheat" min="0" max="14" step="1" value="${ihcEsc(a.vacation_return_preheat_days ?? 0)}">
                <span class="form-hint">N Tage vor Ende auf Auto schalten (0 = aus)</span>
              </div>
            </div>
            <hr class="divider">
            <div class="settings-grid">
              <div class="settings-item">
                <label>Urlaubs-Kalender</label>
                <input type="text" class="form-input" id="vacation-calendar"
                  placeholder="calendar.urlaub (leer = aus)"
                  value="${ihcEsc(a.vacation_calendar ?? '')}" data-ep-domains="calendar" autocomplete="off">
                <span class="form-hint">Kalender aus HA: läuft ein Termin mit dem Stichwort im Titel, schaltet IHC auf Urlaub.</span>
              </div>
              <div class="settings-item">
                <label>Stichwort im Termin</label>
                <input type="text" class="form-input" id="vacation-calendar-keyword"
                  placeholder="urlaub"
                  value="${ihcEsc(a.vacation_calendar_keyword ?? 'urlaub')}">
                <span class="form-hint">Standard: „urlaub“.</span>
              </div>
              <div class="settings-item">
                <label>Feiertags-/Ferienkalender</label>
                <input type="text" class="form-input" id="holiday-calendar"
                  placeholder="calendar.feiertage (leer = aus)"
                  value="${ihcEsc(a.holiday_calendar ?? '')}" data-ep-domains="calendar" autocomplete="off">
                <span class="form-hint">Läuft ein Termin, gilt der Feiertagsmodus. Auch als Zeitplan-Bedingung „Feiertag/Ferien“ nutzbar.
                  ${g.holiday_active ? '<strong style="color:#1565c0">📅 Feiertag/Ferien aktiv</strong>' : ""}</span>
              </div>
              <div class="settings-item">
                <label>Feiertagsmodus</label>
                <select class="form-select" id="holiday-schedule-mode">
                  <option value="weekend" ${(a.holiday_schedule_mode || 'weekend') === 'weekend' ? 'selected' : ''}>Wochenend-Zeitplan nutzen</option>
                  <option value="comfort" ${a.holiday_schedule_mode === 'comfort' ? 'selected' : ''}>Komforttemperatur halten</option>
                </select>
              </div>
            </div>
            <div class="btn-row">
              <button class="btn btn-primary card-save" id="save-vacation-range">💾 Speichern</button>
              <button class="btn btn-secondary" id="clear-vacation-range">✕ Zeitraum löschen</button>
            </div>
          </div>
        </details>

        <details class="ihc-card set-card" id="card-guest" ${g.guest_mode_active ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🎉 Gäste-Modus
              ${g.guest_mode_active ? activeBadge(`Aktiv${g.guest_remaining_minutes != null ? " · " + ihcEsc(g.guest_remaining_minutes) + "min" : ""}`, "warn") : ""}
            </span><span class="ihc-card-sub">Besuch da? Alle Zimmer auf Wohlfühltemperatur – für eine feste Dauer.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">Alle Zimmer heizen auf ihre Wohlfühltemperatur, Zeitpläne pausieren. Zimmer mit einer Zeitplan-Variante „Gäste-Modus“ folgen stattdessen dieser. Nach Ablauf der Dauer läuft alles wieder normal.</div>
            ${g.guest_mode_active ? `<div class="info-box" style="background:#fce4ec;border-color:#880e4f;">🎉 Gäste-Modus ist <strong>aktiv</strong></div>` : ""}
            <div class="settings-grid">
              <div class="settings-item">
                <label>Standarddauer (Stunden)</label>
                <input type="number" class="form-input" id="guest-duration" min="0" max="168" step="1" value="${ihcEsc(a.guest_duration_hours ?? 24)}">
                <span class="form-hint">Wie lange der Gäste-Modus aktiv bleibt. 0 = unbegrenzt (bis manuell beendet). Max 168 h (7 Tage).</span>
              </div>
            </div>
            <div class="btn-row">
              ${g.guest_mode_active
                ? `<button class="btn btn-secondary" id="deactivate-guest-mode">✕ Gäste-Modus beenden</button>`
                : `<button class="btn btn-secondary" id="activate-guest-mode">🎉 Gäste-Modus jetzt starten</button>`}
              <button class="btn btn-primary card-save" id="save-guest-duration">💾 Speichern</button>
            </div>
          </div>
        </details>

        <details class="ihc-card set-card" id="card-window">
          <summary><div class="set-sum"><span class="ihc-card-title">🪟 Fenster</span><span class="ihc-card-sub">Offene Fenster erkennen – auch ohne Fensterkontakt – und ans Schließen erinnern.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item" style="grid-column:1/-1">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="window-auto-detect-enabled" ${a.window_auto_detect_enabled !== false ? "checked" : ""}>
                  🪟 Sensorlose Fenstererkennung (Temperatursturz)
                </label>
                <span class="form-hint">Nur für Zimmer <b>ohne</b> Fenstersensor: fällt die Raumtemperatur plötzlich stark, wird ein offenes Fenster angenommen und das Thermostat pausiert – bis die Temperatur wieder steigt, höchstens aber für die maximale Dauer.</span>
                <div class="expert-only" style="display:flex;gap:8px;margin-top:6px;flex-wrap:wrap">
                  <label style="flex:1;min-width:120px;font-size:12px">Sturz (°C)
                    <input type="number" class="form-input" id="window-auto-detect-drop" min="0.3" max="3" step="0.1" value="${ihcEsc(a.window_auto_detect_drop ?? 0.8)}"></label>
                  <label style="flex:1;min-width:120px;font-size:12px">innerhalb (min)
                    <input type="number" class="form-input" id="window-auto-detect-minutes" min="2" max="20" step="1" value="${ihcEsc(a.window_auto_detect_minutes ?? 6)}"></label>
                  <label style="flex:1;min-width:120px;font-size:12px">max. Dauer (min)
                    <input type="number" class="form-input" id="window-auto-detect-hold" min="5" max="90" step="5" value="${ihcEsc(a.window_auto_detect_hold_minutes ?? 20)}"></label>
                </div>
              </div>
              <div class="settings-item">
                <label>🪟 Erinnern, wenn ein Fenster länger offen ist (min)</label>
                <input type="number" class="form-input" id="window-reminder-minutes" min="0" max="120" step="5" value="${ihcEsc(a.window_reminder_minutes ?? 15)}">
                <span class="form-hint">Nur bei unter 15 °C draußen. 0 = aus. Löst auch das Event <code>intelligent_heating_control_window_open_too_long</code> für eigene Automationen aus.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-window">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card" id="card-push" ${pushTargets.length ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">📱 Aufs Handy
              ${pushTargets.length ? activeBadge("✓ Aktiv") : ""}
            </span><span class="ihc-card-sub">Wichtige Hinweise zusätzlich als Push – mit Knöpfen zum direkten Reagieren.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item" style="grid-column:1/-1">
                <label>Handys</label>
                <div class="push-list" id="push-targets">
                  ${pushPhones.length ? pushPhones.map(ph => `
                    <label class="push-opt${ph.missing ? " missing" : ""}">
                      <input type="checkbox" data-target="${ihcEsc(ph.service)}" ${pushTargets.includes(ph.service) ? "checked" : ""}>
                      <span class="push-opt-name">📱 ${this._esc(ph.name)}</span>
                      <small>${ph.missing ? "<span>nicht gefunden</span> · " : ""}${ihcEsc("notify." + ph.service)}</small>
                    </label>`).join("") : `<div class="form-hint">Keine Home-Assistant-App gefunden. Installiere die App auf dem Handy und melde dich an – danach erscheint das Handy hier.</div>`}
                </div>
              </div>
              <div class="settings-item" style="grid-column:1/-1">
                <label>Was soll aufs Handy?</label>
                <div class="push-list" id="push-kinds">
                  ${PUSH_KINDS.map(([kind, label, hint]) => `
                    <label class="push-opt">
                      <input type="checkbox" data-kind="${ihcEsc(kind)}" ${pushKinds.includes(kind) ? "checked" : ""}>
                      <span class="push-opt-name">${ihcEsc(label)}</span>
                      ${hint ? `<small>${ihcEsc(hint)}</small>` : ""}
                    </label>`).join("")}
                </div>
                <span class="form-hint">Alles bleibt außerdem wie bisher in der Glocke von Home Assistant. Erledigt sich ein Hinweis (Fenster zu, Luft trocken), verschwindet er auch vom Handy.</span>
              </div>
              <div class="settings-item" style="grid-column:1/-1">
                <label>🌙 Ruhezeit</label>
                <div class="push-quiet">
                  <input type="time" class="form-input" id="push-quiet-start" value="${ihcEsc(a.push_quiet_start ?? "22:00")}">
                  <span>bis</span>
                  <input type="time" class="form-input" id="push-quiet-end" value="${ihcEsc(a.push_quiet_end ?? "07:00")}">
                </div>
                <span class="form-hint">In der Ruhezeit wartet ein Push bis zu ihrem Ende. Beide Felder leer = keine Ruhezeit.</span>
              </div>
              <div class="settings-item" style="grid-column:1/-1">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="push-only-home" ${a.push_only_home ? "checked" : ""}>
                  🏠 Nur an Handys, die gerade zu Hause sind
                </label>
                <span class="form-hint">Erkennt IHC am Standort der App. Wer unterwegs ist, bekommt dann z. B. keine Lüft-Erinnerung.</span>
              </div>
            </div>
            <div class="btn-row">
              <button class="btn btn-secondary" id="push-test">📨 Test senden</button>
              <button class="btn btn-primary card-save" id="save-push">💾 Speichern</button>
            </div>
          </div>
        </details>
      </section>

      <!-- ══ Komfort ══════════════════════════════════════════════════ -->
      <section class="set-section" id="sec-comfort">
        <div class="set-section-head"><h2>🛋️ Komfort</h2><p>Wohlfühlen: warm aufwachen, persönliches Wärmeempfinden und gute Luft.</p></div>

        <details class="ihc-card set-card" id="card-comfort" open>
          <summary><div class="set-sum"><span class="ihc-card-title">⏰ Aufwachen & Wärmeempfinden</span><span class="ihc-card-sub">Warm aufwachen, wer es wärmer mag und „Mir ist kalt/warm“.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item">
                <label>⏰ Warm aufwachen – so lange vor dem Wecker heizen (min)</label>
                <input type="number" class="form-input" id="wakeup-preheat" min="0" max="180" step="5" value="${ihcEsc(a.wakeup_preheat_minutes ?? 30)}">
              </div>
              <div class="settings-item">
                <label>… und danach warm halten (min)</label>
                <input type="number" class="form-input" id="wakeup-comfort" min="0" max="240" step="5" value="${ihcEsc(a.wakeup_comfort_minutes ?? 60)}">
              </div>
            </div>
            <span class="form-hint">${alarms.length
              ? `Gefundene Wecker: ${alarms.map(e => this._esc(this._friendly(e))).join(", ")}. Pro Zimmer einschalten unter Zimmer → ⚙️ Einstellungen → Warm aufwachen.`
              : "Kein Handy-Wecker gefunden – in der Home-Assistant-App den Sensor „Nächster Wecker“ aktivieren."}</span>
            <hr class="divider">
            <div class="settings-item">
              <label>🧑‍🤝‍🧑 Wärmeempfinden pro Person (°C)</label>
              ${persons.length ? persons.map(p => `
                <div class="entity-row" style="margin-top:4px">
                  <span style="flex:1">${this._esc(this._friendly(p))}</span>
                  <input type="number" class="form-input person-pref" data-person="${this._esc(p)}" min="-3" max="3" step="0.5" value="${prefOffset(p)}" style="max-width:90px">
                </div>`).join("") : `<span class="form-hint">Keine Personen in Home Assistant angelegt.</span>`}
              <span class="form-hint">z. B. +1 = mag es 1 °C wärmer. Es gilt der Durchschnitt aller, die gerade zu Hause sind. Frostschutz, Abwesend und manuelle Werte bleiben unverändert.</span>
            </div>
            <hr class="divider">
            <div class="settings-grid">
              <div class="settings-item">
                <label>🥶/🥵 „Mir ist kalt/warm“ wirkt für (min)</label>
                <input type="number" class="form-input" id="feel-duration" min="15" max="480" step="15" value="${ihcEsc(a.feel_duration_minutes ?? 120)}">
              </div>
              <div class="settings-item">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                  <input type="checkbox" id="feel-learning" ${a.feel_learning_enabled !== false ? "checked" : ""}>
                  🧠 Daraus lernen
                </label>
                <span class="form-hint">Wer mehrmals zur gleichen Tageszeit friert, bekommt dann dauerhaft etwas mehr Wärme (max. ±1,5 °C).</span>
              </div>
            </div>
            <div class="expert-only">
              <hr class="divider">
              <div class="settings-grid">
                <div class="settings-item expert-only">
                  <label>Gefühlte Temperatur berücksichtigen</label>
                  <select class="form-select" id="felt-temp-enabled">
                    <option value="false" ${!a.felt_temp_adjustment_enabled ? "selected" : ""}>Deaktiviert (Standard)</option>
                    <option value="true" ${a.felt_temp_adjustment_enabled ? "selected" : ""}>Aktiviert</option>
                  </select>
                  <span class="form-hint">
                    Wirkt sich nur auf Zimmer mit Feuchtesensor aus: fühlt sich der Raum laut Luftfeuchte kälter an
                    als der Sensor misst (trockene Luft), wird der Sollwert leicht angehoben – gedeckelt durch die
                Max. Anhebung. Reine Komfort-Feinjustierung, ersetzt nicht den Raumsensor.
                  </span>
                </div>
                <div class="settings-item expert-only">
                  <label>Max. Anhebung (°C)</label>
                  <input type="number" class="form-input" id="felt-temp-max" min="0.5" max="4" step="0.5" value="${ihcEsc(a.felt_temp_adjustment_max ?? 1.5)}">
                  <span class="form-hint">Obergrenze für die Sollwert-Anhebung durch die gefühlte Temperatur.</span>
                </div>
              </div>
            </div>
            <div class="btn-row">
              <button class="btn btn-primary card-save" id="save-comfort">💾 Speichern</button>
              <button class="btn btn-secondary" id="reset-comfort-learning">🧠 Gelerntes zurücksetzen</button>
            </div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-air" ${a.outdoor_humidity_sensor ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🌬️ Lüften &amp; Schimmel
              ${g.outdoor_humidity != null ? activeBadge(`${g.outdoor_humidity.toFixed(0)}% Außenfeuchte`) : ""}
            </span><span class="ihc-card-sub">Lüftungshinweise aus Feuchte und CO₂, Schimmelschutz.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">
              IHC analysiert Luftfeuchtigkeit und CO₂-Werte und zeigt im Dashboard einen Lüftungshinweis an
              (🪟 oder 🌬️) wenn Lüften empfohlen wird. Je mehr Sensoren konfiguriert sind desto präziser die Empfehlung –
              aber alles optional.
            </div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Außenfeuchte-Sensor</label>
                <input type="text" class="form-input" id="outdoor-humidity-sensor"
                  placeholder="sensor.aussenfeuchte (leer = deaktiviert)"
                  value="${ihcEsc(a.outdoor_humidity_sensor ?? '')}" data-ep-domains="sensor" autocomplete="off">
                <span class="form-hint">Wird genutzt um zu prüfen ob Lüften bei hoher Außenfeuchte (Nebel, Regen) sinnvoll ist. Verhindert unnötige Empfehlungen.</span>
              </div>
              <div class="settings-item">
                <label>Lüftungsempfehlungen</label>
                <select class="form-select" id="ventilation-advice-enabled">
                  <option value="true"  ${a.ventilation_advice_enabled !== false ? "selected" : ""}>Aktiviert</option>
                  <option value="false" ${a.ventilation_advice_enabled === false  ? "selected" : ""}>Deaktiviert</option>
                </select>
                <span class="form-hint">CO₂- und Feuchtesensoren trägst du pro Zimmer ein: Zimmer → ⚙️ Einstellungen.</span>
              </div>
              <div class="settings-item">
                <label>Schimmelschutz darf Preset-Maximum überschreiten</label>
                <select class="form-select" id="mold-boost-exceeds-max">
                  <option value="false" ${!a.mold_boost_exceeds_preset_max ? "selected" : ""}>Nein – Eco-/Schlaf-/Abwesend-Maximum bleibt hart</option>
                  <option value="true"  ${a.mold_boost_exceeds_preset_max  ? "selected" : ""}>Ja – +1 °C Aufschlag bei Schimmelrisiko erlaubt</option>
                </select>
  <span class="form-hint">Bei Schimmelgefahr heizt IHC das Zimmer 1 °C wärmer.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-ventilation-settings">💾 Speichern</button></div>
          </div>
        </details>
      </section>

      <!-- ══ Sparen & Energie ═════════════════════════════════════════ -->
      <section class="set-section" id="sec-energy">
        <div class="set-section-head"><h2>💶 Sparen &amp; Energie</h2><p>Weniger verbrauchen: Spar-Regler, Restwärme, Berichte – für Profis außerdem Strompreis, Solar und Rollläden.</p></div>

        <details class="ihc-card set-card" id="card-saving" open>
          <summary><div class="set-sum"><span class="ihc-card-title">💶 Heizkosten sparen</span><span class="ihc-card-sub">Ein Regler für alle Zimmer, Restwärme nutzen und Berichte.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-item">
              <label>Spar-Regler: alle Wohlfühltemperaturen absenken um</label>
              <div class="comfort-pick">
                <input type="range" id="saving-offset" min="0" max="3" step="0.5" value="${ihcEsc(saving)}">
                <span id="saving-offset-val">${saving.toFixed(1)} °C</span>
              </div>
              <span class="form-hint"><span id="saving-offset-est">${saving > 0 ? `≈ ${Math.round(saving * 6)} % weniger Heizenergie.` : "Faustregel: jedes Grad weniger spart rund 6 % Heizenergie."}</span> Frostschutz, Abwesend, Urlaub und manuell eingestellte Werte bleiben unverändert.</span>
            </div>
            <div class="settings-grid" style="margin-top:8px">
              <div class="settings-item" style="grid-column:1/-1">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="afterheat-enabled" ${a.afterheat_enabled !== false ? "checked" : ""}>
                  ♨️ Restwärme nutzen
                </label>
                <span class="form-hint">IHC lernt pro Zimmer, wie weit die Temperatur nach dem Schließen des Ventils noch steigt, und schließt es entsprechend früher – nicht mehr zu warm, weniger Verbrauch. Braucht ein Raumthermometer, greift nach 3 gemessenen Heizphasen.</span>
              </div>
              <div class="settings-item">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                  <input type="checkbox" id="monthly-report" ${a.monthly_report_enabled !== false ? "checked" : ""}>
                  📬 Monatsbericht
                </label>
                <span class="form-hint">Am Monatsanfang eine Benachrichtigung: Verbrauch, Vergleich zum Vormonat, was IHC gespart hat und Hinweise.</span>
              </div>
              <div class="settings-item">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                  <input type="checkbox" id="weekly-report" ${a.weekly_report_enabled ? "checked" : ""}>
                  🗓 Wochenbericht
                </label>
                <span class="form-hint">Montags kurz: Verbrauch, gespart, feuchte Zimmer, wie oft von Hand verstellt.</span>
              </div>
              <div class="settings-item">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                  <input type="checkbox" id="solar-gain-forecast" ${a.solar_gain_forecast_enabled ? "checked" : ""}>
                  ☀️ Sonnenprognose
                </label>
                <span class="form-hint">An sonnigen Tagen heizen Zimmer mit Fensterausrichtung kurz bevor die Sonne kommt etwas weniger – die Sonne heizt gratis.</span>
              </div>
              <div class="settings-item expert-only">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
                  <input type="checkbox" id="setback-limit" ${a.setback_limit_enabled ? "checked" : ""}>
                  📉 Absenkung automatisch begrenzen
                </label>
                <span class="form-hint">Eco/Schlafen nie tiefer als das Zimmer nachts sinnvoll abkühlt – bei Wärmepumpe höchstens 2 °C. Empfehlung je Zimmer: Status → Raumphysik.</span>
              </div>
              <div class="settings-item expert-only">
                <label>Sonnenprognose – Absenkung (°C)</label>
                <input type="number" class="form-input" id="solar-gain-offset" value="${ihcEsc(a.solar_gain_offset ?? 1)}" step="0.5" min="0.5" max="4">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:6px">
                  <input type="checkbox" id="solar-gain-partly" ${a.solar_gain_include_partly ? "checked" : ""}> auch bei „teils bewölkt“
                </label>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-saving">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-power" ${hasEnergy ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">⚡ Strompreis &amp; Solar
              ${g.solar_boost > 0 ? activeBadge("☀️ Solar-Boost") : ""}
              ${g.energy_price_eco_active ? activeBadge("💶 Eco","warn") : ""}
            </span><span class="ihc-card-sub">Fester oder dynamischer Strompreis, PV-Überschuss und Hausbatterie.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item">
                <label>Fester Energiepreis (€/kWh) <span style="font-size:10px;color:var(--secondary-text-color)">(optional)</span></label>
                <input type="number" class="form-input" id="static-energy-price" min="0.01" max="2" step="0.01" value="${ihcEsc(a.static_energy_price ?? '')}" placeholder="z.B. 0.09 (leer = nur kWh)">
                <span class="form-hint">Wenn kein dynamischer Preis-Sensor vorhanden: fester Preis für die Kostenanzeige (Gas ≈ 0,09 €/kWh, Fernwärme ≈ 0,11 €/kWh).</span>
              </div>
            </div>
            <hr class="divider">
            <div class="card-title" style="font-size:13px;margin:8px 0">☀️ Solarüberschuss-Heizung</div>
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Wenn die Photovoltaik-Anlage mehr Strom produziert als verbraucht wird, heizt IHC etwas kräftiger – so nutzt du den Überschuss sinnvoll.
            </p>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Solar-Leistungssensor</label>
                <input type="text" class="form-input" id="solar-entity"
                  placeholder="sensor.solar_power (leer = aus)"
                  value="${ihcEsc(a.solar_entity ?? '')}" data-ep-domains="sensor" autocomplete="off">
                <span class="form-hint">Sensor der die aktuelle Erzeugungsleistung in Watt liefert.</span>
              </div>
              <div class="settings-item">
                <label>Überschuss-Schwelle (W)</label>
                <input type="number" class="form-input" id="solar-surplus-threshold" min="100" max="10000" step="100" value="${ihcEsc(a.solar_surplus_threshold ?? 1000)}">
                <span class="form-hint">Erst ab diesem Überschuss wird der Heizboost aktiviert.</span>
              </div>
              <div class="settings-item">
                <label>Heizboost bei Solar (°C)</label>
                <input type="number" class="form-input" id="solar-boost-temp" min="0.5" max="5" step="0.5" value="${ihcEsc(a.solar_boost_temp ?? 1)}">
                <span class="form-hint">Alle Zieltemperaturen werden um diesen Wert angehoben wenn Solar-Überschuss vorhanden ist.</span>
              </div>
            </div>
            <hr class="divider">
            <div class="card-title" style="font-size:13px;margin:8px 0">💶 Dynamischer Strompreis (z.B. Tibber)</div>
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Bei sehr hohen Strompreisen senkt IHC die Zieltemperaturen etwas ab – du heizt dann weniger in der teuren Zeit.
            </p>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Preis-Sensor</label>
                <input type="text" class="form-input" id="energy-price-entity"
                  placeholder="sensor.strompreis (leer = aus)"
                  value="${ihcEsc(a.energy_price_entity ?? '')}" data-ep-domains="sensor" autocomplete="off">
                <span class="form-hint">z.B. Tibber-Integration <code>sensor.tibber_current_price</code>.</span>
              </div>
              <div class="settings-item">
                <label>Teuer-Schwelle (€/kWh)</label>
                <input type="number" class="form-input" id="energy-price-threshold" min="0.05" max="2" step="0.01" value="${ihcEsc(a.energy_price_threshold ?? 0.30)}">
                <span class="form-hint">Über diesem Preis gilt Strom als „teuer" und der Eco-Modus wird aktiv.</span>
              </div>
              <div class="settings-item">
                <label>Eco-Absenkung bei hohem Preis (°C)</label>
                <input type="number" class="form-input" id="energy-price-eco-offset" min="0.5" max="6" step="0.5" value="${ihcEsc(a.energy_price_eco_offset ?? 2)}">
                <span class="form-hint">Um diesen Betrag werden die Zieltemperaturen in der teuren Zeit reduziert.</span>
              </div>
              <div class="settings-item">
                <label>Preis-Prognose-Attribut</label>
                <input type="text" class="form-input" id="price-forecast-attribute"
                  placeholder="today_prices"
                  value="${ihcEsc(a.price_forecast_attribute ?? 'today_prices')}">
                <span class="form-hint">Attributname für stündliche Preise (Tibber/Nordpool). Standard: <code>today_prices</code>.</span>
              </div>
            </div>
            <div class="card-title" style="font-size:13px;margin:12px 0 8px">🕐 Feste Tarifzeiten (Hoch-/Niedertarif)</div>
            ${g.tariff_level ? `<div style="font-size:13px;margin:0 0 6px"><span>Jetzt:</span> <strong>${ihcEsc({ high: "Hochtarif", low: "Niedertarif", normal: "Normaltarif" }[g.tariff_level] || "")}</strong></div>` : ""}
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Für Tarife ohne Stundenpreise: Wärmepumpen-Tarif mit Hoch- und Niedertarif oder zeitvariable Netzentgelte (§14a Modul 3).
              Im Hochtarif senkt IHC um die Eco-Absenkung ab, im Niedertarif hebt es um den Heizboost an; mit „Vorheizen“ wird vor dem Hochtarif vorgeheizt.
              Stundenpreise eines Preis-Sensors haben Vorrang.
            </p>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Hochtarif-Zeiten</label>
                <input type="text" class="form-input" id="tariff-high-windows" value="${ihcEsc(a.tariff_high_windows || "")}" placeholder="17:00-20:00" autocomplete="off">
                <span class="form-hint">Mehrere mit Komma, Wochentage davor möglich: <code>Mo-Fr 06:00-08:00, 17:00-20:00</code>.</span>
              </div>
              <div class="settings-item">
                <label>Niedertarif-Zeiten</label>
                <input type="text" class="form-input" id="tariff-low-windows" value="${ihcEsc(a.tariff_low_windows || "")}" placeholder="22:00-06:00" autocomplete="off">
                <span class="form-hint">Leer = keine. Über Mitternacht geht: <code>22:00-06:00</code>.</span>
              </div>
            </div>
            <div class="settings-item" style="margin-top:10px">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="price-preheat-enabled" ${a.price_preheat_enabled ? "checked" : ""}>
                Vor teuren Stunden vorheizen (vorausschauend)
              </label>
              <span class="form-hint">Braucht Stundenpreise oder Hochtarif-Zeiten. Kommt eine teure Phase, heizt IHC jedes Zimmer vorher gerade so weit vor, dass es ohne Heizen durchkommt – berechnet aus dem gelernten Zimmer-Modell. Zimmer im Eco-, Schlaf- oder Abwesend-Betrieb heizen nicht vor.</span>
            </div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Vorheizen höchstens (°C)</label>
                <input type="number" class="form-input" id="price-preheat-max" min="0.5" max="3" step="0.5" value="${ihcEsc(a.price_preheat_max_k ?? 1.5)}">
              </div>
              ${g.price_plan ? `<div class="settings-item">
                <label>Nächste teure Phase</label>
                <div style="font-size:13px"><strong>${ihcEsc(this._clockOf(g.price_plan.start))} – ${ihcEsc(this._clockOf(g.price_plan.end))}</strong> · ${g.price_plan.source === "tariff" ? `<span>Hochtarif</span>` : `${ihcEsc(Number(g.price_plan.price).toFixed(2))} €/kWh`}${g.price_plan.now ? ` · <span>gerade jetzt</span>` : ""}</div>
              </div>` : ""}
            </div>
            <hr class="divider">
            <div class="card-title" style="font-size:13px;margin:8px 0">🔋 Echtes Lastmanagement
              ${a.load_management_enabled && g.battery_soc != null ? activeBadge(`${g.battery_soc.toFixed(0)}% Batterie`) : ""}
            </div>
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Koppelt den Solar-Boost und den Strompreis-Offset oben an den Batteriestand, statt beide
              isoliert reagieren zu lassen: Solar-Boost erst wenn die Batterie ausreichend voll ist,
              Eco-Absenkung auch bei niedrigem Batteriestand ohne aktuellen Solarüberschuss. Ohne
              diese Einstellung verhalten sich Solar-Boost/Preis-Offset exakt wie bisher.
            </p>
            <div class="settings-item" style="margin-bottom:10px">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="load-management-enabled" ${a.load_management_enabled ? "checked" : ""}>
                Lastmanagement aktivieren
              </label>
            </div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Batterie-Ladestand-Sensor</label>
                <input type="text" class="form-input" id="battery-soc-entity" value="${ihcEsc(a.battery_soc_entity ?? "")}"
                  placeholder="sensor.hausbatterie_ladestand" data-ep-domains="sensor" autocomplete="off">
              </div>
              <div class="settings-item">
                <label>Batterie niedrig ab (%)</label>
                <input type="number" class="form-input" id="battery-soc-low" min="0" max="50" step="5" value="${ihcEsc(a.battery_soc_low_threshold ?? 20)}">
              </div>
              <div class="settings-item">
                <label>Batterie voll genug ab (%)</label>
                <input type="number" class="form-input" id="battery-soc-full" min="50" max="100" step="5" value="${ihcEsc(a.battery_soc_full_threshold ?? 90)}">
                <span class="form-hint">Solar-Boost wird erst ab diesem Ladestand freigegeben.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-energy-settings">💾 Speichern</button></div>
            <div class="info-box" style="margin-top:8px">💡 Aktuelle Messwerte (Laufzeit, Energie, Solar, Preis, Batterie) stehen im Tab <strong>📊 Status</strong>.</div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-covers" ${hasCovers ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🪟 Rollläden</span><span class="ihc-card-sub">Wie bei Loxone: Sonne nutzen, beschatten, nachts dämmen, Sturmschutz.</span></div></summary>
          <div class="ihc-card-body">
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Pro Zimmer aktivieren (Zimmer → ⚙️ Einstellungen → Rollläden). Tagesablauf in der Heizsaison:
              nachts zu (Wärmedämmung) → morgens zu, bis die Sonne auf die Fassade kommt → Sonne nutzen,
              erst bei Überhitzung beschatten → abends wieder zu. Im Sommer wird vorsorglich beschattet.
              Bewölkung erkennt IHC über den Helligkeitssensor des Zimmers oder – ohne Sensor – über die Wettervorhersage.
            </p>
            <div class="settings-grid">
              <div class="settings-item" style="grid-column:1/-1">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="solar-night-insulation" ${a.solar_night_insulation_enabled !== false ? "checked" : ""}>
                  🌙 Nachts schließen (Wärmedämmung, nur Heizsaison)
                </label>
              </div>
              <div class="settings-item">
                <label>Morgens öffnen</label>
                <select class="form-select" id="solar-morning-mode">
                  <option value="sun" ${(a.solar_morning_mode || "sun") === "sun" ? "selected" : ""}>wenn die Sonne auf die Fassade kommt</option>
                  <option value="sunrise" ${a.solar_morning_mode === "sunrise" ? "selected" : ""}>bei Sonnenaufgang</option>
                </select>
              </div>
              <div class="settings-item">
                <label>Spätestens öffnen um</label>
                <input type="time" class="form-input" id="solar-morning-latest" value="${ihcEsc(a.solar_morning_latest_time || "09:30")}">
                <span class="form-hint">Für Fassaden ohne Sonne (z. B. Nordseite) oder trübe Tage.</span>
              </div>
            </div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Min. Sonnenhöhe (°)</label>
                <input type="number" class="form-input" id="solar-min-elevation" min="0" max="45" step="1" value="${ihcEsc(a.solar_min_elevation ?? 10)}">
                <span class="form-hint">Erst ab dieser Sonnenelevation wird die passive Solarheizung/-beschattung aktiv.</span>
              </div>
              <div class="settings-item">
                <label>Beschattungs-Position (%)</label>
                <input type="number" class="form-input" id="solar-shade-position" min="0" max="100" step="5" value="${ihcEsc(a.solar_shade_position ?? 20)}">
                <span class="form-hint">Rolladen-Position bei aktiver Beschattung (0 = ganz zu, 100 = ganz offen).</span>
              </div>
              <div class="settings-item">
                <label>Min. Außentemp. für Solarheizung (°C)</label>
                <input type="number" class="form-input" id="solar-heat-min-outdoor" min="-25" max="15" step="0.5" value="${ihcEsc(a.solar_heat_min_outdoor ?? -20)}">
                <span class="form-hint">Standard −20 °C: Sonne durchs Fenster lohnt sich auch bei Frost.</span>
              </div>
            </div>
            <div class="settings-item" style="margin-top:10px">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="solar-weather-protection-enabled" ${a.solar_weather_protection_enabled ? "checked" : ""}>
                🌬️ Wetterschutz: Rolladen bei Wind/Regen/Schnee/Hagel automatisch anheben
              </label>
              <span class="form-hint">Nutzt die Wettervorhersage (Grundlagen → Außentemperatur &amp; Wetter). Sicherheits-Override, übersteuert die normale Solarlogik.</span>
            </div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Wind-Schwelle (km/h)</label>
                <input type="number" class="form-input" id="solar-wind-speed-threshold" min="10" max="120" step="5" value="${ihcEsc(a.solar_wind_speed_threshold ?? 40)}">
                <span class="form-hint">Stufe 2 (Sturm): ab dieser Windgeschwindigkeit oder Böe fahren die Rolladen in Schutzstellung. Muss zur Einheit des Wetter-Entity passen.</span>
              </div>
              <div class="settings-item">
                <label>Warn-Schwelle (km/h)</label>
                <input type="number" class="form-input" id="solar-wind-warn-threshold" min="0" max="120" step="5" value="${ihcEsc(a.solar_wind_warn_threshold ?? 25)}">
                <span class="form-hint">Stufe 1 (Wind): ab hier bewegt IHC die Rolladen nicht mehr. 0 = aus.</span>
              </div>
              <div class="settings-item">
                <label>Wartezeit nach dem Sturm (min)</label>
                <input type="number" class="form-input" id="solar-weather-resume" min="0" max="120" step="5" value="${ihcEsc(a.solar_weather_resume_minutes ?? 15)}">
                <span class="form-hint">So lange muss es ruhig bleiben, bevor die Rolladen wieder normal gesteuert werden – kein Hin und Her bei Böen.</span>
              </div>
              <div class="settings-item">
                <label>Rollo-Übersteuerung – Re-Arm-Zeit (min)</label>
                <input type="number" class="form-input" id="solar-override-rearm" min="10" max="720" step="10" value="${ihcEsc(a.solar_cover_override_rearm_minutes ?? 120)}">
                <span class="form-hint">Wie lange IHC ein von Hand verstelltes Rollo in Ruhe lässt, bevor es die Steuerung wieder übernimmt.</span>
              </div>
            </div>
            <hr class="divider">
            <div class="card-title" style="font-size:13px;margin:8px 0">🌙 Abendliche Privatsphäre-Schließung</div>
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Schließt opt-in konfigurierte Zimmer (Zimmer → ⚙️ Einstellungen → Rollläden) fix nach Uhrzeit oder Sonnenuntergang,
              unabhängig von der Heiz-/Kühllogik.
            </p>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Modus</label>
                <select class="form-select" id="solar-privacy-mode">
                  <option value="sunset" ${(a.solar_evening_privacy_mode ?? "sunset") === "sunset" ? "selected" : ""}>Bei Sonnenuntergang</option>
                  <option value="time" ${a.solar_evening_privacy_mode === "time" ? "selected" : ""}>Feste Uhrzeit</option>
                </select>
              </div>
              <div class="settings-item">
                <label>Uhrzeit (nur Modus "Feste Uhrzeit")</label>
                <input type="time" class="form-input" id="solar-privacy-time" value="${ihcEsc(a.solar_evening_privacy_time ?? "21:00")}">
              </div>
              <div class="settings-item">
                <label>Rolladen-Position (%)</label>
                <input type="number" class="form-input" id="solar-privacy-position" min="0" max="100" step="5" value="${ihcEsc(a.solar_evening_privacy_position ?? 0)}">
              </div>
            </div>
            <hr class="divider">
            <div class="card-title" style="font-size:13px;margin:8px 0">💡 Helligkeits-/Lux-Hysterese</div>
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Nur relevant für Zimmer mit konfiguriertem Lux-Sensor (Zimmer → ⚙️ Einstellungen → Rollläden) – verschärft den
              geometrischen Sonnenwinkel-Check, um Flackern bei durchziehenden Wolken zu vermeiden.
            </p>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Ein-Schwelle (lx)</label>
                <input type="number" class="form-input" id="solar-lux-on" min="0" max="2000" step="10" value="${ihcEsc(a.lux_on_threshold ?? 350)}">
              </div>
              <div class="settings-item">
                <label>Aus-Schwelle (lx)</label>
                <input type="number" class="form-input" id="solar-lux-off" min="0" max="2000" step="10" value="${ihcEsc(a.lux_off_threshold ?? 270)}">
              </div>
            </div>
            <hr class="divider">
            <div class="card-title" style="font-size:13px;margin:8px 0">📺 Blendschutz-Zone (TV/Bildschirm)</div>
            <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 10px">
              Nur relevant für Zimmer mit aktiviertem Blendschutz (Zimmer → ⚙️ Einstellungen → Rollläden) – fährt bei niedrigem
              Sonnenwinkel stärker runter als die Heiz-/Kühllogik verlangen würde.
            </p>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Max. Sonnenhöhe (°)</label>
                <input type="number" class="form-input" id="solar-glare-max-elevation" min="0" max="30" step="1" value="${ihcEsc(a.solar_glare_max_elevation ?? 15)}">
              </div>
              <div class="settings-item">
                <label>Rolladen-Position (%)</label>
                <input type="number" class="form-input" id="solar-glare-position" min="0" max="100" step="5" value="${ihcEsc(a.solar_glare_position ?? 30)}">
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-covers">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-loadshed" ${a.load_shed_limit_w > 0 || a.grid_dimming_entity ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🔌 Lastabwurf
              ${a.load_shed_active ? activeBadge("Gerade aktiv","warn") : ""}
              ${g.grid_dimming_active ? activeBadge("§14a gedimmt","warn") : ""}
            </span><span class="ihc-card-sub">Elektrische Heizung: kurz zurücknehmen, wenn die Hausleistung zu hoch ist.</span></div></summary>
          <div class="ihc-card-body">
            <div class="form-hint" style="margin-bottom:8px">Für elektrische Heizung (Wärmepumpe, Heizstab, Infrarot): Überschreitet die Hausleistung die Grenze, nimmt IHC alle Zimmer kurz etwas zurück – bis die Leistung wieder unter 90 % liegt.${a.load_shed_active ? " <strong>Gerade aktiv.</strong>" : ""}</div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Leistungssensor (W oder kW)</label>
                <input type="text" class="form-input" id="load-shed-entity" value="${ihcEsc(a.load_shed_power_entity || "")}" placeholder="sensor.hausleistung" data-ep-domains="sensor" autocomplete="off">
              </div>
              <div class="settings-item">
                <label>Grenze (W, 0 = aus)</label>
                <input type="number" class="form-input" id="load-shed-limit" value="${ihcEsc(a.load_shed_limit_w ?? 0)}" step="100" min="0" max="50000">
              </div>
              <div class="settings-item">
                <label>Absenkung (°C)</label>
                <input type="number" class="form-input" id="load-shed-offset" value="${ihcEsc(a.load_shed_offset ?? 2)}" step="0.5" min="0.5" max="5">
              </div>
            </div>
            <hr class="divider">
            <div class="card-title" style="font-size:13px;margin:8px 0">⚡ §14a-Dimmung (Netzbetreiber)</div>
            <div class="form-hint" style="margin-bottom:8px">Wärmepumpe oder Heizstab als steuerbare Verbrauchseinrichtung: Dimmt der Netzbetreiber (Signal der Steuerbox, z. B. Relais → binary_sensor), nimmt IHC alle Zimmer etwas zurück und heizt nicht vor. Mit Lastabwurf zusammen gilt die größere Absenkung.</div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Dimmsignal (an = gedimmt)</label>
                <input type="text" class="form-input" id="grid-dimming-entity" value="${ihcEsc(a.grid_dimming_entity || "")}" placeholder="binary_sensor.steuerbox_dimmung" data-ep-domains="binary_sensor,input_boolean,switch" autocomplete="off">
              </div>
              <div class="settings-item">
                <label>Absenkung beim Dimmen (°C)</label>
                <input type="number" class="form-input" id="grid-dimming-offset" value="${ihcEsc(a.grid_dimming_offset ?? 1)}" step="0.5" min="0.5" max="5">
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-load-shed">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-peak" ${a.peak_shaving_enabled ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">📶 Peak Shaving – Heizungsstaffelung
              ${a.peak_shaving_enabled ? activeBadge("Aktiv") : ""}
              ${g.peak_shaving_active ? activeBadge("Läuft","warn") : ""}
            </span><span class="ihc-card-sub">Zimmer nacheinander statt alle gleichzeitig hochfahren.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">Verhindert Lastspitzen beim Hochfahren der Heizung. Räume mit niedrigerer Priorität werden gestaffelt zugeschaltet, statt alle gleichzeitig.</div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Peak Shaving aktiviert</label>
                <select class="form-select" id="peak-shaving-enabled">
                  <option value="false" ${!a.peak_shaving_enabled ? "selected" : ""}>Deaktiviert</option>
                  <option value="true"  ${a.peak_shaving_enabled  ? "selected" : ""}>Aktiviert</option>
                </select>
              </div>
              <div class="settings-item">
                <label>Staffelungsverzögerung (min)</label>
                <input type="number" class="form-input" id="peak-shaving-delay" min="1" max="15" step="1"
                  value="${ihcEsc(a.peak_shaving_delay_minutes ?? 3)}">
                <span class="form-hint">Nach dem Einschalten der Heizung werden Räume mit niedrigerer Anforderung erst nach dieser Zeit voll gezählt.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-peak-shaving-settings">💾 Speichern</button></div>
          </div>
        </details>
      </section>

      <!-- ══ Technik ══════════════════════════════════════════════════ -->
      <section class="set-section" id="sec-tech">
        <div class="set-section-head"><h2>🔧 Technik</h2><p>Für Bastler: Ventilpflege, Kessel-Relais, Vorlauf, Durchfluss, Gruppen und Statistik.</p></div>

        <details class="ihc-card set-card expert-only" id="card-valves" ${a.limescale_protection_enabled ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🔩 Ventile &amp; Wartung
              ${a.limescale_protection_enabled ? activeBadge("Kalkschutz aktiv") : ""}
            </span><span class="ihc-card-sub">Kalkschutz, klemmende Ventile, Neustart und Aufheiz-Überwachung.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">Verhindert das Festfressen von TRV-Ventilen durch Kalk. Bewegt die Ventile regelmäßig durch den vollen Hub.</div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Kalkschutz aktiviert</label>
                <select class="form-select" id="limescale-enabled">
                  <option value="false" ${!a.limescale_protection_enabled ? "selected" : ""}>Deaktiviert</option>
                  <option value="true"  ${a.limescale_protection_enabled  ? "selected" : ""}>Aktiviert</option>
                </select>
                <span class="form-hint">Öffnet alle TRV-Ventile vollständig für kurze Zeit in regelmäßigen Abständen.</span>
              </div>
              <div class="settings-item">
                <label>Intervall (Tage)</label>
                <input type="number" class="form-input" id="limescale-interval" min="7" max="90" step="1"
                  value="${ihcEsc(a.limescale_interval_days ?? 14)}">
                <span class="form-hint">Alle N Tage wird die Übung durchgeführt (Standard: 14 Tage).</span>
              </div>
              <div class="settings-item">
                <label>Uhrzeit</label>
                <input type="time" class="form-input" id="limescale-time"
                  value="${ihcEsc(a.limescale_time ?? '10:00')}">
                <span class="form-hint">Zeitfenster (±15 min) für die Ventil-Übung. Wähle eine Zeit wenn niemand zuhause friert.</span>
              </div>
              <div class="settings-item">
                <label>Dauer (min)</label>
                <input type="number" class="form-input" id="limescale-duration" min="1" max="30" step="1"
                  value="${ihcEsc(a.limescale_duration_minutes ?? 5)}">
                <span class="form-hint">Wie lange die Ventile vollständig geöffnet bleiben (Standard: 5 min).</span>
              </div>
              <div class="settings-item">
                <label>Stuck-Valve Timeout (s)</label>
                <input type="number" class="form-input" id="stuck-valve-timeout" min="300" max="7200" step="300"
                  value="${ihcEsc(a.stuck_valve_timeout ?? 1800)}">
                <span class="form-hint">Sekunden bis ein klemmendes Ventil als Fehler gemeldet wird (Standard: 1800 = 30 min). Erkannte Fehler erscheinen als binary_sensor.</span>
              </div>
              <div class="settings-item">
                <label>Startup-Gnadenfrist (s)</label>
                <input type="number" class="form-input" id="startup-grace-seconds" min="0" max="300" step="10"
                  value="${ihcEsc(a.startup_grace_seconds ?? 60)}">
                <span class="form-hint">Sekunden nach HA-Start bevor Zigbee/Z-Wave-Sensoren als ungültig gelten (Standard: 60s). Verhindert Fehlalarme beim Neustart.</span>
              </div>
              <div class="settings-item expert-only" style="grid-column:1/-1">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="warmup-stall-notify-enabled" ${a.warmup_stall_notify_enabled !== false ? "checked" : ""}>
                  🩺 Benachrichtigen bei Warmup-Stillstand
                </label>
                <span class="form-hint">Meldet sich, wenn ein Zimmer weit länger als seine gelernte Aufheizzeit heizt, ohne tatsächlich wärmer zu werden (Luft im System, Kessel feuert nicht, Tür zu).</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-limescale-settings">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-boiler" ${a.boiler_switch_entity ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🔥 Kessel-/Pumpen-Relais
              ${a.boiler_switch_entity ? activeBadge("Aktiv") : ""}
            </span><span class="ihc-card-sub">Zusätzliches Ein/Aus-Signal für Kessel oder Pumpe, sobald ein Zimmer Wärme will.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">
              Zusätzlich zur TRV-Steuerung: schaltet einen externen Kessel-/Pumpen-Schalter ein/aus,
              je nachdem ob irgendein Zimmer gerade Wärme anfordert. Die TRVs regeln weiterhin jedes
              Zimmer einzeln – das hier ist nur ein zusätzliches Ausgangssignal für Nutzer mit TRVs
              UND einem Wärmeerzeuger, der ein Ein/Aus-Signal braucht. Ohne konfigurierten Schalter
              passiert nichts.
            </div>
            <div class="settings-grid">
              <div class="settings-item" style="grid-column:1/-1">
                <label>Kessel-/Pumpen-Schalter</label>
                <input type="text" class="form-input" id="boiler-switch-entity" value="${ihcEsc(a.boiler_switch_entity ?? "")}"
                  placeholder="switch.heizungspumpe" data-ep-domains="switch" autocomplete="off">
              </div>
              <div class="settings-item">
                <label>Mindest-Einschaltzeit (s)</label>
                <input type="number" class="form-input" id="boiler-min-on" min="0" max="1800" step="30" value="${ihcEsc(a.boiler_min_on_seconds ?? 300)}">
                <span class="form-hint">Schützt die Hardware vor Kurztakten.</span>
              </div>
              <div class="settings-item">
                <label>Mindest-Ausschaltzeit (s)</label>
                <input type="number" class="form-input" id="boiler-min-off" min="0" max="1800" step="30" value="${ihcEsc(a.boiler_min_off_seconds ?? 300)}">
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-boiler-settings">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-flowctl" ${a.flow_control_enabled ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🌡️ Vorlauftemperatur nach Bedarf (Beta)
              ${a.flow_control_enabled && (a.flow_control_entity || a.flow_control_target === "opentherm_gw") ? activeBadge("Aktiv") : ""}
            </span><span class="ihc-card-sub">Das Zimmer, das am meisten Wärme braucht, bestimmt den Vorlauf – so warm wie nötig, so kühl wie möglich.</span></div></summary>
          <div class="ihc-card-body">
            <div class="info-box">
              Für Kessel und Wärmepumpen, deren Vorlauf sich in Home Assistant einstellen lässt (OpenTherm Gateway,
              EMS-ESP, ebusd, Wärmepumpen-Integrationen). IHC rechnet für jedes heizende Zimmer aus, wie warm das
              Wasser sein muss – mit dem gelernten Zimmer-Modell, sonst nach der Heizkurve des Wärmeerzeugers – und
              korrigiert nach den Ventilstellungen: Ventil ganz offen und Zimmer zu kalt → wärmer, alle Ventile kaum
              offen → kühler. Schaltest du es aus, bekommt der Wärmeerzeuger seine eigene Kurve zurück.
              Beta: bitte Rückmeldung über die Issue-Vorlage „🧪 Beta-Rückmeldung“.
            </div>
            ${(() => {
              const fc = g.flow_control;
              if (!a.flow_control_enabled || !fc) return "";
              const unit = fc.mode === "offset" ? "K" : "°C";
              const otgw = fc.kind === "opentherm_gw";
              const num = v => Number.isInteger(Number(v)) ? String(Number(v)) : Number(v).toFixed(1);
              const sent = fc.sent == null || (otgw && !fc.sent) ? "–" : `${fc.mode === "offset" && fc.sent > 0 ? "+" : ""}${num(fc.sent)} ${unit}`;
              const names = Object.fromEntries(Object.values(this._getRoomData()).map(r => [r.room_id, r.name]));
              const basis = { model: "gelernt", curve: "nach Heizkurve", floor: "Fußbodenheizung" }[fc.basis] || "";
              const perRoom = Object.entries(fc.rooms || {}).sort((x, y) => y[1] - x[1])
                .map(([rid, v]) => `<span class="trv-chip" style="background:var(--secondary-background-color,#f0f0f0);font-size:12px"><span>${ihcEsc(names[rid] || rid)}</span> <span>${ihcEsc(Number(v).toFixed(0))} °C</span></span>`).join(" ");
              let line;
              if (fc.status === "active") {
                line = `<div style="font-size:13px"><span>Jetzt:</span> <strong>${ihcEsc(Number(fc.flow ?? fc.target).toFixed(0))} °C</strong> · <strong>${ihcEsc(fc.leader_name || "")}</strong> <span>bestimmt den Vorlauf</span>${basis ? ` <span class="form-hint">(<span>${ihcEsc(basis)}</span>)</span>` : ""}</div>`;
              } else if (fc.status === "idle" && otgw) {
                line = `<div style="font-size:13px"><span>${fc.ch === false ? "Kein Zimmer heizt – IHC hat den Heizbetrieb am Gateway ausgeschaltet." : "Kein Zimmer heizt – der Thermostat behält die Kontrolle."}</span></div>`;
              } else if (fc.status === "idle") {
                line = `<div style="font-size:13px"><span>Kein Zimmer heizt – Vorlauf auf der Untergrenze.</span></div>`;
              } else if (fc.status === "fallback") {
                line = `<div style="font-size:13px"><span>${otgw ? "Keine Außentemperatur – der Thermostat hat wieder die Kontrolle." : "Keine Außentemperatur – der Wärmeerzeuger nutzt seine eigene Kurve."}</span></div>`;
              } else if (fc.status === "unavailable") {
                line = `<div style="font-size:13px;color:var(--warning-color,#e67e22)"><span>${otgw ? "⚠️ OpenTherm Gateway nicht gefunden." : "⚠️ Ziel-Entität nicht erreichbar."}</span></div>`;
              } else {
                line = `<div style="font-size:13px"><span>Startet nach der Gnadenfrist.</span></div>`;
              }
              return `<div class="settings-item" style="grid-column:1/-1;margin-bottom:8px">
                <label>Status</label>
                ${line}
                <div class="form-hint"><span>Gesendet:</span> <span>${ihcEsc(sent)}</span> · <span>Heizkurve jetzt:</span> <span>${ihcEsc(Number(fc.curve).toFixed(0))} °C</span> · <span>Ventil-Korrektur:</span> <span>${ihcEsc((fc.trim > 0 ? "+" : "") + num(fc.trim || 0))} K</span></div>
                ${perRoom ? `<div class="trv-chips" style="margin-top:6px">${perRoom}</div>` : ""}
              </div>`;
            })()}
            <div class="settings-grid">
              <div class="settings-item" style="grid-column:1/-1">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="flow-control-enabled" ${a.flow_control_enabled ? "checked" : ""}>
                  Vorlauf nach Bedarf regeln
                </label>
              </div>
              <div class="settings-item" style="grid-column:1/-1">
                <label>Wohin schreibt IHC?</label>
                <select class="form-select" id="flow-control-target">
                  <option value="entity" ${a.flow_control_target !== "opentherm_gw" ? "selected" : ""}>Entität oder Skript</option>
                  <option value="opentherm_gw" ${a.flow_control_target === "opentherm_gw" ? "selected" : ""}>OpenTherm Gateway (direkt)</option>
                </select>
              </div>
              <div class="settings-item fc-otgw-only" style="grid-column:1/-1${a.flow_control_target === "opentherm_gw" ? "" : ";display:none"}">
                <label>Gateway-ID</label>
                <input type="text" class="form-input" id="flow-control-gateway" value="${ihcEsc(a.flow_control_gateway || "")}"
                  placeholder="${ihcEsc((a.flow_control_gateways || [])[0]?.id || "")}" autocomplete="off">
                <span class="form-hint">${(a.flow_control_gateways || []).length
                  ? `<span>Leer = automatisch. Gefunden:</span> ${(a.flow_control_gateways || []).map(gw => `<code>${ihcEsc(gw.id)}</code> (${ihcEsc(gw.name)})`).join(", ")}`
                  : `<span>Kein OpenTherm Gateway in Home Assistant gefunden.</span>`}</span>
                <span class="form-hint">IHC übernimmt dann die Rolle des Thermostats: Heizbetrieb an, solange ein Zimmer heizt, sonst aus. Ausschalten gibt die Kontrolle an den Thermostat zurück.</span>
              </div>
              <div class="settings-item fc-entity-only" style="grid-column:1/-1${a.flow_control_target === "opentherm_gw" ? ";display:none" : ""}">
                <label>Ziel-Entität</label>
                <input type="text" class="form-input" id="flow-control-entity" value="${ihcEsc(a.flow_control_entity || "")}"
                  placeholder="number.boiler_vorlauf_soll" data-ep-domains="number,input_number,script" autocomplete="off">
                <span class="form-hint">Ein Skript bekommt die Variablen flow_temperature (°C), value und mode.</span>
              </div>
              <div class="settings-item fc-entity-only"${a.flow_control_target === "opentherm_gw" ? ' style="display:none"' : ""}>
                <label>Art des Werts</label>
                <select class="form-select" id="flow-control-mode">
                  <option value="setpoint" ${a.flow_control_mode !== "offset" ? "selected" : ""}>Vorlauf-Sollwert (°C)</option>
                  <option value="offset" ${a.flow_control_mode === "offset" ? "selected" : ""}>Verschiebung der Heizkurve (K)</option>
                </select>
                <span class="form-hint">Bei „Verschiebung“ rechnet IHC mit dem Auslegungs-Vorlauf aus „Meine Heizung“ – der sollte zur Heizkurve des Wärmeerzeugers passen.</span>
              </div>
              <div class="settings-item">
                <label>Untergrenze (°C)</label>
                <input type="number" class="form-input" id="flow-control-min" min="15" max="60" step="1" value="${ihcEsc(a.flow_control_min ?? 25)}">
              </div>
              <div class="settings-item">
                <label>Obergrenze (°C)</label>
                <input type="number" class="form-input" id="flow-control-max" min="0" max="90" step="1" value="${ihcEsc(a.flow_control_max ?? 0)}">
                <span class="form-hint">0 = Auslegungs-Vorlauf der Heizung.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-flow-control">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-minflow" ${a.min_flow_room ? "open" : ""}>
          <summary><div class="set-sum"><span class="ihc-card-title">🔧 Durchfluss-Zimmer (Wärmepumpe)</span><span class="ihc-card-sub">Ein Zimmer bleibt leicht offen, damit immer etwas Wasser fließt.</span></div></summary>
          <div class="ihc-card-body">
            <div class="form-hint" style="margin-bottom:8px">Wärmepumpen (Abtauen) und viele Kessel brauchen immer etwas Wasserdurchfluss. Heizt gerade kein Zimmer, hält IHC das Ventil in diesem Zimmer leicht offen – am besten ein Raum, in dem etwas mehr Wärme nicht stört (Flur, Bad). Hat die Anlage einen Pufferspeicher oder ein Überströmventil, ist das nicht nötig.</div>
            <div class="settings-grid">
              <div class="settings-item">
                <label>Zimmer</label>
                <select class="form-select" id="min-flow-room">
                  <option value="">– aus –</option>
                  ${Object.values(this._getRoomData()).map(r => `<option value="${ihcEsc(r.room_id)}" ${a.min_flow_room === r.room_id ? "selected" : ""}>${ihcEsc(r.name)}</option>`).join("")}
                </select>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-min-flow">💾 Speichern</button></div>
          </div>
        </details>

        <details class="ihc-card set-card expert-only" id="card-stats">
          <summary><div class="set-sum"><span class="ihc-card-title">📊 Anzeige &amp; Statistik</span><span class="ihc-card-sub">Was das Dashboard zeigt und wie Heizgradtage gerechnet werden.</span></div></summary>
          <div class="ihc-card-body">
            <div class="settings-grid">
              <div class="settings-item">
                <label>Laufzeit im Dashboard anzeigen</label>
                <select class="form-select" id="show-runtime-stats" data-instant>
                  <option value="true"  ${this._lsGet("ihc_show_runtime") !== "false" ? "selected" : ""}>Aktiviert</option>
                  <option value="false" ${this._lsGet("ihc_show_runtime") === "false"  ? "selected" : ""}>Deaktiviert</option>
                </select>
                <span class="form-hint">Zeigt in jeder Zimmer-Karte, wie lange die Heizung heute schon gelaufen ist (in Minuten).</span>
              </div>
              <div class="settings-item">
                <label>Kosten/kWh im Dashboard anzeigen</label>
                <select class="form-select" id="show-cost-stats" data-instant>
                  <option value="true"  ${this._lsGet("ihc_show_costs") !== "false" ? "selected" : ""}>Aktiviert</option>
                  <option value="false" ${this._lsGet("ihc_show_costs") === "false"  ? "selected" : ""}>Deaktiviert</option>
                </select>
                <span class="form-hint">Zeigt geschätzte Kilowattstunden und (wenn Preis konfiguriert) die Kosten des Tages.</span>
              </div>
              <div class="settings-item expert-only">
                <label>🔥 Heizgradtage – Basis- / Schwellentemperatur (°C)</label>
                <div style="display:flex;gap:8px">
                  <input type="number" class="form-input" id="dd-base-temp" min="15" max="22" step="0.5" value="${ihcEsc(a.degree_day_base_temp ?? 20)}" title="Basistemperatur" style="flex:1">
                  <input type="number" class="form-input" id="dd-threshold-temp" min="10" max="20" step="0.5" value="${ihcEsc(a.degree_day_threshold_temp ?? 15)}" title="Schwelle" style="flex:1">
                </div>
                <span class="form-hint">Speist sensor.ihc_heizgradtage (kumulativ – HA liefert daraus Monats-/Jahressummen). Gradtag = Basis − Tagesmittel Außentemp., nur an Tagen mit Tagesmittel unter der Schwelle.</span>
              </div>
            </div>
            <div class="btn-row"><button class="btn btn-primary card-save" id="save-stats">💾 Speichern</button></div>
          </div>
        </details>

        <div id="groups-slot"></div>
      </section>

      <!-- ══ Sicherung ════════════════════════════════════════════════ -->
      <section class="set-section" id="sec-backup">
        <div class="set-section-head"><h2>💾 Sicherung</h2><p>Konfiguration sichern und wiederherstellen, Statistik zurücksetzen.</p></div>

        <details class="ihc-card set-card" id="card-backup">
          <summary><div class="set-sum"><span class="ihc-card-title">💾 Backup &amp; Wiederherstellen</span><span class="ihc-card-sub">Alle Einstellungen, Zimmer, Zeitpläne und Gruppen als Datei.</span></div></summary>
          <div class="ihc-card-body">
            <div style="display:flex;flex-direction:column;gap:16px">
              <div>
                <div style="font-weight:600;margin-bottom:4px">📤 Sichern</div>
                <span class="form-hint">Lädt die komplette Konfiguration als JSON-Datei herunter.</span>
                <div class="btn-row" style="margin-top:8px">
                  <button class="btn btn-secondary" id="export-config-btn">📤 Konfiguration herunterladen</button>
                </div>
              </div>
              <hr class="divider" style="margin:0">
              <div>
                <div style="font-weight:600;margin-bottom:4px">📥 Wiederherstellen</div>
                <span class="form-hint">Spielt eine Sicherung in einem Schritt ein und ersetzt die aktuelle Konfiguration. Ist die Datei unbrauchbar, bleibt alles, wie es ist.</span>
                <div style="margin-top:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                  <input type="file" id="import-config-file" accept=".json,application/json" style="font-size:12px;color:var(--primary-text-color)">
                  <button class="btn btn-secondary" id="import-config-btn">📥 Wiederherstellen</button>
                </div>
                <div id="import-status" style="margin-top:6px;font-size:12px;color:var(--secondary-text-color)"></div>
              </div>
              ${a.upgrade_notice_version ? `
              <hr class="divider" style="margin:0">
              <div>
                <div style="font-weight:600;margin-bottom:4px">🎉 Update auf ${this._esc(a.upgrade_notice_version)}</div>
                <span class="form-hint">Zeigt noch einmal, worauf jedes Zimmer vor dem Update geheizt hat und worauf jetzt.</span>
                <div class="btn-row" style="margin-top:8px">
                  <button class="btn btn-secondary" id="upgrade-assistant-btn">🎉 Was sich geändert hat</button>
                </div>
              </div>` : ""}
              <hr class="divider" style="margin:0">
              <div>
                <div style="font-weight:600;margin-bottom:4px">🔄 Zurücksetzen</div>
                <div class="btn-row" style="margin-top:8px">
                  <button class="btn btn-secondary" id="reset-stats-btn">📊 Statistik von heute zurücksetzen</button>
                </div>
                <span class="form-hint">Laufzeiten und Energiedaten von heute. Einstellungen bleiben erhalten.</span>
              </div>
            </div>
          </div>
        </details>
      </section>

      <div class="set-unsaved" id="set-unsaved" hidden>
        <span class="set-unsaved-label">✏️ Nicht gespeichert:</span>
        <span class="set-unsaved-list"></span>
        <button class="btn btn-primary" id="save-all">💾 Alle speichern</button>
      </div>
    `;

    // ── Save handlers ────────────────────────────────────────────────────────
    // v3.0.0: the success toast only appears once the service really succeeded
    // (_callService returns false and shows the error otherwise); invalid numbers are
    // marked red instead of silently saving a default. Every key is written out
    // literally - tests/test_frontend_sync.py checks them against the backend.
    const q = sel => content.querySelector(sel);
    const on = (sel, fn) => q(sel)?.addEventListener("click", e => fn(e.currentTarget));
    const txt = sel => q(sel)?.value.trim() || "";
    const chk = sel => q(sel)?.checked === true;
    const isTrue = sel => q(sel)?.value === "true";
    const form = () => {
      const bad = [];
      // number from an input; `empty` = value for an empty field. A value outside the
      // input's own min/max is marked red and nothing is saved - never silently changed.
      const n = (sel, { int = false, empty } = {}) => {
        const el = q(sel);
        if (!el) return undefined;
        if (el.value.trim() === "" && empty !== undefined) { el.classList.remove("invalid"); return empty; }
        const v = int ? parseInt(el.value, 10) : parseFloat(el.value);
        const min = parseFloat(el.min), max = parseFloat(el.max);
        const wrong = Number.isNaN(v) || (!Number.isNaN(min) && v < min) || (!Number.isNaN(max) && v > max);
        el.classList.toggle("invalid", wrong);
        if (wrong) { bad.push(el); return undefined; }
        return v;
      };
      const ok = () => {
        if (!bad.length) return true;
        const el = bad[0];
        el.closest("details")?.setAttribute("open", "");
        el.focus();
        const min = parseFloat(el.min), max = parseFloat(el.max);
        this._toast(!Number.isNaN(min) && !Number.isNaN(max)
          ? `⚠️ Bitte die rot markierten Felder prüfen (erlaubt: ${min} bis ${max})`
          : "⚠️ Bitte die rot markierten Felder prüfen");
        return false;
      };
      return { n, ok };
    };

    on("#save-heating", async btn => {
      const f = form();
      const efficiency = f.n("#heating-efficiency", { empty: 0 });
      const flowTemp = f.n("#design-flow-temp", { empty: 0 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        heating_system: q("#heating-system")?.value || "gas",
        heating_efficiency: efficiency,
        design_flow_temp: flowTemp,
        flow_temp_sensor: txt("#flow-temp-sensor"),
        energy_meter_entity: txt("#energy-meter-entity"),
      });
      this._settingsSaved(btn, ok, "✓ Heizung gespeichert");
    });

    on("#save-hardware-settings", async btn => {
      const f = form();
      const smoothing = f.n("#outdoor-smoothing", { int: true, empty: 0 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        outdoor_temp_sensor: txt("#outdoor-sensor"),
        outdoor_temp_smoothing_minutes: smoothing,
        weather_entity: txt("#weather-entity"),
        outdoor_running_mean_enabled: chk("#outdoor-running-mean"),
        sun_entity: txt("#sun-entity") || "sun.sun",
      });
      this._settingsSaved(btn, ok, "✓ Außentemperatur & Wetter gespeichert");
    });

    on("#save-temp-settings", async btn => {
      const f = form();
      const awayT = f.n("#away-temp"), vacT = f.n("#vacation-temp"), frostT = f.n("#frost-temp");
      const overrideTimeout = f.n("#manual-override-timeout", { int: true, empty: 0 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        away_temp: awayT,
        vacation_temp: vacT,
        frost_protection_temp: frostT,
        off_use_frost_protection: isTrue("#off-use-frost"),
        manual_override_timeout_minutes: overrideTimeout,
      });
      this._settingsSaved(btn, ok, "✓ Temperaturen gespeichert");
    });

    on("#save-season", async btn => {
      const f = form();
      const sumT = f.n("#summer-threshold");
      const sumBand = f.n("#summer-hysteresis-band"), sumDays = f.n("#summer-hysteresis-days", { int: true });
      const hpLow = f.n("#hp-auto-low"), hpHigh = f.n("#hp-auto-high"), hpDays = f.n("#hp-auto-days", { int: true });
      if (!f.ok()) return;
      if (hpLow >= hpHigh) {
        q("#hp-auto-low")?.classList.add("invalid");
        this._toast("⚠️ Die Grenze „aktiv“ muss unter der Grenze „inaktiv“ liegen");
        return;
      }
      const ok = await this._callService("update_global_settings", {
        summer_mode_enabled: isTrue("#summer-enabled"),
        summer_threshold: sumT,
        summer_mode_entity: txt("#s-summer-mode-entity"),
        summer_mode_hysteresis_enabled: isTrue("#summer-hysteresis-enabled"),
        summer_mode_hysteresis_band: sumBand,
        summer_mode_hysteresis_days: sumDays,
        heating_period_entity: txt("#s-heating-period-entity"),
        heating_period_auto_enabled: isTrue("#hp-auto-enabled"),
        heating_period_auto_low_temp: hpLow,
        heating_period_auto_high_temp: hpHigh,
        heating_period_auto_days: hpDays,
        heating_period_notify_enabled: chk("#hp-notify-enabled"),
      });
      this._settingsSaved(btn, ok, "✓ Sommerpause & Heizperiode gespeichert");
    });

    on("#save-forecast-settings", async btn => {
      const f = form();
      const cnTemp = f.n("#s-forecast-coldnight-temp"), advH = f.n("#s-forecast-advance-hours", { int: true });
      const lookahead = f.n("#s-forecast-lookahead-days", { int: true });
      const coldThreshold = f.n("#weather-cold-threshold", { empty: 0 }), coldBoost = f.n("#weather-cold-boost", { empty: 0 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        forecast_coldnight_enabled: isTrue("#s-forecast-coldnight-enabled"),
        forecast_coldnight_temp: cnTemp,
        forecast_advance_hours: advH,
        forecast_lookahead_days: lookahead,
        weather_cold_threshold: coldThreshold,
        weather_cold_boost: coldBoost,
      });
      this._settingsSaved(btn, ok, "✓ Kälteprognose gespeichert");
    });

    // Presence tracker overflow toggle
    const trackerToggle = q("#tracker-toggle");
    if (trackerToggle) {
      trackerToggle.addEventListener("click", () => {
        const overflow = q("#tracker-overflow");
        const open = overflow.style.display === "flex";
        overflow.style.display = open ? "none" : "flex";
        trackerToggle.textContent = open
          ? `▸ ${overflow.children.length} weitere Geräte anzeigen`
          : `▾ Weniger anzeigen`;
      });
    }
    q("#s-presence-away-delay")?.addEventListener("input", e => {
      const el = q("#s-presence-away-delay-val");
      if (el) el.textContent = e.target.value + " min";
    });
    q("#s-presence-arrive-delay")?.addEventListener("input", e => {
      const el = q("#s-presence-arrive-delay-val");
      if (el) el.textContent = e.target.value + " min";
    });

    on("#save-presence-settings", async btn => {
      const f = form();
      const awayDelay = f.n("#s-presence-away-delay", { int: true, empty: 0 });
      const arriveDelay = f.n("#s-presence-arrive-delay", { int: true, empty: 0 });
      const etaThreshold = f.n("#eta-preheat-threshold", { int: true });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        presence_entities: [...content.querySelectorAll(".presence-cb:checked")].map(cb => cb.value),
        presence_away_delay_minutes: awayDelay,
        presence_arrive_delay_minutes: arriveDelay,
        presence_auto_persons: chk("#presence-auto-persons"),
        eta_preheat_enabled: isTrue("#eta-preheat-enabled"),
        eta_preheat_threshold_minutes: etaThreshold,
      });
      this._settingsSaved(btn, ok, "✓ Anwesenheit gespeichert");
    });

    on("#save-night-settings", async btn => {
      const f = form();
      const offset = f.n("#night-setback-offset"), preheat = f.n("#preheat-minutes", { int: true, empty: 0 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        night_setback_enabled: isTrue("#night-setback-enabled"),
        night_setback_offset: offset,
        preheat_minutes: preheat,
        adaptive_preheat_enabled: isTrue("#adaptive-preheat-enabled"),
        optimum_start_enabled: isTrue("#optimum-start-enabled"),
      });
      this._settingsSaved(btn, ok, "✓ Nacht & Vorheizen gespeichert");
    });

    on("#save-vacation-range", async btn => {
      const start = q("#vacation-start")?.value || "", end = q("#vacation-end")?.value || "";
      if (!!start !== !!end) { this._toast("⚠️ Bitte Von- und Bis-Datum angeben (oder beide leer lassen)"); return; }
      if (start && start > end) { this._toast("⚠️ Das Von-Datum muss vor dem Bis-Datum liegen"); return; }
      const f = form();
      const preheatDays = f.n("#vacation-return-preheat", { int: true, empty: 0 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        ...(start ? { vacation_start: start, vacation_end: end } : {}),
        vacation_return_preheat_days: preheatDays,
        vacation_calendar: txt("#vacation-calendar"),
        vacation_calendar_keyword: txt("#vacation-calendar-keyword") || "urlaub",
        holiday_calendar: txt("#holiday-calendar"),
        holiday_schedule_mode: q("#holiday-schedule-mode")?.value || "weekend",
      });
      this._settingsSaved(btn, ok, "✓ Urlaub & Feiertage gespeichert");
    });
    on("#clear-vacation-range", async () => {
      const ok = await this._callService("update_global_settings", { vacation_start: "", vacation_end: "" });
      if (!ok) return;
      ["#vacation-start", "#vacation-end"].forEach(sel => { const el = q(sel); if (el) el.value = ""; });
      this._toast("✓ Urlaubszeitraum gelöscht");
    });

    // Gäste-Modus
    on("#activate-guest-mode", async () => {
      const dur = parseInt(q("#guest-duration")?.value, 10);
      const hours = Number.isNaN(dur) ? 24 : dur;
      if (await this._callService("activate_guest_mode", { duration_hours: hours })) {
        this._toast(hours ? `🎉 Gäste-Modus aktiviert (${hours} h)` : "🎉 Gäste-Modus aktiviert");
        this._rerenderSettingsIfClean();
      }
    });
    on("#deactivate-guest-mode", async () => {
      if (await this._callService("deactivate_guest_mode", {})) {
        this._toast("✓ Gäste-Modus beendet");
        this._rerenderSettingsIfClean();
      }
    });
    on("#save-guest-duration", async btn => {
      const f = form();
      const dur = f.n("#guest-duration", { int: true });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", { guest_duration_hours: dur });
      this._settingsSaved(btn, ok, "✓ Standarddauer gespeichert");
    });

    on("#save-window", async btn => {
      const f = form();
      const drop = f.n("#window-auto-detect-drop", { empty: 0.8 });
      const minutes = f.n("#window-auto-detect-minutes", { int: true, empty: 6 });
      const hold = f.n("#window-auto-detect-hold", { int: true, empty: 20 });
      const reminder = f.n("#window-reminder-minutes", { int: true, empty: 0 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        window_auto_detect_enabled: chk("#window-auto-detect-enabled"),
        window_auto_detect_drop: drop,
        window_auto_detect_minutes: minutes,
        window_auto_detect_hold_minutes: hold,
        window_reminder_minutes: reminder,
      });
      this._settingsSaved(btn, ok, "✓ Fenster gespeichert");
    });

    // v3.0.0 – Aufs Handy
    const pushChecked = () => [...content.querySelectorAll("#push-targets input[data-target]:checked")].map(i => i.dataset.target);
    on("#save-push", async btn => {
      const qs = q("#push-quiet-start"), qe = q("#push-quiet-end");
      const start = qs?.value || "", end = qe?.value || "";
      const half = (start === "") !== (end === "");
      qs?.classList.toggle("invalid", half && start === "");
      qe?.classList.toggle("invalid", half && end === "");
      if (half) { this._toast("Ruhezeit: beide Uhrzeiten angeben oder beide leer lassen"); return; }
      const ok = await this._callService("update_global_settings", {
        push_targets: pushChecked(),
        push_kinds: [...content.querySelectorAll("#push-kinds input[data-kind]:checked")].map(i => i.dataset.kind),
        push_quiet_start: start,
        push_quiet_end: end,
        push_only_home: chk("#push-only-home"),
      });
      this._settingsSaved(btn, ok, "✓ Handy-Hinweise gespeichert");
    });
    on("#push-test", async () => {
      const targets = pushChecked();
      if (!targets.length) { this._toast("Erst ein Handy auswählen"); return; }
      try {
        await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "push_test",
                                  service_data: { targets }, return_response: true });
        this._toast("✓ Test gesendet – schau aufs Handy");
      } catch (e) {
        this._toast("❌ Test fehlgeschlagen: " + (e.message || e));
      }
    });

    // v2.6 – Komfort
    on("#save-comfort", async btn => {
      const f = form();
      const wakePre = f.n("#wakeup-preheat", { int: true, empty: 0 }), wakeComfort = f.n("#wakeup-comfort", { int: true, empty: 0 });
      const feelDur = f.n("#feel-duration", { int: true }), feltMax = f.n("#felt-temp-max");
      if (!f.ok()) return;
      const prefList = [...content.querySelectorAll(".person-pref")]
        .map(i => ({ person: i.dataset.person, offset: Math.min(3, Math.max(-3, parseFloat(i.value) || 0)) }))
        .filter(p => p.offset !== 0);
      const ok = await this._callService("update_global_settings", {
        wakeup_preheat_minutes: wakePre,
        wakeup_comfort_minutes: wakeComfort,
        feel_duration_minutes: feelDur,
        feel_learning_enabled: chk("#feel-learning"),
        person_preferences: prefList,
        felt_temp_adjustment_enabled: isTrue("#felt-temp-enabled"),
        felt_temp_adjustment_max: feltMax,
      });
      this._settingsSaved(btn, ok, "✓ Aufwachen & Wärmeempfinden gespeichert");
    });
    on("#reset-comfort-learning", async () => {
      if (await this._callService("reset_comfort_learning", {})) this._toast("✓ Gelerntes Wärmeempfinden zurückgesetzt");
    });

    on("#save-ventilation-settings", async btn => {
      const ok = await this._callService("update_global_settings", {
        outdoor_humidity_sensor: txt("#outdoor-humidity-sensor"),
        ventilation_advice_enabled: isTrue("#ventilation-advice-enabled"),
        mold_boost_exceeds_preset_max: isTrue("#mold-boost-exceeds-max"),
      });
      this._settingsSaved(btn, ok, "✓ Lüften & Schimmel gespeichert");
    });

    // v2.6 – Heizkosten sparen
    const savingRange = q("#saving-offset");
    savingRange?.addEventListener("input", () => {
      const v = parseFloat(savingRange.value) || 0;
      q("#saving-offset-val").textContent = `${v.toFixed(1)} °C`;
      q("#saving-offset-est").textContent =
        v > 0 ? `≈ ${Math.round(v * 6)} % weniger Heizenergie.` : "Faustregel: jedes Grad weniger spart rund 6 % Heizenergie.";
    });
    on("#save-saving", async btn => {
      const f = form();
      const savingOffset = f.n("#saving-offset", { empty: 0 }), gainOffset = f.n("#solar-gain-offset", { empty: 1 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        saving_offset: savingOffset,
        afterheat_enabled: chk("#afterheat-enabled"),
        monthly_report_enabled: chk("#monthly-report"),
        weekly_report_enabled: chk("#weekly-report"),
        solar_gain_forecast_enabled: chk("#solar-gain-forecast"),
        solar_gain_offset: gainOffset,
        solar_gain_include_partly: chk("#solar-gain-partly"),
        setback_limit_enabled: chk("#setback-limit"),
      });
      this._settingsSaved(btn, ok, "✓ Spar-Einstellungen gespeichert");
    });

    on("#save-energy-settings", async btn => {
      const f = form();
      // empty = no fixed price (before 3.0.0 a price once entered could never be removed)
      const staticPrice = f.n("#static-energy-price", { empty: null });
      const solarSurplus = f.n("#solar-surplus-threshold"), solarBoost = f.n("#solar-boost-temp");
      const priceThresh = f.n("#energy-price-threshold"), priceEco = f.n("#energy-price-eco-offset");
      const socLow = f.n("#battery-soc-low"), socFull = f.n("#battery-soc-full");
      const preheatMax = f.n("#price-preheat-max");
      if (!f.ok()) return;
      // same rules as price_planner.parse_windows (backend skips what it cannot read)
      const winRe = /^(?:([a-zA-Z]{2,3})(?:\s*[-–]\s*([a-zA-Z]{2,3}))?\s+)?(\d{1,2})(?::(\d{2}))?\s*[-–]\s*(\d{1,2})(?::(\d{2}))?$/;
      const dayNames = ["mo", "mon", "di", "tue", "mi", "wed", "do", "thu", "fr", "fri", "sa", "sat", "so", "sun"];
      const badWindow = part => {
        const hit = part.match(winRe);
        if (!hit) return true;
        if ((hit[1] && !dayNames.includes(hit[1].toLowerCase())) || (hit[2] && !dayNames.includes(hit[2].toLowerCase()))) return true;
        const h1 = +hit[3], m1 = +(hit[4] || 0), h2 = +hit[5], m2 = +(hit[6] || 0);
        return h1 > 23 || m1 > 59 || m2 > 59 || h2 > 24 || (h2 === 24 && m2 > 0) || h1 * 60 + m1 === h2 * 60 + m2;
      };
      for (const sel of ["#tariff-high-windows", "#tariff-low-windows"]) {
        const bad = txt(sel).split(/[,;\n]+/).map(x => x.trim()).filter(Boolean).filter(badWindow);
        if (bad.length) {
          q(sel)?.classList.add("invalid");
          this._toast(`⚠️ ${this._tr("Zeitfenster nicht verstanden")}: ${bad.join(", ")}`);
          return;
        }
        q(sel)?.classList.remove("invalid");
      }
      const ok = await this._callService("update_global_settings", {
        tariff_high_windows: txt("#tariff-high-windows"),
        tariff_low_windows: txt("#tariff-low-windows"),
        static_energy_price: staticPrice,
        solar_entity: txt("#solar-entity"),
        solar_surplus_threshold: solarSurplus,
        solar_boost_temp: solarBoost,
        energy_price_entity: txt("#energy-price-entity"),
        energy_price_threshold: priceThresh,
        energy_price_eco_offset: priceEco,
        price_forecast_attribute: txt("#price-forecast-attribute") || "today_prices",
        price_preheat_enabled: chk("#price-preheat-enabled"),
        price_preheat_max_k: preheatMax,
        load_management_enabled: chk("#load-management-enabled"),
        battery_soc_entity: txt("#battery-soc-entity"),
        battery_soc_low_threshold: socLow,
        battery_soc_full_threshold: socFull,
      });
      this._settingsSaved(btn, ok, "✓ Strompreis & Solar gespeichert");
    });

    on("#save-covers", async btn => {
      const f = form();
      const minElev = f.n("#solar-min-elevation"), shadePos = f.n("#solar-shade-position", { int: true });
      const heatMinOutdoor = f.n("#solar-heat-min-outdoor");
      const windStorm = f.n("#solar-wind-speed-threshold"), windWarn = f.n("#solar-wind-warn-threshold", { empty: 0 });
      const resume = f.n("#solar-weather-resume", { int: true, empty: 0 }), rearm = f.n("#solar-override-rearm", { int: true });
      const privacyPos = f.n("#solar-privacy-position", { int: true });
      const luxOn = f.n("#solar-lux-on"), luxOff = f.n("#solar-lux-off");
      const glareElev = f.n("#solar-glare-max-elevation"), glarePos = f.n("#solar-glare-position", { int: true });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        solar_night_insulation_enabled: chk("#solar-night-insulation"),
        solar_morning_mode: q("#solar-morning-mode")?.value || "sun",
        solar_morning_latest_time: q("#solar-morning-latest")?.value || "09:30",
        solar_min_elevation: minElev,
        solar_shade_position: shadePos,
        solar_heat_min_outdoor: heatMinOutdoor,
        solar_weather_protection_enabled: chk("#solar-weather-protection-enabled"),
        solar_wind_speed_threshold: windStorm,
        solar_wind_warn_threshold: windWarn,
        solar_weather_resume_minutes: resume,
        solar_cover_override_rearm_minutes: rearm,
        solar_evening_privacy_mode: q("#solar-privacy-mode")?.value || "sunset",
        solar_evening_privacy_time: q("#solar-privacy-time")?.value || "21:00",
        solar_evening_privacy_position: privacyPos,
        lux_on_threshold: luxOn,
        lux_off_threshold: luxOff,
        solar_glare_max_elevation: glareElev,
        solar_glare_position: glarePos,
      });
      this._settingsSaved(btn, ok, "✓ Rollläden gespeichert");
    });

    on("#save-load-shed", async btn => {
      const f = form();
      const limit = f.n("#load-shed-limit", { int: true, empty: 0 }), offset = f.n("#load-shed-offset");
      const dimOffset = f.n("#grid-dimming-offset");
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        load_shed_power_entity: txt("#load-shed-entity"),
        load_shed_limit_w: limit,
        load_shed_offset: offset,
        grid_dimming_entity: txt("#grid-dimming-entity"),
        grid_dimming_offset: dimOffset,
      });
      this._settingsSaved(btn, ok, "✓ Lastabwurf gespeichert");
    });

    on("#save-peak-shaving-settings", async btn => {
      const f = form();
      const delay = f.n("#peak-shaving-delay", { int: true });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        peak_shaving_enabled: isTrue("#peak-shaving-enabled"),
        peak_shaving_delay_minutes: delay,
      });
      this._settingsSaved(btn, ok, "✓ Peak Shaving gespeichert");
    });

    on("#save-limescale-settings", async btn => {
      const f = form();
      const interval = f.n("#limescale-interval", { int: true }), duration = f.n("#limescale-duration", { int: true });
      const stuck = f.n("#stuck-valve-timeout", { int: true }), grace = f.n("#startup-grace-seconds", { int: true, empty: 60 });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        limescale_protection_enabled: isTrue("#limescale-enabled"),
        limescale_interval_days: interval,
        limescale_time: q("#limescale-time")?.value || "10:00",
        limescale_duration_minutes: duration,
        stuck_valve_timeout: stuck,
        startup_grace_seconds: grace,
        warmup_stall_notify_enabled: chk("#warmup-stall-notify-enabled"),
      });
      this._settingsSaved(btn, ok, "✓ Ventile & Wartung gespeichert");
    });

    on("#save-boiler-settings", async btn => {
      const f = form();
      const minOn = f.n("#boiler-min-on", { int: true }), minOff = f.n("#boiler-min-off", { int: true });
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        boiler_switch_entity: txt("#boiler-switch-entity"),
        boiler_min_on_seconds: minOn,
        boiler_min_off_seconds: minOff,
      });
      this._settingsSaved(btn, ok, "✓ Kessel-Relais gespeichert");
    });

    on("#save-flow-control", async btn => {
      const f = form();
      const lo = f.n("#flow-control-min"), hi = f.n("#flow-control-max");
      if (!f.ok()) return;
      if (hi > 0 && hi < lo) {
        q("#flow-control-max")?.classList.add("invalid");
        this._toast("⚠️ Die Obergrenze muss über der Untergrenze liegen");
        return;
      }
      const ok = await this._callService("update_global_settings", {
        flow_control_enabled: chk("#flow-control-enabled"),
        flow_control_target: q("#flow-control-target")?.value || "entity",
        flow_control_gateway: txt("#flow-control-gateway"),
        flow_control_entity: txt("#flow-control-entity"),
        flow_control_mode: q("#flow-control-mode")?.value || "setpoint",
        flow_control_min: lo,
        flow_control_max: hi,
      });
      this._settingsSaved(btn, ok, "✓ Vorlauf nach Bedarf gespeichert");
    });

    on("#save-min-flow", async btn => {
      const ok = await this._callService("update_global_settings", {
        min_flow_room: q("#min-flow-room")?.value || "",
      });
      this._settingsSaved(btn, ok, "✓ Durchfluss-Zimmer gespeichert");
    });

    on("#save-stats", async btn => {
      const f = form();
      const ddBase = f.n("#dd-base-temp"), ddThreshold = f.n("#dd-threshold-temp");
      if (!f.ok()) return;
      const ok = await this._callService("update_global_settings", {
        degree_day_base_temp: ddBase,
        degree_day_threshold_temp: ddThreshold,
      });
      this._settingsSaved(btn, ok, "✓ Heizgradtage gespeichert");
    });

    // Runtime / costs visibility toggles – stored in localStorage (frontend-only, instant)
    q("#flow-control-target")?.addEventListener("change", e => {
      const gw = e.currentTarget.value === "opentherm_gw";
      content.querySelectorAll(".fc-otgw-only").forEach(el => { el.style.display = gw ? "" : "none"; });
      content.querySelectorAll(".fc-entity-only").forEach(el => { el.style.display = gw ? "none" : ""; });
    });
    q("#show-runtime-stats")?.addEventListener("change", e => {
      this._lsSet("ihc_show_runtime", e.target.value);
      this._toast(e.target.value === "true" ? "✓ Laufzeit-Anzeige aktiviert" : "✓ Laufzeit-Anzeige deaktiviert");
    });
    q("#show-cost-stats")?.addEventListener("change", e => {
      this._lsSet("ihc_show_costs", e.target.value);
      this._toast(e.target.value === "true" ? "✓ Kostenanzeige aktiviert" : "✓ Kostenanzeige deaktiviert");
    });

    on("#reset-stats-btn", async () => {
      if (!confirm(this._tr("Laufzeit- und Energiestatistiken für heute zurücksetzen?"))) return;
      if (!(await this._callService("reset_stats", {}))) return;
      this._toast("📊 Statistiken zurückgesetzt");
      this._rerenderSettingsIfClean();
    });

    on("#upgrade-assistant-btn", () => this._showUpgradeAssistant());
    on("#open-setup-wizard", () => this._showSetupWizard());

    // ── Backup (v3.0.0: the backend builds and restores it - complete and atomic) ──
    on("#export-config-btn", async () => {
      try {
        const res = await this._hass.callWS({
          type: "call_service", domain: DOMAIN, service: "export_config",
          service_data: {}, return_response: true,
        });
        const backup = res?.response;
        if (!backup || typeof backup.config !== "object") throw new Error("keine Daten");
        const blob = new Blob([JSON.stringify(backup, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `ihc_backup_${new Date().toISOString().slice(0, 10)}.json`;
        link.click();
        URL.revokeObjectURL(url);
        this._toast("✓ Konfiguration heruntergeladen");
      } catch (e) {
        this._toast("❌ Export fehlgeschlagen: " + (e.message || e));
      }
    });

    on("#import-config-btn", async () => {
      const fileInput = q("#import-config-file");
      const statusEl = q("#import-status");
      if (!fileInput.files.length) { statusEl.textContent = "⚠ Bitte zuerst eine Sicherungsdatei auswählen."; return; }
      let backup;
      try {
        backup = JSON.parse(await fileInput.files[0].text());
      } catch {
        statusEl.textContent = "❌ Die Datei ist kein gültiges JSON."; return;
      }
      const rooms = backup?.config?.rooms ?? backup?.rooms;
      if (!backup || typeof backup !== "object" || (!backup.config && !backup.global_settings && !backup.rooms)) {
        statusEl.textContent = "❌ Das ist keine IHC-Sicherung."; return;
      }
      const count = Array.isArray(rooms) ? rooms.length : 0;
      if (!confirm(this._tr(`Sicherung vom ${backup.exported_at?.slice(0, 10) || "??"} mit ${count} Zimmer(n) einspielen? Die aktuelle Konfiguration wird komplett ersetzt.`))) return;
      statusEl.textContent = "⏳ Wird eingespielt …";
      if (await this._callService("import_config", { backup })) {
        statusEl.textContent = `✅ Wiederhergestellt (${count} Zimmer). IHC startet neu …`;
        this._toast("✓ Konfiguration wiederhergestellt");
        setTimeout(() => { if (this._activeTab === "settings") this._renderTabContent(); }, 2500);
      } else {
        statusEl.textContent = "❌ Wiederherstellen fehlgeschlagen – es wurde nichts geändert.";
      }
    });

    // ── v1.7 Heizgruppen ────────────────────────────────────────────────────
    this._renderGroupsSection(content);

    // Attach HA-style entity pickers to all entity inputs
    this._attachEntityPickers(content);
    this._initSettingsUx(content);
  }

  // ── v3.0.0: navigation, search and "unsaved changes" for the settings tab ──

  _initSettingsUx(content) {
    const bar = content.querySelector("#set-unsaved");
    const list = bar?.querySelector(".set-unsaved-list");
    const refresh = () => {
      if (!bar) return;
      const dirty = [...content.querySelectorAll(".set-card.dirty")];
      bar.hidden = dirty.length === 0;
      list.innerHTML = dirty
        .map(c => `<span class="set-unsaved-item">${this._esc((c.querySelector(".ihc-card-title")?.firstChild?.textContent || "").trim())}</span>`)
        .join("");
    };
    this._settingsRefreshDirty = refresh;
    const markDirty = e => {
      const t = e.target;
      if (!t || t.id === "set-search" || t.type === "file" || t.hasAttribute?.("data-instant")) return;
      const card = t.closest(".set-card");
      if (!card || !card.querySelector(".card-save") || card.classList.contains("dirty")) return;
      card.classList.add("dirty");
      refresh();
    };
    content.addEventListener("input", markDirty);
    content.addEventListener("change", markDirty);
    content.querySelector("#save-all")?.addEventListener("click", () => {
      content.querySelectorAll(".set-card.dirty .card-save").forEach(b => b.click());
    });

    // quick navigation – hide chips whose section has nothing visible (simple mode)
    const chips = [...content.querySelectorAll(".set-chip")];
    chips.forEach(chip => chip.addEventListener("click", () => {
      content.querySelector(`#${chip.dataset.sec}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
    }));
    requestAnimationFrame(() => chips.forEach(chip => {
      const sec = content.querySelector(`#${chip.dataset.sec}`);
      chip.hidden = !sec || sec.offsetParent === null;
    }));

    // search: cards whose title matches stay whole, otherwise only matching items
    const search = content.querySelector("#set-search");
    const norm = s => (s || "").toLocaleLowerCase();
    search?.addEventListener("input", () => {
      const term = norm(search.value.trim());
      const simple = this.classList.contains("ui-simple");
      const shown = el => !(simple && el.closest(".expert-only:not(.in-use)"));
      let hits = 0, hiddenHits = 0;
      content.classList.toggle("set-searching", !!term);
      content.querySelectorAll(".set-section").forEach(sec => {
        let secHits = 0;
        sec.querySelectorAll(":scope > .set-card").forEach(card => {
          const items = [...card.querySelectorAll(".settings-item")];
          items.forEach(it => it.classList.remove("search-miss"));
          card.classList.remove("search-miss");
          if (!term) {
            if (card.dataset.searchOpened) { card.open = false; delete card.dataset.searchOpened; }
            return;
          }
          let match;
          if (norm(card.querySelector(":scope > summary")?.textContent).includes(term)) {
            match = shown(card);
            if (!match) hiddenHits++;
          } else {
            const found = items.filter(it => norm(it.textContent).includes(term));
            const visible = found.filter(shown);
            hiddenHits += found.length - visible.length;
            if (visible.length) items.forEach(it => it.classList.toggle("search-miss", !visible.includes(it)));
            match = visible.length > 0 || (!found.length && shown(card) && norm(card.textContent).includes(term));
          }
          card.classList.toggle("search-miss", !match);
          if (match) {
            hits++; secHits++;
            if (!card.open) { card.open = true; card.dataset.searchOpened = "1"; }
          }
        });
        sec.classList.toggle("search-miss", !!term && !secHits);
      });
      content.querySelector("#set-search-empty").hidden = !term || hits > 0;
      content.querySelector("#set-search-more").hidden = !term || !hiddenHits;
    });

    refresh();
  }

  _settingsSaved(btn, ok, msg) {
    if (!ok) return;
    this._toast(msg);
    btn?.closest(".set-card")?.classList.remove("dirty");
    this._settingsRefreshDirty?.();
  }

  _settingsHaveUnsaved() {
    return this._activeTab === "settings" && !!this.shadowRoot?.querySelector(".set-card.dirty");
  }

  // Leaving the tab (or switching simple/expert, which re-renders it) loses unsaved input.
  _confirmLeaveSettings() {
    return !this._settingsHaveUnsaved()
      || confirm(this._tr("Es gibt nicht gespeicherte Einstellungen. Trotzdem verlassen?"));
  }

  _rerenderSettingsIfClean() {
    setTimeout(() => {
      if (this._activeTab === "settings" && !this._settingsHaveUnsaved()) this._renderTabContent();
    }, 700);
  }

  // ── v1.7 Heizgruppen: Render-Methode ────────────────────────────────────────

  _renderGroupsSection(parentContent) {
    const groups = this._getGlobal().groups || [];
    const rooms  = this._getRoomData();
    const roomList = Object.values(rooms);

    const groupsCard = document.createElement("details");
    groupsCard.className = "ihc-card set-card expert-only";
    groupsCard.id = "card-groups";
    groupsCard.open = groups.length > 0;
    groupsCard.innerHTML = `
      <summary><div class="set-sum"><span class="ihc-card-title">👥 Heizgruppen</span><span class="ihc-card-sub">Mehrere Zimmer mit einem Klick umschalten – z. B. eine Etage.</span></div></summary>
      <div class="ihc-card-body" id="groups-body">
        <p class="set-lead">Ein Klick auf einen Modus setzt ihn einmalig in allen Zimmern der Gruppe. Danach kann jedes Zimmer wieder einzeln verstellt werden.</p>
        <div id="groups-list"></div>
        <div class="btn-row">
          <button class="btn btn-secondary" id="add-group-btn">+ Gruppe hinzufügen</button>
        </div>
      </div>`;
    const slot = parentContent.querySelector("#groups-slot");
    if (slot) slot.replaceWith(groupsCard); else parentContent.appendChild(groupsCard);

    const groupsList = groupsCard.querySelector("#groups-list");

    const renderGroups = () => {
      const currentGroups = this._getGlobal().groups || [];
      groupsList.innerHTML = currentGroups.length === 0
        ? `<div style="color:var(--secondary-text-color);font-size:12px;padding:8px 0">Noch keine Gruppen.</div>`
        : currentGroups.map(grp => {
          const memberNames = (grp.group_rooms || [])
            .map(id => rooms[Object.keys(rooms).find(eid => rooms[eid].room_id === id)]?.name || id)
            .filter(Boolean).join(", ");
          return `
          <div class="card" style="margin-bottom:10px;padding:12px">
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              <span style="font-weight:600;font-size:14px;flex:1">${ihcEsc(grp.group_name || "Gruppe")}</span>
              <span style="font-size:11px;color:var(--secondary-text-color)">${ihcEsc((grp.group_rooms||[]).length)} Zimmer</span>
              <button class="btn btn-secondary" style="font-size:11px;padding:3px 10px"
                data-action="edit-group" data-group-id="${ihcEsc(grp.group_id)}">✏️ Bearbeiten</button>
              <button class="btn btn-danger" style="font-size:11px;padding:3px 10px"
                data-action="delete-group" data-group-id="${ihcEsc(grp.group_id)}">✕</button>
            </div>
            ${memberNames ? `<div style="font-size:11px;color:var(--secondary-text-color);margin-top:4px">🚪 ${ihcEsc(memberNames)}</div>` : ""}
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">
              ${["auto","comfort","eco","sleep","away","off"].map(m =>
                `<button class="btn btn-secondary" style="font-size:11px;padding:3px 8px"
                  data-action="group-mode" data-group-id="${ihcEsc(grp.group_id)}" data-mode="${m}">${ihcEsc(MODE_ICONS[m]||"")} ${ihcEsc(MODE_LABELS[m]||m)}</button>`
              ).join("")}
            </div>
          </div>`;
        }).join("");

      // Event delegation
      groupsList.querySelectorAll("[data-action='group-mode']").forEach(btn => {
        btn.addEventListener("click", () => {
          this._callService("set_group_mode", {
            group_id: btn.dataset.groupId,
            mode: btn.dataset.mode,
          });
          this._toast(`✓ Gruppe: ${btn.dataset.mode}`);
        });
      });
      groupsList.querySelectorAll("[data-action='delete-group']").forEach(btn => {
        btn.addEventListener("click", () => {
          this._showConfirmModal(
            "Gruppe löschen?",
            "Die Zimmer bleiben erhalten, nur die Gruppe wird entfernt.",
            async () => {
              await this._callService("remove_group", { group_id: btn.dataset.groupId });
              this._toast("✓ Gruppe gelöscht");
              setTimeout(() => this._renderTabContent(), 600);
            }
          );
        });
      });
      groupsList.querySelectorAll("[data-action='edit-group']").forEach(btn => {
        btn.addEventListener("click", () => {
          const grp = (this._getGlobal().groups || []).find(g => g.group_id === btn.dataset.groupId);
          if (!grp) return;
          this._showGroupEditModal(grp, roomList, () => setTimeout(() => this._renderTabContent(), 600));
        });
      });
    };

    renderGroups();

    groupsCard.querySelector("#add-group-btn").addEventListener("click", () => {
      this._showGroupEditModal(null, roomList, () => setTimeout(() => this._renderTabContent(), 600));
    });
  }

  _showGroupEditModal(group, roomList, onSave) {
    const isNew = !group;
    const existingRooms = group?.group_rooms || [];
    const roomCheckboxes = roomList.map(r => `
      <label style="display:flex;align-items:center;gap:8px;padding:4px 0;cursor:pointer">
        <input type="checkbox" data-room-id="${ihcEsc(r.room_id)}" ${existingRooms.includes(r.room_id) ? "checked" : ""}>
        <span>${this._esc(r.name)}</span>
        <span style="font-size:10px;color:var(--secondary-text-color)">${r.current_temp != null ? ihcEsc(r.current_temp) + " °C" : ""}</span>
      </label>`).join("");

    this._showModal(`
      <div class="modal-title">${isNew ? "➕ Neue Gruppe" : "✏️ Gruppe bearbeiten"}</div>
      <div class="form-group">
        <label class="form-label">Gruppenname</label>
        <input type="text" class="form-input full" id="g-name"
          value="${ihcEsc(group?.group_name || '')}" placeholder="z.B. Erdgeschoss, Schlafzimmer" autocomplete="off">
      </div>
      <div class="form-group">
        <label class="form-label">Zimmer auswählen</label>
        <div style="max-height:280px;overflow-y:auto;border:1px solid var(--divider-color);border-radius:6px;padding:8px">
          ${roomCheckboxes || '<div style="color:var(--secondary-text-color);font-size:12px">Keine Zimmer konfiguriert.</div>'}
        </div>
      </div>
      <div class="btn-row">
        <button class="btn btn-primary" id="modal-confirm">${isNew ? "Gruppe erstellen" : "Speichern"}</button>
        <button class="btn btn-secondary modal-close-btn">Abbrechen</button>
      </div>
    `, async () => {
      const modal = this.shadowRoot.querySelector("#modal-root .modal");
      const name = modal.querySelector("#g-name").value.trim();
      if (!name) { this._toast("❌ Bitte Gruppenname eingeben"); return; }
      const room_ids = [...modal.querySelectorAll("[data-room-id]:checked")].map(cb => cb.dataset.roomId);
      if (isNew) {
        await this._callService("add_group", { group_name: name, group_rooms: room_ids });
        this._toast("✓ Gruppe erstellt");
      } else {
        await this._callService("update_group", {
          group_id: group.group_id,
          group_name: name,
          group_rooms: room_ids,
        });
        this._toast("✓ Gruppe gespeichert");
      }
      this._closeModal();
      if (onSave) onSave();
    });
  }

