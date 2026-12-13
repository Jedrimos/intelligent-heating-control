# CLAUDE.md – Vollständige Entwicklungsdokumentation: Intelligent Heating Control

> **Wenn du diese Datei liest ohne Chat-Verlauf:** Lies diese Datei komplett durch.
> Sie enthält alles was du brauchst um das Projekt weiterzuentwickeln.

---

## 1. Was ist dieses Projekt?

**Intelligent Heating Control (IHC)** ist eine Home Assistant Custom Integration (HACS-kompatibel),
die eine intelligente, raumbasierte Heizungssteuerung realisiert.

- **Domain:** `intelligent_heating_control`
- **Version:** `3.0.0`
- **Repository:** https://github.com/Jedrimos/intelligent-heating-control
- **Entwicklungs-Branch:** wird pro Session vorgegeben (`claude/<thema>-<id>`), siehe Kapitel 7
- **Dateipfad:** `/home/user/intelligent-heating-control/`
- **Integration-Pfad:** `custom_components/intelligent_heating_control/`

> **v2.0.0 – TRV-only, erster Release seit v1.9.2:** Ab dieser Version steuert IHC ausschließlich
> Thermostatventile (TRVs) direkt. Der zentrale Heizungsschalter-Modus ("Switch-Modus",
> Klimabaustein mit Hysterese/Min-Ein-Ausschaltzeiten), die Vorlauftemperatur-PID-Regelung und der
> nie fertiggestellte Wärmeerzeuger-Modus (Roadmap 3.0) wurden vollständig entfernt. Kapitel 14
> und 15 dieser Datei sind daher **historisch** – sie beschreiben eine Architektur, die es nicht
> mehr gibt.
>
> **Auch in 2.0.0 – Kühlung entfernt:** TRVs können nicht kühlen, daher wurde auch die optionale
> Kühlfunktion (`CONF_ENABLE_COOLING`/`CONF_COOLING_SWITCH`/`CONF_COOLING_TARGET_TEMP`,
> Systemmodus `cool`) komplett entfernt. **Nicht verwechseln** mit der thermischen-Masse-
> Lernfunktion (`avg_cooling_rate` / "Abkühlrate", Kapitel 13) – die ist eine völlig andere,
> weiterhin aktive Funktion (misst wie schnell ein Raum bei ausgeschalteter Heizung auskühlt,
> für Optimum-Stop-Berechnungen) und hat mit aktiver Kühlung nichts zu tun.
>
> **Systemmodus vs. Gruppenmodus – nicht verwechseln (Klarstellung nach 2.1.0):** Der globale
> **Systemmodus** (Abwesend/Urlaub/Gäste/Heizen/Aus) ist und bleibt ein **absoluter** Override –
> er gewinnt bedingungslos gegen jede Zimmer-Einstellung, genau wie ein offenes Fenster
> (`system_override_active` in `coordinator.py` sorgt dafür, dass er dabei auch ein einzeln auf
> "Aus" gestelltes Zimmer erreicht – das war der eigentliche Bug, siehe Roadmap-Eintrag unten).
> Kurzzeitig wurde das versehentlich umgedreht (jeder Zimmermodus schlägt Systemmodus) – das war
> ein Missverständnis, wurde noch am selben Tag wieder rückgängig gemacht und ist rein historisch
> in der Git-Historie sichtbar (Commit "room mode now overrides system mode" + dessen Revert).
> Das eigenständige **Heizgruppen-Feature** (`add_group`/`set_group_mode` etc., unabhängig vom
> Systemmodus) verhält sich dagegen bewusst anders: ein Gruppen-Modus-Klick schreibt den Modus
> nur **einmalig** in jedes Mitgliedszimmer (`coordinator.py` `async_set_group_mode()`), es gibt
> keinen dauerhaft durchgesetzten Gruppenzustand. Ändert man danach ein Zimmer manuell, bleibt
> das bestehen, bis der nächste Gruppen-Modus-Klick wieder alle Mitglieder überschreibt – genau
> das gewünschte "übersteuert alles, aber nicht fest" Verhalten, ganz ohne Codeänderung.

### Was kann es?
- Pro-Zimmer Heizplanung mit Zeitplänen (eigenes Format + HA schedule entities)
- Mehrere Betriebsmodi: auto, comfort, eco, sleep, away, vacation, guest, boost
- Heizkurve (Außentemperatur → Zimmer-Zieltemperatur, nicht zu verwechseln mit der entfernten Vorlauf-PID)
- Fenstererkennung mit Reaktions- und Schließverzögerung
- Schimmelschutz (Humidity-Sensor), CO₂-Überwachung, HKV-Sensor
- Boost-Modus pro Zimmer (temporäre Erhöhung)
- Direkte TRV-Steuerung (Thermostatic Radiator Valves) – der einzige Steuerungsmodus
- Nachtabsenkung, Sommerautomatik, Frostschutz, Vorheizung
- Vollständiges Web-Frontend (Single-Page-App in `ihc-panel.js`)

---

## 2. Datei-Übersicht

> **Schnellreferenz:** Welche Datei für welche Änderung?

### Backend-Dateien

```
custom_components/intelligent_heating_control/
├── __init__.py              # Integration setup, Service-Registrierung (add_room, update_room etc.)
│                            # → Neue Services? Hier registrieren + handle_*() implementieren
│
├── manifest.json            # HACS-Metadaten (version, domain, requirements)
│                            # → Version bumpen für jedes Release
│
├── const.py                 # ALLE Konstanten: CONF_*, DEFAULT_*, SERVICE_*, MODE_*
│                            # → Neue Konstante? Hier definieren, dann in allen Stellen importieren
│
├── coordinator.py           # Orchestrator: ruft Mixin-Methoden auf, Update-Zyklus, Service-Handler
│                            # → Hier: _async_update_data(), alle Service-Handler, TRV-Sendlogik
│                            # → _async_update_data() ist nur noch der Ablaufplan: sie ruft
│                            #   8 benannte Phasen-Methoden auf (_update_phase_startup_and_timers,
│                            #   _update_phase_outdoor_and_adjustments, _update_phase_window_cascade,
│                            #   _process_room [pro Zimmer], _update_phase_aggregate_and_runtime,
│                            #   _update_phase_apply_trv_setpoints, _update_phase_energy_and_ventilation,
│                            #   _build_update_result). Der Zustand wird als `ctx`-Dict durchgereicht,
│                            #   nicht über lange Parameterlisten – neue Werte, die eine spätere Phase
│                            #   braucht, gehören ins `ctx.update({...})` der Phase die sie berechnet.
│
├── config_flow.py           # HA ConfigFlow (Setup-Wizard + Options-Dialog)
│                            # → Neue Einstellungen? Hier in Schema + save-handler eintragen
│
├── climate.py               # Climate-Entitäten (pro Zimmer + global)
│                            # → extra_state_attributes: hier werden alle Daten ans Frontend geliefert
│
├── sensor.py                # Sensor-Entitäten (Gesamtanforderung, Laufzeit, etc.)
├── binary_sensor.py         # Binary-Sensor-Entitäten (Lüftungsempfehlung, CO₂-Warnung pro Zimmer)
├── switch.py                # Switch-Entitäten
├── number.py                # Number-Entitäten
├── select.py                # Select-Entitäten
│
├── services.yaml            # Service-Dokumentation für HA UI (Developer Tools)
│                            # → Neuer Service? IMMER hier dokumentieren, sonst unsichtbar in HA
│
├── strings.json             # Pflichtdatei für HA ConfigFlow-Übersetzungen (= Kopie von translations/en.json)
├── icon.png                 # Integration-Icon (256×256 PNG, HACS-Pflicht)
│
└── Mixin-Dateien (werden von coordinator.py importiert und geerbt):
    ├── presence_manager.py      # Anwesenheitserkennung, away-Modus-Logik
    │                            # → _check_presence_based_away(), _async_startup_presence_sync()
    ├── window_manager.py        # Fenstererkennung (Event-getrieben), last-known-state Logik
    │                            # → _is_window_open(), _prefill_window_states(), _setup_window_listeners()
    │                            # → KEIN Grace-Timer mehr! Unbekannte Sensoren nutzen letzten bekannten Zustand
    ├── trv_controller.py        # TRV-Ventilsteuerung, Setpoint-Quantisierung, Override-Erkennung
    │                            # → _apply_trv_mode(), _blend_trv_temp(), _apply_trv_valve_demand()
    ├── room_logic.py            # Raumtemperatur-Berechnung, Anforderung, Modus-Auflösung
    │                            # → _calculate_room_data(), _get_target_temp(), Zeitplan-Auswertung
    ├── energy_manager.py        # Laufzeitmessung, kWh-Schätzung, Heizkurve
    │                            # → _update_runtime_tracking(), _get_heating_curve_temp()
    ├── comfort_manager.py       # Schimmelschutz, CO₂-Überwachung, Lüftungsempfehlung
    │                            # → _check_mold_protection(), _check_co2(), _check_ventilation()
    ├── vacation_manager.py      # Urlaubs-Modus, Kalender-Integration, Gäste-Modus
    │                            # → _update_vacation_auto_mode(), _async_check_vacation_calendar(),
    │                            #   _update_vacation_return_preheat()
    └── climate_adjustments.py   # Solar-Boost, Energiepreis-Eco
    │                            # → _get_solar_boost(), _get_energy_price_eco_offset()
```
> `flow_temp_pid.py` und `heat_generator_stub.py` existieren nicht mehr (entfernt in v2.0.0
> zusammen mit dem Switch-Modus, siehe Kapitel 1).

### Frontend-Dateien

```
custom_components/intelligent_heating_control/frontend/
├── ihc-panel.js             # KOMPILIERTE Datei – NICHT direkt bearbeiten!
│                            # Wird von build.py aus src/ zusammengebaut
│                            # Diese Datei lädt Home Assistant
│
├── build.py                 # Build-Script: python3 frontend/build.py
│                            # → Konkateniert src/-Dateien in korrekter Reihenfolge → ihc-panel.js
│
└── src/                     # Quell-Dateien (hier entwickeln!)
    ├── 00_constants.js      # DOMAIN, DAYS, MODE_LABELS, WEATHER_CONDITIONS
    ├── 01_styles.css.js     # Komplettes CSS als Template-Literal (STYLES)
    │                        # → Design-Änderungen hier
    ├── 02_utils.js          # Helper-Methoden: _getRoomData, _getGlobal, _callService,
    │                        # _toast, _attachEntityPickers, _renderPresenceCheckboxes
    │                        # → Neue Helper-Methoden hier
    ├── 03_tab_dashboard.js  # Dashboard-Tab: _renderOverview()
    │                        # → Hero-Bereich, Zimmer-Kacheln, Systemmodus-Buttons
    ├── 04_tab_rooms.js      # Zimmer-Tab: _renderRooms(), _renderRoomDetail(),
    │                        # _renderRoomScheduleInline(), _renderRoomCalendarInline()
    │                        # → Zimmer-Detail, Zeitplan-Editor, Kalender-Ansicht
    ├── 05_tab_settings.js   # Einstellungen-Tab: _renderSettings()
    │                        # → Keine Modus-Fallunterscheidung mehr (seit v2.0.0 nur TRV)
    ├── 06_tab_diagnose.js   # Diagnose-Tab: _renderDiagnose()
    │                        # → System-Status, Sensor-Werte, Energie-Statistiken
    ├── 07_tab_curve.js      # Heizkurve-Tab: _renderCurve(), _drawCurve()
    ├── 08_modals.js         # Modale Dialoge: _showAddRoomModal() (Schnellstart, bewusst minimal),
    │                        # _showDiscoverRoomsModal() (Auto-Erkennung aus HA-Bereichen),
    │                        # _showConfirmModal(), _showModal()
    │                        # → Bearbeiten passiert NUR im Zimmer-Detail (04_tab_rooms.js,
    │                        #   Sub-Tab ⚙️ Einstellungen). _showEditRoomModal gibt es seit 2.6.0
    │                        #   nicht mehr (war toter Code, nie aufgerufen)
    └── 09_main.js           # IHCPanel Klasse: constructor, lifecycle (set hass, connectedCallback),
                             # _renderTabContent() Switch-Case
                             # → Tab-Navigation, Panel-Mounting, Klasse-Definition
```

### Häufige Aufgaben → Welche Datei?

| Aufgabe | Datei(en) |
|---------|-----------|
| Neue globale Einstellung hinzufügen | `const.py` → `config_flow.py` → `climate.py` → `coordinator.py` → `src/05_tab_settings.js` |
| Neue Zimmer-Einstellung | `const.py` → `coordinator.py` → `climate.py` → `__init__.py` → `config_flow.py` → `src/08_modals.js` |
| Neuen Service | `const.py` → `__init__.py` → `services.yaml` |
| Dashboard ändern | `src/03_tab_dashboard.js` |
| Zimmer-Detail ändern | `src/04_tab_rooms.js` |
| Einstellungen-Tab | `src/05_tab_settings.js` |
| Diagnose-Tab | `src/06_tab_diagnose.js` |
| CSS/Design | `src/01_styles.css.js` |
| Fensterlogik | `window_manager.py` |
| TRV-Steuerung | `trv_controller.py` |
| Heizlogik pro Zimmer | `room_logic.py` |
| Solar/Energiepreis | `climate_adjustments.py` |
| Anwesenheit | `presence_manager.py` |

> **Nach Änderungen in src/:** Immer `python3 frontend/build.py` ausführen um `ihc-panel.js` neu zu bauen!

---

## 3. Architektur & Datenfluss

```
config_flow.py  →  HA Options-Store  →  coordinator.py  →  climate.py  →  ihc-panel.js
   (UI-Config)                           (Logik/Calc)      (Attribute)    (Web Frontend)
                                              ↑
                                    callService() vom Frontend
```

### Wie kommen Daten ins Frontend?

1. **coordinator.py** berechnet pro Zimmer: Zieltemperatur, Anforderung (demand), Modus, Status
2. **climate.py** stellt `extra_state_attributes` bereit – ein großes dict mit allem
3. **ihc-panel.js** liest via `hass.states["climate.ihc_ZIMMER_NAME"]` die Attribute
4. Frontend schreibt via `callService(domain, service, data)` zurück

### Entitäts-Namensschema
- Global: `climate.intelligent_heating_control` (enthält alle Zimmer in Attributen)
- Pro Zimmer: `climate.ihc_<zimmer_name_lowercase>` (z.B. `climate.ihc_wohnzimmer`)

---

## 4. Frontend-Architektur (ihc-panel.js)

### Tab-Struktur (aktueller Stand nach Refactor)
```
🏠 Dashboard      → _renderOverview()
🚪 Zimmer         → _renderRooms()
                     ↓ wenn Zimmer ausgewählt (_selectedRoom != null):
                     _renderRoomDetail(room, container)
                       Sub-Tab 📅 Zeitplan    → _renderRoomScheduleInline(room, container)
                       Sub-Tab 🗓️ Wochenansicht → _renderRoomCalendarInline(room, container)
📊 Übersicht      → _renderDiagnose()
⚙️ Einstellungen  → _renderSettings()
📈 Heizkurve      → _renderCurve()
```

### Wichtige State-Variablen
```javascript
this._activeTab         // aktueller Haupt-Tab ("overview" | "rooms" | "diagnose" | "settings" | "curve")
this._selectedRoom      // entity_id des ausgewählten Zimmers (null = Zimmerliste anzeigen)
this._selectedRoomTab   // "schedule" | "calendar"
this._editingSchedules  // { [entityId]: schedules[] } – Zeitplan-Puffer bis Speichern
this._modalOpen         // true wenn Add/Edit-Modal offen
```

### Zeitplan-Format
```javascript
// IHC-eigenes Format (CONF_SCHEDULES)
[{
  days: ["mon", "tue", "wed", "thu", "fri"],
  periods: [
    { start: "06:00", end: "08:00", temperature: 21.0, offset: 0 },
    { start: "17:00", end: "22:00", temperature: 22.0, offset: 0 }
  ]
}]

// HA Schedule-Format (CONF_HA_SCHEDULES) – Modus-basiert (Preset des Zimmers), KEINE Temperatur
[{
  entity: "schedule.wohnzimmer_heizung",
  mode: "comfort",                 // comfort | eco | sleep | away
  condition_entity: "person.max",  // optional
  condition_state: "home"          // optional, default "on"
}]
// IHC-Perioden haben ebenfalls `mode` (comfort/eco/sleep/away/manual); `temperature` zählt nur bei mode "manual"

// Bedingungen (seit 3.0.0, IHC-Gruppen UND HA-Einträge, Editor: _conditionEditorHtml in 08_modals.js):
{ condition_type: "entity" | "calendar" | "guest" | "holiday" | "home" | "nobody_home" | "",
  condition_entity: "binary_sensor.kids_da",  // entity/calendar
  condition_state: "on",                      // entity: mehrere mit Komma ("home,on")
  condition_keyword: "Kids",                  // calendar: Stichwort in Titel/Beschreibung
  condition_replace: true }                   // Plan-Variante: ersetzt den normalen Plan
// Ohne condition_type, aber mit condition_entity = alter Typ "entity" (abwärtskompatibel)
```

### Service-Calls (Frontend → Backend)
```javascript
// Immer über:
this._callService("service_name", { field: value, ... })
// Übersetzt zu: hass.callService("intelligent_heating_control", "service_name", data)

_callService("add_room",               { name, temp_sensor, valve_entities, ... })
_callService("update_room",            { id, schedules, ha_schedules, ... })
_callService("remove_room",            { id })
_callService("set_room_mode",          { id, mode })
_callService("boost_room",             { id, duration_minutes, temp?, cancel? })
_callService("update_global_settings", { outdoor_temp_sensor, away_temp, ... })
_callService("set_system_mode",        { mode })
_callService("reload",                 {})
```

---

## 5. Alle Konstanten (const.py)

### Globale CONF_* (Systemkonfiguration)
| Konstante | Typ | Default | Beschreibung |
|-----------|-----|---------|--------------|
| `CONF_OUTDOOR_TEMP_SENSOR` | str | – | Außentemperatursensor entity_id |
| `CONF_HEATING_CURVE` | list | DEFAULT_HEATING_CURVE | Heizkurvenpunkte (Außentemp → Zimmer-Zieltemperatur) |
| `CONF_SYSTEM_MODE` | str | "auto" | Systemmodus |
| `CONF_AWAY_TEMP` | float | 16.0 | Abwesend-Temperatur global |
| `CONF_VACATION_TEMP` | float | 14.0 | Urlaubstemperatur |
| `CONF_PRESENCE_ENTITY` | str | – | Globale Anwesenheit entity_id |
| `CONF_PRESENCE_ENTITIES` | list | – | Liste Anwesenheits-Entitäten |
| `CONF_SUMMER_MODE_ENABLED` | bool | False | Sommerautomatik |
| `CONF_SUMMER_THRESHOLD` | float | 18.0 | Sommer-Schwelle °C |
| `CONF_SHOW_PANEL` | bool | True | Frontend-Panel anzeigen |
| `CONF_FROST_PROTECTION_TEMP` | float | 7.0 | Frostschutz-Temperatur °C |
| `CONF_NIGHT_SETBACK_ENABLED` | bool | False | Nachtabsenkung aktiv |
| `CONF_NIGHT_SETBACK_OFFSET` | float | 2.0 | Nachtabsenkungs-Offset °C |
| `CONF_SUN_ENTITY` | str | "sun.sun" | Sonnen-Entität |
| `CONF_PREHEAT_MINUTES` | int | 0 | Globale Vorheizzeit (min) |
| `CONF_SOLAR_ENTITY` | str | – | Solar-Leistungssensor |
| `CONF_SOLAR_SURPLUS_THRESHOLD` | int | 1000 | Solar-Überschuss W |
| `CONF_SOLAR_BOOST_TEMP` | float | 1.0 | Boost bei Solar-Überschuss °C |
| `CONF_ENERGY_PRICE_ENTITY` | str | – | Dynamischer Strompreissensor |
| `CONF_ENERGY_PRICE_THRESHOLD` | float | 0.30 | Teuer-Schwelle €/kWh |
| `CONF_ENERGY_PRICE_ECO_OFFSET` | float | 2.0 | Eco-Abzug bei hohem Preis °C |
| `CONF_VACATION_START` | str | – | Urlaubsstart ISO-Datum |
| `CONF_VACATION_END` | str | – | Urlaubsende ISO-Datum |
| `CONF_VACATION_CALENDAR` | str | – | Kalender-Entität für Urlaub |
| `CONF_VACATION_CALENDAR_KEYWORD` | str | "urlaub" | Stichwort im Kalender |
| `CONF_VACATION_RETURN_PREHEAT_DAYS` | int | 0 | Vorheizung vor Urlaubsende (Tage) |
| `CONF_WEATHER_ENTITY` | str | – | Wetter-Entität |
| `CONF_WEATHER_COLD_THRESHOLD` | float | 0.0 | Kalt-Warnung °C |
| `CONF_WEATHER_COLD_BOOST` | float | 0.0 | Boost bei Kältewarnung °C |
| `CONF_ADAPTIVE_PREHEAT_ENABLED` | bool | True | Adaptive Vorheizung |
| `CONF_ETA_PREHEAT_ENABLED` | bool | False | ETA-basierte Vorheizung |
| `CONF_PRICE_FORECAST_ATTRIBUTE` | str | "today_prices" | Tibber-Preis-Attribut |
| `CONF_OUTDOOR_HUMIDITY_SENSOR` | str | – | Außen-Feuchtigkeitssensor |
| `CONF_GUEST_DURATION_HOURS` | int | 24 | Gäste-Modus Dauer (h) |

### Raum-CONF_* (pro Zimmer)
| Konstante | Typ | Default | Beschreibung |
|-----------|-----|---------|--------------|
| `CONF_ROOMS` | list | [] | Alle Zimmer-Konfigurationen |
| `CONF_ROOM_ID` | str | – | Interne Zimmer-ID |
| `CONF_ROOM_NAME` | str | – | Zimmername |
| `CONF_TEMP_SENSOR` | str | – | Temperatursensor entity_id |
| `CONF_VALVE_ENTITY` | str | – | Primär-Thermostat entity_id |
| `CONF_VALVE_ENTITIES` | list | – | Liste aller Thermostate/TRVs |
| `CONF_WINDOW_SENSOR` | str | – | Primär-Fenstersensor |
| `CONF_WINDOW_SENSORS` | list | – | Liste aller Fenstersensoren |
| `CONF_WINDOW_REACTION_TIME` | int | 30 | Sekunden bis Fenster-Reaktion |
| `CONF_WINDOW_CLOSE_DELAY` | int | 0 | Sekunden nach Schließen |
| `CONF_ROOM_OFFSET` | float | 0.0 | Offset zur Heizkurve °C |
| `CONF_DEADBAND` | float | 0.5 | Totband °C |
| `CONF_MIN_TEMP` | float | 5.0 | Minimale Temperatur °C |
| `CONF_MAX_TEMP` | float | 30.0 | Maximale Temperatur °C |
| `CONF_COMFORT_TEMP` | float | 21.0 | Komfort-Temperatur °C |
| `CONF_AWAY_TEMP_ROOM` | float | 16.0 | Abwesend-Temp pro Zimmer °C |
| `CONF_ABSOLUTE_MIN_TEMP` | float | 15.0 | Absoluter Boden °C |
| `CONF_ROOM_QM` | float | 0.0 | Zimmerfläche m² |
| `CONF_ROOM_PREHEAT_MINUTES` | int | -1 | Vorheizzeit (-1=global) |
| `CONF_ECO_OFFSET` | float | 3.0 | Eco-Abzug von Komfort °C |
| `CONF_SLEEP_OFFSET` | float | 4.0 | Schlaf-Abzug von Komfort °C |
| `CONF_AWAY_OFFSET` | float | 6.0 | Away-Abzug von Komfort °C |
| `CONF_ECO_MAX_TEMP` | float | 21.0 | Eco-Maximum °C |
| `CONF_SLEEP_MAX_TEMP` | float | 19.0 | Schlaf-Maximum °C |
| `CONF_AWAY_MAX_TEMP` | float | 18.0 | Away-Maximum °C |
| `CONF_HA_SCHEDULE_OFF_MODE` | str | "eco" | Fallback-Modus ohne Zeitplan |
| `CONF_SCHEDULES` | list | [] | IHC-Zeitpläne |
| `CONF_HA_SCHEDULES` | list | [] | HA Schedule-Entitäten |
| `CONF_HUMIDITY_SENSOR` | str | – | Feuchtigkeitssensor |
| `CONF_MOLD_PROTECTION_ENABLED` | bool | True | Schimmelschutz aktiv |
| `CONF_MOLD_HUMIDITY_THRESHOLD` | float | 70.0 | Schimmel-Schwelle % |
| `CONF_CO2_SENSOR` | str | – | CO₂-Sensor entity_id |
| `CONF_CO2_THRESHOLD_GOOD` | int | 800 | Gute Luft ppm |
| `CONF_CO2_THRESHOLD_BAD` | int | 1200 | Schlechte Luft ppm |
| `CONF_VENTILATION_ADVICE_ENABLED` | bool | True | Lüftungsempfehlung aktiv |
| `CONF_RADIATOR_KW` | float | 1.0 | Heizkörperleistung kW |
| `CONF_HKV_SENSOR` | str | – | HKV-Einheiten Sensor |
| `CONF_HKV_FACTOR` | float | 0.083 | kWh pro HKV-Einheit |
| `CONF_ROOM_PRESENCE_ENTITIES` | list | – | Zimmer-Anwesenheitsliste |
| `CONF_BOOST_TEMP` | float | – | Boost-Zieltemperatur °C |
| `CONF_BOOST_DEFAULT_DURATION` | int | 60 | Boost-Standarddauer (min) |
| `CONF_TEMP_CALIBRATION` | float | 0.0 | Sensor-Kalibrierungsoffset °C |
| `CONF_ECO_OFFSET` | float | 3.0 | Eco-Abzug °C |
| `CONF_ROOM_TEMP_THRESHOLD` | float | 0.0 | Heiz-Mindesttemperatur °C (0=aus, Blueprint: `input_mode_room_temperature_threshold`) |
| `CONF_ROOM_IGNORE_HEATING_PERIOD` | bool | False | Zimmer heizt immer nach Zeitplan/Modus, auch wenn die Heizperiode inaktiv ist (z.B. Bad). Sommerautomatik bleibt unberührt. |
| `CONF_COMFORT_TEMP_ENTITY` | str | – | `input_number.*` für dynamischen Komfort-Sollwert (Blueprint: `input_temperature_comfort`) |
| `CONF_ECO_TEMP_ENTITY` | str | – | `input_number.*` für dynamischen Eco-Sollwert (Blueprint: `input_temperature_eco`) |

### Globale CONF_* – Neu (Blueprint-Abgleich)
| Konstante | Typ | Default | Beschreibung |
|-----------|-----|---------|--------------|
| `CONF_HEATING_PERIOD_ENTITY` | str | – | `input_boolean.*` / `binary_sensor.*`: OFF = Heizperiode inaktiv (Blueprint: `input_mode_winter`). Optional – ohne (verfügbare) Entity greift die automatische Erkennung (siehe unten). |
| `CONF_HEATING_PERIOD_AUTO_ENABLED` | bool | True | Automatische Heizperioden-Erkennung (gleitendes Mehrtage-Mittel + Hysterese), greift nur ohne verfügbare `CONF_HEATING_PERIOD_ENTITY` |
| `CONF_HEATING_PERIOD_AUTO_LOW_TEMP` | float | 12.0 | Ø-Außentemp. °C, darunter Heizperiode automatisch aktiviert wird |
| `CONF_HEATING_PERIOD_AUTO_HIGH_TEMP` | float | 16.0 | Ø-Außentemp. °C, darüber Heizperiode automatisch deaktiviert wird |
| `CONF_HEATING_PERIOD_AUTO_DAYS` | int | 3 | Fenstergröße des gleitenden Mittels (Tage) |
| `CONF_HEATING_PERIOD_NOTIFY_ENABLED` | bool | True | Persistent-Notification statt stillem Sperren, wenn ein Zimmer bei inaktiver Heizperiode eigentlich heizen würde |
| `CONF_MIN_FLOW_ROOM` | str | "" | Durchfluss-Zimmer (room_id) für Wärmepumpen/Mindestdurchfluss, Beta |
| `CONF_PRESENCE_AWAY_DELAY_MINUTES` | int | 0 | Minuten Verzögerung vor Auto-Away (Blueprint: `input_presence_reaction_off_time`) |

### Systemmodi (`SYSTEM_MODES`)
`auto` | `heat` | `off` | `away` | `vacation` | `guest`

### Zimmermodi (`ROOM_MODES`)
`auto` | `comfort` | `eco` | `sleep` | `away` | `off` | `manual`

### Controller-Modus
Es gibt seit v2.0.0 nur noch einen Modus: direkte TRV-Steuerung. Es gibt kein `CONF_CONTROLLER_MODE`
mehr und keine Fallunterscheidung im Code – die frühere Auswahl zwischen `switch`/`trv`/`hg` wurde
komplett entfernt (siehe Kapitel 1).

---

## 6. Services (services.yaml)

### `add_room`
Neues Zimmer hinzufügen.
```
name (required), temp_sensor, valve_entity, window_sensor,
room_offset, comfort_temp, eco_temp, sleep_temp, deadband
```

### `remove_room`
```
id (required)
```

### `update_room`
Bestehendes Zimmer aktualisieren – alle Felder optional außer `id`.
```
id (required), temp_sensor, valve_entity, valve_entities, window_sensor, window_sensors,
comfort_temp, eco_offset, eco_max_temp, sleep_offset, sleep_max_temp, away_offset, away_max_temp,
room_offset, deadband, ha_schedule_off_mode, schedules, ha_schedules,
humidity_sensor, mold_protection_enabled, co2_sensor, radiator_kw,
hkv_sensor, hkv_factor, room_presence_entities, boost_temp, boost_default_duration
```

### `set_room_mode`
```
id (required), mode (required): auto|comfort|eco|sleep|away|off|manual
```

### `set_system_mode`
```
mode (required): auto|heat|off|away|vacation|guest
```

### `boost_room`
```
id (required), duration_minutes (default:60), cancel (bool, default:false)
```

### `update_global_settings`
```
away_temp, vacation_temp, frost_protection_temp, summer_mode_enabled, summer_threshold,
night_setback_enabled, night_setback_offset, preheat_minutes
```

### `reload`
Integration neu laden (keine Parameter).

---

## 7. Git-Workflow

Der Branch wird pro Session vorgegeben und beginnt immer mit `claude/`. Push scheitert mit
HTTP 403, wenn der Branchname falsch ist. Im Folgenden steht `<branch>` für diesen Namen.

```bash
# Auf korrekten Branch wechseln / erstellen
git checkout <branch>
# oder erstellen falls nötig:
git checkout -b <branch>

# Commiten
git add custom_components/intelligent_heating_control/DATEI.py
git commit -m "fix: beschreibung der änderung"

# Pushen (IMMER so, nie abkürzen)
git push -u origin <branch>
```

**Niemals auf `main` pushen.**

### Korrekte Pfade
- Arbeitsverzeichnis: `/home/user/intelligent-heating-control/` (KEIN doppeltes `l` am Ende!)
- Integration: `custom_components/intelligent_heating_control/`

---

## 8. Pflicht-Checks vor jedem Commit

```bash
cd /home/user/intelligent-heating-control

# 1. Python-Syntax prüfen
python3 -m py_compile custom_components/intelligent_heating_control/const.py && echo OK
python3 -m py_compile custom_components/intelligent_heating_control/coordinator.py && echo OK
python3 -m py_compile custom_components/intelligent_heating_control/config_flow.py && echo OK
python3 -m py_compile custom_components/intelligent_heating_control/climate.py && echo OK

# 2. Keine verwaisten Importe (Beispiel: nach Löschen einer Konstante)
grep -rn "CONF_XYZ" custom_components/ --include="*.py"
# → muss leer sein

# 3. Keine querySelector-Referenzen auf gelöschte HTML-Elemente
grep -n "querySelector.*#element-id" custom_components/intelligent_heating_control/frontend/ihc-panel.js

# 4. Diff lesen
git diff --stat
```

---

## 9. Bug-Analyse: Woher kamen die Bugs?

Alle Bugs hatten **ein einziges Muster**: Eine Änderung wurde an Stelle A gemacht,
aber die abhängige Stelle B wurde vergessen.

| Bug | Ursache |
|-----|---------|
| `CONF_WINDOW_OPEN_TEMP` Import-Crash HA | In `const.py` gelöscht, `coordinator.py` importierte es noch |
| `enable-heating-switch` JS-Fehler | HTML-Element entfernt, `querySelector` im save-handler blieb |
| Zeitpläne/Kalender Switch-Case blieb | Tab aus HTML entfernt, `case` in `_renderTabContent()` blieb |
| Add-Room fehlte CO₂ + Presence-Feld | Felder im Edit-Modal ergänzt, Add-Modal nie synchronisiert |
| `<select>` hatte Klasse `form-input` | Aus `<input>`-Template kopiert ohne Klasse anzupassen |
| Float statt Int für Reaktionszeiten | Frontend: `parseFloat()`, Backend: `int()` – nie abgeglichen |
| TRV-Sensor-Felder nie konfigurierbar | In const.py+coordinator.py implementiert, config_flow+Frontend vergessen |
| `CONF_ROOM_PRESENCE_ENTITIES` nur halb | In __init__.py handle_add_room, aber nicht in config_flow-Schema |
| `CONF_BOOST_TEMP` im Add-Modal fehlend | Im Edit-Modal ergänzt, Add-Modal nie synchronisiert (klassischer Sync-Bug) |
| `"update_global_settings"` Magic String | Service-Name als Hardstring statt Konstante in const.py |
| sysmode-Buttons Dashboard kein Handler | `#hero-set-mode`/`#hero-system-mode` Elemente existierten nicht mehr; querySelectorAll + data-sysmode nötig |
| 4 Services fehlten in services.yaml | Im __init__.py registriert, aber nie in services.yaml dokumentiert → unsichtbar in HA |
| strings.json fehlte | HA lädt ConfigFlow-Übersetzungen aus strings.json (Pflicht), Datei = Kopie von translations/en.json |
| icon.png falsche Größe (359×354) | HACS erwartet exakt 256×256px; Pillow-Resize nötig |

---

## 10. Checklisten nach Änderungstyp

### Wenn eine Konstante aus `const.py` gelöscht oder umbenannt wird

```bash
# PFLICHT vor dem Löschen: alle Referenzen suchen
grep -rn "CONF_XYZ\|DEFAULT_XYZ" custom_components/ --include="*.py"
```

Alle gefundenen Stellen müssen **im gleichen Commit** bereinigt werden:
- [ ] `const.py` – Definition entfernt
- [ ] `coordinator.py` – Import + alle Verwendungen entfernt
- [ ] `config_flow.py` – Import + Formular + save-handler bereinigt
- [ ] `climate.py` – Import + `extra_state_attributes` bereinigt

### Wenn eine Konstante in `const.py` neu hinzugefügt wird

- [ ] `const.py` – Definition mit `CONF_` und `DEFAULT_` Wert
- [ ] `config_flow.py` – Import, im Formular anzeigen, im save-handler `int()`/`float()`/`str()` speichern
- [ ] `climate.py` – Import, in `extra_state_attributes` zurückgeben mit korrektem Fallback-Typ
- [ ] `coordinator.py` – Import, in der Logik verwenden

### Wenn eine neue Zimmer-Konstante hinzugefügt wird (KRITISCH: 5+2 Stellen!)

Zimmer-Felder existieren an diesen Stellen – alle müssen synchron sein:

```
const.py → coordinator.py → climate.py → __init__.py (_build_room_config, genutzt von add_room + add_rooms)
                                        → config_flow.py (Add-Schema + Edit-Schema)
                                        → src/04_tab_rooms.js (Zimmer-Detail ⚙️ Einstellungen: HTML + save-handler)
```

> **Seit 2.6.0:** Der Add-Room-Dialog (`_showAddRoomModal`) ist ein **bewusst minimaler Schnellstart**
> (Name, Thermostate, Thermometer, Fenster, Wohlfühltemperatur) – neue Felder kommen dort NICHT
> hinein, alles hat Backend-Defaults. Neue Felder gehören ins Zimmer-Detail. Ist ein Feld nur für
> Bastler interessant: dessen `<details>`/`settings-item` bekommt die Klasse `expert-only`
> (siehe "Einfach/Experte" unten).

Checkliste:
- [ ] `const.py` – `CONF_*` + `DEFAULT_*` Definition
- [ ] `coordinator.py` – Import + Verwendung in Logik
- [ ] `climate.py` – Import + in `extra_state_attributes` mit korrektem Fallback
- [ ] `__init__.py` – in `_build_room_config()` aus `data.get(...)` mit Typ-Konvertierung
- [ ] `config_flow.py` Add-Room schema – Feld mit `vol.Optional()` + `selector.selector()`
- [ ] `config_flow.py` Add-Room save-handler – Feld in `new_room` dict mit Typ-Konvertierung
- [ ] `config_flow.py` Edit-Room schema – Feld mit `vol.Optional(default=room.get(...))` + selector
- [ ] `src/04_tab_rooms.js` Zimmer-Detail – Eingabefeld mit Vorbelegung aus `room.*` + save-handler
- [ ] `src/02_utils.js` `_getRoomData()` – Attribut ins room-Objekt mappen
- [ ] Einsteigerrelevant? Sonst `expert-only`. Ändert es, was IHC automatisch tut? Dann
      `_renderRoomCapabilities()` (02_utils.js) anpassen

> **Hinweis:** Edit-Room in config_flow braucht keinen eigenen save-handler – `{**room, **user_input}` merged automatisch. Aber das Schema muss das Feld enthalten, sonst wird es nie geändert.

### Wenn ein neuer Service hinzugefügt wird

Magic Strings sind Bug-Quellen. Immer:
- [ ] `const.py` – `SERVICE_XYZ: Final = "xyz_service_name"` definieren
- [ ] `__init__.py` – `SERVICE_XYZ` importieren und bei `hass.services.async_register()` verwenden
- [ ] Kein Hardstring `"xyz_service_name"` irgendwo im Code

### Wenn ein HTML-Element im Frontend entfernt oder umbenannt wird

Für jede entfernte `id="foo"`:
- [ ] Suche alle `querySelector("#foo")` und `#foo` im JS → entfernen oder anpassen
- [ ] Prüfe ob Event-Listener (`addEventListener`) für dieses Element existieren → entfernen

```bash
grep -n "foo" custom_components/intelligent_heating_control/frontend/ihc-panel.js
```

### Wenn ein Tab aus der Tab-Bar entfernt wird

Beide Stellen sind immer gemeinsam zu ändern:
- [ ] HTML: `<div class="tab" data-tab="xyz">` entfernen
- [ ] JS: `case "xyz": this._renderXyz(content); break;` in `_renderTabContent()` entfernen
- [ ] JS: Auto-Refresh-Timer prüfen (suche nach `this._activeTab === "xyz"`)

### UX-Grundsätze (seit 2.6.0) – "für jeden: wenig bis alle Sensoren, Laie bis Bastler"

- **Alles Optionale braucht einen automatischen Fallback** und einen Satz, der ihn erklärt:
  kein Raumthermometer → TRV-Temperatur; kein Fensterkontakt → Temperatursturz-Erkennung
  (Standard an); kein Außensensor → Wetter-Entität (automatisch erste `weather.*`); keine
  Wetter-Entität konfiguriert → erste vorhandene. Neue Features folgen demselben Muster.
- **Einfach/Experte:** Umschalter oben rechts (`_uiMode()`, localStorage `ihc_ui_mode`, Standard
  "einfach"). CSS `:host(.ui-simple) .expert-only:not(.in-use)` blendet aus; ein `expert-only`-
  Bereich, der mit `open`-Attribut gerendert wird (= schon konfiguriert), bleibt sichtbar
  (MutationObserver in 09_main.js setzt `.in-use`). Tabs "Analyse"/"Heizkurve" sind expert-only.
- **Sprache:** Laien-Begriffe in der Oberfläche ("Wohlfühltemperatur", "Heizt gerade",
  "Fensterkontakt"), Fachbegriffe (TRV, Hysterese, Deadband) nur im Expertenbereich.
- **Erklärende Karten:** "🤖 Was IHC automatisch macht" (Einstellungen) und "🧭 Was IHC in diesem
  Zimmer nutzt" (Zimmer-Detail) – beide zeigen ✓ / automatisch / 💡 Tipp.
- **Einstellungen-Tab (seit 3.0.0, `05_tab_settings.js`):** Bereiche `<section class="set-section">`
  (Grundlagen, Heizsaison, Alltag, Komfort, Sparen & Energie, Technik, Sicherung) mit Karten
  `<details class="ihc-card set-card" id="card-…">`, jede mit Untertitel (`.ihc-card-sub`) und genau
  einem `.card-save`-Knopf. Neue globale Einstellung = Feld in die passende Karte + Schlüssel im
  Handler dieser Karte. Handler lesen Zahlen nur über `form().n(sel, {int, empty})` (prüft min/max
  des Inputs, markiert rot, speichert dann nichts) und melden über
  `this._settingsSaved(btn, await this._callService(...), "✓ … gespeichert")` – `_callService`
  gibt `false` zurück, wenn der Dienst fehlschlug. Reine Anzeige-Schalter (localStorage) tragen
  `data-instant`, damit sie die Karte nicht als ungespeichert markieren. Das Backend nimmt nur
  Schlüssel aus `global_setting_keys` (`__init__.py`) an – `tests/test_frontend_sync.py` prüft beides.
- **Backup:** `export_config` liefert mit `return_response` die Sicherung (`coordinator.build_backup()`),
  `import_config` spielt sie in EINEM Options-Update ein (`async_import_backup`, alte Panel-Sicherungen
  werden umgerechnet). Nie wieder Zimmer einzeln löschen/anlegen.
- **Raumtemperatur-Kurve (seit 3.0.0, `07_tab_curve.js`):** bearbeitet als Zuschlag in K um den
  Bezugspunkt `CURVE_REFERENCE_OUTDOOR` (10 °C = 0) – daneben eine bearbeitbare °C-Spalte für ein
  Beispiel-Zimmer (Wohlfühltemperatur + Zuschlag, localStorage `ihc_curve_room`), beide Spalten
  laufen synchron; gespeichert wird nur aus der K-Spalte. Gespeichert weiterhin als absolute Punkte
  (Höhe des alten Werts bei 10 °C bleibt). Ohne gespeicherte Kurve gilt
  `DEFAULT_HEATING_CURVE_FLAT` (`coordinator._rebuild_from_config`); eine unveränderte alte
  Standardkurve ersetzt EINMALIG die Config-Entry-Migration 1.1 → 1.2 (`async_migrate_entry` in
  `__init__.py`, `MINOR_VERSION` im ConfigFlow, seit dem Update-Assistenten 3) – nie bei jedem Laden vergleichen, sonst
  verliert ein Nutzer die alte Form, wenn er sie bewusst speichert. Der Kurven-Sensor liefert die
  wirksame Kurve (`heating_curve_points()`).
- **Update-Assistent (seit 3.0.0):** Config-Entry-Migration 1.2 → 1.3 (`async_migrate_entry`)
  legt bei Installationen mit Zimmern `upgrade_notice` = `{version, old_curve, dismissed}` in die
  Options – `old_curve` ist die Kurve VOR der 1.1→1.2-Ersetzung (ohne gespeicherte Kurve die alte
  Standardkurve). `room_logic.build_upgrade_report()` (Dienst `upgrade_report`, nur Antwort)
  rechnet „bisher“ mit der alten Formel (Kurvenwert = Komfort), „ab jetzt“ mit der neuen; das
  Panel (`_showUpgradeAssistant` in 08_modals.js) öffnet sich bei `upgrade_notice_pending` einmal
  pro Seitenaufruf für Admins. `build_backup` lässt den Hinweis weg, `async_import_backup` behält
  den eigenen. Eine weitere Verhaltensänderung, die Nutzer nach dem Update sehen sollen, gehört in
  diesen Bericht (neues Feld + Zeile im Dialog), nicht in einen zweiten Dialog.
- **Anlage einrichten (seit 3.0.0):** `_showSetupWizard()` (08_modals.js, Knopf `#open-setup-wizard`
  in der Karte „Meine Heizung“) fragt nur VORHANDENE Einstellungen ab: `heating_system`,
  `design_flow_temp` (0 = automatisch, Vorschlag aus dem Sensor-Attribut `design_flow_defaults` =
  `heat_output.HEATING_SYSTEMS[…]["flow"]`), `flow_temp_sensor`, `boiler_switch_entity`,
  `flow_control_*` und pro Zimmer `heating_type`/erster `floor_actuators`-Eintrag (weitere
  Stellantriebe bleiben). Gespeichert wird mit EINEM `update_global_settings` + `update_room` nur für
  geänderte Zimmer. Neue Anlagen-Einstellung, die Einsteiger brauchen = Schritt/Feld hier ergänzen
  (Payload-Szenario in `tests_ha/test_setup_wizard.py`), keinen zweiten Assistenten bauen.
- **Wochenplan-Anzeige (seit 3.0.0):** `_roomPlanGrid(room, sim)` (04_tab_rooms.js) ist die
  einzige Stelle im Panel, die Stufe 16–18 der Prioritätenkette nachbildet (HA-Zeitpläne ersetzen
  den IHC-Plan, Plan-Varianten, Nacht-Zeiträume, „Außerhalb der Heizzeiten“, Tag ohne Plan =
  Wohlfühltemperatur). Zimmer-Wochenansicht und „Wochenplan aller Zimmer“ zeichnen daraus; ändert
  sich die Regel in `room_logic._calculate_target_temp`, dann auch dort. `sim` = „Was wäre wenn“
  (`_conditionKey`/`_conditionMet(entry, sim)` in 08_modals.js).
- **Hinweise aufs Handy (seit 3.0.0):** Jeder Hinweis an den Nutzer läuft über
  `coordinator._notify(key, title, message)` / `_dismiss(key)` (Glocke + Push), nie direkt über
  `persistent_notification`. Die Push-Art leitet `push.kind_of()` aus dem Präfix des Keys ab
  (`push._PREFIXES`) – eine neue Hinweis-Art braucht dort ein Präfix, in `push.KINDS` einen
  Namen und in `05_tab_settings.js` (`PUSH_KINDS`) eine Zeile. Knöpfe: `push.actions_for()`,
  ausgeführt in `coordinator._on_push_action()` (Event `mobile_app_notification_action`,
  Aktions-ID `IHC_<VERB>__<room_id>`, Zimmer wird geprüft). Ruhezeit/„nur zu Hause“ hält
  `_push_tick()` nach; ein schon gemeldeter Hinweis wird nur aktualisiert (kein neues Klingeln).
- **Import-Prüfung:** `import_config` prüft vor dem Einspielen (`_backup_problem` in `__init__.py`):
  Listen-/Objekt-Felder eines Zimmers müssen Listen/Objekte sein, Zahlen Zahlen (auch als Text),
  Zeitpläne/Kurve/Gruppen ihre Struktur haben. Text-/Ja-Nein-Felder bleiben großzügig (ältere
  Versionen speicherten dort andere Formen).
- **`this._tr(text)`** übersetzt nur bei nicht-deutscher Oberfläche (für `confirm()`-Texte usw.);
  neue Texte trotzdem in `frontend/i18n/en.py` eintragen.
- **Auto-Erkennung:** `_discoverRooms()` (02_utils.js) gruppiert climate/Temperatur/Feuchte/Fenster
  nach HA-Bereich (Entity-Bereich, sonst Geräte-Bereich), überspringt Diagnose-/versteckte
  Entitäten und den eingebauten Sensor des Thermostats. Angelegt wird über `add_rooms`
  (EIN Options-Update = ein Reload).

### Typen zwischen Frontend und Backend

| Python-Typ | Frontend → Backend | Backend → Frontend |
|------------|--------------------|--------------------|
| `int` | `parseInt(val, 10)` | `?? 0` |
| `float` | `parseFloat(val)` | `?? 0.0` |
| `bool` | `val === "true"` | `!== false` |
| `str` | `.value.trim()` | `\|\| ""` |
| `list` | `.split(",").map(s=>s.trim()).filter(Boolean)` | `\|\| []` |

**Niemals** `parseFloat()` für Werte die Backend als `int` erwartet (Sekunden, Minuten, ppm).

### Wenn ein neues Release gemacht wird (Versionsnummer bumpen)

Die Versionsnummer steht an **sechs** Stellen – alle müssen synchron sein (gleiches "Stelle A
geändert, Stelle B vergessen"-Muster wie bei Kapitel 9, schon einmal passiert: README/ROADMAP/
Dashboard-Topbar blieben bei 2.1.0 hängen während `manifest.json` schon 2.1.1 war):

- [ ] `custom_components/intelligent_heating_control/manifest.json` – `"version"`
- [ ] `CLAUDE.md` – Kapitel 1, `**Version:**`-Zeile (diese Datei hier)
- [ ] `README.md` – Satz "Aktuell ist Version X stabil und HACS-kompatibel" (ganz unten) **und**
      das Versions-Badge ganz oben (`img.shields.io/badge/Version-X-green.svg`)
- [ ] `ROADMAP.md` – "Aktueller Stand des Codes: **X**"
- [ ] `custom_components/intelligent_heating_control/__init__.py` – `js_url` Cache-Busting-Query
      (`ihc-panel.js?v=X`) – **funktional wichtig, nicht nur kosmetisch**: ohne Bump liefert der
      Browser u. U. die alte, gecachte `ihc-panel.js` weiter aus
- [ ] `custom_components/intelligent_heating_control/frontend/src/09_main.js` – `topbar-version`
      Span (Quelle!) + danach `python3 frontend/build.py` ausführen, damit `ihc-panel.js`
      (kompiliert, nie von Hand editieren) den neuen Stand übernimmt
- [ ] `CHANGELOG.md` – neuer `## [X.Y.Z] - Datum` Abschnitt (siehe bestehende Einträge als Vorlage)

```bash
# Schnell-Check nach dem Bumpen: alte Versionsnummer darf nirgends mehr auftauchen
# (CHANGELOG.md und historische Hinweise wie "Klarstellung nach 2.1.0" in Kapitel 1 ausgenommen –
# die beziehen sich bewusst auf eine bestimmte vergangene Version, nicht den aktuellen Stand)
grep -rn "2\.1\.0" --include="*.md" --include="*.js" --include="*.json" --include="*.py" .
```

---

## 11a. Frühe Roadmap (historisch, Stand bis 1.2 – aktueller Stand unter „11. … (aktualisiert)“)

### Implementiert (✅)
- Zeitpläne und Kalender als Zimmer-Sub-Tabs statt globale Tabs
- TRV-Modus sichtbar in Einstellungen (Hardware & Steuerung)
- Hysterese und Timing sichtbar (Heizungsregelung & Hysterese, standardmäßig offen)
- Add-Room Modal: CO₂-Sensor und Presence-Entitäten Felder ergänzt
- Schimmelschutz-Select: CSS-Klasse auf `form-select` korrigiert
- HA-Startup-Crash (CONF_WINDOW_OPEN_TEMP) behoben
- icon.png auf 256×256px skaliert (HACS-Pflicht), strings.json erstellt (HA-Pflichtdatei)
- CLAUDE.md als vollständiges Onboarding-Dokument
- TRV-Sensor-Felder (trv_temp_weight, trv_temp_offset, trv_valve_demand, trv_min_send_interval) in config_flow + Add-Room Modal ergänzt
- CONF_ROOM_PRESENCE_ENTITIES in config_flow Add/Edit-Room Schema ergänzt
- CONF_BOOST_TEMP in config_flow Add-Room Schema + Add-Room Modal ergänzt
- SERVICE_UPDATE_GLOBAL_SETTINGS als Konstante in const.py + __init__.py (kein Magic String mehr)
- TRV-Setpoint-Quantisierung auf 0.5°C-Schritte (Akkusparmodus, TRV_SETPOINT_STEP)
- Startup-Gnadenfrist für Zigbee/Z-Wave-Sensoren (CONF_STARTUP_GRACE_SECONDS, Standard 60s)
- Event-getriebene Fenstererkennung via async_track_state_change_event (kein 60s Delay mehr)
- Sofortige Fenstererkennung bei Modus-Wechsel (OFF→AUTO) via _prefill_window_states()
- Code-Audit: 7 Bugs behoben (hardcoded Strings, timezone-Import, Window-Listener-Unsub-Bug,
  fehlende Felder im config_flow-Schema, trv_valve_demand Typ-Inkonsistenz, CONF_BOOST_TEMP float())
- services.yaml: 4 fehlende Services ergänzt (export_config, activate_guest_mode, deactivate_guest_mode, reset_stats)
- sysmode-pill Buttons im Dashboard repariert (querySelector → querySelectorAll + data-sysmode)
- TRV-first Berechnung: Im TRV-Modus wird die Ventilposition als primäres Anforderungssignal
  verwendet (60% Ventil + 40% Temperaturdelta), auto-aktiviert ohne CONF_TRV_VALVE_DEMAND Flag.
  Laufzeitmessung nutzt ebenfalls Ventilposition > 8% statt berechnete Anforderung → reaktionsschneller

---

## 13. TRV-Architektur (Wichtig für alle zukünftigen Sessions)

### Warum Ventilposition statt Raumsensor?

| Signal | Reaktionszeit | Genauigkeit für Anforderung | Verfügbarkeit |
|--------|--------------|----------------------------|---------------|
| Raumsensor (Luft) | 15–30 min | gut für Komfort, träge für Regelung | optional |
| TRV current_temperature | 5–15 min | am Heizkörper = leicht wärmer als Raum | wenn TRV vorhanden |
| TRV Ventilposition | sofort | direktes Signal: TRV-eigener Controller hat entschieden | wenn TRV unterstützt |

**Fazit:** Die Ventilposition ist das beste Anforderungssignal in TRV-Modus, weil der TRV-interne Controller bereits eine eigene Regelung macht und das Ergebnis (Ventil auf/zu) direkt ausgibt.

### Attribut-Namen für Ventilposition (verschiedene TRVs)
```python
vp = attrs.get("valve_position") or attrs.get("position") or attrs.get("pi_heating_demand")
```
- Zigbee2MQTT TRVs: `valve_position` (0–100)
- Z-Wave TRVs: `position` (0–100)
- Eurotronic/Spirit: `pi_heating_demand` (0–100)

### Blending-Logik (trv_controller.py `_apply_trv_valve_demand`)
```
demand = temp_demand * 0.40 + valve_position * 0.60
```
Wird unbedingt angewendet (kein Modus-Flag mehr nötig – TRV ist der einzige Modus).

### Temperatur-Blending (`_blend_trv_temp`)
```
trv_temp_weight = 0 (default):  Raumsensor primär, TRV-Temp nur Fallback wenn kein Raumsensor
trv_temp_weight > 0:             Blended = room * (1-w) + (trv_avg + offset) * w
trv_temp_offset (default 0):     Kalibrierung: TRV sitzt am Heizkörper → oft leicht wärmer
                                  Negativer Offset (z.B. -2.0) kompensiert Nahwärme
```

### Laufzeitmessung (energy_manager.py `_trv_room_is_heating`)
Da es keinen zentralen Kessel mehr gibt, ist "heizt gerade" rein TRV-signalbasiert (gleiche
Priorität wie `climate.py` hvac_action): Ventilposition > 8 % → TRV meldet `hvac_action=="heating"`
→ berechnete Anforderung > 0 → Fallback: Raumtemp < Zieltemp. Wird global (`heating_active`,
d.h. "irgendein Zimmer heizt") und pro Zimmer (`get_room_runtime_today_minutes`) verwendet.

### Wo TRV-Daten im room_data dict landen
Nach `_async_update_data()` enthält jedes room_data-Entry:
```python
"trv_raw_temp":    float | None   # Rohtemperatur vom TRV (ohne Offset)
"trv_humidity":    float | None   # Luftfeuchtigkeit aus TRV-Attributen
"trv_avg_valve":   float | None   # Ventilöffnung 0-100%
"trv_any_heating": bool           # True wenn hvac_action == "heating" bei irgendeinem TRV
```

---

### Geplant / Roadmap
- 1.1: Temperaturverlauf 7 Tage (168h Snapshots)
- 1.2: Urlaubs-Assistent (Datumsbereich, Kalender-Keyword)
- 1.3: Solarüberschuss-Integration, Energiepreisoptimierung
- 1.4: ETA-basierte Vorheizung
- 1.5: Tibber-Forecast
- 2.0: TRV-only (Switch-Modus entfernt), Wettervorhersage-Integration, Gäste-Modus erweitert
- 2.1: Passive Solar Heating / Rollosteuerung (siehe Notizen unten)

---

### Notizen: 2.1 – Passive Solar Heating via Rollosteuerung

**Idee (analog zu Loxone "Passive Cooling/Heating via Blinds"):**
Bevor die Heizung morgens anläuft → Rolladen hochfahren damit Sonnenwärme den Raum vorwärmt.
Im Sommer umgekehrt: Rolladen runterfahren um Aufheizung durch Sonne zu verhindern.
Sehr energieeffizient, weil kostenlose Solarenergie genutzt wird bevor der Kessel anspringt.

**Benötigte Daten (alle schon in HA vorhanden oder einfach konfigurierbar):**
- `cover.*` Entitäten – die Rolladen/Jalousien des Zimmers (neu: `CONF_COVER_ENTITIES` pro Zimmer)
- `sun.sun` – Sonnenazimut + Elevation (schon als `CONF_SUN_ENTITY` vorhanden)
- Fensterausrichtung pro Zimmer – z.B. `CONF_WINDOW_ORIENTATION`: `"S"` / `"SW"` / `"W"` etc.
  → Damit IHC weiß ob die Sonne gerade auf dieses Fenster scheint
- Außentemperatur – schon vorhanden (`CONF_OUTDOOR_TEMP_SENSOR`)
- Optional: Wolkenbedeckungsgrad aus `CONF_WEATHER_ENTITY` (weather.state)

**Logik (Entwurf):**

```
Passive Heizen (Winter/Herbst):
  WENN Raum hat Heizanforderung
  UND sun.elevation > CONF_SOLAR_MIN_ELEVATION (z.B. 10°)
  UND Sonne trifft auf Fensterausrichtung (Azimut-Check ±60°)
  UND Außentemp > CONF_SOLAR_HEAT_MIN_OUTDOOR (z.B. 5°C) – lohnt sich nicht bei <5°C
  UND Wetter nicht stark bewölkt (optional)
  DANN: Rolladen öffnen BEVOR Heizung einschaltet
        → Heizung erst zuschalten wenn Raumtemp trotzdem nicht steigt (nach X min)

Passive Kühlen/Beschatten (ganzjährig, nicht an Sommerautomatik gekoppelt – bewusst analog zu
Loxones "Passive Cooling/Heating via Blinds": die Entscheidung hängt am aktuellen Komfort-Zustand
des Raums, nicht am Kalenderdatum. Ein sonniges Fenster an einem kalten Wintertag, dessen Raum
bereits am Sollwert ist, würde durch weitere Sonneneinstrahlung unnötig überhitzen – genau das
soll die Beschattung auch dann verhindern. Kein "cool"-Systemmodus seit v2.0.0 – TRVs kühlen nicht
aktiv, das hier ist reine Beschattung zur Vermeidung von Aufheizung, kein Kühlbetrieb):
  WENN sun.elevation > CONF_SOLAR_MIN_ELEVATION
  UND Sonne trifft auf Fensterausrichtung
  UND Raumtemp > comfort_temp - CONF_SOLAR_SHADE_OFFSET (z.B. 1°C darunter vorsorglich)
  DANN: Rolladen schließen (Position z.B. 20% = Lichteinfall aber kein direktes Sonnenlicht)

Nachts / keine Sonne:
  → Normale IHC-Heizlogik, Rolladen nicht von IHC gesteuert
```

**Neue Konstanten (pro Zimmer):**
| Konstante | Typ | Default | Beschreibung |
|-----------|-----|---------|--------------|
| `CONF_COVER_ENTITIES` | list | [] | Rolladen-Entitäten des Zimmers |
| `CONF_WINDOW_ORIENTATION` | str | "" | Fensterausrichtung: N/NE/E/SE/S/SW/W/NW |
| `CONF_SOLAR_PASSIVE_HEAT` | bool | False | Passive Solarheizung aktiviert |
| `CONF_SOLAR_PASSIVE_COOL` | bool | False | Passive Solarkühlung aktiviert |
| `CONF_SOLAR_MIN_ELEVATION` | float | 10.0 | Min. Sonnenhöhe für Aktivierung (°) |
| `CONF_SOLAR_SHADE_POSITION` | int | 20 | Rolladen-Position bei Beschattung (%) |
| `CONF_SOLAR_HEAT_MIN_OUTDOOR` | float | 5.0 | Min. Außentemp für passives Heizen (°C) |
| `CONF_SOLAR_HEAT_DELAY_MIN` | int | 15 | Minuten warten bevor Heizung als Fallback |

**Azimut-Check (Fensterausrichtung → Sonnenstand):**
```python
ORIENTATION_AZIMUTHS = {
    "N": 0, "NE": 45, "E": 90, "SE": 135,
    "S": 180, "SW": 225, "W": 270, "NW": 315
}
sun_azimuth = hass.states.get("sun.sun").attributes["azimuth"]
window_azimuth = ORIENTATION_AZIMUTHS[orientation]
delta = abs((sun_azimuth - window_azimuth + 180) % 360 - 180)
sun_hits_window = delta <= 60  # ±60° Toleranz
```

**HA Service für Rolladen:**
```python
await hass.services.async_call("cover", "set_cover_position",
    {"entity_id": cover_entity, "position": position})
```

**Wichtige Implementierungshinweise:**
- Rolladen-Steuerung NUR wenn `CONF_SOLAR_PASSIVE_HEAT/COOL` aktiv → opt-in
- Zustand merken: `_cover_managed_by_ihc: Dict[str, bool]` → nur IHC-gesteuerte zurücksetzen
- Bei Fenster öffnen (Fenstersensor ON) → Rolladen NICHT steuern (würde herausfall erzeugen)
- Beim Deaktivieren des Features oder HA-Neustart: Rolladen NICHT automatisch bewegen
- Frontend: neuer Sub-Tab "Rolladen" im Zimmer-Detail oder in Einstellungen
- Priorität: Fensteroffenerkennung > Rollosteuerung > Heizanforderung

---

## 12. Schnellstart für neuen Claude-Context

Falls du diesen Chat frisch öffnest ohne Verlauf, tue folgendes:

```bash
# 1. Ins Projekt wechseln
cd /home/user/intelligent-heating-control

# 2. Auf den für diese Session vorgegebenen Branch wechseln
git checkout <branch>

# 3. Aktuellen Status sehen
git status
git log --oneline -10

# 4. Python-Syntax aller Backend-Dateien prüfen
for f in const.py coordinator.py config_flow.py climate.py; do
  python3 -m py_compile custom_components/intelligent_heating_control/$f && echo "✓ $f"
done

# 5. Frontend-Datei lesen wenn nötig
# Read: custom_components/intelligent_heating_control/frontend/ihc-panel.js
```

**Dann diese CLAUDE.md lesen und Aufgaben aus dem letzten Chat-Kontext übernehmen.**

---

## 14. Architektur-Vision (ARCHIVIERT – seit v2.0.0 nicht mehr aktuell)

> **Diese Kapitel (14 und 15) sind historisch.** Sie beschrieben eine geplante Drei-Modi-Architektur
> (Heizungsschalter / TRV / Wärmeerzeuger). Seit v2.0.0 unterstützt IHC nur noch direkte
> TRV-Steuerung – der Heizungsschalter-Modus wurde entfernt und der nie gebaute
> Wärmeerzeuger-Modus (Heizkreise, Pufferspeicher, Mischventile, KNX, Wärmepumpen-COP-Optimierung)
> wurde aus der Roadmap gestrichen. Der ursprüngliche Inhalt ist über die Git-Historie dieser Datei
> abrufbar, falls die Konzepte für ein zukünftiges Multi-Heizkreis-Feature wieder relevant werden.

---

## 11. Bekannte offene Punkte / Roadmap (aktualisiert)

### Implementiert (✅) – Release 1.9.0 (2026-04-12)
- **Fenster-Kaskade:** Wenn ein Zimmer zu lange lüftet, senken konfigurierbare Nachbarräume automatisch ab
  - Pro Zimmer: Ziel-Räume, Verzögerung (min), Absenkung (°C) konfigurierbar
  - Dashboard: Kaskade-Alert-Chips mit Countdown und Quell-Raum-Anzeige
  - TRV-Modus: Kaskade wirkt direkt auf TRV-Sollwert; höchster Offset bei mehreren Quellen gewinnt
  - `window_open_minutes`, `window_cascade_active/offset/source` in climate-Attributen
- **Optimum Start – Lernkurve nach Außentemperatur:**
  - IHC misst Aufheizzeiten getrennt nach Außentemperatur-Bucket (z.B. −5°C, 0°C, +5°C, …)
  - `warmup_curve` in climate-Attributen; sichtbar im Verlauf-Tab als Kurve mit Datenpunkten
  - `avg_warmup_minutes` (flat, ohne Außensensor) erstmals korrekt im Frontend sichtbar
- **Thermische Masse:** IHC lernt die Abkühlrate pro Zimmer (°C/h bei Δ innen/außen)
  - Genutzt für präzisere Vorheiz-Zeitschätzung; `avg_cooling_rate` in climate-Attributen
- **Fenster-Restore-Modus:** Temperatur nach Fenster schließen wahlweise aus Zeitplan oder vom Wert vor dem Öffnen wiederherstellen
- **Sommermodus – Externer Schalter:** `CONF_SUMMER_MODE_ENTITY` (input_boolean / binary_sensor) überschreibt Temperatur-Automatik
- **Kälteprognose-Frühstart:** Wenn Wetterprognose heute Nacht kalt → Sommerautomatik deaktiviert, Heizung startet X Stunden früher
- **Mehrere Komfort-Verlängerungs-Einträge:** `comfort_extend_entries` erlaubt beliebig viele Entitäten+Zustände als Auslöser
- **CO₂-Vorheiz-Boost:** Wenn CO₂ über Schwelle, heizt Raum kurz vor dem Lüften etwas vor → weniger Kälteschock
- **v1.8 – Feiertags-/Schulferienkalender:** HA-Kalender-Entität → Wochenend-Zeitplan oder Komfort-Modus an Feiertagen
- **v1.8 – CO₂-Prognose:** `co2_ventilation_eta_minutes` berechnet voraussichtliche Zeit bis Lüftungsempfehlung
- **v1.8 – Energiepreis-Chart:** Tibber/Nordpool Stundenpreise als Balkendiagramm im Diagnose-Tab
- **v1.8 – Peak Shaving:** Gestaffelter Heizungsstart verhindert Lastspitzen bei synchronem Anforderungsanstieg
- **Bugfixes (gesammelt seit 1.6.3):**
  - `forecast_coldnight_active` war nie im Frontend sichtbar → Kälteprognose-Banner immer aus ❌→✅
  - `pid_kp/ki/kd` wurden nach Panel-Reload immer auf Standardwerte zurückgesetzt ❌→✅
  - TRV: Kein falsches „manuell" mehr während Vorheizfenster
  - Laufzeit/kWh: Folgt exakt HVAC-Heating-Signal statt berechneter Anforderung (TRV-Modus)
  - HVAC-Idle-Bug: `hvac_action` zeigte „heating" wenn Raum bei Sollwert war, statt „idle"
  - `avg_warmup_minutes` war im Frontend unsichtbar trotz vorhandener Backend-Daten
  - Startup-Crash bei unavailable Zigbee/Z-Wave-Sensoren (letzter bekannter Wert 30 min)
  - Massiv reduziertes Schreibvolumen in HA-Recorder/.storage (perf)
  - Mehrere Panel-Einstellungen-Bugs (Sichtbarkeit, Felder, services.yaml)
  - Stuck-valve-AttributeError bei Ventilen ohne `valve_position`-Attribut
  - Komfort-Verlängerung: Grund wird im Dashboard angezeigt
  - min_temp/max_temp fehlten in Add/Edit-Room-Modals und climate-Attributen

### Implementiert (✅) – Release 1.6.3 (2026-04-03)
- **Bestätigungs-basierte TRV Override-Erkennung:** Kein falsches „manuell" nach Zeitplanwechsel
  - `_trv_cmd_pending[entity_id]` verfolgt gesendete Sollwerte
  - Override erst detektiert wenn TRV den Wert zurückmeldet (oder nach 600s Timeout)
  - Zigbee2MQTT, Z-Wave, Homematic: alle langsamen TRVs korrekt behandelt
- **ETA-Vorheizen vollständig:** Nicht nur Zeitplanfenster-Verlängerung, sondern auch:
  - HA-Schedule Off-Mode Fallback: heizt auf Komfort vor wenn Ankunft < Schwelle
  - IHC-Schedule kein-nächster-Period Fallback: gleiches Verhalten
  - Konfigurierbar via `CONF_ETA_PREHEAT_THRESHOLD_MINUTES` (Standard 90 min)
  - UI: In Anwesenheitserkennung als eingeklappte Details-Card
  - Diagnose-Tab: Live-ETA-Status mit Ankunfts-Tabelle
- **Solltemperatur-Verlauf im Chart:** `target_history` parallel zu `temp_history`
  - Gleicher 55-Minuten-Takt, gleiche 168-Einträge Ringpuffer
  - Persitenz in runtime state (überlebt HA-Neustart)
  - Frontend: Oranger Stufenlinienzug im Verlauf-Tab (passend für Zeitplan-Sprünge)
  - Legende mit blauen/orangen SVG-Linienproben
- **Presence Away Pending Status:** Neues Attribut in sensor.ihc_gesamtanforderung
  - `presence_away_pending` (bool) + `presence_away_pending_minutes_remaining` (float)
  - Sichtbar im Settings-Tab wenn Delay aktiv
- **services.yaml vollständig:** Alle bisher fehlenden Felder ergänzt
  - update_room: trv_*, window_*, room_temp_threshold, comfort_temp_entity, eco_temp_entity, boost_temp, aggressive_mode_*
  - update_global_settings: presence_*, eta_preheat_*, heating_period_entity, startup_grace_seconds
- **target_history in sensor.py:** Wird aus coordinator room_data exponiert, frontend liest es

### Implementiert (✅) – Release 1.3.0 (2026-03-22)
- **Pro-Zimmer HA-Geräte:** Jedes Zimmer erscheint als eigenes Gerät in HA
  - `device_info` mit `via_device` → Hub verlinkt alle Zimmer-Geräte
  - Betrifft: climate.py, sensor.py, binary_sensor.py
- **TRV-Batteriestatus:** `battery`/`battery_level` Attribut aus TRV-Entitäten
  - `trv_min_battery` + `trv_low_battery` in room_data + climate.extra_state_attributes
  - Dashboard: Chip (grün/orange/rot) + Alert-Leiste bei < 20%
  - Zimmer-Detail: Badge im Header
- **Temperaturverlauf-Chart:** Neuer Sub-Tab „📈 Verlauf" im Zimmer-Detail
  - SVG-Chart mit 7-Tage-History (stündlich), Ziellinie, Min/Max/Ø-Statistik
- **Manueller Override – Reset-Zeitpunkt:** Badge „↩ Reset HH:MM Uhr" in Dashboard + Zimmer-Detail
- **`sensor.ihc_<zimmer>_luftfeuchtigkeit`:** Neue Sensor-Entität (device_class: humidity)
  - Nur erstellt wenn `humidity_sensor` konfiguriert; Attribute: dew_point, mold_risk, threshold
- **Lüftungsempfehlung – Temperaturunterschied-Bug gefixt:**
  - Delta innen/außen aus Score-Berechnung entfernt (war Dauerwarnung in Heizperiode)
  - Skip-Condition: gibt None zurück wenn weder CO₂ noch Feuchte vorhanden
- **Lüftungsempfehlung – Ghost-Entitäten gefixt:**
  - `binary_sensor.*_lueftungsempfehlung` nur noch bei konfigurierten Sensoren

### Implementiert (✅) – Release 1.2.0 (2026-03-22)
- Zeitpläne und Kalender als Zimmer-Sub-Tabs
- TRV-Modus vollständig implementiert mit:
  - Ventilposition als primäres Anforderungssignal (60% Ventil + 40% Temperaturdelta)
  - Manuell-Override-Erkennung mit Auto-Reset bei Schedule-Wechsel
  - Heizungsschalter-Unterstützung für Hybrid-Setups (Kessel + TRVs)
  - Sommerautomatik schließt TRVs (sendet Frost-Temp statt Ziel-Temp)
  - Adaptive Heizkurve deaktiviert (irrelevant im TRV-Modus)
  - Demand-Korrektur: 0 wenn Raum-IST >= Soll + Totband
  - Display-Quantisierung auf 0.5°C (konsistent mit TRV-Sollwert)
- Switch-only Einstellungen (Hysterese, Vorlauf-PID) in TRV-Modus ausgeblendet
- Backup & Restore Layout repariert
- Services.yaml: alle Services vollständig dokumentiert
- strings.json + icon.png für HACS-Kompatibilität
- Vollständiges CLAUDE.md als Onboarding-Dokument
- Bugfixes (Gesamt 14 behoben)

### Geplant

#### Blueprint-Abgleich: `panhans/advanced_heating_control` (2026-03-26)

Abgleich mit dem Blueprint `panhans/advanced_heating_control.yaml` ergab folgende Lücken:

| Blueprint-Parameter | IHC-Status | Priorität | Aufwand |
|---|---|---|---|
| `input_mode_winter: input_boolean.heizperiode` | ✅ Vollständig: const.py, coordinator.py, config_flow.py, sensor.py (via `a.heating_period_active`), Frontend 05_tab_settings.js | Hoch | S |
| `input_presence_reaction_off_time` (30min Delay) | ✅ Vollständig: const.py, presence_manager.py, coordinator.py, config_flow.py, sensor.py + Frontend 05_tab_settings.js | Hoch | S |
| `input_mode_room_temperature_threshold: 16` | ⚠️ Backend: const.py, room_logic.py, config_flow.py, __init__.py ✅ – Frontend Add/Edit-Modal fehlt noch | Hoch | M |
| `input_temperature_comfort: input_number.*` | ⚠️ Backend: const.py, room_logic.py, config_flow.py, __init__.py ✅ – Frontend Add/Edit-Modal fehlt noch | Mittel | M |
| `input_temperature_eco: input_number.*` | ⚠️ Backend: const.py, room_logic.py, config_flow.py, __init__.py ✅ – Frontend Add/Edit-Modal fehlt noch | Mittel | M |
| `input_mode_room_temperature` (sensor vs. TRV Priorität) | ⚠️ Bereits via `CONF_TRV_TEMP_WEIGHT` (0.0–1.0) – Dokumentation verbessern | Niedrig | XS |
| `input_window_legacy_restore` (Sollwert nach Fenster wiederherstellen) | ❌ Fehlt komplett | Niedrig | S |

**Noch auszuführende Implementierungsschritte (je Feature vollständige Checkliste):**

##### `CONF_HEATING_PERIOD_ENTITY` – Heizperiode-Entity ✅ Vollständig
- [x] `const.py` – `CONF_HEATING_PERIOD_ENTITY` definiert
- [x] `coordinator.py` – `_is_heating_period_active()` + Einbindung in Heizlogik (should_heat, TRV-Branch, Heizschalter)
- [x] `config_flow.py` – Entity-Selector (input_boolean, binary_sensor) in `async_step_global_settings()`
- [x] `sensor.py` – `"heating_period_active"` in IHCGesamtanforderung.extra_state_attributes
- [x] Frontend `05_tab_settings.js` – Status-Badge ✓ Aktiv / ⏸ Inaktiv in Globaleinstellungen (via `a.heating_period_active`)

##### Automatische Heizperioden-Erkennung (ohne `CONF_HEATING_PERIOD_ENTITY`) ✅ Vollständig
Ziel: der Name "Intelligent Heating Control" gerecht werden – der manuelle Schalter bleibt als
Override erhalten, ist im Normalfall aber überflüssig.
- [x] `const.py` – `CONF_HEATING_PERIOD_AUTO_ENABLED/_LOW_TEMP/_HIGH_TEMP/_DAYS` definiert
- [x] `coordinator.py` – `_heating_period_daily_avg` (deque, persistiert) + `_update_heating_period_auto_tracking()`
  (füllt Tagesmittel, rollt bei Mitternacht, Hysterese-Entscheidung) + `_is_heating_period_active()`
  erweitert: Entity (falls verfügbar) > Auto-Hysterese > Kälteprognose-Override (nutzt bestehende
  `CONF_FORECAST_COLDNIGHT_*`-Logik) > Legacy-Fallback (immer an)
  Läuft einmal pro Zyklus in `_update_phase_outdoor_and_adjustments` (Phase 2), Ergebnis über `ctx`
  an Phase 5/6 durchgereicht (keine doppelte Berechnung mehr)
- [x] `config_flow.py` – 4 neue Felder in `async_step_global_settings()`
- [x] `__init__.py` – `handle_update_global_settings()` allowed-Set erweitert
- [x] `services.yaml` – `update_global_settings` Felder dokumentiert
- [x] `sensor.py` + `_build_update_result()` – `heating_period_auto_active`/`heating_period_rolling_avg`
  in IHCGesamtanforderung.extra_state_attributes
- [x] Frontend `05_tab_settings.js` – Automatik-Badge + Grenzwert-/Fenstergröße-Felder + Live-Ø-Anzeige
- [x] Frontend `03_tab_dashboard.js` + `02_utils.js` – Dashboard-Banner bei automatisch inaktiver/
  kurzfristig reaktivierter Heizperiode
- [x] Zusätzlich: `room_temp_threshold`-Sicherheitsschwelle überstimmt jetzt ebenfalls Sommerautomatik/
  inaktive Heizperiode (`_update_phase_apply_trv_setpoints`, gleiches Prinzip wie der Boost-Override)

##### `CONF_ROOM_IGNORE_HEATING_PERIOD` – Pro-Zimmer-Ausnahme ✅ Vollständig
- [x] `const.py` – `CONF_ROOM_IGNORE_HEATING_PERIOD` + Default definiert
- [x] `coordinator.py` – Import, `_process_room()` legt `rdata["ignore_heating_period"]` ab,
  `_update_phase_apply_trv_setpoints()` + `_update_phase_aggregate_and_runtime()` (any_room_heating)
  respektieren es (übersteuert nur die Heizperiode, nicht Sommerautomatik)
- [x] `climate.py` – Import + in `extra_state_attributes` (`ignore_heating_period`)
- [x] `__init__.py` – `handle_add_room()` + `_BOOL_FIELDS` für `handle_update_room()`
- [x] `config_flow.py` – Add-Room + Edit-Room Schema (Boolean-Selector)
- [x] `services.yaml` – `add_room` + `update_room` Feld dokumentiert
- [x] `ihc-panel.js` `_showAddRoomModal()` – Checkbox `#m-ignore-heating-period` + save-handler
- [x] `ihc-panel.js` `_showEditRoomModal()` – Checkbox mit Vorbelegung aus `room.ignore_heating_period` + save-handler

##### `CONF_HEATING_PERIOD_NOTIFY_ENABLED` – Benachrichtigung statt stillem Sperren ✅ Vollständig
- [x] `const.py` – Konstante + Default (True) definiert
- [x] `coordinator.py` – `_check_heating_period_notifications()`: `persistent_notification.create`/
  `dismiss` mit stabiler `notification_id` pro Zimmer (kein Spam), aufgerufen aus
  `_update_phase_aggregate_and_runtime()`. Feuert NICHT bei Sommerautomatik (bewusster Block),
  NICHT bei Boost/Sicherheitsschwelle/`ignore_heating_period` (die heizen ja bereits)
- [x] `config_flow.py` – Boolean-Selector in `async_step_global_settings()`
- [x] `__init__.py` – `handle_update_global_settings()` allowed-Set erweitert
- [x] `services.yaml` – `update_global_settings` Feld dokumentiert
- [x] `sensor.py` – Config-Passthrough in IHCGesamtanforderung.extra_state_attributes
- [x] Frontend `05_tab_settings.js` – Checkbox + save-handler

##### `CONF_PRESENCE_AWAY_DELAY_MINUTES` – Anwesenheits-Verzögerung ✅ Vollständig
- [x] `const.py` – `CONF_PRESENCE_AWAY_DELAY_MINUTES`, `DEFAULT_PRESENCE_AWAY_DELAY_MINUTES = 0`
- [x] `presence_manager.py` – Delay-Timer in `_update_presence_auto_away()` (mit `_presence_away_pending_since`)
- [x] `coordinator.py` – `_presence_away_pending_since = None` initialisiert + Import
- [x] `config_flow.py` – Number-Selector 0–120 min in `async_step_global_settings()` nahe Presence-Sektion
- [x] `coordinator.py` – Persistenz: `_presence_away_pending_since` ISO-String in `_async_save_runtime_state()` / `async_load_runtime_state()` ✓
- [x] Frontend `05_tab_settings.js` – Slider (0–120 min) + Status via `sensor.ihc_gesamtanforderung.presence_away_pending*`

##### `CONF_ROOM_TEMP_THRESHOLD` – Temperaturschwelle pro Zimmer ✅ Vollständig
- [x] `const.py` – `CONF_ROOM_TEMP_THRESHOLD`, `DEFAULT_ROOM_TEMP_THRESHOLD = 0.0`
- [x] `room_logic.py` – Check in `_calculate_target_temp()` nach Systemmode-Checks, vor Raummode-Checks (source: `"temp_threshold_override"`)
- [x] `config_flow.py` – Number-Feld 0–25°C in `async_step_add_room` + `async_step_edit_room_details`
- [x] `__init__.py` – `handle_add_room()`: `CONF_ROOM_TEMP_THRESHOLD: float(...)`; in `_FLOAT_FIELDS` für `handle_update_room()`
- [x] Frontend `08_modals.js` – Feld `#m-room-temp-threshold` in Add + Edit Modal
- [x] Frontend `04_tab_rooms.js` – Badge/Hinweis im Zimmer-Detail wenn Schwelle aktiv greift

##### `CONF_COMFORT_TEMP_ENTITY` / `CONF_ECO_TEMP_ENTITY` – Dynamische Sollwert-Entitäten ✅ Vollständig
- [x] `const.py` – `CONF_COMFORT_TEMP_ENTITY`, `CONF_ECO_TEMP_ENTITY` definiert
- [x] `room_logic.py` – In `_get_room_preset_temps()`: Entity-Wert überschreibt Heizkurven-Wert wenn konfiguriert
- [x] `config_flow.py` – Entity-Selector (input_number, sensor) in `async_step_add_room` + `async_step_edit_room_details`
- [x] `__init__.py` – `handle_add_room()`: beide Felder ergänzt
- [x] Frontend `08_modals.js` – Entity-ID Textfeld `#m-comfort-temp-entity` + `#m-eco-temp-entity` in Add + Edit Modal

##### `CONF_WINDOW_RESTORE_MODE` – Sollwert-Wiederherstellung nach Fenster schließen ✅ Vollständig
- [x] `const.py` – `CONF_WINDOW_RESTORE_MODE`, `DEFAULT_WINDOW_RESTORE_MODE = "schedule"`
- [x] `window_manager.py` – Import der neuen Konstanten
- [x] `coordinator.py` – `_prev_window_open` + `_pre_window_temps` Dicts; open→close Transition: snapshot/restore Logik
- [x] `config_flow.py` – Select "schedule"/"previous" in `async_step_add_room` + `async_step_edit_room_details`
- [x] `__init__.py` – `handle_add_room()` + Import
- [x] `climate.py` – `"window_restore_mode"` in `extra_state_attributes`
- [x] Frontend `08_modals.js` – `<select id="m-window-restore-mode">` in Add + Edit Modal + save handler

#### Kurzfristig (1.x)
- **1.4:** ETA-basierte Vorheizung (Backend bereits implementiert, UI ausstehend)
- **1.5:** Tibber-Forecast

#### Mittelfristig (2.x)
- **2.1:** Passive Solar Heating via Rollosteuerung ✅ Implementiert – `solar_cover_manager.py`
  (`SolarCoverManagerMixin`), Konstanten `CONF_COVER_ENTITIES`/`CONF_WINDOW_ORIENTATION`/
  `CONF_SOLAR_PASSIVE_HEAT`/`CONF_SOLAR_PASSIVE_COOL` (pro Zimmer) +
  `CONF_SOLAR_MIN_ELEVATION`/`CONF_SOLAR_SHADE_POSITION`/`CONF_SOLAR_HEAT_MIN_OUTDOOR` (global).
  Azimut-Check als reine Funktion `sun_hits_orientation()` unit-getestet
  (`tests/test_solar_cover_manager.py`). Voll verdrahtet: config_flow Add/Edit-Schema,
  Add/Edit-Zimmer-Modal (Rolladen-Entity-Liste + Fensterausrichtung + 2 Checkboxen),
  Zimmer-Detail Inline-Einstellungen (dieselben Felder, bis zum Feature-Audit nach 2.1.1 hier
  gefehlt), Einstellungen-Tab (globale Schwellwerte), `climate.py`-Attribute inkl. Live-Status
  (`solar_cover_active`/`solar_cover_position`). Rein opt-in pro Zimmer, rührt Fenster-offen
  oder von Hand verstellte Rolladen nicht an. Beschattung (`solar_passive_cool`) ist bewusst
  ganzjährig aktiv (komfort-basiert, nicht an Sommerautomatik gekoppelt) – siehe Notizen oben.

#### Intelligente Heizoptimierung (Neue Ideen – noch nicht versioniert)

**Optimum Start (Optimale Startzeit)**
- IHC lernt die Aufheizrate pro Zimmer (°C/min) in Abhängigkeit der Außentemperatur
- Berechnet dynamisch den spätestmöglichen Startzeitpunkt um den Sollwert pünktlich zu erreichen
- Ersetzt das fixe `CONF_PREHEAT_MINUTES` durch ein lernbasiertes Modell
- Speichert: `heating_rate_per_room` als Rolling-Average aus gemessenen Aufheizzyklen

**Geo-Fencing / ETA-basierte Ankunfts-Heizung**
- HA `device_tracker` kennt den Standort → "Person ist 15 Minuten entfernt"
- Heizung startet automatisch getimed auf Ankunft (kein manuelles "ich komme gleich")
- Neue Konfiguration: `CONF_ARRIVAL_PREHEAT_ENTITY` (device_tracker.*) + `CONF_ARRIVAL_PREHEAT_MINUTES`

**Thermische Masse pro Zimmer lernen**
- IHC beobachtet die Abkühlrate bei abgeschalteter Heizung und geschlossenem Fenster
- Speichert `cooling_rate` (°C/Stunde pro °C Differenz innen/außen) pro Zimmer
- Nutzung: Berechnung der optimalen Startzeit + Vorhersage wann nächste Heizanforderung kommt
- Betonzimmer kühlen langsamer → brauchen weniger Vorheizung; Dachzimmer schneller → mehr

**Peak Shaving – gestaffelter Heizungsstart** ✅ Implementiert
- Trigger: sobald irgendein Zimmer von "keine Anforderung" auf "Anforderung > 0" wechselt
- Zimmer mit niedrigerer Anforderung (untere 50%) werden für die konfigurierte Verzögerung auf max. 30% gedeckelt
- Konfiguration: `CONF_PEAK_SHAVING_ENABLED` (bool) + `CONF_PEAK_SHAVING_DELAY_MINUTES`

**CO₂-prädiktive Lüftungsplanung**
- CO₂-Anstiegsrate messen → Zeitpunkt vorhersagen wann Lüftung nötig sein wird
- Kurz vor prognostizierter Lüftung: Raum leicht vorheizen (+1°C Offset, z.B. 5 min vorher)
- Nach dem Lüften keine Kälteschock-Reaktionsheizung notwendig → komfortabler + effizienter
- Neues Attribut: `co2_ventilation_eta_minutes` in room_data

**Schlaf-Temperatur-Profil (Kurve statt fixer Schlaftemperatur)** ✅ Implementiert
- `CONF_SLEEP_TEMP_PROFILE` = Liste von `{time, temp}` Punkten pro Zimmer, Standard leer = aus
- Reine Interpolationsfunktion `interpolate_sleep_profile()` in `schedule_manager.py`, wrapt über
  Mitternacht (24h-Ring), unit-getestet (`tests/test_sleep_profile.py`)
- Verwendet in `_get_room_preset_temps()` (`room_logic.py`) als absoluter Zielwert statt
  `sleep_offset`-Berechnung, wenn ein Profil konfiguriert ist
- Editierbar im Zimmer-Dialog (Zeit/Temp-Zeilen, Add/Remove)

**Gefühlte Temperatur / Komfortindex (ASHRAE-nah)** ✅ Implementiert
- Nutzt die bereits vorhandene `_calculate_felt_temperature()` (Steadman-Formel, `comfort_manager.py`)
- Neu: `CONF_FELT_TEMP_ADJUSTMENT_ENABLED` (global, **Standard aus** – explizit als Opt-in gewünscht)
  hebt den Sollwert an, wenn sich ein Zimmer laut Luftfeuchte kälter anfühlt als gemessen,
  gedeckelt durch `CONF_FELT_TEMP_ADJUSTMENT_MAX` (Standard 1.5°C)
- In `_process_room()` (`coordinator.py`) direkt vor der 0.5°C-Quantisierung angewendet,
  übersprungen bei fixen Override-Zielen (Frostschutz/Abwesend/Urlaub/Aus)

**Feiertags- / Schulferienkalender**
- HA-Kalender-Entität mit Feiertagen/Ferien → wenn aktiv: Wochenend-Zeitplan statt Werktagsplan
- Konfiguration: `CONF_HOLIDAY_CALENDAR` (calendar.*) + `CONF_HOLIDAY_SCHEDULE_MODE` ("weekend" | "comfort")
- Kein manuelles Umschalten mehr an Feiertagen notwendig

#### Langfristig (3.x)
- **Gestrichen:** Wärmeerzeuger-Modus (Heizkreise, Puffer, WP, TWW, KNX) – widerspricht der TRV-only-Ausrichtung seit v2.0.0, siehe Kapitel 14.

---

### Backlog: Rollo-Sicherheit/Komfort & Heizungsautomation (Recherche 2026-10-15)

Zwei Web-Recherchen (Loxone "Intelligente Beschattung" im Detail + was Nutzer bei Heizungs- und
Rollo-Automatisierung üblicherweise vermissen) ergaben diese Liste. Wird **nach und nach**
abgearbeitet – diese Checkliste ist der Tracking-Ort dafür, nicht nur eine einmalige Notiz.
Reihenfolge = Priorität (Sicherheit/häufigste Beschwerde zuerst). Aufwand S/M/L ist eine grobe
Schätzung, kein Commitment.

#### Rollo (passive Solarheizung/-beschattung, `solar_cover_manager.py`)

- [x] **Manuelle-Übersteuerung-Erkennung für Rollos** (M, 2026-11-01) – umgesetzt:
  `_record_cover_command()`/`_is_cover_overridden()` in `solar_cover_manager.py`, gleiches Muster
  wie die TRV-Override-Erkennung (bestätigungsbasiert). IHC merkt sich den zuletzt gesendeten
  Sollwert pro Cover-Entity; weicht die gemeldete Position nach `COVER_OVERRIDE_CONFIRM_SECONDS`
  (90s Bestätigungsfrist) noch ab, gilt das Rollo als manuell übersteuert und wird in Ruhe gelassen,
  bis `CONF_SOLAR_COVER_OVERRIDE_REARM_MINUTES` (Standard 120 min) abgelaufen ist. Wetterschutz
  (Hardware-Sicherheit) übersteuert eine erkannte manuelle Übersteuerung weiterhin bewusst.
- [x] **Wind-/Regen-/Schnee-/Hagel-Sicherheitsabschaltung** (M→S, 2026-10-15) – umgesetzt in
  `solar_cover_manager.py` `_is_solar_weather_protection_active()` + `_update_solar_covers()`.
  Vereinfacht gegenüber dem ursprünglichen Plan: nutzt das bereits vorhandene globale
  `CONF_WEATHER_ENTITY` statt eines dedizierten Windsensors pro Zimmer (`wind_speed`-Attribut +
  `CONF_SOLAR_WIND_SPEED_THRESHOLD`, Standard 40 km/h), plus Zustands-Check gegen HA-Standard-
  Regen/Schnee/Hagel/Wind-Bedingungen. Opt-in via `CONF_SOLAR_WEATHER_PROTECTION_ENABLED` (Standard
  aus), globale Einstellung in `05_tab_settings.js`. Hard-Override: sticht Fenster-offen und die
  normale Heiz-/Kühllogik. **Noch nicht umgesetzt:** zwei getrennte Schwellen (leicht/stark) +
  Hysterese-Verzögerung vor Wiederaufnahme, wie ursprünglich geplant – aktuell ein einzelner
  Schwellwert ohne Verzögerung. Bei Bedarf nachrüstbar.
- [x] **Helligkeits-/Lux-Hysterese** (M, 2026-11-01) – umgesetzt: optionaler `CONF_LUX_SENSOR` pro
  Zimmer; `_update_and_get_lux_average()` führt einen rollierenden 30-Werte-Puffer (`LUX_BUFFER_MAXLEN`,
  ~30 Min bei einer Messung/Zyklus), `lux_hysteresis_active()` (reine Funktion, unit-getestet) wendet
  das Ein-/Ausschalt-Schwellenpaar (`CONF_LUX_ON_THRESHOLD`/`_OFF_THRESHOLD`, Standard 350/270 lx) auf
  den Mittelwert an, zusätzlich zum bestehenden geometrischen Sonnenwinkel-Check – nicht anstelle davon.
  Ohne konfigurierten Sensor exakt bisheriges (rein geometrisches) Verhalten; fehlt eine Lux-Messung
  (noch) failt die Hysterese offen (blockiert die geometrische Entscheidung nicht).
- [x] **Abendliche Privatsphäre-Schließung** (S, 2026-11-01) – umgesetzt: `CONF_SOLAR_EVENING_PRIVACY_ENABLED`
  pro Zimmer, globaler Modus `CONF_SOLAR_EVENING_PRIVACY_MODE` ("sunset" = Sonnenuntergang,
  saisonunabhängig, oder "time" = feste Uhrzeit `CONF_SOLAR_EVENING_PRIVACY_TIME`). Reine Funktion
  `is_evening_privacy_window()` (unit-getestet) wrapt den "time"-Modus über Mitternacht bis
  `EVENING_PRIVACY_MORNING_CUTOFF` (06:00). Übersteuert die passive Heizlogik ("voll offen"), da es
  nachts ohnehin keinen Solarertrag gibt – kein Konflikt mit der Blendschutz-Zone (die braucht Sonne
  über dem Horizont).
- [x] **Blendschutz-Zone fürs TV/Bildschirm** (M, 2026-11-01) – umgesetzt: `CONF_SOLAR_GLARE_PROTECTION_ENABLED`
  pro Zimmer (nutzt dieselbe `window_orientation`), reine Funktion `sun_in_glare_band()` (unit-getestet)
  prüft ein eigenes, engeres Sonnenwinkel-Band (0° bis `CONF_SOLAR_GLARE_MAX_ELEVATION`, Standard 15°)
  unabhängig vom `CONF_SOLAR_MIN_ELEVATION`-Gate der normalen Heiz-/Kühllogik. Übersteuert nur
  passive_heat "voll offen" (Komfort vor marginalem Solarertrag), nicht aber die davor geprüfte
  Privatsphäre-Schließung/Fenster-offen/Wetter-Sicherheit/manuelle Übersteuerung.
- [x] **Getrennte Ein-/Austritts-Sonnenwinkel-Toleranz** (S, 2026-10-15) – `sun_hits_orientation()`
  nimmt jetzt ein `was_active`-Flag: 45° enger Eintritts-Schwellwert (`SUN_HIT_ENTER_TOLERANCE_DEG`),
  70° weiterer Austritts-Schwellwert (`SUN_HIT_EXIT_TOLERANCE_DEG`) sobald schon aktiv. Pro-Zimmer-
  Hysterese-Status in `coordinator._solar_cover_armed`. Tests aktualisiert (`tests/test_solar_cover_manager.py`).

#### Heizungsautomation

- [x] **"Heizt laut TRV, aber Raum wird nicht wärmer"-Watchdog** (M, 2026-10-15) – umgesetzt:
  `room_logic.py` `_update_warmup_stall_tracking()`/`get_warmup_stall_info()` (Konstanten
  `WARMUP_STALL_*`), nutzt `get_learned_preheat_minutes()` als Erwartungswert (Fallback 75 min
  ohne Lernkurve), Schwelle = `max(erwartet × 1.8, 45 min)`, "stall" nur wenn zusätzlich < 0.3°C
  seit Start gestiegen. In `coordinator.py` `_process_room()` verdrahtet, mit Schutz gegen
  Fehlalarme durch Startup-Gnadenfrist/Sommerautomatik/inaktive Heizperiode (dort läuft demand>0
  schon vor der eigentlichen TRV-Sperre durch). Benachrichtigung via
  `_check_warmup_stall_notifications()` (gleiches Create/Dismiss-Muster wie Heizperioden-
  Notification), opt-out über `CONF_WARMUP_STALL_NOTIFY_ENABLED` (Standard an). Attribute
  `warmup_stall_active`/`_minutes_elapsed`/`_expected_minutes` in `climate.py` exponiert; bewusst
  ohne eigenes Dashboard-Badge (Notification ist hier wie beim Heizperioden-Pendant das primäre
  Signal, kein Präzedenzfall für ein Custom-Panel-Badge gefunden).
- [x] **Mehrere Temperatursensoren pro Zimmer mit Belegungs-Gewichtung** (L→M, 2026-10-16) –
  umgesetzt: neues `CONF_TEMP_SENSORS` (Liste von `{sensor, presence_entity?, weight?}`), per
  `coordinator.py` `_get_room_temp_sensors_reading()` mit dem bisherigen `CONF_TEMP_SENSOR`
  zusammengeführt. 0/1 Sensor konfiguriert = exakt bisheriges Verhalten; mehrere = gewichteter
  Mittelwert, ein Sensor dessen `presence_entity` gerade "on" ist zählt `TEMP_SENSOR_OCCUPIED_WEIGHT_BOOST`
  (3x) stärker. Ersetzt beide `CONF_TEMP_SENSOR`-Lesestellen (Haupt-Zyklus + `room_logic.py`'s
  Sicherheitsschwelle, die vorher einen eigenen, unsynchronisierten Einzel-Sensor-Read hatte).
  Deutlich kleinerer Umbau als ursprünglich befürchtet – `CONF_TEMP_SENSOR` wurde tatsächlich nur an
  zwei Stellen gelesen, nicht "an vielen Stellen". Voll verdrahtet: config_flow (Object-Selector wie
  `CONF_TRV_CALIBRATIONS`), services.yaml, climate.py, alle drei Zimmer-UI-Oberflächen (Add/Edit-
  Modal + Zimmer-Detail-Inline) über drei neue geteilte Helfer in `02_utils.js`
  (`_renderTempSensorRows`/`_bindTempSensorsAdder`/`_collectTempSensorRows`).
- [x] **Fester Timeout für manuelle Übersteuerung** (S, 2026-10-15) – `CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES`
  (global, Standard 0 = aus) als dritte, von den bestehenden zwei Schedule-Change-Checks unabhängige
  Reset-Bedingung in `coordinator.py`'s "Manual mode auto-reset"-Block ergänzt. UI in
  `05_tab_settings.js` (Anwesenheits-Karte, neben den Verzögerungs-Feldern).
- [x] **Mehrtägige Wetterprognose-Vorheizung** (M, 2026-10-15) – umgesetzt: neue
  `CONF_FORECAST_LOOKAHEAD_DAYS` (Standard 1 = exakt bisheriges Verhalten, bis 3 = volle
  Prognosereichweite von `_get_weather_forecast()`). Gemeinsamer Helfer
  `climate_adjustments.py` `_get_forecast_min_within_days()` ersetzt alle drei bisherigen
  `forecast_today_min`-Lesestellen (Sommerautomatik-Override, Heizperioden-Reaktivierung,
  Vorheizzeit-Verlängerung in `room_logic.py`) durch das Minimum über die Vorschau-Tage. Zusätzlich
  `forecast_coldnight_days_ahead`/`_min_temp` ergänzt, damit das Dashboard-Banner korrekt "morgen
  Nacht"/"in X Tagen" statt immer "heute Nacht" anzeigt, wenn der Kälteeinbruch nicht heute ist.
  UI-Feld in `05_tab_settings.js` neben der bestehenden Kälteprognose-Konfiguration.
- [x] **Echtes Lastmanagement gegen Solar/Batterie/dynamische Tarife** (L→M, 2026-11-01) –
  umgesetzt, aber bewusst kleiner geschnitten als ursprünglich befürchtet: statt eines separaten
  Optimierungs-Subsystems koppelt `CONF_LOAD_MANAGEMENT_ENABLED` (global, Standard aus) die
  **bereits bestehenden** `_get_solar_boost()`/`_get_price_forecast_offset()`
  (`climate_adjustments.py`) an einen neuen `CONF_BATTERY_SOC_ENTITY`-Sensor, statt dass beide
  isoliert auf Solarüberschuss bzw. Preis reagieren:
  - `_get_solar_boost()`: Boost erst ab `CONF_BATTERY_SOC_FULL_THRESHOLD` (Standard 90%) – ein
    PV-Überschuss lädt zuerst die Batterie, statt die Heizung sofort weiter aufzudrehen.
  - `_get_price_forecast_offset()`: unter `CONF_BATTERY_SOC_LOW_THRESHOLD` (Standard 20%) ohne
    aktuellen Solarüberschuss wird das Ergebnis auf mindestens den Eco-Offset gedeckelt (Wrapper
    `_is_battery_low_without_solar_surplus()`, Original-Logik unverändert in
    `_get_price_forecast_offset_raw()`) – kein Vorheiz-Boost und keine neutrale Stunde mehr,
    solange die Batterie leer ist und kein Solarertrag die Lücke füllt.
  - **Bekannte Vereinfachung:** keine Batterie-Laderate verfügbar, nur Ladestand (%) – kann
    "Überschuss deckt Batterie UND Heizung" nicht von "knapp über der Schwelle" unterscheiden.
    Gröber als echtes energieflussbasiertes Load-Shifting, aber bereits eine echte Kopplung statt
    zweier isoliert reagierender Mechanismen wie zuvor.
  - `battery_soc` als Live-Attribut am Energie-Sensor, neue Karte „🔋 Echtes Lastmanagement" in
    `05_tab_settings.js`. Voll verdrahtet: const.py, config_flow.py, `__init__.py`-Allow-Liste,
    services.yaml, sensor.py.

**Niedrige Priorität / Nische (aus der Recherche, nicht weiter verfolgt bis Bedarf entsteht):**
- Aggregiertes Heizanforderungssignal für Nutzer mit altem Kessel-Relais-Setup (Hybrid TRV+Schalter)
- Geofencing-Konfliktauflösung bei mehreren Bewohnern (wer bestimmt "Ankunft"?)
- OpenTherm-/externe-Sensor-Unterstützung für geschlossene TRV-Ökosysteme (eher Geräte-
  Kompatibilitätsfrage als Architektur-Feature)
- Rollo: Urlaubs-Modus (feste Position statt Alltagsbewegung) – kaum konkrete Nutzer-Nachfrage
  gefunden, eher Nebenprodukt wenn Wind/Manuell-Erkennung ohnehin gebaut wird
- Rollo: Fassaden-Gruppierung / Lamellen-Teilöffnung – Kernfeatures spezialisierter Lösungen
  (Adaptive Cover Pro), aber in den durchsuchten Nutzer-Threads nicht explizit gefordert

---

### Backlog 2026-11-02: Vergleich mit `sandreialexandru/Smart-Heating-Control`

Nutzer-Link zu einer ähnlichen HA-Integration ("advanced_climate"). Abgleich ergab 3 Ideen, die
IHC noch nicht hatte, plus die explizite Nutzeranfrage "das mit dem Kessel" wieder aufzunehmen -
dazu per Rückfrage geklärt: **nur** ein einfaches additives Kessel-/Pumpen-Relais-Signal aus dem
aggregierten Raum-Wärmebedarf, **keine** Rückkehr zum in v2.0.0 entfernten Switch-Modus (TRVs
regeln weiterhin jedes Zimmer einzeln, siehe Kapitel 1/14).

- [x] **Kessel-/Pumpen-Relais-Signal** – `CONF_BOILER_SWITCH_ENTITY` (optional, global): schaltet
  einen externen `switch.*` anhand des bereits vorhandenen `any_room_heating`-Aggregatsignals,
  mit konfigurierbaren Mindest-Ein/Ausschaltzeiten (`energy_manager.py` `_update_boiler_relay()`).
  Rein additiv - für Haushalte mit TRVs UND einem Wärmeerzeuger mit Ein/Aus-Signal.
- [x] **Decision-Sensor pro Zimmer + Event** – `sensor.ihc_<zimmer>_entscheidung`: State = die
  rohe `source`-Regel (siehe Kapitel 15), Attribut `reason` übersetzt sie menschenlesbar
  (neues `decision_reason.py`, HA-frei + unit-getestet). `no_heat_reason` erklärt zusätzlich
  warum ein Zimmer trotz Untertemperatur gerade nicht heizt. `EVENT_DECISION_CHANGED` feuert bei
  jeder Änderung von Regel oder Zieltemperatur eines Zimmers.
- [x] **Prioritätenliste dokumentieren** – siehe Kapitel 15 "Prioritätenkette" unten. IHCs
  Entscheidungslogik war schon immer strikt priorisiert, aber über vier Methoden verteilt und
  nie an einer Stelle aufgeschrieben.
- [x] **Kindersicherung + globaler Reset-Button** – `switch.ihc_<zimmer>_kindersicherung` pro
  Zimmer: Runtime-State wie `room_mode` (kein `CONF_*`/config_flow, bewusst zum häufigen
  Umschalten gedacht), persistiert, enforced als höchste Regel in Phase D direkt nach der
  Start-Gnadenfrist (`coordinator._update_phase_apply_trv_setpoints` – siehe Kapitel 15): ein
  gesperrtes Zimmer wird von IHC in keiner Weise mehr angefasst, auch nicht bei offenem Fenster
  oder inaktiver Heizperiode/Sommerautomatik. Decision-Sensor/climate-Attribut `reason` zeigt
  "🔒 Kindersicherung aktiv", Heizperioden-/Warmup-Stall-Benachrichtigungen werden für gesperrte
  Zimmer unterdrückt. Globaler Reset als echter `button.ihc_alle_zimmer_zuruecksetzen`
  (`coordinator.async_reset_all_rooms()`, neue Plattform `button.py`) **und** Service
  `reset_all_rooms` – setzt jedes nicht gesperrte Zimmer zurück auf Auto (bricht
  Boost/Manuell/etc. ab), gesperrte Zimmer werden übersprungen.

---

### Release 2.6.0 (2026-11-22): Review + Konkurrenzvergleich

- [x] Sensorlose Fenstererkennung (Temperatursturz) – global, Standard an, nur Zimmer ohne Fenstersensor
  (`CONF_WINDOW_AUTO_DETECT_*`, reine Logik in `window_auto_detect.py`, unit-getestet). Wirkt NICHT
  auf die Fenster-Kaskade (die liest nur echte Sensoren in Phase 3).
- [x] `diagnostics.py` (Diagnose-Download, geschwärzt)
- [x] 8 Backend- + 5 Panel-Bugs, siehe CHANGELOG 2.6.0
- **Zeitzonen-Regel:** Uhrzeit-/Wochentag-Entscheidungen IMMER mit `dt_util.now()`, nie
  `datetime.now()` (OS-Zeitzone ≠ HA-Zeitzone in Docker). `ScheduleManager`-Methoden bekommen
  `now=dt_util.now()` explizit übergeben. Reine Dauer-Messungen (Boost-Ende etc.) dürfen naiv bleiben.
- **Frontend-Regel:** JEDER Datenwert (Zimmer-/Gruppennamen, Entitäts-IDs, Zustände und Attribute
  anderer Integrationen, Wetter/Vorhersage, Konfig-Strings) nur über `this._esc()`/`ihcEsc()` ins HTML
  (seit 2.7.0 erzwungen: `tests/test_html_escape.py` → `tests/tools/check_html_escape.js`, acorn-
  basiert, prüft Panel-`src/` und beide Lovelace-Karten; `node tests/tools/check_html_escape.js
  <src> --fix` wrappt automatisch). Toasts sind reiner Text (`textContent`), nie HTML übergeben.
  `localStorage` nur über `this._lsGet()/_lsSet()`.
- **Recorder-Regel (seit 3.0.0):** Neue Attribute an `climate.py` müssen entweder in
  `RECORDED_ATTRS` (bewusst im HA-Verlauf) oder in `IHCRoomClimate._unrecorded_attributes`
  stehen – `tests_ha/test_recorder.py` schlägt sonst an. Sensoren/Binärsensoren speichern per
  `_unrecorded_attributes = frozenset({MATCH_ALL})` nur ihren Zustand. Nie wieder eigene
  Attributnamen wie `_attr_..._excluded_from_recorder` erfinden – HA kennt nur
  `_unrecorded_attributes`.
- **Config-Flow-Regel (seit 2.7.0):** Einzel-Entitätsfelder NIE mit `default=` – immer
  `_opt_entity(KEY, aktueller_wert)` (suggested_value) und den Key in `_ENTITY_KEYS_GLOBAL`/
  `_ENTITY_KEYS_ROOM` eintragen (geleertes Feld = fehlender Key → ""). Erzwungen durch
  `tests/test_config_flow_static.py`, Szenarien in `tests_ha/test_config_flow.py`.
- [x] Rollläden Loxone-Tageszyklus (`solar_cover_manager._update_solar_covers`, Priorität:
  Wetterschutz > Handbetrieb > Fenster offen > Nacht (Dämmung/Privatsphäre) > Morgen-Halt >
  Blendschutz > Beschattung bei Überhitzung > Sonnenwärme > Tageslicht). Logische Position
  100 = keine Beschattung; Markisen über `physical_position()` invertiert. Heizsaison =
  `heating_period_active and not summer_mode` (aus Phase D übergeben).
- [x] Virtuelle Sensoren: `_get_presence_entities()` (Personen-Automatik), Wetter-Feuchte,
  wärmeabhängiger TRV-Offset (`_update_trv_warmth_factor`), adaptive Fenster-Schwelle.
- [x] Sparen: `CONF_SAVING_OFFSET` (Phase B, nach Preset-Max-Clamp), Fenster-Erinnerung.
- [x] Reparaturen (`_check_repairs`, issue_registry, Übersetzungen unter "issues" in strings.json).
- [x] UX-Umbau "für jeden" (siehe Kapitel 10 "UX-Grundsätze"): Willkommensbildschirm,
  Auto-Erkennung + `add_rooms`, Schnellstart-Dialog, Einfach/Experte, Erklärkarten,
  Wetter-Fallback für Außentemperatur, Vorhersage über `weather.get_forecasts` (das
  `forecast`-Attribut gibt es seit HA 2024.3 nicht mehr – vorher waren alle Prognose-Features tot)
- Offen (Vorschläge aus dem Review): englische Panel-Übersetzung (Voraussetzung für breite
  HACS-Nutzung), Repairs statt Persistent-Notifications, Sicherheitsmodus bei ausgefallenem
  Raumsensor (Versatile-Thermostat-Stil), Lernende Fenster-Schwellwerte pro Zimmer.

---

## 16. Tests, Übersetzung, Qualitätssicherung (seit 2.6.0)

**Drei Test-Ebenen – vor jedem Commit alle laufen lassen:**

```bash
python3 -m pytest -q                              # reine Logik + Sync-Wächter (ohne HA)
pip install -r requirements-test-ha.txt           # einmalig (pytest-homeassistant-custom-component)
python3 -m pytest -c pytest_ha.ini -q             # ~50 Szenarien in einem ECHTEN HA-Core
```

- `tests_ha/` startet IHC in Home Assistant, simuliert Thermostate/Sensoren/Rollläden/Wetter und
  prüft die tatsächlich gesendeten Befehle (`Hw`-Rekorder in `tests_ha/conftest.py`). Zeit wird mit
  `freezer` gesteuert (HA-Zeitzone Europe/Berlin, OS-Zeit UTC → fängt Zeitzonen-Fehler).
  **Neue Funktion = neues Szenario dort.** Achtung: `hw.register()` muss nach dem Setup laufen
  (HA registriert sonst seine echten climate.*-Dienste über die Mocks); IHCs eigene Klima-Entität
  im Test direkt aufrufen (`hass.data["entity_components"]["climate"].get_entity(...)`).
- `tests/test_frontend_sync.py` (Sync-Wächter) schlägt an, wenn das Panel ein Zimmer-/Global-Feld
  benutzt, das `_getRoomData()`/`sensor.py` nie liefern, oder Einstellungen sendet, die
  `update_global_settings` verwirft – genau der Fehlertyp aus Kapitel 9, der in 2.6.0 noch 15×
  vorhanden war (Datenverlust beim Speichern).
- `tests/test_i18n.py` kompiliert alle Übersetzungsmuster mit der echten JS-Engine.

**Englische Oberfläche:** Das Panel bleibt deutsch geschrieben. `frontend/i18n/en.py` (EXACT /
PATTERNS / WORDS) ist die einzige Quelle; `build.py` erzeugt daraus die JS-Konstanten. Zur Laufzeit
übersetzt `_translateTree()` (02_utils.js) das gerenderte DOM für jede Nicht-de-Sprache (ausgelöst
vom MutationObserver in 09_main.js). Neuer deutscher UI-Text → Zeile in `en.py` ergänzen.
Zimmer-/Bereichsnamen werden nie übersetzt. Backend-Benachrichtigungen: `self._t(de, en)`.
Python-Regex in `PATTERNS` muss im JS-`u`-Modus gültig sein (z. B. kein `\"`).

**Weitere Sprachen (fr, nl, es, it, pl, cs, da, sv):** `frontend/i18n/languages.py` – `T` (deutscher
Text → 8-Tupel in `LANGS`-Reihenfolge), `PATTERNS[code]` (dynamische Texte), `CARD` (nur Lovelace-
Karten). `build.py` erzeugt `IHC_I18N_LANGS`/`IHC_I18N_LANG_PATTERNS` im Panel und schreibt
`_IHC_CARD_LANGS` zwischen die `<IHC_CARD_LANGS>`-Marker beider Karten. Reihenfolge zur Laufzeit
(`_uiLang()`/`_trCore()` in 02_utils.js): Sprache → Englisch → Deutsch. Wort-Fallback nur für
Englisch (sonst Sprachmix). HA-Übersetzungen `translations/{es,it,pl,cs,da,sv}.json` enthalten
config + Options-Menü + issues, Rest fällt in HA auf Englisch zurück. `tests/test_i18n.py` prüft
Vollständigkeit der Tupel und gleiche Platzhalter.

**Neue Module seit 2.6.0 (HA-frei, unit-getestet):** `comfort_learning.py` („Mir ist kalt/warm“-
Lernen), `heat_output.py` (EN-442-Verbrauchsmodell, Heizkörper-Rechner, Zählereinheiten),
`trv_capabilities.py` (Geschwister-Entitäten eines Thermostats klassifizieren, Fühlereingang,
Eigenheiten-Tabelle `QUIRKS`), seit 2.7.0 `afterheat.py` (Restwärme lernen + Ventil früher schließen), `hydraulics.py`
(Abgleich-Hinweise + Vorlauf-Empfehlung aus Ventilstatistik), `savings.py` (Spar-Bilanz +
Monatsbericht-Text); `solar_cover_manager.weather_protection_step()` (Sturmschutz zweistufig).
**Fenster-Zustände (2.8.0):** `window_state.py` – `classify()` (on/off, open/tilted/closed, de/en,
Homematic-Attribut `window_state`, eigene Kipp-Kontakte), `combine()`, `effective_open()`. Alle
Fenster-Auswertungen (Zyklus, Start-Prefill, Event-Listener) laufen darüber – nie mehr nur
`state == "on"` prüfen. **Nebenraum-Modus (2.8.0):** `dewpoint_guard.py` (Magnus-Taupunkt,
fRsi-Faktoren je Fensterart, `step()` = Lüften-vor-Heizen/Schlafenszeit-Zustandsautomat,
`detect_shower()`).
**Heizungsbauer-Punkte (2.8.0, Beta):** Durchfluss-Zimmer + gestaffeltes Schließen (Phase D
40b/40c), „Heizkurve“ heißt in der Oberfläche „Raumtemperatur-Kurve“ (Konstanten/Keys bleiben
`heating_curve`), neue Installationen `DEFAULT_HEATING_CURVE_FLAT`. Rückmeldungen kommen über
`.github/ISSUE_TEMPLATE/beta_feedback.yml` – der Entwickler kann Anlagen-Funktionen nicht selbst
testen. 3.0-Plan (inkl. Fußbodenheizung) steht in ROADMAP.md.
**Weitere 2.8.0-Module (HA-frei):** `solar_forecast.py`, `occupancy.py` (7×24-Belegungsraster →
Zeitplan-Vorschlag, `coordinator._update_occupancy` faltet pro Stunde, persistiert),
`valve_control.py` (Rolle `valve_limit` in `trv_capabilities` = Sonoff `valve_opening_degree`,
gesetzt in Phase D Zweig 40 `_apply_direct_valve`), `load_shedding.py`, `weekly_report.py`.
**Wissenschaft (2.8.0):** `comfort_physics.py` (operative Temperatur ISO 7730, Oberflächen-rF
DIN 4108-2, Schimmel-Index VTT-ähnlich, EN-16798-Gleitmittel), `thermal_model.py` (RLS-1R1C,
`coordinator._update_room_science` sammelt alle 10 min, persistiert `thermal_models`,
`_model_warmup` fließt in Optimum-Start in `room_logic`), `setback.py`. Repair `mould_risk`.
Seit 3.0.0 ist `u` im RC-Modell der Wärmeanteil (`heat_output.valve_output_share`), nicht die
rohe Ventilöffnung – neue Nutzer des Modells (b = Erwärmung bei voller Leistung) rechnen damit.
**Heizkörper-Check (3.0.0):** `heat_load.py` (HA-frei). `rise = b/a` aus dem RC-Modell ×
EN-442-Leistungsfaktor-Verhältnis (Auslegung ÷ zuletzt) → reicht der Heizkörper bei
`DESIGN_OUTDOOR` (−12 °C), nötige Vorlauftemperatur; die Heizkörperleistung kürzt sich heraus
und wird nur für die Heizlast in W gebraucht (nur wenn `radiator_kw` ausdrücklich gesetzt).
Der Mittelwert des Leistungsfaktors beim Heizen steckt in `_heat_conditions` (persistiert als
`heat_conditions`, gesammelt mit jeder RC-Probe). Ohne Ventil-Signal nie „zu klein“ (Status
`unsure`), Haus-Urteil nur aus Zimmern mit Ventil-Signal. Ergebnis: `rdata["heat_check"]`,
Sensor-Attribut `heat_check`, Dienst `heat_check_report` (Markdown aus `report_markdown`).
`coordinator.resolve_room_id()` macht Services namensfähig (Sprachbefehle, Blueprint unter
`blueprints/automation/intelligent_heating_control/ihc_voice.yaml`).
**Fußbodenheizung (3.0.0, Beta):** `floor_heating.py` (HA-frei, unit-getestet). Zimmerfeld
`heating_type` (`radiator`/`floor`) + `floor_actuators` (switch/valve/input_boolean),
`floor_actuator_inverted`, `floor_temp_sensor`, `floor_max_temp`, `floor_cycle_minutes`.
`feedforward()` (RC-Modell `a·(Soll−außen)/b`, sonst Fallback) + `controller_step()` (PI um die
Vorsteuerung, Anti-Windup) → Wärmeanteil 0–100 %, `pwm_step()` macht daraus Ein/Aus im Takt
(Mindestzeiten 4 min, Rest-Übertrag, Raster mit `phase_offset()` pro Zimmer). In Phase D ruft
jeder Zweig `_apply_floor_heating(room, rdata, "heat"|"open"|"off")` (trv_controller) –
**neuer Zweig in Phase D = auch dort die Antriebe behandeln**. Ein FBH-Thermostat bleibt in
`valve_entities`; sein Bodenfühler (Attribut `floor_temperature` o. ä. oder Geschwister-Sensor,
Rolle `floor_temp` in `trv_capabilities`) wird automatisch gefunden. Im RC-Modell ist `u` bei
FBH-Zimmern der Öffnungsanteil der Antriebe im Intervall (`floor_cum_on`, 9. Element der Probe).
Nicht im Heizkörper-Check (`heat_check = {"status": "floor"}`), Absenkung immer max. 2 K
(Stufe 26d), Warmup-Stall erst nach `STALL_MIN_MINUTES`.
**Frag deine Heizung (3.0.0):** `ask.py` (HA-frei, unit-getestet): `classify()` (Stichwörter in
10 Sprachen, Reihenfolge consumption → savings → when → problems → why → status → help),
`find_room()`, `answer()` → `{answer, lines, topic, room_id, room, language}` in den zehn
Panel-Sprachen (`_lang()`: unbekannt → Englisch). Alle Sätze stehen in `ask_texts.py` (`T`,
`SOURCE`, `ADJ`, `CATEGORY`, `MODE` – je ein Tupel in `LANGS`-Reihenfolge, gleiche Platzhalter;
Polnisch/Tschechisch schreiben Zeitangaben nach „ab/bis“ als „Beginn: …“, weil `_at()` keine
Fälle kennt). Die Beispielfragen der Hilfe (`HELP_QUESTIONS`) muss `classify()` in jeder Sprache
richtig zuordnen – neue Stichwörter also auch dort testen (`tests/test_ask.py`). `coordinator.build_ask_answer()` baut die Zimmer-/Haus-Momentaufnahme aus
`self.data` (+ `heating`, `eta_minutes` aus dem RC-Modell, `preheat_minutes`). Dienst `ask`
(nur Antwort). Panel: `_showAskModal()`/`_bindAskButtons()` (08_modals.js) – ein Modal, weil das
Dashboard alle 5 s neu zeichnet; Antworten in `[data-no-tr]` (der DOM-Übersetzer lässt sie in
Ruhe). **Neue `source`-Regel = auch Satz in `ask_texts.SOURCE`** (alle zehn Sprachen; Test prüft
alle Labels aus `decision_reason`), neue Hinweis-Art in `ask.room_hints()` + Text in `ask_texts.T`.
**Anlegefühler am Heizkörper (3.0.0):** `radiator_sensors.py` (HA-frei, unit-getestet). Zimmerfelder
`radiator_flow_sensor`/`radiator_return_sensor`; `coordinator._room_radiator_temps()` liefert
`(flow, ret)` nur bei beiden Fühlern und `plausible()` (5–95 °C, Rücklauf nicht deutlich wärmer),
sonst `(None, None)` → überall Rückfall auf die Schätzung. Mit Messung: Leistung =
`radiator_kw × output_factor(vl, rl, raum)` (`energy_manager._update_room_heat_energy`), RC-Modell
bekommt `u`/`factor` aus `measured_output()` (Bezug = voll offener Heizkörper bei diesem Vorlauf,
dieselbe Einheit wie bei geschätzten Zimmern), `_spread_stats` (EMA, persistiert) nur im
Normalbetrieb (wie die Ventilstatistik). `hints()` ab `MIN_SAMPLES` Heizminuten: Bezug = Median
der gemessenen Zimmer (≥ 2), sonst Auslegungsspreizung des Erzeugers; das Ergebnis ersetzt
`hydraulic_hint` dieses Zimmers (`hydraulic_basis = "measured"`), dazu `return_hot`
(Gas/Öl, ≥ 55 °C) und `hp_spread` (Wärmepumpe, > 8 K).
**Vorausschauendes Heizen nach Strompreis (3.0.0):** `price_planner.py` (HA-frei, unit-getestet).
`climate_adjustments._get_price_slots()` liest Stundenpreise heute + morgen (Attribut aus
`tomorrow_attribute()`: today_prices → tomorrow_prices, today → tomorrow, raw_today → raw_tomorrow);
jeder Slot trägt den Durchschnitt seines eigenen Tages, damit „teuer“ (≥ 1,3 × Ø) exakt die Stunden
sind, die die Stundenlogik später absenkt. `plan_room()`: nächste teure Phase ≥ 1 h → nötiger
Vorsprung, damit das Zimmer ohne Heizen nicht unter Soll − Eco-Absenkung fällt
(1R1C-Abkühlung, `a` aus dem RC-Modell, sonst τ = 30 h), Start = Aufheizzeit aus `a`/`b` (+15 min,
sonst 2 h vorher), max. `CONF_PRICE_PREHEAT_MAX_K`, halbe Grad. `rdata["price_preheat"]` (Zimmer),
`price_plan` (Haus, Sensor-Attribut), §14a: `_grid_dimmed` aus `_update_load_shedding()`
(`price_planner.is_dimmed`). Panel: Karte Strompreis (Schalter, Höchstwert, nächste Phase),
Lastabwurf-Karte (§14a), Dashboard-Hinweise, Zimmer-Chip; `ask._price_lines()`.
Ohne Stundenpreise: feste Tarifzeiten `CONF_TARIFF_HIGH_WINDOWS`/`_LOW_WINDOWS` (Text,
`parse_windows()`: `17:00-20:00`, optional Tage davor `Mo-Fr`, über Mitternacht gehört zum Starttag;
die Prüfung im Panel-Handler muss dieselben Regeln haben). `tariff_slots()` baut daraus
Viertelstunden-Slots mit Normaltarif als Bezug (HT 1,5 = immer teuer, NT 0,6 = immer günstig),
`_get_price_forecast_offset_raw()`: Stundenpreise → Tarifzeiten → Schwelle. `self._price_source`
("prices"/"tariff") landet in `price_plan.source`, `tariff_level` im Sensor-Attribut.
**Vorlauftemperatur nach Bedarf (3.0.0, Beta):** `flow_control.py` (HA-frei, unit-getestet) – NICHT
die in 2.0.0 entfernte Vorlauf-PID, sondern ein zusätzliches Ausgangssignal wie das Kessel-Relais.
`energy_manager._update_flow_control()` läuft in Phase 5 direkt nach `_update_boiler_relay()`:
pro heizendem Zimmer `room_flow()` (RC-Modell: nötiger Leistungsfaktor
`factor·(a·(T−außen)+Aufheizrate)/b / HEADROOM`, per EN 442 nach Vorlauf aufgelöst; ohne Modell
`curve_flow()` = Kesselkurve aus `design_flow` + (Soll − 20); FBH mind. 35 °C), Maximum +
`trim_step()` (Ventil-Korrektur ±1 K je 10 min, klingt ab), Grenzen, `to_command()` (Sollwert oder
Abstand zur Kurve, Schritt/Grenzen der Entität), `should_send()` (≥ 1 K, ≥ 10 min, außer ein Zimmer
fängt an). Zustand `_flow_ctrl` (persistiert: sent/flow/trim/mode/entity/target/gateway/ch),
Anzeige `_flow_ctrl_info` → Sensor-Attribut `flow_control` (`kind` = Ziel-Art – `target` ist dort
der berechnete Vorlauf). Aus/keine Außentemperatur: `fallback_command()` (Offset 0 bzw.
Kurvenwert). Ziel-Art `opentherm_gw` (`CONF_FLOW_CONTROL_TARGET`): Gateway aus
`opentherm_gateways()` (Config-Entries, `pick_gateway()`), immer Sollwert, `otgw_commands()` –
Sollwert per `set_control_setpoint`, Heizbetrieb per `set_central_heating_ovrd` an/aus (aus nur,
wenn IHC schon übernommen hat), 0 = zurück an den Thermostat (keine Außentemperatur, Ausschalten). Solange aktiv, nimmt `_current_flow_return()` den
gesendeten Vorlauf statt der Kurve (RC-Modell/Verbrauch). Panel: Karte „Vorlauftemperatur nach
Bedarf“ (Technik), Hinweis im Abgleich (Analyse), `ask._flow_line()`.
**Manuell-Ursache (2.7.1):** `manual_cause.py` (HA-frei). Jeder Thermostat-Befehl von IHC läuft
mit `context=self._ihc_context()` (trv_controller) – **neue climate-Aufrufe immer mit diesem
Context**, sonst hält IHC das Echo für eine Bedienung von Hand. `_setup_trv_listeners()` zählt
Sollwert-Schritte, `_manual_cause_of()` klassifiziert, `_record_manual_trigger()` speichert
(`manual_log` persistiert).
**Sicherheitsmodus (2.7.0):** `_get_sensor_temp()` verwirft Raumthermometer ohne Meldung seit
`SENSOR_STALE_HOURS` (4 h, `last_reported`), `rdata["sensor_failed"]`, Repair `sensor_stale`,
`_sync_external_sensor()` schaltet dann auf `sensor_select_internal` zurück.
**Repairs statt Pop-ups (2.7.0):** Heizperioden- und Warmup-Stall-Hinweise sind Issues
(`heating_period_blocked_<id>`, `warmup_stall_<id>`), Texte in `translations/*.json` → `issues`.

**Panel im Browser prüfen** (ohne HA): Playwright + Mock-`hass` (siehe Git-Historie von 2.6.0) –
alle Tabs in einfach/experte und de/en rendern, JS-Fehler sammeln, Screenshots ansehen.

---

## 15. Prioritätenkette (zentrale Entscheidungsreihenfolge)

> **Backlog 2026-11-02** (Vergleich mit `sandreialexandru/Smart-Heating-Control`, deren Blueprint
> eine flache 9-stufige Prioritätenliste dokumentiert - safety → pause → valve exercise → mode →
> window → manual change → vacation → presence → schedule). IHC hat de-facto eine ähnliche, aber
> deutlich tiefere Kette, die bisher nur über vier verschiedene Methoden verteilt war und nie an
> einer Stelle aufgeschrieben wurde. Dieses Kapitel ist diese Stelle - bei jeder neuen Regel die
> hier einsortiert werden muss: hier **und** am passenden Punkt im Code eintragen.
>
> Die Kette läuft in vier getrennten Phasen: **A) Zieltemperatur** → **B) Nachträgliche
> Modifikatoren** → **C) Anforderung/Demand** → **D) TRV-Sende-Gate**. Eine Regel in Phase A kann
> durch eine spätere Phase noch übersteuert werden - z.B. verwirft Phase D eine in Phase A
> berechnete `target_temp` komplett, wenn ein Fenster offen ist.

### A) Zieltemperatur-Berechnung (`room_logic.py` `_calculate_target_temp()`)

Jede Stufe `return`et sofort - die erste zutreffende gewinnt, alle folgenden werden gar nicht
erst ausgewertet:

1. Systemmodus **Aus** (`system_off`, oder `frost_protection` je nach `CONF_OFF_USE_FROST_PROTECTION`)
2. Systemmodus **Abwesend** (`system_away`)
3. Systemmodus **Urlaub** (`system_vacation`)
4. Systemmodus **Gäste** (`guest_mode`) – seit 3.0.0 nicht, wenn das Zimmer eine Zeitplan-Gruppe
   mit Bedingung „Gäste-Modus“ hat (`_room_has_guest_plan`): dann folgt es diesem Plan (Stufe 16/17)
5. Systemmodus **Heizen erzwungen** (`system_heat`)
6. **Temperaturschwelle** `CONF_ROOM_TEMP_THRESHOLD` (`temp_threshold_override`) – Sicherheits-
   Boden, läuft bewusst VOR den Anwesenheits-Checks (7/8), damit er auch bei "niemand da" greift
7. **Feiertags-Komfort** (`holiday_comfort`, nur `room_mode==auto` + Modus `"comfort"`)
8. **Zimmer-Anwesenheit** leer (`room_presence_away`, nur `room_mode==auto`)
9. **PIR-Abwesenheit** (`pir_absence`, nur `room_mode==auto`)
10. Zimmermodus **Aus** (`room_off`)
11. Zimmermodus **Abwesend** (`room_away`)
12. Zimmermodus **Komfort** (`comfort`, inkl. Boost-Sonderfall `boost`)
13. Zimmermodus **Eco** (`eco`)
14. Zimmermodus **Schlafen** (`sleep`)
15. Zimmermodus **Manuell** (`manual` – fällt ohne gespeicherten Wert auf `auto` zurück und
    läuft dann durch Stufe 16+)
16. **HA-Zeitplan-Entitäten** (`ha_schedule`) bzw. deren Fallback „Außerhalb der Heizzeiten“
    (`ha_schedule_eco`/`_sleep`/`_away` = `ha_schedule_off_mode`, inkl. ETA-Vorheizen `preheat`).
    Reihenfolge seit 3.0.0 über `schedule_manager.pick_schedule_groups()`: erfüllte Bedingung vor
    bedingungslos, eine erfüllte **Plan-Variante** (`condition_replace`) ersetzt die bedingungslosen
    Einträge, unerfüllte fallen weg. Bedingungen: `room_logic._schedule_condition()`
    (`condition_type` entity/calendar+`condition_keyword`/guest/holiday/home/nobody_home)
17. **Internes IHC-Zeitplan** (`schedule`, inkl. Vorheizfenster `preheat`) – Gruppen über
    `_room_schedule_manager()`: Plan-Varianten wie in 16, aber nur an den Tagen, an denen die
    Variante Zeiträume hat; ein Nacht-Zeitraum gehört zum Starttag, sein Teil nach Mitternacht
    kommt aus den Gruppen von gestern (`ScheduleManager(tail_schedules=…)`). Zwischen den
    Zeiträumen eines geplanten Tages: `schedule_eco`/`_sleep`/`_away` (`ha_schedule_off_mode`,
    seit 3.0.0 – vorher fiel das auf 18 = Komfort durch)
18. **Heizkurve** als Default (`heating_curve`) – nur ohne Zeitplan bzw. an Tagen ganz ohne Plan:
    Wohlfühltemperatur des Zimmers. **Komfort-Formel (seit 3.0.0, `_get_room_preset_temps`):**
    `comfort_temp + curve(außen) − curve(CURVE_REFERENCE_OUTDOOR = 10 °C)` – die Kurve liefert nur
    die Wetter-Korrektur (`curve_correction`); vorher ersetzte ihr Wert die Wohlfühltemperatur.
    Standard ist die flache Kurve (+1 K bei −10 °C), siehe Kapitel 10 „Raumtemperatur-Kurve“

### B) Nachträgliche Modifikatoren (`coordinator.py` `_process_room()`, nach A, in dieser Reihenfolge)

19. **Notfrost bei System Aus** (`system_off` + Außentemp <0°C + Raum <10°C + Fenster zu) –
    übersteuert Stufe 1 komplett zu `frost_protection`
20. **Solar-Boost** (additiv, übersprungen bei frost/away/vacation/room_off)
21. **Energiepreis-Offset** (additiv/subtraktiv, gleiche Sperrliste wie 20) – bei §14a-Dimmung
    nur noch subtraktiv (kein Billig-Stunden-Zuschlag); ohne Stundenpreise aus den festen
    Tarifzeiten (Hochtarif = teuer, Niedertarif = günstig)
21a. **Vorheizen vor teurem Strom** (seit 3.0.0, opt-in `CONF_PRICE_PREHEAT_ENABLED`,
    `price_planner.plan_room`): additiv, Bezug ist der Sollwert vor Stufe 21, ein Billig-Zuschlag
    aus 21 wird angerechnet. Nicht bei Manuell, offenem Fenster, §14a-Dimmung, in einer teuren
    Stunde und für Quellen aus `_PRICE_PREHEAT_SKIP` (Fix-Ziele und alle Eco/Schlaf/Abwesend-Quellen)
22. **Schimmelschutz-Boost** (additiv, übersprungen bei frost/away/vacation)
23. **Kälteprognose-Boost** (additiv, gleiche Sperrliste wie 20)
24. **CO₂-Vorheiz-Boost** (+1°C, gleiche Sperrliste wie 20)
24a. **Gefühlte-Temperatur-Anpassung** (`CONF_FELT_TEMP_ADJUSTMENT_ENABLED`, opt-in, additiv,
    gleiche Sperrliste wie 20) – seit 2.7.1 VOR dem Preset-Maximum (vorher danach → „Schlafen
    max. 17“ ergab 18), seit 2.6.0 vor der Demand-Berechnung
    > **Manuell (seit 2.7.1):** Bei `source=="manual"` oder Zimmermodus Manuell (auch ein von Hand
    > verstelltes Thermostat) werden 20–24a komplett übersprungen – ein von Hand gesetzter Wert
    > bleibt exakt. Jede Stufe in B trägt sich über `_note()` in `target_adjustments` ein
    > (`target_base` = Ergebnis aus A) – neue Stufen ebenfalls, sonst erklärt das Panel sie nicht.
24b. Preset-Maximum-Clamp (Eco/Schlaf/Abwesend-Max), danach **Spar-Regler** `CONF_SAVING_OFFSET`
    (seit 2.6.0, subtraktiv, nicht bei Frost/Aus/Abwesend/Urlaub/Manuell/Schwelle/Boost)
25. **Fenster-Restore** (`CONF_WINDOW_RESTORE_MODE=="previous"`) – stellt beim Schließen den
    Wert von VOR dem Öffnen wieder her und **hält** ihn (`_window_restore_hold`, seit 2.6.0), bis
    sich die Basis-Entscheidung aus A (Regel + Zieltemp vor Boosts) ändert. Nicht bei System-/
    Schwellen-/Aus-Regeln
26. **Fenster-Kaskade** (Nachbarraum lüftet zu lange) – senkt ab, übersprungen bei eigenem
    offenem Fenster oder Zimmermodus Aus
26a. **Fenster gekippt, Modus „reduce“** (seit 2.8.0, `window_state.py`) – senkt um
    `CONF_WINDOW_TILT_OFFSET` ab. Modus „open“ (Standard) macht gekippt zu „Fenster offen“ (Stufe 35),
    „ignore“ zu zu; `CONF_WINDOW_TILT_OPEN_AFTER_MINUTES` > 0 lässt langes Kippen als offen zählen
26b. **Taupunkt-Wächter / Duschtrocknung** (seit 2.8.0, `dewpoint_guard.py`,
    `coordinator._apply_dewpoint_guard`) – hebt nur an (`guard_target`, max. +2,5 K bzw. +1,5 K
    beim Trocknen), nicht bei Manuell/Frost/Aus/Boost, aber bewusst auch bei Abwesend/Urlaub.
    Liegt nach dem Preset-Maximum (darf es überschreiten – Sicherheit), außer während der
    Schlafenszeit (`dewpoint_guard_skip_sleep`). Ist er aktiv, entfällt Stufe 22 (Schimmel +1 °C)
26c. **Sonnenprognose** (seit 2.8.0, `solar_forecast.py`, global opt-in) und **Lastabwurf** bzw.
    **§14a-Dimmung** (seit 3.0.0, `CONF_GRID_DIMMING_ENTITY`; mit Lastabwurf zusammen gilt die
    größere Absenkung, Notiz `load_shed` oder `grid_dimming`)
    (`load_shedding.py`, Zustand pro Zyklus in Phase 2 `_update_load_shedding`) – beide
    subtraktiv, nicht bei Manuell/Frost/Aus/Boost/Schwelle/Abwesend/Urlaub; liegen vor 26b
26d. **Absenkung begrenzen** (seit 2.8.0, opt-in, `setback.py`) – hebt Eco/Schlafen auf
    `comfort − recommended_k` an (Zeitkonstante aus RC-Modell, sonst Abkühlrate; Wärmepumpe max 2 K)
    Seit 3.0.0 gilt das für Fußbodenheizungs-Zimmer immer (auch ohne Opt-in), Tiefe höchstens
    `floor_heating.FLOOR_SETBACK_K` (2 K); Quellen auch `schedule_eco`/`schedule_sleep`
27. (seit 2.7.1 nach 24a verschoben: Gefühlte-Temperatur-Anpassung – seit 2.8.0 operative
    Temperatur aus `comfort_physics.py`, abzüglich dessen, was die Heizkurve ggü. 10 °C draußen
    schon anhebt `CURVE_REFERENCE_OUTDOOR` → keine Doppelkompensation)
28. Quantisierung auf 0.5°C-Schritte (`display_target` – das was TRVs tatsächlich bekommen),
    seit 2.7.3 mit Hysterese: der vorige Schritt bleibt, bis |Rohwert − Schritt| ≥ 0,75 Schritt
    (`DISPLAY_TARGET_HOLD_FACTOR`, `_display_target_prev`) – sonst Pendeln 20,5/21/20,5

### C) Anforderung/Demand-Gating (ebenfalls `_process_room()`, nach B, plus Phase 5)

29. Basis-Demand aus Soll/Ist + Totband (`heating_controller.py`)
30. TRV-Ventilposition-Blending (60 % Ventil + 40 % Temperaturdelta, siehe Kapitel 13)
31. **Sicherheits-Gate**: Ist ≥ Soll − Totband → Demand zwingend 0
32. **Optimum-Stop**: Nachlaufwärme reicht voraussichtlich → Demand zwingend 0 (übersprungen bei
    Zimmermodus Aus/Manuell/Komfort). Seit 3.0.0 nur, wenn die vorhergesagte Temperatur am
    Zeitraum-Ende ≥ aktueller Sollwert − Totband − `OPTIMUM_STOP_MAX_DROP` (0,5 K) – vorher
    reichte der (niedrigere) Sollwert des nächsten Zeitraums. Ohne das Totband konnte er nie
    greifen (er läuft nur bei Demand > 0, also unter Soll − Totband). Der Nachfolger ist der
    Zeitraum, der zum Ende-Zeitpunkt laut Plan gilt (sonst „Außerhalb der Heizzeiten“)
33. (Phase 5) **Peak Shaving**: untere 50 % der anfordernden Zimmer auf max. 30 % gedeckelt, nur
    für die konfigurierte Verzögerung nach Heizstart

### D) TRV-Sende-Gate (`_update_phase_apply_trv_setpoints()` – entscheidet ob/was tatsächlich
gesendet wird, unabhängig von A-C, kann deren Ergebnis komplett verwerfen)

34. **Start-Gnadenfrist** (`startup_grace_active`) – IHC sendet seit 2.7.3 **nichts** (Thermostate
    behalten ihren Wert; vorher Frostschutz an alle = zwei Ventilfahrten je Neustart)
34b. **Estrich-Schutz** (seit 3.0.0, nur `heating_type == "floor"`, `floor_heating.protect_step`):
    Boden-/Vorlauffühler ≥ `floor_max_temp` → Thermostate aus und Stellantriebe zu, bis der Fühler
    1 K darunter liegt (`rdata["floor_protect_active"]`, Dashboard-Hinweis). Steht vor Fenster
    offen, damit auch Boost/Schwelle/Durchfluss-Zimmer den Estrich nicht überhitzen
35. **Fenster offen** (Sensor ODER seit 2.6.0 sensorlose Temperatursturz-Erkennung,
    `window_auto_detect.py`) – TRV aus. `CONF_WINDOW_OPEN_TEMP` wird nur gesendet, wenn das Zimmer
    sonst heizen würde (nicht bei 36/39 – vor 2.6.0 bekam ein ausgeschaltetes Zimmer 15 °C)
36. Zimmermodus **Aus** (außer `system_override_active`) ODER Systemmodus **Aus** (außer
    `CONF_OFF_USE_FROST_PROTECTION`) – TRV aus
    (Kalkschutz-Ventilübung: Ventile in `_limescale_in_progress` werden von Phase D und der
    Override-Erkennung komplett übersprungen, bis die Übung endet)
37. **Boost aktiv** – übersteuert Sommerautomatik/inaktive Heizperiode bewusst (zeitlich
    begrenzt, läuft automatisch ab)
38. **Temperaturschwelle** (`temp_threshold_override`) – aus demselben Grund wie Boost
39. **Sommerautomatik** ODER **Heizperiode inaktiv** (außer `CONF_ROOM_IGNORE_HEATING_PERIOD`)
    – TRV aus
40. Sonst: normaler Sollwert-Versand (inkl. `_apply_aggressive_mode` + Peak-Shaving-Clamp)
40b. **Durchfluss-Zimmer** (seit 2.8.0, `CONF_MIN_FLOW_ROOM`, global, Standard leer): dieses
    Zimmer wird bei erlaubter Heizung nie ausgeschaltet (Zimmermodus Aus wirkt nicht), kein
    Coasting; heizt kein anderes Zimmer, Sollwert ≥ Ist + 1 °C (`rdata["min_flow_active"]`).
    Fenster offen schließt es trotzdem
40c. **Gestaffeltes Schließen** (seit 2.8.0): pro Zyklus höchstens `MAX_CLOSES_PER_CYCLE` (2)
    Zimmer mit Sollwert ≥ 1 °C unter dem zuletzt gesendeten (`_stagger_last_target`, nur Zweig 40);
    der Rest wartet einen Zyklus (`rdata["close_deferred"]`) – verhindert Takten des Erzeugers
40a. **Restwärme nutzen** (seit 2.7.0, `afterheat.py` + `coordinator._update_afterheat()`): nur in
    Zweig 40 – heizt das Zimmer und liegt es weniger als den gelernten Nachlauf unter Soll, wird
    der gesendete Sollwert auf `coast_setpoint()` gesenkt (Ventil früher zu). Gelernt wird immer
    (außer bei 35–39), nur mit Raumthermometer + Hardware-Heizsignal (Ventil > 8 % / hvac_action)
    – seit 2.7.2 nie bei `source` manual/boost/temp_threshold_override, und ein steigender
    Sollwert beendet das Coasting (`coast_step` merkt sich `target`)

### Wo eine neue Regel einsortiert wird

- Betrifft sie **nur die Zieltemperatur** (fixer Wert, der alles andere ersetzt)? → neue Stufe
  in A, nach Priorität einsortiert (höher = früher im `if`-Baum)
- Ist sie ein **additiver/subtraktiver Boost/Offset** auf eine bereits berechnete Zieltemperatur?
  → neue Stufe in B, meist mit derselben "nicht bei frost/away/vacation(/room_off)"-Sperrliste
- Beeinflusst sie **ob überhaupt geheizt wird** (Demand), nicht die Zieltemperatur selbst? →
  Stufe in C
- Entscheidet sie **ob der TRV-Befehl überhaupt gesendet wird** (Hardware-Ebene, z.B. Fenster,
  Sommer, Start)? → Stufe in D

> Die geplante Kindersicherung (siehe Backlog oben) ist ein Beispiel für eine neue Regel in
> Phase D: sie muss so hoch wie möglich stehen (direkt nach der Start-Gnadenfrist, noch vor
> Fenster-offen) – ein gesperrtes Zimmer darf von IHC überhaupt nicht mehr angefasst werden,
> auch nicht um es bei offenem Fenster abzuschalten (das wäre ja ebenfalls eine Zustandsänderung).
