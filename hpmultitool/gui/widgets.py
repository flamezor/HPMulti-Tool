"""Small reusable widgets."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRectF, QRunnable, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractScrollArea, QAbstractSpinBox, QApplication, QComboBox,
                               QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget)

from ..i18n import tr


class WheelGuard(QObject):
    """The mouse wheel scrolls the page and never changes a selection or number field.

    Installed once on the application. Without it, scrolling through the settings
    changes every combo or spin box that passes under the mouse pointer. Values are
    changed by clicking (drop-down list) or with the keyboard.
    """

    def eventFilter(self, obj, event):  # noqa: N802 - Qt naming
        if event.type() == QEvent.Wheel and isinstance(obj, (QComboBox, QAbstractSpinBox)):
            # Scroll the surrounding scroll area instead. Qt does not pass a forwarded wheel
            # event on to parent widgets, so it goes straight to the scroll bar.
            area = obj.parentWidget()
            while area is not None and not isinstance(area, QAbstractScrollArea):
                area = area.parentWidget()
            if area is not None:
                QApplication.sendEvent(area.verticalScrollBar(), event)
            return True
        return False


class Card(QFrame):
    """Rounded surface with an optional title."""

    def __init__(self, title: str = "", subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(16, 14, 16, 16)
        self.outer.setSpacing(10)
        if title:
            head = QLabel(title)
            head.setObjectName("CardTitle")
            self.outer.addWidget(head)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("Muted")
            sub.setWordWrap(True)
            self.outer.addWidget(sub)
        self.body = QVBoxLayout()
        self.body.setSpacing(8)
        self.outer.addLayout(self.body)


def section_label(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setObjectName("SectionLabel")
    return label


def muted(text: str, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Muted")
    label.setWordWrap(wrap)
    return label


def hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Hint")
    label.setWordWrap(True)
    return label


class DataCombo(QComboBox):
    """Combo box whose items carry data; selection by data value."""

    def __init__(self, parent=None):
        super().__init__(parent)
        # Do not let long item texts force the side panels wider.
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(12)
        self.view().setTextElideMode(Qt.ElideNone)

    def set_items(self, items, current=None):
        self.blockSignals(True)
        self.clear()
        for data, text in items:
            self.addItem(text, data)
        self.blockSignals(False)
        if current is not None and not self.select_data(current) and self.count():
            self.setCurrentIndex(0)

    def set_grouped_items(self, groups, current=None):
        """Items under bold, non-selectable headings: groups = [(heading, [(data, text), …])]."""
        self.blockSignals(True)
        self.clear()
        model = self.model()
        for heading, items in groups:
            self.addItem(heading)
            header = model.item(self.count() - 1)
            header.setFlags(Qt.NoItemFlags)     # cannot be selected, skipped by the keyboard
            font = header.font()
            font.setBold(True)
            header.setFont(font)
            for data, text in items:
                self.addItem(text, data)
        self.blockSignals(False)
        if current is None or not self.select_data(current):
            first = next((i for i in range(self.count()) if self.itemData(i) is not None), -1)
            self.setCurrentIndex(first)

    def select_data(self, data) -> bool:
        for index in range(self.count()):
            if self.itemData(index) == data:
                self.setCurrentIndex(index)
                return True
        return False


class ChoiceCombo(QComboBox):
    """Text field with a selection list, used like a QLineEdit (text() / setText()).

    ``editable``: any text can be typed in, the list only offers earlier entries.
    Not editable: only list entries can be chosen; the first entry "–" means empty.
    A value that is not in the list (e.g. from a test profile) is kept and shown anyway.
    """

    EMPTY = "–"

    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self._placeholder = placeholder
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(12)
        self.setInsertPolicy(QComboBox.NoInsert)
        self.view().setTextElideMode(Qt.ElideNone)
        self.set_choices([], True)

    def set_choices(self, items, editable: bool):
        current = self.text()
        self.blockSignals(True)
        self.clear()
        self.setEditable(editable)
        if editable:
            self.lineEdit().setPlaceholderText(self._placeholder)
            self.addItems(list(items))
            if self.completer() is not None:
                self.completer().setCaseSensitivity(Qt.CaseInsensitive)
        else:
            self.addItem(self.EMPTY, "")
            for item in items:
                self.addItem(item, item)
        self.blockSignals(False)
        self.setText(current)

    def text(self) -> str:
        if self.isEditable():
            return self.currentText().strip()
        data = self.currentData()
        return str(data).strip() if data is not None else ""

    def setText(self, text: str):  # noqa: N802 - like QLineEdit
        text = " ".join(str(text or "").split())
        if self.isEditable():
            self.setCurrentIndex(-1)
            self.setEditText(text)
            return
        index = self.findData(text, flags=Qt.MatchFixedString) if text else 0
        if index < 0:
            self.addItem(text, text)
            index = self.count() - 1
        self.setCurrentIndex(index)

    def setCursorPosition(self, position: int):  # noqa: N802 - like QLineEdit
        if self.isEditable():
            self.lineEdit().setCursorPosition(position)


class ValueLabel(QLabel):
    """Large reading display. With ``demo`` the digits are shown in the demo colour and a
    slanted "DEMO" lies across them, so a simulated reading cannot pass for a real one."""

    def __init__(self, text: str = "", demo: bool = False, parent=None):
        super().__init__(text, parent)
        self.demo = demo
        if demo:
            self.setProperty("demo", True)
            self.setToolTip(tr("Demo mode: simulated reading"))

    def paintEvent(self, event):  # noqa: N802 - Qt naming
        super().paintEvent(event)
        if not self.demo:
            return
        # A slanted stamp: left of the (right-aligned) digits where there is room,
        # otherwise across them, more transparent so the digits stay readable.
        margins = self.contentsMargins()
        text_width = min(self.fontMetrics().horizontalAdvance(self.text()),
                         self.width() - margins.left() - margins.right())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(self.palette().color(self.foregroundRole()))
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(10, int(self.height() * 0.42)))
        font.setLetterSpacing(QFont.PercentageSpacing, 125)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        box_w = metrics.horizontalAdvance("DEMO") + metrics.height() * 0.6
        box_h = metrics.height() * 1.05
        free = self.width() - margins.right() - text_width - margins.left()
        if free >= box_w * 1.15:
            center_x = margins.left() + free / 2
            color.setAlpha(200)
        else:
            center_x = self.width() - margins.right() - text_width / 2
            color.setAlpha(90)
        painter.translate(center_x, self.height() / 2)
        painter.rotate(-10)
        box = QRectF(-box_w / 2, -box_h / 2, box_w, box_h)
        painter.setPen(QPen(color, max(2.0, metrics.height() / 12)))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(box, box_h / 6, box_h / 6)
        painter.drawText(box, Qt.AlignCenter, "DEMO")
        painter.end()


class StatusDot(QLabel):
    COLORS = {"idle": "#8b98a5", "ok": "#34d399", "busy": "#fbbf24", "error": "#f87171"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(10, 10)
        self.set_state("idle")

    def set_state(self, state: str):
        self.setStyleSheet(f"background:{self.COLORS.get(state, '#8b98a5')}; border-radius:5px;")


class FormRow(QWidget):
    """Label above a field; hides together with its field."""

    def __init__(self, label: str, field: QWidget, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.label = QLabel(label)
        self.label.setObjectName("Muted")
        self.label.setWordWrap(True)
        layout.addWidget(self.label)
        layout.addWidget(field)
        self.field = field


def hbox(*widgets, spacing=8, stretch_last=False) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    for widget in widgets:
        if widget is None:
            layout.addStretch(1)
        else:
            layout.addWidget(widget)
    return layout


def expanding(widget: QWidget) -> QWidget:
    widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return widget


class TaskSignals(QObject):
    done = Signal(object)
    failed = Signal(str)


class Task(QRunnable):
    """Run a blocking function in the Qt thread pool."""

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.signals = TaskSignals()

    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as error:  # reported to the GUI
            self.signals.failed.emit(str(error) or type(error).__name__)
        else:
            self.signals.done.emit(result)
