"""Demo mode: simulated signals for the simulated instruments.

Each simulated instrument (port SIM-1, SIM-2) gets one signal: the measured quantity, a
nominal value with unit, noise, drift, settling and the cases "overload" and "open input".
The simulator (``simulator.py``) asks this module for the value of every reading.

The signals are kept apart from test profiles in ``demo/demo.json`` in the data folder:
a test profile must work the same on a computer with real instruments. Readings and reports
taken in demo mode are written to a temporary folder (``demo_output_dir``), never to the
storage folder of real measurements.
"""

from __future__ import annotations

import json
import math
import random
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from . import APP_NAME
from .functions import FUNCTIONS
from .i18n import N_
from .paths import data_dir

DEMO_FORMAT = "HPMULTITOOL_DEMO_V1"
DEMO_FILE = "demo.json"

CASE_NORMAL, CASE_OVERLOAD, CASE_OPEN = "normal", "overload", "open"
CASES = [(CASE_NORMAL, N_("Normal signal")), (CASE_OVERLOAD, N_("Overload")),
         (CASE_OPEN, N_("Open input"))]

OVERLOAD_VALUE = 9.9e37   # what the 34401A sends for an overload

# Units offered per measured quantity: (unit, factor to the base unit).
_VOLT = (("mV", 1e-3), ("V", 1.0))
_CURR = (("µA", 1e-6), ("mA", 1e-3), ("A", 1.0))
_OHM = (("Ω", 1.0), ("kΩ", 1e3), ("MΩ", 1e6))
UNITS: dict[str, tuple] = {
    "VOLT:DC": _VOLT, "VOLT:AC": _VOLT, "DIOD": _VOLT,
    "CURR:DC": _CURR, "CURR:AC": _CURR,
    "RES": _OHM, "FRES": _OHM, "CONT": _OHM,
    "FREQ": (("Hz", 1.0), ("kHz", 1e3)),
    "PER": (("µs", 1e-6), ("ms", 1e-3), ("s", 1.0)),
    "VOLT:DC:RAT": (("", 1.0),),
}


def base_unit(function: str) -> str:
    return next(unit for unit, factor in UNITS[function] if factor == 1.0)


def _number(value, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


@dataclass
class DemoSignal:
    """The signal at the input of one simulated instrument.

    All values are in ``unit`` (e.g. kΩ); ``value()`` returns the base unit (Ω).
    """

    function: str = "VOLT:DC"
    unit: str = "V"
    nominal: float = 5.0
    noise: float = 0.0          # standard deviation of the signal
    drift: float = 0.0          # change per minute
    start: float = 0.0          # value at the start of the settling
    settle: float = 0.0         # time constant τ in s; 0 = no settling
    case: str = CASE_NORMAL

    @property
    def factor(self) -> float:
        return dict(UNITS[self.function]).get(self.unit, 1.0)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data) -> "DemoSignal":
        """Read a stored signal; unknown or broken values fall back to the defaults."""
        signal = cls()
        if not isinstance(data, dict):
            return signal
        if data.get("function") in UNITS:
            signal.function = data["function"]
        units = dict(UNITS[signal.function])
        signal.unit = data.get("unit") if data.get("unit") in units else base_unit(
            signal.function)
        signal.nominal = _number(data.get("nominal"), signal.nominal)
        signal.noise = abs(_number(data.get("noise"), 0.0))
        signal.drift = _number(data.get("drift"), 0.0)
        signal.start = _number(data.get("start"), 0.0)
        signal.settle = max(0.0, _number(data.get("settle"), 0.0))
        if data.get("case") in dict(CASES):
            signal.case = data["case"]
        return signal

    def value(self, seconds: float, rng: random.Random) -> float:
        """Value in the base unit ``seconds`` after the measurement was configured."""
        if self.case == CASE_OVERLOAD:
            return OVERLOAD_VALUE
        if self.case == CASE_OPEN:
            return open_input_value(self.function, rng)
        value = self.nominal + self.drift * seconds / 60.0
        if self.settle > 0:
            value += (self.start - self.nominal) * math.exp(-seconds / self.settle)
        if self.noise:
            value += rng.gauss(0.0, self.noise)
        return value * self.factor


def open_input_value(function: str, rng: random.Random) -> float:
    """What the instrument shows with nothing connected."""
    if function in ("RES", "FRES", "CONT", "DIOD"):
        return OVERLOAD_VALUE                       # no current path: overload
    if function in ("VOLT:DC", "VOLT:AC"):
        return abs(rng.gauss(0.0, 2e-4)) if function == "VOLT:AC" else rng.gauss(0.0, 2e-4)
    if function in ("CURR:DC", "CURR:AC"):
        return rng.gauss(0.0, 2e-9)
    return 0.0                                      # frequency, period, ratio: no signal


DEFAULT_SIGNALS = {
    "SIM-1": DemoSignal("VOLT:DC", "V", 5.00213, noise=2e-5),
    "SIM-2": DemoSignal("FRES", "Ω", 108.6446, noise=5e-4),
}


def default_signals() -> dict[str, DemoSignal]:
    return {port: DemoSignal.from_dict(signal.to_dict())
            for port, signal in DEFAULT_SIGNALS.items()}


def demo_file() -> Path:
    path = data_dir() / "demo"
    path.mkdir(parents=True, exist_ok=True)
    return path / DEMO_FILE


def load_signals(path: Path | None = None) -> dict[str, DemoSignal]:
    """The stored signals; defaults for every port that is missing or unreadable."""
    signals = default_signals()
    try:
        data = json.loads(Path(path or demo_file()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return signals
    if isinstance(data, dict) and data.get("format") == DEMO_FORMAT \
            and isinstance(data.get("signals"), dict):
        for port, entry in data["signals"].items():
            if port in signals:
                signals[port] = DemoSignal.from_dict(entry)
    return signals


def save_signals(signals: dict[str, DemoSignal], path: Path | None = None) -> Path:
    path = Path(path or demo_file())
    data = {"format": DEMO_FORMAT,
            "signals": {port: signal.to_dict() for port, signal in signals.items()}}
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def demo_output_dir() -> Path:
    """Temporary folder for readings and reports taken in demo mode."""
    path = Path(tempfile.gettempdir()) / f"{APP_NAME}-Demo"
    path.mkdir(parents=True, exist_ok=True)
    return path


def function_ranges(function: str) -> list[float]:
    return [float(value) for _, value in FUNCTIONS[function].ranges]
