"""Dialog "Edit lists": the entries of the selection lists in the card "Report"."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout)

from ..choice_lists import LISTS, MODE_FIXED, ChoiceLists, clean_entries
from ..i18n import tr
from .widgets import DataCombo, FormRow, hint


class ListsDialog(QDialog):
    """Add, rename (double-click), delete and sort the entries of each list.

    Works on a copy; ``lists()`` returns the edited lists after OK.
    """

    def __init__(self, lists: ChoiceLists, current: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Edit lists"))
        self.resize(460, 440)
        self._lists = copy.deepcopy(lists)
        self._key = ""

        layout = QVBoxLayout(self)
        self.choice = DataCombo()
        self.choice.set_items([(key, tr(label)) for key, label, _ in LISTS],
                              current or LISTS[0][0])
        self.choice.currentIndexChanged.connect(self._show_list)
        layout.addWidget(FormRow(tr("List"), self.choice))
        self.mode_hint = hint("")
        layout.addWidget(self.mode_hint)

        row = QHBoxLayout()
        self.entries = QListWidget()
        self.entries.setSelectionMode(QListWidget.ExtendedSelection)
        self.entries.itemChanged.connect(lambda _item: QTimer.singleShot(0, self._tidy))
        row.addWidget(self.entries, 1)
        buttons = QVBoxLayout()
        self.add_button = QPushButton(tr("Add"))
        self.add_button.clicked.connect(self._add)
        self.delete_button = QPushButton(tr("Delete"))
        self.delete_button.clicked.connect(self._delete)
        self.up_button = QPushButton(tr("Up"))
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button = QPushButton(tr("Down"))
        self.down_button.clicked.connect(lambda: self._move(1))
        self.sort_button = QPushButton(tr("Sort A–Z"))
        self.sort_button.clicked.connect(self._sort)
        for button in (self.add_button, self.delete_button, self.up_button, self.down_button,
                       self.sort_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        row.addLayout(buttons)
        layout.addLayout(row, 1)
        layout.addWidget(hint(tr("Double-click an entry to change it.")))

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Cancel).setText(tr("Cancel"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self._show_list()

    # ------------------------------------------------------------------ lists
    def lists(self) -> ChoiceLists:
        self._take_list()
        return self._lists

    def _take_list(self):
        if self._key:
            self._lists.set_items(self._key, self.items())

    def items(self) -> list[str]:
        return [self.entries.item(i).text() for i in range(self.entries.count())]

    def _show_list(self):
        self._take_list()
        self._key = self.choice.currentData()
        self.entries.blockSignals(True)
        self.entries.clear()
        for text in self._lists.items(self._key):
            self._new_item(text)
        self.entries.blockSignals(False)
        if self._lists.mode(self._key) == MODE_FIXED:
            self.mode_hint.setText(tr("Fixed list: in the report card only these entries can be "
                                      "chosen."))
        else:
            self.mode_hint.setText(tr("Any text can be typed in; it is added to this list when "
                                      "a measurement starts. Delete wrong entries here."))

    def _new_item(self, text: str) -> QListWidgetItem:
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemIsEditable)
        self.entries.addItem(item)
        return item

    # ------------------------------------------------------------------ editing
    def _add(self):
        item = self._new_item(tr("New entry"))
        self.entries.setCurrentItem(item)
        self.entries.editItem(item)

    def _delete(self):
        for item in self.entries.selectedItems():
            self.entries.takeItem(self.entries.row(item))

    def _move(self, step: int):
        row = self.entries.currentRow()
        target = row + step
        if row < 0 or not 0 <= target < self.entries.count():
            return
        item = self.entries.takeItem(row)
        self.entries.insertItem(target, item)
        self.entries.setCurrentRow(target)

    def _sort(self):
        self._refill(sorted(self.items(), key=str.casefold))

    def _tidy(self):
        """After renaming: no empty entries and no duplicates."""
        items = self.items()
        cleaned = clean_entries(items)
        if cleaned != items:
            self._refill(cleaned)

    def _refill(self, items):
        self.entries.blockSignals(True)
        self.entries.clear()
        for text in items:
            self._new_item(text)
        self.entries.blockSignals(False)
