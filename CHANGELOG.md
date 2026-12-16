# Changelog

All notable changes to HPMulti-Tool. Versions follow `MAJOR.MINOR.PATCH`; the downloads are on
the [Releases page](https://github.com/flamezor/HPMulti-Tool/releases).

*Deutsche Fassung: [CHANGELOG.de.md](CHANGELOG.de.md)*

## [0.1.5] – not yet released

### Workspaces
- Selection in the header: **Incoming goods**, **QA**, **Development** and **Expert**; the last
  one chosen is remembered, the selection is locked while measuring.
- Per workspace: visible parts of the window, report fields hidden / optional / required with
  default values, and whether a test profile must be loaded before the start.
- A measurement or live recording does not start while required fields are empty or a required
  profile is missing; the message says what is missing.
- Only in *Expert*: editing workspaces (new, copy, delete, restore delivered settings), selection
  lists, overwriting and deleting test profiles, changing the instrument ID, the demo switch.
- The workspace name is written to the reports. File: `workspaces.json`
  (`HPMULTITOOL_WORKSPACES_V1`).

### Report card
- New fields: purpose of the measurement (incoming inspection, QA test, development,
  calibration, other), test plan / instruction, supplier, order / delivery note no., batch / lot.
- Selection lists: test object and name / department remember typed entries, test plan and
  supplier are fixed lists; dialog *Edit lists*. File: `lists.json` (`HPMULTITOOL_LISTS_V1`).
- Unique measurement ID in the compact and the detailed report.
- The new fields are only in the reports; the CSV columns are unchanged.

### Demo mode
- Switch *Demo* in the header, without a restart; `--simulate` starts in demo mode. Simulated
  instruments are called Demo-1 / Demo-2.
- *Demo signals* per instrument: measured quantity and unit, nominal value, noise, drift,
  settling, overload and open input.
- More realistic simulator: range and overload, autorange, resolution and noise depending on
  the integration time.
- Clearly marked: banner and *[DEMO]* in the title, readings in magenta with a DEMO stamp,
  DEMO in charts and PNG files, files named `DEMO_*` in a temporary folder, CSV column *Mode*,
  marking lines in the reports. Files of real measurements are unchanged.

### Pause and continue a measurement series
- *Pause* in the series banner (Ctrl+S): the running step is finished, then the series pauses
  and the instruments are released.
- *Continue series …* (Ctrl+O), also after a restart or a crash: the same instruments (ID,
  model, firmware; the COM port may differ) and the unchanged CSV are required. The series goes
  on in the same CSV file with the same measurement ID.
- Session file next to the CSV (same name, `.json`, `HPMULTITOOL_SESSION_V1`); interruptions
  are recorded there and in the log.

### Packages
- *📦 › Export package …* (Expert): all test profiles, workspaces, selection lists, object
  templates and the CSV format in one zip file (`HPMULTITOOL_PACKAGE_V1`).
- *📦 › Import package …* (Expert) imports everything; 📥 in the card Test profile imports only
  the profiles – in every workspace, e.g. one profile per article number for incoming goods.
- Same profile with a higher revision is updated, the same or an older one is kept; a different
  profile with the same name stops the whole import. A preview shows what happens first.
- Backup of the current state in `backups/` before every import (the newest 10 are kept).
- Packages of a later version are imported as far as possible, with a note.

### Other
- Test profile format **V2**: profile ID and revision, purpose and test plan; V1 profiles are
  still read.
- Help, READMEs and screenshots updated (English and German); this changelog.

## [0.1.4] – 2026-12-14

### Report card
- New card *Report* in the sidebar: name of the measurement, test object, goal, note, ambient
  temperature and name / department.
- Storage folder chosen *before* the measurement; without a choice the autosave folder is used.
- Name / department and storage folder are remembered, the goal is stored in test profiles; all
  other fields start empty. All fields are locked while measuring.

### Automatic report
- At the end of every measurement, series and live recording a compact one-page report (`.txt`)
  is saved next to the CSV, with the same name.
- File names start with the name of the measurement, e.g. `20261214_150126_Shunt-100.csv`.
- If the storage folder is not available, the files go to the autosave folder with a warning.

### Other
- Ambient temperature: typed in by hand, documented only (reports and a last CSV column).
- The former TXT export is now the *Detailed report (TXT)*.
- Help, READMEs and screenshots updated.

## [0.1.3] – 2026-12-03

Everything of 0.1.3-beta.1, plus:

- **Ready-to-run single files** for Windows (`.exe`) and Linux, built with PyInstaller by a
  GitHub workflow and attached to every release; no Python needed.
- The complete help also as Markdown: `docs/HELP.md` / `docs/HILFE.md`.
- New screenshots (English and German); simulator and examples use neutral instrument IDs.
- Help: troubleshooting for the executable and `--simulate`.

## [0.1.3-beta.1] – 2026-11-18

Beta – tested with the simulator only.

### Live mode
- New *Measurement | Live* switch in the header: virtual front panel per instrument with large
  readout; function, range and resolution are applied immediately; null, autozero, high input
  impedance.
- Running min / max / mean, pause, read rate, rolling chart; *↺ Reset* per instrument.
- Recording with autosave; export as CSV / TXT / PNG.

### Measurement uncertainty
- Result x̄ ± u per series: u = t·s(x̄) + h with Student t (68.3 / 95 / 99 %) and the instrument
  error h from the 34401A accuracy tables (24 h / 90 days / 1 year).
- At least 4 readings for a valid result; can be switched off per instrument.

### Measurement series (loop)
- Own object list per instrument; reusable templates for object lists.
- Lists are stored per instrument ID, also in test profiles.

### Other
- Stop takes about 0.3 s instead of waiting for a slow reading.
- Continuity and diode test are front-panel modes.
- The mouse wheel scrolls the settings instead of changing values.

### Removed
- Pt100/Pt1000, tolerance check, moving average, drift, display text.

## [0.1.2] – 2026-11-13

First published version.

- One or several HP / Agilent / Keysight 34401A over RS-232, found automatically; instruments
  identified by the ID stored in the calibration message, which can be changed with an
  automatic backup.
- All measurement functions with their settings, resolution preview.
- Math in the instrument; evaluation on the PC (conversion, value per length, Pt100/Pt1000,
  tolerance check, statistics, drift).
- Continuous measurement and measurement series (loop) over objects, e.g. the cores of a cable;
  measure until stable.
- Test profiles, live chart with time-of-day axis, export as CSV / TXT / PNG, autosave.
- DTR/DSR handshake in software (Linux serial drivers do not pace on DSR).
- English and German user interface, built-in help, simulator, tests.

[0.1.5]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.4...HEAD
[0.1.4]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.3-beta.1...v0.1.3
[0.1.3-beta.1]: https://github.com/flamezor/HPMulti-Tool/compare/v0.1.2...v0.1.3-beta.1
[0.1.2]: https://github.com/flamezor/HPMulti-Tool/releases/tag/v0.1.2
