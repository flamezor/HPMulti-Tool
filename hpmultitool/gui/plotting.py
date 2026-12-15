"""Plot helpers shared by the measurement and the live view."""

from __future__ import annotations

import time
from datetime import datetime

import pyqtgraph as pg
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from ..functions import MATH_LIMIT, DeviceConfig
from .style import THEMES


def style_plot(item, theme: str) -> None:
    """Apply the theme colours to the axes and grid of one plot."""
    colors = THEMES[theme]
    for axis in ("left", "bottom"):
        ax = item.getAxis(axis)
        ax.setPen(pg.mkPen(colors["grid"]))
        ax.setTextPen(pg.mkPen(colors["muted"]))
    item.showGrid(x=True, y=True, alpha=0.25)


def plot_items(widget: pg.GraphicsLayoutWidget) -> list:
    """All plots stacked in the first column of a layout widget."""
    layout = widget.ci
    return [layout.getItem(r, 0) for r in range(layout.layout.rowCount())
            if layout.getItem(r, 0) is not None]


def apply_plot_theme(widget: pg.GraphicsLayoutWidget, theme: str) -> None:
    widget.setBackground(THEMES[theme]["plot_bg"])
    for item in plot_items(widget):
        style_plot(item, theme)


def limit_values(config: DeviceConfig) -> list[float]:
    """Limits of the instrument's limit test, drawn in the plot."""
    if config.math == MATH_LIMIT:
        return [config.limit_lower, config.limit_upper]
    return []


def add_limit_lines(item, config: DeviceConfig, theme: str) -> None:
    for value in limit_values(config):
        item.addLine(y=value, pen=pg.mkPen(THEMES[theme]["danger"], width=1, style=Qt.DotLine))


def add_demo_watermark(item, theme: str) -> pg.TextItem:
    """Slanted "DEMO" in the middle of a plot of a simulated instrument (also in the PNG).

    The text is a child of the view box itself, not of its data, so it stays in the middle
    while the curve scrolls and zooms.
    """
    color = QColor(THEMES[theme]["demo"])
    color.setAlpha(70)
    text = pg.TextItem("DEMO", color=color, anchor=(0.5, 0.5), angle=12)
    font = text.textItem.font()
    font.setBold(True)
    font.setPointSize(34)
    text.setFont(font)
    view = item.getViewBox()
    text.setParentItem(view)
    text.setZValue(-1)

    def center():
        rect = view.boundingRect()
        text.setPos(rect.center())

    view.sigResized.connect(center)
    center()
    return text


def render_png(widget: pg.GraphicsLayoutWidget, path: str, theme: str, ratio: float = 2.0) -> bool:
    """Save the visible chart as PNG, rendered at ``ratio`` times the screen resolution."""
    image = QImage(int(widget.width() * ratio), int(widget.height() * ratio),
                   QImage.Format_ARGB32)
    image.fill(QColor(THEMES[theme]["plot_bg"]))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    widget.scene().render(painter, QRectF(image.rect()),
                          widget.mapToScene(widget.viewport().rect()).boundingRect())
    painter.end()
    return image.save(path, "PNG")


class ClockAxis(pg.AxisItem):
    """Time axis showing the time of day as HH:MM:SS (x values are Unix timestamps)."""

    STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600,
             43200, 86400]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.enableAutoSIPrefix(False)  # timestamps must not be shown as "x1e+09"

    def tickSpacing(self, minVal, maxVal, size):  # noqa: N802 - Qt naming
        span = max(maxVal - minVal, 1e-9)
        wanted = max(2, int(size / 90))  # roughly one label per 90 px
        major = next((step for step in self.STEPS if span / step <= wanted), self.STEPS[-1])
        minor = next((step for step in reversed(self.STEPS) if step < major), major)
        return [(major, 0), (minor, 0)]

    def tickValues(self, minVal, maxVal, size):  # noqa: N802
        # Align ticks to local clock time, not to UTC.
        offset = -time.localtime(minVal if minVal > 0 else time.time()).tm_gmtoff
        levels = []
        for spacing, _ in self.tickSpacing(minVal, maxVal, size):
            start = (minVal - offset) // spacing * spacing + offset
            values = []
            value = start
            while value <= maxVal and len(values) < 200:
                if value >= minVal:
                    values.append(value)
                value += spacing
            levels.append((spacing, values))
        return levels

    def tickStrings(self, values, scale, spacing):  # noqa: N802
        return [datetime.fromtimestamp(v).strftime("%H:%M:%S") if v > 0 else "" for v in values]
