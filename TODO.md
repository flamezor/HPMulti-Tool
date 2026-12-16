# HPMulti-Tool – To-Do / Roadmap

Stand: 16.12.2026 (Basis: v0.1.5)

## v0.x – umgesetzt in v0.1.5

Alle Punkte dieses Abschnitts sind mit v0.1.5 erledigt oder bewusst entschieden
(„entschieden: …“). Details: [CHANGELOG.de.md](CHANGELOG.de.md).

### 1. Arbeitsbereiche (Auswahl per Dropdown) – statt Einfach/Experte-Schieberegler
Ein Arbeitsbereich legt fest, **was die Oberfläche zeigt**; ein Prüfprofil legt fest,
**was und wie gemessen wird**. Beides bleibt getrennt.
- [x] Dropdown in der Kopfzeile statt Schieberegler:
      *Wareneingang* / *QS* / *Entwicklung* / *Experte*
- [x] Je Arbeitsbereich einstellbar:
  - [x] sichtbare Teile der Oberfläche (Karten, Messreihe, Messen bis stabil,
        Geräteeinstellungen, Live-Seite, Reiter)
  - [x] aktive Protokollfelder und Pflichtfelder (z. B. Wareneingang: Lieferant, Lieferschein-Nr., Charge)
  - [x] ~~erlaubte Prüfprofile und Standard-Prüfprofil~~ – entschieden: kein Standardprofil;
        stattdessen „Prüfprofil muss geladen sein“, damit vor jeder Prüfung bewusst das passende
        Profil (z. B. je Artikelnummer) gewählt wird. Keine Liste erlaubter Profile.
  - [x] Vorgaben für Felder (z. B. Zweck = Wareneingangskontrolle); der Ablageordner bleibt je
        Rechner eingestellt
- [x] *Experte* zeigt alles; nur dort lassen sich Arbeitsbereiche anlegen und ändern
  - [x] ~~optional per Passwort geschützt~~ – entschieden: kein Passwort in v0.1.5, kann später
        ergänzt werden
- [x] Arbeitsbereiche wie Prüfprofile exportier- und importierbar (als Paket, siehe Punkt 4)
- [x] Zuletzt gewählten Arbeitsbereich merken; Name des Arbeitsbereichs ins Protokoll schreiben

### 2. Messungen pausieren und später fortführen
- [x] Pause/Fortsetzen während einer laufenden Messreihe (Loop): der laufende Schritt wird zu
      Ende gemessen, dann werden die Geräte freigegeben – entschieden: nicht für fortlaufende
      Messung und Live-Modus
- [x] Entschieden: normale Speicherfunktion im Tool (Variante A); Fortsetzen über CSV-Import entfällt
- [x] Strg+S (pausieren) / Strg+O (fortsetzen): Sitzungsdatei neben der CSV
      (Profil, Protokollfelder, bereits gemessene Objekte/Werte, Position im Loop); wird nach
      jedem Schritt geschrieben, daher auch nach einem Absturz fortsetzbar
- [x] ~~Fortgesetzte Messung im Protokoll kennzeichnen~~ – entschieden: kein Hinweis im
      Protokoll (die Unterbrechung sieht man am Zeitstempel); Unterbrechungen stehen mit
      Zeitstempel in der Sitzungsdatei und im Log

### 3. Karte „Protokoll“ überarbeiten
- [x] Dropdowns mit editierbaren Auswahllisten: Prüfling/Artikel, Name/Abteilung,
      Prüfplan/Prüfanweisung, Lieferant
- [x] Feld „Ziel“ neu definiert: **Zweck der Messung** (Wareneingangskontrolle / QS-Prüfung /
      Entwicklung / Kalibrierung / Sonstiges); „Ziel / Fragestellung“ bleibt als Freitext
- [x] Für Produktiveinsatz in Wareneingangskontrolle/QS ergänzt:
      Bestell-/Lieferschein-Nr., Charge/Los, Lieferant, Prüfplan/Prüfanweisung
- [x] Aktive Felder und Pflichtfelder je Arbeitsbereich festlegbar (siehe Punkt 1)

### 4. Simulation/Demo-Modus mit Übernahme in die Produktivumgebung
- [x] Simulator direkt in der Oberfläche umschaltbar (Schalter *Demo* in der Kopfzeile,
      Arbeitsbereich *Experte*); `--simulate` startet im Demo-Modus
- [x] Messgröße und Einheit im Demo-Modus frei wählbar (alle Funktionen des 34401A), damit ein
      Prüfprofil vollständig erstellt werden kann:
  - [x] simulierter Messwert je Gerät einstellbar: Nennwert in der gewählten Einheit,
        Rauschen, Drift, Einschwingen sowie Overload und offener Eingang (*Demo-Signale …*)
  - [x] damit Bereich, Digits/NPLC, „Messen bis stabil“ und Grenzwerte realistisch testen
  - [x] Funktion, Bereich, Einheit und Umrechnung im Prüfprofil speichern und mit dem
        Profil auf den Produktionsrechner übernehmen
- [x] Im Demo-Modus deutlich sichtbar markieren (Banner, Stempel, Kennzeichnung in CSV/Protokoll,
      Dateien `DEMO_*` in einem temporären Ordner)
- [x] Einstellungen, Messablauf, Protokollvorlagen und Prüfprofile offline einrichten und testen
- [x] Export/Import als Paket (`.zip`: Prüfprofile, Arbeitsbereiche, Auswahllisten,
      Objektlisten-Vorlagen, CSV-Format) zum Übernehmen auf den Produktiv-PC; Wareneingang und
      QS übernehmen nur die Profile; Sicherung vor jedem Import
- [x] ~~Beim Import: Gerätekennungen (z. B. T034/T049) den echten Geräten zuordnen~~ –
      entschieden: keine Zuordnung; ein Profil verteilt seine Einstellungen wie gewohnt, zuerst
      nach gleicher Kennung, sonst der Reihe nach

## v2.0 – Ideen

### Auditierbarkeit (Voraussetzung für den Einsatz in Wareneingangskontrolle/QS)
Ziel: Ein Auditor kann jedes Ergebnis lückenlos nachvollziehen – wer hat wann mit welchem Gerät,
welcher Software und welchen Einstellungen gemessen, und wurde danach etwas verändert?

Zuerst klären:
- [ ] Welche Anforderungen gelten (QS-Handbuch, ISO 9001 Abschnitt 7.1.5 „Ressourcen zur
      Überwachung und Messung“ und 7.5 „Dokumentierte Information“, ggf. ISO/IEC 17025
      Abschnitte 7.5 und 7.11, Kundenvorgaben)? Daraus ergibt sich, wie weit die Punkte unten gehen müssen.

Schon vorhanden (Stand v0.1.5): Programmversion und Firmware im Protokoll, Gerätekennung aus
dem Gerät (unabhängig vom COM-Port), Zeitstempel je Messwert, CSV wird schon während der
Messung gespeichert, Einstellungen im Protokoll, Sicherung vor Änderung der Kennung; neu in
v0.1.5: eindeutige Mess-ID, Arbeitsbereich und Zweck im Protokoll, Prüfprofile mit Kennung und
Revision, Demo-Kennzeichnung, Changelog.

Rückführbarkeit der Messmittel
- [ ] Kalibrierzähler (`CAL:COUN?`) bei jeder Messung in CSV und Protokoll schreiben – zeigt,
      ob das Gerät seit der letzten Kalibrierung neu justiert wurde
- [ ] Kalibrierschutz (`CAL:SEC:STAT?`) protokollieren, Warnung bei ungesichertem Gerät
- [ ] Gerätestammdaten je Kennung (Inventar-Nr., Seriennummer, Kalibrierschein-Nr., fällig am);
      Messung sperren oder warnen, wenn die Kalibrierung abgelaufen ist
- [ ] Ändern der Gerätekennung nur im Arbeitsbereich *Experte*, jede Änderung protokollieren
      – teilweise (v0.1.5): nur noch im Bereich *Experte*; vor jeder Änderung wird die alte
      Kennung als JSON gesichert, ein Ereignisprotokoll fehlt noch

Unveränderbarkeit der Rohdaten
- [ ] Rohdaten nie überschreiben: eindeutige Mess-ID (z. B. UUID) und Dateien schreibgeschützt ablegen
      – teilweise (v0.1.5): Mess-ID (UUID) in beiden Protokollen und der Sitzungsdatei;
      schreibgeschützte Ablage fehlt noch
- [ ] Prüfsumme (SHA-256) für CSV und Protokoll, im Protokoll vermerkt, damit spätere Änderungen erkennbar sind
- [ ] Rohwerte getrennt von abgeleiteten Werten (Umrechnung, x̄ ± u) speichern
- [ ] Messung als PDF-Protokoll (unveränderbares Archivformat, optional PDF/A)

Audit-Trail (Ereignisprotokoll)
- [ ] Ereignisse mit Zeitstempel in einer Logdatei je Messung: Start, Stopp, Abbruch, Pause/Fortsetzen,
      Wiederholen/Überspringen im Loop, Gerätefehler, Overload, Verbindungsabbruch
      – teilweise (v0.1.5): Pause/Fortsetzen und Unterbrechungen mit Zeitstempel in der
      Sitzungsdatei einer Messreihe
- [ ] Nachträgliche Änderungen an Protokolltexten nur als neue Version mit Grund und Bearbeiter
- [x] Demo-/Simulationsmessungen untrennbar kennzeichnen, damit sie nie als echte Messung durchgehen
      (v0.1.5: Banner, Stempel, Dateinamen `DEMO_*`, CSV-Spalte, Markierung im Protokoll)

Prüfprofile und Software
- [ ] Prüfprofile versionieren (Versionsnummer, Änderungsdatum, Bearbeiter, Freigabe);
      Profilname und -version in jedes Protokoll schreiben
      – teilweise (v0.1.5): Profil-Kennung, Revision und Speicherdatum im Profil, Profilname im
      Protokoll; Bearbeiter, Freigabe und Revision im Protokoll fehlen noch
- [ ] In der Produktion nur freigegebene Profile verwendbar (passt zu den Arbeitsbereichen, Punkt 1)
      – teilweise (v0.1.5): je Arbeitsbereich „Prüfprofil muss geladen sein“; Überschreiben und
      Löschen nur im Bereich *Experte*; eine Freigabe gibt es noch nicht
- [ ] Software-Validierung: Release-Notes/Changelog je Version, automatische Tests (gibt es),
      dokumentierter Abnahmetest mit Referenzwiderstand bzw. -spannung je Release
  - [x] Release-Notes und Changelog je Version (v0.1.5: [CHANGELOG.de.md](CHANGELOG.de.md),
        rückwirkend ab v0.1.2)
  - [x] automatische Tests
  - [ ] dokumentierter Abnahmetest je Release – begonnen (v0.1.5):
        [docs/abnahmetest-v0.1.5.md](docs/abnahmetest-v0.1.5.md)
- [ ] Prüfsumme der ausgelieferten `.exe` im Release veröffentlichen

Personen und Zeit
- [ ] Windows-Benutzername automatisch mitschreiben (zusätzlich zum Freitext Name/Abteilung)
- [ ] Optional Freigabe nach dem Vier-Augen-Prinzip (Prüfer und Freigeber im Protokoll)
- [ ] Zeitzone/UTC-Offset im Zeitstempel; PC-Zeit per NTP synchronisiert (IT klären)

Ablage und Aufbewahrung
- [ ] Ablageordner auf einem gesicherten Netzlaufwerk (Backup, Zugriffsrechte) statt lokal
- [ ] Aufbewahrungsfrist festlegen (QS-Vorgabe)

### i.O./n.i.O.-Kriterium
- [ ] Grenzwerte (unterer/oberer Grenzwert, Nennwert ± Toleranz) je Prüfprofil bzw. je Objekt
- [ ] Bewertung unter Berücksichtigung der Messunsicherheit (x̄ ± u), z. B. Entscheidungsregel
      nach ILAC-G8 / DIN EN ISO 14253-1 (Sicherheitsbereich/Guard Band)
- [ ] Ergebnis deutlich anzeigen (grün/rot) und in CSV/Protokoll schreiben
- [ ] Abgrenzen zum vorhandenen Grenzwerttest im Gerät (Math › Limit)

### Schnittstelle/API zu Kalibriersoftware bzw. ERP
- [ ] Anforderungen klären: welches Zielsystem, welche Daten, Push oder Pull
- [ ] Mögliche Wege: Export in definiertem Format (CSV/JSON/XML) in einen Austauschordner,
      REST-API, Datenbank-Anbindung
- [ ] Zuordnung Messung ↔ Auftrag/Prüfling/Charge (passt zu Punkt 3)
- [ ] Rückverfolgbarkeit: Gerät, Kalibrierstatus, Bediener, Zeitstempel
