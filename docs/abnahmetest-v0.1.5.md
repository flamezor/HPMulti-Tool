# Abnahmetest HPMulti-Tool v0.1.5 – echte Geräte

Abnahme vor dem Release, am Ziel-PC mit echten Geräten. Abhaken, Abweichungen in der Spalte
*Bemerkung* notieren. Ein Punkt gilt als bestanden, wenn das Ergebnis genau wie beschrieben
eintritt.

| | |
|---|---|
| Datum | |
| Prüfer | |
| PC / Windows-Version | ohne Administratorrechte |
| Programmdatei | `HPMulti-Tool-v0.1.5-windows-x64.exe` (Build aus GitHub Actions) |
| Geräte | HP 34401A **T034** an COM__ · HP 34401A **T049** an COM__ (FTDI-Nullmodem) |
| Referenz | Widerstand ______ Ω (Kalibrierwert ______) · Spannung ______ V |

## 0. Vorbereitung

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 0.1 | Vor dem Test den Datenordner `%APPDATA%\HPMulti-Tool` als Kopie sichern | Kopie vorhanden (Profile und Einstellungen aus v0.1.4) | ☐ | |
| 0.2 | Geräte: RS-232, 9600 Baud, Even / 7 Bit | eingestellt | ☐ | |

## 1. Start und Kompatibilität

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 1.1 | `.exe` per Doppelklick starten (ohne Adminrechte) | startet nach wenigen Sekunden; Kopfzeile zeigt **v0.1.5**; ggf. SmartScreen *Weitere Informationen › Trotzdem ausführen* | ☐ | |
| 1.2 | Sprache, Fenstergröße, Ablageordner, CSV-Format | wie zuletzt in v0.1.4 eingestellt | ☐ | |
| 1.3 | Arbeitsbereich in der Kopfzeile | *Experte* (erster Start) | ☐ | |
| 1.4 | Ein Prüfprofil aus v0.1.4 laden | wird geladen; Einstellungen gehen an das Gerät mit gleicher Kennung | ☐ | |
| 1.5 | Name / Abteilung in der Karte Protokoll | der Name aus v0.1.4 steht in der Auswahlliste | ☐ | |
| 1.6 | Kein Demo-Modus | kein Magenta-Banner, kein *[DEMO]* im Titel, Schalter *Demo* aus | ☐ | |

## 2. Geräte und serielle Verbindung

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 2.1 | *Geräte suchen* (F5) | T034 und T049 werden gefunden, mit richtigem COM-Port und Firmware | ☐ | |
| 2.2 | ⚙ bei T034: Selbsttest, Fehlerspeicher | Selbsttest bestanden, kein Fehler | ☐ | |
| 2.3 | USB-Adapter von T034 und T049 tauschen, erneut suchen | Kennungen bleiben richtig zugeordnet (unabhängig vom COM-Port) | ☐ | |

## 3. Messung und Referenz

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 3.1 | T034: Ω4W am Referenzwiderstand, fortlaufend 60 s, Intervall 1 s | Messwert stimmt mit dem Kalibrierwert im Rahmen von x̄ ± u überein; Wert: ______ | ☐ | |
| 3.2 | T049: DCV an der Referenzspannung, gleichzeitig mit 3.1 | Wert: ______ | ☐ | |
| 3.3 | Stopp während einer Messung | bricht in Sekundenbruchteilen ab | ☐ | |
| 3.4 | CSV im Ablageordner in deutschem Excel öffnen | Spalten richtig getrennt, Dezimalkomma; **keine** Spalte *Betriebsart* (nur bei Demo) | ☐ | |
| 3.5 | Protokoll (`.txt`) neben der CSV | eine Seite, mit Mess-ID, Arbeitsbereich, Geräten mit Firmware, x̄ ± u; **keine** DEMO-Zeile | ☐ | |

## 4. Arbeitsbereiche

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 4.1 | Arbeitsbereich *Wareneingang* wählen | Pflichtfelder mit *; Zweck = Wareneingangskontrolle; kein ✎, 📦 und Demo-Schalter; 🗑 bei Profilen fehlt | ☐ | |
| 4.2 | Ohne Profil und ohne Pflichtfelder *Messung starten* | Meldung nennt fehlende Felder und das fehlende Profil; Messung startet nicht | ☐ | |
| 4.3 | Programm schließen und neu starten | *Wareneingang* ist wieder gewählt | ☐ | |
| 4.4 | Zurück zu *Experte*, ✎: in *Wareneingang* „Ziel / Fragestellung“ auf Pflicht, OK | wirkt sofort in *Wareneingang* | ☐ | |

## 5. Pakete (Profil je Artikelnummer)

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 5.1 | *Experte*: Profil **111A222** speichern (z. B. Ω4W an T034) | gespeichert | ☐ | |
| 5.2 | 📦 › *Paket exportieren …* auf das Netzlaufwerk | Zip-Datei liegt dort | ☐ | |
| 5.3 | Profil 111A222 im Bereich *Experte* löschen (🗑), Bereich *Wareneingang* wählen | Profil fehlt in der Liste | ☐ | |
| 5.4 | 📥 im Bereich *Wareneingang*, Paket vom Netzlaufwerk wählen | Vorschau: 111A222 *neu*, Hinweis „nur Prüfprofile“; nach *Importieren* steht das Profil in der Liste | ☐ | |
| 5.5 | Ordner `%APPDATA%\HPMulti-Tool\backups` ansehen | eine Sicherung `backup_…zip` vom Import | ☐ | |
| 5.6 | 111A222 laden, Pflichtfelder ausfüllen, messen | Messung startet und läuft; Protokoll nennt Profil 111A222 | ☐ | |
| 5.7 | Dasselbe Paket noch einmal mit 📥 importieren | Vorschau: *bereits aktuell*, *Importieren* nicht anwählbar | ☐ | |

## 6. Messreihe pausieren und fortsetzen

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 6.1 | *Experte*: Messreihe mit 4 Objekten auf T034 und T049 starten, 2 Schritte messen | läuft | ☐ | |
| 6.2 | Während Schritt 3 misst: *Pause* (Strg+S) | Schritt 3 wird zu Ende gemessen, dann pausiert; Meldung zur Sitzungsdatei; Geräte frei (Frontplatte bedienbar) | ☐ | |
| 6.3 | Programm schließen, USB-Adapter an andere Buchsen (anderer COM-Port), neu starten | – | ☐ | |
| 6.4 | *Messreihe fortsetzen …* (Strg+O), Sitzungsdatei neben der CSV wählen | geht bei Schritt 4 weiter; Messwerte und Texte von vorher sind da | ☐ | |
| 6.5 | Messreihe zu Ende messen | **eine** CSV mit allen Schritten (Lücke in der Zeitachse); Protokoll mit allen 4 Objekten | ☐ | |
| 6.6 | Neue Messreihe pausieren, T049 durch ein anderes Gerät ersetzen oder abziehen, fortsetzen | Fortsetzen wird abgelehnt, die Meldung nennt das Gerät | ☐ | |
| 6.7 | Dieselbe Sitzung mit den richtigen Geräten fortsetzen | geht | ☐ | |

## 7. Live-Modus

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 7.1 | *Live*: Funktion, Bereich, Auflösung an T034 und T049 umschalten | wirkt sofort, Anzeige stimmt mit dem Gerätedisplay überein | ☐ | |
| 7.2 | *Aufnahme* 30 s, dann stoppen | CSV und Protokoll im Ablageordner | ☐ | |

## 8. Demo-Modus (nur Kontrolle der Trennung)

| Nr. | Schritt | Erwartet | ✓ | Bemerkung |
|---|---|---|---|---|
| 8.1 | *Experte*: *Demo* einschalten, kurz messen | Banner, DEMO-Stempel, Dateien `DEMO_*` im Temp-Ordner, **nicht** im Ablageordner | ☐ | |
| 8.2 | *Demo* ausschalten, *Geräte suchen* | T034 und T049 wieder da, keine Demo-Markierung mehr | ☐ | |

## Ergebnis

| | |
|---|---|
| Bestanden | ☐ ja · ☐ nein |
| Abweichungen | |
| Freigabe für Release v0.1.5 | Name, Datum: |
