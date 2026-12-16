# HPMulti-Tool

Desktop application for data acquisition with **HP / Agilent / Keysight 34401A** multimeters
over RS-232. Runs on Linux and Windows (Python 3.10+, Qt/PySide6). User interface in English and
German.

*Deutsche Fassung: [README.de.md](README.de.md)*

![Measurement series with two instruments: summary of the results x̄ ± u](docs/screenshot-main.png)

## Features

- **Workspaces** for incoming goods, QA, development and expert: each shows only what the job
  needs, presets the purpose and decides which report fields are required and whether a test
  profile must be loaded; the workspaces can be edited in the workspace *Expert*
- **Demo mode**, switched in the header: simulated instruments with adjustable signals (value and
  unit for every function, noise, drift, settling, overload, open input) to set up profiles
  without hardware; every file, chart and window is clearly marked *DEMO*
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
- **Pause and continue a series** (Ctrl+S / Ctrl+O): the instruments are released; the series
  continues later – also after a restart – in the same CSV file, after a check that the same
  instruments are connected
- **Measure until stable**: each instrument stops when its last N readings are within a limit;
  the mean of these readings is the final value
- **Test profiles**: save and load a complete setup (plan + settings of every instrument) by name,
  e.g. one per article number; with a profile ID and a revision number
- **Packages**: export test profiles, workspaces, selection lists and templates as one zip file
  and import them on other computers – incoming goods and QA import only the profiles; a backup
  is made before every import
- Live display, chart (time of day on the x axis, export as PNG), table, summary
- **Live mode**: virtual front panel per instrument – function, range and resolution keys, null,
  autozero, live min/max/average, rolling chart; record at any time
- **Report**: one page per measurement saying what was measured, how and why – name, purpose,
  test object, test plan, goal, supplier, order and batch number, note, ambient temperature,
  instruments, settings, a unique measurement ID and the results x̄ ± u
  ([example](docs/report-example.txt)); test object, name, test plan and supplier come from
  selection lists
- **Storage folder chosen beforehand**: readings (`.csv`, German or international format) and
  report (`.txt`) are saved there automatically, the CSV continuously during the measurement;
  copies, a detailed report and the chart can be exported in addition
- Instruments are identified by an ID stored in the instrument – independent of the COM port;
  the ID can be changed in the advanced settings (with automatic backup)
- Continuity and diode test: switch the instrument to the mode and hand it back to the front
  panel (beeper), or watch them in live mode; they are not logged in the measurement plan
- Stop aborts a running reading within fractions of a second
- Built-in help (F1)

![Live mode: virtual front panel per instrument](docs/screenshot-live.png)

![Editing the workspaces: what is shown and which report fields are required](docs/screenshot-settings.png)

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

**Without hardware:** switch on *Demo* in the header (workspace *Expert*), or start with
`./start.sh --simulate` (or `start.bat --simulate`): two simulated multimeters answer like real
ones. `--lang de` / `--lang en` selects the language (it can also be switched in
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

0. **Workspace** – in the header: *Incoming goods*, *QA*, *Development* or *Expert*. It decides
   what is shown and what has to be filled in before a measurement starts.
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
5. **Test profile** – *Load* applies a complete setup, *Save …* stores it; 📥 imports the profiles
   of a package, 📦 in the header (workspace *Expert*) exports or imports the whole setup.
6. **Pause** – *Pause* in the series banner (Ctrl+S) stops after the current step;
   *Continue series …* (Ctrl+O) opens the session file and goes on.

The help window (F1) explains every function in detail.

### Files

| What | Linux | Windows |
|---|---|---|
| CSV and report | storage folder (card *Report*); default `~/.local/share/HPMulti-Tool/measurements` | storage folder; default `%APPDATA%\HPMulti-Tool\measurements` |
| ID backups | `~/.local/share/HPMulti-Tool/calibration_backups` | `%APPDATA%\HPMulti-Tool\calibration_backups` |
| Session of a paused series | next to its CSV, same name with `.json` | next to its CSV, same name with `.json` |
| Test profiles | `~/.local/share/HPMulti-Tool/profiles` | `%APPDATA%\HPMulti-Tool\profiles` |
| Workspaces, selection lists | `~/.local/share/HPMulti-Tool/workspaces.json`, `lists.json` | `%APPDATA%\HPMulti-Tool\workspaces.json`, `lists.json` |
| Backups before a package import | `~/.local/share/HPMulti-Tool/backups` | `%APPDATA%\HPMulti-Tool\backups` |
| Demo measurements | `/tmp/HPMulti-Tool-Demo` | `%TEMP%\HPMulti-Tool-Demo` |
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
| `hpmultitool/workspaces.py` | workspaces: visible parts, report fields, profile required |
| `hpmultitool/choice_lists.py` | selection lists of the card Report |
| `hpmultitool/session.py` | pause and continue a series: session file and checks |
| `hpmultitool/package.py` | export / import package, backup |
| `hpmultitool/demo.py` | demo mode: signal model of the simulated instruments |
| `hpmultitool/device_id.py` | back up and write the instrument ID |
| `hpmultitool/simulator.py` | simulated instrument for tests and `--simulate` |
| `hpmultitool/i18n.py`, `i18n_de.py` | translation (English source texts, German catalogue) |
| `hpmultitool/gui/main_window.py` | main window: assembles the parts, instruments, profiles, export |
| `hpmultitool/gui/measurement_runner.py` | runs a measurement or series and feeds the views |
| `hpmultitool/gui/plan_card.py`, `report_card.py`, `sidebar_cards.py` | sidebar: measurement plan, report, instruments, test profile, export |
| `hpmultitool/gui/results_view.py`, `readings.py`, `loop_banner.py` | readout tiles, chart, table, overview, log, series banner |
| `hpmultitool/gui/live_page.py` | live mode page (virtual front panel) |
| `hpmultitool/gui/device_panel.py`, `advanced_dialog.py` | instrument settings, ID and diagnostics |
| `hpmultitool/gui/workspace_dialog.py`, `lists_dialog.py`, `package_dialog.py`, `demo_dialog.py` | editing workspaces and lists, package import preview, demo signals |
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
