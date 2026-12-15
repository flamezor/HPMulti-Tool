"""Sidebar card "Report": what, why and by whom, and the folder for CSV and report."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRegularExpression, QSettings
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QToolButton, QWidget

from ..demo import demo_output_dir
from ..i18n import tr
from ..paths import autosave_dir
from .sidebar_cards import open_folder
from .widgets import Card, FormRow


class ReportCard(Card):
    """Texts for the report and the storage folder.

    Name / department and the folder are kept in the settings; the goal is part of a test
    profile. Measurement name, test object, note and temperature belong to one measurement
    only and start empty, so an old value cannot slip into a new report.
    """

    def __init__(self, settings: QSettings):
        super().__init__(tr("Report"))
        self._settings = settings
        self._demo = False
        self._running = False
        self.title = QLineEdit()
        self.title.setPlaceholderText(tr("e.g. cable reel 196R226 – core symmetry"))
        self.body.addWidget(FormRow(tr("Name of the measurement"), self.title))
        self.test_object = QLineEdit()
        self.test_object.setPlaceholderText(tr("optional"))
        self.body.addWidget(FormRow(tr("Test object"), self.test_object))
        self.goal = QLineEdit()
        self.goal.setPlaceholderText(tr("Which question should be answered?"))
        self.body.addWidget(FormRow(tr("Goal"), self.goal))
        self.note = QLineEdit()
        self.note.setPlaceholderText(tr("Why is it measured? (optional)"))
        self.body.addWidget(FormRow(tr("Notes"), self.note))
        # Ambient temperature: typed in by hand, only written to the report and the CSV.
        self.temperature = QLineEdit()
        self.temperature.setPlaceholderText(tr("optional"))
        self.temperature.setValidator(QRegularExpressionValidator(
            QRegularExpression(r"-?\d{0,2}([.,]\d{0,2})?"), self.temperature))
        self.operator = QLineEdit(str(settings.value("report/operator", "") or ""))
        self.operator.setPlaceholderText(tr("optional"))
        row = QHBoxLayout()
        row.addWidget(FormRow(tr("Ambient temp. (°C)"), self.temperature), 1)
        row.addWidget(FormRow(tr("Name / department"), self.operator), 1)
        self.body.addLayout(row)

        # storage folder: one line with the path, change and open buttons
        self.folder_field = QLineEdit()
        self.folder_field.setReadOnly(True)
        self.change_button = QToolButton()
        self.change_button.setText("…")
        self.change_button.setToolTip(tr("Choose storage folder"))
        self.change_button.clicked.connect(self._choose_folder)
        open_button = QToolButton()
        open_button.setText("📁")
        open_button.setToolTip(tr("Open folder"))
        open_button.clicked.connect(lambda: open_folder(self.folder()))
        folder_row = QWidget()
        layout = QHBoxLayout(folder_row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.folder_field, 1)
        layout.addWidget(self.change_button)
        layout.addWidget(open_button)
        self.body.addWidget(FormRow(tr("Storage folder"), folder_row))
        self._show_folder()

    # ------------------------------------------------------------------ folder
    def folder(self) -> Path:
        """The chosen storage folder; the autosave folder if none was chosen.

        In demo mode a temporary folder, so simulated readings never land among real ones.
        """
        if self._demo:
            return demo_output_dir()
        chosen = str(self._settings.value("report/folder", "") or "")
        return Path(chosen) if chosen else autosave_dir()

    def set_folder(self, path: Path | str | None):
        self._settings.setValue("report/folder", str(path) if path else "")
        self._show_folder()

    def set_demo(self, demo: bool):
        """Demo mode: files go to a temporary folder; the storage folder stays as it is."""
        self._demo = demo
        self.change_button.setEnabled(not demo and not self._running)
        self._show_folder()

    def _show_folder(self):
        path = str(self.folder())
        if self._demo:
            self.folder_field.setText(tr("{path} (demo mode: temporary folder)", path=path))
            self.folder_field.setCursorPosition(0)
            self.folder_field.setToolTip(path + "\n" + tr(
                "In demo mode the readings and reports are saved in this temporary folder, not "
                "in the storage folder. Their names start with DEMO_."))
            return
        chosen = bool(self._settings.value("report/folder", ""))
        self.folder_field.setText(path if chosen else
                                  tr("{path} (autosave folder of the program)", path=path))
        self.folder_field.setCursorPosition(0)
        self.folder_field.setToolTip(path + "\n" + tr(
            "After every measurement the readings (CSV) and the report (TXT) are saved here "
            "automatically."))

    def _choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, tr("Choose storage folder"),
                                                str(self.folder()))
        if path:
            self.set_folder(path)

    # ------------------------------------------------------------------ values
    def ambient_temperature(self) -> float | None:
        """Ambient temperature in °C as typed in; None if empty or incomplete (e.g. "-")."""
        try:
            return float(self.temperature.text().strip().replace(",", "."))
        except ValueError:
            return None

    def values(self) -> dict:
        """The texts for a MeasurementRecord (keyword arguments)."""
        return {"title": self.title.text().strip(),
                "test_object": self.test_object.text().strip(),
                "goal": self.goal.text().strip(),
                "note": self.note.text().strip(),
                "operator": self.operator.text().strip(),
                "ambient_temperature": self.ambient_temperature()}

    def set_running(self, running: bool):
        self._running = running
        for widget in (self.title, self.test_object, self.goal, self.note, self.temperature,
                       self.operator):
            widget.setEnabled(not running)
        self.change_button.setEnabled(not running and not self._demo)

    def store(self, settings: QSettings):
        settings.setValue("report/operator", self.operator.text().strip())
