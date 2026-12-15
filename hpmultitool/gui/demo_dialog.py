"""Dialog "Demo signals": what the simulated instruments see at their inputs.

One tab per simulated instrument. Every change takes effect at once, also during a
running measurement or in live mode, so e.g. "measure until stable" can be tried out by
changing the settling.
"""

from __future__ import annotations

import re

from PySide6.QtCore import Signal
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout,
                               QPushButton, QTabWidget, QVBoxLayout, QWidget)

from ..demo import CASE_NORMAL, CASES, DEFAULT_SIGNALS, UNITS, DemoSignal, base_unit
from ..functions import FUNCTION_GROUPS, FUNCTIONS
from ..i18n import localize_number, tr
from .widgets import DataCombo, FormRow, hint

LIMIT = 1e12


_NUMBER = re.compile(r"^-?\d*([.,]\d*)?$")


class NumberField(QDoubleSpinBox):
    """Number without trailing zeros (5.00213 instead of 5.0021300); "," or "." as decimal."""

    def _plain(self, text: str) -> str:
        suffix = self.suffix()
        if suffix and text.endswith(suffix):
            text = text[:-len(suffix)]
        return text.strip()

    def textFromValue(self, value: float) -> str:  # noqa: N802 - Qt naming
        text = f"{value:.{self.decimals()}f}".rstrip("0").rstrip(".")
        return localize_number("0" if text in ("", "-0") else text)

    def valueFromText(self, text: str) -> float:  # noqa: N802
        try:
            return float(self._plain(text).replace(",", "."))
        except ValueError:
            return self.value()

    def validate(self, text: str, pos: int):
        plain = self._plain(text)
        if not _NUMBER.match(plain):
            return QValidator.Invalid, text, pos
        try:
            float(plain.replace(",", "."))
        except ValueError:
            return QValidator.Intermediate, text, pos
        return QValidator.Acceptable, text, pos


def _number_field(minimum: float = -LIMIT) -> QDoubleSpinBox:
    field = NumberField()
    field.setDecimals(7)
    field.setRange(minimum, LIMIT)
    field.setButtonSymbols(QDoubleSpinBox.NoButtons)
    field.setProperty("plain", True)
    field.setKeyboardTracking(False)   # apply when a value is complete, not after every digit
    return field


class SignalEditor(QWidget):
    """The signal of one simulated instrument."""

    changed = Signal(object)   # DemoSignal

    def __init__(self, signal: DemoSignal):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        self.function = DataCombo()
        self.function.set_grouped_items(
            [(tr(heading), [(key, tr(FUNCTIONS[key].label)) for key in keys])
             for heading, keys in FUNCTION_GROUPS], signal.function)
        self.unit = DataCombo()
        self.unit.setMinimumContentsLength(4)
        row = QHBoxLayout()
        row.addWidget(FormRow(tr("Measured quantity"), self.function), 3)
        row.addWidget(FormRow(tr("Unit"), self.unit), 1)
        layout.addLayout(row)

        self.nominal = _number_field()
        self.noise = _number_field(0.0)
        row = QHBoxLayout()
        row.addWidget(FormRow(tr("Nominal value"), self.nominal), 1)
        row.addWidget(FormRow(tr("Noise (standard deviation)"), self.noise), 1)
        layout.addLayout(row)

        self.drift = _number_field()
        self.case = DataCombo()
        self.case.set_items([(key, tr(text)) for key, text in CASES], signal.case)
        row = QHBoxLayout()
        row.addWidget(FormRow(tr("Drift per minute"), self.drift), 1)
        row.addWidget(FormRow(tr("Case"), self.case), 1)
        layout.addLayout(row)

        self.start = _number_field()
        self.settle = _number_field(0.0)
        self.settle.setDecimals(2)
        self.settle.setSuffix(" s")
        row = QHBoxLayout()
        row.addWidget(FormRow(tr("Settling: start value"), self.start), 1)
        row.addWidget(FormRow(tr("Settling: time constant τ (0 = off)"), self.settle), 1)
        layout.addLayout(row)

        layout.addWidget(hint(tr(
            "Values in the chosen unit. The signal applies when the instrument measures this "
            "quantity; other functions show fixed example values. Settling and drift start "
            "again with every measurement, every step of a series and every change in live "
            "mode: after about 5 τ the reading has reached the nominal value. The instrument "
            "adds its own noise (smaller with more NPLC), the range (overload above 120 %) and "
            "the resolution.")))
        layout.addStretch(1)

        self.set_signal(signal)
        self.function.currentIndexChanged.connect(self._function_changed)
        for combo in (self.unit, self.case):
            combo.currentIndexChanged.connect(self._emit)
        for field in (self.nominal, self.noise, self.drift, self.start, self.settle):
            field.valueChanged.connect(self._emit)

    def set_signal(self, signal: DemoSignal):
        widgets = (self.function, self.unit, self.case, self.nominal, self.noise, self.drift,
                   self.start, self.settle)
        for widget in widgets:
            widget.blockSignals(True)
        self.function.select_data(signal.function)
        self._fill_units(signal.function, signal.unit)
        self.case.select_data(signal.case)
        self.nominal.setValue(signal.nominal)
        self.noise.setValue(signal.noise)
        self.drift.setValue(signal.drift)
        self.start.setValue(signal.start)
        self.settle.setValue(signal.settle)
        for widget in widgets:
            widget.blockSignals(False)

    def _fill_units(self, function: str, unit: str):
        self.unit.set_items([(name, name or "—") for name, _ in UNITS[function]], unit)

    def signal(self) -> DemoSignal:
        return DemoSignal(self.function.currentData(), self.unit.currentData() or "",
                          self.nominal.value(), self.noise.value(), self.drift.value(),
                          self.start.value(), self.settle.value(),
                          self.case.currentData() or CASE_NORMAL)

    def _function_changed(self):
        """New quantity: base unit and a typical value, so the reading makes sense at once."""
        function = self.function.currentData()
        example = FUNCTIONS[function].example
        self.set_signal(DemoSignal(function, base_unit(function), round(example, 6),
                                   noise=round(abs(example) * 1e-5, 9),
                                   case=self.case.currentData() or CASE_NORMAL))
        self._emit()

    def _emit(self):
        self.changed.emit(self.signal())


class DemoDialog(QDialog):
    signal_changed = Signal(str, object)   # port, DemoSignal

    def __init__(self, signals: dict[str, DemoSignal], labels: dict[str, str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Demo signals"))
        self.setModal(False)
        self.resize(560, 470)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.editors: dict[str, SignalEditor] = {}
        for port, signal in signals.items():
            editor = SignalEditor(signal)
            editor.changed.connect(lambda s, p=port: self.signal_changed.emit(p, s))
            self.editors[port] = editor
            self.tabs.addTab(editor, port)
        layout.addWidget(self.tabs, 1)
        self.set_labels(labels)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        reset = QPushButton(tr("Default signal"))
        reset.setToolTip(tr("Restore the default signal of this instrument"))
        reset.clicked.connect(self._reset_current)
        buttons.addButton(reset, QDialogButtonBox.ResetRole)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)

    def set_labels(self, labels: dict[str, str]):
        """Tab titles: the ID of the simulated instrument on each port."""
        for index, port in enumerate(self.editors):
            self.tabs.setTabText(index, labels.get(port, port))

    def _reset_current(self):
        port = list(self.editors)[self.tabs.currentIndex()]
        default = DemoSignal.from_dict(DEFAULT_SIGNALS[port].to_dict())
        self.editors[port].set_signal(default)
        self.signal_changed.emit(port, default)
