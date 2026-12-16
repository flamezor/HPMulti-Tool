"""Pause and continue a measurement series (v0.1.5): session file, checks, window flow."""

import json
import os
import re
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp(prefix="hpmulti-session-")
os.environ["XDG_DATA_HOME"] = _TMP
os.environ["APPDATA"] = _TMP
tempfile.tempdir = _TMP     # the demo folder lies in the temporary folder

from PySide6.QtCore import QEvent, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hpmultitool import i18n  # noqa: E402
from hpmultitool.acquisition import Plan, Reading, Stability  # noqa: E402
from hpmultitool.export import DeviceRecord, LiveCsvWriter, MeasurementRecord  # noqa: E402
from hpmultitool.functions import DeviceConfig  # noqa: E402
from hpmultitool.instrument import DeviceInfo  # noqa: E402
from hpmultitool.series import LoopState  # noqa: E402
from hpmultitool.session import (SESSION_FORMAT, STATE_FINISHED, STATE_PAUSED,  # noqa: E402
                                 STATE_RUNNING, check_csv, check_devices, mark_finished,
                                 read_session, restore, session_data, session_path,
                                 write_session)

START = datetime(2026, 12, 15, 9, 30, 0).astimezone()


def device(label, port, firmware="10-5-2", simulated=False) -> DeviceInfo:
    return DeviceInfo(port, identification=f"HEWLETT-PACKARD,34401A,0,{firmware}",
                      calibration_message=label, simulated=simulated)


def series(devices=None):
    """A series over 3 objects with 2 instruments, step 1 measured."""
    devices = devices or [device("DMM-1", "COM3"), device("DMM-2", "COM4")]
    steps = [[(info, DeviceConfig(function="FRES", label=f"{name}{i}"))
              for i, info in enumerate(devices, 1)] for name in ("red", "black", "green")]
    plan = Plan(0.5, 2.0, Stability(5, 0.02, True))
    record = MeasurementRecord([], 0.5, 2.0, started_at=START, loop=True, title="Reel 7",
                               purpose="qa", test_object="196R226", operator="J. Doe",
                               workspace="QA", profile="Cores", ambient_temperature=21.5,
                               stability=plan.stability)
    for slot, (info, config) in enumerate(steps[0]):
        readings = [Reading(slot, p, START, 0.5 * p, 1.2684 + 1e-4 * p, f"{1.2684:+.8E}", "OK")
                    for p in range(4)]
        rec = DeviceRecord(info, config, readings, step=1, stability_used=True)
        rec.stable_value, rec.stable_after = 1.26855, 1.5
        record.devices.append(rec)
    loop = LoopState(steps, "confirm", 3.0, index=1)
    return record, plan, loop, devices


def dispose(window):
    window.shutdown()
    window.close()
    window.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)


class SessionFileTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        self.folder = Path(tempfile.mkdtemp(dir=_TMP))
        self.csv = self.folder / "20261215_093000_Reel-7.csv"
        record, _, _, _ = series()
        writer = LiveCsvWriter(self.csv, record, "de")
        for rec in record.devices:
            for reading in rec.readings:
                writer.add(rec, reading)
        writer.close()

    def save(self, state=STATE_PAUSED, **changes):
        record, plan, loop, devices = series()
        data = session_data(record, plan, loop, self.csv, "de", state,
                            [{"paused_at": "2026-12-15T09:31:00+01:00", "continued_at": None}])
        data.update(changes)
        path = write_session(session_path(self.csv), data)
        return path, record, devices

    def test_roundtrip(self):
        path, original, devices = self.save()
        self.assertEqual(path, self.folder / "20261215_093000_Reel-7.json")
        data = read_session(path)
        self.assertEqual((data["format"], data["state"]), (SESSION_FORMAT, STATE_PAUSED))
        # the instruments may now be on other ports
        moved = [device("DMM-2", "COM8"), device("DMM-1", "COM7")]
        found, problems = check_devices(data, moved)
        self.assertEqual(problems, [])
        record, plan, loop = restore(data, found)
        self.assertEqual((loop.index, loop.total, loop.advance, loop.pause), (1, 3, "confirm", 3.0))
        self.assertEqual([c.label for _, c in loop.steps[2]], ["green1", "green2"])
        self.assertEqual(loop.steps[0][0][0].port, "COM7")
        self.assertEqual((plan.interval, plan.duration, plan.stability.window), (0.5, 2.0, 5))
        for name in ("title", "purpose", "test_object", "operator", "workspace", "profile",
                     "measurement_id", "ambient_temperature", "started_at", "interval"):
            self.assertEqual(getattr(record, name), getattr(original, name), name)
        self.assertTrue(record.loop)
        self.assertEqual(len(record.devices), 2)
        rec, old = record.devices[0], original.devices[0]
        self.assertEqual([r.value for r in rec.readings], [r.value for r in old.readings])
        self.assertEqual(rec.readings[2].timestamp, old.readings[2].timestamp)
        self.assertEqual((rec.step, rec.stable_value, rec.config.label), (1, 1.26855, "red1"))
        self.assertEqual(rec.evaluation().mean, old.evaluation().mean)

    def test_unreadable_files(self):
        bad = self.folder / "bad.json"
        for content in ("{", "[]", json.dumps({"format": "HPMULTITOOL_PROFILE_V2"})):
            bad.write_text(content, encoding="utf-8")
            with self.assertRaises(ValueError):
                read_session(bad)

    def test_devices_must_match(self):
        path, _, _ = self.save()
        data = read_session(path)
        _, problems = check_devices(data, [device("DMM-1", "COM3")])
        self.assertEqual(problems, ["DMM-2: not connected."])
        _, problems = check_devices(data, [device("DMM-1", "COM3"),
                                           device("DMM-2", "COM4", firmware="11-5-2")])
        self.assertEqual(len(problems), 1)
        self.assertIn("different instrument or firmware", problems[0])

    def test_csv_must_be_unchanged(self):
        path, _, _ = self.save()
        data = read_session(path)
        self.assertEqual(check_csv(data, self.folder), (self.csv, []))
        with self.csv.open("a", encoding="utf-8") as handle:    # rows of an interrupted step
            handle.write("more;rows\n")
        self.assertEqual(check_csv(data, self.folder)[1], [])
        content = self.csv.read_text(encoding="utf-8-sig").replace("red1", "rot1")
        self.csv.write_text(content, encoding="utf-8-sig")
        self.assertIn("has been changed", check_csv(data, self.folder)[1][0])
        self.csv.unlink()
        self.assertIn("is missing", check_csv(data, self.folder)[1][0])

    def test_csv_is_continued_with_the_same_columns(self):
        record, _, _, _ = series()
        before = self.csv.read_bytes()
        writer = LiveCsvWriter(self.csv, record, "de", append=True)
        writer.add(record.devices[0], record.devices[0].readings[0])
        writer.close()
        after = self.csv.read_bytes()
        self.assertTrue(after.startswith(before))
        self.assertEqual(after.count(b"\xef\xbb\xbf"), 1)              # one BOM only
        lines = after.decode("utf-8-sig").splitlines()
        self.assertEqual(sum(line.startswith("Date;") or line.startswith("Datum;")
                             for line in lines), 1)
        self.assertEqual(len({line.count(";") for line in lines}), 1)

    def test_finished(self):
        path, _, _ = self.save(state=STATE_RUNNING)
        mark_finished(path)
        data = read_session(path)
        self.assertEqual(data["state"], STATE_FINISHED)
        self.assertIn("finished_at", data)
        self.assertFalse(path.with_name(path.name + ".tmp").exists())


class SessionWindowTests(unittest.TestCase):
    """The whole flow with the simulator: pause, close, open a new window, continue."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)   # windows of other tests
        i18n.set_language("en")
        import hpmultitool.gui.main_window as mw
        cls.mw = mw
        cls.originals = (mw.QSettings, mw.QMessageBox.information, mw.QMessageBox.warning,
                         mw.QMessageBox.question)
        ini = str(Path(_TMP) / "session_settings.ini")
        mw.QSettings = lambda *a: QSettings(ini, QSettings.IniFormat)
        cls.messages = []
        mw.QMessageBox.information = staticmethod(lambda *a: cls.messages.append(a[-1]))
        mw.QMessageBox.warning = staticmethod(lambda *a: cls.messages.append(a[-1]))
        # closing a window during a series: "Stop and quit?" – yes
        mw.QMessageBox.question = staticmethod(lambda *a: mw.QMessageBox.Yes)

    @classmethod
    def tearDownClass(cls):
        (cls.mw.QSettings, cls.mw.QMessageBox.information, cls.mw.QMessageBox.warning,
         cls.mw.QMessageBox.question) = cls.originals

    def setUp(self):
        self.messages.clear()
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            dispose(window)

    def wait(self, condition, timeout=30.0):
        end = time.monotonic() + timeout
        while not condition() and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condition())

    def window(self, simulate=True, devices=None):
        window = self.mw.MainWindow(simulate=simulate, devices=devices)
        window.show()
        self.windows.append(window)
        self.wait(lambda: len(window.rows) == 2)
        return window

    def start_series(self, window, title):
        window.report_card.title.setText(title)
        card = window.plan_card
        card.mode.select_data("loop")
        for row in window.rows:
            card.list_for.select_data(row.info.calibration_message)
            card.set_objects(["a", "b", "c"])
        card.duration.set_seconds(0)          # one reading per step
        card.interval.set_seconds(0.2)
        window.start_measurement()
        self.assertTrue(window.runner.busy)
        return session_path(window.session_csv)

    def measure_step(self, window):
        banner = window.results.banner
        self.wait(lambda: banner.isVisible() and banner.measure_button.isEnabled())
        window.runner.measure_now()
        self.assertIsNotNone(window.runner.session)

    def test_pause_close_and_continue(self):
        window = self.window()
        path = self.start_series(window, "Pause test")
        self.assertEqual(read_session(path)["state"], STATE_RUNNING)    # saved at the start
        self.measure_step(window)
        window.pause_series()                                          # during the step
        self.assertFalse(window.results.banner.pause_button.isEnabled())
        self.wait(lambda: not window.runner.busy)
        data = read_session(path)
        self.assertEqual((data["state"], data["loop"]["index"]), (STATE_PAUSED, 1))
        self.assertEqual(len(data["record"]["devices"]), 2)
        self.assertIsNone(data["interruptions"][0]["continued_at"])
        self.assertTrue(window.header.workspace_combo.isEnabled())
        dispose(window)
        self.windows.remove(window)

        again = self.window()
        self.assertTrue(again.open_session(path))
        self.assertTrue(again.runner.busy)
        self.assertEqual(again.report_card.title.text(), "Pause test")
        self.assertFalse(again.report_card.title.isEnabled())
        self.assertEqual(again.results.table_model.rowCount(), 2)          # restored readings
        self.assertEqual(again.results.banner.title.text(), "Step 2 of 3")
        for _ in range(2):
            self.measure_step(again)
            self.wait(lambda: again.runner.session is None)
        self.wait(lambda: not again.runner.busy)
        data = read_session(path)
        self.assertEqual(data["state"], STATE_FINISHED)
        self.assertIsNotNone(data["interruptions"][0]["continued_at"])
        record = again.runner.record
        self.assertEqual([rec.step for rec in record.devices], [1, 1, 2, 2, 3, 3])
        self.assertEqual(record.measurement_id, data["measurement_id"])
        csv_lines = path.with_suffix(".csv").read_text(
            encoding="utf-8-sig").splitlines()
        self.assertEqual(len(csv_lines), 1 + 6)                          # one header
        report = path.with_suffix(".txt").read_text(encoding="utf-8")
        self.assertIn(f"Measurement ID:        {record.measurement_id}", report)
        self.assertEqual(len(re.findall(r"^  [abc] +Demo-[12] ", report, re.M)), 6)

        self.assertFalse(again.open_session(path))                       # finished
        self.assertIn("already been finished", self.messages[-1])

    def test_pause_while_waiting_and_continue_after_a_crash(self):
        window = self.window()
        path = self.start_series(window, "Crash test")
        self.measure_step(window)
        self.wait(lambda: window.runner.session is None)
        window.pause_series()                                           # waits: at once
        self.assertFalse(window.runner.busy)
        self.assertEqual(read_session(path)["state"], STATE_PAUSED)
        self.assertTrue(window.open_session(path))
        self.measure_step(window)
        self.wait(lambda: window.runner.session is None)
        window.runner.shutdown()          # "crash": the file stays at "running", step 2 done
        data = read_session(path)
        self.assertEqual((data["state"], data["loop"]["index"]), (STATE_RUNNING, 2))
        dispose(window)
        self.windows.remove(window)
        again = self.window()
        self.assertTrue(again.open_session(path))
        interruptions = again.interruptions
        self.assertEqual(len(interruptions), 2)
        self.assertTrue(interruptions[1]["unplanned"])
        again.runner.end_series()
        self.wait(lambda: not again.runner.busy)

    def test_refused(self):
        window = self.window()
        path = self.start_series(window, "Refused")
        self.measure_step(window)
        window.pause_series()
        self.wait(lambda: not window.runner.busy)

        data = json.loads(path.read_text(encoding="utf-8"))
        data["devices"][0]["calibration_message"] = "OTHER-ID"
        other = path.with_name("other.json")
        other.write_text(json.dumps(data), encoding="utf-8")
        self.assertFalse(window.open_session(other))
        self.assertIn("OTHER-ID: not connected.", self.messages[-1])

        csv = path.with_suffix(".csv")
        content = csv.read_bytes()
        csv.write_bytes(content.replace(b"Demo-1", b"Demo-X", 1))
        self.assertFalse(window.open_session(path))
        self.assertIn("has been changed", self.messages[-1])
        csv.write_bytes(content)
        self.assertFalse(window.runner.busy)

        from hpmultitool.simulator import simulated_devices
        real = self.window(simulate=False, devices=simulated_devices())   # not in demo mode
        self.assertFalse(real.open_session(path))
        self.assertIn("only be continued in demo mode", self.messages[-1])
        self.assertTrue(window.open_session(path))                        # all fine again
        window.runner.end_series()
        self.wait(lambda: not window.runner.busy)

    def test_only_a_series_can_be_paused(self):
        window = self.window()
        window.pause_series()
        self.assertIn("Only a running measurement series", self.messages[-1])
        window.plan_card.duration.set_seconds(None)       # continuous measurement
        window.start_measurement()
        self.wait(lambda: window.runner.busy)
        window.pause_series()
        self.assertTrue(window.runner.busy)
        self.assertIsNone(window.session_file)
        window.runner.stop()
        self.wait(lambda: not window.runner.busy)


if __name__ == "__main__":
    unittest.main()
