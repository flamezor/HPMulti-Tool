"""Workspaces: what the program shows and asks for in incoming inspection, QA, development.

A workspace sets

- which parts of the window are shown (``UI_PARTS``),
- for every field of the card "Report" whether it is hidden, optional or required, and a
  default value (``REPORT_FIELDS``),
- whether a test profile must be loaded before a measurement starts.

The workspace "Expert" always shows everything and asks for nothing. Only there can the
workspaces be edited, the selection lists be maintained, test profiles be overwritten or
deleted, the instrument ID be changed and the demo mode be switched.

The workspaces are a JSON file in the data folder next to the test profiles
(``workspaces.json``, format ``HPMULTITOOL_WORKSPACES_V1``). Keys this version does not
know (e.g. written by a later version) are kept when the file is saved again.
"""

from __future__ import annotations

import copy
import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import N_, tr
from .paths import data_dir

WORKSPACES_FORMAT = "HPMULTITOOL_WORKSPACES_V1"
WORKSPACES_FILE = "workspaces.json"

INCOMING, QA, DEVELOPMENT, EXPERT = "incoming", "qa", "development", "expert"
BUILTIN_NAMES = {INCOMING: N_("Incoming goods"), QA: N_("QA"),
                 DEVELOPMENT: N_("Development"), EXPERT: N_("Expert")}
BUILTIN_ORDER = [INCOMING, QA, DEVELOPMENT, EXPERT]

# parts of the window that can be hidden
UI_PARTS = [
    ("profile_card", N_("Card \"Test profile\"")),
    ("export_card", N_("Card \"Export\"")),
    ("loop", N_("Measurement series (loop)")),
    ("stability", N_("Measure until stable")),
    ("instrument_settings", N_("Instrument settings")),
    ("live_page", N_("Live page")),
    ("tab_table", N_("Tab \"Table\"")),
    ("tab_overview", N_("Tab \"Overview\"")),
    ("tab_log", N_("Tab \"Log\"")),
]
UI_KEYS = [key for key, _ in UI_PARTS]

# fields of the card "Report" (keys of ReportCard.values())
REPORT_FIELDS = [
    ("title", N_("Name of the measurement")),
    ("purpose", N_("Purpose of the measurement")),
    ("goal", N_("Goal / question")),
    ("test_object", N_("Test object / article")),
    ("test_plan", N_("Test plan / instruction")),
    ("supplier", N_("Supplier")),
    ("order_number", N_("Order / delivery note no.")),
    ("batch", N_("Batch / lot")),
    ("note", N_("Notes")),
    ("ambient_temperature", N_("Ambient temp. (°C)")),
    ("operator", N_("Name / department")),
]
FIELD_KEYS = [key for key, _ in REPORT_FIELDS]
FIELD_LABELS = dict(REPORT_FIELDS)
INCOMING_FIELDS = ("supplier", "order_number", "batch")

HIDDEN, OPTIONAL, REQUIRED = "hidden", "optional", "required"
FIELD_STATES = [(HIDDEN, N_("hidden")), (OPTIONAL, N_("optional")), (REQUIRED, N_("required"))]
# fields that can have a default value (the temperature is measured, not preset)
DEFAULT_FIELDS = [key for key in FIELD_KEYS if key != "ambient_temperature"]


def workspaces_path() -> Path:
    return data_dir() / WORKSPACES_FILE


@dataclass
class Workspace:
    key: str
    name: str = ""                       # "" = the translated name of a built-in workspace
    ui: dict = field(default_factory=lambda: {key: True for key in UI_KEYS})
    fields: dict = field(default_factory=lambda: {key: OPTIONAL for key in FIELD_KEYS})
    defaults: dict = field(default_factory=dict)
    profile_required: bool = False
    extra: dict = field(default_factory=dict)    # unknown keys, kept for later versions

    @property
    def builtin(self) -> bool:
        return self.key in BUILTIN_NAMES

    @property
    def expert(self) -> bool:
        return self.key == EXPERT

    def title(self) -> str:
        if self.name:
            return self.name
        return tr(BUILTIN_NAMES[self.key]) if self.builtin else self.key

    def shows(self, part: str) -> bool:
        return self.expert or bool(self.ui.get(part, True))

    def state(self, field_key: str) -> str:
        if self.expert:
            return OPTIONAL
        state = self.fields.get(field_key, OPTIONAL)
        return state if state in (HIDDEN, OPTIONAL, REQUIRED) else OPTIONAL

    def default(self, field_key: str) -> str:
        return str(self.defaults.get(field_key, "") or "")

    def needs_profile(self) -> bool:
        return self.profile_required and not self.expert

    # ------------------------------------------------------------------ file
    def to_dict(self) -> dict:
        data = dict(self.extra)
        data.update({"key": self.key, "name": self.name, "ui": dict(self.ui),
                     "fields": dict(self.fields),
                     "defaults": {k: v for k, v in self.defaults.items() if v},
                     "profile_required": self.profile_required})
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Workspace | None":
        key = str(data.get("key") or "").strip()
        if not key:
            return None
        ws = default_workspace(key) if key in BUILTIN_NAMES else cls(key)
        name = data.get("name")
        if isinstance(name, str):
            ws.name = " ".join(name.split())
        if isinstance(data.get("ui"), dict):
            ws.ui.update({k: bool(v) for k, v in data["ui"].items() if k in UI_KEYS})
        if isinstance(data.get("fields"), dict):
            ws.fields.update({k: v for k, v in data["fields"].items()
                              if k in FIELD_KEYS and v in (HIDDEN, OPTIONAL, REQUIRED)})
        if isinstance(data.get("defaults"), dict):
            ws.defaults = {k: " ".join(str(v).split()) for k, v in data["defaults"].items()
                           if k in DEFAULT_FIELDS and v not in (None, "")}
        if "profile_required" in data:
            ws.profile_required = bool(data["profile_required"])
        known = {"key", "name", "ui", "fields", "defaults", "profile_required"}
        ws.extra = {k: v for k, v in data.items() if k not in known}
        if ws.expert:   # always everything, nothing required
            ws.ui = {k: True for k in UI_KEYS}
            ws.fields = {k: OPTIONAL for k in FIELD_KEYS}
            ws.profile_required = False
        return ws


def default_workspace(key: str) -> Workspace:
    """The built-in workspaces as delivered."""
    ws = Workspace(key)
    if key == INCOMING:
        ws.fields.update({k: REQUIRED for k in ("test_object", "supplier", "order_number",
                                                "batch", "operator")})
        ws.defaults = {"purpose": "incoming"}
        ws.profile_required = True
    elif key == QA:
        ws.fields.update({k: REQUIRED for k in ("test_object", "test_plan", "operator")})
        ws.fields.update({k: HIDDEN for k in INCOMING_FIELDS})
        ws.defaults = {"purpose": "qa"}
        ws.profile_required = True
    elif key == DEVELOPMENT:
        ws.fields.update({k: HIDDEN for k in INCOMING_FIELDS})
        ws.defaults = {"purpose": "development"}
    return ws


class Workspaces:
    """All workspaces in their order; the built-in ones are always there."""

    def __init__(self, items: list[Workspace] | None = None, extra: dict | None = None):
        self.items: list[Workspace] = list(items or [])
        self.extra = dict(extra or {})
        self._complete()

    def _complete(self):
        keys = [ws.key for ws in self.items]
        for key in BUILTIN_ORDER:
            if key not in keys:
                self.items.append(default_workspace(key))
        # the expert workspace stays last
        self.items.sort(key=lambda ws: ws.expert)

    # ------------------------------------------------------------------ file
    @classmethod
    def load(cls, path: Path | None = None) -> "Workspaces":
        """The stored workspaces; the delivered ones if the file is missing or unreadable."""
        try:
            data = json.loads(Path(path or workspaces_path()).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        return cls.from_data(data)

    @classmethod
    def from_data(cls, data) -> "Workspaces":
        """The workspaces of the content of a workspaces file; the delivered ones if it is not
        one."""
        if not isinstance(data, dict) or data.get("format") != WORKSPACES_FORMAT \
                or not isinstance(data.get("workspaces"), list):
            return cls()
        items, seen = [], set()
        for entry in data["workspaces"]:
            ws = Workspace.from_dict(entry) if isinstance(entry, dict) else None
            if ws is not None and ws.key not in seen:
                seen.add(ws.key)
                items.append(ws)
        extra = {k: v for k, v in data.items() if k not in ("format", "workspaces")}
        return cls(items, extra)

    def to_data(self) -> dict:
        data = dict(self.extra)
        data.update({"format": WORKSPACES_FORMAT,
                     "workspaces": [ws.to_dict() for ws in self.items]})
        return data

    def save(self, path: Path | None = None) -> Path:
        path = Path(path or workspaces_path())
        data = self.to_data()
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path

    # ------------------------------------------------------------------ access
    def get(self, key: str) -> Workspace:
        """The workspace with this key; the expert workspace if there is none."""
        return next((ws for ws in self.items if ws.key == key),
                    next(ws for ws in self.items if ws.expert))

    def keys(self) -> list[str]:
        return [ws.key for ws in self.items]

    def add(self, source: Workspace | None = None, name: str = "") -> Workspace:
        """A new workspace, as a copy of ``source`` (but never with expert rights)."""
        ws = copy.deepcopy(source) if source is not None else Workspace("")
        ws.key = "ws-" + uuid.uuid4().hex[:8]
        ws.name = name or ws.title()
        if source is not None and source.expert:
            ws.extra = {}
        self.items.insert(len(self.items) - 1, ws)
        return ws

    def remove(self, key: str) -> bool:
        """Remove a workspace that was added; the built-in ones stay."""
        if key in BUILTIN_NAMES:
            return False
        before = len(self.items)
        self.items = [ws for ws in self.items if ws.key != key]
        return len(self.items) != before

    def copy(self) -> "Workspaces":
        return copy.deepcopy(self)
