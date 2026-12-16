"""Export / import package: the setup of one computer for other computers.

A package is a zip file with

- ``package.json`` – format ``HPMULTITOOL_PACKAGE_V1``, program version, date and contents,
- ``profiles/*.json`` – all test profiles (unchanged profile files),
- ``workspaces.json`` – the workspaces,
- ``lists.json`` – the selection lists of the card "Report",
- ``settings.json`` – object templates of the measurement series and the CSV format
  (format ``HPMULTITOOL_SETTINGS_V1``).

Not in a package: folders, window, language, readings and the settings stored per
instrument (a profile carries the instrument settings it needs).

Import:

- Test profiles are merged: a new profile is added; the same profile (same profile ID) with a
  higher revision replaces the one here; the same or an older revision is left as it is. A
  *different* profile with the same name is a conflict: then nothing of the package is taken
  over.
- A full import (workspace "Expert") also replaces workspaces, selection lists, object
  templates and CSV format by those of the package. Outside "Expert" only the profiles are
  imported.
- Before an import changes anything, the current state is saved as a package in
  ``backups/`` in the data folder (the newest ``MAX_BACKUPS`` are kept). Importing such a
  backup in "Expert" brings that state back (profiles added since then stay).

Parts written by a later version (higher format numbers) are skipped with a note; the rest of
the package is read. Member names in the zip are never used as paths: profiles are written
under their name, like when they are saved.
"""

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import __version__
from .choice_lists import LISTS_FORMAT, ChoiceLists
from .export import CSV_FORMATS
from .i18n import tr
from .paths import data_dir
from .profiles import READABLE_FORMATS, profile_dir, profile_path
from .workspaces import WORKSPACES_FORMAT, Workspaces

PACKAGE_FORMAT = "HPMULTITOOL_PACKAGE_V1"
SETTINGS_FORMAT = "HPMULTITOOL_SETTINGS_V1"
MANIFEST = "package.json"
PROFILES_FOLDER = "profiles/"
WORKSPACES_MEMBER = "workspaces.json"
LISTS_MEMBER = "lists.json"
SETTINGS_MEMBER = "settings.json"
MAX_BACKUPS = 10
MAX_MEMBER_SIZE = 5 * 1024 * 1024      # a profile or list file is a few kB

# what happens to a profile of the package
NEW, UPDATE, SAME, OLDER, CONFLICT = "new", "update", "same", "older", "conflict"


def backups_dir() -> Path:
    path = data_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _format_number(value, prefix: str) -> int | None:
    """3 for ``<prefix>3``; None if ``value`` is not a format of that kind."""
    match = re.fullmatch(re.escape(prefix) + r"(\d+)", str(value or ""))
    return int(match.group(1)) if match else None


def _version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", str(text))[:3])


def _dump(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _write_text(path: Path, text: str) -> None:
    """Write via a temporary file, so a failed write leaves the old file."""
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


@dataclass
class Package:
    path: Path
    app_version: str = ""
    created_at: str = ""
    profiles: list[dict] = field(default_factory=list)     # profile files as read
    workspaces: dict | None = None
    lists: dict | None = None
    settings: dict | None = None                          # loop_templates, csv_format
    notes: list[str] = field(default_factory=list)        # what could not be read
    newer: bool = False                                   # written by a later version

    @property
    def has_setup(self) -> bool:
        """Contains more than test profiles (taken over only by a full import)."""
        return any(part is not None for part in (self.workspaces, self.lists, self.settings))


@dataclass
class ProfileAction:
    kind: str                  # NEW, UPDATE, SAME, OLDER or CONFLICT
    name: str
    revision: int              # revision in the package
    local_revision: int = 0    # revision here (0: none or unknown)
    data: dict = field(default_factory=dict, repr=False)
    target: Path | None = None


# ====================================================================== export
def local_profiles() -> list[tuple[Path, dict]]:
    """(path, content) of every readable profile here."""
    result = []
    for path in sorted(profile_dir().glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("format") in READABLE_FORMATS:
            result.append((path, data))
    return result


def build_package(path: Path, settings: dict, workspaces: Workspaces | None = None,
                  lists: ChoiceLists | None = None) -> Path:
    """Write a package of the current setup. ``settings``: loop_templates, csv_format."""
    path = Path(path)
    workspaces = workspaces if workspaces is not None else Workspaces.load()
    lists = lists if lists is not None else ChoiceLists.load()
    profiles = local_profiles()
    manifest = {
        "format": PACKAGE_FORMAT,
        "app_version": __version__,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "contents": {"profiles": len(profiles), "workspaces": True, "lists": True,
                     "settings": True},
    }
    settings_data = {"format": SETTINGS_FORMAT,
                     "loop_templates": settings.get("loop_templates") or {},
                     "csv_format": str(settings.get("csv_format") or "")}
    temp = path.with_name(path.name + ".tmp")
    try:
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(MANIFEST, _dump(manifest))
            names = set()
            for profile_file, data in profiles:
                name = profile_file.name
                while name.casefold() in names:      # cannot happen on Windows, only Linux
                    name = "_" + name
                names.add(name.casefold())
                archive.writestr(PROFILES_FOLDER + name, _dump(data))
            archive.writestr(WORKSPACES_MEMBER, _dump(workspaces.to_data()))
            archive.writestr(LISTS_MEMBER, _dump(lists.to_data()))
            archive.writestr(SETTINGS_MEMBER, _dump(settings_data))
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def backup(settings: dict) -> Path:
    """Save the current setup as a package in ``backups/``; keeps the newest MAX_BACKUPS."""
    folder = backups_dir()
    stem = "backup_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    path, number = folder / f"{stem}.zip", 2
    while path.exists():
        path, number = folder / f"{stem}_{number}.zip", number + 1
    build_package(path, settings)
    for old in sorted(folder.glob("backup_*.zip"))[:-MAX_BACKUPS]:
        old.unlink(missing_ok=True)
    return path


# ====================================================================== import
def _read_json(archive: zipfile.ZipFile, info: zipfile.ZipInfo):
    if info.file_size > MAX_MEMBER_SIZE:
        raise ValueError(tr("{name} is too large.", name=info.filename))
    return json.loads(archive.read(info).decode("utf-8"))


def _part(package: Package, archive, infos, member: str, fmt: str, prefix: str, label: str):
    """Content of a part (workspaces, lists, settings) or None, with a note if unreadable."""
    info = infos.get(member)
    if info is None:
        return None
    try:
        data = _read_json(archive, info)
    except ValueError:
        data = None
    if isinstance(data, dict) and data.get("format") == fmt:
        return data
    number = _format_number(data.get("format") if isinstance(data, dict) else "", prefix)
    if number is not None and number > _format_number(fmt, prefix):
        package.newer = True
        package.notes.append(tr("{part}: written by a later version – not imported.",
                                part=label))
    else:
        package.notes.append(tr("{part}: not readable – not imported.", part=label))
    return None


def read_package(path: Path) -> Package:
    """Read a package. ValueError if the file is not a readable package."""
    path = Path(path)
    package = Package(path)
    try:
        with zipfile.ZipFile(path) as archive:
            infos = {info.filename: info for info in archive.infolist() if not info.is_dir()}
            manifest = None
            if MANIFEST in infos:
                try:
                    manifest = _read_json(archive, infos[MANIFEST])
                except ValueError:
                    manifest = None
            number = _format_number(manifest.get("format") if isinstance(manifest, dict)
                                    else "", "HPMULTITOOL_PACKAGE_V")
            if number is None:
                raise ValueError(tr("The file is not a HPMulti-Tool package."))
            package.app_version = str(manifest.get("app_version") or "")
            package.created_at = str(manifest.get("created_at") or "")
            if number > 1 or _version_tuple(package.app_version) > _version_tuple(__version__):
                package.newer = True
            _read_profiles(package, archive, infos)
            package.workspaces = _part(package, archive, infos, WORKSPACES_MEMBER,
                                       WORKSPACES_FORMAT, "HPMULTITOOL_WORKSPACES_V",
                                       tr("Workspaces"))
            package.lists = _part(package, archive, infos, LISTS_MEMBER, LISTS_FORMAT,
                                  "HPMULTITOOL_LISTS_V", tr("Selection lists"))
            settings = _part(package, archive, infos, SETTINGS_MEMBER, SETTINGS_FORMAT,
                             "HPMULTITOOL_SETTINGS_V", tr("Templates and CSV format"))
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile, EOFError) as error:
        raise ValueError(tr("The package could not be read: {error}", error=error)) from error
    if settings is not None:
        fmt = str(settings.get("csv_format") or "")
        package.settings = {
            "loop_templates": settings.get("loop_templates")
            if isinstance(settings.get("loop_templates"), dict) else {},
            "csv_format": fmt if fmt in CSV_FORMATS else ""}
    if not package.profiles and not package.has_setup:
        raise ValueError(tr("The package contains nothing that can be imported."))
    return package


def _read_profiles(package: Package, archive, infos) -> None:
    seen = set()
    for member in sorted(infos):
        if not (member.startswith(PROFILES_FOLDER) and member.lower().endswith(".json")):
            continue
        label = member[len(PROFILES_FOLDER):]
        try:
            data = _read_json(archive, infos[member])
        except ValueError:
            data = None
        fmt = data.get("format") if isinstance(data, dict) else ""
        name = str(data.get("name") or "").strip() if isinstance(data, dict) else ""
        if fmt in READABLE_FORMATS and name and isinstance(data.get("plan", {}), dict):
            key = profile_path(name).name.casefold()
            if key in seen:
                package.notes.append(tr("Profile \"{name}\" is in the package twice – the "
                                        "first one is used.", name=name))
                continue
            seen.add(key)
            data["name"] = name
            package.profiles.append(data)
            continue
        number = _format_number(fmt, "HPMULTITOOL_PROFILE_V")
        if number is not None and number > 2:
            package.newer = True
            package.notes.append(tr("Profile {file}: written by a later version – not "
                                    "imported.", file=label))
        else:
            package.notes.append(tr("Profile {file}: not readable – not imported.", file=label))


def _revision(data: dict) -> int:
    try:
        return max(1, int(data.get("revision") or 1))
    except (TypeError, ValueError):
        return 1


def plan_profiles(package: Package) -> list[ProfileAction]:
    """What would happen to every profile of the package (nothing is written)."""
    here: dict[str, tuple[Path, dict | None]] = {}
    for path in profile_dir().glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        if not (isinstance(data, dict) and data.get("format") in READABLE_FORMATS):
            data = None
        here[path.name.casefold()] = (path, data)
    actions = []
    for data in package.profiles:
        name = data["name"]
        target = profile_path(name)
        action = ProfileAction(NEW, name, _revision(data), data=data, target=target)
        local = here.get(target.name.casefold())
        if local is not None:
            local_path, local_data = local
            action.target = local_path
            if local_data is None:
                action.kind = CONFLICT
            else:
                action.local_revision = _revision(local_data)
                same_id = bool(data.get("id")) and data.get("id") == local_data.get("id")
                if same_id:
                    action.kind = (UPDATE if action.revision > action.local_revision else
                                   SAME if action.revision == action.local_revision else OLDER)
                else:
                    action.kind = SAME if local_data == data else CONFLICT
        actions.append(action)
    return actions


def conflicts(actions: list[ProfileAction]) -> list[ProfileAction]:
    return [action for action in actions if action.kind == CONFLICT]


def apply_package(package: Package, actions: list[ProfileAction], full: bool) -> list[str]:
    """Take the package over; returns the names of the profiles written.

    ``full``: also replace workspaces, selection lists (written here) – the templates and the
    CSV format (``package.settings``) are applied by the caller. ValueError on a conflict:
    then nothing is written.
    """
    if conflicts(actions):
        raise ValueError(tr("The package has conflicts with profiles here."))
    written = []
    for action in actions:
        if action.kind in (NEW, UPDATE):
            _write_text(action.target, _dump(action.data))
            written.append(action.name)
    if full:
        if package.workspaces is not None:
            Workspaces.from_data(package.workspaces).save()
        if package.lists is not None:
            ChoiceLists.from_data(package.lists).save()
    return written
