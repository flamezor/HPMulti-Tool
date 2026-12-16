"""Take the README screenshots and the example report with the simulator.

No hardware is needed and the real settings are untouched.

    python tools/screenshots.py            # English -> docs/screenshot-*.png, report-example.txt
    python tools/screenshots.py --lang de  # German  -> docs/screenshot-*.de.png, report-example.de.txt
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_TMP = tempfile.mkdtemp(prefix="hpmulti-shots-")
os.environ["XDG_DATA_HOME"] = _TMP      # autosave, profiles: temp folder only
os.environ["APPDATA"] = _TMP
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hpmultitool import i18n  # noqa: E402

SIZE = (1960, 960)

REPORT_TEXTS = {
    "en": {"title": "Cable reel 196R226 – core symmetry", "test_object": "Cable reel 196R226",
           "goal": "Are the core resistances symmetric enough for 3-wire Pt100?",
           "note": "Incoming inspection, new reel from the supplier.",
           "operator": "J. Doe / Test lab", "temperature": "21.5",
           "order_number": "PO 4500123456", "batch": "L2026-48"},
    "de": {"title": "Kabelrolle 196R226 – Adernsymmetrie", "test_object": "Kabelrolle 196R226",
           "goal": "Sind die Adernwiderstände symmetrisch genug für 3-Leiter-Pt100?",
           "note": "Eingangsprüfung, neue Rolle vom Lieferanten.",
           "operator": "M. Muster / Prüffeld", "temperature": "21,5",
           "order_number": "BE 4500123456", "batch": "L2026-48"},
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", default="en", choices=["en", "de"])
    args = parser.parse_args()
    suffix = "" if args.lang == "en" else f".{args.lang}"

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    i18n.set_language(args.lang)
    import hpmultitool.gui.main_window as mw
    ini = str(Path(_TMP) / "settings.ini")
    mw.QSettings = lambda *a: QSettings(ini, QSettings.IniFormat)

    def wait(seconds=0.0, until=None, timeout=30.0):
        end = time.monotonic() + (timeout if until else seconds)
        while time.monotonic() < end:
            app.processEvents()
            # like the real event loop: really delete widgets removed with deleteLater()
            app.sendPostedEvents(None, QEvent.DeferredDelete)
            if until and until():
                return
            time.sleep(0.01)
        if until:
            raise SystemExit("timeout while preparing a screenshot")

    def shot(window, name):
        wait(0.5)
        path = ROOT / "docs" / f"screenshot-{name}{suffix}.png"
        window.grab().save(str(path))
        print(f"wrote {path.relative_to(ROOT)}")

    def new_window():
        window = mw.MainWindow(simulate=True)
        window.resize(*SIZE)
        window.show()
        wait(until=lambda: len(window.rows) == 2)
        return window

    # 1. Measurement: series over the cores of a cable, one list per instrument
    window = new_window()
    for panel in window.panels.values():
        panel.function.select_data("FRES")
    report = window.report_card
    texts = REPORT_TEXTS[args.lang]
    report.set_folder(Path(_TMP) / ("Measurements" if args.lang == "en" else "Messungen"))
    report.purpose.select_data("incoming")
    for name in ("title", "test_object", "goal", "note", "operator", "temperature",
                 "order_number", "batch"):
        getattr(report, name).setText(texts[name])
        getattr(report, name).setCursorPosition(0)
    card = window.plan_card
    card.mode.select_data("loop")
    colours = {"en": (["red", "black", "green"], ["yellow", "white", "brown"]),
               "de": (["rot", "schwarz", "grün"], ["gelb", "weiß", "braun"])}[args.lang]
    for row, names in zip(window.rows, colours):
        card.list_for.select_data(row.info.calibration_message)
        card.set_objects(names)
    card.list_for.select_data(window.rows[0].info.calibration_message)
    card.duration.set_seconds(2)
    card.interval.set_seconds(0.5)
    window.start_measurement()
    banner = window.results.banner
    for _ in range(2):
        wait(until=lambda: banner.isVisible() and banner.measure_button.isEnabled())
        window.runner.measure_now()
        wait(until=lambda: not banner.measure_button.isEnabled(), timeout=5)
    wait(until=lambda: banner.measure_button.isEnabled())
    window.results.tabs.setCurrentWidget(window.results.summary_table)
    shot(window, "main")
    window.runner.end_series()
    wait(until=lambda: not window.runner.busy)
    window.close()
    newest = max(report.folder().glob("*.txt"), key=lambda path: path.stat().st_mtime)
    example = ROOT / "docs" / f"report-example{suffix}.txt"
    shutil.copyfile(newest, example)
    print(f"wrote {example.relative_to(ROOT)}")

    # 3. Live mode: virtual front panel
    window = new_window()
    window.show_page(mw.PAGE_LIVE)
    page = window.live_page
    page.start()
    wait(until=lambda: all(len(xs) >= 2 for xs, _ in page.data))
    page.panels[0]._set_function("FRES")
    page.panels[1]._set_function("VOLT:DC")
    wait(10)
    shot(window, "live")
    page.shutdown()
    window.close()

    # 3. Settings: editing the workspaces (dialog over the dimmed window)
    from PySide6.QtGui import QColor, QPainter
    from hpmultitool.gui.workspace_dialog import WorkspaceDialog
    window = new_window()
    dialog = WorkspaceDialog(window.workspaces, window)
    dialog.resize(900, 820)
    dialog.show()
    wait(0.5)
    picture = window.grab()
    painter = QPainter(picture)
    painter.fillRect(picture.rect(), QColor(0, 0, 0, 150))
    front = dialog.grab()
    left = (picture.width() - front.width()) // 2
    top = (picture.height() - front.height()) // 2
    painter.drawPixmap(left, top, front)
    painter.setPen(QColor("#2dd4bf"))
    painter.drawRect(left - 1, top - 1, front.width() + 1, front.height() + 1)
    painter.end()
    path = ROOT / "docs" / f"screenshot-settings{suffix}.png"
    picture.save(str(path))
    print(f"wrote {path.relative_to(ROOT)}")
    dialog.close()
    window.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
