"""Selection lists for the fields of the card "Report" (test object, name, supplier, …).

Two kinds of lists:

- ``remember``: the field also takes typed text; a new entry is added to the list when a
  measurement starts (most recently used first). Wrong entries can be deleted in the dialog.
- ``fixed``: only entries of the list can be chosen; the list is maintained deliberately
  in the dialog (e.g. approved suppliers).

The lists are a JSON file in the data folder next to the test profiles (``lists.json``),
so they can be copied to another computer.
"""

from __future__ import annotations

import json
from pathlib import Path

from .i18n import N_
from .paths import data_dir

LISTS_FORMAT = "HPMULTITOOL_LISTS_V1"
LISTS_FILE = "lists.json"
MODE_REMEMBER, MODE_FIXED = "remember", "fixed"
MAX_REMEMBERED = 50

# key, label, default mode
LISTS = [
    ("test_object", N_("Test object / article"), MODE_REMEMBER),
    ("operator", N_("Name / department"), MODE_REMEMBER),
    ("test_plan", N_("Test plan / instruction"), MODE_FIXED),
    ("supplier", N_("Supplier"), MODE_FIXED),
]
LIST_LABELS = {key: label for key, label, _ in LISTS}


def lists_path() -> Path:
    return data_dir() / LISTS_FILE


def clean_entries(entries) -> list[str]:
    """Stripped, non-empty entries without duplicates (case ignored, first one kept)."""
    result, seen = [], set()
    for entry in entries if isinstance(entries, (list, tuple)) else []:
        text = " ".join(str(entry).split())
        if text and text.casefold() not in seen:
            seen.add(text.casefold())
            result.append(text)
    return result


class ChoiceLists:
    def __init__(self):
        self.modes = {key: mode for key, _, mode in LISTS}
        self.entries: dict[str, list[str]] = {key: [] for key, _, _ in LISTS}

    # ------------------------------------------------------------------ file
    @classmethod
    def load(cls, path: Path | None = None) -> "ChoiceLists":
        """The stored lists; empty lists if the file is missing or unreadable."""
        try:
            data = json.loads(Path(path or lists_path()).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        return cls.from_data(data)

    @classmethod
    def from_data(cls, data) -> "ChoiceLists":
        """The lists of the content of a lists file; empty lists if it is not one."""
        lists = cls()
        if not isinstance(data, dict) or data.get("format") != LISTS_FORMAT \
                or not isinstance(data.get("lists"), dict):
            return lists
        for key, entry in data["lists"].items():
            if key not in lists.entries or not isinstance(entry, dict):
                continue
            if entry.get("mode") in (MODE_REMEMBER, MODE_FIXED):
                lists.modes[key] = entry["mode"]
            lists.entries[key] = clean_entries(entry.get("items"))
        return lists

    def to_data(self) -> dict:
        return {"format": LISTS_FORMAT,
                "lists": {key: {"mode": self.modes[key], "items": list(items)}
                          for key, items in self.entries.items()}}

    def save(self, path: Path | None = None) -> Path:
        path = Path(path or lists_path())
        data = self.to_data()
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path

    # ------------------------------------------------------------------ entries
    def items(self, key: str) -> list[str]:
        return list(self.entries.get(key, []))

    def mode(self, key: str) -> str:
        return self.modes.get(key, MODE_REMEMBER)

    def set_items(self, key: str, items) -> None:
        self.entries[key] = clean_entries(items)

    def remember(self, key: str, value: str) -> bool:
        """Put a typed value first in a ``remember`` list. True if the list changed."""
        text = " ".join(str(value).split())
        if not text or self.mode(key) != MODE_REMEMBER:
            return False
        old = self.entries.get(key, [])
        new = clean_entries([text] + old)[:MAX_REMEMBERED]
        if new == old:
            return False
        self.entries[key] = new
        return True
