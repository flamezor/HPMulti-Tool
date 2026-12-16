"""Dialog "Import package": what an import would change, before anything is written."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLabel, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)

from ..i18n import tr
from ..package import NEW, OLDER, SAME, UPDATE, Package, ProfileAction
from .widgets import hint, section_label


def date_text(text: str) -> str:
    """ISO time of the package as "2026-12-16 09:14"; unchanged if it is not one."""
    try:
        return datetime.fromisoformat(text).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return text or "–"


def action_text(action: ProfileAction) -> str:
    if action.kind == NEW:
        return tr("new")
    if action.kind == UPDATE:
        return tr("update: revision {old} → {new}", old=action.local_revision,
                  new=action.revision)
    if action.kind == SAME:
        return tr("already up to date")
    if action.kind == OLDER:
        return tr("not imported: revision {new} is older than {old} here",
                  new=action.revision, old=action.local_revision)
    return tr("conflict")


class PackageDialog(QDialog):
    """Preview of an import; OK imports. ``full``: also workspaces, lists, templates, format."""

    def __init__(self, package: Package, actions: list[ProfileAction], full: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Import package") if full else tr("Import profiles"))
        self.resize(620, 460)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("<b>{file}</b><br>created {date} with version {version}",
                                   file=package.path.name, date=date_text(package.created_at),
                                   version=package.app_version or "–")))
        self.newer_hint = hint(tr("This package comes from a later version of HPMulti-Tool and "
                                  "does not fully match this version: parts of it may not be "
                                  "imported."))
        self.newer_hint.setVisible(package.newer)
        layout.addWidget(self.newer_hint)

        layout.addWidget(section_label(tr("Test profiles")))
        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setHeaderLabels([tr("Profile"), tr("Import")])
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        for action in actions:
            QTreeWidgetItem(self.tree, [action.name, action_text(action)])
        if not actions:
            QTreeWidgetItem(self.tree, [tr("(no profiles in the package)"), ""])
        layout.addWidget(self.tree, 1)

        self.changes = sum(action.kind in (NEW, UPDATE) for action in actions)
        lines = []
        if full:
            if package.workspaces is not None:
                lines.append(tr("Workspaces are replaced by those of the package."))
            if package.lists is not None:
                lines.append(tr("Selection lists are replaced by those of the package."))
            if package.settings is not None:
                lines.append(tr("Object templates and CSV format are replaced by those of the "
                                "package."))
            self.changes += len(lines)
        elif package.has_setup:
            lines.append(tr("Only the test profiles are imported. Workspaces, lists and "
                            "templates are imported only in the workspace \"Expert\"."))
        lines += package.notes
        if lines:
            layout.addWidget(section_label(tr("Hints")))
            for line in lines:
                layout.addWidget(hint("• " + line))
        layout.addWidget(hint(tr("Before the import the current state is saved as a backup "
                                 "(folder \"backups\" in the data folder).")))

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Ok).setText(tr("Import"))
        box.button(QDialogButtonBox.Ok).setEnabled(self.changes > 0)
        box.button(QDialogButtonBox.Cancel).setText(tr("Cancel"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self.button_box = box
        layout.addWidget(box)
