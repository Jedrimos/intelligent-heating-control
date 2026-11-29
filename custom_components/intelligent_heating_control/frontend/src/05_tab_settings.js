/**
 * 05_tab_settings.js
 * IHC Frontend – Settings Tab
 * Contains: _renderSettings
 */
  _renderSettings(content) {
    const dem = this._stSuffix("sensor", "ihc_gesamtanforderung") || { attributes: {} };
    const a   = dem.attributes;
    const g   = this._getGlobal();

    // Note: settings tab is never auto-refreshed by set hass() so values won't reset while typing.
    // Helpers: show badge in summary when a section has an active state
    const activeBadge = (label, cls = "") => `<span class="ihc-card-badge ${cls}">${label}</span>`;
    const hasEnergy = !!(a.solar_entity || a.energy_price_entity);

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
        <div class="auto-row"><span>🪟 Fenster ohne Sensor</span><span>${g.window_auto_detect_enabled ? "werden am Temperatursturz erkannt ✓" : "nicht erkannt (unten unter Temperaturen einschaltbar)"}</span></div>
        <div class="auto-row"><span>♨️ Restwärme</span><span>${g.afterheat_enabled ? "wird pro Zimmer gelernt – Ventil schließt früher ✓" : "aus (unten unter Temperaturen einschaltbar)"}</span></div>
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
    const savingCard = `
      <div class="card">
        <div class="card-title">💶 Heizkosten sparen</div>
        <div class="settings-item">
          <label>Spar-Regler: alle Wohlfühltemperaturen absenken um</label>
          <div class="comfort-pick">
            <input type="range" id="saving-offset" min="0" max="3" step="0.5" value="${ihcEsc(saving)}">
            <span id="saving-offset-val">${saving.toFixed(1)} °C</span>
          </div>
          <span class="form-hint"><span id="saving-offset-est">${saving > 0 ? `≈ ${Math.round(saving * 6)} % weniger Heizenergie.` : "Faustregel: jedes Grad weniger spart rund 6 % Heizenergie."}</span> Frostschutz, Abwesend, Urlaub und manuell eingestellte Werte bleiben unverändert.</span>
        </div>
        <div class="settings-grid" style="margin-top:8px">
          <div class="settings-item">
            <label>🪟 Erinnern, wenn ein Fenster länger offen ist (min)</label>
            <input type="number" class="form-input" id="window-reminder-minutes" min="0" max="120" step="5" value="${ihcEsc(a.window_reminder_minutes ?? 15)}">
            <span class="form-hint">Nur bei unter 15 °C draußen. 0 = aus. Löst auch das Event <code>intelligent_heating_control_window_open_too_long</code> für eigene Automationen aus.</span>
          </div>
          <div class="settings-item">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:22px">
              <input type="checkbox" id="presence-auto-persons" ${a.presence_auto_persons !== false ? "checked" : ""}>
              🚶 Abwesenheit automatisch aus HA-Personen
            </label>
            <span class="form-hint">Nur wenn unter „Anwesenheitserkennung“ nichts eingetragen ist.</span>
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
              <input type="checkbox" id="outdoor-running-mean" ${a.outdoor_running_mean_enabled ? "checked" : ""}>
              🌡 Gedämpfte Außentemperatur (EN 16798)
            </label>
            <span class="form-hint">Raumtemperatur-Kurve rechnet mit dem Mittel aus aktueller Temperatur und Mehrtagesmittel${a.outdoor_running_mean != null ? ` (gerade ${ihcEsc(a.outdoor_running_mean)} °C)` : ""} – ein kalter Abend dreht nicht gleich alles hoch.</span>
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
        <div class="btn-row"><button class="btn btn-primary" id="save-saving">💾 Speichern</button></div>
      </div>
      <div class="card expert-only${a.load_shed_limit_w > 0 ? " in-use" : ""}">
        <div class="card-title">⚡ Lastabwurf</div>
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
        <div class="btn-row"><button class="btn btn-primary" id="save-load-shed">💾 Speichern</button></div>
      </div>
      <div class="card expert-only${a.min_flow_room ? " in-use" : ""}">
        <div class="card-title">🔧 Durchfluss-Zimmer (Wärmepumpe)</div>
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
        <div class="btn-row"><button class="btn btn-primary" id="save-min-flow">💾 Speichern</button></div>
      </div>`;

    // v2.6 – Komfort
    const persons = Object.keys(this._hass?.states || {}).filter(e => e.startsWith("person.")).sort();
    const prefs = Array.isArray(a.person_preferences) ? a.person_preferences : [];
    const prefOffset = p => { const f = prefs.find(x => x.person === p); return f ? Number(f.offset) || 0 : 0; };
    const alarms = a.wakeup_alarm_entities_effective || [];
    const comfortCard = `
      <div class="card">
        <div class="card-title">🛋️ Komfort</div>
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
        <div class="btn-row">
          <button class="btn btn-primary" id="save-comfort">💾 Speichern</button>
          <button class="btn btn-secondary" id="reset-comfort-learning">🧠 Gelerntes zurücksetzen</button>
        </div>
      </div>`;

    const systems = [["gas", "🔥 Gas"], ["oil", "🛢️ Öl"], ["pellets", "🪵 Pellets"], ["heatpump", "♨️ Wärmepumpe"], ["district", "🏙️ Fernwärme"], ["electric", "⚡ Strom direkt"]];
    const heatingCard = `
      <div class="card">
        <div class="card-title">🔥 Meine Heizung</div>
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
        <div class="btn-row"><button class="btn btn-primary" id="save-heating">💾 Speichern</button></div>
      </div>`;

    content.innerHTML = `
      ${autoCard}
      ${heatingCard}
      ${comfortCard}
      ${savingCard}
      <div class="simple-hint">🧩 Einfache Ansicht: Profi-Funktionen (Energiepreise, Solar, Kalkschutz, Kessel-Relais …) sind ausgeblendet – oben rechts auf <b>🛠️ Experte</b> umschalten.</div>
      <!-- ── System-Hardware ─────────────────────────────── -->
      <details class="ihc-card" open>
        <summary>
          <span class="ihc-card-title">🔧 Hardware &amp; Steuerung</span>
        </summary>
        <div class="ihc-card-body">
          <div class="settings-grid">
            <div class="settings-item">
              <label>Außentemperatur-Sensor</label>
              <input type="text" class="form-input" id="outdoor-sensor"
                placeholder="sensor.aussensensor"
                value="${ihcEsc(a.outdoor_temp_sensor ?? '')}" data-ep-domains="sensor" autocomplete="off">
              <span class="form-hint">Für Raumtemperatur-Kurve, Sommerautomatik und Heizperiode. <b>Leer lassen geht auch:</b> dann nimmt IHC automatisch die Temperatur aus der Wettervorhersage.</span>
            </div>
            <div class="settings-item expert-only">
              <label>Außentemperatur-Glättung (Minuten)</label>
              <input type="number" class="form-input" id="outdoor-smoothing" min="0" max="60" step="5" value="${ihcEsc(a.outdoor_temp_smoothing_minutes ?? 30)}">
              <span class="form-hint">Gleitender Mittelwert über die letzten N Minuten (0 = aus). Verhindert dass schnelle Sonne/Wolken-Wechsel die Raumtemperatur-Kurve und die TRVs oszillieren lassen. Empfohlen: 20–30 Minuten.</span>
            </div>
            <div class="settings-item">
              <label>Wettervorhersage-Entität</label>
              <input type="text" class="form-input" id="weather-entity"
                placeholder="leer = automatisch erste Wetter-Entität"
                value="${ihcEsc(a.weather_entity ?? '')}" data-ep-domains="weather" autocomplete="off">
              <span class="form-hint">Wetter-Entität aus HA (z.B. <code>weather.forecast_home</code> von Met.no). Leer = IHC nimmt automatisch die erste vorhandene. Für Kälteprognose, Frühstart und 3-Tage-Vorschau.</span>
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
          <div class="btn-row">
            <button class="btn btn-primary" id="save-hardware-settings">💾 Hardware speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Temperaturen ───────────────────────────────── -->
      <details class="ihc-card" open>
        <summary>
          <span class="ihc-card-title">🌡️ Temperaturen &amp; Sommerautomatik
            ${g.summer_mode ? activeBadge("☀️ Sommer aktiv","warn") : ""}
            ${!g.heating_period_active ? activeBadge("🍂 Heizperiode inaktiv","warn") : ""}
          </span>
        </summary>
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
              <span class="form-hint">Optional: Entity (input_boolean.* oder binary_sensor.*) die die Heizperiode manuell steuert und die Automatik unten übersteuert. <strong>Leer lassen (empfohlen):</strong> IHC entscheidet selbst, siehe "Automatische Heizperioden-Erkennung".</span>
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
              <span class="form-hint">Sendet eine Persistent-Notification, wenn ein Zimmer eigentlich heizen würde, die Heizperiode das aber gerade verhindert (Sommerautomatik-Blocks lösen bewusst keine Benachrichtigung aus).</span>
            </div>
            <div class="settings-item expert-only" style="grid-column:1/-1">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="warmup-stall-notify-enabled" ${a.warmup_stall_notify_enabled !== false ? "checked" : ""}>
                🩺 Benachrichtigen bei Warmup-Stillstand
              </label>
              <span class="form-hint">Sendet eine Persistent-Notification, wenn ein Zimmer weit länger als seine gelernte Aufheizzeit heizt, ohne tatsächlich wärmer zu werden (Luft im System, Kessel feuert nicht, Tür zu).</span>
            </div>
            <div class="settings-item" style="grid-column:1/-1">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                <input type="checkbox" id="afterheat-enabled" ${a.afterheat_enabled !== false ? "checked" : ""}>
                ♨️ Restwärme nutzen
              </label>
              <span class="form-hint">IHC lernt pro Zimmer, wie weit die Temperatur nach dem Schließen des Ventils noch steigt, und schließt es entsprechend früher – nicht mehr zu warm, weniger Verbrauch. Braucht ein Raumthermometer, greift nach 3 gemessenen Heizphasen.</span>
            </div>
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
            <div class="settings-item expert-only">
              <label>🔥 Heizgradtage – Basis- / Schwellentemperatur (°C)</label>
              <div style="display:flex;gap:8px">
                <input type="number" class="form-input" id="dd-base-temp" min="15" max="22" step="0.5" value="${ihcEsc(a.degree_day_base_temp ?? 20)}" title="Basistemperatur" style="flex:1">
                <input type="number" class="form-input" id="dd-threshold-temp" min="10" max="20" step="0.5" value="${ihcEsc(a.degree_day_threshold_temp ?? 15)}" title="Schwelle" style="flex:1">
              </div>
              <span class="form-hint">Speist sensor.ihc_heizgradtage (kumulativ – HA liefert daraus Monats-/Jahressummen). Gradtag = Basis − Tagesmittel Außentemp., nur an Tagen mit Tagesmittel unter der Schwelle.</span>
            </div>
          </div>
          <div class="btn-row">
            <button class="btn btn-primary" id="save-temp-settings">💾 Temperaturen speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Kälteprognose & Frühstart ────────────────────── -->
      <details class="ihc-card expert-only" ${a.forecast_coldnight_enabled ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">❄️ Kälteprognose – Frühstart
            ${(() => { const fc = g.weather_forecast; const active = g.forecast_coldnight_active || (a.forecast_coldnight_enabled && fc && fc.forecast_today_min != null && fc.forecast_today_min <= (a.forecast_coldnight_temp ?? 8)); const t = g.forecast_coldnight_min_temp ?? fc?.forecast_today_min; return active ? `<span class="badge" style="background:#29b6f6;color:#fff;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">❄️ Aktiv${t != null ? ` – ${ihcEsc(t)}°C` : ""}</span>` : ""; })()}
          </span>
        </summary>
        <div class="ihc-card-body">
          <p style="margin:0 0 12px;font-size:13px;color:var(--secondary-text-color)">
            Wenn die Wetterprognose heute Nacht unter den Schwellwert fällt: Sommerautomatik für heute deaktiviert und Heizung startet automatisch früher (Vorheizzeit verlängert). Erfordert eine konfigurierte Wetter-Entity unter <em>System &amp; Sensoren</em>.
          </p>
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
          </div>
          <div class="btn-row">
            <button class="btn btn-primary" id="save-forecast-settings">💾 Kälteprognose speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Nachtabsenkung & Vorheizen ─────────────────── -->
      <details class="ihc-card" ${a.night_setback_enabled || a.preheat_minutes ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🌙 Nachtabsenkung &amp; Vorheizen
            ${g.night_setback_active ? activeBadge("🌙 Aktiv") : ""}
          </span>
        </summary>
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
            <div class="settings-item">
              <label>Sonnen-Entität</label>
              <input type="text" class="form-input" id="sun-entity" placeholder="sun.sun" value="${ihcEsc(a.sun_entity ?? 'sun.sun')}">
              <span class="form-hint">Wird für die Nacht-Erkennung genutzt. Standard <code>sun.sun</code> ist in HA immer vorhanden.</span>
            </div>
          </div>
          <div class="btn-row">
            <button class="btn btn-primary" id="save-night-settings">💾 Nacht/Vorheizen speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Anwesenheit ────────────────────────────────── -->
      <details class="ihc-card" ${(a.presence_entities || []).length ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🚶 Anwesenheitserkennung
            ${g.presence_away_active ? activeBadge("Abwesend","warn") : (a.presence_entities || []).length ? activeBadge("Aktiv") : ""}
          </span>
        </summary>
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
            <div class="settings-item">
              <label>Manuelle Zimmer-Übersteuerung – fester Timeout (min)</label>
              <input type="number" class="form-input" id="manual-override-timeout" min="0" max="480" step="5" value="${ihcEsc(a.manual_override_timeout_minutes ?? 0)}">
              <span class="form-hint">Setzt ein manuell übersteuertes Zimmer nach dieser Zeit automatisch zurück auf den Zeitplan, unabhängig vom bestehenden Reset bei Zeitplan-Wechsel. 0 = aus.</span>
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
          <div class="btn-row">
            <button class="btn btn-primary" id="save-presence-settings">💾 Anwesenheit speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Gäste-Modus ────────────────────────────────── -->
      <details class="ihc-card" ${g.guest_mode_active ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🎉 Gäste-Modus
            ${g.guest_mode_active ? activeBadge(`Aktiv${g.guest_remaining_minutes != null ? " · " + g.guest_remaining_minutes + "min" : ""}`, "warn") : ""}
          </span>
        </summary>
        <div class="ihc-card-body">
          <div class="info-box">
            Aktiviert einen temporären Komfort-Modus für Gäste: alle Zimmer werden auf volle Komfortheizung geschaltet –
            unabhängig von Zeitplänen. Nach Ablauf der Dauer kehrt IHC automatisch zum normalen Betrieb zurück.
          </div>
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
              : `<button class="btn btn-primary" id="activate-guest-mode">🎉 Gäste-Modus aktivieren</button>`}
            <button class="btn btn-secondary" id="save-guest-duration">💾 Standarddauer speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Energie & Solar ────────────────────────────── -->
      <details class="ihc-card expert-only" id="energie-details" ${hasEnergy ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">⚡ Energie &amp; Solar
            ${g.solar_boost > 0 ? activeBadge("☀️ Solar-Boost") : ""}
            ${g.energy_price_eco_active ? activeBadge("💶 Eco","warn") : ""}
          </span>
        </summary>
        <div class="ihc-card-body">
          <div class="settings-grid">
            <div class="settings-item">
              <label>Laufzeit im Dashboard anzeigen</label>
              <select class="form-select" id="show-runtime-stats">
                <option value="true"  ${this._lsGet("ihc_show_runtime") !== "false" ? "selected" : ""}>Aktiviert</option>
                <option value="false" ${this._lsGet("ihc_show_runtime") === "false"  ? "selected" : ""}>Deaktiviert</option>
              </select>
              <span class="form-hint">Zeigt in jedem Zimmer-Karte wie lange die Heizung heute schon gelaufen ist (in Minuten).</span>
            </div>
            <div class="settings-item">
              <label>Kosten/kWh im Dashboard anzeigen</label>
              <select class="form-select" id="show-cost-stats">
                <option value="true"  ${this._lsGet("ihc_show_costs") !== "false" ? "selected" : ""}>Aktiviert</option>
                <option value="false" ${this._lsGet("ihc_show_costs") === "false"  ? "selected" : ""}>Deaktiviert</option>
              </select>
              <span class="form-hint">Zeigt geschätzte Kilowattstunden und (wenn Preis konfiguriert) die Kosten des Tages.</span>
            </div>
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
          <div class="card-title" style="font-size:13px;margin:8px 0">☀️ Rollladen-Automatik (wie Loxone)</div>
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
            <span class="form-hint">Nutzt das oben konfigurierte Wetter-Entity (Wettervorhersage-Sektion). Sicherheits-Override, übersteuert die normale Solarlogik.</span>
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
          <div class="btn-row">
            <button class="btn btn-primary" id="save-energy-settings">💾 Energie / Solar speichern</button>
          </div>
          <div class="info-box" style="margin-top:8px">💡 Aktuelle Messwerte (Laufzeit, Energie, Solar, Preis, Batterie) sind im Tab <strong>📊 Übersicht</strong> zu sehen.</div>
        </div>
      </details>

      <!-- ── Lüftungsempfehlung ──────────────────────────── -->
      <details class="ihc-card expert-only" ${a.outdoor_humidity_sensor ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🌬️ Lüftungsempfehlung
            ${g.outdoor_humidity != null ? activeBadge(`${g.outdoor_humidity.toFixed(0)}% Außenfeuchte`) : ""}
          </span>
        </summary>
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
              <span class="form-hint">CO₂- und Feuchtigkeitssensoren pro Zimmer im Zimmer-Bearbeitungsdialog (🚪 Zimmer-Tab) konfigurieren.</span>
            </div>
          </div>
          <div class="btn-row">
            <button class="btn btn-primary" id="save-ventilation-settings">💾 Lüftung speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Intelligente Regelung ──────────────────────── -->
      <details class="ihc-card expert-only" ${a.eta_preheat_enabled || a.vacation_calendar ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🧠 Intelligente Regelung
            ${g.eta_preheat_minutes != null && g.eta_preheat_minutes <= 90 ? activeBadge(`ETA ${Math.round(g.eta_preheat_minutes)}min`, "info") : ""}
          </span>
        </summary>
        <div class="ihc-card-body">
          <div class="settings-grid">
            <div class="settings-item">
              <label>Adaptives Vorheizen <span style="font-weight:400;font-size:10px">(lernbasiert)</span></label>
              <select class="form-select" id="adaptive-preheat-enabled">
                <option value="true"  ${a.adaptive_preheat_enabled !== false ? "selected" : ""}>Aktiviert</option>
                <option value="false" ${a.adaptive_preheat_enabled === false  ? "selected" : ""}>Deaktiviert – nur fixer Vorlauf-Wert</option>
              </select>
              <span class="form-hint">
                IHC misst bei jedem Aufheizzyklus wie lange es dauert bis der Raum die Solltemperatur erreicht.
                Aus diesen Messungen berechnet es automatisch den optimalen Startzeitpunkt –
                damit die Heizung genau dann fertig ist wenn der Zeitplan beginnt.<br>
                <strong>Benötigt:</strong> globale Vorheizzeit &gt; 0 min (Einstellung darunter).
                ${a.adaptive_preheat_enabled !== false && a.preheat_minutes > 0 ? `
                <br>Aktuell: fixer Basiswert ${ihcEsc(a.preheat_minutes)} min – IHC passt diesen pro Zimmer an.` : ""}
              </span>
            </div>
            <div class="settings-item">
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
            <div class="settings-item">
              <label>ETA-basiertes Vorheizen</label>
              <div style="font-size:12px;color:var(--secondary-text-color);padding:6px 0">
                ${a.eta_preheat_enabled
                  ? `✓ Aktiv – einstellbar unter <strong>Anwesenheitserkennung → ETA-Vorheizen</strong>`
                  : `Deaktiviert – einstellbar unter <strong>Anwesenheitserkennung → ETA-Vorheizen</strong>`}
              </div>
            </div>
            <div class="settings-item">
              <label>Urlaubs-Kalender</label>
              <input type="text" class="form-input" id="vacation-calendar"
                placeholder="calendar.urlaub (leer = aus)"
                value="${ihcEsc(a.vacation_calendar ?? '')}" data-ep-domains="calendar" autocomplete="off">
              <span class="form-hint">Kalender-Entität aus HA. Termine die das Schlüsselwort „urlaub" im Namen enthalten schalten automatisch den Urlaubs-Modus ein.</span>
            </div>
            <div class="settings-item">
              <label>Urlaubs-Kalender Stichwort</label>
              <input type="text" class="form-input" id="vacation-calendar-keyword"
                placeholder="urlaub"
                value="${ihcEsc(a.vacation_calendar_keyword ?? 'urlaub')}">
              <span class="form-hint">Stichwort im Termintext das den Urlaubs-Kalender oben auslöst (Standard: „urlaub").</span>
            </div>
            <div class="settings-item">
              <label>Feiertags-/Ferienkalender</label>
              <input type="text" class="form-input" id="holiday-calendar"
                placeholder="calendar.feiertage (leer = aus)"
                value="${ihcEsc(a.holiday_calendar ?? '')}" data-ep-domains="calendar" autocomplete="off">
              <span class="form-hint">HA-Kalender-Entität. Wenn ein Termin aktiv → Wochenend-Zeitplan oder Komfortmodus.
                ${g.holiday_active ? '<strong style="color:#1565c0">📅 Feiertag/Ferien aktiv</strong>' : ""}</span>
            </div>
            <div class="settings-item">
              <label>Feiertagsmodus</label>
              <select class="form-select" id="holiday-schedule-mode">
                <option value="weekend" ${(a.holiday_schedule_mode || 'weekend') === 'weekend' ? 'selected' : ''}>Wochenend-Zeitplan nutzen</option>
                <option value="comfort" ${a.holiday_schedule_mode === 'comfort' ? 'selected' : ''}>Komforttemperatur halten</option>
              </select>
            </div>
            <div class="settings-item">
              <label>Gefühlte Temperatur berücksichtigen</label>
              <select class="form-select" id="felt-temp-enabled">
                <option value="false" ${!a.felt_temp_adjustment_enabled ? "selected" : ""}>Deaktiviert (Standard)</option>
                <option value="true" ${a.felt_temp_adjustment_enabled ? "selected" : ""}>Aktiviert</option>
              </select>
              <span class="form-hint">
                Wirkt sich nur auf Zimmer mit Feuchtesensor aus: fühlt sich der Raum laut Luftfeuchte kälter an
                als der Sensor misst (trockene Luft), wird der Sollwert leicht angehoben – gedeckelt durch den
                Wert rechts. Reine Komfort-Feinjustierung, ersetzt nicht den Raumsensor.
              </span>
            </div>
            <div class="settings-item">
              <label>Max. Anhebung (°C)</label>
              <input type="number" class="form-input" id="felt-temp-max" min="0.5" max="4" step="0.5" value="${ihcEsc(a.felt_temp_adjustment_max ?? 1.5)}">
              <span class="form-hint">Obergrenze für die Sollwert-Anhebung durch die gefühlte Temperatur.</span>
            </div>
          </div>
          <div class="btn-row">
            <button class="btn btn-primary" id="save-intelligent-settings">💾 Intelligente Regelung speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Kalkschutz & TRV-Wartung ───────────────────── -->
      <details class="ihc-card expert-only" ${a.limescale_protection_enabled ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🔩 Kalkschutz &amp; Stuck-Valve-Erkennung
            ${a.limescale_protection_enabled ? activeBadge("Aktiv") : ""}
          </span>
        </summary>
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
              <label>Uhrzeit (HH:MM)</label>
              <input type="text" class="form-input" id="limescale-time" placeholder="10:00"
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
          </div>
          <div class="btn-row">
            <button class="btn btn-primary" id="save-limescale-settings">💾 Kalkschutz speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Peak Shaving ───────────────────────────── -->
      <details class="ihc-card expert-only" ${a.peak_shaving_enabled ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">⚡ Peak Shaving – Heizungsstaffelung
            ${a.peak_shaving_enabled ? activeBadge("Aktiv") : ""}
            ${g.peak_shaving_active ? activeBadge("Läuft","warn") : ""}
          </span>
        </summary>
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
          <div class="btn-row">
            <button class="btn btn-primary" id="save-peak-shaving-settings">💾 Peak Shaving speichern</button>
          </div>
        </div>
      </details>

      <!-- ── Kessel-Relais-Signal ───────────────────────────── -->
      <details class="ihc-card expert-only" ${a.boiler_switch_entity ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">🔥 Kessel-/Pumpen-Relais
            ${a.boiler_switch_entity ? activeBadge("Aktiv") : ""}
          </span>
        </summary>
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
          <div class="btn-row">
            <button class="btn btn-primary" id="save-boiler-settings">💾 Kessel-Relais speichern</button>
          </div>
        </div>
      </details>

      <details class="ihc-card expert-only">
        <summary>💧 Schimmelschutz &amp; Maximaltemperatur</summary>
        <div class="settings-grid">
          <div class="settings-item">
            <label>Schimmelschutz darf Preset-Maximum überschreiten</label>
            <select class="form-select" id="mold-boost-exceeds-max">
              <option value="false" ${!a.mold_boost_exceeds_preset_max ? "selected" : ""}>Nein – Eco-/Schlaf-/Abwesend-Maximum bleibt hart</option>
              <option value="true"  ${a.mold_boost_exceeds_preset_max  ? "selected" : ""}>Ja – +1 °C Aufschlag bei Schimmelrisiko erlaubt</option>
            </select>
          </div>
        </div>
        <div class="btn-row">
          <button class="btn btn-primary" id="save-mold-settings">💾 Speichern</button>
        </div>
      </details>

      <!-- ── Urlaubs-Assistent ───────────────────────────── -->
      <details class="ihc-card" ${g.vacation_auto_active || a.vacation_start ? "open" : ""}>
        <summary>
          <span class="ihc-card-title">✈️ Urlaubs-Assistent
            ${g.vacation_auto_active ? activeBadge("Aktiv","info") : ""}
            ${g.return_preheat_active ? activeBadge("Vorheizen","info") : ""}
          </span>
        </summary>
        <div class="ihc-card-body">
          <div class="info-box">Schaltet auf Urlaub wenn heutiges Datum im eingegebenen Zeitraum liegt.</div>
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
          <div class="btn-row">
            <button class="btn btn-primary" id="save-vacation-range">💾 Urlaub speichern</button>
            <button class="btn btn-secondary" id="clear-vacation-range">✕ Urlaub löschen</button>
          </div>
        </div>
      </details>

      <!-- ── Backup ─────────────────────────────────────── -->
      <details class="ihc-card">
        <summary><span class="ihc-card-title">💾 Backup &amp; Restore</span></summary>
        <div class="ihc-card-body">
          <div style="display:flex;flex-direction:column;gap:16px">
            <div>
              <div style="font-weight:600;margin-bottom:4px">📤 Export</div>
              <span class="form-hint">Speichert die gesamte Konfiguration (Einstellungen + alle Zimmer) als JSON-Datei direkt im Browser.</span>
              <div class="btn-row" style="margin-top:8px">
                <button class="btn btn-secondary" id="export-config-btn">📤 Konfiguration herunterladen</button>
              </div>
            </div>
            <hr style="border:none;border-top:1px solid var(--divider-color);margin:0">
            <div>
              <div style="font-weight:600;margin-bottom:4px">🔄 Zurücksetzen</div>
              <span class="form-hint">Setzt gelernte oder berechnete Werte zurück auf den Ausgangszustand.</span>
              <div style="margin-top:8px;display:flex;flex-direction:column;gap:6px">
                <button class="btn btn-secondary" id="reset-learned-btn">🔄 Kurvenkorrektur zurücksetzen<br><small style="font-weight:400;opacity:0.8">Adaptive Heizkurven-Offset zurück auf 0</small></button>
                <button class="btn btn-secondary" id="reset-stats-btn">📊 Statistiken zurücksetzen<br><small style="font-weight:400;opacity:0.8">Laufzeiten + Energiedaten heute</small></button>
              </div>
            </div>
            <hr style="border:none;border-top:1px solid var(--divider-color);margin:0">
            <div>
              <div style="font-weight:600;margin-bottom:4px">📥 Import</div>
              <span class="form-hint">JSON-Backup einspielen. <strong>Achtung:</strong> Bestehende Zimmer werden ersetzt.</span>
              <div style="margin-top:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                <input type="file" id="import-config-file" accept=".json,application/json"
                  style="font-size:12px;color:var(--primary-text-color)">
                <button class="btn btn-secondary" id="import-config-btn">📥 Importieren</button>
              </div>
              <div id="import-status" style="margin-top:6px;font-size:12px;color:var(--secondary-text-color)"></div>
            </div>
          </div>
        </div>
      </details>
    `;

    content.querySelector("#save-hardware-settings").addEventListener("click", () => {
      this._callService("update_global_settings", {
        outdoor_temp_sensor:          content.querySelector("#outdoor-sensor").value.trim(),
        outdoor_temp_smoothing_minutes: parseInt(content.querySelector("#outdoor-smoothing").value, 10) || 0,
        weather_entity:           content.querySelector("#weather-entity").value.trim(),
        weather_cold_threshold:   parseFloat(content.querySelector("#weather-cold-threshold").value) || 0,
        weather_cold_boost:       parseFloat(content.querySelector("#weather-cold-boost").value) || 0,
      });
      this._toast("✓ Hardware-Einstellungen gespeichert");
    });

    content.querySelector("#save-temp-settings").addEventListener("click", () => {
      const awayT  = parseFloat(content.querySelector("#away-temp").value);
      const vacT   = parseFloat(content.querySelector("#vacation-temp").value);
      const frostT = parseFloat(content.querySelector("#frost-temp").value);
      const sumT     = parseFloat(content.querySelector("#summer-threshold").value);
      const sumBand  = parseFloat(content.querySelector("#summer-hysteresis-band")?.value);
      const sumDays  = parseInt(content.querySelector("#summer-hysteresis-days")?.value, 10);
      const hpLow    = parseFloat(content.querySelector("#hp-auto-low")?.value);
      const hpHigh   = parseFloat(content.querySelector("#hp-auto-high")?.value);
      const hpDays   = parseInt(content.querySelector("#hp-auto-days")?.value, 10);
      const ddBase      = parseFloat(content.querySelector("#dd-base-temp")?.value);
      const ddThreshold = parseFloat(content.querySelector("#dd-threshold-temp")?.value);
      if ([awayT, vacT, frostT, sumT, sumBand, sumDays, hpLow, hpHigh, hpDays, ddBase, ddThreshold].some(isNaN)) { this._toast("⚠️ Ungültiger Temperaturwert"); return; }
      this._callService("update_global_settings", {
        away_temp:                awayT,
        vacation_temp:            vacT,
        frost_protection_temp:    frostT,
        summer_mode_enabled:      content.querySelector("#summer-enabled").value === "true",
        summer_threshold:         sumT,
        summer_mode_entity:       content.querySelector("#s-summer-mode-entity")?.value.trim() || "",
        summer_mode_hysteresis_enabled: content.querySelector("#summer-hysteresis-enabled")?.value === "true",
        summer_mode_hysteresis_band:    sumBand,
        summer_mode_hysteresis_days:    sumDays,
        off_use_frost_protection: content.querySelector("#off-use-frost").value === "true",
        heating_period_entity:    content.querySelector("#s-heating-period-entity")?.value.trim() || "",
        heating_period_auto_enabled:   content.querySelector("#hp-auto-enabled")?.value === "true",
        heating_period_auto_low_temp:  hpLow,
        heating_period_auto_high_temp: hpHigh,
        heating_period_auto_days:      hpDays,
        heating_period_notify_enabled: content.querySelector("#hp-notify-enabled")?.checked === true,
        warmup_stall_notify_enabled: content.querySelector("#warmup-stall-notify-enabled")?.checked === true,
        window_auto_detect_enabled: content.querySelector("#window-auto-detect-enabled")?.checked === true,
        afterheat_enabled: content.querySelector("#afterheat-enabled")?.checked === true,
        window_auto_detect_drop: Math.min(3, Math.max(0.3, parseFloat(content.querySelector("#window-auto-detect-drop")?.value) || 0.8)),
        window_auto_detect_minutes: Math.min(20, Math.max(2, parseInt(content.querySelector("#window-auto-detect-minutes")?.value, 10) || 6)),
        window_auto_detect_hold_minutes: Math.min(90, Math.max(5, parseInt(content.querySelector("#window-auto-detect-hold")?.value, 10) || 20)),
        degree_day_base_temp:      ddBase,
        degree_day_threshold_temp: ddThreshold,
      });
      this._toast("✓ Temperatur-Einstellungen gespeichert");
    });

    content.querySelector("#save-forecast-settings")?.addEventListener("click", () => {
      const cnTemp = parseFloat(content.querySelector("#s-forecast-coldnight-temp").value);
      const advH   = parseInt(content.querySelector("#s-forecast-advance-hours").value, 10);
      const lookaheadDays = parseInt(content.querySelector("#s-forecast-lookahead-days")?.value ?? "1", 10);
      if (isNaN(cnTemp) || isNaN(advH) || isNaN(lookaheadDays)) { this._toast("⚠️ Ungültiger Wert"); return; }
      this._callService("update_global_settings", {
        forecast_coldnight_enabled: content.querySelector("#s-forecast-coldnight-enabled").value === "true",
        forecast_coldnight_temp:    cnTemp,
        forecast_advance_hours:     advH,
        forecast_lookahead_days:    lookaheadDays,
      });
      this._toast("✓ Kälteprognose gespeichert");
    });

    content.querySelector("#save-night-settings").addEventListener("click", () => {
      const offset = parseFloat(content.querySelector("#night-setback-offset").value);
      const preheat = parseInt(content.querySelector("#preheat-minutes").value, 10);
      if (isNaN(offset) || isNaN(preheat)) { this._toast("⚠️ Ungültiger Wert"); return; }
      this._callService("update_global_settings", {
        night_setback_enabled:  content.querySelector("#night-setback-enabled").value === "true",
        night_setback_offset:   offset,
        preheat_minutes:        preheat,
        sun_entity:             content.querySelector("#sun-entity").value.trim() || "sun.sun",
      });
      this._toast("✓ Nachtabsenkung/Vorheizen gespeichert");
    });

    // Presence tracker overflow toggle
    const trackerToggle = content.querySelector("#tracker-toggle");
    if (trackerToggle) {
      trackerToggle.addEventListener("click", () => {
        const overflow = content.querySelector("#tracker-overflow");
        const open = overflow.style.display === "flex";
        overflow.style.display = open ? "none" : "flex";
        trackerToggle.textContent = open
          ? `▸ ${overflow.children.length} weitere Geräte anzeigen`
          : `▾ Weniger anzeigen`;
      });
    }

    content.querySelector("#s-presence-away-delay")?.addEventListener("input", e => {
      const el = content.querySelector("#s-presence-away-delay-val");
      if (el) el.textContent = e.target.value + " min";
    });

    content.querySelector("#s-presence-arrive-delay")?.addEventListener("input", e => {
      const el = content.querySelector("#s-presence-arrive-delay-val");
      if (el) el.textContent = e.target.value + " min";
    });

    content.querySelector("#save-presence-settings").addEventListener("click", () => {
      const checked = [...content.querySelectorAll(".presence-cb:checked")].map(cb => cb.value);
      this._callService("update_global_settings", {
        presence_entities: checked,
        presence_away_delay_minutes:   parseInt(content.querySelector("#s-presence-away-delay")?.value ?? "0", 10),
        presence_arrive_delay_minutes: parseInt(content.querySelector("#s-presence-arrive-delay")?.value ?? "0", 10),
        manual_override_timeout_minutes: parseInt(content.querySelector("#manual-override-timeout")?.value ?? "0", 10),
        eta_preheat_enabled:           content.querySelector("#eta-preheat-enabled")?.value === "true",
        eta_preheat_threshold_minutes: parseInt(content.querySelector("#eta-preheat-threshold")?.value ?? "90", 10),
      });
      this._toast("✓ Anwesenheitserkennung gespeichert");
    });

    content.querySelector("#save-heating")?.addEventListener("click", () => {
      this._callService("update_global_settings", {
        heating_system: content.querySelector("#heating-system")?.value || "gas",
        heating_efficiency: Math.min(7, Math.max(0, parseFloat(content.querySelector("#heating-efficiency")?.value) || 0)),
        design_flow_temp: Math.min(90, Math.max(0, parseFloat(content.querySelector("#design-flow-temp")?.value) || 0)),
        flow_temp_sensor: content.querySelector("#flow-temp-sensor")?.value.trim() || "",
        energy_meter_entity: content.querySelector("#energy-meter-entity")?.value.trim() || "",
      });
      this._toast("✓ Heizung gespeichert");
    });

    // v2.6 – Komfort
    content.querySelector("#save-comfort")?.addEventListener("click", () => {
      const num = (id, def, lo, hi) => { const v = parseInt(content.querySelector(id)?.value, 10); return isNaN(v) ? def : Math.min(hi, Math.max(lo, v)); };
      const person_preferences = [...content.querySelectorAll(".person-pref")]
        .map(i => ({ person: i.dataset.person, offset: Math.min(3, Math.max(-3, parseFloat(i.value) || 0)) }))
        .filter(p => p.offset !== 0);
      this._callService("update_global_settings", {
        wakeup_preheat_minutes: num("#wakeup-preheat", 30, 0, 180),
        wakeup_comfort_minutes: num("#wakeup-comfort", 60, 0, 240),
        feel_duration_minutes: num("#feel-duration", 120, 15, 480),
        feel_learning_enabled: content.querySelector("#feel-learning")?.checked === true,
        person_preferences,
      });
      this._toast("✓ Komfort-Einstellungen gespeichert");
    });
    content.querySelector("#reset-comfort-learning")?.addEventListener("click", () => {
      this._callService("reset_comfort_learning", {});
      this._toast("✓ Gelerntes Wärmeempfinden zurückgesetzt");
    });

    // v2.6 – Heizkosten sparen
    const savingRange = content.querySelector("#saving-offset");
    savingRange?.addEventListener("input", () => {
      const v = parseFloat(savingRange.value) || 0;
      content.querySelector("#saving-offset-val").textContent = `${v.toFixed(1)} °C`;
      content.querySelector("#saving-offset-est").textContent =
        v > 0 ? `≈ ${Math.round(v * 6)} % weniger Heizenergie.` : "Faustregel: jedes Grad weniger spart rund 6 % Heizenergie.";
    });
    content.querySelector("#save-saving")?.addEventListener("click", () => {
      const reminder = parseInt(content.querySelector("#window-reminder-minutes")?.value, 10);
      this._callService("update_global_settings", {
        saving_offset: Math.min(3, Math.max(0, parseFloat(savingRange?.value) || 0)),
        window_reminder_minutes: isNaN(reminder) ? 15 : Math.min(120, Math.max(0, reminder)),
        presence_auto_persons: content.querySelector("#presence-auto-persons")?.checked === true,
        monthly_report_enabled: content.querySelector("#monthly-report")?.checked === true,
        weekly_report_enabled: content.querySelector("#weekly-report")?.checked === true,
        solar_gain_forecast_enabled: content.querySelector("#solar-gain-forecast")?.checked === true,
        solar_gain_offset: Math.min(4, Math.max(0.5, parseFloat(content.querySelector("#solar-gain-offset")?.value) || 1)),
        solar_gain_include_partly: content.querySelector("#solar-gain-partly")?.checked === true,
        outdoor_running_mean_enabled: content.querySelector("#outdoor-running-mean")?.checked === true,
        setback_limit_enabled: content.querySelector("#setback-limit")?.checked === true,
      });
      this._toast("✓ Spar-Einstellungen gespeichert");
    });
    content.querySelector("#save-min-flow")?.addEventListener("click", () => {
      this._callService("update_global_settings", { min_flow_room: content.querySelector("#min-flow-room")?.value || "" });
      this._toast("✓ Durchfluss-Zimmer gespeichert");
    });
    content.querySelector("#save-load-shed")?.addEventListener("click", () => {
      this._callService("update_global_settings", {
        load_shed_power_entity: content.querySelector("#load-shed-entity")?.value.trim() || "",
        load_shed_limit_w: Math.max(0, parseInt(content.querySelector("#load-shed-limit")?.value, 10) || 0),
        load_shed_offset: Math.min(5, Math.max(0.5, parseFloat(content.querySelector("#load-shed-offset")?.value) || 2)),
      });
      this._toast("✓ Lastabwurf gespeichert");
    });

    // Runtime / costs visibility toggles – stored in localStorage (frontend-only)
    content.querySelector("#show-runtime-stats").addEventListener("change", e => {
      this._lsSet("ihc_show_runtime", e.target.value);
      this._toast(e.target.value === "true" ? "✓ Laufzeit-Anzeige aktiviert" : "✓ Laufzeit-Anzeige deaktiviert");
    });
    content.querySelector("#show-cost-stats").addEventListener("change", e => {
      this._lsSet("ihc_show_costs", e.target.value);
      this._toast(e.target.value === "true" ? "✓ Kostenanzeige aktiviert" : "✓ Kostenanzeige deaktiviert");
    });

    content.querySelector("#save-energy-settings").addEventListener("click", () => {
      const solarSurplus = parseFloat(content.querySelector("#solar-surplus-threshold").value);
      const solarBoost   = parseFloat(content.querySelector("#solar-boost-temp").value);
      const priceThresh  = parseFloat(content.querySelector("#energy-price-threshold").value);
      const priceEco     = parseFloat(content.querySelector("#energy-price-eco-offset").value);
      const solarMinElevation = parseFloat(content.querySelector("#solar-min-elevation")?.value);
      const solarShadePosition = parseInt(content.querySelector("#solar-shade-position")?.value, 10);
      const solarHeatMinOutdoor = parseFloat(content.querySelector("#solar-heat-min-outdoor")?.value);
      const solarWindSpeedThreshold = parseFloat(content.querySelector("#solar-wind-speed-threshold")?.value);
      const solarOverrideRearm = parseInt(content.querySelector("#solar-override-rearm")?.value, 10);
      const solarPrivacyPosition = parseInt(content.querySelector("#solar-privacy-position")?.value, 10);
      const solarLuxOn = parseFloat(content.querySelector("#solar-lux-on")?.value);
      const solarLuxOff = parseFloat(content.querySelector("#solar-lux-off")?.value);
      const solarGlareMaxElevation = parseFloat(content.querySelector("#solar-glare-max-elevation")?.value);
      const solarGlarePosition = parseInt(content.querySelector("#solar-glare-position")?.value, 10);
      const batterySocLow = parseFloat(content.querySelector("#battery-soc-low")?.value);
      const batterySocFull = parseFloat(content.querySelector("#battery-soc-full")?.value);
      if ([solarSurplus, solarBoost, priceThresh, priceEco, solarMinElevation, solarShadePosition, solarHeatMinOutdoor, solarWindSpeedThreshold,
           solarOverrideRearm, solarPrivacyPosition, solarLuxOn, solarLuxOff, solarGlareMaxElevation, solarGlarePosition,
           batterySocLow, batterySocFull].some(isNaN)) {
        this._toast("⚠️ Ungültiger Wert"); return;
      }
      const staticPrice = parseFloat(content.querySelector("#static-energy-price").value);
      this._callService("update_global_settings", {
        solar_entity:            content.querySelector("#solar-entity").value.trim(),
        solar_surplus_threshold: solarSurplus,
        solar_boost_temp:        solarBoost,
        solar_min_elevation:     solarMinElevation,
        solar_shade_position:    solarShadePosition,
        solar_heat_min_outdoor:  solarHeatMinOutdoor,
        solar_night_insulation_enabled: content.querySelector("#solar-night-insulation")?.checked === true,
        solar_morning_mode:      content.querySelector("#solar-morning-mode")?.value || "sun",
        solar_morning_latest_time: content.querySelector("#solar-morning-latest")?.value || "09:30",
        solar_weather_protection_enabled: content.querySelector("#solar-weather-protection-enabled")?.checked === true,
        solar_wind_speed_threshold: solarWindSpeedThreshold,
        solar_wind_warn_threshold: Math.min(120, Math.max(0, parseFloat(content.querySelector("#solar-wind-warn-threshold")?.value) || 0)),
        solar_weather_resume_minutes: Math.min(120, Math.max(0, parseInt(content.querySelector("#solar-weather-resume")?.value, 10) || 0)),
        solar_cover_override_rearm_minutes: solarOverrideRearm,
        solar_evening_privacy_mode:     content.querySelector("#solar-privacy-mode")?.value || "sunset",
        solar_evening_privacy_time:     content.querySelector("#solar-privacy-time")?.value || "21:00",
        solar_evening_privacy_position: solarPrivacyPosition,
        lux_on_threshold:  solarLuxOn,
        lux_off_threshold: solarLuxOff,
        solar_glare_max_elevation: solarGlareMaxElevation,
        solar_glare_position:      solarGlarePosition,
        energy_price_entity:     content.querySelector("#energy-price-entity").value.trim(),
        energy_price_threshold:  priceThresh,
        energy_price_eco_offset: priceEco,
        load_management_enabled: content.querySelector("#load-management-enabled")?.checked === true,
        battery_soc_entity:      content.querySelector("#battery-soc-entity")?.value.trim() || "",
        battery_soc_low_threshold:  batterySocLow,
        battery_soc_full_threshold: batterySocFull,
        ...((!isNaN(staticPrice) && staticPrice > 0) ? { static_energy_price: staticPrice } : {}),
        price_forecast_attribute: content.querySelector("#price-forecast-attribute")?.value.trim() || "today_prices",
      });
      this._toast("✓ Energie/Solar-Einstellungen gespeichert");
    });

    content.querySelector("#save-ventilation-settings").addEventListener("click", () => {
      this._callService("update_global_settings", {
        outdoor_humidity_sensor:    content.querySelector("#outdoor-humidity-sensor").value.trim(),
        ventilation_advice_enabled: content.querySelector("#ventilation-advice-enabled").value === "true",
      });
      this._toast("✓ Lüftungseinstellungen gespeichert");
    });

    content.querySelector("#save-intelligent-settings")?.addEventListener("click", () => {
      this._callService("update_global_settings", {
        adaptive_preheat_enabled: content.querySelector("#adaptive-preheat-enabled")?.value === "true",
        optimum_start_enabled:    content.querySelector("#optimum-start-enabled")?.value === "true",
        eta_preheat_enabled:      content.querySelector("#eta-preheat-enabled")?.value === "true",
        vacation_calendar:        content.querySelector("#vacation-calendar")?.value.trim() ?? "",
        vacation_calendar_keyword: content.querySelector("#vacation-calendar-keyword")?.value.trim() || "urlaub",
        holiday_calendar:         content.querySelector("#holiday-calendar")?.value.trim() ?? "",
        holiday_schedule_mode:    content.querySelector("#holiday-schedule-mode")?.value ?? "weekend",
        felt_temp_adjustment_enabled: content.querySelector("#felt-temp-enabled")?.value === "true",
        felt_temp_adjustment_max:     parseFloat(content.querySelector("#felt-temp-max")?.value) || 1.5,
      });
      this._toast("✓ Intelligente Regelung gespeichert");
    });

    content.querySelector("#save-peak-shaving-settings")?.addEventListener("click", () => {
      this._callService("update_global_settings", {
        peak_shaving_enabled:       content.querySelector("#peak-shaving-enabled")?.value === "true",
        peak_shaving_delay_minutes: parseInt(content.querySelector("#peak-shaving-delay")?.value, 10) || 3,
      });
      this._toast("✓ Peak Shaving gespeichert");
    });

    content.querySelector("#save-boiler-settings")?.addEventListener("click", () => {
      const boilerMinOn  = parseInt(content.querySelector("#boiler-min-on")?.value, 10);
      const boilerMinOff = parseInt(content.querySelector("#boiler-min-off")?.value, 10);
      if ([boilerMinOn, boilerMinOff].some(isNaN)) { this._toast("⚠️ Ungültiger Wert"); return; }
      this._callService("update_global_settings", {
        boiler_switch_entity:    content.querySelector("#boiler-switch-entity")?.value.trim() || "",
        boiler_min_on_seconds:   boilerMinOn,
        boiler_min_off_seconds:  boilerMinOff,
      });
      this._toast("✓ Kessel-Relais gespeichert");
    });

    content.querySelector("#save-mold-settings")?.addEventListener("click", () => {
      this._callService("update_global_settings", {
        mold_boost_exceeds_preset_max: content.querySelector("#mold-boost-exceeds-max")?.value === "true",
      });
      this._toast("✓ Schimmelschutz-Einstellung gespeichert");
    });

    content.querySelector("#save-limescale-settings")?.addEventListener("click", () => {
      this._callService("update_global_settings", {
        limescale_protection_enabled: content.querySelector("#limescale-enabled")?.value === "true",
        limescale_interval_days:      parseInt(content.querySelector("#limescale-interval")?.value, 10) || 14,
        limescale_time:               content.querySelector("#limescale-time")?.value.trim() || "10:00",
        limescale_duration_minutes:   parseInt(content.querySelector("#limescale-duration")?.value, 10) || 5,
        stuck_valve_timeout:          parseInt(content.querySelector("#stuck-valve-timeout")?.value, 10) || 1800,
        startup_grace_seconds:        (v => Number.isNaN(v) ? 60 : v)(parseInt(content.querySelector("#startup-grace-seconds")?.value, 10)),
      });
      this._toast("✓ Kalkschutz gespeichert");
    });

    content.querySelector("#reset-stats-btn")?.addEventListener("click", () => {
      if (!confirm("Laufzeit- und Energiestatistiken für heute zurücksetzen?")) return;
      this._callService("reset_stats", {}).then(() => {
        setTimeout(() => { if (this._activeTab === "settings") this._renderTabContent(); }, 400);
      });
      this._toast("📊 Statistiken zurückgesetzt");
    });

    content.querySelector("#export-config-btn").addEventListener("click", async () => {
      // Fetch full config from backend via service, then offer as browser download
      try {
        // Build export from current state attributes (available in frontend)
        const exportData = {
          version: "1.2.0",
          exported_at: new Date().toISOString(),
          global_settings: { ...a },
          rooms: Object.values(this._getRoomData()).map(r => ({ ...r })),
        };
        // Also trigger HA notification for completeness
        this._callService("export_config", {});
        const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `ihc_backup_${new Date().toISOString().slice(0,10)}.json`;
        link.click();
        URL.revokeObjectURL(url);
        this._toast("✓ Konfiguration heruntergeladen");
      } catch (e) {
        this._toast("❌ Export fehlgeschlagen: " + (e.message || e));
      }
    });

    content.querySelector("#import-config-btn").addEventListener("click", async () => {
      const fileInput = content.querySelector("#import-config-file");
      const statusEl  = content.querySelector("#import-status");
      if (!fileInput.files.length) { statusEl.textContent = "⚠ Bitte zuerst eine JSON-Datei auswählen."; return; }
      let cfg;
      try {
        const text = await fileInput.files[0].text();
        cfg = JSON.parse(text);
      } catch {
        statusEl.textContent = "❌ Ungültige JSON-Datei."; return;
      }
      if (!cfg.global_settings && !cfg.rooms) {
        statusEl.textContent = "❌ Kein gültiges IHC-Backup (fehlende Felder)."; return;
      }
      if (!confirm(`IHC-Backup vom ${cfg.exported_at?.slice(0,10) || "??"} einspielen?\nBestehende Zimmer werden ersetzt.`)) return;
      statusEl.textContent = "⏳ Importiere…";
      try {
        // 1. Apply global settings
        if (cfg.global_settings) await this._callService("update_global_settings", cfg.global_settings);
        // 2. Remove existing rooms
        const existingRooms = Object.values(this._hass?.states || {})
          .filter(s => s.entity_id.startsWith("climate.ihc_") && s.entity_id !== "climate.intelligent_heating_control")
          .map(s => s.attributes?.room_id).filter(Boolean);
        for (const id of existingRooms) await this._callService("remove_room", { id });
        // 3. Add rooms from backup
        if (Array.isArray(cfg.rooms)) {
          for (const room of cfg.rooms) await this._callService("add_room", room);
        }
        await this._callService("reload", {});
        statusEl.textContent = `✅ Import abgeschlossen (${cfg.rooms?.length ?? 0} Zimmer)`;
        this._toast("✓ Konfiguration importiert");
      } catch (e) {
        statusEl.textContent = "❌ Import fehlgeschlagen: " + (e.message || e);
      }
    });

    content.querySelector("#save-vacation-range").addEventListener("click", () => {
      const start = content.querySelector("#vacation-start").value;
      const end   = content.querySelector("#vacation-end").value;
      const preheatDays = parseInt(content.querySelector("#vacation-return-preheat").value, 10) || 0;
      if (!start || !end) { this._toast("⚠️ Bitte Von- und Bis-Datum angeben"); return; }
      if (start > end) { this._toast("⚠️ Das Von-Datum muss vor dem Bis-Datum liegen"); return; }
      this._callService("update_global_settings", {
        vacation_start: start,
        vacation_end: end,
        vacation_return_preheat_days: preheatDays,
      });
      this._toast("✓ Urlaubszeitraum gespeichert");
    });

    content.querySelector("#clear-vacation-range").addEventListener("click", () => {
      this._callService("update_global_settings", { vacation_start: "", vacation_end: "" });
      this._toast("✓ Urlaubszeitraum gelöscht");
    });

    // Gäste-Modus
    const activateGuest = content.querySelector("#activate-guest-mode");
    if (activateGuest) {
      activateGuest.addEventListener("click", () => {
        const dur = parseInt(content.querySelector("#guest-duration").value, 10) || 24;
        this._callService("activate_guest_mode", { duration_hours: dur });
        this._toast(`🎉 Gäste-Modus aktiviert (${dur} h)`);
      });
    }
    const deactivateGuest = content.querySelector("#deactivate-guest-mode");
    if (deactivateGuest) {
      deactivateGuest.addEventListener("click", () => {
        this._callService("deactivate_guest_mode", {});
        this._toast("✓ Gäste-Modus beendet");
      });
    }
    content.querySelector("#save-guest-duration").addEventListener("click", () => {
      const dur = parseInt(content.querySelector("#guest-duration").value, 10);
      if (isNaN(dur)) { this._toast("⚠️ Ungültiger Wert"); return; }
      this._callService("update_global_settings", { guest_duration_hours: dur });
      this._toast("✓ Standarddauer gespeichert");
    });

    // ── v1.7 Heizgruppen ────────────────────────────────────────────────────
    this._renderGroupsSection(content);

    // Attach HA-style entity pickers to all entity inputs
    this._attachEntityPickers(content);
  }

  // ── v1.7 Heizgruppen: Render-Methode ────────────────────────────────────────

  _renderGroupsSection(parentContent) {
    const groups = this._getGlobal().groups || [];
    const rooms  = this._getRoomData();
    const roomList = Object.values(rooms);

    const groupsCard = document.createElement("details");
    groupsCard.className = "settings-section expert-only";
    groupsCard.open = groups.length > 0;
    groupsCard.innerHTML = `
      <summary class="settings-section-title">👥 Heizgruppen</summary>
      <div id="groups-body" style="padding-top:8px">
        <p style="font-size:12px;color:var(--secondary-text-color);margin:0 0 12px">
          Zusammenfassen von Zimmern zu Gruppen für schnelle Modus-Änderungen.
          Ideal für Etagen, Wohnbereiche oder Schlafzimmer.
        </p>
        <div id="groups-list"></div>
        <div class="btn-row">
          <button class="btn btn-secondary" id="add-group-btn">+ Gruppe hinzufügen</button>
        </div>
      </div>`;
    parentContent.appendChild(groupsCard);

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

