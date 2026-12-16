# Änderungsprotokoll

Alle wichtigen Änderungen an HPMulti-Tool. Versionen folgen `MAJOR.MINOR.PATCH`; die Downloads
liegen auf der [Release-Seite](https://github.com/flamezor/HPMulti-Tool/releases).

*English version: [CHANGELOG.md](CHANGELOG.md)*

## [0.1.5] – noch nicht veröffentlicht

### Arbeitsbereiche
- Auswahl in der Kopfzeile: **Wareneingang**, **QS**, **Entwicklung** und **Experte**; der
  zuletzt gewählte bleibt erhalten, während einer Messung ist die Auswahl gesperrt.
- Je Arbeitsbereich: sichtbare Teile des Fensters, Protokollfelder ausgeblendet / optional /
  Pflicht mit Vorbelegung, und ob vor dem Start ein Prüfprofil geladen sein muss.
- Eine Messung oder Live-Aufnahme startet nicht, solange Pflichtfelder leer sind oder ein
  verlangtes Profil fehlt; die Meldung nennt, was fehlt.
- Nur im Bereich *Experte*: Arbeitsbereiche bearbeiten (neu, kopieren, löschen,
  Auslieferungszustand), Auswahllisten, Prüfprofile überschreiben und löschen, Gerätekennung
  ändern, der Demo-Schalter.
- Der Name des Arbeitsbereichs steht in den Protokollen. Datei: `workspaces.json`
  (`HPMULTITOOL_WORKSPACES_V1`).

### Karte Protokoll
- Neue Felder: Zweck der Messung (Wareneingangskontrolle, QS-Prüfung, Entwicklung,
  Kalibrierung, Sonstiges), Prüfplan / Prüfanweisung, Lieferant, Bestell-/Lieferschein-Nr.,
  Charge / Los.
- Auswahllisten: Prüfling und Name / Abteilung merken sich eingetippte Einträge, Prüfplan und
  Lieferant sind feste Listen; Dialog *Listen bearbeiten*. Datei: `lists.json`
  (`HPMULTITOOL_LISTS_V1`).
- Eindeutige Mess-ID im kompakten und im ausführlichen Protokoll.
- Die neuen Felder stehen nur in den Protokollen; die CSV-Spalten bleiben unverändert.

### Demo-Modus
- Schalter *Demo* in der Kopfzeile, ohne Neustart; `--simulate` startet im Demo-Modus.
  Simulierte Geräte heißen Demo-1 / Demo-2.
- *Demo-Signale* je Gerät: Messgröße und Einheit, Nennwert, Rauschen, Drift, Einschwingen,
  Overload und offener Eingang.
- Realistischerer Simulator: Messbereich und Overload, Autorange, Auflösung und Rauschen
  abhängig von der Integrationszeit.
- Deutlich markiert: Banner und *[DEMO]* im Titel, Messwerte in Magenta mit DEMO-Stempel, DEMO in
  Diagrammen und PNG-Dateien, Dateien `DEMO_*` in einem temporären Ordner, CSV-Spalte *Betriebsart*,
  Markierungszeilen in den Protokollen. Dateien echter Messungen bleiben unverändert.

### Messreihe pausieren und fortsetzen
- *Pause* im Messreihen-Banner (Strg+S): der laufende Schritt wird zu Ende gemessen, dann
  pausiert die Messreihe und die Geräte werden freigegeben.
- *Messreihe fortsetzen …* (Strg+O), auch nach einem Neustart oder Absturz: dieselben Geräte
  (Kennung, Modell, Firmware; der COM-Port darf sich ändern) und die unveränderte CSV sind
  Voraussetzung. Die Messreihe geht in derselben CSV-Datei mit derselben Mess-ID weiter.
- Sitzungsdatei neben der CSV (gleicher Name, `.json`, `HPMULTITOOL_SESSION_V1`);
  Unterbrechungen stehen dort und im Log.

### Pakete
- *📦 › Paket exportieren …* (Experte): alle Prüfprofile, Arbeitsbereiche, Auswahllisten,
  Objektlisten-Vorlagen und das CSV-Format in einer Zip-Datei (`HPMULTITOOL_PACKAGE_V1`).
- *📦 › Paket importieren …* (Experte) übernimmt alles; 📥 in der Karte Prüfprofil übernimmt nur
  die Profile – in jedem Arbeitsbereich, z. B. ein Profil je Artikelnummer für den Wareneingang.
- Dasselbe Profil mit höherer Revision wird aktualisiert, gleiche oder ältere bleiben; ein
  anderes Profil mit demselben Namen stoppt den ganzen Import. Eine Vorschau zeigt vorher, was
  passiert.
- Sicherung des aktuellen Stands in `backups/` vor jedem Import (die neuesten 10 bleiben).
- Pakete einer neueren Version werden übernommen, soweit möglich, mit Hinweis.

### Sonstiges
- Prüfprofil-Format **V2**: Profil-Kennung und Revision, Zweck und Prüfplan; V1-Profile werden
  weiterhin gelesen.
- Hilfe, READMEs und Screenshots aktualisiert (Deutsch und Englisch); dieses Änderungsprotokoll.

## [0.1.4] – 14.12.2026

### Karte Protokoll
- Neue Karte *Protokoll* in der Seitenleiste: Name der Messung, Prüfling, Ziel, Notiz,
  Umgebungstemperatur und Name / Abteilung.
- Ablageordner wird *vor* der Messung gewählt; ohne Wahl gilt der Sicherungsordner.
- Name / Abteilung und Ablageordner bleiben erhalten, das Ziel gehört zum Prüfprofil; alle
  anderen Felder beginnen leer. Während der Messung sind alle Felder gesperrt.

### Automatisches Protokoll
- Am Ende jeder Messung, Messreihe und Live-Aufnahme wird ein kompaktes einseitiges Protokoll
  (`.txt`) neben der CSV gespeichert, mit demselben Namen.
- Dateinamen beginnen mit dem Namen der Messung, z. B. `20261214_150126_Shunt-100.csv`.
- Ist der Ablageordner nicht erreichbar, landen die Dateien mit Warnung im Sicherungsordner.

### Sonstiges
- Umgebungstemperatur: von Hand eingetragen, nur dokumentiert (Protokolle und letzte CSV-Spalte).
- Der bisherige TXT-Export heißt jetzt *Ausführliches Protokoll (TXT)*.
- Hilfe, READMEs und Screenshots aktualisiert.

## [0.1.3] – 03.12.2026

Alles aus 0.1.3-beta.1, dazu:

- **Fertige Einzeldateien** für Windows (`.exe`) und Linux, mit PyInstaller von einem
  GitHub-Workflow gebaut und an jedes Release angehängt; kein Python nötig.
- Die vollständige Hilfe auch als Markdown: `docs/HELP.md` / `docs/HILFE.md`.
- Neue Screenshots (Deutsch und Englisch); Simulator und Beispiele nutzen neutrale
  Gerätekennungen.
- Hilfe: Fehlerbehebung für die Programmdatei und `--simulate`.

## [0.1.3-beta.1] – 18.11.2026

Beta – nur mit dem Simulator getestet.

### Live-Modus
- Neuer Umschalter *Messablauf | Live* in der Kopfzeile: virtuelles Frontpanel je Gerät mit
  großer Anzeige; Funktion, Bereich und Auflösung wirken sofort; Null, Autozero, hoher
  Eingangswiderstand.
- Laufende Min / Max / Mittelwert, Pause, Leserate, rollendes Diagramm; *↺ Zurücksetzen* je
  Gerät.
- Aufnahme mit automatischer Speicherung; Export als CSV / TXT / PNG.

### Messunsicherheit
- Ergebnis x̄ ± u je Messreihe: u = t·s(x̄) + h mit Student-t (68,3 / 95 / 99 %) und dem
  Gerätefehler h aus den Genauigkeitstabellen des 34401A (24 h / 90 Tage / 1 Jahr).
- Mindestens 4 Messwerte für ein valides Ergebnis; je Gerät abschaltbar.

### Messreihe (Loop)
- Eigene Objektliste je Gerät; wiederverwendbare Vorlagen für Objektlisten.
- Die Listen werden je Gerätekennung gespeichert, auch in Prüfprofilen.

### Sonstiges
- Stopp dauert etwa 0,3 s, statt auf eine langsame Messung zu warten.
- Durchgangsprüfung und Diodentest sind Frontplatten-Modi.
- Das Mausrad scrollt die Einstellungen, statt Werte zu ändern.

### Entfernt
- Pt100/Pt1000, Toleranzprüfung, gleitender Mittelwert, Drift, Displaytext.

## [0.1.2] – 13.11.2026

Erste veröffentlichte Version.

- Ein oder mehrere HP / Agilent / Keysight 34401A über RS-232, automatisch gefunden; Geräte
  werden über die in der Kalibriermeldung gespeicherte Kennung erkannt, die sich mit
  automatischer Sicherung ändern lässt.
- Alle Messfunktionen mit ihren Einstellungen, Auflösungs-Vorschau.
- Math im Gerät; Auswertung am PC (Umrechnung, Wert pro Länge, Pt100/Pt1000, Toleranzprüfung,
  Statistik, Drift).
- Fortlaufende Messung und Messreihe (Loop) über Objekte, z. B. die Adern eines Kabels; Messen
  bis stabil.
- Prüfprofile, Live-Diagramm mit Uhrzeit-Achse, Export als CSV / TXT / PNG, automatische
  Speicherung.
- DTR/DSR-Handshake in Software (Linux-Treiber warten nicht auf DSR).
- Oberfläche auf Deutsch und Englisch, eingebaute Hilfe, Simulator, Tests.

[0.1.5]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.4...HEAD
[0.1.4]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.3-beta.1...v0.1.3
[0.1.3-beta.1]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.2...v0.1.3-beta.1
[0.1.2]: https://github.com/flamezor/HPMulti-Tool/releases/tag/v0.1.2
