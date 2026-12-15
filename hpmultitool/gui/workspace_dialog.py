"""Dialog "Edit workspaces" (only in the workspace "Expert")."""

from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ..export import PURPOSES
from ..i18n import tr
from ..workspaces import (DEFAULT_FIELDS, FIELD_STATES, OPTIONAL, REPORT_FIELDS, UI_PARTS,
                          Workspace, Workspaces, default_workspace)
from .widgets import DataCombo, FormRow, hint, section_label


class WorkspaceDialog(QDialog):
    """List of workspaces on the left, the settings of the selected one on the right.

    Works on a copy; ``workspaces()`` returns the edited workspaces after OK.
    """

    def __init__(self, workspaces: Workspaces, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Edit workspaces"))
        self.resize(820, 720)
        self._workspaces = workspaces.copy()
        self._current: Workspace | None = None

        root = QHBoxLayout(self)
        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._show_selected)
        left.addWidget(self.list, 1)
        self.add_button = QPushButton(tr("New"))
        self.add_button.setToolTip(tr("New workspace: everything shown, nothing required"))
        self.add_button.clicked.connect(lambda: self._add(None))
        self.copy_button = QPushButton(tr("Copy"))
        self.copy_button.setToolTip(tr("New workspace as a copy of the selected one"))
        self.copy_button.clicked.connect(lambda: self._add(self._current))
        self.delete_button = QPushButton(tr("Delete"))
        self.delete_button.clicked.connect(self._delete)
        for button in (self.add_button, self.copy_button, self.delete_button):
            left.addWidget(button)
        root.addLayout(left, 1)

        right = QVBoxLayout()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.editor = QWidget()
        scroll.setWidget(self.editor)
        right.addWidget(scroll, 1)
        self._build_editor()
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Cancel).setText(tr("Cancel"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        right.addWidget(box)
        root.addLayout(right, 3)

        self._fill_list()
        self.list.setCurrentRow(0)

    # ------------------------------------------------------------------ building
    def _build_editor(self):
        layout = QVBoxLayout(self.editor)
        layout.setContentsMargins(4, 0, 8, 0)
        self.expert_hint = hint(tr("The workspace \"Expert\" always shows everything and asks "
                                   "for nothing. Only here can workspaces and selection lists "
                                   "be edited, test profiles be overwritten or deleted, the "
                                   "instrument ID be changed and the demo mode be switched."))
        layout.addWidget(self.expert_hint)
        self.name = QLineEdit()
        self.name.textEdited.connect(self._name_edited)
        layout.addWidget(FormRow(tr("Name"), self.name))
        self.reset_button = QPushButton(tr("Restore delivered settings"))
        self.reset_button.clicked.connect(self._reset)
        layout.addWidget(self.reset_button)

        layout.addWidget(section_label(tr("Shown")))
        self.parts: dict[str, QCheckBox] = {}
        grid = QGridLayout()
        for index, (key, label) in enumerate(UI_PARTS):
            box = QCheckBox(tr(label))
            self.parts[key] = box
            grid.addWidget(box, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addWidget(hint(tr("Hidden only means not offered: settings from a test profile "
                                 "still apply.")))

        layout.addWidget(section_label(tr("Report fields")))
        grid = QGridLayout()
        grid.addWidget(QLabel(tr("Field")), 0, 0)
        grid.addWidget(QLabel(tr("In this workspace")), 0, 1)
        grid.addWidget(QLabel(tr("Default value")), 0, 2)
        self.states: dict[str, DataCombo] = {}
        self.defaults: dict[str, QWidget] = {}
        for row, (key, label) in enumerate(REPORT_FIELDS, 1):
            grid.addWidget(QLabel(tr(label)), row, 0)
            state = DataCombo()
            state.set_items([(k, tr(text)) for k, text in FIELD_STATES], OPTIONAL)
            self.states[key] = state
            grid.addWidget(state, row, 1)
            if key == "purpose":
                default = DataCombo()
                default.set_items([(k, tr(text)) for k, text in PURPOSES], "")
            elif key in DEFAULT_FIELDS:
                default = QLineEdit()
                default.setPlaceholderText(tr("none"))
            else:
                default = None
            if default is not None:
                self.defaults[key] = default
                grid.addWidget(default, row, 2)
        grid.setColumnStretch(2, 1)
        layout.addLayout(grid)
        layout.addWidget(hint(tr("Required fields must be filled in before a measurement or a "
                                 "live recording starts. Default values are set when the "
                                 "workspace is chosen.")))
        self.profile_required = QCheckBox(tr("A test profile must be loaded before the start"))
        layout.addWidget(self.profile_required)
        layout.addStretch(1)

    # ------------------------------------------------------------------ list
    def workspaces(self) -> Workspaces:
        self._take()
        return self._workspaces

    def _fill_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        for ws in self._workspaces.items:
            self.list.addItem(ws.title())
        self.list.blockSignals(False)

    def _show_selected(self, row: int):
        self._take()
        if not 0 <= row < len(self._workspaces.items):
            return
        ws = self._workspaces.items[row]
        self._current = ws
        self.name.setText(ws.name)
        self.name.setPlaceholderText(ws.title() if ws.builtin else "")
        for key, box in self.parts.items():
            box.setChecked(ws.shows(key))
        for key, combo in self.states.items():
            combo.select_data(ws.state(key))
        for key, widget in self.defaults.items():
            value = ws.default(key)
            if isinstance(widget, DataCombo):
                if not widget.select_data(value):
                    widget.select_data("")
            else:
                widget.setText(value)
        self.profile_required.setChecked(ws.needs_profile())
        editable = not ws.expert
        self.expert_hint.setVisible(ws.expert)
        for widget in [self.name, self.profile_required, *self.parts.values(),
                       *self.states.values(), *self.defaults.values()]:
            widget.setEnabled(editable)
        self.reset_button.setVisible(ws.builtin and editable)
        self.delete_button.setEnabled(not ws.builtin)

    def _take(self):
        """Keep what was edited for the workspace shown."""
        ws = self._current
        if ws is None or ws.expert:
            return
        ws.name = " ".join(self.name.text().split())
        ws.ui = {key: box.isChecked() for key, box in self.parts.items()}
        ws.fields = {key: combo.currentData() for key, combo in self.states.items()}
        defaults = {}
        for key, widget in self.defaults.items():
            value = widget.currentData() if isinstance(widget, DataCombo) else \
                " ".join(widget.text().split())
            if value:
                defaults[key] = value
        ws.defaults = defaults
        ws.profile_required = self.profile_required.isChecked()

    def _name_edited(self, _text):
        row = self.list.currentRow()
        if self._current is not None and row >= 0:
            self._current.name = " ".join(self.name.text().split())
            self.list.item(row).setText(self._current.title())

    # ------------------------------------------------------------------ actions
    def _add(self, source: Workspace | None):
        self._take()
        name = tr("Copy of {name}", name=source.title()) if source is not None \
            else tr("New workspace")
        ws = self._workspaces.add(source, name)
        self._current = None
        self._fill_list()
        self.list.setCurrentRow(self._workspaces.items.index(ws))

    def _delete(self):
        ws = self._current
        if ws is None or ws.builtin:
            return
        row = self._workspaces.items.index(ws)
        self._current = None
        self._workspaces.remove(ws.key)
        self._fill_list()
        self.list.setCurrentRow(max(0, row - 1))

    def _reset(self):
        ws = self._current
        if ws is None or not ws.builtin:
            return
        fresh = default_workspace(ws.key)
        index = self._workspaces.items.index(ws)
        fresh.extra = ws.extra
        self._workspaces.items[index] = fresh
        self._current = None
        self._fill_list()
        self.list.setCurrentRow(index)
