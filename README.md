# HPMulti-Tool

Desktop application for data acquisition with **HP / Agilent / Keysight 34401A** multimeters
over RS-232. Runs on Linux and Windows (Python 3.10+, Qt/PySide6). User interface in English and
German.

*Deutsche Fassung: [README.de.md](README.de.md)*

![Main window with two instruments](docs/screenshot-main.png)

## Features

- One or several multimeters at the same time – whatever is connected is detected automatically
- All measurement functions of the 34401A with their settings in drop-down lists
  (range, digits/NPLC, autozero, input resistance, AC filter, gate time)
- Resolution preview: shows how a reading will look for every digits setting
- Math in the instrument: null, min/max/average, dB, dBm, limit test
- Evaluation on the PC: measurement result **x̄ ± u** for every series – mean, standard
  deviation, Student factor t (68.3 / 95 / 99 %) and the instrument error from the 34401A data
  sheet (24 h / 90 days / 1 year); at least 4 readings for a valid result; can be switched off.
  Optional linear conversion with custom unit or value per cable length
- **Measurement series (loop)**: measure several objects one after another, e.g. the cores of a
  cable (red, yellow, black, …), with prompts, repeat and skip, and a summary table
- **Measure until stable**: each instrument stops when its last N readings are within a limit;
  the mean of these readings is the final value
- **Test profiles**: save and load a complete setup (plan + settings of every instrument) by name
- Live display, chart (time of day on the x axis, export as PNG), table, summary
- **Live mode**: virtual front panel per instrument – function, range and resolution keys, null,
  autozero, live min/max/average, rolling chart; record at any time
- **Report**: one page per measurement saying what was measured, how and why – name, test
  object, goal, note, ambient temperature, instruments, settings and the results x̄ ± u
  ([example](docs/report-example.txt))
- **Storage folder chosen beforehand**: readings (`.csv`, German or international format) and
  report (`.txt`) are saved there automatically, the CSV continuously during the measurement;
  copies, a detailed report and the chart can be exported in addition
- Instruments are identified by an ID stored in the instrument – independent of the COM port;
  the ID can be changed in the advanced settings (with automatic backup)
- Continuity and diode test: switch the instrument to the mode and hand it back to the front
  panel (beeper), or watch them in live mode; they are not logged in the measurement plan
- Stop aborts a running reading within fractions of a second
- Built-in help (F1)

![Measurement series over the cores of a cable, one object list per instrument](docs/screenshot-loop.png)

![Live mode: virtual front panel per instrument](docs/screenshot-live.png)

## Getting started

**Ready-made executable (no Python needed)**

Download the file for your system from the
[Releases page](https://github.com/flamezor/HPMulti-Tool/releases/latest):

- Windows: `HPMulti-Tool-v…-windows-x64.exe`, then double-click it.
- Linux: `HPMulti-Tool-v…-linux-x86_64`, then make it executable once with `chmod +x HPMulti-Tool-v…-linux-x86_64`
  and start it. The same requirements as below apply (`dialout` group, `libxcb-cursor0`).

The executable is a single file. It unpacks itself on every start, so starting takes a few
seconds. `--simulate` and `--lang` work as with `start.sh`. To run from source instead:

**Linux**

```bash
./start.sh
```

The first start creates a Python environment (`.venv`) with the dependencies.
`./install-desktop-entry.sh` adds an entry to the application menu.
Requirements: the user must be in the `dialout` group; on X11 desktops Qt needs
`libxcb-cursor0` (`sudo apt install libxcb-cursor0` on Debian/Ubuntu – `start.sh` tells you if it
is missing).

**Windows**

Install Python 3 from python.org, then double-click `start.bat`.

**Without hardware:** `./start.sh --simulate` (or `start.bat --simulate`) starts with two
simulated multimeters. `--lang de` / `--lang en` selects the language (it can also be switched in
the window; default is the system language).

## Connecting instruments

- Multimeter: `Shift` › `I/O MENU` › interface **RS-232**, **9600 baud**, **Even / 7 bits**
  (factory setting).
- Cable: null-modem (e.g. a USB–RS232 null-modem adapter with FTDI chip).
- The interface uses DTR/DSR handshaking: after each command the instrument signals "busy" for
  20–400 ms. Windows serial drivers pace output on DSR, Linux drivers do not, so the tool waits
  for the instrument in software on both platforms.

## Usage

The complete help from the program (**? Help**, F1) is also available here:
[docs/HELP.md](docs/HELP.md) (English), [docs/HILFE.md](docs/HILFE.md) (German).

1. **Instruments** – found at start-up and with *Scan for instruments* (F5). Tick the instruments
   that should measure. ⚙ opens the advanced settings (ID, self-test, error queue, …).
2. **Instrument settings** – one tab per instrument. Only options that apply to the selected
   function are shown. Settings are stored per instrument ID.
3. **Measurement** – *Continuous measurement* (duration or unlimited, interval) or
   *Measurement series (loop)* with an object list per instrument (one per line; own lists can
   be saved as templates), then *Start measurement*.
4. **Report** – before the start: name of the measurement, test object, goal, note, ambient
   temperature, name / department and the storage folder. CSV and report are saved there
   automatically; *Export* saves copies, the detailed report and the chart.

The help window (F1) explains every function in detail.

### Files

| What | Linux | Windows |
|---|---|---|
| CSV and report | storage folder (card *Report*); default `~/.local/share/HPMulti-Tool/measurements` | storage folder; default `%APPDATA%\HPMulti-Tool\measurements` |
| ID backups | `~/.local/share/HPMulti-Tool/calibration_backups` | `%APPDATA%\HPMulti-Tool\calibration_backups` |
| Test profiles | `~/.local/share/HPMulti-Tool/profiles` | `%APPDATA%\HPMulti-Tool\profiles` |
| Settings | `~/.config/HPMulti-Tool/HPMulti-Tool.conf` | Registry `HKCU\Software\HPMulti-Tool` |

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v   # tests, no hardware needed
.venv/bin/python -m hpmultitool --simulate
```

**Help pages:** the help lives in `hpmultitool/gui/help_content.py`; after a change run
`.venv/bin/python tools/export_help.py` to update `docs/HELP.md` and `docs/HILFE.md`
(a test checks that they match). `tools/screenshots.py [--lang de]` renews the screenshots and
the example report in `docs/` with the simulator.

**Executable:** `.venv/bin/pip install -r packaging/requirements-build.txt`, then
`.venv/bin/python packaging/build.py` builds `dist/HPMulti-Tool` (on Windows
`dist\HPMulti-Tool.exe`). PyInstaller only builds for the system it runs on. The workflow
`.github/workflows/build.yml` builds both on GitHub (*Actions › Build executables › Run workflow*)
and attaches them to every published release.

| Module | Purpose |
|---|---|
| `hpmultitool/instrument.py` | RS-232 driver with DSR handshake, instrument discovery |
| `hpmultitool/functions.py` | functions, ranges, settings → SCPI commands, formatting |
| `hpmultitool/analysis.py` | statistics, Student t, measurement uncertainty, rounding, conversion |
| `hpmultitool/specs.py` | instrument error h from the accuracy tables of the user's guide |
| `hpmultitool/acquisition.py` | measurement run, one thread per instrument, common time grid |
| `hpmultitool/live.py` | live mode: permanent connection, settings changed on the fly |
| `hpmultitool/series.py` | measurement series (loop): object list per instrument, templates |
| `hpmultitool/export.py` | CSV export, report and detailed report, autosave |
| `hpmultitool/profiles.py` | test profiles (JSON) |
| `hpmultitool/device_id.py` | back up and write the instrument ID |
| `hpmultitool/simulator.py` | simulated instrument for tests and `--simulate` |
| `hpmultitool/i18n.py`, `i18n_de.py` | translation (English source texts, German catalogue) |
| `hpmultitool/gui/main_window.py` | main window: assembles the parts, instruments, profiles, export |
| `hpmultitool/gui/measurement_runner.py` | runs a measurement or series and feeds the views |
| `hpmultitool/gui/plan_card.py`, `report_card.py`, `sidebar_cards.py` | sidebar: measurement plan, report, instruments, test profile, export |
| `hpmultitool/gui/results_view.py`, `readings.py`, `loop_banner.py` | readout tiles, chart, table, overview, log, series banner |
| `hpmultitool/gui/live_page.py` | live mode page (virtual front panel) |
| `hpmultitool/gui/device_panel.py`, `advanced_dialog.py` | instrument settings, ID and diagnostics |
| `hpmultitool/gui/` (other) | header, plot helpers, styles, help pages, small widgets |

**Translations:** texts in the code are English and wrapped in `tr("…")` (or `N_("…")` in data
tables). The German catalogue `hpmultitool/i18n_de.py` maps English → German;
`tests/test_i18n.py` fails if a text has no translation. A new language is a new catalogue
`i18n_<code>.py` plus an entry in `LANGUAGES` in `i18n.py`.

## License

HPMulti-Tool is free software: you can redistribute it and/or modify it under the terms of the
GNU General Public License as published by the Free Software Foundation, either version 3 of the
License, or (at your option) any later version. See [LICENSE](LICENSE).

HP, Agilent and Keysight are trademarks of their respective owners. This project is not
affiliated with them.
