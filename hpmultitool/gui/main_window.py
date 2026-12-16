"""Main window of HPMulti-Tool.

The window assembles the parts and connects them:

- ``HeaderBar``           title, page switch, demo mode, language, help, theme
- sidebar cards           instruments, test profile, report, measurement plan, export
- settings tabs           one ``DeviceSettingsPanel`` per instrument
- ``ResultsView``         banner, readout tiles, chart, table, overview, log
- ``MeasurementRunner``   runs a measurement or series
- ``LivePage``            live mode

It also owns what concerns several parts: the detected instruments and their
stored settings, loading/saving profiles, exporting and the demo mode (simulated
instruments instead of the real ones, switched in the header).
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings, QThreadPool, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication, QFileDialog, QLabel, QMainWindow, QMessageBox,
                               QScrollArea, QSplitter, QStackedWidget, QTabWidget, QVBoxLayout,
                               QWidget)

from .. import APP_NAME
from .. import simulator
from ..acquisition import set_mode_only
from ..demo import demo_output_dir, load_signals, save_signals
from ..export import (DEMO_FILE_PREFIX, DeviceRecord, LiveCsvWriter, MeasurementRecord,
                      file_part, write_csv, write_report, write_txt)
from ..functions import DeviceConfig, is_loggable, not_loggable_text, validate
from ..i18n import language, tr
from ..instrument import DeviceInfo, discover
from ..paths import autosave_dir
from ..choice_lists import ChoiceLists
from ..package import (apply_package, backup, build_package, conflicts, plan_profiles,
                       read_package)
from ..profiles import assign_configs, save_profile
from ..series import MODE_LOOP, LoopState, TemplateStore, build_loop_steps
from ..session import (STATE_FINISHED, STATE_PAUSED, STATE_RUNNING, check_csv, check_devices,
                       mark_finished, read_session, restore, session_data, session_path,
                       write_session)
from ..workspaces import EXPERT, Workspace, Workspaces
from .advanced_dialog import AdvancedDialog
from .demo_dialog import DemoDialog
from .device_list import DeviceRow
from .device_panel import DeviceSettingsPanel
from .header import PAGE_LIVE, PAGE_MEASUREMENT, HeaderBar
from .help_dialog import HelpDialog
from .icon import app_icon
from .live_page import LivePage
from .measurement_runner import MeasurementRunner
from .plan_card import PlanCard
from .plotting import render_png
from .report_card import ReportCard
from .results_view import ResultsView
from .sidebar_cards import DevicesCard, ExportCard, ProfileCard
from .style import DEVICE_COLORS, THEMES, checkmark_file, stylesheet
from .widgets import Task, hint, section_label

LOG_PREFIX = {"info": "", "warn": "⚠ ", "error": "✖ "}


def safe_name(text: str) -> str:
    """Characters allowed in a file name part."""
    return re.sub(r"[^A-Za-z0-9_-]", "", text)


class MainWindow(QMainWindow):
    language_change_requested = Signal(str)

    def __init__(self, simulate: bool = False, devices: list[DeviceInfo] | None = None):
        """``simulate``: start in demo mode (simulated instruments)."""
        super().__init__()
        self.demo = simulate
        self.demo_signals = load_signals()
        for port, signal in self.demo_signals.items():
            simulator.set_signal(port, signal)
        self.demo_dialog: DemoDialog | None = None
        self.settings = QSettings(APP_NAME, APP_NAME)
        self.workspaces = Workspaces.load()
        key = str(self.settings.value("ui/workspace", EXPERT) or EXPERT)
        self.workspace_key = key if key in self.workspaces.keys() else EXPERT
        self.theme = self.settings.value("ui/theme", "dark")
        self.pool = QThreadPool.globalInstance()
        self._tasks = set()
        self.devices: list[DeviceInfo] = []
        self.panels: dict[str, DeviceSettingsPanel] = {}

        self.setWindowIcon(app_icon())
        self.resize(1600, 960)
        self._build()
        self._show_demo_state()
        self.apply_workspace()
        self.apply_theme(self.theme)
        geometry = self.settings.value("ui/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        if devices is not None:
            QTimer.singleShot(0, lambda: self._devices_found(list(devices)))
        else:
            QTimer.singleShot(150, self.scan_devices)

    # ================================================================ layout
    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.header = HeaderBar(self.demo)
        self.header.demo_toggled.connect(self.set_demo)
        self.header.demo_signals_requested.connect(self.show_demo_dialog)
        self.header.page_requested.connect(self.show_page)
        self.header.language_selected.connect(self._language_selected)
        self.header.theme_toggled.connect(
            lambda: self.apply_theme("light" if self.theme == "dark" else "dark"))
        self.header.help_requested.connect(self.show_help)
        self.header.workspace_selected.connect(self.select_workspace)
        self.header.workspaces_edit_requested.connect(self.edit_workspaces)
        self.header.package_export_requested.connect(self.export_package)
        self.header.package_import_requested.connect(lambda: self.import_package(full=True))
        root.addWidget(self.header)
        self.demo_banner = QLabel(tr("DEMO MODE  ·  simulated instruments – the readings are "
                                     "not real measurements"))
        self.demo_banner.setObjectName("DemoBanner")
        self.demo_banner.setAlignment(Qt.AlignCenter)
        root.addWidget(self.demo_banner)

        self.results = ResultsView(self.theme)
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_sidebar())
        self.settings_area = self._build_settings_area()
        splitter.addWidget(self.settings_area)
        splitter.addWidget(self.results)
        splitter.setSizes([390, 440, 770])
        splitter.setStretchFactor(2, 1)
        wrapper = QWidget()
        lay = QVBoxLayout(wrapper)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.addWidget(splitter)

        self.runner = MeasurementRunner(self.plan_card, self.results, self.device_color, self)
        self.runner.message.connect(self.log_message)
        self.runner.running_changed.connect(self._set_running)
        self.runner.value_received.connect(self._show_last_value)
        self.runner.finished.connect(self.save_report)
        self.runner.finished.connect(self._series_finished)
        self.runner.checkpoint.connect(self.save_session)
        self.runner.paused.connect(self._series_paused)
        self.session_file: Path | None = None     # session file of the running series
        self.session_csv: Path | None = None
        self.session_format = ""
        self.interruptions: list[dict] = []
        self.plan_card.stop_requested.connect(self.runner.stop)

        self.pages = QStackedWidget()
        self.pages.addWidget(wrapper)
        self.live_page = LivePage(self)
        self.live_page.running_changed.connect(self._live_running_changed)
        self.live_page.record_ready.connect(self._live_record_ready)
        self.pages.addWidget(self.live_page)
        root.addWidget(self.pages, 1)
        self.statusBar().showMessage(tr("Ready"))

        for text, key, slot in ((tr("Scan for instruments"), "F5", self.scan_devices),
                                (tr("Help"), "F1", self.show_help),
                                (tr("Pause series"), "Ctrl+S", self.pause_series),
                                (tr("Continue series …"), "Ctrl+O", self.open_session)):
            action = QAction(text, self, shortcut=QKeySequence(key))
            action.triggered.connect(slot)
            self.addAction(action)

    def _build_sidebar(self):
        self.devices_card = DevicesCard(self.settings)
        self.devices_card.scan_requested.connect(self.scan_devices)

        self.profile_card = ProfileCard()
        self.profile_card.save_requested.connect(self.save_profile)
        self.profile_card.load_requested.connect(self.apply_profile)
        self.profile_card.message.connect(self.log_message)
        self.profile_card.import_requested.connect(lambda: self.import_package(full=False))

        self.report_card = ReportCard(self.settings)

        self.plan_card = PlanCard(self.settings)
        self.plan_card.changed.connect(self._update_plan_info)
        self.plan_card.mode_changed.connect(self._loop_mode_changed)
        self.plan_card.start_requested.connect(self.start_measurement)

        self.export_card = ExportCard(self.settings)
        self.export_card.export_requested.connect(self.export)
        self.export_card.chart_requested.connect(self.export_chart)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        scroll.setWidget(inner)
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)
        for card in (self.devices_card, self.profile_card, self.report_card, self.plan_card,
                     self.export_card):
            layout.addWidget(card)
        layout.addStretch(1)
        self.sidebar_scroll = scroll
        self._fit_sidebar()
        return scroll

    def _build_settings_area(self):
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(8)
        layout.addWidget(section_label(tr("Instrument settings")))
        self.settings_tabs = QTabWidget()
        self.settings_tabs.setDocumentMode(True)
        self.settings_tabs.currentChanged.connect(self._tab_changed)
        self.settings_stack = QStackedWidget()
        empty = hint(tr("Once instruments are found, their settings appear here."))
        empty.setAlignment(Qt.AlignTop)
        self.settings_stack.addWidget(empty)
        self.settings_stack.addWidget(self.settings_tabs)
        layout.addWidget(self.settings_stack, 1)
        box.setMinimumWidth(390)
        return box

    def _fit_sidebar(self):
        inner = self.sidebar_scroll.widget()
        inner.adjustSize()
        self.sidebar_scroll.setMinimumWidth(max(350, inner.minimumSizeHint().width() + 14))

    # ================================================================ interface for LivePage
    @property
    def rows(self) -> list[DeviceRow]:
        return self.devices_card.rows

    @property
    def csv_format(self) -> str:
        return self.export_card.csv_format

    @property
    def current_profile(self) -> str:
        return self.profile_card.current

    def busy(self) -> bool:
        """True while a measurement, a series or live mode uses the instruments."""
        live = getattr(self, "live_page", None)
        return self.runner.busy or (live is not None and live.running)

    def selected_devices(self) -> list[tuple[DeviceInfo, DeviceConfig]]:
        return [(row.info, self.panels[row.info.port].config())
                for row in self.devices_card.checked_rows()]

    def device_color(self, info: DeviceInfo) -> str:
        ports = [d.port for d in self.devices]
        index = ports.index(info.port) if info.port in ports else 0
        return DEVICE_COLORS[index % len(DEVICE_COLORS)]

    def log_message(self, text: str, level: str = "info"):
        prefix = LOG_PREFIX.get(level, "")
        self.results.append_log(f"{datetime.now():%H:%M:%S}  {prefix}{text}")
        self.statusBar().showMessage(prefix + text, 8000)

    # ================================================================ theme / language / help
    def apply_theme(self, name: str):
        self.theme = name if name in THEMES else "dark"
        self.settings.setValue("ui/theme", self.theme)
        QApplication.instance().setStyleSheet(stylesheet(self.theme, checkmark_file(self.theme)))
        self.header.set_theme(self.theme)
        self.results.apply_theme(self.theme)
        self.live_page.apply_theme(self.theme)

    def _language_selected(self, code: str):
        if code == language():
            return
        if self.busy():
            QMessageBox.information(self, APP_NAME, tr("The language can be changed after the "
                                                       "measurement."))
            self.header.reset_language()
            return
        self._store_settings()
        self.settings.setValue("ui/language", code)
        self.language_change_requested.emit(code)

    def show_help(self):
        HelpDialog(self).exec()

    # ================================================================ demo mode
    def _show_demo_state(self):
        self.setWindowTitle(f"{APP_NAME}  –  HP 34401A" + ("  [DEMO]" if self.demo else ""))
        self.header.set_demo(self.demo)
        self.demo_banner.setVisible(self.demo)
        self.report_card.set_demo(self.demo)

    def set_demo(self, demo: bool):
        """Switch between real and simulated instruments; scans for instruments again."""
        if demo == self.demo:
            self.header.set_demo(demo)
            return
        if self.busy():
            QMessageBox.information(self, APP_NAME, tr("The demo mode can be switched after the "
                                                       "measurement."))
            self.header.set_demo(self.demo)
            return
        self.store_configs()
        self.demo = demo
        self._show_demo_state()
        if not demo and self.demo_dialog is not None:
            self.demo_dialog.close()
        self.log_message(tr("Demo mode on – simulated instruments, the readings are not real.")
                         if demo else tr("Demo mode off – real instruments."),
                         "warn" if demo else "info")
        self.scan_devices()

    def show_demo_dialog(self):
        if not self.demo:
            return
        labels = {info.port: info.label for info in self.devices if info.simulated}
        if self.demo_dialog is None:
            self.demo_dialog = DemoDialog(self.demo_signals, labels, self)
            self.demo_dialog.signal_changed.connect(self._demo_signal_changed)
        else:
            self.demo_dialog.set_labels(labels)
        self.demo_dialog.show()
        self.demo_dialog.raise_()
        self.demo_dialog.activateWindow()

    def _demo_signal_changed(self, port: str, signal):
        self.demo_signals[port] = signal
        simulator.set_signal(port, signal)
        try:
            save_signals(self.demo_signals)
        except OSError as error:
            self.log_message(tr("Demo signals could not be saved: {error}", error=error), "warn")

    # ================================================================ workspaces
    @property
    def workspace(self) -> Workspace:
        return self.workspaces.get(self.workspace_key)

    def select_workspace(self, key: str):
        if key == self.workspace_key:
            return
        if self.busy():
            QMessageBox.information(self, APP_NAME, tr("The workspace can be changed after the "
                                                       "measurement."))
            self.apply_workspace(defaults=False)
            return
        self.workspace_key = key if key in self.workspaces.keys() else EXPERT
        self.settings.setValue("ui/workspace", self.workspace_key)
        self.apply_workspace()
        self.log_message(tr("Workspace: {name}", name=self.workspace.title()))

    def apply_workspace(self, defaults: bool = True):
        """Show the parts of the window the workspace asks for; ``defaults``: preset fields."""
        ws = self.workspace
        self.header.set_workspaces([(w.key, w.title()) for w in self.workspaces.items], ws.key)
        self.header.set_workspace(ws.key, ws.expert, ws.shows("live_page"))
        if not ws.shows("live_page") and self.pages.currentIndex() == PAGE_LIVE \
                and not self.live_page.running:
            self.show_page(PAGE_MEASUREMENT)
        self.profile_card.setVisible(ws.shows("profile_card"))
        self.profile_card.set_expert(ws.expert)
        self.export_card.setVisible(ws.shows("export_card"))
        self.plan_card.set_parts(ws.shows("loop"), ws.shows("stability"))
        self.settings_area.setVisible(ws.shows("instrument_settings"))
        self.results.set_tabs_visible(ws.shows("tab_table"), ws.shows("tab_overview"),
                                      ws.shows("tab_log"))
        self.report_card.apply_workspace(ws, defaults)
        self._fit_sidebar()

    def workspace_ready(self) -> bool:
        """Required report fields filled and, if the workspace asks for it, a profile loaded."""
        problems = []
        missing = self.report_card.missing_required()
        if missing:
            problems.append(tr("Please fill in the required fields (card Report): {fields}.",
                               fields=", ".join(missing)))
        if self.workspace.needs_profile() and not self.current_profile:
            problems.append(tr("Please load a test profile first (card Test profile)."))
        if problems:
            QMessageBox.information(self, APP_NAME, "\n\n".join(
                [tr("Workspace \"{name}\":", name=self.workspace.title())] + problems))
            return False
        return True

    def record_texts(self) -> dict:
        """Report texts and workspace for a MeasurementRecord (keyword arguments)."""
        return dict(self.report_card.values(), workspace=self.workspace.title())

    def edit_workspaces(self):
        if not self.workspace.expert or self.busy():
            return
        from .workspace_dialog import WorkspaceDialog
        dialog = WorkspaceDialog(self.workspaces, self)
        if not dialog.exec():
            return
        self.workspaces = dialog.workspaces()
        if self.workspace_key not in self.workspaces.keys():   # deleted in the dialog
            self.workspace_key = EXPERT
            self.settings.setValue("ui/workspace", EXPERT)
        try:
            self.workspaces.save()
        except OSError as error:
            QMessageBox.critical(self, APP_NAME, tr("The workspaces could not be saved: {error}",
                                                    error=error))
        self.apply_workspace(defaults=False)

    # ================================================================ pages / live
    def show_page(self, index: int):
        current = self.pages.currentIndex()
        self.header.show_page(index)
        if index == current:
            return
        if index == PAGE_LIVE and self.runner.busy:
            QMessageBox.information(self, APP_NAME, tr("Live mode is available after the "
                                                       "measurement."))
            self.header.show_page(current)
            return
        if index == PAGE_MEASUREMENT and self.live_page.running:
            if QMessageBox.question(self, APP_NAME, tr("Stop live mode?")) != QMessageBox.Yes:
                self.header.show_page(current)
                return
            self.live_page.shutdown()
        self.pages.setCurrentIndex(index)

    def _live_running_changed(self, running: bool):
        self._set_running(running)
        self.plan_card.set_stop_enabled(False)
        if not running:
            self._update_plan_info()  # live changes were taken over into the settings

    def _live_record_ready(self, record):
        self.runner.record = record
        self.results.show_record(record)

    # ================================================================ instruments
    def _run_task(self, fn, done, failed=None):
        task = Task(fn)
        self._tasks.add(task)

        def finish(ok, result):
            self._tasks.discard(task)
            (done if ok else (failed or (lambda e: self.log_message(e, "error"))))(result)

        task.signals.done.connect(lambda r: finish(True, r))
        task.signals.failed.connect(lambda e: finish(False, e))
        self.pool.start(task)

    def scan_devices(self):
        if self.busy():
            return
        self.store_configs()
        self.devices_card.set_scanning(True)
        self.header.demo_button.setEnabled(False)
        self.plan_card.set_start_enabled(False)
        include_all = self.devices_card.all_ports.isChecked()
        self.settings.setValue("scan/all_ports", include_all)
        self.log_message(tr("Scanning serial ports for HP 34401A …"))
        demo = self.demo
        self._run_task(lambda: discover(include_all, demo), self._devices_found,
                       self._scan_failed)

    def _scan_failed(self, error):
        self.devices_card.set_scanning(False)
        self.header.demo_button.setEnabled(True)
        self.log_message(tr("Scan failed: {error}", error=error), "error")
        self._update_start_enabled()

    def _devices_found(self, devices: list[DeviceInfo]):
        self.devices_card.set_scanning(False)
        self.header.demo_button.setEnabled(not self.busy())
        devices.sort(key=lambda d: (d.label, d.port))
        self.devices = devices
        self.panels.clear()
        while self.settings_tabs.count():
            widget = self.settings_tabs.widget(0)
            self.settings_tabs.removeTab(0)
            widget.deleteLater()

        rows = []
        loop = self.plan_card.is_loop()
        for index, info in enumerate(devices):
            row = DeviceRow(info, DEVICE_COLORS[index % len(DEVICE_COLORS)])
            row.selected.connect(self._select_device)
            row.advanced.connect(self.open_advanced)
            row.toggled.connect(self._update_start_enabled)
            row.toggled.connect(self._update_plan_info)
            rows.append(row)
            panel = DeviceSettingsPanel(self._load_config(info))
            panel.set_loop_mode(loop)
            panel.changed.connect(self._update_plan_info)
            panel.changed.connect(self._update_start_enabled)
            panel.apply_mode_requested.connect(lambda i=info: self.apply_mode(i))
            self.panels[info.port] = panel
            self.settings_tabs.addTab(panel, info.label)
            self._log_found(info)
        self.devices_card.set_rows(rows)

        labels = [d.label for d in devices]
        if len(set(labels)) != len(labels):
            self.log_message(tr("Several instruments have the same ID – to measure "
                                "simultaneously, please assign unique IDs under ⚙."), "warn")
        self.settings_stack.setCurrentIndex(1 if devices else 0)
        if not devices:
            self.log_message(tr("No HP 34401A found."), "warn")
        else:
            self.log_message(tr("{n} instrument(s) ready.", n=len(devices)))
        self._select_device(devices[0] if devices else None)
        self._fit_sidebar()
        self._update_start_enabled()
        self._update_plan_info()

    def _log_found(self, info: DeviceInfo):
        text = f"{info.label} – {info.port}"
        if info.usb_serial:
            text += f" (USB {info.usb_serial})"
        self.log_message(tr("Found: {device}", device=text))
        if not (info.calibration_message or "").strip():
            self.log_message(tr("{port}: no ID stored. Please assign a unique ID under ⚙.",
                                port=info.port), "warn")
        if info.terminals.startswith("REAR"):
            self.log_message(tr("{device}: inputs switched to the REAR panel.",
                                device=info.label), "warn")

    def _select_device(self, info):
        for index, row in enumerate(self.rows):
            row.set_selected(row.info is info)
            if row.info is info:
                self.settings_tabs.setCurrentIndex(index)

    def _tab_changed(self, index):
        for i, row in enumerate(self.rows):
            row.set_selected(i == index)

    def _show_last_value(self, info: DeviceInfo, value: float):
        panel = self.panels.get(info.port)
        if panel is not None:
            panel.set_last_value(value)

    def open_advanced(self, info: DeviceInfo):
        if self.busy():
            QMessageBox.information(self, APP_NAME, tr("Not available during a measurement."))
            return
        others = [d.label for d in self.devices if d is not info]
        old_key = self._config_key(info)
        config = self.panels[info.port].config() if info.port in self.panels else None
        dialog = AdvancedDialog(info, others, self, id_allowed=self.workspace.expert)

        def id_changed(changed: DeviceInfo):
            if config is not None:
                self.settings.setValue(self._config_key(changed), json.dumps(config.to_dict()))
                self.settings.remove(old_key)
            for i, row in enumerate(self.rows):
                if row.info is changed:
                    row.refresh()
                    self.settings_tabs.setTabText(i, changed.label)
            self.log_message(tr("ID on {port} is now {id!r}.", port=changed.port,
                                id=changed.label))

        dialog.id_changed.connect(id_changed)
        dialog.exec()

    def apply_mode(self, info: DeviceInfo):
        """Switch the instrument into a mode without data logging (e.g. continuity)."""
        if self.busy():
            return
        panel = self.panels[info.port]
        config = panel.config()
        problems = validate(config)
        if problems:
            QMessageBox.warning(self, APP_NAME, "\n".join(problems))
            return
        name = tr(config.func.label)
        self.log_message(tr("Switching {device} to \"{function}\" …", device=info.label,
                            function=name))
        panel.set_busy(True)

        def done(_):
            panel.set_busy(False)
            self.log_message(tr("{device} is in \"{function}\" mode – the front panel is active "
                                "again.", device=info.label, function=name))

        def failed(error):
            panel.set_busy(False)
            self.log_message(f"{info.label}: {error}", "error")
            QMessageBox.critical(self, APP_NAME, f"{info.label}: {error}")

        self._run_task(lambda: set_mode_only(info, config), done, failed)

    # ================================================================ stored settings
    def _config_key(self, info: DeviceInfo) -> str:
        key = re.sub(r"[^A-Za-z0-9_.-]", "_", info.label.strip() or info.port)
        return f"devices/{key}"

    def _load_config(self, info: DeviceInfo) -> DeviceConfig:
        raw = self.settings.value(self._config_key(info))
        if raw:
            try:
                return DeviceConfig.from_dict(json.loads(raw))
            except (ValueError, TypeError):
                pass
        return DeviceConfig()

    def store_configs(self):
        for info in self.devices:
            panel = self.panels.get(info.port)
            if panel is not None:
                self.settings.setValue(self._config_key(info), json.dumps(panel.config().to_dict()))

    def _store_settings(self):
        self.store_configs()
        self.plan_card.store(self.settings)
        self.report_card.store(self.settings)
        self.settings.setValue("export/csv_format", self.csv_format)

    # ================================================================ plan
    def _loop_mode_changed(self, loop: bool):
        for panel in self.panels.values():
            panel.set_loop_mode(loop)

    def _update_start_enabled(self):
        selected = self.selected_devices()
        self.plan_card.set_start_enabled(
            not self.runner.busy and bool(selected)
            and all(is_loggable(config) for _, config in selected))

    def _update_plan_info(self):
        selected = self.selected_devices()
        self.plan_card.set_devices([info.label for info, _ in selected])
        self.plan_card.update_info([config for _, config in selected])

    def _set_running(self, running: bool):
        self.plan_card.set_running(running)
        self.report_card.set_running(running)
        self.devices_card.set_running(running)
        self.profile_card.set_running(running)
        for panel in self.panels.values():
            panel.set_busy(running)
        self.export_card.format_combo.setEnabled(not running)
        self.header.language_combo.setEnabled(not running)
        self.header.demo_button.setEnabled(not running)
        self.header.workspace_combo.setEnabled(not running)
        self.header.workspaces_button.setEnabled(not running)
        self.header.package_button.setEnabled(not running)
        record = self.runner.record
        self.export_card.set_exports_enabled(not running and record is not None and any(
            rec.readings for rec in record.devices))
        if not running:
            self._update_start_enabled()

    # ================================================================ measurement
    def start_measurement(self):
        selected = self.selected_devices()
        if not selected or self.busy():
            return
        for info, config in selected:
            problems = validate(config)
            if problems:
                QMessageBox.warning(self, APP_NAME, f"{info.label}: " + " ".join(problems))
                return
        labels = [info.label for info, _ in selected]
        if len(set(labels)) != len(labels):
            QMessageBox.warning(self, APP_NAME, tr(
                "Two selected instruments have the same ID. Please assign unique IDs in the "
                "advanced settings."))
            return
        blocked = not_loggable_text([config for _, config in selected])
        if blocked:
            QMessageBox.information(self, APP_NAME, blocked.lstrip("⚠ "))
            return
        if not self.workspace_ready():
            return
        plan = self.plan_card.plan()
        if plan.stability is not None and plan.duration == 0:
            QMessageBox.warning(self, APP_NAME, tr("\"Measure until stable\" needs a maximum "
                                                   "duration (not \"1 reading\")."))
            return
        loop = self.plan_card.is_loop()
        if loop:
            self.plan_card.set_devices([info.label for info, _ in selected])
            steps = build_loop_steps(selected, self.plan_card.object_lists())
            if not steps:
                QMessageBox.warning(self, APP_NAME, tr("The object list of the series is empty."))
                return
        else:
            steps = [selected]
        self._store_settings()
        self.remember_report_entries()

        record = MeasurementRecord([], plan.interval, plan.duration, loop=loop,
                                   profile=self.current_profile, stability=plan.stability,
                                   demo=any(info.simulated for info, _ in selected),
                                   **self.record_texts())
        record.devices = [DeviceRecord(i, c) for i, c in steps[0]]  # for the CSV columns
        writer = self.open_csv_writer(record, [info.label for info, _ in selected])
        record.devices = []
        loop_state = (LoopState(steps, self.plan_card.advance.currentData(),
                                self.plan_card.pause.value()) if loop else None)
        self.session_file = session_path(writer.path) if loop and writer is not None else None
        self.session_csv = writer.path if writer is not None else None
        self.session_format = writer.format if writer is not None else ""
        self.interruptions = []
        self.runner.start(steps, plan, record, writer, loop_state)

    def remember_report_entries(self):
        """Typed test objects and names go into their selection lists."""
        if not self.report_card.remember_entries():
            self.log_message(tr("The selection lists could not be saved."), "warn")

    def file_stem(self, record: MeasurementRecord, ids: list[str], live: bool = False) -> str:
        """File name without extension: time stamp and measurement name (else the IDs).

        Files of a demo measurement start with DEMO_.
        """
        stamp = (record.started_at or datetime.now()).strftime("%Y%m%d_%H%M%S")
        name = file_part(record.title) or "-".join(
            dict.fromkeys(safe_name(i) or "dev" for i in ids))
        stem = f"{stamp}_live_{name}" if live else f"{stamp}_{name}"
        return DEMO_FILE_PREFIX + stem if record.demo else stem

    def open_csv_writer(self, record: MeasurementRecord, ids: list[str],
                        live: bool = False) -> LiveCsvWriter | None:
        """Create the continuously written CSV in the storage folder.

        If the folder cannot be used (e.g. a network drive is gone), the autosave folder of
        the program is used instead, so no readings are lost. None if both fail.
        """
        stem = self.file_stem(record, ids, live)
        folder = self.report_card.folder()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            return LiveCsvWriter(folder / f"{stem}.csv", record, self.csv_format)
        except OSError as error:
            if folder == autosave_dir():
                self.log_message(tr("Autosave not possible: {error}", error=error), "warn")
                return None
            self.log_message(tr("Storage folder not available ({error}) – saving to the "
                                "autosave folder instead.", error=error), "warn")
        try:
            return LiveCsvWriter(autosave_dir() / f"{stem}.csv", record, self.csv_format)
        except OSError as error:
            self.log_message(tr("Autosave not possible: {error}", error=error), "warn")
            return None

    def save_report(self, record: MeasurementRecord, csv_path: Path | None):
        """Write the report next to the CSV when a measurement or recording has ended."""
        if csv_path is not None:
            path = Path(csv_path).with_suffix(".txt")
        else:
            ids = [rec.info.label for rec in record.devices]
            folder = demo_output_dir() if record.demo else autosave_dir()
            path = folder / f"{self.file_stem(record, ids, record.live)}.txt"
        try:
            write_report(record, path, Path(csv_path).name if csv_path is not None else "")
        except OSError as error:
            self.log_message(tr("Report could not be saved: {error}", error=error), "error")
            return
        if csv_path is not None:
            self.log_message(tr("Saved: {csv} and {report} in {folder}",
                                csv=Path(csv_path).name, report=path.name, folder=path.parent))
        else:
            self.log_message(tr("Report saved: {path}", path=path))

    # ================================================================ pause / continue
    def save_session(self, state: str = STATE_RUNNING) -> bool:
        """Write the session file of the running series (start, every step, pause)."""
        runner = self.runner
        if self.session_file is None or runner.loop is None or self.session_csv is None:
            return False
        try:
            write_session(self.session_file, session_data(
                runner.record, runner.plan, runner.loop, self.session_csv, self.session_format,
                state, self.interruptions))
            return True
        except OSError as error:
            self.log_message(tr("Session could not be saved: {error}", error=error), "warn")
            return False

    def pause_series(self):
        if self.runner.loop is None:
            QMessageBox.information(self, APP_NAME, tr("Only a running measurement series can "
                                                       "be paused."))
            return
        if self.session_file is None:
            QMessageBox.information(self, APP_NAME, tr("The series cannot be paused: its CSV "
                                                       "file could not be created."))
            return
        self.runner.pause()

    def _series_paused(self, record):
        self.interruptions.append({"paused_at": datetime.now().astimezone().isoformat(
            timespec="seconds"), "continued_at": None})
        if self.save_session(STATE_PAUSED):
            self.log_message(tr("Session saved: {path} – continue with Ctrl+O, also after a "
                                "restart.", path=self.session_file))
        self.session_file = None

    def _series_finished(self, record, csv_path):
        if self.session_file is None:
            return
        try:
            mark_finished(self.session_file)
        except (OSError, ValueError) as error:
            self.log_message(tr("Session could not be saved: {error}", error=error), "warn")
        self.session_file = None

    def open_session(self, path: Path | str | None = None) -> bool:
        """Continue a paused (or crashed) series from its session file."""
        if self.busy():
            QMessageBox.information(self, APP_NAME, tr("Not available during a measurement."))
            return False
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, tr("Continue series"),
                                                  str(self.report_card.folder()),
                                                  tr("Session files (*.json)"))
            if not path:
                return False
        path = Path(path)

        def refuse(problems: list[str]) -> bool:
            QMessageBox.warning(self, APP_NAME, "\n\n".join(
                [tr("The series cannot be continued:")] + problems))
            return False

        try:
            data = read_session(path)
        except ValueError as error:
            return refuse([str(error)])
        if data.get("state") == STATE_FINISHED:
            return refuse([tr("This series has already been finished.")])
        if bool(data.get("demo")) != self.demo:
            return refuse([tr("A demo series can only be continued in demo mode, a real one "
                              "only with real instruments.")])
        devices, problems = check_devices(data, self.devices)
        csv_path, csv_problems = check_csv(data, path.parent)
        if problems or csv_problems:
            return refuse(problems + csv_problems)
        try:
            record, plan, loop = restore(data, devices)
        except (KeyError, TypeError, ValueError) as error:
            return refuse([tr("The file cannot be read: {error}", error=error)])
        if loop.index >= loop.total:
            return refuse([tr("This series has no steps left.")])
        fmt = str(data["csv"].get("format") or self.csv_format)
        try:
            writer = LiveCsvWriter(csv_path, record, fmt, append=True)
        except (OSError, KeyError) as error:
            return refuse([str(error)])

        now = datetime.now().astimezone().isoformat(timespec="seconds")
        self.interruptions = list(data.get("interruptions") or [])
        if self.interruptions and not self.interruptions[-1].get("continued_at"):
            self.interruptions[-1]["continued_at"] = now
        else:   # not paused properly (e.g. a crash): from the last save on
            self.interruptions.append({"paused_at": data.get("saved_at"), "continued_at": now,
                                       "unplanned": True})
        self.session_file, self.session_csv, self.session_format = path, csv_path, fmt
        self.report_card.show_record(record)
        self.profile_card.set_current(record.profile)
        stability = plan.stability
        self.plan_card.apply_profile({   # show the plan of the series (locked while it runs)
            "mode": MODE_LOOP, "duration": plan.duration, "interval": plan.interval,
            "stability": {"on": stability is not None,
                          "window": stability.window if stability else 10,
                          "limit": stability.limit if stability else 0.01,
                          "relative": stability.relative if stability else True}})
        self.results.clear_results()
        self.results.show_record(record)
        self.log_message(tr("Series \"{name}\" continued from {path}.",
                            name=record.title or record.measurement_id, path=path.name))
        self.runner.resume(plan, record, writer, loop)
        return True

    # ================================================================ test profiles
    def save_profile(self):
        if not self.rows:
            QMessageBox.information(self, APP_NAME, tr("Scan for instruments first."))
            return
        name = self.profile_card.ask_name()
        if name is None:
            return
        plan = self.plan_card.profile_data()
        plan["csv_format"] = self.csv_format
        plan.update(self.report_card.profile_data())    # purpose, goal, test plan
        devices = [{"id": row.info.label, "use": row.use.isChecked(),
                    "config": self.panels[row.info.port].config().to_dict()} for row in self.rows]
        try:
            save_profile(name, plan, devices)
        except OSError as error:
            QMessageBox.critical(self, APP_NAME, str(error))
            return
        self.profile_card.saved(name)

    def apply_profile(self, profile: dict):
        if self.busy():
            return
        plan = profile["plan"]
        self.plan_card.apply_profile(plan)
        if plan.get("csv_format"):
            self.export_card.select_format(plan["csv_format"])
        self.report_card.apply_profile(plan)

        mapping = assign_configs(profile["devices"], [row.info.label for row in self.rows])
        for row in self.rows:
            entry = mapping.get(row.info.label)
            if entry is None:
                row.use.setChecked(False)
                continue
            self.panels[row.info.port].set_config(entry["config"])
            row.use.setChecked(entry["use"])
            source = entry["id"]
            if source and source != row.info.label:
                self.log_message(tr("Profile: settings of {source} applied to {device}.",
                                    source=source, device=row.info.label))
        if len(profile["devices"]) > len(self.rows):
            self.log_message(tr("Profile contains more instruments than are connected."), "warn")
        self.profile_card.set_current(str(profile.get("name", "")))
        self._loop_mode_changed(self.plan_card.is_loop())
        self._update_plan_info()
        self._update_start_enabled()
        self.log_message(tr("Test profile \"{name}\" loaded.", name=self.current_profile))

    # ================================================================ package
    def package_settings(self) -> dict:
        """The settings a package carries besides files: object templates and CSV format."""
        return {"loop_templates": self.plan_card.templates.to_dict(),
                "csv_format": self.csv_format}

    def export_package(self):
        """Workspace "Expert": save profiles, workspaces, lists and templates as a package."""
        if not self.workspace.expert or self.busy():
            return
        stamp = datetime.now().strftime("%Y%m%d")
        path = self._save_path(tr("Export package"), f"HPMulti_package_{stamp}.zip",
                               tr("HPMulti-Tool package (*.zip)"), ".zip")
        if path is None:
            return
        try:
            build_package(Path(path), self.package_settings(), self.workspaces,
                          self.report_card.lists)
        except OSError as error:
            QMessageBox.critical(self, APP_NAME, tr("Export failed: {error}", error=error))
            return
        self._exported(path)

    def import_package(self, full: bool, path: Path | str | None = None) -> bool:
        """Import a package. ``full`` (workspace "Expert" only): everything, otherwise only
        the test profiles. Shows what changes first; True if something was imported."""
        if self.busy() or (full and not self.workspace.expert):
            return False
        if path is None:
            folder = self.settings.value("export/folder", str(Path.home()))
            path, _ = QFileDialog.getOpenFileName(
                self, tr("Import package") if full else tr("Import profiles"), str(folder),
                tr("HPMulti-Tool package (*.zip)"))
            if not path:
                return False
        path = Path(path)
        try:
            package = read_package(path)
        except ValueError as error:
            return self._import_failed(str(error))
        actions = plan_profiles(package)
        clashes = conflicts(actions)
        if clashes:
            return self._import_failed(tr(
                "These profiles exist here under the same name but are different profiles: "
                "{names}.\n\nNothing of the package was imported. Rename or delete the profile "
                "(workspace \"Expert\") and import again.",
                names=", ".join(f"\"{action.name}\"" for action in clashes)))
        from .package_dialog import PackageDialog
        if not PackageDialog(package, actions, full, self).exec():
            return False
        try:
            saved = backup(self.package_settings())
            written = apply_package(package, actions, full)
        except (OSError, ValueError) as error:
            return self._import_failed(tr("Import failed: {error}", error=error))
        self.log_message(tr("Backup of the previous state: {path}", path=saved))
        if full:
            self._apply_imported_setup(package)
        self.profile_card.refresh()
        current = self.current_profile
        if current in written:
            self.profile_card.set_current("")
            self.log_message(tr("Test profile \"{name}\" was updated – please load it again.",
                                name=current), "warn")
        self.log_message(tr("Package {file} imported: {count} profiles new or updated.",
                            file=path.name, count=len(written)))
        if package.newer:
            self.log_message(tr("The package comes from a later version – parts of it were "
                                "not imported."), "warn")
        for note in package.notes:
            self.log_message(note, "warn")
        return True

    def _apply_imported_setup(self, package):
        """After a full import: use the workspaces, lists, templates and format just written."""
        self.workspaces = Workspaces.load()
        if self.workspace_key not in self.workspaces.keys():
            self.workspace_key = EXPERT
            self.settings.setValue("ui/workspace", EXPERT)
        self.report_card.lists = ChoiceLists.load()
        self.report_card.show_lists()
        if package.settings is not None:
            self.plan_card.templates = TemplateStore.from_dict(package.settings["loop_templates"])
            self.plan_card._store_templates()
            self.plan_card._fill_templates()
            if package.settings["csv_format"]:
                self.export_card.select_format(package.settings["csv_format"])
                self.settings.setValue("export/csv_format", self.csv_format)
        self.apply_workspace(defaults=False)

    def _import_failed(self, text: str) -> bool:
        """Error message; the loaded profile is unloaded, its values have to be set again."""
        QMessageBox.critical(self, APP_NAME, text)
        if self.current_profile:
            self.log_message(tr("Test profile \"{name}\" unloaded – please load a profile "
                                "again.", name=self.current_profile), "warn")
        self.profile_card.set_current("")
        self.profile_card.refresh()
        self.log_message(text.replace("\n\n", " "), "error")
        return False

    # ================================================================ export
    def _save_path(self, title: str, file_name: str, file_filter: str, suffix: str) -> str | None:
        folder = self.settings.value("export/folder", str(Path.home()))
        path, _ = QFileDialog.getSaveFileName(self, title, str(Path(folder) / file_name),
                                              file_filter)
        if not path:
            return None
        if not path.lower().endswith(suffix):
            path += suffix
        return path

    def _exported(self, path: str):
        self.settings.setValue("export/folder", str(Path(path).parent))
        self.log_message(tr("Exported: {path}", path=path))

    def export_chart(self, widget=None):
        widget = widget or self.results.plot_widget
        if widget is self.results.plot_widget and not self.results.has_chart:
            return
        record = self.runner.record
        started = record.started_at if record is not None else None
        stamp = (started or datetime.now()).strftime("%Y%m%d_%H%M%S")
        path = self._save_path(tr("Save chart"), f"HPMulti_{stamp}_chart.png",
                               tr("PNG image (*.png)"), ".png")
        if path is None:
            return
        if not render_png(widget, path, self.theme):
            QMessageBox.critical(self, APP_NAME, tr("Export failed: {error}", error=path))
            return
        self._exported(path)

    def export(self, kind: str):
        record = self.runner.record
        if record is None:
            return
        stem = self.file_stem(record, [rec.info.label for rec in record.devices], record.live)
        if kind == "txt":
            stem += "_" + file_part(tr("details"))
        file_filter = tr("CSV file (*.csv)") if kind == "csv" else tr("Text file (*.txt)")
        path = self._save_path(tr("Export readings"), f"{stem}.{kind}", file_filter, f".{kind}")
        if path is None:
            return
        try:
            if kind == "csv":
                write_csv(record, Path(path), self.csv_format)
            else:
                write_txt(record, Path(path))
        except OSError as error:
            QMessageBox.critical(self, APP_NAME, tr("Export failed: {error}", error=error))
            return
        self.settings.setValue("export/csv_format", self.csv_format)
        self._exported(path)

    # ================================================================ close
    def shutdown(self) -> bool:
        """Stop running work and save settings. False if the user cancelled."""
        if self.live_page.running:
            if self.live_page.recording and QMessageBox.question(
                    self, APP_NAME, tr("A live recording is running. Stop it and quit?")) \
                    != QMessageBox.Yes:
                return False
            self.live_page.shutdown()
        if self.runner.busy:
            if QMessageBox.question(self, APP_NAME, tr("A measurement is running. Stop and "
                                                       "quit?")) != QMessageBox.Yes:
                return False
            self.runner.shutdown()
        if self.demo_dialog is not None:
            self.demo_dialog.close()
        self._store_settings()
        self.settings.setValue("ui/geometry", self.saveGeometry())
        return True

    def closeEvent(self, event):  # noqa: N802 - Qt naming
        if not self.shutdown():
            event.ignore()
            return
        super().closeEvent(event)
