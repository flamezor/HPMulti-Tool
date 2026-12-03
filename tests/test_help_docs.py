"""docs/HELP.md and docs/HILFE.md must match the in-app help pages."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_exporter():
    spec = importlib.util.spec_from_file_location("export_help", ROOT / "tools" / "export_help.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HelpDocsTests(unittest.TestCase):
    def test_docs_up_to_date(self):
        exporter = load_exporter()
        for lang, path in exporter.FILES.items():
            with self.subTest(lang=lang):
                self.assertTrue(path.exists(), f"{path.name} missing - run tools/export_help.py")
                self.assertEqual(path.read_text(encoding="utf-8"), exporter.render(lang),
                                 f"{path.name} is outdated - run tools/export_help.py")

    def test_anchor(self):
        exporter = load_exporter()
        self.assertEqual(exporter.anchor("Range & resolution"), "range--resolution")
        self.assertEqual(exporter.anchor("Bereich & Auflösung"), "bereich--auflösung")
