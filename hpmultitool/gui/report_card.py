"""Sidebar card "Report": what, why and by whom, and the folder for CSV and report."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRegularExpression, QSettings
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLineEdit, QPushButton, QToolButton,
                               QWidget)

from ..choice_lists import MODE_REMEMBER, ChoiceLists
from ..demo import demo_output_dir
from ..export import PURPOSES
from ..i18n import localize_number, tr
from ..paths import autosave_dir
from ..workspaces import (DEFAULT_FIELDS, FIELD_LABELS, HIDDEN, INCOMING_FIELDS,
                          REQUIRED)
from .sidebar_cards import open_folder
from .widgets import Card, ChoiceCombo, DataCombo, FormRow, section_label

# fields with a selection list (see choice_lists.LISTS)
LIST_FIELDS = ("test_object", "operator", "test_plan", "supplier")


class ReportCard(Card):
    """Texts for the report and the storage folder.

    Name / department and the folder are kept in the settings; purpose, goal and test plan
    are part of a test profile. Measurement name, test object, supplier, order number, batch,
    note and temperature belong to one measurement only and start empty, so an old value
    cannot slip into a new report.
    """

    def __init__(self, settings: QSettings, lists: ChoiceLists | None = None):
        super().__init__(tr("Report"))
        self._settings = settings
        self._demo = False
        self._running = False
        self._states: dict[str, str] = {}     # field key -> hidden / optional / required
        self._lists_allowed = True
        self.lists = lists if lists is not None else ChoiceLists.load()
        self.title = QLineEdit()
        self.title.setPlaceholderText(tr("e.g. cable reel 196R226 – core symmetry"))
        self.rows = {}      # field key -> FormRow (for the workspace)
        self.rows["title"] = FormRow(tr("Name of the measurement"), self.title)
        self.body.addWidget(self.rows["title"])
        self.purpose = DataCombo()
        self.purpose.set_items([(key, tr(text)) for key, text in PURPOSES], "")
        self.rows["purpose"] = FormRow(tr("Purpose of the measurement"), self.purpose)
        self.body.addWidget(self.rows["purpose"])
        self.goal = QLineEdit()
        self.goal.setPlaceholderText(tr("Which question should be answered?"))
        self.rows["goal"] = FormRow(tr("Goal / question"), self.goal)
        self.body.addWidget(self.rows["goal"])
        self.test_object = ChoiceCombo(tr("optional"))
        self.rows["test_object"] = FormRow(tr("Test object / article"), self.test_object)
        self.body.addWidget(self.rows["test_object"])
        self.test_plan = ChoiceCombo()
        self.rows["test_plan"] = FormRow(tr("Test plan / instruction"), self.test_plan)
        self.body.addWidget(self.rows["test_plan"])

        self.incoming_label = section_label(tr("Incoming inspection / QA"))
        self.body.addWidget(self.incoming_label)
        self.supplier = ChoiceCombo()
        self.rows["supplier"] = FormRow(tr("Supplier"), self.supplier)
        self.body.addWidget(self.rows["supplier"])
        self.order_number = QLineEdit()
        self.order_number.setPlaceholderText(tr("optional"))
        self.batch = QLineEdit()
        self.batch.setPlaceholderText(tr("optional"))
        row = QHBoxLayout()
        self.rows["order_number"] = FormRow(tr("Order / delivery note no."), self.order_number)
        self.rows["batch"] = FormRow(tr("Batch / lot"), self.batch)
        row.addWidget(self.rows["order_number"], 1)
        row.addWidget(self.rows["batch"], 1)
        self.body.addLayout(row)

        self.note = QLineEdit()
        self.note.setPlaceholderText(tr("Why is it measured? (optional)"))
        self.rows["note"] = FormRow(tr("Notes"), self.note)
        self.body.addWidget(self.rows["note"])
        # Ambient temperature: typed in by hand, only written to the report and the CSV.
        self.temperature = QLineEdit()
        self.temperature.setPlaceholderText(tr("optional"))
        self.temperature.setValidator(QRegularExpressionValidator(
            QRegularExpression(r"-?\d{0,2}([.,]\d{0,2})?"), self.temperature))
        self.operator = ChoiceCombo(tr("optional"))
        row = QHBoxLayout()
        self.rows["ambient_temperature"] = FormRow(tr("Ambient temp. (°C)"), self.temperature)
        self.rows["operator"] = FormRow(tr("Name / department"), self.operator)
        row.addWidget(self.rows["ambient_temperature"], 1)
        row.addWidget(self.rows["operator"], 1)
        self.body.addLayout(row)
        self._migrate_operator(str(settings.value("report/operator", "") or "").strip())
        self.show_lists()
        self.operator.setText(str(settings.value("report/operator", "") or ""))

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
        self.lists_button = QPushButton(tr("Edit lists …"))
        self.lists_button.setToolTip(tr("Entries of the selection lists: test objects, names, "
                                        "test plans and suppliers"))
        self.lists_button.clicked.connect(self.edit_lists)
        self.body.addWidget(self.lists_button)
        self._show_folder()

    # ------------------------------------------------------------------ lists
    def _migrate_operator(self, operator: str):
        """Up to v0.1.4 the name was a plain text field: put it into the new list once."""
        if operator and not self.lists.items("operator") and self.lists.remember(
                "operator", operator):
            self._save_lists()

    def _save_lists(self) -> bool:
        try:
            self.lists.save()
            return True
        except OSError:
            return False

    def show_lists(self):
        """Fill the selection fields from the lists; typed or chosen values stay."""
        for key in LIST_FIELDS:
            getattr(self, key).set_choices(self.lists.items(key),
                                           self.lists.mode(key) == MODE_REMEMBER)
            self._mark_placeholder(getattr(self, key), self._states.get(key) == REQUIRED)

    def remember_entries(self) -> bool:
        """Add the typed values of the remembering lists (at the start of a measurement)."""
        changed = False
        for key in LIST_FIELDS:
            changed |= self.lists.remember(key, getattr(self, key).text())
        if changed:
            self.show_lists()
            return self._save_lists()
        return True

    def edit_lists(self):
        if not self._lists_allowed:
            return
        from .lists_dialog import ListsDialog
        dialog = ListsDialog(self.lists, parent=self)
        if dialog.exec():
            self.lists = dialog.lists()
            self.show_lists()
            self._save_lists()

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
        """The texts for a MeasurementRecord (keyword arguments); hidden fields are empty."""
        values = self._values()
        for key, state in self._states.items():
            if state == HIDDEN and key in values:
                values[key] = None if key == "ambient_temperature" else ""
        return values

    def _values(self) -> dict:
        return {"title": self.title.text().strip(),
                "purpose": self.purpose.currentData() or "",
                "goal": self.goal.text().strip(),
                "test_object": self.test_object.text(),
                "test_plan": self.test_plan.text(),
                "supplier": self.supplier.text(),
                "order_number": self.order_number.text().strip(),
                "batch": self.batch.text().strip(),
                "note": self.note.text().strip(),
                "operator": self.operator.text(),
                "ambient_temperature": self.ambient_temperature()}

    def show_record(self, record):
        """The texts of a record (a continued series); the fields are locked while it runs."""
        self.title.setText(record.title)
        if not self.purpose.select_data(record.purpose):
            self.purpose.select_data("")
        for key in ("goal", "test_object", "test_plan", "supplier", "order_number", "batch",
                    "note", "operator"):
            getattr(self, key).setText(getattr(record, key))
        temperature = record.ambient_temperature
        self.temperature.setText("" if temperature is None else
                                 localize_number(f"{temperature:g}"))

    def profile_data(self) -> dict:
        """The part of the card that belongs to a test profile."""
        return {"purpose": self.purpose.currentData() or "",
                "goal": self.goal.text().strip(),
                "test_plan": self.test_plan.text()}

    def apply_profile(self, plan: dict):
        """Purpose, goal and test plan from a test profile (keys missing in old profiles)."""
        if "purpose" in plan and not self.purpose.select_data(str(plan["purpose"] or "")):
            self.purpose.select_data("")
        if "goal" in plan:
            self.goal.setText(str(plan["goal"] or ""))
        if "test_plan" in plan:
            self.test_plan.setText(str(plan["test_plan"] or ""))

    def set_running(self, running: bool):
        self._running = running
        for widget in self.fields():
            widget.setEnabled(not running)
        self.lists_button.setEnabled(not running and self._lists_allowed)
        self.change_button.setEnabled(not running and not self._demo)

    # ------------------------------------------------------------------ workspace
    def apply_workspace(self, workspace, defaults: bool = True):
        """Show, hide and mark the fields as the workspace says; set its default values.

        Required fields get a "*" after the label. Only the workspace "Expert" can edit the
        selection lists.
        """
        self._states = {key: workspace.state(key) for key in self.rows}
        for key, row in self.rows.items():
            state = self._states[key]
            row.setVisible(state != HIDDEN)
            label = tr(FIELD_LABELS[key])
            row.label.setText(label + " *" if state == REQUIRED else label)
            row.label.setToolTip(tr("Required in this workspace") if state == REQUIRED else "")
            self._mark_placeholder(getattr(self, key), state == REQUIRED)
        self.incoming_label.setVisible(any(self._states[key] != HIDDEN
                                           for key in INCOMING_FIELDS))
        self._lists_allowed = workspace.expert
        self.lists_button.setVisible(workspace.expert)
        if defaults:
            if not self.purpose.select_data(workspace.default("purpose")):
                self.purpose.select_data("")
            for key in DEFAULT_FIELDS:
                value = workspace.default(key)
                if key != "purpose" and value:
                    getattr(self, key).setText(value)

    @staticmethod
    def _mark_placeholder(widget, required: bool):
        """"optional" in an empty field would contradict "*": say "required" instead."""
        edit = widget if isinstance(widget, QLineEdit) else (
            widget.lineEdit() if isinstance(widget, ChoiceCombo) and widget.isEditable() else None)
        if edit is None:
            return
        if not edit.property("plain_placeholder"):
            edit.setProperty("plain_placeholder", edit.placeholderText() or " ")
        plain = edit.property("plain_placeholder").strip()
        edit.setPlaceholderText(tr("required") if required and plain in ("", tr("optional"))
                                else plain)

    def missing_required(self) -> list[str]:
        """Labels of the required fields that are empty."""
        values = self._values()
        missing = []
        for key, state in self._states.items():
            value = values.get(key)
            if state == REQUIRED and (value is None or value == ""):
                missing.append(tr(FIELD_LABELS[key]))
        return missing

    def fields(self) -> tuple:
        return (self.title, self.purpose, self.goal, self.test_object, self.test_plan,
                self.supplier, self.order_number, self.batch, self.note, self.temperature,
                self.operator)

    def store(self, settings: QSettings):
        settings.setValue("report/operator", self.operator.text())
