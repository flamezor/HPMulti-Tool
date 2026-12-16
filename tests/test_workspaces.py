"""Workspaces (v0.1.5): model and file, report card, main window, profile rules, editor."""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp(prefix="hpmulti-ws-")
os.environ["XDG_DATA_HOME"] = _TMP
os.environ["APPDATA"] = _TMP
tempfile.tempdir = _TMP     # the demo folder lies in the temporary folder

from PySide6.QtCore import QEvent, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hpmultitool import i18n  # noqa: E402
from hpmultitool.demo import demo_output_dir  # noqa: E402
from hpmultitool.export import MeasurementRecord, write_report, write_txt  # noqa: E402
from hpmultitool.profiles import save_profile  # noqa: E402
from hpmultitool.simulator import simulated_devices  # noqa: E402
from hpmultitool.workspaces import (DEVELOPMENT, EXPERT, FIELD_KEYS, HIDDEN,  # noqa: E402
                                    INCOMING, OPTIONAL, QA, REQUIRED, UI_KEYS,
                                    WORKSPACES_FORMAT, Workspace, Workspaces, workspaces_path)


def wait(app, condition, timeout=30.0):
    end = time.monotonic() + timeout
    while not condition() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    return condition()


def dispose(window):
    """Close and really delete a window: left-over windows slow down every later style sheet."""
    window.shutdown()
    window.close()
    window.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)


class WorkspaceModelTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        self.path = Path(_TMP) / "ws_test.json"
        self.path.unlink(missing_ok=True)

    def test_delivered_workspaces(self):
        ws = Workspaces.load(self.path)          # no file yet
        self.assertEqual(ws.keys(), [INCOMING, QA, DEVELOPMENT, EXPERT])
        incoming = ws.get(INCOMING)
        self.assertEqual([k for k in FIELD_KEYS if incoming.state(k) == REQUIRED],
                         ["test_object", "supplier", "order_number", "batch", "operator"])
        self.assertTrue(incoming.needs_profile())
        self.assertEqual(incoming.default("purpose"), "incoming")
        qa = ws.get(QA)
        self.assertEqual([k for k in FIELD_KEYS if qa.state(k) == REQUIRED],
                         ["test_object", "test_plan", "operator"])
        self.assertEqual(qa.state("supplier"), HIDDEN)
        self.assertTrue(qa.needs_profile())
        dev = ws.get(DEVELOPMENT)
        self.assertFalse(dev.needs_profile())
        self.assertNotIn(REQUIRED, [dev.state(k) for k in FIELD_KEYS])
        self.assertEqual(dev.state("batch"), HIDDEN)
        expert = ws.get(EXPERT)
        self.assertTrue(all(expert.shows(k) for k in UI_KEYS))
        self.assertEqual({expert.state(k) for k in FIELD_KEYS}, {OPTIONAL})
        self.assertEqual([w.title() for w in ws.items],
                         ["Incoming goods", "QA", "Development", "Expert"])
        i18n.set_language("de")
        self.assertEqual([w.title() for w in ws.items],
                         ["Wareneingang", "QS", "Entwicklung", "Experte"])

    def test_save_and_load_keeps_unknown_keys(self):
        ws = Workspaces.load(self.path)
        ws.get(QA).ui["live_page"] = False
        ws.get(QA).name = "QS Halle 2"
        ws.get(QA).extra["password_hash"] = "for later"
        ws.extra["later"] = {"x": 1}
        custom = ws.add(ws.get(DEVELOPMENT), "Lab")
        ws.save(self.path)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["format"], WORKSPACES_FORMAT)
        self.assertEqual(data["later"], {"x": 1})
        again = Workspaces.load(self.path)
        self.assertEqual(again.keys(), [INCOMING, QA, DEVELOPMENT, custom.key, EXPERT])
        qa = again.get(QA)
        self.assertFalse(qa.shows("live_page"))
        self.assertEqual((qa.title(), qa.extra["password_hash"]), ("QS Halle 2", "for later"))
        self.assertEqual(again.get(custom.key).title(), "Lab")
        again.save(self.path)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["later"], {"x": 1})

    def test_broken_or_foreign_files_give_the_delivered_workspaces(self):
        for content in ("{", "[]", json.dumps({"format": "OTHER", "workspaces": []}),
                        json.dumps({"format": WORKSPACES_FORMAT, "workspaces": "x"})):
            self.path.write_text(content, encoding="utf-8")
            self.assertEqual(Workspaces.load(self.path).keys(), [INCOMING, QA, DEVELOPMENT,
                                                                 EXPERT], content)

    def test_missing_workspaces_are_added_and_the_expert_cannot_be_restricted(self):
        self.path.write_text(json.dumps({"format": WORKSPACES_FORMAT, "workspaces": [
            {"key": EXPERT, "ui": {"live_page": False}, "fields": {"title": REQUIRED},
             "profile_required": True},
            {"key": QA, "fields": {"title": "nonsense", "note": REQUIRED}},
            "not a workspace", {"name": "no key"}]}), encoding="utf-8")
        ws = Workspaces.load(self.path)
        self.assertEqual(ws.keys(), [QA, INCOMING, DEVELOPMENT, EXPERT])
        expert = ws.get(EXPERT)
        self.assertTrue(expert.shows("live_page"))
        self.assertEqual(expert.state("title"), OPTIONAL)
        self.assertFalse(expert.needs_profile())
        qa = ws.get(QA)
        self.assertEqual((qa.state("title"), qa.state("note")), (OPTIONAL, REQUIRED))
        self.assertEqual(qa.state("test_plan"), REQUIRED)     # delivered setting kept
        self.assertEqual(ws.get("unknown").key, EXPERT)

    def test_add_copy_remove(self):
        ws = Workspaces()
        copy = ws.add(ws.get(EXPERT), "Copy")
        self.assertFalse(copy.expert)
        self.assertNotEqual(copy.key, EXPERT)
        self.assertEqual(ws.items[-1].key, EXPERT)          # the expert stays last
        new = ws.add(None, "Empty")
        self.assertEqual({new.state(k) for k in FIELD_KEYS}, {OPTIONAL})
        self.assertFalse(ws.remove(QA))
        self.assertTrue(ws.remove(new.key))
        self.assertNotIn(new.key, ws.keys())

    def test_workspace_in_the_reports(self):
        record = MeasurementRecord([], 1, 0, workspace="Incoming goods")
        out = Path(_TMP) / "ws_report.txt"
        write_report(record, out)
        self.assertIn("Workspace:             Incoming goods", out.read_text(encoding="utf-8"))
        write_txt(record, out)
        self.assertIn("Workspace:            Incoming goods", out.read_text(encoding="utf-8"))
        i18n.set_language("de")
        write_report(record, out)
        self.assertIn("Arbeitsbereich:        Incoming goods", out.read_text(encoding="utf-8"))
        i18n.set_language("en")
        write_report(MeasurementRecord([], 1, 0), out)
        self.assertNotIn("Workspace", out.read_text(encoding="utf-8"))


class ReportCardWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.set_language("en")

    def setUp(self):
        from hpmultitool.gui.report_card import ReportCard
        self.settings = QSettings(str(Path(_TMP) / "card_ws.ini"), QSettings.IniFormat)
        self.settings.clear()
        self.card = ReportCard(self.settings)
        self.card.show()
        self.workspaces = Workspaces()

    def tearDown(self):
        self.card.deleteLater()

    def test_hidden_required_and_defaults(self):
        self.card.supplier.setText("Old supplier")
        self.card.apply_workspace(self.workspaces.get(QA))
        self.assertFalse(self.card.rows["supplier"].isVisible())
        self.assertFalse(self.card.incoming_label.isVisible())
        self.assertEqual(self.card.values()["supplier"], "")      # hidden: not in the report
        self.assertEqual(self.card.purpose.currentData(), "qa")
        self.assertTrue(self.card.rows["test_plan"].label.text().endswith(" *"))
        self.assertEqual(self.card.test_object.lineEdit().placeholderText(), "required")
        self.assertEqual(self.card.missing_required(),
                         ["Test object / article", "Test plan / instruction",
                          "Name / department"])
        self.assertFalse(self.card.lists_button.isVisible())
        self.card.test_object.setText("196R226")
        self.card.test_plan.setText("PA-1")
        self.card.operator.setText("J. Doe")
        self.assertEqual(self.card.missing_required(), [])

    def test_expert_shows_everything(self):
        self.card.apply_workspace(self.workspaces.get(QA))
        self.card.apply_workspace(self.workspaces.get(EXPERT))
        self.assertTrue(all(row.isVisible() for row in self.card.rows.values()))
        self.assertTrue(self.card.lists_button.isVisible())
        self.assertEqual(self.card.missing_required(), [])
        self.assertEqual(self.card.purpose.currentData(), "")
        self.assertEqual(self.card.test_object.lineEdit().placeholderText(), "optional")
        self.assertFalse(self.card.rows["test_plan"].label.text().endswith("*"))

    def test_required_temperature_and_text_defaults(self):
        ws = Workspace("custom", name="Custom")
        ws.fields["ambient_temperature"] = REQUIRED
        ws.defaults = {"supplier": "Cable Works", "title": "Routine"}
        self.card.apply_workspace(ws)
        self.assertEqual(self.card.missing_required(), ["Ambient temp. (°C)"])
        self.card.temperature.setText("-")             # incomplete: still missing
        self.assertEqual(self.card.missing_required(), ["Ambient temp. (°C)"])
        self.card.temperature.setText("21,5")
        self.assertEqual(self.card.missing_required(), [])
        self.assertEqual((self.card.title.text(), self.card.supplier.text()),
                         ("Routine", "Cable Works"))


class WorkspaceWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)   # windows of other tests
        i18n.set_language("en")
        import hpmultitool.gui.main_window as mw
        import hpmultitool.gui.sidebar_cards as cards
        cls.mw, cls.cards = mw, cards
        cls.originals = (mw.QSettings, mw.QMessageBox.information)
        cls.ini = str(Path(_TMP) / "ws_settings.ini")
        mw.QSettings = lambda *a: QSettings(cls.ini, QSettings.IniFormat)
        cls.messages = []
        mw.QMessageBox.information = staticmethod(lambda *a: cls.messages.append(a[-1]))

    @classmethod
    def tearDownClass(cls):
        cls.mw.QSettings, cls.mw.QMessageBox.information = cls.originals

    def setUp(self):
        QSettings(self.ini, QSettings.IniFormat).clear()
        workspaces_path().unlink(missing_ok=True)
        self.messages.clear()
        self.window = self.open()

    def open(self):
        window = self.mw.MainWindow(simulate=False, devices=simulated_devices())
        window.show()
        self.assertTrue(wait(self.app, lambda: len(window.rows) == 2))
        return window

    def tearDown(self):
        dispose(self.window)

    def test_first_start_is_the_expert_workspace(self):
        window = self.window
        self.assertEqual(window.workspace_key, EXPERT)
        self.assertTrue(window.header.demo_button.isVisible())
        self.assertTrue(window.header.workspaces_button.isVisible())
        self.assertTrue(window.profile_card.delete_button.isVisible())
        self.assertEqual([window.header.workspace_combo.itemData(i) for i in
                          range(window.header.workspace_combo.count())],
                         [INCOMING, QA, DEVELOPMENT, EXPERT])

    def test_incoming_goods_needs_fields_and_a_profile(self):
        window = self.window
        window.header.workspace_combo.select_data(INCOMING)
        self.assertEqual(window.workspace_key, INCOMING)
        self.assertFalse(window.header.demo_button.isVisible())
        self.assertFalse(window.header.workspaces_button.isVisible())
        self.assertFalse(window.profile_card.delete_button.isVisible())
        self.assertFalse(window.report_card.lists_button.isVisible())
        self.assertEqual(window.report_card.purpose.currentData(), "incoming")
        window.plan_card.duration.set_seconds(0)
        window.start_measurement()
        self.assertFalse(window.runner.busy)
        self.assertIn("Supplier", self.messages[-1])
        self.assertIn("load a test profile", self.messages[-1])

        card = window.report_card
        card.lists.set_items("supplier", ["Cable Works"])
        card.show_lists()
        for key, value in (("test_object", "196R226"), ("supplier", "Cable Works"),
                           ("order_number", "LS-1"), ("batch", "C-1"), ("operator", "J. Doe")):
            getattr(card, key).setText(value)
        folder = Path(_TMP) / "incoming"
        card.set_folder(folder)
        window.profile_card.set_current("Cable test")
        window.start_measurement()
        self.assertTrue(window.runner.busy)
        self.assertFalse(window.header.workspace_combo.isEnabled())
        self.assertTrue(wait(self.app, lambda: not window.runner.busy))
        report = next(folder.glob("*.txt")).read_text(encoding="utf-8")
        self.assertIn("Workspace:             Incoming goods", report)
        self.assertIn("Supplier:            Cable Works", report)

    def test_workspace_is_remembered(self):
        self.window.header.workspace_combo.select_data(QA)
        dispose(self.window)
        self.window = self.open()
        self.assertEqual(self.window.workspace_key, QA)
        self.assertEqual(self.window.report_card.purpose.currentData(), "qa")
        self.assertFalse(self.window.report_card.rows["batch"].isVisible())

    def test_not_switched_while_measuring(self):
        window = self.window
        window.plan_card.duration.set_seconds(None)
        window.start_measurement()
        self.assertTrue(wait(self.app, lambda: window.runner.busy))
        window.select_workspace(DEVELOPMENT)
        self.assertEqual(window.workspace_key, EXPERT)
        self.assertEqual(window.header.workspace_combo.currentData(), EXPERT)
        window.runner.stop()
        self.assertTrue(wait(self.app, lambda: not window.runner.busy))

    def test_hidden_parts(self):
        window = self.window
        ws = window.workspaces.add(None, "Minimal")
        ws.ui.update({key: False for key in UI_KEYS})
        window.select_workspace(ws.key)
        self.assertFalse(window.profile_card.isVisible())
        self.assertFalse(window.export_card.isVisible())
        self.assertFalse(window.settings_area.isVisible())
        self.assertFalse(window.plan_card.mode_row.isVisible())
        self.assertFalse(window.plan_card.stability_editor.isVisible())
        self.assertFalse(any(button.isVisible() for button in window.header.page_buttons))
        tabs = window.results.tabs
        self.assertEqual([tabs.isTabVisible(i) for i in range(tabs.count())],
                         [True, False, False, False])
        window.select_workspace(EXPERT)
        self.assertTrue(window.profile_card.isVisible() and window.settings_area.isVisible())
        self.assertTrue(all(tabs.isTabVisible(i) for i in range(tabs.count())))

    def test_instrument_id_only_in_the_expert_workspace(self):
        from hpmultitool.gui.advanced_dialog import AdvancedDialog
        info = self.window.devices[0]
        dialog = AdvancedDialog(info, [], id_allowed=False)
        self.assertFalse(dialog.new_id.isEnabled())
        dialog.confirm.setChecked(True)
        dialog.new_id.setText("NEW-ID")
        self.assertFalse(dialog.write_button.isEnabled())
        # the dialog reads the instrument in the background: let it finish before deleting
        self.assertTrue(wait(self.app, lambda: not dialog._tasks))
        dialog.deleteLater()
        dialog = AdvancedDialog(info, [], id_allowed=True)
        self.assertTrue(dialog.new_id.isEnabled())
        self.assertTrue(wait(self.app, lambda: not dialog._tasks))
        dialog.deleteLater()

    def test_profiles_are_not_overwritten_outside_the_expert_workspace(self):
        save_profile("Existing", {}, [])
        card = self.window.profile_card
        originals = (self.cards.QInputDialog.getText, self.cards.QMessageBox.information,
                     self.cards.QMessageBox.question)
        shown = []
        try:
            self.cards.QInputDialog.getText = staticmethod(lambda *a, **k: ("existing", True))
            self.cards.QMessageBox.information = staticmethod(lambda *a: shown.append(a[-1]))
            self.cards.QMessageBox.question = staticmethod(
                lambda *a: self.cards.QMessageBox.Yes)
            self.assertEqual(card.ask_name(), "existing")        # expert: overwrite
            card.set_expert(False)
            self.assertIsNone(card.ask_name())
            self.assertIn("already exists", shown[-1])
            self.cards.QInputDialog.getText = staticmethod(lambda *a, **k: ("Brand new", True))
            self.assertEqual(card.ask_name(), "Brand new")
        finally:
            (self.cards.QInputDialog.getText, self.cards.QMessageBox.information,
             self.cards.QMessageBox.question) = originals

    def test_demo_stays_on_outside_the_expert_workspace(self):
        window = self.mw.MainWindow(simulate=True)
        window.show()
        try:
            self.assertTrue(wait(self.app, lambda: len(window.rows) == 2))
            window.select_workspace(DEVELOPMENT)
            self.assertTrue(window.demo and window.demo_banner.isVisible())
            self.assertFalse(window.header.demo_button.isVisible())
            self.assertFalse(window.header.demo_signals_button.isVisible())
            window.plan_card.duration.set_seconds(0)
            window.start_measurement()
            self.assertTrue(wait(self.app, lambda: not window.runner.busy))
            report = sorted(demo_output_dir().glob("*.txt"))[-1].read_text(encoding="utf-8")
            self.assertIn("Workspace:             Development", report)
        finally:
            dispose(window)


class WorkspaceDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.set_language("en")

    def test_edit_copy_delete_reset(self):
        from hpmultitool.gui.workspace_dialog import WorkspaceDialog
        original = Workspaces()
        dialog = WorkspaceDialog(original)
        dialog.list.setCurrentRow(1)                         # QA
        dialog.name.setText("QA hall 2")
        dialog.name.textEdited.emit("QA hall 2")
        dialog.parts["live_page"].setChecked(False)
        dialog.states["note"].select_data(REQUIRED)
        dialog.defaults["supplier"].setText("Cable Works")
        dialog.profile_required.setChecked(False)
        self.assertEqual(dialog.list.item(1).text(), "QA hall 2")
        dialog.copy_button.click()                           # copy of QA, before the expert
        self.assertEqual(dialog.list.currentRow(), 3)
        self.assertEqual(dialog.name.text(), "Copy of QA hall 2")
        self.assertTrue(dialog.delete_button.isEnabled())
        dialog.add_button.click()
        dialog.delete_button.click()                         # the new empty one again
        dialog.list.setCurrentRow(4)                         # expert: not editable
        self.assertFalse(dialog.name.isEnabled())
        self.assertFalse(dialog.delete_button.isEnabled())
        dialog.list.setCurrentRow(2)                         # development: reset
        dialog.parts["tab_log"].setChecked(False)
        dialog.reset_button.click()
        result = dialog.workspaces()
        self.assertEqual(len(result.items), 5)
        qa = result.get(QA)
        self.assertEqual(qa.title(), "QA hall 2")
        self.assertFalse(qa.shows("live_page"))
        self.assertEqual(qa.state("note"), REQUIRED)
        self.assertEqual(qa.default("supplier"), "Cable Works")
        self.assertFalse(qa.needs_profile())
        self.assertEqual(result.items[3].title(), "Copy of QA hall 2")
        self.assertEqual(result.items[3].state("note"), REQUIRED)
        self.assertTrue(result.get(DEVELOPMENT).shows("tab_log"))
        self.assertEqual(original.get(QA).title(), "QA")     # the original is unchanged
        dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()
