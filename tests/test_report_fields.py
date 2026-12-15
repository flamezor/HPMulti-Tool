"""Report fields of v0.1.5: selection lists, purpose, test plan, incoming inspection, ID.

Also the test profile format V2 (V1 is still read) and that the CSV stays unchanged.
"""

import json
import os
import tempfile
import time
import unittest
import uuid
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp(prefix="hpmulti-fields-")
os.environ["XDG_DATA_HOME"] = _TMP
os.environ["APPDATA"] = _TMP

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hpmultitool import i18n  # noqa: E402
from hpmultitool.choice_lists import (LISTS_FORMAT, MAX_REMEMBERED, MODE_FIXED,  # noqa: E402
                                      MODE_REMEMBER, ChoiceLists, lists_path)
from hpmultitool.export import (MeasurementRecord, columns, purpose_text,  # noqa: E402
                                write_report, write_txt)
from hpmultitool.profiles import (PROFILE_FORMAT, PROFILE_FORMAT_V1, list_profiles,  # noqa: E402
                                  load_profile, profile_path, save_profile)

from hpmultitool.acquisition import Reading  # noqa: E402
from hpmultitool.export import DeviceRecord  # noqa: E402
from hpmultitool.functions import DeviceConfig  # noqa: E402
from hpmultitool.instrument import DeviceInfo  # noqa: E402

START = datetime(2026, 12, 14, 13, 34, 17).astimezone()
END = datetime(2026, 12, 14, 13, 36, 2).astimezone()


def make_record(**texts) -> MeasurementRecord:
    info = DeviceInfo("SIM-1", identification="HEWLETT-PACKARD,34401A,0,10-5-2",
                      calibration_message="DMM-1")
    readings = [Reading(0, i, START, 0.1 * i, v, f"{v:+.8E}", "OK")
                for i, v in enumerate((100.1, 100.2))]
    return MeasurementRecord([DeviceRecord(info, DeviceConfig(function="FRES"), readings)],
                             1, 0, **texts)

FIELDS = dict(title="Reel 7", purpose="incoming", goal="Cores symmetric?",
              test_object="196R226", test_plan="PA-0815", supplier="Cable Works Ltd",
              order_number="LS-4711", batch="C-12", operator="J. Doe")


class ChoiceListTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(_TMP) / "lists_test.json"
        self.path.unlink(missing_ok=True)

    def test_defaults(self):
        lists = ChoiceLists.load(self.path)       # missing file: empty lists
        self.assertEqual(lists.items("supplier"), [])
        self.assertEqual(lists.mode("test_object"), MODE_REMEMBER)
        self.assertEqual(lists.mode("operator"), MODE_REMEMBER)
        self.assertEqual(lists.mode("test_plan"), MODE_FIXED)
        self.assertEqual(lists.mode("supplier"), MODE_FIXED)

    def test_save_and_load(self):
        lists = ChoiceLists()
        lists.set_items("supplier", ["  Cable  Works ", "", "cable works", "Elektro AG"])
        self.assertEqual(lists.items("supplier"), ["Cable Works", "Elektro AG"])
        lists.save(self.path)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["format"], LISTS_FORMAT)
        again = ChoiceLists.load(self.path)
        self.assertEqual(again.items("supplier"), ["Cable Works", "Elektro AG"])
        self.assertEqual(again.mode("supplier"), MODE_FIXED)

    def test_broken_or_foreign_files_give_empty_lists(self):
        for content in ("{", "[]", json.dumps({"format": "OTHER", "lists": {}}),
                        json.dumps({"format": LISTS_FORMAT, "lists": {"supplier": "x",
                                                                       "unknown": {}}})):
            self.path.write_text(content, encoding="utf-8")
            lists = ChoiceLists.load(self.path)
            self.assertEqual(lists.items("supplier"), [], content)

    def test_remember_newest_first_without_duplicates(self):
        lists = ChoiceLists()
        for value in ("A", "B", "a", " ", "C"):
            lists.remember("test_object", value)
        self.assertEqual(lists.items("test_object"), ["C", "a", "B"])
        self.assertFalse(lists.remember("test_object", "C"))      # already first
        for n in range(MAX_REMEMBERED + 5):
            lists.remember("operator", f"N{n}")
        self.assertEqual(len(lists.items("operator")), MAX_REMEMBERED)

    def test_fixed_lists_take_no_typed_entries(self):
        lists = ChoiceLists()
        self.assertFalse(lists.remember("supplier", "Somebody"))
        self.assertEqual(lists.items("supplier"), [])


class ProfileFormatTests(unittest.TestCase):
    def test_v2_roundtrip_with_id_and_revision(self):
        plan = {"interval": 1, "purpose": "qa", "goal": "Symmetric?", "test_plan": "PA-1"}
        path = save_profile("Fields V2", plan, [])
        first = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(first["format"], PROFILE_FORMAT)
        self.assertEqual(first["revision"], 1)
        uuid.UUID(first["id"])
        save_profile("Fields V2", plan, [])
        second = load_profile(path)
        self.assertEqual((second["id"], second["revision"]), (first["id"], 2))
        self.assertEqual(second["plan"]["purpose"], "qa")
        self.assertEqual(second["plan"]["test_plan"], "PA-1")

    def test_v1_profile_is_still_read(self):
        path = profile_path("Old profile")
        path.write_text(json.dumps({"format": PROFILE_FORMAT_V1, "name": "Old profile",
                                    "plan": {"interval": 2, "goal": "Old goal"},
                                    "devices": []}), encoding="utf-8")
        self.assertIn("Old profile", [name for name, _ in list_profiles()])
        profile = load_profile(path)
        self.assertEqual(profile["plan"]["goal"], "Old goal")
        save_profile("Old profile", profile["plan"], [])      # saved again: now V2
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((data["format"], data["revision"]), (PROFILE_FORMAT, 2))


class ReportOutputTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")

    def tearDown(self):
        i18n.set_language("en")

    def record(self, **texts) -> MeasurementRecord:
        record = make_record(**texts)
        record.started_at, record.finished_at = START, END
        return record

    def test_measurement_id_is_unique(self):
        first, second = MeasurementRecord([], 1, 0), MeasurementRecord([], 1, 0)
        self.assertNotEqual(first.measurement_id, second.measurement_id)
        uuid.UUID(first.measurement_id)

    def test_compact_report_with_all_fields(self):
        record = self.record(**FIELDS)
        out = Path(_TMP) / "fields_report.txt"
        write_report(record, out)
        text = out.read_text(encoding="utf-8")
        for expected in ("Purpose:               Incoming inspection",
                         "Test plan:             PA-0815",
                         f"Measurement ID:        {record.measurement_id}",
                         "GOAL / QUESTION\n  Cores symmetric?",
                         "INCOMING INSPECTION / QA\n  Supplier:            Cable Works Ltd\n"
                         "  Order/delivery no.:  LS-4711\n  Batch / lot:         C-12",
                         "Test object:         196R226"):
            self.assertIn(expected, text)

    def test_detailed_report_with_all_fields(self):
        record = self.record(**FIELDS)
        out = Path(_TMP) / "fields_detail.txt"
        write_txt(record, out)
        text = out.read_text(encoding="utf-8")
        for expected in (f"Measurement ID:       {record.measurement_id}",
                         "Purpose:              Incoming inspection",
                         "Goal / question:      Cores symmetric?",
                         "Test plan:            PA-0815",
                         "Test object:          196R226",
                         "Supplier:             Cable Works Ltd",
                         "Order/delivery no.:   LS-4711",
                         "Batch / lot:          C-12"):
            self.assertIn(expected, text)

    def test_empty_fields_are_left_out_but_the_id_is_always_there(self):
        record = self.record()
        out = Path(_TMP) / "fields_empty.txt"
        write_report(record, out)
        text = out.read_text(encoding="utf-8")
        for absent in ("Purpose", "Test plan", "INCOMING", "Supplier", "Batch"):
            self.assertNotIn(absent, text)
        self.assertIn(record.measurement_id, text)
        write_txt(record, out)
        self.assertIn(record.measurement_id, out.read_text(encoding="utf-8"))

    def test_german_labels(self):
        i18n.set_language("de")
        record = self.record(**FIELDS)
        out = Path(_TMP) / "fields_de.txt"
        write_report(record, out)
        text = out.read_text(encoding="utf-8")
        for expected in ("Zweck:                 Wareneingangskontrolle", "Prüfplan:",
                         "Mess-ID:", "ZIEL / FRAGESTELLUNG", "WARENEINGANG / QS",
                         "  Lieferant:           Cable Works Ltd",
                         "  Bestell-/Liefer-Nr.: LS-4711", "  Charge / Los:        C-12"):
            self.assertIn(expected, text)
        self.assertEqual(purpose_text(""), "")
        self.assertEqual(purpose_text("unknown"), "")

    def test_csv_columns_are_unchanged(self):
        """The new fields are only in the reports: the CSV header is the one of v0.1.4."""
        self.assertEqual(columns(self.record(**FIELDS)), columns(self.record()))
        self.assertEqual(len(columns(self.record())), 15)


class ReportCardFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.set_language("en")

    def setUp(self):
        from hpmultitool.gui.report_card import ReportCard
        lists_path().unlink(missing_ok=True)
        self.ini = str(Path(_TMP) / "fields.ini")
        self.settings = QSettings(self.ini, QSettings.IniFormat)
        self.settings.clear()
        self.ReportCard = ReportCard
        self.card = ReportCard(self.settings)

    def tearDown(self):
        self.card.deleteLater()

    def fill(self, card):
        card.title.setText(FIELDS["title"])
        card.purpose.select_data(FIELDS["purpose"])
        for key in ("goal", "test_object", "test_plan", "supplier", "order_number", "batch",
                    "operator"):
            getattr(card, key).setText(FIELDS[key])

    def test_values_contain_all_fields(self):
        self.fill(self.card)
        values = self.card.values()
        for key, value in FIELDS.items():
            self.assertEqual(values[key], value, key)
        MeasurementRecord([], 1, 0, **values)       # all keys are record fields

    def test_typed_entries_are_remembered_only_in_remembering_lists(self):
        self.fill(self.card)
        self.assertTrue(self.card.remember_entries())
        lists = ChoiceLists.load()
        self.assertEqual(lists.items("test_object"), ["196R226"])
        self.assertEqual(lists.items("operator"), ["J. Doe"])
        self.assertEqual(lists.items("supplier"), [])
        self.assertEqual(lists.items("test_plan"), [])
        other = self.ReportCard(QSettings(self.ini, QSettings.IniFormat))
        self.assertEqual([other.test_object.itemText(i) for i in range(other.test_object.count())],
                         ["196R226"])
        self.assertEqual(other.test_object.text(), "")      # starts empty
        other.deleteLater()

    def test_fixed_list_offers_only_its_entries(self):
        self.card.lists.set_items("supplier", ["Cable Works Ltd", "Elektro AG"])
        self.card.show_lists()
        combo = self.card.supplier
        self.assertFalse(combo.isEditable())
        self.assertEqual([combo.itemText(i) for i in range(combo.count())],
                         ["–", "Cable Works Ltd", "Elektro AG"])
        self.assertEqual(combo.text(), "")
        combo.setText("elektro ag")                          # case does not matter
        self.assertEqual(combo.text(), "Elektro AG")
        combo.setText("From an old profile")                # kept although not in the list
        self.assertEqual(combo.text(), "From an old profile")
        combo.setText("")
        self.assertEqual(combo.text(), "")

    def test_operator_of_v014_is_moved_into_the_list(self):
        self.settings.setValue("report/operator", "M. Muster")
        card = self.ReportCard(self.settings)
        self.assertEqual(card.operator.text(), "M. Muster")
        self.assertEqual(ChoiceLists.load().items("operator"), ["M. Muster"])
        card.deleteLater()

    def test_profile_part(self):
        self.fill(self.card)
        data = self.card.profile_data()
        self.assertEqual(data, {"purpose": "incoming", "goal": "Cores symmetric?",
                                "test_plan": "PA-0815"})
        self.card.purpose.select_data("")
        self.card.goal.setText("")
        self.card.test_plan.setText("")
        self.card.apply_profile({"interval": 1})             # V1 profile: nothing changes
        self.assertEqual(self.card.profile_data()["purpose"], "")
        self.card.apply_profile(data)
        self.assertEqual(self.card.profile_data(), data)
        self.card.apply_profile({"purpose": "nonsense", "goal": "Old goal"})
        self.assertEqual(self.card.profile_data(), {"purpose": "", "goal": "Old goal",
                                                    "test_plan": "PA-0815"})

    def test_lists_dialog_edits(self):
        from hpmultitool.gui.lists_dialog import ListsDialog
        self.card.lists.set_items("supplier", ["B", "A"])
        dialog = ListsDialog(self.card.lists, "supplier")
        self.assertEqual(dialog.items(), ["B", "A"])
        self.assertIn("Fixed list", dialog.mode_hint.text())
        dialog.sort_button.click()
        self.assertEqual(dialog.items(), ["A", "B"])
        dialog.entries.setCurrentRow(1)
        dialog.up_button.click()
        self.assertEqual(dialog.items(), ["B", "A"])
        dialog.entries.item(0).setText("C")                  # renamed
        dialog.entries.item(1).setText("c")                  # duplicate, tidied up
        self.wait(lambda: dialog.items() == ["C"])
        dialog.choice.select_data("test_object")
        self.assertIn("typed in", dialog.mode_hint.text())
        dialog.add_button.click()
        dialog.entries.closePersistentEditor(dialog.entries.item(0))
        lists = dialog.lists()
        self.assertEqual(lists.items("supplier"), ["C"])
        self.assertEqual(lists.items("test_object"), ["New entry"])
        self.assertEqual(self.card.lists.items("supplier"), ["B", "A"])   # copy only
        dialog.deleteLater()

    def test_list_button_locked_while_measuring(self):
        self.card.set_running(True)
        self.assertFalse(self.card.lists_button.isEnabled())
        self.assertFalse(self.card.supplier.isEnabled())
        self.card.set_running(False)
        self.assertTrue(self.card.lists_button.isEnabled())

    def wait(self, condition, timeout=2.0):
        end = time.monotonic() + timeout
        while not condition() and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condition())


if __name__ == "__main__":
    unittest.main()
