"""Header bar: title, page switch (Measurement | Live), workspace, demo mode, language, help
and theme."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QToolButton, QVBoxLayout

from .. import APP_NAME, __version__
from ..i18n import LANGUAGES, language, tr
from .icon import app_icon
from .widgets import DataCombo

PAGE_MEASUREMENT, PAGE_LIVE = 0, 1


class HeaderBar(QFrame):
    page_requested = Signal(int)
    language_selected = Signal(str)
    theme_toggled = Signal()
    help_requested = Signal()
    demo_toggled = Signal(bool)
    demo_signals_requested = Signal()
    workspace_selected = Signal(str)
    workspaces_edit_requested = Signal()
    package_export_requested = Signal()
    package_import_requested = Signal()

    def __init__(self, demo: bool):
        super().__init__()
        self.setObjectName("Header")
        self._demo = demo
        self._expert = True
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        icon = QLabel()
        icon.setPixmap(app_icon().pixmap(34, 34))
        icon.setStyleSheet("background:transparent;")
        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        subtitle = QLabel(tr("Data acquisition for the HP 34401A · v{version}", version=__version__))
        subtitle.setObjectName("AppSubtitle")
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(title)
        texts.addWidget(subtitle)
        layout.addWidget(icon)
        layout.addLayout(texts)
        layout.addSpacing(24)
        self.page_buttons = []
        for index, text in enumerate((tr("Measurement"), tr("Live"))):
            button = QToolButton()
            button.setObjectName("Segment")
            button.setText(text)
            button.setCheckable(True)
            button.setChecked(index == PAGE_MEASUREMENT)
            button.clicked.connect(lambda _=False, i=index: self.page_requested.emit(i))
            layout.addWidget(button)
            self.page_buttons.append(button)
        layout.addStretch(1)
        # Workspace: what is shown and asked for (incoming goods, QA, development, expert).
        self.workspace_combo = DataCombo()
        self.workspace_combo.setMinimumContentsLength(14)
        self.workspace_combo.setToolTip(tr("Workspace: which parts of the window are shown and "
                                           "which report fields are required"))
        self.workspace_combo.currentIndexChanged.connect(self._workspace_changed)
        layout.addWidget(self.workspace_combo)
        self.workspaces_button = QToolButton()
        self.workspaces_button.setText("✎")
        self.workspaces_button.setToolTip(tr("Edit workspaces …"))
        self.workspaces_button.clicked.connect(self.workspaces_edit_requested)
        layout.addWidget(self.workspaces_button)
        # Package: the setup (profiles, workspaces, lists, templates) for other computers.
        self.package_button = QToolButton()
        self.package_button.setText("📦")
        self.package_button.setToolTip(tr("Package: export or import the setup (profiles, "
                                          "workspaces, lists, templates)"))
        self.package_button.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.package_button)
        self.export_package_action = menu.addAction(tr("Export package …"))
        self.export_package_action.triggered.connect(self.package_export_requested)
        self.import_package_action = menu.addAction(tr("Import package …"))
        self.import_package_action.triggered.connect(self.package_import_requested)
        self.package_button.setMenu(menu)
        layout.addWidget(self.package_button)
        layout.addSpacing(8)
        # Demo mode: simulated instruments with adjustable signals.
        self.demo_signals_button = QToolButton()
        self.demo_signals_button.setText(tr("Demo signals …"))
        self.demo_signals_button.setToolTip(tr("Set what the simulated instruments measure"))
        self.demo_signals_button.clicked.connect(self.demo_signals_requested)
        layout.addWidget(self.demo_signals_button)
        self.demo_button = QToolButton()
        self.demo_button.setObjectName("DemoToggle")
        self.demo_button.setText(tr("Demo"))
        self.demo_button.setCheckable(True)
        self.demo_button.setToolTip(tr("Demo mode: simulated instruments instead of the real "
                                       "ones – for trying out and setting up without hardware"))
        self.demo_button.toggled.connect(self.demo_toggled)
        layout.addWidget(self.demo_button)
        layout.addSpacing(8)
        self.language_combo = DataCombo()
        self.language_combo.setMinimumContentsLength(7)
        self.language_combo.set_items(list(LANGUAGES.items()), language())
        self.language_combo.setToolTip(tr("Language"))
        self.language_combo.currentIndexChanged.connect(
            lambda: self.language_selected.emit(self.language_combo.currentData()))
        layout.addWidget(self.language_combo)
        help_button = QToolButton()
        help_button.setText(tr("? Help"))
        help_button.setToolTip(tr("Help on all functions (F1)"))
        help_button.clicked.connect(self.help_requested)
        layout.addWidget(help_button)
        self.theme_button = QToolButton()
        self.theme_button.setToolTip(tr("Light/dark theme"))
        self.theme_button.clicked.connect(self.theme_toggled)
        layout.addWidget(self.theme_button)

        self.set_demo(demo)

    def set_demo(self, demo: bool):
        """Show the demo state without emitting demo_toggled."""
        self._demo = demo
        self.demo_button.blockSignals(True)
        self.demo_button.setChecked(demo)
        self.demo_button.blockSignals(False)
        self._show_expert_parts()

    def set_workspaces(self, items, current: str):
        """items = [(key, name)]; shows ``current`` without emitting workspace_selected."""
        self.workspace_combo.blockSignals(True)
        self.workspace_combo.set_items(items, current)
        self.workspace_combo.blockSignals(False)

    def set_workspace(self, key: str, expert: bool, live_page: bool):
        """Expert only: workspace editor, package and demo switch. ``live_page``: show the page switch."""
        self.workspace_combo.blockSignals(True)
        self.workspace_combo.select_data(key)
        self.workspace_combo.blockSignals(False)
        self._expert = expert
        for button in self.page_buttons:
            button.setVisible(live_page)
        self._show_expert_parts()

    def _show_expert_parts(self):
        self.workspaces_button.setVisible(self._expert)
        self.package_button.setVisible(self._expert)
        self.demo_button.setVisible(self._expert)
        self.demo_signals_button.setVisible(self._expert and self._demo)

    def _workspace_changed(self):
        key = self.workspace_combo.currentData()
        if key is not None:
            self.workspace_selected.emit(key)

    def show_page(self, index: int):
        """Check the button of the page that is shown."""
        for i, button in enumerate(self.page_buttons):
            button.setChecked(i == index)

    def reset_language(self):
        self.language_combo.select_data(language())

    def set_theme(self, theme: str):
        self.theme_button.setText("☀" if theme == "dark" else "☾")
