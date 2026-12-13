# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.

Das Format basiert auf [Keep a Changelog](https://keepachangelog.com/de/1.0.0/),
und dieses Projekt folgt [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Geplant
Siehe [ROADMAP.md](ROADMAP.md) – 3.0.0 wird der Heizkörper- & Anlagen-Manager.

---

## [3.0.0] - noch nicht veröffentlicht

Die große neue Version – in Arbeit, weitere Funktionen folgen vor dem Release.

Zeitpläne mit Modi und Plan-Varianten, Rechenfehler bei der Zieltemperatur behoben, dazu eine
Fehlersuche über das ganze Repository (die nie veröffentlichte 2.8.7 steckt hier mit drin).
Alle Punkte haben ein Testszenario (`tests_ha/test_schedule_rules.py`,
`tests_ha/test_bugsweep.py`, `tests_ha/test_covers.py`, `tests_ha/test_backup.py`,
`tests_ha/test_curve.py`, `tests_ha/test_push.py`, `tests_ha/test_heat_check.py`,
`tests_ha/test_floor_heating.py`, `tests_ha/test_ask.py`, `tests_ha/test_radiator_sensors.py`, `tests/test_schedule_variants.py`,
`tests/test_heat_load.py`, `tests/test_floor_heating.py`, `tests/test_ask.py`, `tests/test_radiator_sensors.py`, `tests/test_price_planner.py`,
`tests_ha/test_price_preheat.py`, `tests/test_flow_control.py`, `tests_ha/test_flow_control.py`).

### ⚠️ Bitte nach dem Update prüfen
- **Jedes Zimmer heizt jetzt auf seine eigene Wohlfühltemperatur.** Bisher bekam jedes Zimmer
  im Komfort denselben Wert aus der Raumtemperatur-Kurve (z. B. 20,5 °C), egal was im Zimmer
  eingestellt war – sobald es eine Außentemperatur gab, und die gibt es seit 2.6.0 immer
  (Wetter-Fallback). Zimmer mit einer niedrigeren Wohlfühltemperatur (z. B. 18 °C) werden
  deshalb ab jetzt kühler. Wer es dort wärmer möchte: die Wohlfühltemperatur im Zimmer anheben.
- **Die Kurve liefert nur noch die Wetter-Korrektur:** Bei 10 °C draußen gilt genau die
  Wohlfühltemperatur, ist es kälter, kommt der Unterschied der Kurve dazu (kalte Wände), ist es
  wärmer, geht er ab. Nur die Form der Kurve zählt, nicht ihre Höhe. Das Dashboard zeigt neben
  der Außentemperatur diese Korrektur in K statt des Kurvenwerts. Der Sensor
  „IHC Heizkurven-Zieltemperatur“ bleibt unverändert (neue Attribute `weather_correction`,
  `reference_outdoor`; `curve_points` zeigt jetzt die wirksame Kurve).
- **Eine eigene, steile Kurve ist jetzt zu steil:** Bis 2.8 war die Kurve selbst die
  Zieltemperatur – eine Kurve von 19 °C (bei 10 °C) auf 23,5 °C (bei −10 °C) gibt jetzt jedem
  Zimmer bei −10 °C **4,5 K zusätzlich** auf seine Wohlfühltemperatur. Üblich sind 0,5–1,5 K.
  Der Kurven-Tab warnt bei solchen Kurven und lädt mit einem Klick die empfohlene flache Kurve.
- **Ohne eigene Kurve gilt die flache Standardkurve** (+1 K bei −10 °C, 0 bei 10 °C, −0,5 K
  bei 20 °C). Installationen, in denen noch die unveränderte alte Standardkurve gespeichert
  ist (+2,5 K bei −10 °C), bekommen beim Update einmalig die flache Kurve – eine selbst
  angepasste Kurve bleibt, und wer die alte Form danach bewusst wieder speichert, behält sie.
- **IHC-Wochenplan spart jetzt außerhalb der Zeiträume:** Zwischen den Zeiträumen heizte das
  Zimmer bisher nach der Kurve, also den ganzen Tag Komfort. Jetzt gilt dort „Außerhalb der
  Heizzeiten“ (Eco, Schlafen oder Abwesend – im Zeitplan wählbar). Tage ganz ohne Plan heizen
  weiter auf die Wohlfühltemperatur.

### Neu
- **Update-Assistent:** Nach dem Update von 2.x öffnet sich einmal ein Dialog „Das ändert sich
  für dich“: pro Zimmer, worauf es bisher geheizt hat und worauf jetzt – heute und bei −10 °C
  draußen. Die Wohlfühltemperatur lässt sich dort direkt ändern (die Spalte „ab jetzt“ rechnet
  mit), „↩ Wie bisher eintragen“ trägt die Werte ein, mit denen die Zimmer so warm werden wie
  vorher, eine zu steile Kurve lässt sich mit einem Klick durch die flache ersetzen, und Zimmer
  mit Wochenplan zeigen, was jetzt zwischen den Zeiträumen gilt. Danach bleibt der Assistent
  unter Einstellungen → Sicherung erreichbar. Neue Dienste `upgrade_report` (mit Antwort) und
  `dismiss_upgrade_notice`; die Config-Entry-Migration 1.2 → 1.3 merkt sich dafür die Kurve von
  vorher. Neue Installationen sehen ihn nie, Sicherungen nehmen den Hinweis nicht mit.
- **Wochenplan mit Modi statt Gradzahlen:** Pro Zeitraum Komfort, Eco, Schlafen oder Abwesend –
  dann gilt die Temperatur des Zimmers samt Wetter-Korrektur. „✏️ Manuell“ bleibt für eine feste
  Gradzahl. Der Import aus HA-Zeitplänen übernimmt den Modus, statt nach Grad zu fragen, und die
  Wochenansicht zeigt die tatsächlichen Temperaturen der Modi und der Zeit dazwischen.
- **Plan-Varianten** („wenn die Kids da sind, gilt ein anderer Plan“): Eine Gruppe mit Bedingung
  kann den normalen Plan an ihren Tagen ersetzen, statt ihn nur zu ergänzen. Gilt für
  IHC-Wochenpläne und HA-Zeitplan-Einträge.
- **Mehr Bedingungen für Zeitpläne:** Entität mit Zustand (mehrere mit Komma, z. B. `home,on`),
  Kalender-Termin (optional mit Stichwort, z. B. „Kids“), Gäste-Modus, Feiertag/Ferien, jemand
  zu Hause, niemand zu Hause.
- **Gäste-Plan:** Hat ein Zimmer eine Gruppe mit der Bedingung „Gäste-Modus“, folgt es im
  Gäste-Modus diesem Plan statt pauschal Komfort.
- **Ungespeicherte Änderungen im Zimmer:** Wochenplan, HA-Zeitpläne und Zimmer-Einstellungen
  zeigen „✏️ Nicht gespeichert“, und IHC fragt nach, bevor sie beim Zurück, beim Wechsel des
  Zimmer- oder Haupt-Tabs oder beim Neuladen der Seite verloren gehen. Der Wochenplan bleibt beim
  Wechsel zur Wochenansicht erhalten. Schlägt das Speichern fehl, bleiben die Änderungen jetzt
  stehen (vorher waren sie trotzdem weg und es kam „gespeichert“), und „Außerhalb der
  Heizzeiten“ springt beim Hinzufügen eines Zeitraums nicht mehr auf den gespeicherten Wert zurück.
- **Wochenplan aller Zimmer:** Im Zimmer-Tab zeigt der Umschalter „🗓️ Wochenplan“ alle Zimmer
  untereinander, Stunde für Stunde, farbig nach der Temperatur, die der Plan verlangt – Tag
  wählbar, die aktuelle Stunde markiert. Antippen eines Felds zeigt Zimmer, Zeitraum, Modus,
  Temperatur und Gruppe; ein Name öffnet die Wochenansicht des Zimmers. Zimmer, deren Modus
  nicht auf Auto steht, sind ausgegraut, ein Systemmodus oder eine Heizpause wird genannt.
- **„Was wäre wenn …“:** Beide Wochenansichten haben Schalter für alle Bedingungen der Pläne
  (Gäste-Modus, „Kids da“, Kalender-Termin, jemand zu Hause …). Damit lässt sich ausprobieren,
  wie die Woche mit Gästen oder ohne Kinder aussieht, ohne etwas umzustellen.
- **Hinweise aufs Handy (Einstellungen → Alltag → „📱 Aufs Handy“):** Wichtige Hinweise kommen
  zusätzlich als Push über die Home-Assistant-App – mit Knöpfen zum direkten Reagieren:
  „In 30 min erinnern“ (Fenster zu lange offen, Lüften wegen feuchter Luft), „1 h heizen“
  (Zimmer will heizen, aber Heizpause) und „Zurück auf Auto“ (Thermostat von Hand verstellt).
  Handys werden automatisch gefunden, pro Art an- und abschaltbar, mit Ruhezeit (Standard
  22–7 Uhr, ein Push wartet bis zu ihrem Ende) und auf Wunsch nur an Handys, die gerade zu Hause
  sind. Erledigt sich ein Hinweis (Fenster zu, Luft wieder trocken), verschwindet er auch vom
  Handy. Ein Hinweis, der schon da ist, wird nur aktualisiert und klingelt nicht erneut. Der
  Knopf „Test senden“ prüft die Einrichtung. Ohne ausgewähltes Handy ändert sich nichts – alles
  bleibt wie bisher in der Glocke von Home Assistant.
- **Heizkörper-Check für kalte Tage (Tab „Analyse“):** IHC beantwortet aus dem, was es beim
  Heizen lernt, ob jeder Heizkörper bei −12 °C draußen noch reicht, welche Temperatur das Zimmer
  dann erreicht und welche Vorlauftemperatur es braucht. Daraus folgt für das ganze Haus „passt
  eine Wärmepumpe?“ (bis 45 °C gut, bis 55 °C geeignet, darüber erst Heizkörper vergrößern – mit
  den betroffenen Zimmern) und ob die Heizkurve an kalten Tagen tiefer liegen könnte. Die
  Heizkörperleistung muss dafür nicht bekannt sein; ist sie eingetragen, kommt die Heizlast in
  Watt dazu (mit Plausibilitäts-Hinweis bei unrealistischen W/m²). Zimmer, deren Thermostat keine
  Ventilöffnung meldet, gelten nie als „zu klein“, sondern als „unsicher“. Ein Knopf lädt einen
  Bericht für den Heizungsbauer herunter (Markdown, Dienst `heat_check_report`). Ein zu kleiner
  Heizkörper erscheint auch im Zimmer unter „Was IHC in diesem Zimmer nutzt“. Nur Hinweise – IHC
  verstellt nichts.
- **Fußbodenheizung (Beta):** Pro Zimmer „Heizkörper oder Fußbodenheizung“ wählbar (Zimmer →
  ⚙️ Einstellungen). Für eine Fußbodenheizung schaltet IHC die Stellantriebe (`switch.*`,
  `valve.*`, `input_boolean.*`, auch stromlos offene) im Takt: Ein Regler rechnet aus
  Außentemperatur und gelerntem Zimmer-Modell, welcher Wärmeanteil gebraucht wird, und öffnet die
  Antriebe entsprechend lange in einem 20-Minuten-Takt (einstellbar). Mindestens 4 Minuten an und
  aus, kürzere Pulse werden für den nächsten Takt gesammelt; mehrere Zimmer schalten versetzt.
  Eco und Schlafen senken höchstens 2 K ab, weil ein Estrich Stunden zum Aufheizen braucht.
  **Estrich-Schutz:** Liegt der Boden- oder Vorlauffühler (eigener Sensor oder der Bodenfühler
  des Fußbodenheizungs-Thermostats, wird automatisch gefunden) über der Grenze (Standard 29 °C),
  schließt IHC das Zimmer, bis der Fühler 1 K kühler ist – Hinweis im Dashboard. Ersetzt nicht
  den Sicherheits-Temperaturbegrenzer der Anlage. Fenster offen, Zimmer aus, Sommer und
  Heizperiode schließen die Antriebe wie bei Thermostaten, Boost öffnet sie ganz. Gemischte
  Häuser (Bad Fußboden, Rest Heizkörper) gehen. Fußbodenheizungs-Zimmer sind nicht Teil des
  Heizkörper-Checks; der Hinweis „heizt, wird aber nicht wärmer“ wartet dort mindestens 4 Stunden.
- **Frag deine Heizung:** Fragen in Alltagssprache, ohne KI und ohne Internet – IHC antwortet
  aus seinen eigenen Daten. „Warum ist es im Bad kalt?“ erklärt Ziel, Regel (Zeitplan, Modus,
  Fenster, Boost …), Zu- und Abschläge, ob gerade geheizt wird und warum nicht; „Wann ist das
  Wohnzimmer warm?“ nennt die Aufheizzeit aus dem gelernten Zimmer-Modell oder die nächste
  Heizzeit; dazu Verbrauch (heute/gestern, Kosten, größte Verbraucher), Ersparnis, Überblick und
  „Ist alles in Ordnung?“ (Batterie, Thermometer, Ventil, Schimmel, Heizkörper, Fenster). Im
  Dashboard über „💬 Frag deine Heizung …“, den 💬-Knopf jeder Zimmerkarte und die Fragen im
  Zimmer; Dienst `ask` (Antwort mit `answer` und `lines`) für Automationen. Der Sprach-Blueprint
  beantwortet die Fragen jetzt auch über Assist. Versteht und antwortet in allen zehn
  Panel-Sprachen (Deutsch, Englisch, Französisch, Niederländisch, Spanisch, Italienisch,
  Polnisch, Tschechisch, Dänisch, Schwedisch) – in der Sprache der Oberfläche bzw. von Home
  Assistant, andere Sprachen bekommen Englisch.
- **Vor- und Rücklauffühler am Heizkörper (Anlegefühler):** Pro Zimmer lassen sich zwei
  Temperaturfühler zuordnen (Zimmer → ⚡ Heizkörper & Verbrauch, Expertenansicht). Dann misst IHC
  die Spreizung, statt sie zu schätzen: die abgegebene Wärme (Verbrauch, Zimmer-Modell,
  Heizkörper-Check) kommt aus den gemessenen Wassertemperaturen, und der hydraulische Abgleich
  vergleicht die gemessene Spreizung der Zimmer (zu große Spreizung = zu wenig Heizwasser, sehr
  kleine = zu viel) – genauer als aus der Ventilstellung. Dazu zwei Hinweise: Rücklauf über
  55 °C (Brennwertkessel kondensiert kaum) und Spreizung über 8 K bei Wärmepumpen. Live-Anzeige
  im Zimmer (♨️ Vorlauf → Rücklauf · Δ), Tabelle im Tab „Analyse“, auch in „Ist alles in
  Ordnung?“. Vertauschte oder unplausible Fühler ignoriert IHC und schätzt wie bisher.
- **Vorausschauend heizen nach Strompreis:** Mit Stundenpreisen (Tibber, Nordpool – heute und,
  sobald veröffentlicht, morgen) erkennt IHC die nächste teure Phase und heizt jedes Zimmer kurz
  vorher gerade so weit vor, dass es ohne Heizen durchkommt und am Ende nicht kälter ist als die
  Absenkung für teure Stunden. Wie weit und wann, rechnet IHC aus dem gelernten Zimmer-Modell
  (schlecht gedämmte Zimmer früher und mehr, gut gedämmte gar nicht); ohne Modell vorsichtig
  2 Stunden vorher. Höchstens 1,5 °C (einstellbar), nur in Zimmern, die gerade normal heizen –
  nicht bei Eco, Schlafen, Abwesend, offenem Fenster oder von Hand gesetzten Werten. Standard aus
  (Einstellungen → Sparen & Energie → Strompreis). Dashboard-Hinweis, Anzeige im Zimmer, Erklärung
  in „Frag deine Heizung“.
- **Feste Tarifzeiten (Hoch-/Niedertarif):** Für Tarife ohne Stundenpreise – Wärmepumpen-Tarif mit
  HT/NT oder zeitvariable Netzentgelte (§14a Modul 3) – trägt man die Zeiten ein, z. B.
  `17:00-20:00` oder `Mo-Fr 06:00-08:00, 17:00-20:00`, auch über Mitternacht (`22:00-06:00`). Im
  Hochtarif gilt die Eco-Absenkung wie in einer teuren Stunde, im Niedertarif der Heizboost wie in
  einer günstigen, und das vorausschauende Vorheizen heizt vor dem Hochtarif vor. Stundenpreise
  eines Preis-Sensors haben Vorrang. Ungültige Zeitfenster weist das Panel beim Speichern ab.
- **§14a-Dimmung:** Ein Dimmsignal des Netzbetreibers (Steuerbox → `binary_sensor`/`input_boolean`)
  senkt alle Zimmer um 1 °C (einstellbar) und unterbindet Vorheizen und Billig-Stunden-Zuschlag,
  solange gedimmt wird. Zusammen mit dem Lastabwurf gilt die größere Absenkung.
- **Vorlauftemperatur nach Bedarf (Beta):** Für Kessel und Wärmepumpen, deren Vorlauf sich in
  Home Assistant einstellen lässt (OpenTherm Gateway, EMS-ESP, ebusd, Wärmepumpen-Integrationen).
  Das Zimmer, das das wärmste Wasser braucht, bestimmt den Vorlauf: mit gelerntem Zimmer-Modell
  genau so warm, dass der Heizkörper das Zimmer hält (und bis 1 K/h aufheizt), sonst nach der
  Heizkurve des Wärmeerzeugers. Dazu eine Korrektur über die Ventile (ganz offen und zu kalt →
  wärmer, alle kaum offen → kühler). Ziel ist ein `number`/`input_number` (Vorlauf-Sollwert in °C
  oder Verschiebung der Heizkurve in K) oder ein `script` – oder direkt ein **OpenTherm Gateway**
  (`opentherm_gw.set_control_setpoint`, Gateway wird automatisch gefunden): IHC übernimmt dann die
  Rolle des Thermostats, schaltet den Heizbetrieb aus, solange kein Zimmer Wärme braucht, und gibt
  mit Sollwert 0 die Kontrolle an den Thermostat zurück. Unter-/Obergrenze, höchstens alle
  10 Minuten und erst ab 1 K Änderung; ohne Außentemperatur oder beim Ausschalten bekommt der
  Wärmeerzeuger seine eigene Kurve zurück. Standard aus (Einstellungen → Technik).
- **Anlage einrichten (Assistent):** Einstellungen → Grundlagen → „🧰 Anlage einrichten“ fragt in
  fünf Schritten nach dem Wärmeerzeuger, Heizkörper oder Fußbodenheizung pro Zimmer (mit
  Stellantrieb), der Vorlauftemperatur bei −12 °C (Auswahl nach Heizkörper-Art, „weiß ich nicht“
  zeigt den Standardwert des Wärmeerzeugers), einem Kessel-/Pumpen-Relais und der Vorlauf-Regelung
  (Entität oder OpenTherm Gateway, ein gefundenes Gateway wird vorgeschlagen) und zeigt am Ende eine
  Zusammenfassung. Nur vorhandene Einstellungen, alles bleibt einzeln änderbar; nicht vorhandene
  Entitäten und Werte außerhalb 25–90 °C weist der Assistent vor dem Speichern ab.

### Einstellungen neu aufgebaut
- **Sieben Bereiche statt einer langen Liste:** Grundlagen, Heizsaison, Alltag, Komfort, Sparen &
  Energie, Technik, Sicherung – jede Karte mit einem Satz, wofür sie da ist, und einem eigenen
  Speichern-Knopf. Zusammengehöriges liegt zusammen (z. B. Lüften und Schimmelschutz, Urlaub und
  Feiertage, Nachtabsenkung und Vorheizen), Rollläden haben eine eigene Karte.
- **Suche und Sprungleiste:** Ein Suchfeld findet jede Einstellung, auch versteckte in der
  Expertenansicht („weitere Treffer in der Expertenansicht“).
- **Nicht gespeichert:** Geänderte Karten werden markiert, unten erscheint eine Leiste mit
  „Alle speichern“, und beim Tab-Wechsel fragt IHC nach, statt Änderungen still zu verwerfen.
- **Einfache Ansicht** zeigt nur Bereiche mit Einsteiger-Karten; was schon eingerichtet ist,
  bleibt trotzdem sichtbar.
- **Raumtemperatur-Kurve als Zuschlag:** Der Kurven-Tab bearbeitet die Kurve in K (10 °C = 0,
  fester Bezugspunkt), zeigt pro Zimmer die tatsächliche Temperatur bei frei wählbarer
  Außentemperatur und warnt bei zu steilen Kurven. Daneben steht dieselbe Kurve in °C für ein
  wählbares Beispiel-Zimmer – wer lieber in Grad denkt, trägt sie dort ein, der Zuschlag rechnet
  sich mit. Vorher zeigte die Vorschau für alle Zimmer den Kurvenwert, nicht deren
  Wohlfühltemperatur.
- **Backup & Wiederherstellen:** Die Sicherung enthält jetzt die echte Konfiguration aus dem
  Backend (neuer Rückgabewert von `export_config`) statt der Anzeigewerte im Browser.
  Wiederherstellen läuft über den neuen Dienst `import_config` in einem Schritt: Vorher wurden
  erst alle Zimmer gelöscht und dann einzeln angelegt (ein Neustart pro Zimmer) – ein Fehler
  mittendrin hinterließ eine halbe Konfiguration. Ist die Datei unbrauchbar, bleibt jetzt alles,
  wie es ist – auch, wenn darin z. B. ein Zeitplan kein Zeitplan ist oder eine Zahl keine Zahl
  (vorher landete so etwas in der Konfiguration und brach jeden Durchlauf ab). Alte Sicherungen
  aus dem Panel werden umgerechnet.

### Behoben – Einstellungen
- **„Gespeichert“ erschien auch, wenn das Speichern fehlschlug.** Die Meldung kommt jetzt erst
  nach Erfolg, sonst bleibt die Karte als ungespeichert markiert.
- **Ungültige Zahlen wurden still durch 0 oder einen Standardwert ersetzt** (z. B. ein leeres
  Feld). Jetzt wird das Feld rot markiert, die Meldung nennt den erlaubten Bereich, und es wird
  nichts gespeichert.
- **Anwesenheit: Einträge anderer Art gingen beim Speichern verloren** – eingetragene
  `binary_sensor`, `group` usw. oder eine gerade fehlende Entität wurden nicht angezeigt und beim
  Speichern entfernt. Sie erscheinen jetzt unter „Weitere eingetragene“.
- Ein fester Strompreis ließ sich nicht wieder entfernen (ein leeres Feld wurde ignoriert).
- Toter Knopf „Kurvenkorrektur zurücksetzen“ entfernt (hatte keine Funktion).
- Eingabe- und Auswahlfelder wurden in manchen Karten auf die ganze Zeilenhöhe gestreckt.
- Englische Oberfläche: alle Texte der Einstellungen und des Kurven-Tabs übersetzt; die
  Rückfrage beim Verlassen bleibt im deutschen Panel deutsch.

### Behoben – Rechen- und Ablauffehler
- **Wochenansicht eines Zimmers mit HA-Zeitplänen blieb leer** (Fehler beim Zeichnen, seit dem
  Umbau auf Modi in dieser Version). Sie zeigt außerdem jetzt, was IHC wirklich tut: Sind
  HA-Zeitpläne verknüpft, nutzt IHC nur diese – die IHC-Gruppen erschienen trotzdem farbig.
  Tage ohne Plan zeigen die Wohlfühltemperatur statt einer leeren Zeile, und alle Werte enthalten
  den Zimmer-Offset und die Grenzen des Zimmers.
- **Gruppen mit Bedingung wirkten nur, wenn sie oben standen:** Eine „Gäste“-Gruppe unter dem
  normalen Plan wurde nie wirksam. Erfüllte Bedingungen gehen jetzt immer vor.
- **Nacht-Zeiträume (z. B. 22–06 Uhr) am falschen Tag:** Der Teil nach Mitternacht hing am
  neuen Tag – ein Mo–Fr-Plan heizte Sonntagnacht, aber nicht Freitagnacht. Die Nacht gehört
  jetzt zum Tag, an dem sie beginnt, auch wenn am nächsten Tag eine Plan-Variante gilt.
- **„Außerhalb der Heizzeiten: Abwesend“ ergab Eco.**
- **Optimum-Stop schaltete zu früh ab:** Er beendete das Heizen schon, wenn die Restwärme bis
  zum nächsten, niedrigeren Zeitraum reichte – der laufende Komfort-Zeitraum wurde dadurch bis
  zu 1,5 Stunden vor seinem Ende kühler. Jetzt nur noch, wenn die Temperatur bis zum Ende
  höchstens 0,5 K unter die untere Grenze des Totbands um den aktuellen Sollwert fällt. Was nach
  dem Zeitraum kommt, liest IHC jetzt für genau diesen Zeitpunkt aus dem Plan – vorher galt ein
  Zeitraum an einem anderen Tag als direkter Nachfolger, wenn er zur selben Uhrzeit begann.
- **Manuell endete durch Gruppen, deren Bedingung gar nicht erfüllt war** (ein Zeitraumwechsel
  in einer inaktiven Gruppe zählte als Zeitplanwechsel).
- Zeitplan-Bedingungen reagieren sofort, wenn sich die Bedingungs-Entität ändert.
- **Gelerntes Raum-Modell überschätzte Heizkörper:** Es wertete die Ventilöffnung als Heizleistung
  (30 % offen = 30 % Wärme). Ein Heizkörper gibt bei 30 % Öffnung aber schon etwa die Hälfte
  seiner Wärme ab – Zimmer, die meist halb offen heizen, wirkten dadurch deutlich stärker, und
  die Vorheizzeit aus dem Modell fiel zu kurz aus. Das Modell lernt jetzt mit dem Wärmeanteil
  (wie die Verbrauchsschätzung) und passt sich in ein bis zwei Tagen neu an.
- Wochenplan auf dem Handy: Zeiträume zweizeilig, nichts läuft mehr seitlich aus dem Bild.
- Englische Oberfläche: fehlende Übersetzungen in „Was IHC in diesem Zimmer nutzt“ ergänzt.

### Behoben – Fehlersuche über das ganze Repository
- **Manuell-Modus fiel nach einem HA-Neustart auf Auto zurück:** Hat ein Zimmer eine
  HA-Zeitplan-Entität, wurde „Manuell“ beendet, sobald diese Entität einen neuen Zeitstempel
  bekam – das passiert bei jedem Neustart (Zeitplan-Helfer lädt nach IHC) und wenn sie kurz
  „nicht verfügbar“ war. Jetzt zählt nur ein echter Wechsel des Zeitplans (an ↔ aus).
- **Heimkommen überschrieb einen von Hand gewählten Systemmodus:** War das Haus automatisch auf
  „Abwesend“ und man stellte danach selbst z. B. „Aus“ oder den Gäste-Modus ein, setzte die
  Heimkehr den Modus trotzdem auf Auto zurück. Die Heimkehr nimmt jetzt nur noch IHCs eigenes
  „Abwesend“ zurück.
- **Urlaubs-Rückkehr-Vorheizen schaltete jede Minute hin und her:** Während der Vorheiztage
  sprang der Systemmodus bei jedem Durchlauf auf „Urlaub“ und sofort wieder auf Auto (zwei
  Schreibvorgänge und zwei Logzeilen pro Minute, tagelang). Außerdem blieb das Vorheiz-Flag
  nach der Reise stehen und blockierte den nächsten Urlaub.
- **Früher aus dem Urlaub zurück wurde nicht respektiert:** Wer den automatischen Urlaub von
  Hand beendete, war eine Minute später wieder im Urlaubsmodus. Ein von Hand beendeter
  Urlaubszeitraum bleibt jetzt beendet (übersteht auch einen Neustart); ein neuer Zeitraum wird
  wieder automatisch aktiv. Wer innerhalb des Zeitraums später doch wieder „Urlaub“ wählt,
  bekommt wieder das automatische Ende und das Vorheizen vor der Rückkehr.
- **Rollladen wurde nach dem Verstellen von Hand sofort zurückgefahren:** Die
  Handbetrieb-Erkennung griff nur, wenn ein IHC-Befehl nie ankam. Den üblichen Fall – Rollladen
  hat IHCs Position erreicht und wird danach von Hand bewegt – erkennt IHC jetzt und lässt ihn
  für die eingestellte Zeit in Ruhe. Positionen auf ±2 % genau gelten als erreicht (viele Motoren
  melden 59/61 statt 60), und ein wiederholter Befehl verschiebt die 90-Sekunden-Frist nicht
  mehr, sodass ein blockierter Motor auch erkannt wird.
- **Kipp-Kontakte, die nur am Namen erkennbar sind, beim Start übersehen:** Der Start-Abgleich
  und die Änderungs-Erkennung der Fensterkontakte werteten den Anzeigenamen nicht aus („…
  gekippt“) – ein gekipptes Fenster galt bis zur nächsten Änderung als offen bzw. zu.
- **Kalkschutz-Ventilübung brach ab**, wenn ein Thermostat `max_temp` leer meldete.
- **Lovelace-Karten:** Beide Karten ließen sich nicht gemeinsam als klassische
  „JavaScript“-Ressource laden (YAML-Modus) – die zweite brach mit „already declared“ ab.
  Automatisch als Modul registriert (Standard) war das schon vorher in Ordnung.
- **Übersetzung:** In Französisch, Niederländisch usw. erschienen manche Texte mit Symbol davor
  auf Englisch (z. B. „🍄 Mould risk“), weil ein englischer Eintrag mit Symbol Vorrang vor dem
  Eintrag der gewählten Sprache ohne Symbol hatte. Die gewählte Sprache wird jetzt immer zuerst
  vollständig geprüft.

### Aufgeräumt
- Über 100 ungenutzte Importe im Backend, rund 60 Übersetzungen für längst entfernte Oberflächen
  (alter Einstellungen-Tab, alter Kurven-Tab, alter Zeitplan-Editor), tote CSS-Regeln und eine
  nie aufgerufene Methode entfernt. Keine Funktionsänderung.

---

## [2.8.6] - 2026-12-11

### Geändert
- **Warnungen sind Benachrichtigungen statt Reparaturen:** Schimmelgefahr, „Heizperiode
  blockiert Zimmer“ und „Zimmer wird nicht wärmer“ erscheinen jetzt als normale Benachrichtigung
  (Glocke) und verschwinden von selbst, sobald sie nicht mehr zutreffen. Alte Einträge dieser
  Art unter *Einstellungen → Reparaturen* werden nach dem Update automatisch entfernt. Unter
  Reparaturen bleiben nur echte Einrichtungsprobleme (fehlende Entität, Gerät nicht erreichbar,
  Raumthermometer meldet sich nicht mehr). Die Schimmel-Benachrichtigung hat eine Hysterese
  (an ab Index 1,0, aus erst unter 0,5), damit sie nicht flackert.
- **Ein Schimmel-Hinweis statt drei auf der Zimmerkarte:** Schimmelrisiko (Luftfeuchte/
  Taupunkt), Schimmel-Index, der Feuchte-Teil der Lüftungsempfehlung und „Feuchte Luft – bitte
  lüften“ sind zu einer Zeile zusammengefasst, z. B. „🍄 Schimmelgefahr · 70 % Luftfeuchte ·
  Taupunkt 12,1 °C · öfter lüften · Außenluft gerade feucht (91 %)“. Der Index steht im Tooltip.
  Eine CO₂-Lüftungsempfehlung bleibt als eigene Zeile.

### Behoben
- **Heizlaufzeit lief bei Thermostaten ohne Ventil-Rückmeldung (z. B. eq3) dauernd mit:**
  Meldet ein Thermostat seine Temperatur, aber weder Ventilstellung noch `hvac_action`, zählte
  die Laufzeitmessung ein Zimmer schon dann als „heizt“, wenn es knapp unter Soll im Totband
  lag (Anforderung 0 %) – z. B. „⏱ 1189 min“ morgens um 6 Uhr bei 17,6 / 18,0 °C. Die
  Laufzeitmessung nutzt jetzt dieselbe Regel wie die Klima-Entität (die dort schon „idle“
  zeigte): Der Unter-Soll-Notbehelf gilt nur noch für Thermostate, die gar nichts melden.
  Laufzeit- und kWh-Schätzung sinken dadurch auf realistische Werte.

## [2.8.5] - 2026-12-09

### Behoben
- **Heizlaufzeit „heute“ zu hoch:** Eine Heizphase, die über Mitternacht lief, wurde beim
  Ende komplett dem neuen Tag zugerechnet – z. B. „⏱ 1472 min“ um 21:53 Uhr, mehr als der Tag
  bisher Minuten hatte. Laufende Phasen werden jetzt um Mitternacht aufgeteilt (gesamt und pro
  Zimmer); kWh-Schätzungen auf Basis der Laufzeit stimmen dadurch ebenfalls wieder.

### Geändert
- **Wetterkachel im Dashboard neu gestaltet:** doppelt so breit, links das aktuelle Wetter,
  rechts drei gleich breite Tagesspalten (Heute + Wochentage statt abgeschnittenem „Überg.“),
  Höchst-/Tiefstwert getrennt. Auf dem Handy untereinander.

## [2.8.4] - 2026-12-09

### Behoben
- **Heizung blieb nach einem Neustart gesperrt (#76):** Bei zu wenigen gültigen
  Außentemperatur-Tagesmitteln übernimmt IHC keine gespeicherte automatische
  Heizperioden- oder Sommersperre.

---

## [2.8.3] - 2026-12-09

### Behoben

- **Alle Thermostate um Mitternacht aus** ([#76](https://github.com/Jedrimos/intelligent-heating-control/issues/76)):
  Ein einziger unsinniger Messwert des Außensensors (z. B. ein Zeitstempel, `6553.5`, `nan`)
  floss ungeprüft ins Tagesmittel. Beim Tageswechsel sprang das Mehrtage-Mittel auf Werte wie
  Ø 1566360 °C, die Heizperioden-Automatik schaltete ab. Außen- und Raumtemperaturen werden
  jetzt auf Plausibilität geprüft (unplausibel = wie „nicht verfügbar“, letzter gültiger Wert
  bzw. Wetter-Entität). Bereits gespeicherte vergiftete Tagesmittel werden beim Start verworfen.
- Außensensoren in °F werden in °C umgerechnet (Wetter-Entitäten wurden es schon).

## [2.8.2] - 2026-12-08

### Behoben

- Ein zweiter Konfigurationseintrag wird beim Einrichten abgewiesen, damit die vorhandenen Heizungsdienste erhalten bleiben.

## [2.8.1] - 2026-11-29

### Behoben
- **IHC startete nach einem Neustart nicht**, wenn gerade ein Boost oder der Gäste-Modus lief
  (Fehler beim Wiederherstellen der Ablaufzeit).
- **Datenbank:** IHC hat jede Minute alle Attribute seiner Klima-Entitäten und Sensoren in die
  HA-Datenbank geschrieben – rund 1 MB pro Stunde schon bei 2 Zimmern (bei 8 Zimmern und
  10 Tagen Aufbewahrung über 1 GB). Die vorhandene Ausschlussliste hatte einen Namen, den Home
  Assistant nicht kennt, und wirkte nie. Jetzt werden nur noch der Zustand, die
  Thermostat-Standardwerte (Ist-/Solltemperatur, heizt) sowie Anforderung, Modus, Regel und
  Fenster gespeichert: **rund 1,4 KB statt 1 MB pro Stunde.** Panel und Karten lesen die Werte
  live und sind nicht betroffen. Raum-Energie wird in 0,01-kWh-Schritten, Leistung in ganzen
  Watt gemeldet (weniger Einträge).
- **Gelerntes geht bei Neustart nicht mehr verloren:** Lernwerte (Wärmemodell, Belegung,
  Schimmel-Index, Aufheizzeiten …) wurden teils nur stündlich gesichert und nicht beim
  Herunterfahren von Home Assistant oder beim Neuladen von IHC (z. B. nach dem Ändern einer
  Einstellung) – bis zu einer Stunde Lernfortschritt ging verloren. IHC nutzt jetzt das
  verzögerte Speichern von Home Assistant, das beim Herunterfahren automatisch schreibt, und
  sichert vor jedem Neuladen.
- Lernwerte gelöschter Zimmer blieben in der Speicherdatei liegen. Sie werden jetzt beim
  Speichern entfernt. Die Datei (`.storage/intelligent_heating_control.storage.*`) ist damit fest
  begrenzt: etwa 10 KB frisch, höchstens rund 20 KB pro Zimmer, wenn alle Lernlisten voll sind.

---

## [2.8.0] - 2026-11-29

### Neu
- **Nebenraum-Modus mit Taupunkt-Wächter** (pro Zimmer, opt-in – gedacht für Bad, WC, Küche,
  Schlafzimmer): Statt pauschal warm zu halten berechnet IHC aus Innen-/Außentemperatur,
  Luftfeuchte und Fensterart (3-fach / 2-fach / alt 2-fach / einfach) die Temperatur am kältesten
  Punkt des Fensters und heizt **genau so viel**, dass er 1 °C über dem Taupunkt bleibt
  (höchstens 2,5 °C über dem normalen Sollwert). An trockenen Tagen darf das Zimmer kühler sein.
  - **Erst lüften, dann heizen:** wird es knapp, kommt zuerst eine Lüften-Benachrichtigung;
    nachgeheizt wird erst nach 30 min (sofort, wenn das Fenster schon nass wäre oder niemand
    zu Hause ist).
  - **Nicht während der Schlafenszeit** (Standard an): nachts nur merken, morgens erinnern.
  - Läuft auch bei Abwesend/Urlaub als Sicherheitsnetz mit.
  - Ersetzt im Zimmer den pauschalen Schimmelschutz (+1 °C ab Feuchte-Schwelle).
- **Duscherkennung** (pro Zimmer): steigt die Luftfeuchte schnell an, kommt ein Lüften-Hinweis,
  danach wird 30 min lang trocken geheizt (+1,5 °C, höchstens bis Wohlfühltemperatur).
- **Gekippte Fenster:** IHC versteht Sensoren mit drei Zuständen (offen / gekippt / zu –
  Fenstergriff-Sensoren über Zigbee2MQTT/ZHA, Homematic IP mit `window_state`-Attribut, eigene
  Kipp-Kontakte). Pro Zimmer: gekippt **wie offen** (Standard, wie bisher), **absenken**
  (Standard 3 °C) oder **ignorieren**; optional zählt „länger als X min gekippt“ als offen.
- **☀️ Sonnenprognose** (global, opt-in): an laut Vorhersage sonnigen Tagen heizen Zimmer mit
  Fensterausrichtung kurz bevor und während die Sonne aufs Fenster scheint etwas weniger
  (Standard 1 °C) – die Sonne heizt gratis, der Raum überhitzt nicht.
- **💡 Zeitplan-Vorschlag aus der Belegung:** Zimmer mit Bewegungsmelder oder Zimmer-Anwesenheit
  lernen pro Wochentag und Stunde, wann sie genutzt werden. Nach 2 Wochen schlägt IHC im
  Zeitplan-Tab einen Zeitplan vor – ein Klick übernimmt ihn (Service `apply_schedule_suggestion`).
- **🎚 Direkte Ventilsteuerung** (pro Zimmer): für Thermostate mit einstellbarer Ventilöffnung
  (z. B. Sonoff TRVZB) gibt IHC die maximale Öffnung aus der Regelabweichung vor – nur in
  10-%-Schritten (Funk/Batterie). Wird automatisch erkannt.
- **⚡ Lastabwurf** (global, opt-in): Hausleistung über der Grenze → alle Zimmer kurz 2 °C zurück,
  Freigabe erst nach 2 min unter 90 % der Grenze. Banner auf dem Dashboard.
- **🗣 Sprachbefehle:** Blueprint `blueprints/automation/intelligent_heating_control/ihc_voice.yaml`
  für den HA-Sprachassistenten („Mir ist kalt im Bad“, „Bad aufheizen“, „Schlafzimmer auf Eco“,
  „Heizung Urlaub“). Services nehmen dafür jetzt auch Zimmernamen statt IDs (`name`).
- **📋 Zeitplan übertragen:** Zeitplan eines Zimmers auf andere Zimmer oder eine ganze Heizgruppe
  kopieren (Zeitplan-Tab, Service `copy_schedule`).
- **🗓 Wochenbericht** (opt-in): montags kurz Verbrauch, gespart, feuchte Zimmer, Eingriffe von
  Hand; Event `intelligent_heating_control_weekly_report`.
- **🔬 Wissenschaftlich überarbeitet** (Normen & Studien, siehe README):
  - **Gefühlte Temperatur = operative Temperatur** (ISO 7730 / EN 16798): Mittel aus Luft- und
    Strahlungstemperatur (kalte Wände/Fenster aus Außentemperatur und Fensterart) plus kleiner
    Trockenluft-Term. Ersetzt die Steadman-Formel (für draußen bei Hitze gemacht, übertrieb die
    Luftfeuchte drinnen). Die Anpassung rechnet nur auf, was die Heizkurve nicht schon ausgleicht –
    keine doppelte Kompensation.
  - **Gedämpfte Außentemperatur** (opt-in): Heizkurve mit dem Mittel aus aktueller Temperatur und
    dem gleitenden Mehrtagesmittel nach EN 16798 (α = 0,8) – so träge wie das Gebäude.
  - **Schimmel-Index nach Dauer** (VTT-ähnlich): Oberflächenfeuchte an der kältesten Wandstelle
    (DIN 4108-2, fRsi 0,70) wird über die Zeit aufsummiert (Index 0–6, wächst über 80 %, klingt
    langsam ab). Reparatur-Hinweis „Schimmelgefahr“ ab 1, Kachel-Hinweis. Der Taupunkt-Wächter heizt
    bei bloß knappem Abstand erst, wenn sich Feuchte aufsummiert hat (sonst nur Lüften-Hinweis).
  - **RC-Wärmemodell pro Zimmer:** lernt online (rekursive kleinste Quadrate) Zeitkonstante,
    Heizleistung und Sonnengewinn; sagt die Raumtemperatur in 3 h und die Aufheizzeit voraus und
    verbessert damit Optimum-Start.
  - **Absenkungs-Berater:** aus der Zeitkonstante, wie tief Eco/Schlafen in 8 h sinnvoll ist und
    was es spart; bei Wärmepumpe höchstens 2 °C. Optional „Absenkung automatisch begrenzen“.
  - Neue Karte „🔬 Raumphysik“ im Status-Tab.
- Zimmerkachel zeigt „🪟 gekippt“, „💧 bitte lüften“, „💧 heizt nach, damit die Fenster trocken
  bleiben“, „🚿 trocknet“; „Warum dieser Sollwert“ kennt Kippen, Taupunkt und Trocknen.

### Aus Heizungsbauer-Sicht (Beta, Rückmeldung über Issues)
- **Durchfluss-Zimmer** (Experte → Einstellungen): Wärmepumpen (Abtauen) und viele Kessel brauchen
  immer etwas Wasserdurchfluss. Heizt kein anderes Zimmer, hält IHC das Ventil im gewählten Zimmer
  leicht offen (Ist + 1 °C), und dieses Zimmer wird nie ganz geschlossen. Standard: aus.
- **Gestaffeltes Schließen:** schließen viele Ventile in derselben Minute (z. B. Abwesend), taktet
  der Wärmeerzeuger. IHC senkt höchstens 2 Zimmer pro Zyklus deutlich ab, der Rest folgt eine
  Minute später.
- **Raumtemperatur-Kurve:** heißt jetzt so (vorher „Heizkurve“) – sie legt Raum-Sollwerte fest,
  nicht die Vorlauftemperatur des Kessels. Neue Installationen bekommen eine flache Kurve
  (22 → 20 °C), weil die Heizungsanlage die Außentemperatur über ihre eigene Heizkurve schon
  ausgleicht. Bestehende Kurven bleiben unverändert.
- Issue-Vorlagen für Fehler, Beta-Rückmeldungen und Ideen.

### Behoben
- Fenstersensoren, die „open“/„tilted“ statt „on“ melden (z. B. Fenstergriffe), wurden nie als
  offen erkannt – IHC heizte bei offenem Fenster weiter.

## [2.7.3] - 2026-11-28

### Geändert (weniger Funk, weniger Ventilbewegung)
- **Kein Pendeln an der Rundungsgrenze mehr:** Lag der berechnete Sollwert genau zwischen zwei
  halben Grad (z. B. 20,74/20,76 °C – Außentemperatur und gefühlte Temperatur ändern ihn
  minütlich ein wenig), sendete IHC abwechselnd 20,5 und 21,0 °C. Im Live-Verlauf waren das bis
  zu 9 von 32 Befehlen pro Thermostat und Tag. IHC behält den gesendeten Schritt jetzt, bis der
  Wert klar näher am nächsten liegt (¾ Schritt).
- **Neustart/Update ohne Ventilfahrten:** Während der Start-Wartezeit schickt IHC gar nichts mehr –
  die Thermostate behalten ihren Sollwert. Vorher gingen alle auf Frostschutz und eine Minute
  später zurück (zwei Befehle und ein komplettes Zu/Auf je Ventil bei jedem Neustart).

## [2.7.2] - 2026-11-28

### Behoben
- **Von Hand hochgedreht, aber IHC stellte sofort zurück:** War gerade „Restwärme nutzen“ aktiv
  (Ventil früher zu, Thermostat-Sollwert also etwas abgesenkt) und jemand drehte das Thermostat
  hoch, schickte IHC Sekunden später wieder den abgesenkten Wert – bei jedem Versuch. Zwei
  Ursachen, beide behoben:
  - Eine im selben Durchlauf erkannte Bedienung von Hand wird jetzt sofort gesendet (vorher ging
    noch einmal der alte Zeitplan-Wert raus).
  - Restwärme nutzen greift nie bei einer von Hand gesetzten Temperatur (Manuell/Boost/Schwelle)
    und beendet das frühe Schließen, sobald der Sollwert steigt.

## [2.7.1] - 2026-11-27

### Behoben
- **Von Hand eingestellte Temperatur wurde wieder hochgedreht:** Wer das Thermostat von Hand
  verstellt (oder ein Zimmer auf „Manuell“ stellt), bekommt jetzt genau diesen Wert. Vorher hat
  der Schimmelschutz bei hoher Luftfeuchte +1 °C draufgelegt – z. B. Schlafzimmer auf 17 °C
  gedreht, Thermostat sprang auf 18 °C. Gilt auch für Sonnenstrom-, Strompreis-, Kälteprognose-,
  CO₂- und Gefühlte-Temperatur-Zuschläge. Das Schimmelrisiko wird weiter angezeigt (Lüftungsempfehlung).
- **„Gefühlte Temperatur“ konnte das Eco-/Schlaf-/Abwesend-Maximum überschreiten:** Der Zuschlag
  wurde erst nach der Obergrenze aufgeschlagen („Schlafen max. 17 °C“ → 18 °C). Er läuft jetzt
  davor, das Maximum gilt hart.

- **Fälschlich „Manuell“:** Meldete ein Thermostat einen älteren IHC-Befehl verspätet zurück,
  hielt IHC das für eine Bedienung von Hand und schaltete auf Manuell. IHC gibt jetzt jedem
  eigenen Befehl eine Kennung (HA-Context) mit und erkennt seine eigenen Befehle wieder.
- Zustands-Listener werden beim Neuladen der Integration abgemeldet.

### Neu
- **Warum Manuell?** IHC erkennt, wodurch ein Zimmer auf Manuell gegangen ist: *am Thermostat
  gedreht* (mehrere kleine Schritte), *am Thermostat oder in der Hersteller-App* (einzelner Sprung
  ohne Home Assistant), *in Home Assistant (Person)*, *durch Automation „…“* oder *in IHC
  eingestellt*. Steht in der Zimmerkachel, im Zimmer-Detail und in der Benachrichtigung; die
  letzten Eingriffe aller Zimmer zeigt die Karte „✋ Manuelle Eingriffe“ im Status-Tab.
  Attribute `manual_trigger` (Zimmer) und `manual_log` (Gesamtanforderung).
- **Warum dieser Sollwert?** Unter dem Soll in der Zimmerkachel und im Zimmer-Detail steht, wie er
  zustande kommt, z. B. „20.5 + 0.5 gefühlt“ oder „17.0 − 1.0 Maximum“. Neue Attribute
  `target_base` und `target_adjustments` (Liste aus `key` + `delta`) an jeder Zimmer-Klima-Entität.

## [2.7.0] - 2026-11-22

### Neu: ♨️ Restwärme nutzen
- Ein Heizkörper gibt nach dem Schließen des Ventils noch Wärme ab – der Raum wird oft noch
  0,3–1 °C wärmer als gewünscht. IHC **lernt das pro Zimmer**: Nach jeder Heizphase (ab 10 min)
  misst es mit dem Raumthermometer, wie weit die Temperatur danach noch steigt und wann der
  Höhepunkt erreicht ist (Median der letzten 10 Messungen, ab 3 Messungen aktiv, max. 1,5 °C).
- Danach **schließt IHC das Ventil entsprechend früher**: Fehlt nur noch so viel bis zum Sollwert,
  wie der Heizkörper nachheizt, bekommt das Thermostat kurz einen niedrigeren Sollwert. Die
  Restwärme bringt den Raum auf die Wunschtemperatur statt darüber. Fällt die Temperatur wieder,
  gilt sofort der normale Sollwert. Weniger Überheizen, weniger Verbrauch.
- Standard an, braucht ein Raumthermometer und ein Heizsignal des Thermostats (Ventilstellung
  oder „heizt“). Abschaltbar unter Einstellungen → Temperaturen. Nicht bei offenem Fenster,
  Boost, Sicherheitsschwelle, Sommer/inaktiver Heizperiode oder ausgeschaltetem Zimmer.
- Sichtbar: „♨️ Restwärme“ auf der Zimmerkachel und im Zimmer, Lernstand im Analyse-Tab,
  Zeile in „Was IHC automatisch macht“ und „Was IHC in diesem Zimmer nutzt“. Attribute
  `afterheat_overshoot/_minutes/_samples/_coasting`, neue Einstellung `afterheat_enabled`.

### Neu: ⚠️ Sicherheitsmodus bei ausgefallenem Raumthermometer
- Ein Sensor mit leerer Batterie bleibt in HA oft „verfügbar“ und zeigt stundenlang denselben
  Wert. IHC erkennt das jetzt (seit 4 h keine Meldung) und verwirft den eingefrorenen Wert: Das
  Zimmer regelt mit dem Fühler des Thermostats weiter, ein Thermostat mit übertragenem Raumfühler
  (Sonoff, Aqara …) wird auf seinen eigenen Fühler zurückgeschaltet. Hinweis auf der Kachel und
  unter Reparaturen; meldet der Sensor wieder, läuft alles normal weiter.

### Neu: 🔧 Hydraulischer Abgleich & Vorlauftemperatur
- IHC vergleicht, wie weit die Ventile der Zimmer beim Heizen öffnen und wie schnell sie warm
  werden. Zimmer, die mit voll offenem Ventil kalt bleiben („zu wenig Heizwasser“) oder kaum
  öffnen („mehr als nötig“), bekommen einen konkreten Hinweis zur Voreinstellung am Ventil.
- Werden alle Zimmer mit halb offenen Ventilen warm, empfiehlt IHC, die Heizkurve am Kessel /
  an der Wärmepumpe um 3–5 K zu senken (umgekehrt anheben). Nur Hinweise, IHC verstellt nichts.

### Neu: 💶 Spar-Bilanz & 📬 Monatsbericht
- Status-Tab: was IHC diesen Monat gespart hat (kWh und €), aufgeteilt nach Zeitplan & Nacht,
  Abwesenheit, Urlaub, Fenster-Pausen, Spar-Regler und Restwärme – verglichen mit einem
  Thermostat, das immer die Wohlfühltemperatur hält.
- Am Monatsanfang eine Benachrichtigung mit Verbrauch, Vergleich zum Vormonat, Spar-Bilanz und
  Hinweisen (Hydraulik, Vorlauf, ausgefallene Sensoren) plus Event
  `intelligent_heating_control_monthly_report`. Abschaltbar.

### Behoben (HACS-Review)
- **Einrichtung mit leeren optionalen Feldern schlug fehl:** Außentemperatursensor (Ersteinrichtung),
  Sommer-/Heizperioden-Schalter, Batteriesensor, Kessel-Schalter, Lux- und Präsenzsensor hatten im
  Einrichtungs-/Optionsdialog einen leeren Standardwert, den die Entitätsauswahl ablehnt. Wer ein
  solches (optionales!) Feld leer ließ, konnte nicht speichern. Jetzt Vorschlagswert statt
  Standardwert; ein geleertes Feld wird als leer gespeichert.
- **Werte anderer Integrationen landeten teils ungeschützt im HTML des Panels** (Wetterzustand,
  Vorhersagewerte, Gruppen- und Zimmernamen in der Gruppenliste, Zeitplan-Modi, Entitäts-IDs in
  Eingabefeldern) – auch in den Lovelace-Karten. Jetzt wird jeder eingesetzte Datenwert escaped,
  Meldungen (Toasts) sind reiner Text.
- Neue Prüfungen in der CI: ein JavaScript-Parser (acorn) findet jeden ungeschützten Datenwert in
  HTML-Vorlagen (`tests/tools/check_html_escape.js`), ein Test verbietet Standardwerte bei
  Einzel-Entitätsfeldern, und Szenario-Tests gehen alle Dialoge mit leeren Feldern durch.

### Verbessert
- **Sturmschutz für Rollläden zweistufig:** ab der Warn-Schwelle (Standard 25 km/h) bewegt IHC
  die Rollläden nicht mehr, ab der Sturm-Schwelle fahren sie in Schutzstellung. Danach erst wieder
  normal, wenn es eine Wartezeit lang (Standard 15 min) ruhig war. Böen werden berücksichtigt.
- **„Heizperiode blockiert“ und „Zimmer wird nicht wärmer“** erscheinen jetzt unter Einstellungen →
  System → Reparaturen (in der HA-Sprache) statt als Pop-up und verschwinden von selbst.

## [2.6.1] - 2026-11-22

### Behoben
- **Thermostat-Korrektur-Vorschlag (Analyse-Tab) war veraltet:** Er verglich die im Leerlauf
  gemessene Abweichung mit dem eingestellten −2 °C, obwohl der Standard seit 2.6 nur bei warmem
  Heizkörper wirkt (im Leerlauf ≈ 0). Dadurch schlug er in fast jedem Zimmer unnötig „0 °C“ vor.
  Jetzt wird mit dem tatsächlich wirksamen Wert verglichen, die Karte bleibt bei Raumfühler im
  Thermostat weg, und Messungen kurz nach dem Heizen (Heizkörper noch warm) zählen nicht mehr.
- Neu: **„Übernehmen“-Knopf** direkt in der Karte (und „Automatik (Standard)“ zum Zurücksetzen),
  statt eines Verweises auf einen Dialog, den es seit 2.6 nicht mehr gibt.
- **Sensorlose Fenstererkennung:** Das Häkchen in den Einstellungen erschien leer, wenn der Wert
  nicht ausdrücklich gesetzt war, obwohl die Funktion standardmäßig an ist – Speichern hätte sie
  abgeschaltet.
- Kälteprognose-Hinweis in den Einstellungen berücksichtigt jetzt die mehrtägige Vorschau.
- Drei Hinweise verwiesen noch auf den entfernten „Zimmer bearbeiten“-Dialog.
- Neue Tests: Panel-Standardwerte müssen den Backend-Standards entsprechen (Ja/Nein und Zahlen),
  keine Verweise auf entfernte Dialoge.

## [2.6.0] - 2026-11-22

### Für jeden: wenig bis alle Sensoren, Einsteiger bis Bastler
- **Willkommensbildschirm + automatische Zimmererkennung:** IHC liest deine Home-Assistant-Bereiche
  und schlägt pro Bereich ein fertiges Zimmer vor (Thermostate, Raumthermometer, Fensterkontakte,
  Feuchtesensor) – Haken setzen, anlegen, fertig. Neuer Service `add_rooms`.
- **Schnellstart beim Zimmer anlegen:** statt über 130 Feldern nur noch Name, Thermostat(e),
  optionales Thermometer/Fensterkontakt und Wohlfühltemperatur (Regler). Optional „aus
  HA-Bereich übernehmen“. Alles Weitere im Zimmer unter ⚙️ Einstellungen.
- **Einfach-/Experten-Ansicht** (Schalter oben rechts, Standard: einfach): Profi-Funktionen
  (Kalibrierung, Rollladen, Energiepreise, Kessel-Relais, Kalkschutz, Analyse- und Heizkurven-Tab …)
  werden ausgeblendet, solange sie nicht genutzt werden.
- **Erklärkarten:** „🤖 Was IHC automatisch macht“ (Einstellungen) und „🧭 Was IHC in diesem Zimmer
  nutzt“ (Zimmer) – mit Tipps, welcher Sensor was verbessern würde.
- **Ohne Außensensor:** Außentemperatur kommt automatisch aus der Wetter-Entität (eine frische
  HA-Installation hat Met.no). Ohne konfigurierte Wetter-Entität nimmt IHC die erste vorhandene.
- **Sensorlose Fenstererkennung ist jetzt standardmäßig an** (nur für Zimmer ohne Fensterkontakt).
- Verständlichere Begriffe: „Heizung – Heizt gerade / Alle Zimmer sind warm genug“ statt
  „TRV-Modus“, „Wohlfühltemperatur“ statt „Komfort Fallback“; Einrichtungsassistent erklärt,
  dass der Außensensor optional ist.

### Rollläden wie bei Loxone
- **Tagesablauf in der Heizsaison:** nachts zu (Wärmedämmung) → morgens zu, bis die Sonne auf die
  Fassade kommt (spätestens zu einer einstellbaren Uhrzeit, z. B. für Nordfenster) → Sonnenwärme
  nutzen, beschattet wird erst bei echter Überhitzung → abends wieder zu. Im Sommer vorsorglich
  beschatten. Neue Optionen „Nachts schließen“, „Morgens öffnen“ (Sonne/Sonnenaufgang),
  „Spätestens öffnen um“.
- Bewölkung über den Helligkeitssensor oder – ohne Sensor – über die Wettervorhersage
  (Zustand/`cloud_coverage`); bei Wolken keine Sonnenlogik.
- **Markisen** werden richtig herum gefahren (offen = ausgefahren) und nicht nachts geschlossen.
- Kindersicherung gilt auch für Rollläden; IHC öffnet nur Rollläden wieder, die es selbst
  geschlossen hat. Statusanzeige im Zimmer („🌙 nachts zu“, „☀️ offen – Sonnenwärme“, …).
- Solarwärme nicht mehr erst ab +5 °C außen (Standard jetzt −20 °C) – gerade an kalten
  Sonnentagen bringt sie am meisten.

### Gleiche Automatik mit wenigen Sensoren
- Anwesenheit automatisch aus allen HA-Personen mit Standort (Companion-App), mind. 20 min
  Verzögerung; unbekannte/offline Tracker lösen nie „Abwesend“ aus (auch nicht beim Start).
- Außenfeuchte aus der Wetter-Entität; ohne Raumthermometer wird die Thermostat-Temperatur nur noch
  korrigiert, solange der Heizkörper warm ist (vorher pauschal −2 °C → im Leerlauf 2 °C zu wenig).
- Sensorlose Fenstererkennung lernt pro Zimmer die normale Temperatur-Unruhe (z. B. Bad nach dem
  Duschen) und hebt die Schwelle dort automatisch an.

### Heizkosten sparen
- **Spar-Regler** (0–3 °C) für alle Wohlfühl-/Zeitplan-Temperaturen mit Ersparnis-Schätzung.
- **Fenster-offen-Erinnerung** nach 15 min bei Kälte (Benachrichtigung + Event
  `intelligent_heating_control_window_open_too_long` für eigene Automationen).
- **Zeitplan-Vorlagen** (Berufstätig, Homeoffice, Familie, Immer zu Hause, Schlafzimmer, Bad).

### Komfort
- **„🥶 Mir ist kalt / 🥵 Mir ist warm“** pro Zimmer (Dashboard, Buttons `button.ihc_<zimmer>_mir_ist_kalt/warm`,
  Service `feel`): sofort ±1 °C für eine einstellbare Zeit (stapelbar bis ±2 °C). IHC lernt daraus
  vorsichtig pro Tageszeit (ab 3 Rückmeldungen, max. ±1,5 °C, 30 Tage Gedächtnis); zurücksetzbar
  (Service `reset_comfort_learning`).
- **Warm aufwachen:** nutzt den Handy-Wecker aus der HA-App (`sensor.*_next_alarm`) – das Zimmer
  ist warm, wenn der Wecker klingelt, auch wenn er sich jeden Tag ändert.
- **Lieblingstemperatur pro Person:** ±°C je HA-Person; es gilt der Mittelwert aller, die zuhause sind.
- **Raumfühler ins Thermostat:** IHC erkennt Thermostate mit Eingang für einen externen Fühler
  (Sonoff TRVZB, Danfoss Ally, Bosch …) und überträgt die echte Raumtemperatur dorthin.

### Thermostat-Erkennung & Verbrauch
- **IHC erkennt das Thermostat-Modell** (Geräteregister): Ventilstellung auch als eigener Sensor,
  Fühlereingang, Kalibrierung, Schrittweite, Aus-/Boost-Unterstützung; kleine Eigenheiten-Tabelle
  (eQ-3 Funk-Duty-Cycle, Bosch/Danfoss Fühler-Wiederholung, Tuya „auto“-Modus). Sichtbar als
  „🔎 IHC hat erkannt“ im Zimmer.
- **Verbrauch physikalisch statt „Heizminuten × Nennleistung“** (vorher 2–10× zu hoch): Heizkörper-
  Leistung nach EN 442 bei der tatsächlichen Vorlauftemperatur (witterungsgeführt geschätzt oder
  Vorlauffühler), Ventilöffnung, Wirkungsgrad/JAZ je Heizungsart; optional echter Zähler zur
  täglichen Kalibrierung. Heizkörper-Rechner (Typ + Größe → kW) im Zimmer.

### Mehr Sprachen
- Oberfläche jetzt zusätzlich auf **Französisch, Niederländisch, Spanisch, Italienisch, Polnisch,
  Tschechisch, Dänisch und Schwedisch** (alles aus der einfachen Ansicht; längere Hilfetexte und
  Expertenbereich auf Englisch). Lovelace-Karten und HA-Einrichtung/Reparaturen ebenfalls übersetzt.

### Englisch & Reparaturen
- **Englische Oberfläche** für alle nicht-deutschen HA-Sprachen (Panel und Dashboard-Karten),
  Benachrichtigungen in der HA-Sprache.
- **Einstellungen → Reparaturen:** Einträge für Entitäten, die in IHC konfiguriert sind aber nicht
  existieren, oder Thermostate/Sensoren, die über eine Stunde nicht erreichbar sind.

### Neu
- **Sensorlose Fenstererkennung (Temperatursturz):** Zimmer **ohne** Fenstersensor erkennen ein
  offenes Fenster jetzt an einem plötzlichen Temperaturabfall (Standard: 0,8 °C in 6 min) und
  pausieren das Thermostat – bis die Temperatur wieder steigt, höchstens 20 min. Abschaltbar unter
  Einstellungen; ein echter Fenstersensor hat immer Vorrang. Dashboard-Hinweis
  „🪟 Fenster offen erkannt (Temperatursturz)", Attribut `window_auto_detected`.
- **Diagnose-Download:** Geräte & Dienste → IHC → ⋮ → „Diagnose herunterladen" liefert
  Konfiguration + Live-Entscheidung pro Zimmer als JSON (Standort/Personen geschwärzt) – ideal für
  Bug-Reports.

### Behoben
- **Neuinstallationen speicherten nie ihren Zustand:** zwei Attribute existierten nur, wenn schon
  ein Speicherstand vorhanden war – jedes Speichern brach ab (Zimmermodi, Boost, Verlauf gingen bei
  jedem Neustart bis zum ersten Mitternachtswechsel verloren).
- **Datenverlust im Zimmer-Detail:** 15 Felder kamen nie im Panel an. Beim Speichern wurden
  Rollläden, Himmelsrichtung, Schlaf-Profil und zusätzliche Temperatursensoren gelöscht;
  Schimmel-, CO₂- und Lüftungshinweise wurden nie angezeigt. Heizgradtage-Einstellungen wurden beim
  Speichern auf Standard zurückgesetzt. Ein neuer Test verhindert solche Lücken künftig.
- Nach „Thermostat aus → heizen“ wird der Sollwert einmal sicher gesendet (Tuya & Co. stellen
  sonst ihren eigenen Wert ein).
- Strompreise: 15-Minuten-Preise (Nordpool seit 10/2025) und Preislisten als Objekte; ein solcher
  Eintrag brach vorher den ganzen Regelzyklus ab. Preisdiagramm zeigt stündliche Mittelwerte.
- Urlaubskalender: neuer Versuch, wenn der Kalender beim Start noch nicht geladen ist; eine
  Neulade-Sperre wurde nach Kalender- und Heizgruppen-Änderungen nie aufgehoben (Änderungen im
  HA-Optionsdialog wirkten dann erst nach einem Neustart).
- Dashboard-Karten: „Nächste Schaltzeit“ war immer leer, Neuaufbau bei jedem HA-Update
  verschluckte Klicks, Boost-Abbruch setzte den Zimmermodus zurück, Namen nicht escaped.
- Fehler in optionalen Funktionen werden einmal als Warnung geloggt statt unsichtbar.
- **Wettervorhersage-Funktionen waren auf aktuellem Home Assistant tot:** HA liefert das
  `forecast`-Attribut seit 2024.3 nicht mehr – Kälteprognose-Frühstart, Mehrtages-Vorschau und
  Prognose-Vorheizen bekamen immer eine leere Liste. IHC fragt die Vorhersage jetzt über
  `weather.get_forecasts` ab (alle 30 min, täglich oder zweimal täglich).
- **Lüftungsempfehlung war komplett kaputt:** ein Tippfehler (`mold` statt `room_humidity`) warf bei
  jedem Zyklus einen stillen Fehler – Lüftungsempfehlung, `co2_ppm` und CO₂-Prognose blieben für
  alle Zimmer leer, die Lüftungs-Binary-Sensoren waren nie „an".
- **Kalkschutz schaltete Zimmer auf „Manuell 30 °C":** während der Ventilübung meldete das
  Thermostat seinen Maximalwert, IHC hielt das für eine Handverstellung – das Zimmer heizte danach
  bis zum nächsten Zeitplanwechsel auf Maximum. Außerdem: Kindersicherung wird respektiert, im
  Sommer ausgeschaltete Thermostate werden für die Übung eingeschaltet (vorher öffnete das Ventil
  gar nicht), kein Hin-und-Her mehr zwischen Übung und normalem Sollwert.
- **Batterie-Drain im Sommer:** „Thermostat aus" wurde jede Minute erneut an jedes TRV gesendet,
  auch wenn es schon aus war (ebenso der Frostschutz-Sollwert bei TRVs ohne Aus-Modus).
- **Fenster-offen-Temperatur heizte ausgeschaltete Zimmer:** mit konfigurierter
  `window_open_temp` bekam ein Zimmer im Modus Aus, bei System Aus oder Sommerautomatik trotzdem
  z. B. 15 °C gesendet, sobald ein Fenster offen war.
- **Fenster-Wiederherstellung „vorheriger Wert" wirkte nur 60 Sekunden:** der wiederhergestellte
  Sollwert wird jetzt gehalten, bis Zeitplan/Modus wirklich wechseln.
- **Zeitpläne liefen in der falschen Zeitzone,** wenn Betriebssystem und Home Assistant
  unterschiedliche Zeitzonen haben (z. B. Docker ohne `TZ`): Zeitplan, Vorheizen, Manuell-Reset und
  Verlaufs-Zeitstempel nutzen jetzt durchgehend die HA-Zeitzone.
- **Gefühlte-Temperatur-Anpassung** wurde erst nach der Anforderungsberechnung angewendet –
  angezeigte Anforderung und gesendeter Sollwert passten nicht zusammen.
- **Boost per TRV-Preset** konnte fälschlich als manuelle Verstellung erkannt werden.
- Ungenutzter „Zimmer bearbeiten“-Dialog (~770 Zeilen toter Code) entfernt.
- **Panel:** Zimmernamen mit `&`, `<` oder Anführungszeichen zerschossen die Anzeige (jetzt
  escaped); Panel blieb leer, wenn der Browser `localStorage` blockiert (Privatmodus,
  eingeschränkte App-Webviews); Übersicht zeigte TRV- statt Raumsensor-Luftfeuchte; „gefühlt"-Chip
  zeigte immer 🥵, auch wenn es sich kälter anfühlt; Ø-Aufheizzeit wird gerundet.

## [2.5.0] - 2026-11-11

### Neu
- **Heizt-Anzeige ohne Ventilstellung:** Thermostate ohne `hvac_action`/Ventilposition (z. B. Matter)
  gelten als heizend, wenn ihr Sollwert mindestens 0,5 °C über ihrer eigenen Temperatur liegt –
  ein geschlossenes Ventil zeigt jetzt „Leerlauf" statt „heizt". Wirkt auch auf Laufzeit/kWh.
- **Dashboard-Karten:** Luftfeuchte vom Thermostat (💧 TRV) und gefühlte Temperatur (🥵) als Chips;
  die Raum-Luftfeuchte kam bisher nie im Panel an (Mapping fehlte). TRV-Luftfeuchte wird bei
  Thermostaten ohne Attribut aus dem Feuchte-Sensor des eigenen Geräts gelesen.
- **Decision-Sensor pro Zimmer:** `sensor.ihc_<zimmer>_entscheidung` (Regel + lesbarer Grund +
  „warum heizt es nicht"), Event `intelligent_heating_control_decision_changed`.
- **Kindersicherung pro Zimmer** (`switch.ihc_<zimmer>_kindersicherung`) und globaler
  **Reset-Button**/Service `reset_all_rooms`.
- **Kessel-/Pumpen-Relais-Signal** (optional, additiv zur TRV-Steuerung) mit Mindest-Ein/Aus-Zeiten.
- **Rollo:** abendliche Privatsphäre-Schließung, Lux-Hysterese, Erkennung manueller Übersteuerung,
  Blendschutz-Zone.
- **Echtes Lastmanagement:** Solar-Boost und Preis-Offset berücksichtigen den Batterie-Ladestand.
- **Schimmelschutz-Option:** darf das Eco-/Schlaf-/Abwesend-Maximum überschreiten (Standard aus).
- **Prioritätenkette** dokumentiert (CLAUDE.md Kapitel 15).

### Behoben
- Eco-/Schlaf-/Abwesend-Maximum wird von Aufschlägen nicht mehr überschritten (2.3.1).
- Admin-Services (Zimmer speichern/löschen, Einstellungen) unter HA 2026.11 (2.3.2).
- `hacs.json`: Mindest-HA auf 2024.7.0 korrigiert (Panel nutzt `StaticPathConfig`).

### Geplant (2.5.1)
- `via_device` → `via_device_id`, `native_*`-Climate-Attribute, `runtime_data` (HA-Deprecations,
  Frist 2027.8/2027.11).

## [2.3.2] - 2026-11-11

### Behoben
- **Admin-Services unter HA 2026.11 unbenutzbar:** `update_room`, `add_room`, `remove_room`,
  `update_global_settings`, `reset_stats` und die Gruppen-Services schlugen mit „not a valid option
  at 'id'" fehl (Zimmer-Einstellungen speichern ging nicht). HA registriert Admin-Services seitdem
  standardmäßig mit einem leeren, strikten Schema. IHC nutzt jetzt einen eigenen Admin-Wrapper
  ohne Schema (gleiche Admin-Prüfung).

## [2.3.1] - 2026-11-11

### Behoben
- **Eco-/Schlaf-/Abwesend-Maximum wurde von Aufschlägen übersprungen:** Schimmelschutz (+1 °C),
  Solar-, Preis-, Kälteprognose- und CO₂-Aufschlag begrenzten nur auf das harte Raummaximum.
  Bei Schlaf-Maximum 17 °C und Schimmelrisiko wurde so 16,8 + 1 = 17,8 (angezeigt 18 °C) geheizt.
  Nach allen Aufschlägen wird jetzt auf das Maximum des aktiven Modus begrenzt (ausgenommen
  Komfort-Verlängerung und Schlaf-Temperaturprofil).

## [2.3.0] - 2026-10-31

### Neu
- **Pro-Zimmer Energie- und Leistungs-Sensoren:** `sensor.ihc_<zimmer>_energie_heute` (kWh,
  total_increasing – dieselbe Schätzung die intern schon lief, jetzt als eigene Entity statt nur
  als Climate-Attribut; `energy_yesterday_kwh` als Attribut dran) und
  `sensor.ihc_<zimmer>_leistung` (W, momentan – Heizkörper-Nennleistung × aktuelle TRV-
  Ventilöffnung, Fallback auf berechnete Anforderung ohne Ventilsignal).
- **Heizgradtage:** `sensor.ihc_heizgradtage` (Kd, kumulativ, total_increasing) – gespeist aus dem
  bereits vorhandenen rollierenden Außentemperatur-Tagesmittel der automatischen
  Heizperioden-Erkennung. Referenz-/Schwellentemperatur konfigurierbar (`degree_day_base_temp`/
  `_threshold_temp`, Standard 20 °C / 15 °C). Als `total_increasing`-Sensor liefert HAs eigene
  Langzeitstatistik automatisch Monats-/Jahressummen, ohne dass IHC selbst Jahre an Historie
  vorhalten muss – Grundlage für ein TRV-basiertes Effizienz-Dashboard (Lovelace, analog zu einem
  Gas-Verbrauchs-Dashboard, nur mit TRV-Daten statt Gaszähler).

---

## [2.2.0] - 2026-10-19

### Neu
- **Mehrere Temperatursensoren pro Zimmer mit Belegungs-Gewichtung:** Neues `CONF_TEMP_SENSORS`
  (Liste von Sensor + optionaler Anwesenheits-Entity + Gewicht). Ein Sensor dessen `presence_entity`
  gerade "on" ist zählt 3x stärker. 0/1 Sensor konfiguriert = exakt bisheriges Verhalten.
- **Mehrtägige Wetterprognose-Vorheizung:** `CONF_FORECAST_LOOKAHEAD_DAYS` (Standard 1 Tag, bis zu
  3) ersetzt die bisherige Nur-heute-Prüfung bei Sommerautomatik-Override, Heizperioden-
  Reaktivierung und Vorheizzeit-Verlängerung. Kälteprognose-Banner zeigt jetzt korrekt "morgen
  Nacht"/"in X Tagen" statt immer "heute Nacht".
- **"Heizt laut TRV, aber Raum wird nicht wärmer"-Watchdog:** Erkennt wenn die TRV-Anforderung
  deutlich länger als die gelernte/erwartete Aufheizzeit ansteht, ohne dass die Temperatur
  nennenswert steigt – inkl. Persistent-Notification (`CONF_WARMUP_STALL_NOTIFY_ENABLED`).
- **Fester Timeout für manuelle Zimmer-Übersteuerung:** `CONF_MANUAL_OVERRIDE_TIMEOUT_MINUTES`
  (global, Standard aus) als dritte, unabhängige Reset-Bedingung für den "manuell"-Modus.
- **Rollo-Sicherheit:** Wind-/Regen-/Schnee-/Hagel-Sicherheitsabschaltung für die passive
  Solarsteuerung (nutzt das vorhandene `CONF_WEATHER_ENTITY`), plus getrennte Ein-/Austritts-
  Sonnenwinkel-Toleranz (Hysterese gegen Flackern bei Grenzlage).
- **Automatisches Release:** Neuer `Release`-Workflow taggt und veröffentlicht bei einem
  Versionsbump in `manifest.json` auf `main` automatisch ein GitHub Release (Notizen aus diesem
  CHANGELOG) – aber erst nachdem `Tests` und `Validate` auf demselben Commit grün sind.

### Gefixt
- **HACS-Review-Findings (hacs/default#10829):** Home-Assistant-Maintainer-Review vor Aufnahme in
  den HACS-Standard-Store fand vier Punkte, alle behoben: ungeschütztes `innerHTML` mit Entity-
  Namen/Status (XSS-Risiko, neuer `_esc()`-Helfer), config-ändernde Services ohne Admin-Pflicht
  (jetzt `async_register_admin_service`, Alltags-Services bleiben offen), blockierendes
  `panel_file.exists()` im Event-Loop (jetzt über `async_add_executor_job`), unterdrückter HACS-
  Brands-Check in `validate.yml` (unnötig, Repo hat bereits ein in-tree `brand/icon.png`).
  Zusätzlich: `update_room` übernahm bisher jeden beliebigen Feldnamen ungeprüft – jetzt mit
  Allow-List abgesichert, analog zu `update_global_settings`.
- **Raumfeuchte-Anzeige war an Schimmelschutz-Toggle gekoppelt:** `_check_mold_risk()` gab bei
  deaktiviertem Schimmelschutz komplett `None` zurück, was auch die reine Feuchte-*Anzeige*
  (dedizierter Luftfeuchtigkeits-Sensor, gefühlte Temperatur, Lüftungsempfehlung-Bewertung)
  stillschweigend mit ausgeschaltet hat. Rohwert jetzt über eigenen, ungated Helfer gelesen;
  Schimmelrisiko/Taupunkt bleiben weiterhin korrekt an den Toggle gekoppelt. Dashboard zeigt
  wieder zwei Feuchte-Chips pro Zimmer (Raumsensor + TRV).
- **Peak Shaving drosselte nur die Anzeige, nicht die TRVs:** Die gestaffelte Lastbegrenzung
  deckelte bisher nur `room_data["demand"]` (Diagnose-Wert), während der normale Heiz-Pfad
  weiterhin den vollen, ungedeckelten Sollwert an die TRVs sendete – das Feature hatte real keine
  Wirkung. Jetzt wirkt die Deckelung direkt auf den gesendeten TRV-Sollwert.
- **Codebase-Audit (6 Dimensionen + adversarielle Verifikation) – 6 Bugs behoben:**
  - Entity-Picker-Dropdown im Zimmer-Detail (`_renderRoomDetailSettings`) aktivierte sich nie, da
    `_attachEntityPickers()` nie auf den eigenen Container aufgerufen wurde; gleicher Bug auch im
    Add/Edit-Room-Modal bei neu hinzugefügten Komfort-Verlängerungs-Zeilen.
  - HA-`schedule.*`-Erkennung (YAML vs. UI-Helfer) war grundsätzlich falsch: suchte einen
    `config_entry` für die Schedule-Entity, den es für Storage-Collection-Helper nie gibt.
  - 5 globale + 2 Zimmer-Einstellungen waren über das native HA-Options-UI (Einstellungen →
    Geräte & Dienste → Konfigurieren) gar nicht erreichbar, da `config_flow.py` keine
    `vol.Optional`-Felder dafür hatte – nur über das Custom-Panel/Services nutzbar.
  - Zimmer-Detail Inline-Einstellungen: 5 Felder (`sleep_temp_profile`, `cover_entities`,
    `window_orientation`, `solar_passive_heat`, `solar_passive_cool`) fehlten dort, obwohl im
    Add/Edit-Modal längst vorhanden.
  - Tote Konstanten entfernt, `bool()`-Koerzierungsbug behoben (String `"false"` wurde zu `True`).

---

## [2.1.1] - 2026-10-14

### Gefixt
- **Entity-ID-Mismatch war Ursache für "Panel zeigt nur Standardwerte" (Issue #66):** Auf manchen
  HA-Installationen generiert Home Assistant für die globalen Entities (Gesamtanforderung,
  Außentemperatur, Heizkurven-Zieltemperatur, Systemmodus, Heizung-aktiv-Schalter, Laufzeit/
  Energie heute) eine lange, mit dem Device-Namen präfigierte Entity-ID
  (`sensor.intelligent_heating_control_ihc_gesamtanforderung`) statt der erwarteten kurzen Form
  (`sensor.ihc_gesamtanforderung`). Das Frontend hat nach der exakten kurzen ID gesucht, nichts
  gefunden und ist in Einstellungen-, Heizkurve- und Diagnose-Tab still auf Standardwerte
  zurückgefallen, obwohl gespeicherte Werte korrekt im Backend ankamen (sichtbar z.B. im
  Konfigurationsexport). Doppelt behoben: Frontend sucht die globalen Entities jetzt per
  Domain+Namens-Suffix statt exakter ID (wie bei den Zimmer-Entities schon immer), Backend pinnt
  `_attr_has_entity_name = False` jetzt auf allen Entity-Klassen (war zuvor nur in
  `binary_sensor.py` gesetzt), damit künftige Installationen erst gar keine lange ID bekommen.
- **Systemmodus-Pill im Dashboard sprang nach Klick kurz auf den alten Wert zurück:** Das
  Dashboard bevorzugte ein `system_mode`-Sensor-Attribut, das erst nach dem vollständigen
  (asynchronen) Update-Zyklus aktuell wird, statt den sofort aktualisierten
  `select.ihc_systemmodus`-Status. Dabei zunächst übersehen: dessen Zustand ist ein übersetztes
  Label ("Abwesend"), kein roher Modus-Schlüssel ("away") – jetzt per Reverse-Lookup sauber
  aufgelöst, bevor es für Pill-Highlighting/Override-Erkennung verwendet wird.
- **Konfigurationsexport lieferte leere Zimmerliste:** Der Export-Button griff im Frontend auf
  `this.coordinator` zu, das dort nie existiert hat (`rooms` war immer `[]`). Nutzt jetzt
  dieselbe Zimmer-Datenquelle wie der Rest des Panels.
- **Sommermodus-/Heizperioden-Schalterstatus nirgends im Dashboard sichtbar:** Wird jetzt immer
  angezeigt, sobald dem jeweiligen Feature eine Entity zugeordnet ist (an oder aus).
- **Neue Einstellungen (Hysterese, automatische Heizperioden-Erkennung, u.a.) waren in den
  Einstellungen unauffindbar:** Die zugehörige Karte "Temperaturen & Sommerautomatik" öffnet
  jetzt standardmäßig.

### Klargestellt
- **Systemmodus bleibt absolut, genau wie Fenster-offen.** Kurzzeitig (nur auf dem Entwicklungs-
  Branch, nie released) hatten wir das umgedreht, sodass jeder bewusst gewählte Zimmermodus
  (Komfort/Eco/Schlaf/Abwesend/Aus/Manuell) gegen den Systemmodus gewinnt. Nach Rückfrage:
  gemeint war eigentlich das eigenständige **Gruppenmodus**-Feature, nicht der globale
  Systemmodus. Systemmodus (Abwesend/Urlaub/Gäste/Heizen/Aus) übersteuert also weiterhin
  bedingungslos jedes Zimmer, auch ein einzeln auf "Aus" gestelltes (das war der eigentliche,
  in [2.1.0] behobene Bug). Fenster-offen bleibt ebenfalls immer der stärkste Zustand.
- **Gruppenmodus verhält sich bereits wie gewünscht, ohne Code-Änderung:** ein Klick auf einen
  Gruppen-Modus-Button schreibt den gewählten Modus einmalig in jedes Mitgliedszimmer – danach
  gibt es keinen dauerhaft durchgesetzten "Gruppenzustand" mehr. Änderst du danach ein einzelnes
  Zimmer manuell (z.B. weil es gerade kalt ist und die Automatik daneben liegt), bleibt das genau
  so bestehen – erst der nächste Gruppen-Modus-Klick überschreibt wieder alle Mitgliedszimmer.

---

## [2.1.0] - 2026-09-13

### Hinzugefügt
- **Automatische Heizperioden-Erkennung:** `heating_period_entity` bleibt als optionale manuelle
  Übersteuerung erhalten, ist aber ab jetzt nicht mehr nötig. Ohne (verfügbare) Entity entscheidet
  IHC selbst anhand eines gleitenden Mehrtage-Mittels der Außentemperatur mit Hysterese
  (`heating_period_auto_low_temp`/`heating_period_auto_high_temp`/`heating_period_auto_days`,
  Standard: aktiv unter 12 °C Ø, inaktiv über 16 °C Ø, 3-Tage-Fenster) – plus sofortiger
  Reaktivierung über die bestehende Kälteprognose-Frühstart-Logik, falls für heute Nacht Kälte
  vorhergesagt wird, selbst wenn das Mehrtage-Mittel noch "warm genug" meldet. Damit deckt sich
  das automatisch mit dem ursprünglichen Bug-Report (warme Woche → Heizperiode automatisch aus →
  unerwartet kalter Tag → Heizung sollte trotzdem sofort verfügbar sein, ohne den Schalter von
  Hand umzulegen). Per `heating_period_auto_enabled` abschaltbar (dann wie bisher: ohne Entity
  immer aktiv). Sichtbar in den Einstellungen (aktueller Mittelwert + Status) und als Dashboard-
  Banner.
- **Pro-Zimmer-Ausnahme `room_ignore_heating_period`:** Ein Zimmer (z.B. ein Bad) kann von der
  Heizperiode komplett ausgenommen werden und heizt dann immer nach Zeitplan/Modus, unabhängig
  vom globalen Heizperioden-Status. Sommerautomatik bleibt davon unberührt. Konfigurierbar im
  Add/Edit-Zimmer-Dialog.
- **Benachrichtigung statt stillem Sperren (`heating_period_notify_enabled`, Standard: an):** Statt
  ein Zimmer bei inaktiver Heizperiode nur kommentarlos zu sperren, schickt IHC jetzt eine
  Persistent-Notification, wenn ein Zimmer eigentlich heizen würde – mit dem Hinweis, per Boost
  trotzdem kurz zu heizen oder das Zimmer per `room_ignore_heating_period` dauerhaft auszunehmen.
  Ein Sommerautomatik-Block ist ein bewusster Zustand und benachrichtigt nicht.
- **Sicherheitsschwelle (`room_temp_threshold`) überstimmt jetzt ebenfalls Sommerautomatik und
  inaktive Heizperiode** – ein Zimmer, das unter seine konfigurierte Mindesttemperatur fällt,
  wird nie durch die Heizperiode blockiert (gleiches Prinzip wie beim Boost-Fix unten).
- **Sommerautomatik-Hysterese (`summer_mode_hysteresis_enabled`, Standard: an):** nutzt jetzt
  wie die Heizperiode ein gleitendes Mehrtage-Mittel der Außentemperatur mit Hysterese-Band
  (`summer_mode_hysteresis_band`/`summer_mode_hysteresis_days`) statt eines Momentanwerts –
  verhindert Flip-Flop an Tagen nahe der Schwelle. Abschaltbar (dann wie bisher: Momentanwert).
- **Gefühlte Temperatur beeinflusst optional den Sollwert (`felt_temp_adjustment_enabled`,
  Standard: **aus**, wie explizit gewünscht):** fühlt sich ein Zimmer laut Luftfeuchte kälter an
  als der Sensor misst (trockene Luft), wird der Sollwert leicht angehoben, gedeckelt durch
  `felt_temp_adjustment_max` (Standard 1,5 °C). Wirkt sich nur auf Zimmer mit Feuchtesensor aus.
- **Schlaf-Temperaturprofil (`sleep_temp_profile`, pro Zimmer, Standard: leer = aus):** Liste von
  Uhrzeit/Temperatur-Punkten für eine Nacht-Temperaturkurve statt einem festen Schlaf-Abzug, z.B.
  19 °C beim Einschlafen → 16 °C um 2–4 Uhr → 18 °C ab 6 Uhr. Interpoliert linear zwischen den
  Punkten (wrapt über Mitternacht). Editierbar im Zimmer-Dialog.
- **Passive Solarheizung/-beschattung via Rollosteuerung (Roadmap 2.1):** Öffnet die Rolladen
  eines Zimmers automatisch bevor die Heizung anspringt, wenn die Sonne laut konfigurierter
  Fensterausrichtung (`window_orientation`) aufs Fenster scheint, die Sonnenhöhe über
  `solar_min_elevation` liegt und die Außentemperatur über `solar_heat_min_outdoor` – kostenlose
  Wärme statt TRV. Optional auch passive Beschattung (`solar_passive_cool`), wenn sich der Raum
  der Komforttemperatur nähert. Komplett opt-in über zwei neue Zimmer-Flags
  (`solar_passive_heat`/`solar_passive_cool`, beide standardmäßig aus) + `cover_entities` +
  `window_orientation`; ein Zimmer ohne diese Konfiguration wird nie angefasst. Rührt ein
  geöffnetes Fenster oder von Hand verstellte Rolladen nicht an.

### Gefixt
- **Systemmodus-Schalter im Dashboard wirkungslos bei einzeln ausgeschalteten Zimmern:**
  Zimmer, die individuell auf "Aus" gestellt waren, reagierten nicht auf globale
  Systemmodus-Wechsel (Abwesend/Urlaub/Gäste/Heizen) – Ventil blieb zu und Anforderung
  blieb bei 0 %, obwohl `_calculate_target_temp()` laut eigener Priorität (System-Modus
  steht über Zimmer-Modus) längst die neue Solltemperatur berechnet hatte. Ursache: die
  TRV-Anwendungsphase und die Anforderungsberechnung hatten je eine eigene
  Sonderbehandlung für `room_mode == "off"`, die diese Priorität nicht kannte und das
  Ventil unabhängig vom Systemmodus zugehalten hat. Ein global ausgelöster Modus
  überstimmt jetzt auch einzeln ausgeschaltete Zimmer (Fenster-offen und System-Aus
  bleiben unverändert die stärksten Zustände).
- **Systemmodus "🔥 Heizen" war eine reine Attrappe:** Der Button existierte im Dashboard
  und der Wert war ein gültiger Systemmodus, aber es gab keine einzige Codezeile, die
  ihn auswertet hat – er verhielt sich exakt wie "Automatisch", nur ohne jede Wirkung.
  Jetzt erzwingt "Heizen" für alle Zimmer die Komforttemperatur, unabhängig von
  Zeitplan/Zimmermodus – gedacht als Notfall-Override (z. B. kalter Tag, Heizperiode
  noch aus, aber warmes Wasser/warmes Zimmer sofort nötig).
- **Boost ignorierte den Heizperioden-Schalter:** Bei `CONF_HEATING_PERIOD_ENTITY` = aus wurden
  alle TRVs bedingungslos abgeschaltet – auch bei aktivem Boost. Dadurch ließ sich die Heizung
  in der Übergangszeit nicht mal manuell kurz anschalten. Boost wird jetzt VOR der
  Sommerautomatik-/Heizperioden-Prüfung ausgewertet und überschreibt sie befristet (Boost läuft
  nach Ablauf automatisch wieder auf den vorherigen Zimmermodus zurück, kein Dauer-An möglich).
  `heating_active`-Sensor berücksichtigt aktive Boosts in dieser Situation ebenfalls korrekt.

---

## [2.0.0] - 2026-09-10

Erster Release seit v1.9.2 – markiert den Umstieg von der alten Heizungsschalter-Architektur auf
**TRV-only**. Alles was seit v1.9.2 passiert ist, landet gebündelt in diesem einen Major-Release.

### Entfernt — TRV-only-Architektur

- **Heizungsschalter-/Switch-Modus** komplett entfernt: zentraler Klimabaustein mit Hysterese,
  Min-Ein-/Ausschaltzeiten, Vorlauftemperatur-PID-Regelung
- **Wärmeerzeuger-Modus** (nie fertiggestellt, war für v3.0 geplant: Heizkreise, Pufferspeicher,
  Mischventile, KNX-Raumregler, Wärmepumpen-COP-Optimierung) ersatzlos aus der Roadmap gestrichen
- `CONF_CONTROLLER_MODE` und die komplette switch/trv/hg-Fallunterscheidung im Code entfernt — es
  gibt seit dieser Version nur noch einen Steuerungsmodus: direkte TRV-Ansteuerung
- Dateien entfernt: `flow_temp_pid.py`, `heat_generator_stub.py`
- Switch-only-Einstellungen (Hysterese, Vorlauf-PID) aus Frontend (`05_tab_settings.js`) und
  `services.yaml` entfernt
- `binary_sensor`-Plattform ergänzt (Lüftungsempfehlung, CO₂-Warnung, Ventil-Fehler pro Zimmer)
- **Aktive Kühlung**: TRVs können nicht aktiv kühlen — die optionale Kühlfunktion widersprach der
  TRV-only-Architektur und wurde komplett gestrichen: `CONF_ENABLE_COOLING`, `CONF_COOLING_SWITCH`,
  `CONF_COOLING_TARGET_TEMP`, Systemmodus `cool`. Betroffen: `const.py`, `coordinator.py`
  (inkl. `_set_cooling_switch()`), `climate.py` (`HVACAction.COOLING`), `sensor.py`,
  `config_flow.py`, `select.py`, `services.yaml`, `strings.json`/Übersetzungen, sowie das Frontend
  (Einstellungen-Tab, Dashboard-Systemmodus-Pills, Diagnose-Tab).
  **Nicht betroffen**: die thermische-Masse-Lernfunktion (`avg_cooling_rate`) — eine völlig andere,
  weiterhin aktive Funktion, die die passive Abkühlrate eines Zimmers für Optimum-Stop-Berechnungen
  misst und nichts mit aktiver Kühlung zu tun hat

### Warum

TRVs regeln bereits selbst am Heizkörper; ein zusätzlicher zentraler Kessel-Schalter-Modus ergab
für reine TRV-Setups keinen Mehrwert und verdoppelte jede Konfigurationsänderung (siehe
`CLAUDE.md`, Kapitel 9 „Bug-Analyse"). Der Wärmeerzeuger-Modus wurde nie über den Entwurfsstand
hinaus implementiert.

### Hinzugefügt
- **Wärmebrücken-Erkennung**: vergleicht die gelernte Abkühlrate eines Zimmers mit dem
  Durchschnitt der übrigen Zimmer und zeigt einen Hinweis im Analyse-Tab, wenn es auffällig
  schneller auskühlt (`thermal_bridge`-Attribut, rein informativ, ändert das Heizverhalten nicht)
- **TRV-Offset-Kalibrierungsassistent**: sammelt im Leerlauf (Heizung aus, Fenster zu) die
  Differenz zwischen Raumsensor und TRV-Temperatur und schlägt im Analyse-Tab einen besser
  passenden `trv_temp_offset` vor, sobald genug Messungen vorliegen (`trv_suggested_offset`,
  rein informativ – übernimmt den Wert nicht automatisch)

### Geändert
- `hacs.json`: fehlende `binary_sensor`-Domain ergänzt, `homeassistant`-Mindestversion auf
  `2024.2.0` korrigiert (durch `ClimateEntityFeature.TURN_OFF`/`TURN_ON` in `climate.py` bedingt)
- Repository-URLs in `manifest.json`/`hacs.json` korrigiert (Tippfehler `intelligent-heatingcontroll`)
- **Interne Entwicklerqualität** (kein Verhaltensunterschied für Nutzer):
  - `coordinator.py`: `_async_update_data()` (vormals ~660 Zeilen) in 8 benannte Phasen-Methoden
    zerlegt (`_update_phase_startup_and_timers`, `_update_phase_outdoor_and_adjustments`,
    `_update_phase_window_cascade`, `_process_room`, `_update_phase_aggregate_and_runtime`,
    `_update_phase_apply_trv_setpoints`, `_update_phase_energy_and_ventilation`,
    `_build_update_result`) – reine Extraktion, Reihenfolge und Logik unverändert
  - `pytest`-Testsuite (37 Tests) für `heating_curve.py`, `schedule_manager.py`,
    `heating_controller.py` hinzugefügt, importierbar ohne Home-Assistant-Installation
  - GitHub Actions: hassfest- und HACS-Validierung, pytest-Matrix, JSON/YAML-Sanity-Checks
  - Französische und niederländische Übersetzung ergänzt (`translations/fr.json`, `nl.json`)

### Gefixt
- Persistierter `system_mode: "cool"` aus einer Installation vor 2.0.0 wird beim Laden jetzt
  automatisch auf `auto` zurückgesetzt, statt einen ungültigen Modus zu behalten
- `schedule_manager.get_next_period()` gab `None` zurück statt zum nächsten Wochen-Vorkommen
  zu springen, wenn ein Zimmer nur an einem einzigen Wochentag einen Zeitplan hat und dessen
  letzte Periode für heute bereits vorbei ist
- `translations/de.json` fehlten ~23 Schlüssel neuerer Einstellungen (Solar, Strompreis,
  ETA-Vorheizen, Kalkschutz, Ventil-Fehler-Timeout u. a.) – deutschsprachige Nutzer sahen dort
  rohe Schlüsselnamen statt übersetzter Labels im Options-Dialog
- Frontend-Panel-Cache-Busting-Parameter (`ihc-panel.js?v=...`) war auf `1.6.3` eingefroren
  obwohl der Code weit darüber steht – Browser konnten nach einem Update eine veraltete
  Panel-Version zwischenspeichern

---

## [1.9.0] - 2026-04-12

### Hinzugefügt

- **Fenster-Kaskade**: Lüftet ein Zimmer zu lange, senken konfigurierbare Nachbarräume automatisch
  ab (Ziel-Räume, Verzögerung, Absenkung pro Zimmer konfigurierbar); Dashboard-Alert-Chips mit
  Countdown und Quell-Raum-Anzeige
- **Optimum Start – Lernkurve nach Außentemperatur**: Aufheizzeiten werden getrennt nach
  Außentemperatur-Bucket gelernt (`warmup_curve`), sichtbar als Kurve im Verlauf-Tab
- **Thermische Masse**: gelernte Abkühlrate pro Zimmer (`avg_cooling_rate`) für präzisere
  Vorheiz-Zeitschätzung
- **Fenster-Restore-Modus**: Sollwert nach Fenster-schließen wahlweise aus Zeitplan oder vom Wert
  vor dem Öffnen wiederherstellen
- **Sommermodus – externer Schalter** (`CONF_SUMMER_MODE_ENTITY`) überschreibt die
  Temperatur-Automatik
- **Kälteprognose-Frühstart**: bei kalter Wetterprognose startet die Heizung X Stunden früher,
  Sommerautomatik wird deaktiviert
- **Mehrere Komfort-Verlängerungs-Einträge** (`comfort_extend_entries`): beliebig viele
  Entitäten+Zustände als Auslöser
- **CO₂-Vorheiz-Boost**: kurzes Vorheizen vor dem Lüften bei hohem CO₂-Wert gegen den Kälteschock
- **v1.8 – Feiertags-/Schulferienkalender**: HA-Kalender-Entität → Wochenend-Zeitplan oder
  Komfort-Modus an Feiertagen
- **v1.8 – CO₂-Prognose**: `co2_ventilation_eta_minutes` berechnet die voraussichtliche Zeit bis
  zur Lüftungsempfehlung
- **v1.8 – Energiepreis-Chart**: Tibber/Nordpool-Stundenpreise als Balkendiagramm im Diagnose-Tab
- **v1.8 – Peak Shaving**: gestaffelter Heizungsstart verhindert Lastspitzen bei synchronem
  Anforderungsanstieg

### Gefixt
- `forecast_coldnight_active` war nie im Frontend sichtbar → Kälteprognose-Banner blieb immer aus
- `pid_kp`/`ki`/`kd` wurden nach Panel-Reload immer auf Standardwerte zurückgesetzt
- TRV: kein falsches „manuell" mehr während des Vorheizfensters
- Laufzeit/kWh folgt jetzt exakt dem HVAC-Heating-Signal statt der berechneten Anforderung (TRV-Modus)
- HVAC-Idle-Bug: `hvac_action` zeigte „heating" obwohl der Raum bereits beim Sollwert war
- `avg_warmup_minutes` war im Frontend unsichtbar trotz vorhandener Backend-Daten
- Startup-Crash bei unavailable Zigbee/Z-Wave-Sensoren behoben (letzter bekannter Wert 30 min)
- Massiv reduziertes Schreibvolumen in HA-Recorder/`.storage` (Performance)
- Mehrere Panel-Einstellungen-Bugs (Sichtbarkeit, Felder, `services.yaml`)
- Stuck-Valve-`AttributeError` bei Ventilen ohne `valve_position`-Attribut
- Komfort-Verlängerung: Grund wird jetzt im Dashboard angezeigt
- `min_temp`/`max_temp` fehlten in Add/Edit-Room-Modals und climate-Attributen

---

## [1.6.3] - 2026-04-03

### Hinzugefügt

- **Bestätigungs-basierte TRV-Override-Erkennung**: `_trv_cmd_pending[entity_id]` verfolgt
  gesendete Sollwerte; ein Override wird erst erkannt, wenn der TRV den Wert zurückmeldet (oder
  nach 600 s Timeout) — kein falsches „manuell" mehr nach einem Zeitplanwechsel bei langsamen
  Zigbee2MQTT-, Z-Wave- oder Homematic-TRVs
- **ETA-Vorheizen vollständig**: nicht nur Zeitplanfenster-Verlängerung, sondern auch
  HA-Schedule-Off-Mode-Fallback und IHC-Schedule-kein-nächster-Zeitraum-Fallback heizen bei naher
  Ankunft (`CONF_ETA_PREHEAT_THRESHOLD_MINUTES`, Standard 90 min) auf Komfort vor; Diagnose-Tab
  zeigt Live-ETA-Status mit Ankunfts-Tabelle
- **Solltemperatur-Verlauf im Chart**: `target_history` parallel zu `temp_history`, gleicher
  Ringpuffer-Takt, persistiert über HA-Neustarts hinweg; oranger Stufenlinienzug im Verlauf-Tab
- **Presence Away Pending Status**: neue Attribute `presence_away_pending` und
  `presence_away_pending_minutes_remaining` in `sensor.ihc_gesamtanforderung`
- `services.yaml` um alle bisher fehlenden Felder ergänzt (`trv_*`, `window_*`,
  `room_temp_threshold`, `comfort_temp_entity`, `eco_temp_entity`, `boost_temp`,
  `aggressive_mode_*`, `presence_*`, `eta_preheat_*`, `heating_period_entity`,
  `startup_grace_seconds`)

---

## [1.3.0] - 2026-03-23

### Hinzugefügt

#### Pro-Zimmer HA-Geräte
- Jedes konfigurierte Zimmer erscheint jetzt als **eigenes Gerät** in Einstellungen → Geräte & Dienste
- Alle Zimmer-Entitäten (Climate, Sensoren, Binary Sensors) sind dem Zimmer-Gerät zugeordnet
- Zimmer-Geräte sind via `via_device` mit dem zentralen Hub-Gerät verknüpft
- Übersichtlichere Geräteverwaltung, besonders ab 3+ Zimmern

#### TRV-Batteriestatus
- IHC liest jetzt den Akkustand aller konfigurierten TRV-Entitäten aus (`battery`, `battery_level` Attribut)
- Dashboard-Kachel zeigt Batterie-Chip: 🔋 grün (≥ 40 %), orange (20–39 %), 🪫 rot (< 20 %)
- Rote Alert-Leiste wenn ein TRV unter 20 % fällt: *„🔋 TRV-Batterie schwach – bitte tauschen"*
- Batterie-Badge auch im Zimmer-Detail-Header sichtbar
- Neue Attribute in `climate.*`: `trv_min_battery`, `trv_low_battery`

#### Temperaturverlauf-Chart im Zimmer-Detail
- Neuer Sub-Tab **📈 Verlauf** im Zimmer-Detail (neben Zeitplan / Wochenansicht)
- SVG-Chart mit den stündlichen Temperatur-Snapshots der letzten 7 Tage
- X-Achse: Wochentag + Uhrzeit, Y-Achse: °C mit Labels
- Gestrichelte orange Linie zeigt aktuelle Zieltemperatur
- Statistik-Zeile: Min / Max / Ø / Messpunkte

#### Manueller Override – Reset-Zeitpunkt sichtbar
- Dashboard-Footer zeigt `↩ Reset HH:MM Uhr` statt `📅 HH:MM` wenn ein Zimmer im Modus **Manuell** ist (nach TRV-Eingriff)
- Zimmer-Detail-Header: lila Badge `↩ Reset HH:MM Uhr` wenn `manual` + nächster Zeitplan-Eintrag vorhanden

#### Luftfeuchtigkeit als eigene Sensor-Entität
- Neue Entität `sensor.ihc_<zimmer>_luftfeuchtigkeit` (device_class: `humidity`, Einheit: `%`)
- Wird automatisch erstellt wenn ein `humidity_sensor` im Zimmer konfiguriert ist
- Attribute: `dew_point` (Taupunkt), `mold_risk`, `threshold`
- Nutzbar für Automationen, Verlaufsdiagramme und Lovelace direkt

### Gefixt

#### Lüftungsempfehlungssensor – AttributeError bei fehlendem Sensor
- **Bug:** `binary_sensor.ihc_*_lueftungsempfehlung` warf einen `AttributeError` wenn kein CO₂- oder Feuchtigkeitssensor Daten lieferte. Ursache: `room.get("ventilation", {})` gibt `None` zurück wenn der Key explizit auf `None` steht — der Default `{}` greift nur bei fehlendem Key.
- **Fix:** `or {}` statt Default-Argument in allen Sensor-Properties.

#### Lüftungsempfehlung – falsche Dauerwarnung
- **Bug:** Die Lüftungsempfehlung wertete `Innentemperatur − Außentemperatur` aus.
  In der Heizperiode ist diese Differenz immer 10–20 °C → dauerhaft „Lüften empfohlen" ohne jeden Sensor.
- **Fix:** Temperaturunterschied-Logik komplett entfernt. Die Empfehlung basiert jetzt ausschließlich auf CO₂ (ppm) und/oder Luftfeuchtigkeit (%).

#### Lüftungsempfehlung – Ghost-Entitäten für sensorlose Zimmer
- **Bug:** `binary_sensor.ihc_*_lueftungsempfehlung` wurde für alle Zimmer erstellt, auch ohne Feuchte- oder CO₂-Sensor.
- **Fix:** Entität wird nur noch erstellt wenn `humidity_sensor` ODER `co2_sensor` konfiguriert ist.

#### icon.png – falsche Größe im Repository-Root
- **Bug:** `icon.png` im Repository-Root war 359×354 px — HACS zeigt das Bild in der Store-Übersicht nicht an wenn es nicht exakt 256×256 px ist.
- **Fix:** Root- und `images/`-Kopie auf 256×256 px skaliert (identisch mit der bereits korrekten Version in `custom_components/`).

#### Browser-Cache – altes Frontend nach Update
- **Bug:** HA-Panel lädt `ihc-panel.js` ohne Versions-Parameter → Browser cacht die alte Datei auch nach einem IHC-Update.
- **Fix:** JS-URL enthält jetzt `?v=1.3.0`; bei zukünftigen Releases muss der Parameter entsprechend erhöht werden.

---

## [1.2.0] - 2026-03-22

### Hinzugefügt

#### Außentemperaturgeführte Preset-Temperaturen (Breaking Change)
- **Alle Zimmer-Temperaturen werden jetzt von der Heizkurve geführt** statt als feste Werte konfiguriert
- `comfort_temp` = Heizkurven-Zielwert (dynamisch, Außentemperatur-abhängig)
- `eco_temp` = Komfort − konfigurierbarer `eco_offset` (Standard: 3 °C)
- `sleep_temp` = Komfort − konfigurierbarer `sleep_offset` (Standard: 4 °C)
- `away_temp` = Komfort − konfigurierbarer `away_offset` (Standard: 6 °C)
- Pro Modus ein konfigurierbares **Maximum** (`eco_max_temp`, `sleep_max_temp`, `away_max_temp`) damit die Werte in milden Perioden nicht zu hoch werden
- Effektive Ist-Werte werden als `comfort_temp_eff`, `eco_temp_eff`, `sleep_temp_eff`, `away_temp_eff` in den Climate-Attributen exposes und im Bearbeiten-Dialog angezeigt
- `comfort_temp` bleibt als Fallback-Wert wenn kein Außensensor konfiguriert ist

#### HA Schedule-Integration (Zeitplan-Entitäten aus HA)
- Pro Zimmer können beliebig viele bestehende **`schedule.*`-Entitäten** als Heizplan eingebunden werden
- Jede Bindung konfiguriert: Entität, Temperaturmodus (Komfort/Eco/Schlaf/Abwesend) und optionale Bedingung
- **Bedingungsentität**: eine `input_boolean.*`, `binary_sensor.*`, `person.*` oder andere Entität schaltet zwischen Zeitplänen um (z. B. Kinderzimmer: Zeitplan A wenn Kinder zuhause, Zeitplan B wenn nicht)
- `ha_schedule_off_mode`: Wählbar ob bei keinem aktiven Zeitplan Eco- oder Schlaf-Temperatur verwendet wird
- Priorität: HA-Zeitpläne greifen vor internen Zeitplänen im Auto-Modus

#### Anwesenheit → Abwesend (statt Eco)
- Wenn die Anwesenheitserkennung niemanden zuhause erkennt, wird jetzt die **Abwesend-Temperatur** verwendet (outdoor-geführt) statt der Eco-Temperatur
- Quelle im Frontend: `🚶 Abwesend` statt `🚶 Eco (leer)`

#### Wettervorhersage in der Heizregelung
- Neuer Parameter `weather_cold_boost`: Temperatur-Boost (°C) der bei einer Kältewarnung automatisch auf alle Zimmer angewendet wird
- `weather_cold_threshold`: Prognostizierte Temperatur unter der eine Kältewarnung ausgelöst wird
- Beide Parameter konfigurierbar im Panel → Einstellungen → Hardware & Sensoren

#### Wetteranzeige verbessert
- Wetterbedingungen werden jetzt auf **Deutsch** angezeigt mit großem Emoji
- Alle 15 Standard-HA-Wetterzustände übersetzt (sonnig, bewölkt, Regen, Schnee, Gewitter etc.)
- Temperaturbereich (min/max) aus Tagesvorhersage

#### Gäste-Modus
- Neuer Systemmodus `guest` für temporären Komfortbetrieb aller Zimmer
- Konfigurierbare Dauer in Stunden (`guest_duration_hours`)

#### Schimmelschutz pro Zimmer
- Pro Zimmer optionaler `humidity_sensor` (Luftfeuchtigkeit)
- `mold_protection_enabled`: Automatische Temperaturerhöhung bei Schimmelrisiko
- Mold-Status als Attribut `mold` in der Climate-Entität (Risikostatus + Taupunkt)

#### Übersicht-Tab neu gestaltet
- **Hero-Bereich** oben: Heizstatus | Gesamtanforderung | Systemmodus — mit Dropdown direkt bedienbar
- **Override-Banner** pro Raumkarte wenn Systemmodus den Zimmermodus übersteuert
- **Temperatur-Differenz-Indikator** (↑/↓/≈) zeigt ob Raum noch aufheizt oder Ziel bereits erreicht
- Zimmer sortiert nach Priorität: Heizt > Fenster offen > Anforderung > Zufrieden > Aus
- Wetterbereich in der Statusleiste nutzt deutschen Namen + Emoji

#### Zeitpläne + Kalender als Zimmer-Sub-Tabs
- Zeitpläne und Kalenderansicht sind nicht mehr globale Tabs, sondern **Sub-Tabs direkt im Zimmer-Detail**
- Bessere UX: Zeitplan-Bearbeitung immer im Kontext des ausgewählten Zimmers

#### Einstellungen erweitert
- `sun_entity` jetzt im Panel konfigurierbar (war bisher nur über Config-Flow zugänglich)
- `weather_cold_threshold` und `weather_cold_boost` im Panel konfigurierbar
- TRV-spezifische Einstellungen jetzt im Panel sichtbar (Hardware & Steuerung)
- Switch-only Einstellungen (adaptive Heizkurve, Hysterese, PID) werden im TRV-Modus ausgeblendet

#### TRV-Modus: Komplett überarbeitet
- **Ventilposition als primäres Anforderungssignal**: TRV-Modus nutzt 60% Ventilposition + 40% Temperaturdelta
- Switch-Modus optional: 30% Ventilposition + 70% Temperaturdelta mit Klemmung
- Kompatibel mit allen gängigen TRV-Typen (Zigbee2MQTT: `valve_position`, Z-Wave: `position`, Eurotronic: `pi_heating_demand`)
- **Setpoint-Quantisierung auf 0,5 °C-Schritte**: reduziert unnötige Funk-Übertragungen, schont TRV-Akkus
- **Phantom-Anforderung verhindert**: Wenn TRV-Temp bereits über Sollwert → demand = 0
- **Laufzeitmessung via Ventilposition**: Ventilposition > 8% gilt als „Zimmer heizt aktiv" — direktes Signal
- Temperatur-Blending: Raumsensor primär, TRV-Temp als Fallback oder gewichtet konfigurierbar (`trv_temp_weight`)

#### Event-getriebene Fenstererkennung
- Fenstersensoren lösen jetzt **sofort** via `async_track_state_change_event` aus — vorher gab es einen fixen 60-Sekunden-Polling-Delay
- Konfigurierte Reaktions- und Schließverzögerungen bleiben erhalten
- Beim Wechsel von `off` → `auto`: alle Fensterzustände sofort eingelesen (`_prefill_window_states`)

#### Startup-Gnadenfrist für Zigbee / Z-Wave
- Neue Einstellung `startup_grace_seconds` (Standard: 60 s): während dieser Zeit werden `unavailable`-Zustände von Temperatursensoren nicht als Fehler gewertet
- Verhindert falsche Anforderungen direkt nach einem HA-Neustart

#### Config-Flow vollständig synchronisiert
- Add-Room und Edit-Room Modal haben jetzt denselben Funktionsumfang
- CO₂-Sensor + Schwellwert im Add-Modal ergänzt
- Raum-Anwesenheitsliste (`room_presence_entities`) im Add-Modal ergänzt
- Boost-Temperatur (`boost_temp`) + Standard-Dauer im Add-Modal ergänzt
- TRV-Felder: `trv_temp_weight`, `trv_temp_offset`, `trv_min_send_interval` in config_flow + Add-Modal

#### Neue Services
Vier weitere Services sind jetzt vollständig registriert und in `services.yaml` dokumentiert:
- `export_config` – Konfiguration als JSON-Event + Browser-Download ausgeben
- `activate_guest_mode` – Gäste-Modus mit optionaler Dauer aktivieren
- `deactivate_guest_mode` – Gäste-Modus sofort beenden
- `reset_stats` – Laufzeit- und Energiestatistiken zurücksetzen

#### Backup & Restore
- **Export** direkt als `.json`-Datei im Browser herunterladen (kein Umweg über HA-Benachrichtigung)
- **Import** via Datei-Upload: globale Einstellungen + alle Zimmer werden automatisch via Services eingespielt
- Backup & Restore Layout repariert

#### Gelernte Werte zurücksetzen
- **Einstellungen → Intelligente Regelung**: Reset-Button setzt Kurvenkorrektur + Aufheizzeiten-Historie zurück
- `reset_stats`-Service nimmt optionalen Parameter `reset_curve: true`
- **Backup & Restore**: Zwei separate Reset-Buttons (Gelernte Werte / Tages-Statistiken getrennt)

#### HACS-Kompatibilität
- `icon.png` auf exakt **256×256 px** skaliert (HACS-Pflicht, war 359×354 px)
- `strings.json` erstellt (HA lädt ConfigFlow-Übersetzungen daraus, Pflichtdatei)

### Geändert

- **Temperatur-Presets** (eco/sleep/away) sind nicht mehr als feste °C-Werte konfigurierbar, sondern als Abzug (`_offset`) + Maximum (`_max_temp`) relativ zur Heizkurve
- `room_presence_eco`-Quelle umbenannt zu `room_presence_away` (reflektiert das tatsächliche Verhalten)
- `ROOM_MODE_AWAY` bei explizitem Zimmer-Abwesend-Modus nutzt jetzt ebenfalls den outdoor-geregelten `away_base`-Wert
- `datetime.utcnow()` → `datetime.now(timezone.utc)` (Python 3.12 deprecated + Timezone-Konsistenz)
- `SERVICE_UPDATE_GLOBAL_SETTINGS`: War als Magic-String codiert → jetzt Konstante in `const.py`
- Veraltete Konstante `CONF_PRESENCE_ENTITY` (Singular) entfernt; `CONF_PRESENCE_ENTITIES` (Plural) ist die korrekte Variante

### Behoben

#### Frontend
- **Override-Banner ReferenceError**: `systemOverrides` und `overrideLabel` wurden nach dem `.map()`-Callback definiert, in dem sie schon verwendet wurden → Banner hat nie angezeigt
- **Systemmodus-Buttons im Dashboard**: `querySelector` → `querySelectorAll + data-sysmode` (Elemente existierten nach UI-Refactor nicht mehr)
- **Stale srcMap-Eintrag**: `room_presence_away` hatte keine Zuordnung im srcMap → roher String statt Label angezeigt
- **Dashboard-Crash**: `systemOverrides`/`overrideLabel` Hoisting-Bug behoben
- **TRV-Reaktionszeiten**: Frontend sendete `parseFloat()` wo Backend `int()` erwartet — behoben auf `parseInt()`
- **Schimmelschutz-Select**: CSS-Klasse von `form-input` auf `form-select` korrigiert

#### Heizlogik
- **Phantom-Anforderung**: TRV-Temp > Sollwert → demand wird korrekt auf 0 gesetzt
- **Frostschutz im Aus-Modus**: Dashboard zeigte 7 °C statt „Aus"; Notfall-Frostschutz nur bei echten Minusgraden
- **Modus „Aus"**: Climate-Entitäten zeigen jetzt `HVACMode.OFF` statt Komforttemperatur
- **Demand-Gate**: `override_demand()` synct HeatingController korrekt
- **CONF_BOOST_TEMP**: Typfehler (String statt float) + KeyError-Fix
- **CONF_HA_SCHEDULES**: Fehlte beim Zimmer-Erstellen → KeyError behoben
- **Window-Listener-Unsub-Bug**: Listener wurde beim Reload nicht korrekt abgemeldet → Memory Leak behoben

#### Konfiguration & Services
- **HA-Startup-Crash**: `CONF_WINDOW_OPEN_TEMP` wurde in `coordinator.py` importiert, aber in `const.py` gelöscht
- **4 Services fehlten in `services.yaml`**: `export_config`, `activate_guest_mode`, `deactivate_guest_mode`, `reset_stats`
- **HA-Zeitplan Config-Entry-Lookup**: `unique_id = entry_id` Fallback verbessert
- **CONF_ROOM_PRESENCE_ENTITIES**: Fehlte im config_flow Add-Room Schema
- **CONF_BOOST_TEMP**: Fehlte im config_flow Add-Room Schema + Add-Room Modal

#### HACS & HA-Kompatibilität
- **HA 2024.2+**: `ClimateEntityFeature.TURN_OFF` / `TURN_ON` ergänzt (HA 2024.2 Pflicht)
- **Dashboard Systemmodus-Pill**: Optimistisches UI-Update — Pill-Farbe wechselt sofort beim Klick

---

## [1.0.1] - 2026-03-10

### Behoben

#### Frontend Panel
- **Entity-Autocomplete**: Texteingaben für Temperatursensor, Thermostate/TRVs und Fenstersensoren im „Zimmer hinzufügen"- und „Zimmer bearbeiten"-Modal zeigen jetzt Vorschläge aus dem HA-Entitäten-Katalog während der Eingabe (`<datalist>`-basiert)
- **Zimmer bearbeiten – vorausgefüllt**: Das Bearbeiten-Modal lädt jetzt alle bestehenden Konfigurationsdaten korrekt vor
- **Zimmer bearbeiten – speichert alle Felder**: Die Bestätigung im Edit-Modal speichert nun alle Felder via `update_room` Service
- **Heizkurve laden**: Zeigt jetzt die tatsächlich konfigurierte Kurve statt immer die Standardkurve
- **Heizkurve speichern**: Ruft jetzt korrekt `update_global_settings` mit den Kurvenpoints auf
- **Zeitpläne laden**: Lädt jetzt die tatsächlich gespeicherten Zeitpläne statt Beispieldaten
- **Neue Entitätszeilen**: Beim Klick auf `+` erhalten neue Zeilen ebenfalls die korrekte Datalist

#### Backend
- **`update_global_settings` Service**: `heating_curve` fehlte in der Liste erlaubter Keys
- **Climate-Entity Attribute**: `extra_state_attributes` exposen jetzt alle Raumkonfigurationsdaten
- **Kurven-Sensor Attribute**: `IHCCurveTargetSensor` exposes `curve_points` als Attribut

---

## [1.0.0] - 2026-03-09

### Erstveröffentlichung

#### Hinzugefügt

##### Kernfunktionen
- **Heizkurve** – Außentemperaturgeführte Basistemperatur mit konfigurierbaren Stützpunkten (lineare Interpolation)
- **Klimabaustein** – Loxone-artiger zentraler Regler, aggregiert alle Zimmeranforderungen gewichtet
- **Zeitpläne** – Wöchentliche Zeitpläne mit Tagesgruppen, eigener Temperatur und Offset je Zeitraum
- **Multi-TRV**: Mehrere Thermostate + Fenstersensoren pro Zimmer
- **Boost-Funktion**: Zeitlich begrenzter Komfortmodus per Button oder Service
- **Anwesenheitserkennung**: Automatischer Abwesend-Modus wenn niemand zuhause
- **Nachtabsenkung**: Sonnenstandsbasiert mit konfigurierbarem Offset
- **Vorheizen (Pre-Heat)**: Heizstart X Minuten vor Zeitplan-Beginn
- **Sommerautomatik**: Heizung gesperrt wenn Außentemperatur über Schwellenwert
- **Solar-Überschuss-Heizung**: Temperatur-Boost bei Solarüberschuss
- **Dynamischer Strompreis**: Eco-Modus bei hohem Energiepreis
- **Vorlauftemperatur-Steuerung**: Weiterleitung an `number.*` Entity
- **Frostschutz**: Greift auch bei OFF/Urlaub-Modus
- **Config Flow** (3-Schritt Einrichtung) + Options Flow
- **5 HA-Platforms**: `climate`, `sensor`, `switch`, `number`, `select`
- **Custom Panel** mit 5 Tabs in der HA-Seitenleiste
- **HACS-kompatibel**

---

## Geplante Versionen (Roadmap)

Siehe [ROADMAP.md](ROADMAP.md) für Details zu allen geplanten Funktionen.
