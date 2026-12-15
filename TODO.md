# HPMulti-Tool – To-Do / Roadmap

Stand: 15.12.2026 (Basis: v0.1.4)

## v0.x – nächste Features

### 1. Arbeitsbereiche (Auswahl per Dropdown) – statt Einfach/Experte-Schieberegler
Ein Arbeitsbereich legt fest, **was die Oberfläche zeigt**; ein Prüfprofil legt fest,
**was und wie gemessen wird**. Beides bleibt getrennt.
- [ ] Dropdown in der Kopfzeile statt Schieberegler, z. B.
      *Wareneingangskontrolle* / *QS* / *Entwicklung* / *Experte*
- [ ] Je Arbeitsbereich einstellbar:
  - [ ] sichtbare Teile der Oberfläche (Geräteeinstellungen, Math, Messablauf, Live-Modus, erweiterte Einstellungen ⚙)
  - [ ] aktive Protokollfelder und Pflichtfelder (z. B. Wareneingang: Lieferant, Lieferschein-Nr., Charge)
  - [ ] erlaubte Prüfprofile und Standard-Prüfprofil
  - [ ] Vorgaben für Felder (z. B. „Ziel“ = Wareneingangskontrolle, Ablageordner)
- [ ] *Experte* zeigt alles; nur dort lassen sich Arbeitsbereiche anlegen und ändern
      (optional per Passwort geschützt)
- [ ] Arbeitsbereiche wie Prüfprofile exportier- und importierbar (passt zu Punkt 4)
- [ ] Zuletzt gewählten Arbeitsbereich merken; Name des Arbeitsbereichs ins Protokoll schreiben

### 2. Messungen pausieren und später fortführen
- [ ] Pause/Fortsetzen während einer laufenden Messung bzw. Messreihe (Loop)
- [x] Entschieden: normale Speicherfunktion im Tool (Variante A); Fortsetzen über CSV-Import entfällt
- [ ] „Speichern“ / „Öffnen“ (z. B. Strg+S / Strg+O): Messstand als Sitzungsdatei sichern
      (Profil, Protokollfelder, bereits gemessene Objekte/Werte, Position im Loop)
- [ ] Fortgesetzte Messung im Protokoll kennzeichnen (Unterbrechung mit Zeitstempel)

### 3. Karte „Protokoll“ überarbeiten
- [ ] Dropdowns, wo es Sinn macht (z. B. Prüfling/Artikel, Name/Abteilung, Prüfart),
      mit editierbaren Auswahllisten statt Freitext
- [ ] Feld „Ziel“ neu definieren, z. B. als Prüfanlass:
      Wareneingangskontrolle / QS-Prüfung / Entwicklung / Kalibrierung / Sonstiges
- [ ] Für Produktiveinsatz in Wareneingangskontrolle/QS ergänzen:
      Bestell-/Lieferschein-Nr., Charge/Los, Lieferant, Prüfplan/Prüfanweisung
- [ ] Aktive Felder und Pflichtfelder je Arbeitsbereich festlegbar (siehe Punkt 1)

### 4. Simulation/Demo-Modus mit Übernahme in die Produktivumgebung
- [ ] Simulator (heute nur `--simulate` auf der Kommandozeile) direkt in der Oberfläche umschaltbar machen
- [ ] Messgröße und Einheit im Demo-Modus frei wählbar (mV, V, mA, Ω, kΩ, Hz, … – alle Funktionen
      des 34401A), damit ein Prüfprofil vollständig erstellt werden kann. Die Funktion lässt sich
      schon heute in den Geräteeinstellungen wählen, aber der Simulator liefert feste Werte
      (z. B. 5 V, 108 Ω). Neu wäre:
  - [ ] simulierter Messwert je Gerät einstellbar: Nennwert in der gewählten Einheit,
        Rauschen, Drift, Einschwingen sowie Fälle wie Overload oder offener Eingang
  - [ ] damit Bereich, Digits/NPLC, „Messen bis stabil“ und Grenzwerte realistisch testen
  - [ ] Funktion, Bereich, Einheit und Umrechnung im Prüfprofil speichern und mit dem
        Profil auf den Produktionsrechner übernehmen
- [ ] Im Demo-Modus deutlich sichtbar markieren (Banner, Kennzeichnung in CSV/Protokoll)
- [ ] Einstellungen, Messablauf, Protokollvorlagen und Prüfprofile offline einrichten und testen
- [ ] Export/Import als Paket (z. B. `.zip`/`.json`: Prüfprofile, Objektlisten, Protokollvorlagen,
      Export-Einstellungen) zum Übernehmen auf den Produktiv-PC
- [ ] Beim Import: Gerätekennungen (z. B. T034/T049) den echten Geräten zuordnen

## v2.0 – Ideen

### Auditierbarkeit (Voraussetzung für den Einsatz in Wareneingangskontrolle/QS)
Ziel: Ein Auditor kann jedes Ergebnis lückenlos nachvollziehen – wer hat wann mit welchem Gerät,
welcher Software und welchen Einstellungen gemessen, und wurde danach etwas verändert?

Zuerst klären:
- [ ] Welche Anforderungen gelten (QS-Handbuch, ISO 9001 Abschnitt 7.1.5 „Ressourcen zur
      Überwachung und Messung“ und 7.5 „Dokumentierte Information“, ggf. ISO/IEC 17025
      Abschnitte 7.5 und 7.11, Kundenvorgaben)? Daraus ergibt sich, wie weit die Punkte unten gehen müssen.

Schon vorhanden (Stand v0.1.4): Programmversion und Firmware im Protokoll, Gerätekennung aus
dem Gerät (unabhängig vom COM-Port), Zeitstempel je Messwert, CSV wird schon während der
Messung gespeichert, Einstellungen im Protokoll, Sicherung vor Änderung der Kennung.

Rückführbarkeit der Messmittel
- [ ] Kalibrierzähler (`CAL:COUN?`) bei jeder Messung in CSV und Protokoll schreiben – zeigt,
      ob das Gerät seit der letzten Kalibrierung neu justiert wurde
- [ ] Kalibrierschutz (`CAL:SEC:STAT?`) protokollieren, Warnung bei ungesichertem Gerät
- [ ] Gerätestammdaten je Kennung (Inventar-Nr., Seriennummer, Kalibrierschein-Nr., fällig am);
      Messung sperren oder warnen, wenn die Kalibrierung abgelaufen ist
- [ ] Ändern der Gerätekennung nur im Arbeitsbereich *Experte*, jede Änderung protokollieren

Unveränderbarkeit der Rohdaten
- [ ] Rohdaten nie überschreiben: eindeutige Mess-ID (z. B. UUID) und Dateien schreibgeschützt ablegen
- [ ] Prüfsumme (SHA-256) für CSV und Protokoll, im Protokoll vermerkt, damit spätere Änderungen erkennbar sind
- [ ] Rohwerte getrennt von abgeleiteten Werten (Umrechnung, x̄ ± u) speichern
- [ ] Messung als PDF-Protokoll (unveränderbares Archivformat, optional PDF/A)

Audit-Trail (Ereignisprotokoll)
- [ ] Ereignisse mit Zeitstempel in einer Logdatei je Messung: Start, Stopp, Abbruch, Pause/Fortsetzen,
      Wiederholen/Überspringen im Loop, Gerätefehler, Overload, Verbindungsabbruch
- [ ] Nachträgliche Änderungen an Protokolltexten nur als neue Version mit Grund und Bearbeiter
- [ ] Demo-/Simulationsmessungen untrennbar kennzeichnen, damit sie nie als echte Messung durchgehen

Prüfprofile und Software
- [ ] Prüfprofile versionieren (Versionsnummer, Änderungsdatum, Bearbeiter, Freigabe);
      Profilname und -version in jedes Protokoll schreiben
- [ ] In der Produktion nur freigegebene Profile verwendbar (passt zu den Arbeitsbereichen, Punkt 1)
- [ ] Software-Validierung: Release-Notes/Changelog je Version, automatische Tests (gibt es),
      dokumentierter Abnahmetest mit Referenzwiderstand bzw. -spannung je Release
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
