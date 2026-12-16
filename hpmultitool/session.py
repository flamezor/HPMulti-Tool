"""Session file of a measurement series: pause now, continue later (also after a restart).

The file is a JSON file next to the CSV of the measurement, with the same name
(``20261215_093000_Cable.csv`` → ``20261215_093000_Cable.json``). It is written when the
series starts, after every finished step and when the series is paused, so a series can
also be continued after a crash, from the last finished step on. It holds

- the texts of the report, the measurement plan and the settings of every step,
- all readings of the finished steps,
- the next step of the series,
- the instruments (ID, identification with firmware) and the state of the CSV,
- the interruptions (paused at / continued at).

Continuing needs the same instruments (ID and identification; the port may differ) and
the unchanged CSV (size and checksum of what was written up to the last save; rows of an
interrupted step after that are allowed). The file then says ``finished`` when the series
has ended, so it cannot be continued twice.

Format ``HPMULTITOOL_SESSION_V1``; keys this version does not know are ignored.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import fields
from datetime import datetime
from pathlib import Path

from . import __version__
from .acquisition import Plan, Reading, Stability
from .export import DeviceRecord, MeasurementRecord
from .functions import DeviceConfig
from .i18n import tr
from .instrument import DeviceInfo
from .series import LoopState

SESSION_FORMAT = "HPMULTITOOL_SESSION_V1"
STATE_RUNNING, STATE_PAUSED, STATE_FINISHED = "running", "paused", "finished"

# MeasurementRecord fields stored as plain values
_RECORD_TEXTS = ("title", "test_object", "goal", "operator", "purpose", "test_plan", "supplier",
                 "order_number", "batch", "note", "workspace", "measurement_id", "profile")
_INFO_FIELDS = ("port", "identification", "calibration_message", "calibration_count",
                "firmware", "terminals", "usb_serial", "port_description", "location",
                "simulated")


def session_path(csv_path: Path) -> Path:
    """The session file belonging to a CSV: same folder, same name, ``.json``."""
    return Path(csv_path).with_suffix(".json")


# ====================================================================== helpers
def _time(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _parse_time(text) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


def _info_to_dict(info: DeviceInfo) -> dict:
    return {name: getattr(info, name) for name in _INFO_FIELDS}


def _info_from_dict(data: dict) -> DeviceInfo:
    known = {f.name for f in fields(DeviceInfo)}
    return DeviceInfo(**{k: v for k, v in data.items() if k in known and k != "errors"})


def _stability_to_dict(stability) -> dict | None:
    if stability is None:
        return None
    return {"window": stability.window, "limit": stability.limit,
            "relative": stability.relative}


def _stability_from_dict(data) -> Stability | None:
    if not isinstance(data, dict):
        return None
    return Stability(int(data["window"]), float(data["limit"]), bool(data["relative"]))


def _reading_to_list(r: Reading) -> list:
    return [r.slot, r.point, _time(r.timestamp), r.elapsed, r.value, r.raw, r.status,
            r.samples, r.derived]


def _reading_from_list(data: list) -> Reading:
    slot, point, stamp, elapsed, value, raw, status, samples, derived = data
    return Reading(int(slot), int(point), _parse_time(stamp), float(elapsed),
                   None if value is None else float(value), str(raw), str(status),
                   int(samples), None if derived is None else float(derived))


def device_key(info: DeviceInfo) -> str:
    return info.label


def csv_state(path: Path) -> dict:
    """Name, size and SHA-256 checksum of the CSV as it is now."""
    data = Path(path).read_bytes()
    return {"name": Path(path).name, "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


# ====================================================================== write
def session_data(record: MeasurementRecord, plan: Plan, loop: LoopState, csv_path: Path,
                 csv_format: str, state: str, interruptions: list[dict]) -> dict:
    """Everything needed to continue the series (see the module description)."""
    devices = {}
    for step in loop.steps:
        for info, _ in step:
            devices.setdefault(device_key(info), _info_to_dict(info))
    return {
        "format": SESSION_FORMAT,
        "state": state,
        "saved_at": _time(datetime.now().astimezone()),
        "app_version": __version__,
        "demo": record.demo,
        "measurement_id": record.measurement_id,
        "csv": dict(csv_state(csv_path), format=csv_format),
        "devices": list(devices.values()),
        "plan": {"interval": plan.interval, "duration": plan.duration,
                 "stability": _stability_to_dict(plan.stability)},
        "loop": {"advance": loop.advance, "pause": loop.pause, "index": loop.index,
                 "steps": [[{"id": device_key(info), "config": config.to_dict()}
                            for info, config in step] for step in loop.steps]},
        "record": {
            **{name: getattr(record, name) for name in _RECORD_TEXTS},
            "interval": record.interval, "duration": record.duration,
            "started_at": _time(record.started_at),
            "ambient_temperature": record.ambient_temperature,
            "stability": _stability_to_dict(record.stability),
            "devices": [{"id": device_key(rec.info), "config": rec.config.to_dict(),
                         "step": rec.step, "stability_used": rec.stability_used,
                         "stable_value": rec.stable_value, "stable_after": rec.stable_after,
                         "instrument_minmax": rec.instrument_minmax,
                         "readings": [_reading_to_list(r) for r in rec.readings]}
                        for rec in record.devices],
        },
        "interruptions": list(interruptions),
    }


def write_session(path: Path, data: dict) -> Path:
    """Write via a temporary file, so a crash while writing leaves the old file intact."""
    path = Path(path)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)
    return path


def mark_finished(path: Path) -> None:
    """The series has ended: the file can no longer be continued."""
    data = read_session(path)
    data["state"] = STATE_FINISHED
    data["finished_at"] = _time(datetime.now().astimezone())
    write_session(path, data)


# ====================================================================== read
def read_session(path: Path) -> dict:
    """The raw content; ValueError if it is not a session file of this program."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(tr("The file cannot be read: {error}", error=error)) from error
    if not isinstance(data, dict) or data.get("format") != SESSION_FORMAT:
        raise ValueError(tr("This is not a session file of a measurement series."))
    return data


def check_devices(data: dict, connected: list[DeviceInfo]) -> tuple[dict, list[str]]:
    """Find the instruments of the session among the connected ones.

    Returns ({ID: connected DeviceInfo}, problems). An instrument must have the same ID and
    the same identification (manufacturer, model, firmware); the port may differ.
    """
    found, problems = {}, []
    by_id = {}
    for info in connected:
        by_id.setdefault(device_key(info), info)
    for saved in data.get("devices", []):
        saved_info = _info_from_dict(saved)
        key = device_key(saved_info)
        info = by_id.get(key)
        if info is None:
            problems.append(tr("{device}: not connected.", device=key))
        elif info.identification != saved_info.identification:
            problems.append(tr("{device}: different instrument or firmware (saved: {saved}, "
                               "now: {now}).", device=key, saved=saved_info.identification,
                               now=info.identification))
        else:
            found[key] = info
    return found, problems


def check_csv(data: dict, folder: Path) -> tuple[Path, list[str]]:
    """The CSV next to the session file must still start exactly as it was saved."""
    saved = data.get("csv") or {}
    path = Path(folder) / str(saved.get("name", ""))
    if not saved.get("name") or not path.is_file():
        return path, [tr("The CSV file {path} is missing.", path=path)]
    content = path.read_bytes()
    size = int(saved.get("size", -1))
    if len(content) < size or hashlib.sha256(content[:size]).hexdigest() != saved.get("sha256"):
        return path, [tr("The CSV file {path} has been changed.", path=path)]
    return path, []


def restore(data: dict, devices: dict[str, DeviceInfo]):
    """Record, plan and series state from the file, with the connected instruments.

    ``devices``: {ID: DeviceInfo} from check_devices.
    """
    rec = data["record"]
    plan_data = data["plan"]
    plan = Plan(float(plan_data["interval"]),
                None if plan_data["duration"] is None else float(plan_data["duration"]),
                _stability_from_dict(plan_data.get("stability")))
    record = MeasurementRecord(
        [], float(rec["interval"]), None if rec["duration"] is None else float(rec["duration"]),
        started_at=_parse_time(rec.get("started_at")), loop=True,
        ambient_temperature=rec.get("ambient_temperature"),
        stability=_stability_from_dict(rec.get("stability")), demo=bool(data.get("demo")),
        **{name: str(rec.get(name) or "") for name in _RECORD_TEXTS})
    for entry in rec["devices"]:
        device = DeviceRecord(devices[entry["id"]], DeviceConfig.from_dict(entry["config"]),
                              [_reading_from_list(r) for r in entry["readings"]],
                              step=int(entry["step"]),
                              stability_used=bool(entry.get("stability_used")))
        device.stable_value = entry.get("stable_value")
        device.stable_after = entry.get("stable_after")
        device.instrument_minmax = entry.get("instrument_minmax")
        record.devices.append(device)
    loop_data = data["loop"]
    steps = [[(devices[item["id"]], DeviceConfig.from_dict(item["config"])) for item in step]
             for step in loop_data["steps"]]
    loop = LoopState(steps, loop_data["advance"], float(loop_data["pause"]),
                     index=int(loop_data["index"]))
    return record, plan, loop
