# Roadmap – Intelligent Heating Control

Diese Datei dokumentiert was bereits umgesetzt ist und welche Ideen für kommende Releases
auf dem Tisch liegen.

> **Hinweis zur Versionierung:** Frühere Versionen dieser Datei haben Features fest an
> Versionsnummern gebunden („Version 1.6", „Version 3.0", …). Diese Leiter ist überholt:
> Der Großteil der damals geplanten Funktionen ist inzwischen ausgeliefert, und der real
> erschienene Release **2.0.0** (TRV-only – Heizungsschalter-/Switch-Modus, Wärmeerzeuger-Modus
> und aktive Kühlung entfernt, erster Release seit v1.9.2) hatte mit den damals so benannten
> Meilensteinen nichts zu tun. Diese Roadmap arbeitet deshalb mit Prioritäts-Buckets statt mit
> Versionsversprechen. Aktueller Stand des Codes: **3.0.0** (in Arbeit, noch nicht veröffentlicht).

> **Architektur-Kontext:** IHC steuert ausschließlich **Thermostatventile (TRVs)** direkt.
> Es gibt keinen zentralen Heizungsschalter-Modus, keine Vorlauftemperatur-PID-Regelung,
> keinen Wärmeerzeuger-/Heizkreis-Modus und keine aktive Kühlung mehr. Alle Ideen unten sind
> mit dieser TRV-only-Architektur verträglich.

---

## 🧩 3.0.0, Teil 1 – Zeitpläne, Einstellungen, Raumtemperatur-Kurve ✅ (umgesetzt, noch nicht veröffentlicht)

- Wochenplan-Zeiträume mit Modus (Komfort/Eco/Schlafen/Abwesend) statt fester Gradzahl,
  „Außerhalb der Heizzeiten“ wählbar, jedes Zimmer heizt auf seine eigene Wohlfühltemperatur
  (die Raumtemperatur-Kurve liefert nur noch die Wetter-Korrektur um 10 °C).
- Plan-Varianten („Kids da“ ersetzt den normalen Plan an ihren Tagen) und mehr Bedingungen:
  Kalender-Termin mit Stichwort, Gäste-Modus, Feiertag/Ferien, jemand/niemand zu Hause.
- Einstellungen neu gegliedert, Raumtemperatur-Kurve als Wetter-Zuschlag (auch in °C für ein
  Beispiel-Zimmer), Backup in einem Schritt.
- Fehlersuche über das ganze Repository, siehe CHANGELOG 3.0.0.
- Update-Assistent: zeigt nach dem Update pro Zimmer „bisher → ab jetzt“, Wohlfühltemperatur
  direkt anpassbar, flache Kurve mit einem Klick.
- Ungespeicherte Änderungen im Zimmer werden markiert, IHC fragt vor dem Verlassen.
- Wochenplan aller Zimmer (Heatmap) mit „Was wäre wenn“ (Gäste, Kids da, niemand zu Hause …).
- Hinweise aufs Handy mit Knöpfen (erinnern, 1 h heizen, zurück auf Auto), Ruhezeit, nur zu Hause.
- Heizkörper-Check für kalte Tage: reicht jeder Heizkörper bei −12 °C, nötige Vorlauftemperatur,
  „passt eine Wärmepumpe?“, Heizlast, Bericht für den Heizungsbauer (Punkt 1 aus Teil 2).
- Fußbodenheizung (Beta): Stellantriebe im Takt (Vorsteuerung aus RC-Modell + PI-Regler,
  Pulsweiten mit Mindestzeiten), Estrich-Schutz, flache Absenkung (Punkt 5 aus Teil 2).
- „Frag deine Heizung“: Fragen in Alltagssprache aus IHCs eigenen Daten beantworten – Panel,
  Dienst `ask`, Sprach-Blueprint (Punkt 6 aus Teil 2).
- Vor-/Rücklauffühler am Heizkörper: gemessene Spreizung für Abgleich, Wärmeabgabe und
  Heizkörper-Check, Hinweise zu Rücklauf (Brennwert) und Spreizung (Wärmepumpe) (Punkt 4 aus Teil 2).
- Vorausschauendes Heizen nach Strompreis und §14a-Dimmung (Punkt 3 aus Teil 2).
- Vorlauftemperatur nach Bedarf, Beta (Punkt 2 aus Teil 2).

Ursprünglich als 3.0.0 geplant; wegen des Umfangs wird daraus der erste Teil von 3.0.0.
Die Anlagen-Themen unten folgen als Teil 2 ebenfalls in 3.0.0.

---

## 🚀 3.0.0, Teil 2 – Heizkörper- & Anlagen-Manager (geplant)

3.0.0 wird keine weitere Funktionsliste, sondern ein **neues Kapitel**: IHC versteht dann nicht
mehr nur Zimmer und Thermostate, sondern die ganze Heizungsanlage – Heizkörper, Fußbodenheizung,
Wärmeerzeuger, Vorlauf. Eigene Ankündigung (README, HACS, Community-Beitrag), überarbeitete
Oberfläche und Einrichtungsassistent für die Anlage.

Ergebnis der Heizungsbauer-Durchsicht (2026-11-29). Alles, was in die Anlage eingreift, kommt als
**Beta** mit harten Grenzen und ist standardmäßig aus. Der Entwickler kann es in einer
Mietwohnung nicht an echten Kesseln/Wärmepumpen testen – **Rückmeldungen über die Issue-Vorlage
„🧪 Beta-Rückmeldung“** entscheiden, wann etwas aus der Beta kommt. Reihenfolge = Priorität:

1. ✅ **Heizlast- und Heizkörper-Check** (nur Hinweise, umgesetzt in Teil 1: `heat_load.py`,
   Tab „Analyse“, Dienst `heat_check_report` mit Markdown-Bericht). Mit Anlegefühlern (Punkt 4)
   rechnet er mit den gemessenen Wassertemperaturen. Offen: PDF statt Markdown.
2. ✅ **Bedarfsgeführte Vorlauftemperatur** über OpenTherm Gateway, EMS-ESP, ebusd oder
   Wärmepumpen-Integrationen: das am meisten fordernde Zimmer bestimmt den Vorlauf, mit festen
   Ober-/Untergrenzen und Rückfall auf die Kesselkurve (umgesetzt in Teil 1 als Beta:
   `flow_control.py`, Ziel `number`/`input_number`/`script` oder das OpenTherm Gateway direkt
   (`opentherm_gw.set_control_setpoint`, Heizbetrieb aus ohne Wärmebedarf, 0 = zurück an den
   Thermostat), Sollwert oder Kurvenverschiebung, Ventil-Korrektur). Offen: Rückmeldungen echter
   Anlagen, Vorlauf je Heizkreis (Mischer).
3. ✅ **Vorausschauendes Heizen** nach Strompreis und §14a EnWG (Dimmung) auf Basis des RC-Modells
   (umgesetzt in Teil 1: `price_planner.py`): Vorheizen vor teuren Phasen, so weit wie das Zimmer
   laut Modell durchhält, Preise von heute und morgen; §14a-Dimmsignal senkt ab und sperrt
   Vorheizen; ohne Stundenpreise feste Hoch-/Niedertarif-Zeitfenster (HT/NT-Tarif, zeitvariable
   Netzentgelte nach §14a Modul 3). Offen: Abwägung gegen die Mehrverluste beim Vorheizen.
4. ✅ **Vor-/Rücklauffühler am Heizkörper** (Anlegefühler, umgesetzt in Teil 1:
   `radiator_sensors.py`): gemessene Spreizung → hydraulischer Abgleich aus der Spreizung statt
   aus der Ventilstellung, gemessene Wärmeabgabe für Verbrauch, RC-Modell und Heizkörper-Check,
   Hinweise zu heißem Rücklauf (Brennwert) und großer Spreizung (Wärmepumpe). Offen: zentraler
   Rücklauffühler am Erzeuger, Durchflussmessung (echte Wärmemenge statt Leistungsfaktor).
5. ✅ **Fußbodenheizung** (Beta, umgesetzt in Teil 1: `floor_heating.py`): eigener Regeltyp pro
   Zimmer für Stellantriebe (`switch.*`/`valve.*`/`input_boolean.*`) und FBH-Thermostate –
   Vorsteuerung aus dem RC-Modell + PI-Regler, Pulsweiten im 20-min-Takt mit Mindestzeiten,
   Estrich-Schutz über Boden-/Vorlauffühler, Absenkung höchstens 2 K. Auch gemischt (Bad FBH,
   Rest Heizkörper). Offen: Vorlauftemperatur je Heizkreis (Mischer), Pumpe pro Verteiler,
   Rückmeldungen aus echten Anlagen.
6. ✅ **„Frag deine Heizung“** (umgesetzt in Teil 1: `ask.py`, Dienst `ask`, Panel, Sprach-Blueprint) –
   erklärt Entscheidungen, Aufheizzeit, Verbrauch, Ersparnis und Probleme in Alltagssprache,
   ohne KI. Antworten in allen zehn Panel-Sprachen (Texte in `ask_texts.py`).
7. ✅ **Einrichtungsassistent für die Anlage** (umgesetzt in Teil 1: „🧰 Anlage einrichten“ in
   Einstellungen → Grundlagen): Wärmeerzeuger, Heizkörper/Fußbodenheizung pro Zimmer mit
   Stellantrieb, Auslegungs-Vorlauf, Kessel-/Pumpen-Relais, Vorlauf nach Bedarf (Entität oder
   OpenTherm Gateway) – nur vorhandene Einstellungen, ein Speichervorgang.

---

## ✅ Bereits umgesetzt

### Kernfunktionen

- [x] Außentemperaturgeführte Heizkurve mit konfigurierbaren Stützpunkten
- [x] Wöchentliche Zeitpläne mit Tagesgruppen und Temperatur-Offsets
- [x] HA Schedule-Integration (`schedule.*`-Entities pro Zimmer, inkl. Bedingungsentität)
- [x] `ha_schedule_off_mode`: einstellbarer Fallback bei keinem aktiven HA-Zeitplan
- [x] Mehrere TRVs/Thermostate pro Zimmer
- [x] Mehrere Fenstersensoren pro Zimmer, event-getriebene Fenstererkennung
- [x] Fenster-Restore-Modus (Sollwert aus Zeitplan oder Wert vor dem Öffnen)
- [x] Fenster-Kaskade: Nachbarräume senken ab wenn ein Zimmer zu lange lüftet
- [x] Boost-Funktion (zeitlich begrenzter Komfortmodus)
- [x] Nachtabsenkung (sonnenstandsbasiert)
- [x] Frostschutz-Temperatur (greift auch im OFF-Modus)
- [x] Sommerautomatik inkl. externem Schalter und Kälteprognose-Frühstart
- [x] Alle Preset-Temperaturen outdoor-geregelt (Komfort/Eco/Schlaf/Abwesend mit Offset + Maximum)
- [x] Solar-Überschuss-Heizung (Temperatur-Boost bei Solarüberschuss)
- [x] Dynamischer Strompreis (Eco-Modus bei hohem Preis) + Energiepreis-Chart
- [x] Schimmelschutz pro Zimmer (Luftfeuchtigkeit + Taupunkt)
- [x] CO₂-Überwachung + Lüftungsempfehlung
- [x] Energieverbrauchsschätzung pro Zimmer (Laufzeit × `radiator_kw`, alternativ HKV-Sensor)
- [x] Backup & Restore (JSON-Export/Import), Reset gelernter Werte und Statistiken
- [x] HACS-Kompatibilität (icon.png 256×256, `strings.json`)

### TRV-Steuerung

- [x] Ventilposition als primäres Anforderungssignal (60 % Ventil / 40 % Temperaturdelta)
- [x] Kompatibel mit `valve_position` (Zigbee2MQTT), `position` (Z-Wave), `pi_heating_demand` (Eurotronic)
- [x] Setpoint-Quantisierung auf 0,5 °C-Schritte → weniger Funk-Traffic, längere Akkulaufzeit
- [x] Bestätigungs-basierte Override-Erkennung (kein falsches „manuell" nach Zeitplanwechsel)
- [x] Manueller Override mit Auto-Reset zum nächsten Zeitplan-Eintrag
- [x] TRV-Temperatur-Blending (`trv_temp_weight` / `trv_temp_offset`)
- [x] **TRV-Offset-Kalibrierungsassistent**: sammelt im Leerlauf (Heizung aus, Fenster zu) die
      Differenz Raumsensor↔TRV und schlägt im Analyse-Tab einen passenden `trv_temp_offset` vor,
      statt ihn raten zu lassen (`trv_suggested_offset`, rein informativ)
- [x] Laufzeitmessung folgt dem realen Heiz-Signal des TRVs statt einer berechneten Anforderung
- [x] TRV-Batteriestatus mit Warnschwelle im Dashboard
- [x] Startup-Gnadenfrist für Zigbee/Z-Wave-Sensoren nach HA-Neustart

### Anwesenheit, Urlaub & Gruppen

- [x] **Anwesenheitserkennung** (`person.*` / `device_tracker.*`) mit Verzögerung vor Auto-Away
- [x] **Zimmer-spezifische Anwesenheit** (`CONF_ROOM_PRESENCE_ENTITIES`) – z. B. Büro nur heizen
      wenn jemand im Homeoffice ist
- [x] **Urlaubs-Assistent**: Abwesenheitszeitraum (`vacation_start` / `vacation_end`),
      Kalenderintegration (`vacation_calendar` + Stichwort) und **Rückkehr-Vorheizung**
      (`vacation_return_preheat_days`, Status `return_preheat_active`)
- [x] **Gäste-Modus** mit konfigurierbarer Dauer
- [x] **Heizgruppen**: mehrere Zimmer zu einer Gruppe zusammenfassen, Gruppen-Modus-Wechsel –
      Services `add_group`, `remove_group`, `update_group`, `set_group_mode` + `groups`-Attribut
- [x] **Feiertags- & Schulferienkalender**: `holiday_calendar` + `holiday_schedule_mode`
      (`weekend` | `comfort`) – kein manuelles Umschalten an Feiertagen mehr
- [x] **Geo-Fencing / ETA-basierte Ankunftsheizung**: `eta_preheat_enabled`,
      `eta_preheat_threshold_minutes`, `eta_preheat_minutes` – Heizstart getimed auf die Ankunft
- [x] Mehrere Komfort-Verlängerungs-Auslöser (`comfort_extend_entries`)
- [x] Heizperiode-Entity (`heating_period_entity`) als globaler Winter-/Sommer-Schalter

### Intelligente Heizoptimierung

- [x] **Optimum Start** (`CONF_OPTIMUM_START_ENABLED`): IHC lernt die Aufheizzeit je Zimmer
      getrennt nach Außentemperatur-Bucket (`warmup_curve`, `avg_warmup_minutes`) und startet
      spätestmöglich, damit der Raum pünktlich warm ist – ersetzt das fixe `preheat_minutes`
- [x] **Optimum Stop**: schaltet ein Zimmer bereits vor dem Zeitplan-Ende ab, wenn die
      Zieltemperatur laut gelernter Abkühlrate bis dahin ohnehin gehalten wird
      (`optimum_stop_active`, `optimum_stop_minutes`, `optimum_stop_predicted`)
- [x] **Anforderungs-Heatmap pro Zimmer**: gleitender Durchschnitt (EMA) der Heizanforderung
      nach Wochentag und Uhrzeit, gelernt über mehrere Wochen (`demand_heatmap`), sichtbar im
      Analyse-Tab
- [x] **Thermische Masse pro Zimmer**: gelernte Abkühlrate (`avg_cooling_rate`, °C/h je °C
      Differenz innen/außen) für präzisere Start-/Stopp-Zeitpunkte
      *(nicht zu verwechseln mit der in 2.0.0 entfernten aktiven Kühlung – das ist ein
      Lernmodell, keine Kühlfunktion)*
- [x] **Peak Shaving** (`peak_shaving_enabled`, `peak_shaving_delay_minutes`): Wenn mehrere
      Zimmer gleichzeitig in die Anforderung gehen, wird die untere Hälfte (nach aktueller
      Anforderung sortiert) für die konfigurierte Verzögerung auf max. 30 % gedeckelt, statt
      alle TRVs zeitgleich aufzureißen
- [x] **CO₂-prädiktive Lüftungsplanung**: `co2_ventilation_eta_minutes` prognostiziert wann
      Lüften nötig wird; kurz davor leichter Vorheiz-Boost gegen den Kälteschock
- [x] **Gefühlte Temperatur / Komfortindex**: `felt_temperature` aus Raumtemperatur +
      Luftfeuchtigkeit, eigene Entität `IHCRoomFeltTempSensor` pro Zimmer
- [x] Kälteprognose-Frühstart aus der Wettervorhersage + Kälte-Boost
- [x] Adaptives Vorheizen

### Diagnose & UI

- [x] **Defekte-TRV-Erkennung**: `IHCStuckValveSensor` je Zimmer, `stuck_valve_timeout` –
      Alarm wenn ein Ventil trotz Anforderung nicht reagiert
- [x] **Temperaturverlauf-Graph pro Zimmer**: SVG-Chart mit 7-Tage-History (Ist + Soll,
      `temp_history` / `target_history`) als Sub-Tab im Zimmer-Detail
- [x] Pro-Zimmer HA-Geräte (`via_device` verlinkt alle Zimmer mit dem Hub)
- [x] Eigene Sensor-Entitäten pro Zimmer (Luftfeuchtigkeit, gefühlte Temperatur, Laufzeit, …)
- [x] Dashboard mit Hero-Bereich, Override-Banner, Kaskade-Alerts, Batterie-Chips
- [x] Zeitpläne + Wochenansicht + Verlauf als Sub-Tabs im Zimmer-Detail
- [x] **Wochenplan aller Zimmer** (Heatmap, 3.0.0) mit „Was wäre wenn“ für Plan-Bedingungen
- [x] **Raumtemperatur-Kurven-Simulation**: Schieberegler „bei −15 °C draußen“ im Kurven-Tab
- [x] **Schlaf-Temperaturprofil** (`sleep_temp_profile`): Kurve über die Nacht statt fixem Abzug
- [x] **Rollosteuerung / passive Solarnutzung** (2.1, Tageszyklus seit 2.6.0)
- [x] **Lovelace-Karten** `ihc-dashboard-card` und `ihc-room-card` (im Paket enthalten)
- [x] Diagnose-Tab mit Live-ETA-Status, Energiepreis-Chart und Sensor-Übersicht
- [x] Analyse-Tab pro Zimmer: Anforderungs-Heatmap, Optimum-Start-Lernkurve, Optimum-Stop-Status
- [x] **Wärmebrücken-Erkennung**: vergleicht die gelernte Abkühlrate (`avg_cooling_rate`) eines
      Zimmers mit dem Durchschnitt der übrigen Zimmer; kühlt es ≥1,8× schneller aus, erscheint
      ein Hinweis im Analyse-Tab (`thermal_bridge: {suspected, ratio}`, rein informativ)
- [x] Config-Flow und Frontend-Modale vollständig synchronisiert (Add-Room = Edit-Room)
- [x] Alle Services vollständig in `services.yaml` dokumentiert

### Architektur (2.0.0)

- [x] **TRV-only**: Heizungsschalter-/Switch-Modus, Klimabaustein (Hysterese,
      Min-Ein-/Ausschaltzeiten), adaptive Heizkurve, Vorlauftemperatur-PID und der nie
      fertiggestellte Wärmeerzeuger-Modus entfernt; `binary_sensor`-Plattform ergänzt
- [x] **Kühlung entfernt**: aktive Kühlung (`enable_cooling`, `cooling_switch`,
      `cooling_target_temp`, Systemmodus `cool`) gestrichen – TRVs können nicht kühlen

---

## 🔜 Kurzfristig geplant

### Konfigurations-Assistent (Setup Wizard)

- [x] Willkommensbildschirm und **automatische Zimmer-Erkennung** aus den HA-Bereichen
      (Thermostate, Temperatur-, Feuchte- und Fenstersensoren, seit 2.6.0)
- [x] **Anlage einrichten** (3.0.0): Wärmeerzeuger, Heizkörper/Fußbodenheizung pro Zimmer,
      Auslegungs-Vorlauf, Kessel-Relais, Vorlauf nach Bedarf – Schritt für Schritt
- [ ] Gebäudetyp-Auswahl (Altbau / Neubau / Passivhaus) → vorbelegte Raumtemperatur-Kurve
- [ ] Test-Modus: „Alles korrekt verbunden?" mit visueller Prüfung

### Multi-Zonen-Anwesenheit

- Verschiedene Heimzonen (Hauptwohnsitz, Wochenendhaus) getrennt auswertbar
- Baut auf der bereits vorhandenen zimmerspezifischen Anwesenheit auf

---

## 💡 Mittelfristige Ideen

### Erweiterte Anomalie-Erkennung

- **Energieanomalie**: „Diese Woche 40 % mehr Verbrauch als der Durchschnitt – Ursache?"
- **Push für weitere Diagnose-Alarme** (Ventil klemmt, Sensor ausgefallen, Batterie leer) –
  die Grundlage gibt es seit 3.0.0 (`push.py`, Karte „📱 Aufs Handy“), es fehlen nur die Arten
- Baut auf der bestehenden Stuck-Valve-/Sensor-/Wärmebrücken-Erkennung auf

### Gebäude-thermisches Modell

- IHC lernt das thermische Verhalten des gesamten Gebäudes statt nur einzelner Zimmer
- Schätzt automatisch die Wärmedämmung (effektiver U-Wert)
- Prognose: „Bei −2 °C außen und Heizung aus kühlt das Wohnzimmer in ~3 h unter 18 °C"

### Erweiterte Hardware-Anbindung

- **Zigbee2MQTT**: erweiterte TRV-Unterstützung mit Direktkopplung (herstellerspezifische Attribute)
- **MQTT Discovery**: automatische Erkennung neuer TRVs
- **Matter/Thread**: zukunftssichere Smart-Home-Integration

---

## 🔭 Langfristig / unklar

### KI-basierte Temperaturvorhersage

- Lokales ML-Modell (TFLite / scikit-learn), keine Cloud-Abhängigkeit
- Trainiert auf Wettervorhersage, Belegungsmuster und historische Heizzeiten
- Proaktives Anpassen: „Laut Modell wird das Wohnzimmer morgen früher kalt – 30 min früher starten"

### Smart Grid & Demand Response

- Integration mit Smart-Grid-Tarifsignalen (§ 14a EnWG)
- Lastverschiebung für netzkonforme Steuerung
- Teilnahme an aggregierten Demand-Response-Programmen

### Direkte KNX-Aktor-Unterstützung

- Sehr niedrige Priorität, unklarer Bedarf
- Gemeint ist ausschließlich das direkte Ansteuern von KNX-Stellantrieben als Alternative zu
  Zigbee/Z-Wave-TRVs – **nicht** der gestrichene Wärmeerzeuger-Modus mit Heizkreisen,
  Mischventilen und KNX-Raumreglern
- Voraussetzung: die KNX-Aktoren müssten sich wie ein TRV verhalten (Sollwert + Rückmeldung)

### Community & Ecosystem

- **Konfigurations-Templates**: Vorlagen für Altbau, Neubau, Passivhaus teilen
- **Heizkurven-Community**: bewährte Kurven für gängige Heizsysteme teilen

---

## Bekannte Einschränkungen

- [ ] **Keine aktive Kühlung**: IHC steuert TRVs, und TRVs können nicht kühlen. Ein Kühlmodus
      ist nicht geplant. Passive Ansätze (Beschattung über die Rollosteuerung) sind die
      einzige angedachte Richtung.
- [ ] Config-Flow Heizkurven-Editor: auf 7 Punkte limitiert — Frontend-Editor empfohlen
- [x] Zeitplan-Persistierung: ungespeicherte Änderungen werden markiert, IHC fragt vor dem Verlassen (3.0.0)
- [ ] Kein Support für mehrere separate Config Entries (nur eine IHC-Instanz pro HA-Instanz)

---

*Zuletzt aktualisiert: 2026-12-12*

*Beiträge und Feature-Requests sind herzlich willkommen über [GitHub Issues](https://github.com/Jedrimos/intelligent-heating-control/issues)*
