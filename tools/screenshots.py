"""Take the README screenshots with the simulator (no hardware, real settings untouched).

    python tools/screenshots.py            # English -> docs/screenshot-*.png
    python tools/screenshots.py --lang de  # German  -> docs/screenshot-*.de.png
"""

from __future__ import annotations

import argparse
import os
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

    # 1. Continuous measurement: 4-wire resistance and DC voltage
    window = new_window()
    first, second = (window.panels[row.info.port] for row in window.rows)
    first.function.select_data("FRES")
    first.label_edit.setText("Shunt")
    second.function.select_data("VOLT:DC")
    window.plan_card.duration.set_seconds(60)
    window.plan_card.interval.set_seconds(0.5)
    window.start_measurement()
    wait(12)
    shot(window, "main")
    window.runner.stop()
    wait(until=lambda: not window.runner.busy)
    window.close()

    # 2. Measurement series over the cores of a cable, one list per instrument
    window = new_window()
    for panel in window.panels.values():
        panel.function.select_data("FRES")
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
    shot(window, "loop")
    window.runner.end_series()
    wait(until=lambda: not window.runner.busy)
    window.close()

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
    return 0


if __name__ == "__main__":
    sys.exit(main())
