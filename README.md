# 🌡️ Intelligent Heating Control (IHC)

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)
[![HA Version](https://img.shields.io/badge/HA-2024.2%2B-blue.svg)](https://home-assistant.io)
[![Version](https://img.shields.io/badge/Version-3.0.0-green.svg)](CHANGELOG.md)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Die intelligente Mehrzimmer-Heizungssteuerung für Thermostat-Ventile (TRVs) in Home Assistant.**

[![In Home Assistant öffnen und installieren](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Jedrimos&repository=intelligent-heating-control&category=integration)

IHC macht aus einzelnen, voneinander nichts wissenden Heizkörperthermostaten ein zusammenhängendes,
lernendes Heizsystem: außentemperaturgeführte Solltemperaturen, Zeitpläne pro Zimmer, Fenster- und
Anwesenheitserkennung, Schimmel- und CO₂-Schutz, Urlaubs- und Gästebetrieb, Wetterprognose –
und ein vollwertiges eigenes Dashboard-Panel in der HA-Seitenleiste.

**Das Grundprinzip:** IHC berechnet für jedes Zimmer laufend die richtige Solltemperatur und schreibt sie
**direkt auf die TRVs des Raums** – es gibt keinen zentralen Kessel-Schalter und keine Aggregation dazwischen.
**Alle Preset-Temperaturen** (Komfort / Eco / Schlaf / Abwesend) gehen von der Wohlfühltemperatur
des Zimmers aus; die Raumtemperatur-Kurve gibt bei Kälte einen kleinen Zuschlag (Wetter-Korrektur,
0 K bei 10 °C draußen). Eco, Schlaf und Abwesend sind ein konfigurierbarer Abzug von der
Komforttemperatur, jeweils mit einstellbarer Obergrenze. Zusätzlich lernt IHC pro Zimmer die
**Aufheizzeit** und die **thermische Masse**, um Zeitpläne punktgenau statt pauschal vorzuheizen.

---

## ✨ Highlights

| Feature | Beschreibung |
|---------|-------------|
| 🎯 **TRV-Direktsteuerung** | Jedes Ventil bekommt seinen eigenen berechneten Sollwert – inklusive Erkennung manueller Eingriffe am Thermostat mit Auto-Reset |
| 📈 **Raumtemperatur-Kurve** | Wetter-Zuschlag auf die Wohlfühltemperatur jedes Zimmers (0 K bei 10 °C draußen) – alle Presets folgen ihm |
| 📅 **Zeitpläne** | Wöchentliche Zeitpläne + HA `schedule.*` Entities als Heizplan pro Zimmer |
| 🚪 **Multi-TRV** | Mehrere Thermostate + Fenstersensoren pro Zimmer |
| 🪟 **Fenstererkennung** | Ereignisgesteuert (keine Abfrageverzögerung), mit Reaktions- und Schließverzögerung – optional auch **ohne Sensor** per Temperatursturz-Erkennung |
| 🌊 **Fenster-Kaskade** | Lüftet ein Zimmer zu lange, senken konfigurierbare Nachbarräume automatisch ab |
| 🪟 **Rollläden wie Loxone** | Nachts dämmen, morgens öffnen wenn die Sonne kommt, Sonnenwärme nutzen, erst bei Überhitzung beschatten – wolkenabhängig, Markisen-tauglich |
| 💶 **Heizkosten sparen** | Spar-Regler, Fenster-offen-Erinnerung, Zeitplan-Vorlagen, automatische Abwesenheit über HA-Personen |
| 🌍 **10 Sprachen** | Deutsch, Englisch, Französisch, Niederländisch, Spanisch, Italienisch, Polnisch, Tschechisch, Dänisch, Schwedisch – folgt der HA-Sprache; Probleme erscheinen unter Einstellungen → Reparaturen |
| 🛋️ **Komfort** | „Mir ist kalt/warm“-Knopf, der dazulernt · warm aufwachen mit dem Handy-Wecker · Lieblingstemperatur pro Person · Raumfühler ins Thermostat |
| 🔎 **Thermostat-Erkennung** | IHC erkennt Modell und Fähigkeiten (Ventilstellung, Fühlereingang, Schrittweite) und stellt sich darauf ein |
| ⚡ **Ehrlicher Verbrauch** | Physikalisches Modell (EN 442, Vorlauftemperatur, Ventilöffnung, Wirkungsgrad/JAZ), optional mit echtem Zähler kalibriert |
| 🏠 **Nebenraum-Modus** | Bad, WC, Küche, Schlafzimmer: heizt nur so viel, dass Fenster und Ecken trocken bleiben (Taupunkt-Wächter), erinnert erst ans Lüften, trocknet nach dem Duschen |
| 🪟 **Gekippte Fenster** | Fenstergriff-/Kippsensoren: gekippt wie offen, nur absenken oder ignorieren – Dauerkippen zählt nach X Minuten als offen |
| ☀️ **Sonnenprognose** | An sonnigen Tagen heizen Südzimmer vor der Sonne weniger – die Sonne heizt gratis |
| 💡 **Zeitplan-Vorschlag** | Lernt aus Bewegungsmelder/Anwesenheit, wann ein Zimmer genutzt wird, und schlägt den passenden Zeitplan vor |
| 🎚 **Direkte Ventilsteuerung** | Für Thermostate mit einstellbarer Öffnung (Sonoff TRVZB): IHC gibt die Öffnung vor |
| ⚡ **Lastabwurf** | Elektrische Heizung: über der Leistungsgrenze alle Zimmer kurz zurücknehmen |
| 🗣 **Sprachbefehle** | Blueprint für den HA-Sprachassistenten: „Mir ist kalt im Bad“, „Bad aufheizen“ |
| 🔬 **Raumphysik** | Gefühlte Temperatur nach ISO 7730 (kalte Wände statt Luftfeuchte), Schimmel-Index nach VTT-Modell, gelerntes RC-Wärmemodell pro Zimmer, Absenkungs-Berater (Wärmepumpe!), gedämpfte Außentemperatur nach EN 16798 |
| ♨️ **Restwärme nutzen** | Lernt, wie stark jeder Heizkörper nachheizt, und schließt das Ventil entsprechend früher |
| 💶 **Spar-Bilanz & Monatsbericht** | Was IHC wodurch gespart hat (kWh/€), monatlich als Benachrichtigung |
| 🔧 **Hydraulik-Check** | Erkennt schlecht versorgte Zimmer und eine zu hohe Vorlauftemperatur |
| 🔥 **Heizkörper-Check** | Reicht jeder Heizkörper bei −12 °C? Nötige Vorlauftemperatur, „passt eine Wärmepumpe?“, Heizlast – gemessen statt geschätzt, mit Bericht für den Heizungsbauer |
| ♨️ **Fußbodenheizung (Beta)** | Stellantriebe im Takt statt an/aus, Estrich-Schutz über Boden- oder Vorlauffühler, flache Absenkung – auch gemischt mit Heizkörpern |
| 💬 **Frag deine Heizung** | „Warum ist es im Bad kalt?“, „Wann ist das Wohnzimmer warm?“, „Wie viel habe ich heute verbraucht?“ – IHC antwortet aus seinen eigenen Daten, ohne KI und ohne Internet, in allen zehn Sprachen; auch per Sprachassistent |
| ♨️ **Vor- und Rücklauf messen** | Zwei Anlegefühler am Heizkörper: IHC misst die Spreizung, gleicht die Zimmer danach ab (wer bekommt zu wenig Heizwasser?), rechnet die Wärmeabgabe aus echten Wassertemperaturen und warnt bei zu heißem Rücklauf (Brennwert) oder zu großer Spreizung (Wärmepumpe) |
| 💶 **Vorausschauend nach Strompreis** | Mit Tibber/Nordpool-Stundenpreisen oder festen Hoch-/Niedertarif-Zeiten (HT/NT, §14a Modul 3) heizt IHC vor teuren Stunden gerade so weit vor, wie jedes Zimmer laut gelerntem Modell durchhält; §14a-Dimmung des Netzbetreibers senkt automatisch ab |
| 🌡️ **Vorlauf nach Bedarf** (Beta) | Kessel oder Wärmepumpe mit einstellbarem Vorlauf (OpenTherm Gateway direkt, EMS-ESP, ebusd …): das Zimmer, das das wärmste Wasser braucht, bestimmt den Vorlauf – so warm wie nötig, so kühl wie möglich |
| 📱 **Hinweise aufs Handy** | Push über die HA-App mit Knöpfen (in 30 min erinnern, 1 h heizen, zurück auf Auto), Ruhezeit |
| ⚠️ **Sicherheitsmodus** | Eingefrorene oder ausgefallene Raumthermometer werden erkannt, das Thermostat übernimmt |
| 🧩 **Für Einsteiger & Bastler** | Zimmer werden automatisch aus HA-Bereichen erkannt, der Assistent „Anlage einrichten“ fragt Heizungsart, Fußbodenheizung, Vorlauf und Kessel-Relais Schritt für Schritt ab; einfache Ansicht mit dem Nötigsten, Expertenansicht mit allem. Ohne Außensensor → Wettervorhersage, ohne Fensterkontakt → Temperatursturz-Erkennung |
| 🩺 **Diagnose-Download** | Konfiguration + Live-Entscheidung pro Zimmer als JSON für Bug-Reports (Geräte & Dienste → IHC → ⋮) |
| 🧠 **Optimum Start** | IHC lernt die Aufheizzeit je Außentemperatur und startet exakt so früh wie nötig |
| ⏹ **Optimum Stop** | Schaltet ein Zimmer vor Zeitplan-Ende bereits ab, wenn die Zieltemperatur bis dahin trotzdem gehalten wird |
| 🔥 **Anforderungs-Heatmap** | Lernt pro Zimmer und Wochentag/Uhrzeit, wann typischerweise geheizt wird (Analyse-Tab) |
| 🧱 **Thermische Masse** | Gelernte Abkühlrate pro Zimmer – Betonwände brauchen weniger Vorlauf als Dachzimmer |
| 🧱 **Wärmebrücken-Erkennung** | Warnt im Analyse-Tab, wenn ein Zimmer auffällig schneller auskühlt als der Rest des Hauses |
| 🎯 **TRV-Offset-Assistent** | Schlägt im Analyse-Tab einen passenden `trv_temp_offset` vor, statt ihn raten zu lassen |
| ⚡ **Boost** | Zeitlich begrenzter Komfortmodus per Button oder Service |
| 🚶 **Anwesenheit** | Automatischer Abwesend-Modus (mit einstellbarer Verzögerung) wenn niemand zuhause ist |
| 🕒 **ETA-Vorheizen** | `device_tracker`-basiert: heizt vor, wenn jemand auf dem Heimweg ist |
| 🌙 **Nachtabsenkung** | Sonnenstandsbasierte Temperaturabsenkung |
| ☀️ **Solar-Boost** | Mehr Heizen wenn Solarüberschuss vorhanden |
| 💶 **Strompreis** | Eco-Modus bei hohem dynamischen Strompreis (Tibber, Nordpool …) inkl. Preis-Chart |
| 🌦️ **Wettervorhersage** | Temperatur-Boost bei prognostizierter Kältewelle + Kälteprognose-Frühstart |
| 💧 **Schimmelschutz** | Pro Zimmer: Taupunktberechnung + automatische Temperaturerhöhung bei Risiko |
| 🌬️ **CO₂ & Lüftung** | Lüftungsempfehlung, CO₂-Warnung und CO₂-Vorheiz-Boost gegen den Kälteschock |
| 🎉 **Gäste-Modus** | Vorübergehend Komfortbetrieb aller Zimmer ohne Konfigurationsänderung |
| ✈️ **Urlaubs-Assistent** | Datumsbereich oder Kalender-Stichwort, inkl. Vorheizen vor der Rückkehr |
| 🗓️ **Feiertagskalender** | HA-Kalender → automatisch Wochenend-Zeitplan oder Komfortbetrieb |
| ⚡ **Peak Shaving** | Gestaffelter Heizungsstart statt Lastspitze, wenn alle Zimmer gleichzeitig anfordern |
| ❄️ **Frostschutz** | Immer aktiv, auch im OFF-Modus |
| 🔩 **Stuck-Valve-Erkennung** | Erkennt festsitzende Ventile und meldet sie als Binary Sensor |
| 🔋 **TRV-Batteriestatus** | Akkustand aller TRVs im Dashboard – Warnung bei < 20 % |
| 📈 **Temperaturverlauf** | 7-Tage-Chart pro Zimmer inkl. Solltemperatur-Verlauf und Min/Max/Ø-Statistik |
| 🏘️ **Heizgruppen** | Mehrere Zimmer zu Gruppen bündeln und gemeinsam umschalten |
| 🏠 **Pro-Zimmer-Geräte** | Jedes Zimmer als eigenes Gerät in HA Geräte & Dienste |
| 🖥️ **Custom Panel** | Eigenes Dashboard-Panel in der HA-Seitenleiste |

---

## 📸 Screenshots

> Das IHC-Panel ist direkt in der HA-Seitenleiste zugänglich unter dem Menüpunkt „IHC".

**Übersicht-Tab:** Echtzeit-Raumkarten mit Temperaturen, Anforderungen und Schnell-Modi
**Einstellungen-Tab:** Alle globalen Parameter zentral konfigurierbar
**Heizkurven-Tab:** Grafischer Editor mit Live-Preview und Außentemperatur-Marker
**Zeitplan-Tab:** Wöchentlicher Zeitplan-Editor pro Zimmer mit Tagesgruppen

---

## 🚀 Installation

### Über den Marktplatz / HACS (empfohlen)

IHC ist im offiziellen Katalog – kein Repository-Link nötig.

**Mit einem Klick:**

[![In Home Assistant öffnen und installieren](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Jedrimos&repository=intelligent-heating-control&category=integration)

1. Knopf oben klicken → deine Home-Assistant-Instanz auswählen → **Herunterladen**
2. Home Assistant **neu starten**
3. Integration einrichten: [![Integration einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=intelligent_heating_control)

**Oder von Hand:** Marktplatz bzw. HACS öffnen → nach **Intelligent Heating Control** suchen →
**Herunterladen** → neu starten → **Einstellungen → Geräte & Dienste → + Integration** →
„Intelligent Heating Control“.

Updates erscheinen danach automatisch unter **Einstellungen → Updates** (der Katalog wird alle
paar Stunden aktualisiert – ein neues Release kann also etwas brauchen, bis es auftaucht).

### Sprachbefehle (optional)

[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FJedrimos%2Fintelligent-heating-control%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fintelligent_heating_control%2Fihc_voice.yaml)

Danach eine Automation aus dem Blueprint anlegen – fertig: „Mir ist kalt im Bad“, „Mir ist warm
im Wohnzimmer“, „Bad aufheizen“, „Schlafzimmer auf Eco“, „Heizung Urlaub“.

### Manuell

```bash
# In dein HA-Konfigurationsverzeichnis kopieren
cp -r custom_components/intelligent_heating_control /config/custom_components/
```
Dann HA neu starten.

---

## ⚙️ Einrichtung

### 1. Integration hinzufügen

**Einstellungen → Integrationen → + Integration → „Intelligent Heating Control"**

Der Setup-Assistent ist bewusst kurz gehalten – zwei Schritte, danach läuft die Integration:

1. **Außensensor** – Welcher Sensor misst die Außentemperatur? (optional, aber empfohlen: er speist die Heizkurve)
2. **Globale Temperaturen** – Abwesend-Temperatur und Urlaubs-Temperatur

Alles Weitere (Heizkurve, Zimmer, Zeitpläne, Anwesenheit, Solar, Wetter …) wird danach bequem
im **IHC-Panel** oder unter **Konfigurieren** eingestellt.

### 2. Zimmer hinzufügen

Im **IHC Panel** (Seitenleiste) → **Zimmer** → **+ Zimmer hinzufügen**

Oder über **Einstellungen → Integrationen → IHC → Konfigurieren → Zimmer hinzufügen**

Pro Zimmer konfigurierbar:
- Temperatursensor (`sensor.*`)
- Ein oder mehrere Thermostate/TRVs (`climate.*`)
- Ein oder mehrere Fenstersensoren (`binary_sensor.*`)
- Wohlfühltemperatur + Eco/Schlaf/Abwesend als Abzug davon
- HA `schedule.*` Entities als Heizplan (mit Temperaturmodus und optionaler Bedingung)
- Zimmer-Offset, Totband
- Luftfeuchtigkeit-Sensor + Schimmelschutz, CO₂-Sensor
- Heizkörperleistung (kW) und optionaler HKV-Sensor für die Energieschätzung

### 3. Raumtemperatur-Kurve anpassen (optional)

**IHC Panel → Raumtemperatur-Kurve** (Expertenansicht) – die Temperatur selbst stellst du pro Zimmer
ein (Wohlfühltemperatur). Die Kurve legt nur fest, wie viel IHC bei Kälte draufgibt, weil sich kalte
Wände kühler anfühlen. Sie wird als Zuschlag in K bearbeitet, bei 10 °C draußen ist er immer 0.
Daneben steht dieselbe Kurve in °C für ein wählbares Beispiel-Zimmer – wer lieber in Grad denkt,
trägt sie dort ein. Eine Vorschau zeigt pro Zimmer die tatsächliche Temperatur, eine zu steile Kurve
wird markiert.

Standardkurve (flach, seit 3.0.0):

| Außentemperatur | Zuschlag |
|----------------|----------|
| -20 °C         | +1,5 K   |
| -10 °C         | +1,0 K   |
|   0 °C         | +0,5 K   |
|  10 °C         | ±0 K     |
|  20 °C         | −0,5 K   |

### 4. Zeitpläne erstellen

**IHC Panel → Zimmer** → Zimmer auswählen → Sub-Tab **📅 Zeitplan** → Tagesgruppen und Zeiträume konfigurieren.

---

## 🧠 Funktionsweise im Detail

### Solltemperatur-Berechnung (Prioritäten)

Alle Preset-Temperaturen gehen von der Wohlfühltemperatur des Zimmers aus:
```
comfort_base  = comfort_temp + Kurve(außen) − Kurve(10 °C)   [ohne Außentemperatur: comfort_temp]
eco_base      = min(eco_max_temp,    comfort_base − eco_offset)
sleep_base    = min(sleep_max_temp,  comfort_base − sleep_offset)
away_base     = min(away_max_temp,   comfort_base − away_offset)
```

Dann die Prioritätskette pro Zimmer:
```
1. System OFF/Urlaub       → Frostschutz-Temperatur
2. System Abwesend         → Globale Abwesend-Temperatur
3. Gäste-Modus             → comfort_base + Zimmer-Offset
4. Anwesenheit (alle weg)  → away_base + Zimmer-Offset
5. Zimmer Manuell          → Manuell eingestellte Temperatur
6. Zimmer Aus              → Frostschutz
7. Zimmer Komfort/Eco/Schlaf/Abwesend → outdoor-geregelte Preset-Temp
8. Aktiver HA-Zeitplan     → Preset des Zeitplan-Modus (Komfort/Eco/Schlaf/Abwesend)
9. Aktiver interner Zeitplan → Zeitplan-Temp + Zeitplan-Offset + Zimmer-Offset
10. Vorheizen              → Nächste Zeitplan-Temperatur (wenn Pre-Heat aktiv)
11. Kein Zeitplan           → comfort_base + Zimmer-Offset
```

Korrekturen werden zusätzlich angewendet:
- **Nachtabsenkung**: -X °C wenn Sonne unter dem Horizont
- **Solar-Boost**: +X °C wenn Solarleistung > Schwellenwert
- **Energiepreis-Eco**: -X °C wenn Strompreis > Schwellenwert
- **Wetter-Kälte-Boost**: +X °C wenn Vorhersage unter Schwellenwert
- **Schimmelschutz**: automatische Temperaturerhöhung bei Schimmelrisiko
- **Fenster offen**: sofort 0 % Anforderung (kein Heizen bei offenem Fenster)
- **Fenster-Kaskade**: Absenkung in Nachbarräumen, wenn ein Zimmer lange lüftet

### Zimmer-Feinabstimmung: Totband & Anforderung

Jedes Zimmer berechnet zusätzlich eine Heizanforderung von 0–100 %. Sie ist das Statussignal
im Dashboard, fließt in die Laufzeit- und Energieschätzung ein und wird im TRV-Modus mit der
gemeldeten Ventilposition kombiniert:

```
Innerhalb des Totbands (Isttemp ≥ Zieltemp − Totband)  → 0 %   (kein Bedarf)
Darüber hinaus: linear ansteigend über einen 5 °C-Anforderungsbereich
Isttemp ≤ Zieltemp − Totband − 5 °C                    → 100 % (voller Bedarf)
```

Das **Totband** (`deadband`, Standard 0,5 °C) bestimmt also, wie „scharf" ein Zimmer reagiert:
kleines Totband = schnelleres Anfordern, größeres Totband = ruhigerer Betrieb. Die im Dashboard
gezeigte **Gesamtanforderung** ist der einfache Durchschnitt aller aktiven (nicht auf `off`
stehenden) Zimmer.

### Lernende Vorheizung

IHC misst bei jedem Aufheizvorgang, wie lange ein Zimmer vom Ist- zum Sollwert braucht – getrennt
nach Außentemperatur-Bucket (`warmup_curve`). Parallel wird die Abkühlrate (thermische Masse,
`avg_cooling_rate`) beobachtet. Aus beidem ergibt sich der spätestmögliche Startzeitpunkt, damit
die Zieltemperatur pünktlich zum Zeitplanbeginn erreicht ist – statt eines pauschalen
Vorheiz-Zeitfensters.

---

## 📊 Erstellte Entitäten

### Pro Zimmer

| Entität | Typ | Beschreibung |
|---------|-----|-------------|
| `climate.ihc_<zimmer>` | Climate | Hauptentität: Ist/Soll-Temp, HVAC-Modus, Presets |
| `sensor.ihc_<zimmer>_anforderung` | Sensor | Heizanforderung 0–100 % |
| `sensor.ihc_<zimmer>_zieltemperatur` | Sensor | Berechnete Zieltemperatur |
| `sensor.ihc_<zimmer>_laufzeit_heute` | Sensor | Heizlaufzeit heute in Minuten |
| `sensor.ihc_<zimmer>_luftfeuchtigkeit` | Sensor | Luftfeuchtigkeit + Taupunkt + Schimmelrisiko *(nur wenn humidity_sensor konfiguriert)* |
| `sensor.ihc_<zimmer>_gefuehlte_temperatur` | Sensor | Gefühlte Temperatur aus Raumtemperatur + Luftfeuchte *(nur wenn humidity_sensor konfiguriert)* |
| `binary_sensor.ihc_<zimmer>_lueftungsempfehlung` | Binary Sensor | Lüftungsempfehlung (CO₂ / Feuchte) *(nur wenn Sensor konfiguriert)* |
| `binary_sensor.ihc_<zimmer>_co2_warnung` | Binary Sensor | CO₂-Warnung *(nur wenn co2_sensor konfiguriert)* |
| `binary_sensor.ihc_<zimmer>_ventil_fehler` | Binary Sensor | Festsitzendes Ventil erkannt (Stuck-Valve-Erkennung) |
| `number.ihc_<zimmer>_offset` | Number | Zimmer-Offset laufzeit-anpassbar (±5 °C) |
| `select.ihc_<zimmer>_modus` | Select | Zimmermodus-Auswahl |

### Global

| Entität | Typ | Beschreibung |
|---------|-----|-------------|
| `sensor.ihc_gesamtanforderung` | Sensor | Gesamtanforderung % (Durchschnitt aller aktiven Zimmer); dazu umfangreiche Status-Attribute (Systemmodus, Sommer-/Nachtabsenkung, Anwesenheit, Urlaub, Gäste, Feiertag, Peak Shaving, Wetterprognose, Gruppen …) |
| `sensor.ihc_aussentemperatur` | Sensor | Außentemperatur (Spiegel-Sensor) |
| `sensor.ihc_heizkurven_zieltemperatur` | Sensor | Rohwert der Raumtemperatur-Kurve; Attribute `weather_correction` (der Zuschlag, den jedes Zimmer bekommt), `curve_points` (wirksame Kurve), `reference_outdoor` |
| `sensor.ihc_heizlaufzeit_heute` | Sensor | Gesamte Heizlaufzeit heute in Minuten |
| `sensor.ihc_heizlaufzeit_gestern` | Sensor | Gesamte Heizlaufzeit gestern in Minuten |
| `sensor.ihc_energie_heute` | Sensor | Geschätzter Energieverbrauch heute in kWh |
| `sensor.ihc_energie_gestern` | Sensor | Geschätzter Energieverbrauch gestern in kWh |
| `switch.ihc_heizung_aktiv` | Switch | Spiegelt, ob gerade irgendein Zimmer heizt. Umschalten wechselt den Systemmodus: AUS → `off`, EIN → `auto` |
| `select.ihc_systemmodus` | Select | Globaler Systemmodus |

---

## 🔧 Services

### Zimmer verwalten

```yaml
# Zimmer hinzufügen
service: intelligent_heating_control.add_room
data:
  name: "Wohnzimmer"
  temp_sensor: sensor.wohnzimmer_temperatur
  valve_entities:
    - climate.wohnzimmer_trv1
    - climate.wohnzimmer_trv2
  window_sensors:
    - binary_sensor.fenster_wohnzimmer_links
    - binary_sensor.fenster_wohnzimmer_rechts
  room_offset: 1.5
  comfort_temp: 22.0          # Fallback wenn kein Außensensor
  eco_offset: 3.0             # Eco = Komfort − 3 °C
  eco_max_temp: 21.0          # Eco nie höher als 21 °C
  sleep_offset: 4.0           # Schlaf = Komfort − 4 °C
  sleep_max_temp: 19.0        # Schlaf nie höher als 19 °C
  away_offset: 6.0            # Abwesend = Komfort − 6 °C
  away_max_temp: 18.0         # Abwesend nie höher als 18 °C
  ha_schedule_off_mode: eco   # Fallback bei inaktivem HA-Zeitplan
  deadband: 0.5

# Zimmer konfigurieren
service: intelligent_heating_control.update_room
data:
  id: "abc12345"
  comfort_temp: 22.5
  room_offset: 2.0

# Zimmer entfernen
service: intelligent_heating_control.remove_room
data:
  id: "abc12345"
```

### Modi steuern

```yaml
# Systemmodus
service: intelligent_heating_control.set_system_mode
data:
  mode: away  # auto | heat | off | away | vacation | guest

# Zimmermodus
service: intelligent_heating_control.set_room_mode
data:
  id: "abc12345"
  mode: eco   # auto | comfort | eco | sleep | away | off | manual

# Boost aktivieren
service: intelligent_heating_control.boost_room
data:
  id: "abc12345"
  duration_minutes: 90

# Boost abbrechen
service: intelligent_heating_control.boost_room
data:
  id: "abc12345"
  cancel: true
```

### Heizgruppen

Mehrere Zimmer als Gruppe bündeln (z. B. „Obergeschoss") und gemeinsam umschalten:

```yaml
# Gruppe anlegen
service: intelligent_heating_control.add_group
data:
  group_name: "Obergeschoss"
  group_rooms: ["abc12345", "def67890"]

# Gruppe komplett auf Eco schalten
service: intelligent_heating_control.set_group_mode
data:
  group_id: "grp001"
  mode: eco
```

Dazu gibt es `update_group` (Name / Zimmerzuordnung ändern) und `remove_group`
(Gruppe auflösen, die Zimmer bleiben erhalten).

### Globale Einstellungen

```yaml
# Heizkurve aktualisieren
service: intelligent_heating_control.update_global_settings
data:
  heating_curve:
    points:
      - outdoor_temp: -20
        target_temp: 24.0
      - outdoor_temp: 0
        target_temp: 22.0
      - outdoor_temp: 20
        target_temp: 18.0

# Globale Temperaturen anpassen
service: intelligent_heating_control.update_global_settings
data:
  away_temp: 16.0
  vacation_temp: 14.0
  frost_protection_temp: 7.0

# Konfiguration sichern (Antwort = vollständige Sicherung; ohne Antwort als HA-Benachrichtigung)
service: intelligent_heating_control.export_config

# Sicherung in einem Schritt wiederherstellen (ersetzt die aktuelle Konfiguration)
service: intelligent_heating_control.import_config
data:
  backup: { ... }   # Inhalt der Sicherungsdatei

# Laufzeit- und Energiestatistiken zurücksetzen
service: intelligent_heating_control.reset_stats
```

Weitere Services: `activate_guest_mode` / `deactivate_guest_mode` (Gästebetrieb ein-/ausschalten)
und `reload` (Integration neu laden).

---

## 🏠 IHC Panel (Frontend)

Das Plugin registriert ein eigenes Panel unter dem Seitenleisten-Eintrag **IHC**.

### Tabs im Überblick

#### 🏠 Dashboard (Übersicht)
- Echtzeit-Raumkarten: Ist/Soll-Temperatur, Anforderungsbalken, Betriebsstatus
- **Hero-Bereich**: Heizstatus | Gesamtanforderung | Systemmodus — direkt umschaltbar
- Schnell-Modi: Modus-Chips direkt auf der Karte umschalten
- Boost-Button: 60-Minuten-Komfortmodus per Klick
- Override-Banner pro Karte wenn Systemmodus den Zimmermodus übersteuert
- Status-Leiste: Außentemperatur, Heizkurven-Ziel, Gesamtanforderung, Laufzeit, Energie
- Banner für aktive Sonderzustände: Sommer, Nacht, Abwesend, Solar-Boost, Hoher Strompreis
- Alert-Chips: schwache TRV-Batterien, festsitzende Ventile, Fenster-Kaskade mit Countdown

#### 🚪 Zimmer
- Alle Zimmer auflisten mit Modus, Temperatur, Fensterstatus
- Zimmer hinzufügen/bearbeiten/löschen
- Entity-Autocomplete: Vorschläge während der Eingabe von Sensor-IDs
- Bearbeiten-Modal: alle Felder vorausgefüllt (Thermostate, Sensoren, Presets, Offsets)
- **Sub-Tab 📅 Zeitplan**: Wöchentliche Zeitpläne direkt im Zimmer-Detail
- **Sub-Tab 🗓️ Wochenansicht**: Kalenderansicht des Zimmer-Zeitplans
- **Sub-Tab 📈 Verlauf**: SVG-Temperaturverlauf der letzten 7 Tage inkl. Solltemperatur und Min/Max/Ø

#### 📊 Diagnose / Übersicht
- Systemstatus aller Zimmer auf einen Blick
- Anforderungen, Betriebszustände, Sensor-Werte
- Energie- und Laufzeit-Statistiken, Strompreis-Chart, ETA-Vorheiz-Status

#### 🔥 Analyse
- Zimmer-Auswahl per Pill-Buttons
- **Anforderungs-Heatmap**: gelernter Wochentag/Uhrzeit-Verlauf der Heizanforderung (EMA über mehrere Wochen)
- **Wärmebrücken-Hinweis**: erscheint wenn ein Zimmer ≥1,8× schneller auskühlt als der Durchschnitt der übrigen Zimmer
- **TRV-Offset-Vorschlag**: erscheint sobald genug Leerlauf-Messungen zeigen, dass ein anderer `trv_temp_offset` besser passt
- **Optimum-Start-Lernkurve**: Ø-Aufheizzeit je Außentemperatur-Bucket, tabellarisch mit Messpunkten
- **Optimum-Stop-Status**: zeigt an, wenn ein Zimmer wegen vorzeitiger Zieltemperatur-Erreichung schon vor Zeitplan-Ende abschaltet

#### ⚙️ Einstellungen
- Hardware & Steuerung: TRV-Verhalten, Sendeintervall, Ventilpositions-Auswertung
- Systemmodus manuell setzen
- Temperaturen: Abwesend, Urlaub, Frostschutz, Sommerautomatik
- Kälteprognose-Frühstart
- Nachtabsenkung & Vorheizen
- Anwesenheitserkennung: `person.*` / `device_tracker.*` auswählen, inkl. ETA-Vorheizen
- Gäste-Modus & Urlaubs-Assistent
- Energie & Solar: Solar-Sensor, Strompreis-Sensor, Energiepreis *(die kWh-Schätzung erfolgt pro Zimmer über Heizkörperleistung und optionalen HKV-Sensor)*
- Lüftungsempfehlung, Intelligente Regelung, Kalkschutz & Stuck-Valve-Erkennung, Peak Shaving
- Backup & Wiederherstellen: vollständige Sicherung als JSON-Datei, Einspielen in einem Schritt
- Gegliedert in Grundlagen, Heizsaison, Alltag, Komfort, Sparen & Energie, Technik, Sicherung –
  mit Suche, Sprungleiste und Hinweis auf nicht gespeicherte Änderungen

#### 📈 Raumtemperatur-Kurve
- Stützpunkte als Zuschlag in K bearbeiten (10 °C draußen = 0) – oder als °C eines Beispiel-Zimmers
- Vorschau pro Zimmer: Wohlfühltemperatur + Zuschlag bei frei wählbarer Außentemperatur
- Warnung bei zu steiler Kurve, Knopf für die empfohlene flache Kurve
- Aktueller Außentemperatur-Marker

---

## 🗂️ Dokumentation

Ausführliche Dokumentation in [`docs/`](docs/):

| Datei | Inhalt |
|-------|--------|
| [Installation](docs/installation.md) | Detaillierte Installationsanleitung |
| [Konfiguration](docs/configuration.md) | Setup-Wizard, Zimmer, Heizkurve |
| [Entitäten](docs/entities.md) | Alle erstellten Entitäten mit Attributen |
| [Services](docs/services.md) | Alle Services mit Parametern und Beispielen |
| [Frontend Panel](docs/frontend-panel.md) | Anleitung zum IHC-Dashboard-Panel |
| [Architektur](docs/architecture.md) | Technische Architektur für Entwickler |
| [FAQ](docs/faq.md) | Häufige Fragen & Fehlerbehebung |
| [Erweiterte Konfiguration](docs/advanced.md) | Heizkurve, Zeitpläne im Detail |

---

## 📁 Projektstruktur

```
intelligent_heating_control/
├── __init__.py               # Setup, Services, Panel-Registrierung
├── manifest.json             # HACS/HA Manifest
├── const.py                  # Alle Konstanten und Standardwerte
├── config_flow.py            # Einrichtungs- und Options-Flow
├── coordinator.py            # Zentraler Update-Koordinator (~60s Zyklus)
│
├── room_logic.py             # Solltemperatur-Ermittlung + Prioritätskette pro Zimmer
├── heating_controller.py     # Anforderungs-Berechnung pro Zimmer (0–100 %)
├── heating_curve.py          # Heizkurven-Logik (lineare Interpolation)
├── schedule_manager.py       # Zeitplan-Verwaltung und -Auswertung
├── trv_controller.py         # TRV-Sollwert-Versand, Quantisierung, Override-Erkennung
├── window_manager.py         # Ereignisgesteuerte Fenstererkennung + Kaskade
├── presence_manager.py       # Anwesenheitserkennung, Auto-Abwesend, ETA-Vorheizen
├── vacation_manager.py       # Urlaubs- und Gäste-Modus, Kalender-Integration
├── comfort_manager.py        # Schimmelschutz, CO₂, Lüftungsempfehlung
├── climate_adjustments.py    # Solar-Boost, Strompreis-Eco, Wetterkorrekturen
├── energy_manager.py         # Laufzeitmessung, kWh-Schätzung, Lernkurven
│
├── climate.py                # Climate-Platform (eine Entity pro Zimmer + global)
├── sensor.py                 # Sensor-Platform
├── binary_sensor.py          # Binary-Sensor-Platform (Lüftung, CO₂, Ventil-Fehler)
├── switch.py                 # Switch-Platform
├── number.py                 # Number-Platform (Offsets)
├── select.py                 # Select-Platform (Modi)
├── services.yaml             # Service-Definitionen
├── strings.json              # ConfigFlow-Texte
├── translations/
│   ├── de.json               # Deutsch
│   └── en.json               # Englisch
└── frontend/
    ├── build.py              # Build-Script: baut src/ → ihc-panel.js
    ├── ihc-panel.js          # Kompiliertes Custom Panel (nicht direkt bearbeiten)
    ├── ihc-dashboard-card.js # Lovelace-Karte: System-Übersicht
    ├── ihc-room-card.js      # Lovelace-Karte: einzelnes Zimmer
    └── src/                  # Quelldateien des Panels
        ├── 00_constants.js
        ├── 01_styles.css.js
        ├── 02_utils.js
        ├── 03_tab_dashboard.js
        ├── 04_tab_rooms.js
        ├── 05_tab_settings.js
        ├── 06_tab_diagnose.js
        ├── 07_tab_curve.js
        ├── 08_modals.js
        └── 09_main.js
```

> **Frontend-Entwicklung:** Änderungen immer in `frontend/src/` vornehmen und anschließend
> `python3 frontend/build.py` ausführen – daraus entsteht `frontend/ihc-panel.js`.

---

## 🤝 Mitwirken

Beiträge sind herzlich willkommen!

1. Fork des Repositories
2. Feature-Branch erstellen: `git checkout -b feature/mein-feature`
3. Änderungen committen
4. Pull Request öffnen

**Bugs und Feature-Wünsche:** [GitHub Issues](https://github.com/Jedrimos/intelligent-heating-control/issues)

---

## 📋 Roadmap

Sieh dir die [ROADMAP.md](ROADMAP.md) an für alle geplanten Funktionen, darunter:
- Passive Solarheizung / Beschattung über Rollosteuerung
- Schlaf-Temperatur-Profil (Kurve über die Nacht statt fixer Absenkung)
- Komfortindex nach ASHRAE 55 (gefühlte Temperatur als Regelgröße)
- Anforderungs-Heatmap im Dashboard
- Erweiterte Lovelace-Karten für das HA-Dashboard
- Und vieles mehr

---

## 📝 Lizenz

MIT License – siehe [LICENSE](LICENSE)

## 👤 Mitwirkende

- [@Jedrimos](https://github.com/Jedrimos) – Projektinitiator und Hauptentwickler

---

> **Hinweis:** Bugs und Feature-Wünsche bitte als [GitHub Issue](https://github.com/Jedrimos/intelligent-heating-control/issues) melden. Aktuell ist Version 3.0.0 stabil und HACS-kompatibel.
