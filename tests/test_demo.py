"""Demo mode (v0.1.5): signal model, simulator realism, marking of files, switching in the GUI."""

import csv
import json
import math
import os
import random
import statistics
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp(prefix="hpmulti-test-")
os.environ["XDG_DATA_HOME"] = _TMP
os.environ["APPDATA"] = _TMP
tempfile.tempdir = _TMP     # the demo folder lies in the temporary folder

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hpmultitool import i18n, simulator  # noqa: E402
from hpmultitool.acquisition import Plan, Reading, Session, Stability  # noqa: E402
from hpmultitool.demo import (CASE_OPEN, CASE_OVERLOAD, DEMO_FORMAT, OVERLOAD_VALUE,  # noqa: E402
                              DemoSignal, default_signals, demo_output_dir, load_signals,
                              save_signals)
from hpmultitool.export import (DEMO_MARK, DeviceRecord, MeasurementRecord, columns,  # noqa: E402
                                write_csv, write_report, write_txt)
from hpmultitool.functions import DeviceConfig, configuration_commands  # noqa: E402
from hpmultitool.instrument import DeviceInfo, discover  # noqa: E402
from hpmultitool.simulator import SimulatedHP34401A, simulated_devices  # noqa: E402


def restore_default_signals():
    for port, signal in default_signals().items():
        simulator.set_signal(port, signal)


class SignalModelTests(unittest.TestCase):
    def test_noise_mean_and_spread(self):
        signal = DemoSignal("VOLT:DC", "mV", 250.0, noise=0.5)
        rng = random.Random(1)
        values = [signal.value(0, rng) for _ in range(4000)]
        self.assertAlmostEqual(statistics.fmean(values), 0.250, delta=0.00005)
        self.assertAlmostEqual(statistics.stdev(values), 0.0005, delta=0.00005)

    def test_unit_drift_and_settling(self):
        rng = random.Random(1)
        self.assertEqual(DemoSignal("RES", "kΩ", 4.7).value(0, rng), 4700.0)
        drifting = DemoSignal("CURR:DC", "mA", 10.0, drift=0.2)
        self.assertAlmostEqual(drifting.value(120, rng) - drifting.value(0, rng), 0.4e-3)
        settling = DemoSignal("VOLT:DC", "V", 5.0, start=4.0, settle=2.0)
        self.assertAlmostEqual(settling.value(0, rng), 4.0)
        self.assertAlmostEqual(settling.value(2.0, rng), 5.0 - math.exp(-1))
        self.assertLess(abs(settling.value(10.0, rng) - 5.0), 0.01)   # after 5 τ

    def test_overload_and_open_input(self):
        rng = random.Random(1)
        self.assertEqual(DemoSignal("VOLT:DC", case=CASE_OVERLOAD).value(0, rng), OVERLOAD_VALUE)
        self.assertEqual(DemoSignal("FRES", "Ω", case=CASE_OPEN).value(0, rng), OVERLOAD_VALUE)
        self.assertLess(abs(DemoSignal("VOLT:DC", case=CASE_OPEN).value(0, rng)), 0.01)
        self.assertEqual(DemoSignal("FREQ", "Hz", case=CASE_OPEN).value(0, rng), 0.0)

    def test_broken_values_fall_back_to_defaults(self):
        signal = DemoSignal.from_dict({"function": "NOPE", "unit": "kV", "nominal": "x",
                                       "noise": -2, "settle": float("nan"), "case": "??"})
        self.assertEqual((signal.function, signal.unit, signal.nominal, signal.noise,
                          signal.settle, signal.case), ("VOLT:DC", "V", 5.0, 2.0, 0.0, "normal"))
        self.assertEqual(DemoSignal.from_dict({"function": "RES", "unit": "V"}).unit, "Ω")
        self.assertEqual(DemoSignal.from_dict(None), DemoSignal())

    def test_store_and_load(self):
        path = Path(_TMP) / "demo-test.json"
        signals = default_signals()
        signals["SIM-2"] = DemoSignal("FREQ", "kHz", 1.5, noise=0.001)
        save_signals(signals, path)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["format"], DEMO_FORMAT)
        self.assertEqual(load_signals(path), signals)
        path.write_text("{broken", encoding="utf-8")
        self.assertEqual(load_signals(path), default_signals())
        path.write_text(json.dumps({"format": "OTHER", "signals": {}}), encoding="utf-8")
        self.assertEqual(load_signals(path), default_signals())

    def test_demo_folder_is_temporary(self):
        self.assertEqual(demo_output_dir().parent, Path(tempfile.gettempdir()))
        self.assertTrue(demo_output_dir().is_dir())


class SimulatorTests(unittest.TestCase):
    """The simulated instrument behaves like the real one in range and resolution."""

    def setUp(self):
        self.meter = SimulatedHP34401A("SIM-1", "Demo-1")
        self.meter.connect()

    def tearDown(self):
        self.meter.close()
        restore_default_signals()

    def configure(self, config: DeviceConfig):
        for command in configuration_commands(config):
            self.meter.write(command)

    def read(self, n=1) -> list[float]:
        return [float(self.meter.query("READ?")) for _ in range(n)]

    def test_simulated_ids(self):
        self.assertEqual([d.label for d in discover(simulate=True)], ["Demo-1", "Demo-2"])
        self.assertTrue(all(d.simulated for d in discover(simulate=True)))

    def test_fixed_range_overload_and_autorange(self):
        simulator.set_signal("SIM-1", DemoSignal("VOLT:DC", "V", 5.0))
        self.configure(DeviceConfig(function="VOLT:DC", range=1, dc_resolution="4F"))
        self.assertEqual(self.read(), [OVERLOAD_VALUE])        # 5 V > 120 % of 1 V
        self.configure(DeviceConfig(function="VOLT:DC", range=10, dc_resolution="4F"))
        self.assertAlmostEqual(self.read()[0], 5.0, delta=0.002)
        self.configure(DeviceConfig(function="VOLT:DC", dc_resolution="4F"))   # autorange
        self.assertAlmostEqual(self.read()[0], 5.0, delta=0.002)

    def test_resolution_follows_the_integration_time(self):
        simulator.set_signal("SIM-1", DemoSignal("VOLT:DC", "V", 5.0, noise=0.003))
        self.configure(DeviceConfig(function="VOLT:DC", range=10, dc_resolution="4F"))
        for value in self.read(5):   # 0.02 NPLC in the 10 V range: steps of 1 mV
            self.assertAlmostEqual(value * 1000, round(value * 1000), places=6)

    def test_instrument_noise_shrinks_with_more_nplc(self):
        simulator.set_signal("SIM-1", DemoSignal("FRES", "Ω", 100.0))   # noise-free signal
        self.configure(DeviceConfig(function="FRES", range=100, dc_resolution="4S"))   # 1 NPLC
        fast = statistics.pstdev(self.read(20))
        self.configure(DeviceConfig(function="FRES", range=100, dc_resolution="6F"))   # 10 NPLC
        slow = statistics.pstdev(self.read(20))
        self.assertGreater(fast, slow)

    def test_cases_and_other_functions(self):
        simulator.set_signal("SIM-1", DemoSignal("RES", "kΩ", 4.7, case=CASE_OPEN))
        self.configure(DeviceConfig(function="RES", dc_resolution="4F"))
        self.assertEqual(self.read(), [OVERLOAD_VALUE])
        simulator.set_signal("SIM-1", DemoSignal("RES", "kΩ", 4.7))
        self.assertAlmostEqual(self.read()[0], 4700.0, delta=1.0)
        # an instrument measuring another quantity shows the fixed example values
        self.configure(DeviceConfig(function="VOLT:DC", dc_resolution="4F"))
        self.assertAlmostEqual(self.read()[0], 5.002, delta=0.002)

    def test_until_stable_waits_for_the_settling(self):
        simulator.set_signal("SIM-1", DemoSignal("VOLT:DC", "V", 5.0, noise=1e-5, start=3.0,
                                                 settle=1.0))
        info = discover(simulate=True)[0]
        session = Session([(info, DeviceConfig(function="VOLT:DC", dc_resolution="4F"))],
                          Plan(0.05, 20, Stability(10, 0.02, True)))
        session.start()
        events, deadline = [], time.monotonic() + 20
        while (session.running or not session.events.empty()) and time.monotonic() < deadline:
            try:
                events.append(session.events.get(timeout=0.1))
            except Exception:
                pass
        stable = [e for e in events if e.kind == "stable"]
        self.assertEqual(len(stable), 1)
        self.assertAlmostEqual(stable[0].data["value"], 5.0, delta=0.005)
        self.assertGreater(stable[0].data["after"], 3.0)    # not before the signal has settled
        first = next(e.reading.value for e in events if e.kind == "reading")
        self.assertLess(first, 4.5)


def record(demo: bool) -> MeasurementRecord:
    info = DeviceInfo("SIM-1", identification="HEWLETT-PACKARD,34401A,0,10-5-2",
                      calibration_message="Demo-1", simulated=demo)
    from datetime import datetime
    start = datetime(2026, 12, 15, 9, 0, 0).astimezone()
    readings = [Reading(0, i, start, i * 1.0, 5.0 + i * 1e-5, "+5E+00", "OK") for i in range(4)]
    return MeasurementRecord([DeviceRecord(info, DeviceConfig(), readings)], 1, 3,
                             started_at=start, finished_at=start, demo=demo)


class MarkingTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")

    def test_csv(self):
        out = Path(_TMP) / "marking.csv"
        write_csv(record(True), out, "intl")
        with out.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0][-1], "Mode")
        self.assertTrue(all(row[-1] == "DEMO" for row in rows[1:]))
        self.assertEqual(columns(record(False))[-1], "Raw value")   # real files unchanged

    def test_reports(self):
        mark = DEMO_MARK
        for writer in (write_report, write_txt):
            with self.subTest(writer=writer.__name__):
                out = Path(_TMP) / f"{writer.__name__}.txt"
                writer(record(True), out)
                lines = out.read_text(encoding="utf-8").splitlines()
                self.assertEqual(lines.count(mark), 2)              # at the top and the bottom
                self.assertLess(lines.index(mark), 5)
                writer(record(False), out)
                self.assertNotIn(mark, out.read_text(encoding="utf-8"))

    def test_german_mark(self):
        i18n.set_language("de")
        try:
            out = Path(_TMP) / "marking_de.txt"
            write_report(record(True), out)
            self.assertIn("*** DEMO – SIMULIERTE MESSWERTE, KEINE ECHTE MESSUNG ***",
                          out.read_text(encoding="utf-8"))
        finally:
            i18n.set_language("en")


class DemoWindowTests(unittest.TestCase):
    """Switching in the window, marking on screen and the demo folder."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.set_language("en")
        import hpmultitool.gui.main_window as mw
        cls.mw = mw
        cls.originals = (mw.QSettings, mw.discover, mw.QMessageBox.information)
        ini = str(Path(_TMP) / "settings.ini")
        mw.QSettings = lambda *a: QSettings(ini, QSettings.IniFormat)
        # no real serial ports in tests: "real" instruments = none found
        mw.discover = lambda include_all=False, simulate=False: (
            simulated_devices() if simulate else [])
        cls.messages = []
        mw.QMessageBox.information = staticmethod(lambda *a: cls.messages.append(a[-1]))

    @classmethod
    def tearDownClass(cls):
        cls.mw.QSettings, cls.mw.discover, cls.mw.QMessageBox.information = cls.originals

    def setUp(self):
        self.window = self.mw.MainWindow(simulate=True)
        self.window.show()
        self.wait(lambda: len(self.window.rows) == 2)

    def tearDown(self):
        self.window.shutdown()
        self.window.deleteLater()
        restore_default_signals()

    def wait(self, condition, timeout=30.0):
        end = time.monotonic() + timeout
        while not condition() and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condition())

    def test_marked_on_screen(self):
        window = self.window
        self.assertIn("[DEMO]", window.windowTitle())
        self.assertTrue(window.demo_banner.isVisible())
        self.assertTrue(window.header.demo_button.isChecked())
        self.assertTrue(window.header.demo_signals_button.isVisible())
        self.assertEqual(window.report_card.folder(), demo_output_dir())
        self.assertFalse(window.report_card.change_button.isEnabled())
        window.plan_card.duration.set_seconds(0)
        window.start_measurement()
        self.wait(lambda: not window.runner.busy)
        tile = window.results.tile(0)
        self.assertTrue(tile.value.demo)
        self.assertEqual(tile.value.property("demo"), True)

    def test_files_go_to_the_demo_folder(self):
        window = self.window
        storage = Path(_TMP) / "storage"
        window.report_card.set_folder(storage)
        window.report_card.title.setText("Demo run")
        before = set(demo_output_dir().iterdir())
        window.plan_card.duration.set_seconds(0)
        window.start_measurement()
        self.wait(lambda: not window.runner.busy)
        new = sorted(set(demo_output_dir().iterdir()) - before)
        self.assertEqual([f.suffix for f in new], [".csv", ".txt"])
        self.assertTrue(all(f.name.startswith("DEMO_") and f.stem.endswith("_Demo-run")
                            for f in new))
        self.assertFalse(storage.exists())        # never among real measurements
        self.assertIn(DEMO_MARK, new[1].read_text(encoding="utf-8"))

    def test_switch_off_and_on(self):
        window = self.window
        window.header.demo_button.click()          # off: real instruments (none in tests)
        self.wait(lambda: not window.rows)
        self.assertFalse(window.demo)
        self.assertFalse(window.demo_banner.isVisible())
        self.assertNotIn("[DEMO]", window.windowTitle())
        self.assertNotEqual(window.report_card.folder(), demo_output_dir())
        window.header.demo_button.click()          # on again
        self.wait(lambda: len(window.rows) == 2)
        self.assertTrue(window.demo and window.demo_banner.isVisible())

    def test_not_switched_while_measuring(self):
        window = self.window
        window.plan_card.duration.set_seconds(None)     # unlimited
        window.start_measurement()
        self.wait(lambda: window.runner.busy)
        self.assertFalse(window.header.demo_button.isEnabled())
        window.set_demo(False)
        self.assertTrue(window.demo)
        self.assertTrue(self.messages)
        window.runner.stop()
        self.wait(lambda: not window.runner.busy)
        self.assertTrue(window.header.demo_button.isEnabled())

    def test_dialog_changes_the_signal_at_once(self):
        window = self.window
        window.show_demo_dialog()
        editor = window.demo_dialog.editors["SIM-1"]
        editor.function.select_data("RES")
        editor.unit.select_data("kΩ")
        editor.nominal.setValue(2.2)
        signal = simulator.signal_for("SIM-1")
        self.assertEqual((signal.function, signal.unit, signal.nominal), ("RES", "kΩ", 2.2))
        self.assertEqual(load_signals()["SIM-1"].nominal, 2.2)     # stored in demo.json
        self.assertEqual(window.demo_dialog.tabs.tabText(0), "Demo-1")
        editor.nominal.lineEdit().setText("3,3")                  # decimal comma accepted
        self.assertEqual(editor.nominal.valueFromText("3,3"), 3.3)
        window.demo_dialog.close()


if __name__ == "__main__":
    unittest.main()
