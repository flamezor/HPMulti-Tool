"""Export / import package (v0.1.5): file, merge rules, backup, window flow."""

import json
import os
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp(prefix="hpmulti-package-")
os.environ["XDG_DATA_HOME"] = _TMP
os.environ["APPDATA"] = _TMP
tempfile.tempdir = _TMP     # the demo folder lies in the temporary folder

from PySide6.QtCore import QEvent, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialogButtonBox  # noqa: E402

from hpmultitool import i18n  # noqa: E402
from hpmultitool.choice_lists import ChoiceLists, lists_path  # noqa: E402
from hpmultitool.package import (CONFLICT, MANIFEST, MAX_BACKUPS, NEW, OLDER,  # noqa: E402
                                 PACKAGE_FORMAT, SAME, UPDATE, apply_package, backup,
                                 backups_dir, build_package, conflicts, plan_profiles,
                                 read_package)
from hpmultitool.paths import data_dir  # noqa: E402
from hpmultitool.profiles import (PROFILE_FORMAT_V1, load_profile, profile_path,  # noqa: E402
                                  save_profile)
from hpmultitool.simulator import simulated_devices  # noqa: E402
from hpmultitool.workspaces import (EXPERT, INCOMING, REQUIRED, Workspaces,  # noqa: E402
                                    workspaces_path)

SETTINGS = {"loop_templates": {"custom": [["Reel", ["a", "b"]]], "hidden": []},
            "csv_format": "intl"}


def wait(app, condition, timeout=30.0):
    end = time.monotonic() + timeout
    while not condition() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    return condition()


def dispose(window):
    window.shutdown()
    window.close()
    window.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def profile(name, **plan):
    return save_profile(name, dict(plan), [{"id": "T034", "use": True, "config": {}}])


class DataFolder:
    """Every test gets its own data folder (profiles, lists, workspaces, backups)."""

    def use_new_data_folder(self):
        self._env = os.environ.get("XDG_DATA_HOME"), os.environ.get("APPDATA")
        folder = tempfile.mkdtemp(dir=_TMP)
        os.environ["XDG_DATA_HOME"] = os.environ["APPDATA"] = folder
        return Path(folder)

    def restore_data_folder(self):
        os.environ["XDG_DATA_HOME"], os.environ["APPDATA"] = self._env

    def move_to_other_computer(self):
        """A fresh data folder, as on another computer."""
        os.environ["XDG_DATA_HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(dir=_TMP)


class PackageFileTests(DataFolder, unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        self.use_new_data_folder()
        self.zip = Path(tempfile.mkdtemp(dir=_TMP)) / "setup.zip"

    def tearDown(self):
        self.restore_data_folder()

    def setup_here(self):
        profile("111A222", goal="cable")
        profile("111A333")
        workspaces = Workspaces()
        workspaces.add(workspaces.get(INCOMING), "Incoming hall 2")
        workspaces.get(INCOMING).fields["batch"] = REQUIRED
        workspaces.extra["later"] = {"kept": True}
        workspaces.save()
        lists = ChoiceLists()
        lists.set_items("supplier", ["Acme", "Beta"])
        lists.save()
        return workspaces, lists

    def write_zip(self, members: dict):
        with zipfile.ZipFile(self.zip, "w") as archive:
            for name, data in members.items():
                archive.writestr(name, data if isinstance(data, str) else json.dumps(data))
        return self.zip

    def test_export_and_import_on_another_computer(self):
        workspaces, lists = self.setup_here()
        build_package(self.zip, SETTINGS)
        self.move_to_other_computer()
        package = read_package(self.zip)
        self.assertEqual(sorted(p["name"] for p in package.profiles), ["111A222", "111A333"])
        self.assertFalse(package.newer)
        self.assertEqual(package.notes, [])
        actions = plan_profiles(package)
        self.assertEqual({a.kind for a in actions}, {NEW})
        written = apply_package(package, actions, full=True)
        self.assertEqual(sorted(written), ["111A222", "111A333"])
        self.assertEqual(load_profile(profile_path("111A222"))["plan"], {"goal": "cable"})
        imported = Workspaces.load()
        self.assertEqual([ws.name for ws in imported.items],
                         [ws.name for ws in workspaces.items])
        self.assertEqual(imported.get(INCOMING).fields["batch"], REQUIRED)
        self.assertEqual(imported.extra, {"later": {"kept": True}})
        self.assertEqual(ChoiceLists.load().items("supplier"), ["Acme", "Beta"])
        self.assertEqual(package.settings, SETTINGS)

    def test_package_has_no_paths_window_or_readings(self):
        self.setup_here()
        build_package(self.zip, SETTINGS)
        with zipfile.ZipFile(self.zip) as archive:
            names = sorted(archive.namelist())
            text = "".join(archive.read(name).decode("utf-8") for name in names)
        self.assertEqual(names, ["lists.json", MANIFEST, "profiles/111A222.json",
                                 "profiles/111A333.json", "settings.json", "workspaces.json"])
        self.assertNotIn(str(data_dir()), text)
        self.assertNotIn("geometry", text)
        manifest = json.loads(zipfile.ZipFile(self.zip).read(MANIFEST))
        self.assertEqual(manifest["format"], PACKAGE_FORMAT)
        self.assertEqual(manifest["contents"]["profiles"], 2)

    def test_higher_revision_updates_the_same_profile(self):
        profile("111A222", goal="old")
        build_package(self.zip, SETTINGS)                       # revision 1
        profile("111A222", goal="new")                          # revision 2 here
        newer = Path(tempfile.mkdtemp(dir=_TMP)) / "newer.zip"
        build_package(newer, SETTINGS)
        profile_path("111A222").write_text(                     # back to revision 1
            json.dumps(json.loads(zipfile.ZipFile(self.zip).read("profiles/111A222.json"))))
        actions = plan_profiles(read_package(newer))
        self.assertEqual([(a.kind, a.local_revision, a.revision) for a in actions],
                         [(UPDATE, 1, 2)])
        self.assertEqual(apply_package(read_package(newer), actions, full=False), ["111A222"])
        data = load_profile(profile_path("111A222"))
        self.assertEqual((data["revision"], data["plan"]), (2, {"goal": "new"}))

    def test_same_or_older_revision_is_left_as_it_is(self):
        profile("111A222", goal="old")
        build_package(self.zip, SETTINGS)
        self.assertEqual([a.kind for a in plan_profiles(read_package(self.zip))], [SAME])
        profile("111A222", goal="newer here")
        actions = plan_profiles(read_package(self.zip))
        self.assertEqual([(a.kind, a.local_revision, a.revision) for a in actions],
                         [(OLDER, 2, 1)])
        self.assertEqual(apply_package(read_package(self.zip), actions, full=False), [])
        self.assertEqual(load_profile(profile_path("111A222"))["plan"], {"goal": "newer here"})

    def test_other_profile_with_the_same_name_stops_the_whole_import(self):
        self.setup_here()
        build_package(self.zip, SETTINGS)
        self.move_to_other_computer()
        profile("111a222", goal="made here")           # same name for Windows, other ID
        package = read_package(self.zip)
        actions = plan_profiles(package)
        self.assertEqual([a.name for a in conflicts(actions)], ["111A222"])
        self.assertEqual({a.kind for a in actions}, {CONFLICT, NEW})
        with self.assertRaises(ValueError):
            apply_package(package, actions, full=True)
        self.assertFalse(profile_path("111A333").exists())
        self.assertFalse(workspaces_path().exists())
        self.assertFalse(lists_path().exists())
        self.assertEqual(load_profile(profile_path("111a222"))["plan"], {"goal": "made here"})

    def test_unreadable_files_are_refused(self):
        self.zip.write_text("no zip")
        with self.assertRaises(ValueError):
            read_package(self.zip)
        self.write_zip({"profiles/a.json": "{}"})                      # no package.json
        with self.assertRaises(ValueError):
            read_package(self.zip)
        self.write_zip({MANIFEST: {"format": "SOMETHING_ELSE"}})
        with self.assertRaises(ValueError):
            read_package(self.zip)
        self.write_zip({MANIFEST: {"format": PACKAGE_FORMAT}})          # empty package
        with self.assertRaises(ValueError):
            read_package(self.zip)
        self.zip.write_bytes(b"PK\x03\x04" + b"\x00" * 40)               # broken zip
        with self.assertRaises(ValueError):
            read_package(self.zip)
        with self.assertRaises(ValueError):
            read_package(self.zip.with_name("missing.zip"))

    def test_package_of_a_later_version(self):
        self.write_zip({
            MANIFEST: {"format": "HPMULTITOOL_PACKAGE_V2", "app_version": "9.0.0"},
            "profiles/old.json": {"format": PROFILE_FORMAT_V1, "name": "old", "plan": {},
                                  "devices": []},
            "profiles/future.json": {"format": "HPMULTITOOL_PROFILE_V7", "name": "future"},
            "profiles/broken.json": "{",
            "workspaces.json": {"format": "HPMULTITOOL_WORKSPACES_V3", "workspaces": []},
            "lists.json": {"format": "HPMULTITOOL_LISTS_V1",
                           "lists": {"supplier": {"mode": "fixed", "items": ["Acme"]}}},
            "settings.json": {"format": "HPMULTITOOL_SETTINGS_V1", "csv_format": "xx",
                              "loop_templates": []},
        })
        package = read_package(self.zip)
        self.assertTrue(package.newer)
        self.assertEqual([p["name"] for p in package.profiles], ["old"])
        self.assertIsNone(package.workspaces)
        self.assertIsNotNone(package.lists)
        self.assertEqual(package.settings, {"loop_templates": {}, "csv_format": ""})
        notes = "\n".join(package.notes)
        self.assertIn("future.json: written by a later version", notes)
        self.assertIn("broken.json: not readable", notes)
        self.assertIn("Workspaces: written by a later version", notes)
        apply_package(package, plan_profiles(package), full=True)
        self.assertEqual(load_profile(profile_path("old"))["format"], PROFILE_FORMAT_V1)
        self.assertFalse(workspaces_path().exists())
        self.assertEqual(ChoiceLists.load().items("supplier"), ["Acme"])

    def test_v1_profiles_without_an_id(self):
        old = {"format": PROFILE_FORMAT_V1, "name": "Cable", "plan": {"interval": 1},
               "devices": []}
        self.write_zip({MANIFEST: {"format": PACKAGE_FORMAT}, "profiles/Cable.json": old})
        package = read_package(self.zip)
        self.assertEqual([a.kind for a in plan_profiles(package)], [NEW])
        apply_package(package, plan_profiles(package), full=False)
        self.assertEqual([a.kind for a in plan_profiles(package)], [SAME])   # identical
        profile("Cable", interval=2)                                         # now V2
        self.assertEqual([a.kind for a in plan_profiles(package)], [CONFLICT])

    def test_profiles_only_import_keeps_workspaces_and_lists(self):
        self.setup_here()
        build_package(self.zip, SETTINGS)
        self.move_to_other_computer()
        package = read_package(self.zip)
        self.assertTrue(package.has_setup)
        apply_package(package, plan_profiles(package), full=False)
        self.assertTrue(profile_path("111A333").exists())
        self.assertFalse(workspaces_path().exists())
        self.assertFalse(lists_path().exists())

    def test_backup_keeps_the_newest(self):
        self.setup_here()
        folder = backups_dir()
        for day in range(1, 13):
            (folder / f"backup_202601{day:02d}_080000.zip").write_text("old")
        path = backup(SETTINGS)
        self.assertEqual(path.parent, folder)
        backups = sorted(folder.glob("backup_*.zip"))
        self.assertEqual(len(backups), MAX_BACKUPS)
        self.assertEqual(backups[-1], path)
        self.assertEqual(len(read_package(path).profiles), 2)
        second = backup(SETTINGS)                      # same second: a second file
        self.assertNotEqual(second, path)

    def test_lists_and_workspaces_from_data(self):
        workspaces, lists = self.setup_here()
        self.assertEqual(Workspaces.from_data(workspaces.to_data()).to_data(),
                         workspaces.to_data())
        self.assertEqual(ChoiceLists.from_data(lists.to_data()).to_data(), lists.to_data())
        self.assertEqual(len(Workspaces.from_data(None).items), 4)
        self.assertEqual(ChoiceLists.from_data([]).items("supplier"), [])


class PackageWindowTests(DataFolder, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)   # windows of other tests
        i18n.set_language("en")
        import hpmultitool.gui.main_window as mw
        import hpmultitool.gui.package_dialog as dialog
        cls.mw, cls.dialog = mw, dialog
        cls.originals = (mw.QSettings, mw.QMessageBox.information, mw.QMessageBox.critical,
                         mw.QMessageBox.question, dialog.PackageDialog.exec,
                         mw.QFileDialog.getSaveFileName)
        cls.ini = str(Path(_TMP) / "package_settings.ini")
        mw.QSettings = lambda *a: QSettings(cls.ini, QSettings.IniFormat)
        cls.messages, cls.errors, cls.dialogs = [], [], []
        mw.QMessageBox.information = staticmethod(lambda *a: cls.messages.append(a[-1]))
        mw.QMessageBox.critical = staticmethod(lambda *a: cls.errors.append(a[-1]))
        mw.QMessageBox.question = staticmethod(lambda *a: mw.QMessageBox.Yes)

        def exec_dialog(self):
            cls.dialogs.append(self)
            return 1 if self.button_box.button(QDialogButtonBox.Ok).isEnabled() else 0
        dialog.PackageDialog.exec = exec_dialog

    @classmethod
    def tearDownClass(cls):
        (cls.mw.QSettings, cls.mw.QMessageBox.information, cls.mw.QMessageBox.critical,
         cls.mw.QMessageBox.question, cls.dialog.PackageDialog.exec,
         cls.mw.QFileDialog.getSaveFileName) = cls.originals

    def setUp(self):
        self.use_new_data_folder()
        QSettings(self.ini, QSettings.IniFormat).clear()
        self.messages.clear()
        self.errors.clear()
        self.dialogs.clear()
        self.zip = Path(tempfile.mkdtemp(dir=_TMP)) / "setup.zip"
        self.window = None

    def tearDown(self):
        if self.window is not None:
            dispose(self.window)
        self.restore_data_folder()

    def open(self, workspace=EXPERT):
        QSettings(self.ini, QSettings.IniFormat).setValue("ui/workspace", workspace)
        window = self.mw.MainWindow(simulate=False, devices=simulated_devices())
        window.show()
        self.assertTrue(wait(self.app, lambda: len(window.rows) == 2))
        self.window = window
        return window

    def expert_package(self):
        """A package made by the expert on another computer."""
        here = os.environ["XDG_DATA_HOME"]
        self.move_to_other_computer()
        profile("111A222", goal="article")
        workspaces = Workspaces()
        workspaces.add(workspaces.get(INCOMING), "Incoming hall 2")
        workspaces.save()
        lists = ChoiceLists()
        lists.set_items("supplier", ["Acme"])
        lists.save()
        build_package(self.zip, SETTINGS)
        os.environ["XDG_DATA_HOME"] = os.environ["APPDATA"] = here
        return self.zip

    def test_buttons_per_workspace(self):
        window = self.open()
        self.assertTrue(window.header.package_button.isVisible())
        self.assertTrue(window.profile_card.import_button.isVisible())
        window.header.workspace_combo.select_data(INCOMING)
        self.assertFalse(window.header.package_button.isVisible())
        self.assertTrue(window.profile_card.import_button.isVisible())

    def test_full_import_in_expert(self):
        path = self.expert_package()
        window = self.open()
        self.assertEqual(window.csv_format, "de")
        self.assertTrue(window.import_package(full=True, path=path))
        self.assertEqual(self.errors, [])
        self.assertIn("Incoming hall 2", [window.header.workspace_combo.itemText(i) for i in
                                          range(window.header.workspace_combo.count())])
        self.assertEqual(window.report_card.lists.items("supplier"), ["Acme"])
        self.assertIsNotNone(window.plan_card.templates.find("Reel"))
        self.assertEqual(window.csv_format, "intl")
        self.assertEqual([window.profile_card.combo.itemText(i)
                          for i in range(1, window.profile_card.combo.count())], ["111A222"])
        self.assertEqual(len(list(backups_dir().glob("backup_*.zip"))), 1)
        reopened = json.loads(QSettings(self.ini, QSettings.IniFormat).value("loop/templates"))
        self.assertEqual(reopened["custom"], [["Reel", ["a", "b"]]])

    def test_incoming_goods_imports_only_profiles(self):
        path = self.expert_package()
        window = self.open(INCOMING)
        self.assertFalse(window.import_package(full=True, path=path))   # Expert only
        self.assertEqual(self.dialogs, [])
        self.assertTrue(window.import_package(full=False, path=path))
        self.assertIn("Only the test profiles are imported",
                      " ".join(label.text() for label in
                               self.dialogs[0].findChildren(self.mw.QLabel)))
        self.assertTrue(profile_path("111A222").exists())
        self.assertFalse(workspaces_path().exists())
        self.assertEqual(window.report_card.lists.items("supplier"), [])
        self.assertEqual(window.csv_format, "de")
        # the article profile is chosen by its name
        window.profile_card.refresh(select="111A222")
        window.profile_card.load_button.click()
        self.assertEqual(window.current_profile, "111A222")
        self.assertEqual(window.report_card.goal.text(), "article")

    def test_nothing_new_cannot_be_imported(self):
        path = self.expert_package()
        window = self.open()
        self.assertTrue(window.import_package(full=False, path=path))
        self.assertFalse(window.import_package(full=False, path=path))   # all up to date
        self.assertEqual(len(self.dialogs), 2)
        self.assertEqual(len(list(backups_dir().glob("backup_*.zip"))), 1)

    def test_broken_package_resets_the_profile(self):
        profile("111A222", goal="here")
        window = self.open()
        window.profile_card.refresh(select="111A222")
        window.profile_card.load_button.click()
        self.assertEqual(window.current_profile, "111A222")
        self.zip.write_text("broken")
        self.assertFalse(window.import_package(full=True, path=self.zip))
        self.assertEqual(len(self.errors), 1)
        self.assertEqual(window.current_profile, "")
        self.assertEqual(self.dialogs, [])
        self.assertFalse(backups_dir().exists() and any(backups_dir().iterdir()))

    def test_conflict_imports_nothing(self):
        path = self.expert_package()
        profile("111A222", goal="made here")
        window = self.open()
        self.assertFalse(window.import_package(full=True, path=path))
        self.assertIn("\"111A222\"", self.errors[0])
        self.assertEqual(self.dialogs, [])
        self.assertFalse(workspaces_path().exists())
        self.assertEqual(load_profile(profile_path("111A222"))["plan"], {"goal": "made here"})

    def test_loaded_profile_that_was_updated_is_unloaded(self):
        path = self.expert_package()
        window = self.open()
        window.import_package(full=False, path=path)
        window.profile_card.refresh(select="111A222")
        window.profile_card.load_button.click()
        # the expert saves a new revision on the other computer
        data = json.loads(profile_path("111A222").read_text())
        data.update(revision=2, plan={"goal": "revised"})
        self.write_package([data])
        self.assertTrue(window.import_package(full=False, path=self.zip))
        self.assertEqual(window.current_profile, "")
        self.assertIn("update: revision 1 → 2",
                      self.dialogs[-1].tree.topLevelItem(0).text(1))

    def write_package(self, profiles):
        with zipfile.ZipFile(self.zip, "w") as archive:
            archive.writestr(MANIFEST, json.dumps({"format": PACKAGE_FORMAT,
                                                   "app_version": "0.1.5"}))
            for data in profiles:
                archive.writestr(f"profiles/{data['name']}.json", json.dumps(data))

    def test_newer_package_shows_a_hint(self):
        self.write_zip_newer()
        window = self.open()
        window.import_package(full=True, path=self.zip)
        self.assertFalse(self.dialogs[0].newer_hint.isHidden())
        self.assertTrue(any("later version" in line for line in window.results.log.toPlainText().splitlines()))

    def write_zip_newer(self):
        with zipfile.ZipFile(self.zip, "w") as archive:
            archive.writestr(MANIFEST, json.dumps({"format": PACKAGE_FORMAT,
                                                   "app_version": "0.9.0"}))
            archive.writestr("profiles/A.json", json.dumps(
                {"format": "HPMULTITOOL_PROFILE_V2", "id": "x", "revision": 1, "name": "A",
                 "plan": {}, "devices": []}))

    def test_export_in_expert(self):
        profile("111A222")
        window = self.open()
        target = str(self.zip)
        self.mw.QFileDialog.getSaveFileName = staticmethod(lambda *a: (target, ""))
        window.export_package()
        package = read_package(self.zip)
        self.assertEqual([p["name"] for p in package.profiles], ["111A222"])
        self.assertEqual(package.settings["csv_format"], window.csv_format)
        self.assertEqual(len(Workspaces.from_data(package.workspaces).items), 4)


if __name__ == "__main__":
    unittest.main()
