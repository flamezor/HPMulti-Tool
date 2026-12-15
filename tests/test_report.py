"""Report: card "Report", compact report, ambient temperature and the storage folder."""

import csv
import os
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp(prefix="hpmulti-test-")
os.environ["XDG_DATA_HOME"] = _TMP
os.environ["APPDATA"] = _TMP

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hpmultitool import i18n  # noqa: E402
from hpmultitool.acquisition import Reading  # noqa: E402
from hpmultitool.export import (DeviceRecord, MeasurementRecord, columns, file_part,  # noqa: E402
                                instrument_text, write_csv, write_report, write_txt)
from hpmultitool.functions import DeviceConfig  # noqa: E402
from hpmultitool.instrument import DeviceInfo  # noqa: E402
from hpmultitool.paths import autosave_dir  # noqa: E402

START = datetime(2026, 12, 14, 13, 34, 17).astimezone()
END = datetime(2026, 12, 14, 13, 36, 2).astimezone()


def device(label="DMM-1", port="SIM-1") -> DeviceInfo:
    return DeviceInfo(port, identification="HEWLETT-PACKARD,34401A,0,10-5-2",
                      calibration_message=label)


def readings(values) -> list[Reading]:
    return [Reading(0, i, START, 0.1 * i, v, f"{v:+.8E}", "OK") for i, v in enumerate(values)]


def make_record(temperature=None, **texts) -> MeasurementRecord:
    config = DeviceConfig(function="FRES")
    return MeasurementRecord([DeviceRecord(device(), config, readings([100.1, 100.2]))], 1, 0,
                             ambient_temperature=temperature, **texts)


def read_csv(path: Path, delimiter: str) -> list[list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.reader(handle, delimiter=delimiter))


class AmbientTemperatureExportTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")

    def test_without_temperature_the_export_is_unchanged(self):
        record = make_record()
        self.assertEqual(columns(record)[-1], "Raw value")
        out = Path(_TMP) / "no_temp.csv"
        write_csv(record, out, "de")
        rows = read_csv(out, ";")
        self.assertEqual(len(rows[0]), len(rows[1]))
        self.assertNotIn("Ambient temperature (°C)", rows[0])
        write_txt(record, Path(_TMP) / "no_temp.txt")
        self.assertNotIn("Ambient", (Path(_TMP) / "no_temp.txt").read_text(encoding="utf-8"))

    def test_temperature_is_the_last_csv_column_in_every_row(self):
        record = make_record(22.5)
        for fmt, delimiter, expected in (("de", ";", "22,5"), ("intl", ",", "22.5")):
            out = Path(_TMP) / f"temp_{fmt}.csv"
            write_csv(record, out, fmt)
            header, *rows = read_csv(out, delimiter)
            self.assertEqual(header[-2:], ["Raw value", "Ambient temperature (°C)"])
            self.assertEqual(len(rows), 2)
            for row in rows:
                self.assertEqual(len(row), len(header))
                self.assertEqual(row[-1], expected)

    def test_temperature_and_texts_in_detailed_txt(self):
        out = Path(_TMP) / "temp.txt"
        write_txt(make_record(-5.25, title="Reel 7", goal="Symmetry?"), out)
        text = out.read_text(encoding="utf-8")
        self.assertIn("Ambient temp.:        -5.25 °C", text)
        self.assertIn("Measurement:          Reel 7", text)
        self.assertIn("Goal / question:      Symmetry?", text)


class CompactReportTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")

    def tearDown(self):
        i18n.set_language("en")

    def report(self, record, csv_name="20261214_133417_Reel.csv") -> str:
        out = Path(_TMP) / "report.txt"
        write_report(record, out, csv_name)
        return out.read_text(encoding="utf-8")

    def loop_record(self, **texts) -> MeasurementRecord:
        record = MeasurementRecord([], 1, 5, started_at=START, finished_at=END, loop=True,
                                   **texts)
        for step, (name1, name2) in enumerate((("red", "yellow"), ("black", "white")), 1):
            for info, name in ((device("DMM-1", "SIM-1"), name1),
                               (device("DMM-2", "SIM-2"), name2)):
                config = DeviceConfig(function="FRES", label=name)
                record.devices.append(DeviceRecord(info, config,
                                                   readings([1.2683, 1.2685, 1.2684, 1.2684]),
                                                   step=step))
        return record

    def test_all_sections(self):
        text = self.report(self.loop_record(
            title="Cable reel 196R226 – core symmetry", operator="J. Doe / Test lab",
            goal="Are the cores symmetric?", note="Incoming inspection",
            test_object="Cable reel 196R226", ambient_temperature=21.5))
        first = text.splitlines()[0]
        self.assertTrue(first.startswith("REPORT  Cable reel 196R226 – core symmetry"))
        self.assertTrue(first.endswith("14.12.2026"))
        for expected in ("Name / department:     J. Doe / Test lab",
                         "Date:                  14.12.2026, 13:34 – 13:36",
                         "GOAL / QUESTION\n  Are the cores symmetric?",
                         "NOTES\n  Incoming inspection",
                         "Test object:         Cable reel 196R226",
                         "Ambient temperature: 21.5 °C",
                         "Instruments:         DMM-1  HP 34401A (firmware 10-5-2)",
                         "DMM-2  HP 34401A (firmware 10-5-2)",
                         "Measurement series with 2 steps, 5 s per step, interval 1 s",
                         "DMM-1:      Resistance 4-wire (Ω4W), Range Auto",
                         "RESULTS  (x̄ ± u, confidence level 68.3 % (1 σ))",
                         "u = t·s(x̄) + h\n  h = instrument error from the data sheet, "
                         "1 year after calibration (23 °C ± 5 °C)",
                         "Single readings: 20261214_133417_Reel.csv"):
            self.assertIn(expected, text)
        rows = [line.split() for line in text.splitlines() if line.startswith("  ")
                and line.split()[0] in ("red", "yellow", "black", "white")]
        self.assertEqual([row[0] for row in rows], ["red", "yellow", "black", "white"])
        self.assertTrue(all(row[2] == "4" and row[3].startswith("(1.") for row in rows))
        self.assertNotIn("Note", text.split("RESULTS")[1].splitlines()[1])  # all results valid

    def test_empty_fields_are_left_out(self):
        text = self.report(make_record(), csv_name="")
        for absent in ("GOAL", "NOTES", "Name / department", "Test object", "Ambient",
                       "Single readings"):
            self.assertNotIn(absent, text)
        self.assertTrue(text.startswith("REPORT\n") or text.splitlines()[0].strip() == "REPORT")
        self.assertIn("Continuous measurement, duration 1 reading, interval 1 s", text)

    def test_invalid_result_gets_a_note(self):
        record = make_record()   # 2 readings < MIN_READINGS
        text = self.report(record)
        header = [line for line in text.splitlines() if line.strip().startswith("Object")][0]
        self.assertIn("Note", header)
        self.assertIn("n < 4", text)

    def test_german(self):
        i18n.set_language("de")
        text = self.report(self.loop_record(title="Kabelrolle", goal="Symmetrisch?",
                                            ambient_temperature=21.5))
        for expected in ("PROTOKOLL  Kabelrolle", "ZIEL / FRAGESTELLUNG\n  Symmetrisch?", "MESSAUFBAU",
                         "Umgebungstemperatur: 21,5 °C", "MESSEINSTELLUNGEN", "ERGEBNISSE",
                         "Messreihe mit 2 Schritten, je Schritt 5 s, Intervall 1 s",
                         "Einzelwerte:", "(1,2684 ± "):
            self.assertIn(expected, text)

    def test_helpers(self):
        self.assertEqual(file_part("Cable reel 196R226 – core symmetry"),
                         "Cable-reel-196R226-core-symmetry")
        self.assertEqual(file_part("Kabel: Ölprüfung/Ader 3"), "Kabel-Ölprüfung-Ader-3")
        self.assertEqual(file_part("  ?*  "), "")
        self.assertEqual(instrument_text(device()), "HP 34401A (firmware 10-5-2)")
        self.assertEqual(instrument_text(DeviceInfo("X", identification="")), "")


class ReportCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.set_language("en")

    def setUp(self):
        from hpmultitool.gui.report_card import ReportCard
        self.ini = str(Path(_TMP) / "card.ini")
        self.settings = QSettings(self.ini, QSettings.IniFormat)
        self.settings.clear()
        self.card = ReportCard(self.settings)

    def tearDown(self):
        self.card.deleteLater()

    def test_temperature_parsing(self):
        for text, expected in (("", None), ("-", None), ("22,5", 22.5), ("22.5", 22.5),
                               ("-3", -3.0), (" 21 ", 21.0)):
            self.card.temperature.setText(text)
            self.assertEqual(self.card.ambient_temperature(), expected, text)

    def test_validator_rejects_letters_and_large_numbers(self):
        validator = self.card.temperature.validator()
        for text in ("abc", "123", "22,555", "1e3"):
            self.assertEqual(validator.validate(text, 0)[0], validator.State.Invalid, text)

    def test_locked_while_measuring(self):
        fields = self.card.fields() + (self.card.change_button, self.card.lists_button)
        self.card.set_running(True)
        self.assertFalse(any(field.isEnabled() for field in fields))
        self.card.set_running(False)
        self.assertTrue(all(field.isEnabled() for field in fields))

    def test_only_name_and_folder_are_kept(self):
        for field, text in ((self.card.title, "Reel"), (self.card.test_object, "196R226"),
                            (self.card.goal, "Symmetry?"), (self.card.note, "why"),
                            (self.card.temperature, "23"), (self.card.operator, "J. Doe")):
            field.setText(text)
        self.card.set_folder(Path(_TMP) / "out")
        self.card.store(self.settings)
        self.settings.sync()
        keys = QSettings(self.ini, QSettings.IniFormat).allKeys()
        self.assertEqual(sorted(keys), ["report/folder", "report/operator"])
        from hpmultitool.gui.report_card import ReportCard
        again = ReportCard(QSettings(self.ini, QSettings.IniFormat))
        self.assertEqual(again.operator.text(), "J. Doe")
        self.assertEqual(again.folder(), Path(_TMP) / "out")
        self.assertEqual((again.title.text(), again.goal.text(), again.temperature.text()),
                         ("", "", ""))
        again.deleteLater()

    def test_default_folder_is_the_autosave_folder(self):
        self.assertEqual(self.card.folder(), autosave_dir())
        self.assertIn("autosave folder", self.card.folder_field.text())


class StorageFolderTests(unittest.TestCase):
    """End to end with the simulator: CSV and report land together in the storage folder.

    The window runs in normal mode with simulated instruments handed in, so the storage folder
    is used (in demo mode the files go to a temporary folder, see test_demo.py).
    """

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.set_language("en")
        import hpmultitool.gui.main_window as mw
        cls.mw = mw
        cls.original_settings = mw.QSettings
        cls.ini = str(Path(_TMP) / "settings.ini")
        mw.QSettings = lambda *a: QSettings(cls.ini, QSettings.IniFormat)

    @classmethod
    def tearDownClass(cls):
        cls.mw.QSettings = cls.original_settings

    def wait(self, condition, timeout=30.0):
        end = time.monotonic() + timeout
        while not condition() and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condition())

    def measure(self, folder, title="Reel 7 / core test"):
        from hpmultitool.simulator import simulated_devices
        window = self.mw.MainWindow(simulate=False, devices=simulated_devices())
        try:
            self.wait(lambda: len(window.rows) == 2)
            card = window.report_card
            card.set_folder(folder)
            card.title.setText(title)
            card.goal.setText("Symmetry?")
            card.temperature.setText("21,5")
            window.plan_card.duration.set_seconds(0)   # one reading
            window.start_measurement()
            self.assertFalse(card.title.isEnabled())
            self.wait(lambda: not window.runner.busy)
            self.assertTrue(card.title.isEnabled())
        finally:
            window.shutdown()
            window.deleteLater()

    def test_csv_and_report_side_by_side(self):
        folder = Path(_TMP) / "results" / "new"     # created on demand
        self.measure(folder)
        files = sorted(folder.iterdir())
        self.assertEqual([f.suffix for f in files], [".csv", ".txt"])
        self.assertEqual(files[0].stem, files[1].stem)
        self.assertTrue(files[0].stem.endswith("_Reel-7-core-test"))
        report = files[1].read_text(encoding="utf-8")
        self.assertIn("REPORT  Reel 7 / core test", report)
        self.assertIn("GOAL / QUESTION\n  Symmetry?", report)
        self.assertIn(f"Single readings: {files[0].name}", report)
        header = read_csv(files[0], ";")[0]     # default CSV format: German
        # simulated instruments: the demo column comes last, after the temperature
        self.assertEqual(header[-2:], ["Ambient temperature (°C)", "Mode"])

    def test_unusable_folder_falls_back_to_the_autosave_folder(self):
        blocker = Path(_TMP) / "not-a-folder"
        blocker.write_text("x")
        before = set(autosave_dir().iterdir())
        self.measure(blocker / "sub", title="Fallback")
        new = sorted(set(autosave_dir().iterdir()) - before)
        self.assertEqual([f.suffix for f in new], [".csv", ".txt"])
        self.assertTrue(new[0].stem.endswith("_Fallback"))

    def test_goal_purpose_and_test_plan_are_part_of_a_test_profile(self):
        window = self.mw.MainWindow(simulate=True)
        try:
            self.wait(lambda: len(window.rows) == 2)
            card = window.report_card
            card.goal.setText("Symmetry?")
            card.purpose.select_data("qa")
            card.test_plan.setText("PA-0815")
            plan = window.plan_card.profile_data()
            plan.update(card.profile_data())     # as in MainWindow.save_profile
            card.goal.setText("")
            card.purpose.select_data("")
            card.test_plan.setText("")
            window.apply_profile({"name": "P", "plan": plan, "devices": []})
            self.assertEqual(card.profile_data(), {"purpose": "qa", "goal": "Symmetry?",
                                                   "test_plan": "PA-0815"})
        finally:
            window.shutdown()
            window.deleteLater()


if __name__ == "__main__":
    unittest.main()
