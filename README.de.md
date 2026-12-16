# HPMulti-Tool

Desktop-Anwendung zur Messdatenerfassung mit **HP / Agilent / Keysight 34401A** über RS-232.
Läuft unter Linux und Windows (Python 3.10+, Qt/PySide6). Oberfläche auf Deutsch und Englisch.

*English version: [README.md](README.md)*

![Messreihe mit zwei Geräten: Übersicht der Ergebnisse x̄ ± u](docs/screenshot-main.de.png)

## Funktionen

- **Arbeitsbereiche** für Wareneingang, QS, Entwicklung und Experte: jeder zeigt nur, was die
  Aufgabe braucht, belegt den Zweck vor und legt fest, welche Protokollfelder Pflicht sind und
  ob ein Prüfprofil geladen sein muss; bearbeiten lassen sie sich im Arbeitsbereich *Experte*
- **Demo-Modus**, in der Kopfzeile umschaltbar: simulierte Geräte mit einstellbaren Signalen
  (Wert und Einheit für jede Funktion, Rauschen, Drift, Einschwingen, Overload, offener Eingang),
  um Profile ohne Hardware einzurichten; jede Datei, jedes Diagramm und das Fenster sind deutlich
  mit *DEMO* markiert
- Ein oder mehrere Multimeter gleichzeitig – was angeschlossen ist, wird automatisch erkannt
- Alle Messfunktionen des 34401A mit ihren Einstellungen per Dropdown
  (Bereich, Digits/NPLC, Autozero, Eingangswiderstand, AC-Filter, Gate-Zeit)
- Auflösungs-Vorschau: zeigt für jede Digits-Einstellung, wie ein Messwert aussieht
- Math im Gerät: Null, Min/Max/Mittelwert, dB, dBm, Grenzwerttest
- Auswertung am PC: Messergebnis **x̄ ± u** für jede Messreihe – Mittelwert,
  Standardabweichung, Student-Faktor t (68,3 / 95 / 99 %) und Gerätefehler aus dem Datenblatt
  des 34401A (24 h / 90 Tage / 1 Jahr); mindestens 4 Messwerte für ein valides Ergebnis;
  abschaltbar. Optional lineare Umrechnung mit eigener Einheit oder Wert pro Leitungslänge
- **Messreihe (Loop)**: mehrere Objekte nacheinander messen, z. B. die Adern eines Kabels
  (rot, gelb, schwarz, …) – mit Anschlusshinweis, Wiederholen/Überspringen und Übersichtstabelle
- **Messreihe pausieren und fortsetzen** (Strg+S / Strg+O): die Geräte werden freigegeben; die
  Messreihe geht später – auch nach einem Neustart – in derselben CSV-Datei weiter, nachdem
  geprüft wurde, dass dieselben Geräte angeschlossen sind
- **Messen bis stabil**: jedes Gerät hört auf, sobald seine letzten N Messwerte innerhalb einer
  Grenze liegen; deren Mittelwert ist der Endwert
- **Prüfprofile**: komplette Einrichtung (Messablauf + Einstellungen aller Geräte) unter einem
  Namen speichern und laden, z. B. eines je Artikelnummer; mit Profil-Kennung und Revision
- **Pakete**: Prüfprofile, Arbeitsbereiche, Auswahllisten und Vorlagen als eine Zip-Datei
  exportieren und auf anderen Rechnern importieren – Wareneingang und QS übernehmen nur die
  Profile; vor jedem Import wird gesichert
- Live-Anzeige, Diagramm (Uhrzeit auf der x-Achse, Export als PNG), Tabelle, Übersicht
- **Live-Modus**: virtuelles Frontpanel pro Gerät – Tasten für Funktion, Bereich und Auflösung,
  Null, Autozero, laufende Min/Max/Ø-Anzeige, rollendes Diagramm; jederzeit aufnehmen
- **Protokoll**: eine Seite je Messung, aus der hervorgeht, was, wie und warum gemessen wurde –
  Name, Zweck, Prüfling, Prüfplan, Ziel, Lieferant, Bestell- und Chargennummer, Notiz,
  Umgebungstemperatur, Geräte, Einstellungen, eine eindeutige Mess-ID und die Ergebnisse
  x̄ ± u ([Beispiel](docs/report-example.de.txt)); Prüfling, Name, Prüfplan und Lieferant kommen
  aus Auswahllisten
- **Ablageordner vorher festlegen**: Messwerte (`.csv`, deutsches oder internationales Format)
  und Protokoll (`.txt`) werden dort automatisch gespeichert, die CSV schon fortlaufend während
  der Messung; zusätzlich lassen sich Kopien, ein ausführliches Protokoll und das Diagramm
  exportieren
- Geräte werden über eine im Gerät gespeicherte Kennung identifiziert – unabhängig vom COM-Port;
  die Kennung lässt sich in den erweiterten Einstellungen ändern (mit automatischer Sicherung)
- Durchgangsprüfung und Diodentest: Gerät in den Modus schalten und an die Frontplatte übergeben
  (Piepton) oder im Live-Modus verfolgen; im Messablauf werden sie nicht protokolliert
- Stopp bricht eine laufende Messung in Sekundenbruchteilen ab
- Eingebaute Hilfe (F1)

![Live-Modus: virtuelles Frontpanel je Gerät](docs/screenshot-live.de.png)

![Arbeitsbereiche bearbeiten: was angezeigt wird und welche Protokollfelder Pflicht sind](docs/screenshot-settings.de.png)

## Start

**Fertige Programmdatei (ohne Python)**

Auf der [Release-Seite](https://github.com/flamezor/HPMulti-Tool/releases/latest) die Datei für
das eigene System herunterladen:

- Windows: `HPMulti-Tool-v…-windows-x64.exe`, dann doppelklicken.
- Linux: `HPMulti-Tool-v…-linux-x86_64`, dann einmalig mit `chmod +x HPMulti-Tool-v…-linux-x86_64`
  ausführbar machen und starten. Es gelten dieselben Voraussetzungen wie unten (`dialout`,
  `libxcb-cursor0`).

Die Programmdatei ist eine einzelne Datei. Sie entpackt sich bei jedem Start, deshalb dauert der
Start ein paar Sekunden. `--simulate` und `--lang` funktionieren wie bei `start.sh`. Aus dem
Quellcode starten:

**Linux**

```bash
./start.sh
```

Beim ersten Start wird automatisch eine Python-Umgebung (`.venv`) mit den Abhängigkeiten
angelegt. `./install-desktop-entry.sh` fügt einen Eintrag ins Anwendungsmenü ein.
Voraussetzungen: Benutzer in der Gruppe `dialout`; auf X11-Desktops braucht Qt
`libxcb-cursor0` (`sudo apt install libxcb-cursor0` – `start.sh` weist darauf hin).

**Windows**

Python 3 von python.org installieren, dann `start.bat` doppelklicken.

**Ohne Hardware:** in der Kopfzeile *Demo* einschalten (Arbeitsbereich *Experte*) oder mit
`./start.sh --simulate` bzw. `start.bat --simulate` starten: zwei simulierte Multimeter antworten
wie echte. `--lang de` / `--lang en` wählt die Sprache (auch im Fenster umschaltbar;
Standard ist die Systemsprache).

## Geräte anschließen

- Multimeter: `Shift` › `I/O MENU` › Schnittstelle **RS-232**, **9600 Baud**, **Even / 7 Bit**
  (Werkseinstellung).
- Kabel: Nullmodem (z. B. USB-RS232-Nullmodem-Adapter mit FTDI-Chip).
- Die Schnittstelle nutzt DTR/DSR-Handshake: nach jedem Befehl meldet das Gerät 20–400 ms
  „beschäftigt“. Windows-Treiber warten darauf selbst, Linux-Treiber nicht – das Tool wartet
  deshalb auf beiden Systemen in Software.

## Bedienung

Die vollständige Hilfe aus dem Programm (**? Hilfe**, F1) gibt es auch hier:
[docs/HILFE.md](docs/HILFE.md) (Deutsch), [docs/HELP.md](docs/HELP.md) (Englisch).

0. **Arbeitsbereich** – in der Kopfzeile: *Wareneingang*, *QS*, *Entwicklung* oder *Experte*.
   Er legt fest, was angezeigt wird und was vor dem Start ausgefüllt sein muss.
1. **Geräte** – beim Start und mit *Geräte suchen* (F5). Per Haken wählen, welche Geräte messen.
   ⚙ öffnet die erweiterten Einstellungen (Kennung, Selbsttest, Fehlerspeicher, …).
2. **Geräteeinstellungen** – pro Gerät ein Reiter. Es werden nur Optionen angezeigt, die zur
   gewählten Funktion passen. Die Einstellungen werden pro Gerätekennung gespeichert.
3. **Messablauf** – *Fortlaufende Messung* (Dauer oder unbegrenzt, Intervall) oder
   *Messreihe (Loop)* mit einer Objektliste je Gerät (eines pro Zeile; eigene Listen lassen sich
   als Vorlage speichern), dann *Messung starten*.
4. **Protokoll** – vor dem Start: Name der Messung, Prüfling, Ziel, Notiz, Umgebungstemperatur,
   Name / Abteilung und der Ablageordner. CSV und Protokoll werden dort automatisch gespeichert;
   *Export* speichert Kopien, das ausführliche Protokoll und das Diagramm.
5. **Prüfprofil** – *Laden* übernimmt eine komplette Einrichtung, *Speichern …* sichert sie;
   📥 importiert die Profile eines Pakets, 📦 in der Kopfzeile (Arbeitsbereich *Experte*)
   exportiert oder importiert die ganze Einrichtung.
6. **Pausieren** – *Pause* im Messreihen-Banner (Strg+S) hält nach dem aktuellen Schritt an;
   *Messreihe fortsetzen …* (Strg+O) öffnet die Sitzungsdatei und macht weiter.

Das Hilfefenster (F1) erklärt alle Funktionen ausführlich.

### Dateien

| Was | Linux | Windows |
|---|---|---|
| CSV und Protokoll | Ablageordner (Karte *Protokoll*); Standard `~/.local/share/HPMulti-Tool/measurements` | Ablageordner; Standard `%APPDATA%\HPMulti-Tool\measurements` |
| Kennungs-Sicherungen | `~/.local/share/HPMulti-Tool/calibration_backups` | `%APPDATA%\HPMulti-Tool\calibration_backups` |
| Sitzung einer pausierten Messreihe | neben ihrer CSV, gleicher Name mit `.json` | neben ihrer CSV, gleicher Name mit `.json` |
| Prüfprofile | `~/.local/share/HPMulti-Tool/profiles` | `%APPDATA%\HPMulti-Tool\profiles` |
| Arbeitsbereiche, Auswahllisten | `~/.local/share/HPMulti-Tool/workspaces.json`, `lists.json` | `%APPDATA%\HPMulti-Tool\workspaces.json`, `lists.json` |
| Sicherungen vor einem Paket-Import | `~/.local/share/HPMulti-Tool/backups` | `%APPDATA%\HPMulti-Tool\backups` |
| Demo-Messungen | `/tmp/HPMulti-Tool-Demo` | `%TEMP%\HPMulti-Tool-Demo` |
| Einstellungen | `~/.config/HPMulti-Tool/HPMulti-Tool.conf` | Registry `HKCU\Software\HPMulti-Tool` |

## Entwicklung

Siehe [README.md](README.md#development). Texte im Code sind englisch; die deutsche
Übersetzung steht in `hpmultitool/i18n_de.py`.

**Hilfeseiten:** die Hilfe steht in `hpmultitool/gui/help_content.py`; nach einer Änderung
`.venv/bin/python tools/export_help.py` ausführen, das aktualisiert `docs/HELP.md` und
`docs/HILFE.md` (ein Test prüft, dass sie übereinstimmen). `tools/screenshots.py [--lang de]` erneuert das Beispielprotokoll und die
Screenshots in `docs/` mit dem Simulator.

**Programmdatei bauen:** `.venv/bin/pip install -r packaging/requirements-build.txt`, dann
`.venv/bin/python packaging/build.py` – ergibt `dist/HPMulti-Tool` (unter Windows
`dist\HPMulti-Tool.exe`). PyInstaller baut nur für das System, auf dem es läuft. Der Workflow
`.github/workflows/build.yml` baut beide Varianten auf GitHub (*Actions › Build executables › Run
workflow*) und hängt sie an jedes veröffentlichte Release an.

## Lizenz

HPMulti-Tool ist freie Software: Sie darf unter den Bedingungen der GNU General Public License,
Version 3 oder (nach Wahl) jeder späteren Version, weitergegeben und verändert werden. Siehe
[LICENSE](LICENSE).

HP, Agilent und Keysight sind Marken ihrer jeweiligen Inhaber. Dieses Projekt steht in keiner
Verbindung zu ihnen.
