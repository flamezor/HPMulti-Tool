"""Header bar: title, page switch (Measurement | Live), demo mode, language, help and theme."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout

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

    def __init__(self, demo: bool):
        super().__init__()
        self.setObjectName("Header")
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
        self.demo_button.blockSignals(True)
        self.demo_button.setChecked(demo)
        self.demo_button.blockSignals(False)
        self.demo_signals_button.setVisible(demo)

    def show_page(self, index: int):
        """Check the button of the page that is shown."""
        for i, button in enumerate(self.page_buttons):
            button.setChecked(i == index)

    def reset_language(self):
        self.language_combo.select_data(language())

    def set_theme(self, theme: str):
        self.theme_button.setText("☀" if theme == "dark" else "☾")
