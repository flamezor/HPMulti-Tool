"""Simulated HP 34401A for development and tests without hardware.

The simulation sits below the real driver: ``SimulatedHP34401A`` replaces
only the serial port, so connect/configure/read run the same code paths
as with a real instrument.

What the inputs see is set per port in demo mode (``demo.DemoSignal``): when the
instrument measures the quantity of that signal, the reading follows it; otherwise
fixed example values are used. Like the real instrument, the simulation knows the
range (overload above 120 %, autorange), the resolution of the integration time and
adds instrument noise that shrinks with a longer integration time.
"""

from __future__ import annotations

import math
import random
import re
import threading
import time

from .demo import OVERLOAD_VALUE, DemoSignal, default_signals, function_ranges
from .instrument import HP34401A, DeviceInfo


class _State:
    def __init__(self, port: str, message: str, count: int):
        self.port = port
        self.message = message
        self.count = count
        self.secured = True
        self.code = "HP034401"
        self.reset()

    def reset(self):
        self.function = "VOLT:DC"
        self.range: float | None = None     # None = autorange
        self.ac_digits = 5
        self.nplc = 10.0
        self.configured_at = time.monotonic()   # settling and drift start here
        self.samples = 1
        self.math = "NULL"
        self.math_on = False
        self.null_offset = None
        self.stats = []
        self.errors = []


MAX_READING_TIME = 10.0  # seconds; keeps extreme settings usable in the simulation

# Shared per simulated port, so the state survives reconnects.
_STATES: dict[str, _State] = {}
_STATES_LOCK = threading.Lock()

# Signals per port, changed by the demo dialog (also while measuring).
_SIGNALS: dict[str, DemoSignal] = default_signals()

# Resolution of a DC reading as a fraction of the range, by integration time
# (User's Guide, chapter 8: "Resolution").
_DC_RESOLUTION = ((0.02, 1e-4), (0.2, 1e-5), (1, 3e-6), (10, 1e-6), (100, 3e-7))

_BASE_VALUES = {
    "VOLT:DC": 5.00213, "VOLT:AC": 0.70711, "CURR:DC": 0.0123456, "CURR:AC": 0.0213,
    "RES": 108.6446, "FRES": 108.6446, "FREQ": 1000.012, "PER": 0.000999988,
    "VOLT:DC:RAT": 0.4999876, "CONT": 0.35, "DIOD": 0.5873,
}


def set_signal(port: str, signal: DemoSignal) -> None:
    """Change what the simulated instrument on ``port`` sees at its input."""
    with _STATES_LOCK:
        _SIGNALS[port] = signal


def signal_for(port: str) -> DemoSignal | None:
    with _STATES_LOCK:
        return _SIGNALS.get(port)


def _active_range(function: str, fixed: float | None, value: float) -> float | None:
    """Range a reading is taken in; None for functions without ranges."""
    if function == "CONT":
        return 1000.0
    if function == "DIOD":
        return 1.0
    if function in ("FREQ", "PER", "VOLT:DC:RAT"):
        return None
    if fixed is not None:
        return fixed
    ranges = function_ranges(function)
    return next((r for r in ranges if abs(value) <= r * 1.2), ranges[-1])


class _FakeSerial:
    def __init__(self, port: str, state: _State, seed: int):
        self.port = port
        self.state = state
        self.timeout = 3
        self.is_open = True
        self.dsr = True
        self._out = bytearray()
        # Answers that are still being measured: (time when ready, bytes).
        # Like the real instrument, READ? returns at once and the answer
        # arrives after the integration time.
        self._pending: list[tuple[float, bytes]] = []
        self._random = random.Random(seed)
        self._t0 = time.monotonic()

    # pyserial-like API -------------------------------------------------
    def write(self, data: bytes):
        if b"\x03" in data:  # device clear: abort the measurement, drop answers
            self._pending.clear()
            self._out.clear()
        for line in data.decode("ascii").splitlines():
            line = line.strip().replace("\x03", "")
            if line:
                self._handle(line)
        return len(data)

    def flush(self):
        pass

    def reset_input_buffer(self):
        self._collect()
        self._out.clear()

    def _collect(self):
        now = time.monotonic()
        while self._pending and self._pending[0][0] <= now:
            self._out.extend(self._pending.pop(0)[1])

    def _wait_for(self, done) -> None:
        """Wait (up to ``timeout``) until ``done()`` is true for the received bytes."""
        deadline = time.monotonic() + (self.timeout if self.timeout is not None else 1e9)
        while True:
            self._collect()
            if done() or time.monotonic() >= deadline:
                return
            time.sleep(0.005)

    def read(self, size=1):
        self._wait_for(lambda: len(self._out) >= size)
        chunk = bytes(self._out[:size])
        del self._out[:size]
        return chunk

    def read_until(self, expected=b"\n", size=None):
        self._wait_for(lambda: expected in self._out)
        index = self._out.index(expected) + len(expected) if expected in self._out \
            else len(self._out)
        line = bytes(self._out[:index])
        del self._out[:index]
        return line

    readline = read_until

    def close(self):
        self.is_open = False

    # command handling ----------------------------------------------------
    def _reply(self, text: str, delay: float = 0.0):
        ready = max([time.monotonic() + delay] + [at for at, _ in self._pending])
        self._pending.append((ready, f"{text}\r\n".encode("ascii")))

    def _input_value(self) -> float:
        """The signal at the input (base unit), before range and resolution."""
        s = self.state
        signal = signal_for(s.port)
        if signal is not None and signal.function == s.function:
            return signal.value(time.monotonic() - s.configured_at, self._random)
        base = _BASE_VALUES.get(s.function, 1.0)
        t = time.monotonic() - self._t0
        if s.function == "CONT" and self._random.random() < 0.3:
            return OVERLOAD_VALUE
        return base * (1 + 2e-5 * math.sin(t / 20.0))

    def _measured(self, value: float) -> float:
        """Range, instrument noise and resolution, as the instrument would report it."""
        s = self.state
        if abs(value) >= OVERLOAD_VALUE:
            return OVERLOAD_VALUE
        rng = _active_range(s.function, s.range, value)
        kind = "dc" if s.function in ("VOLT:DC", "CURR:DC", "RES", "FRES", "VOLT:DC:RAT") \
            else "ac" if s.function in ("VOLT:AC", "CURR:AC") else "other"
        if rng is not None and abs(value) > rng * 1.2:
            return OVERLOAD_VALUE
        # Instrument noise: about one count of 6½ digits (1 ppm of the range) at 10 NPLC,
        # more when integrating shorter (manual, chapter 8); AC and frequency a little noisier.
        if kind == "dc":
            scale = (rng if rng is not None else max(abs(value), 1e-6)) * 1e-6
            value += self._random.gauss(0, 1) * scale * (10 / max(s.nplc, 0.02)) ** 0.5
        else:
            value += self._random.gauss(0, 1) * max(abs(value), 1e-6) * 2e-6
        step = None
        if rng is not None and kind == "dc":
            step = rng * next((r for n, r in _DC_RESOLUTION if s.nplc <= n * 1.0001),
                              _DC_RESOLUTION[-1][1])
        elif rng is not None and kind == "ac":
            step = rng * 10.0 ** (-s.ac_digits)
        if step:
            value = round(value / step) * step
        return value

    def _value(self) -> float:
        s = self.state
        value = self._measured(self._input_value())
        if value >= OVERLOAD_VALUE:
            return value
        if s.math_on and s.math == "NULL":
            if s.null_offset is None:
                s.null_offset = value
            value -= s.null_offset
        elif s.math_on and s.math in ("DB", "DBM"):
            value = 10 * math.log10(max(value, 1e-12) ** 2 / 600 / 1e-3)
        return value

    def _handle(self, command: str):
        s = self.state
        upper = command.upper()
        if upper == "*IDN?":
            self._reply("HEWLETT-PACKARD,34401A,0,10-5-2")
        elif upper == "CAL:STR?":
            self._reply('"' + s.message.replace('"', '""') + '"')
        elif upper.startswith("CAL:STR "):
            if s.secured:
                s.errors.append('-203,"Command protected"')
            else:
                match = re.match(r"CAL:STR\s+'(.*)'$", command, re.S)
                if match:
                    s.message = match.group(1).replace("''", "'")
        elif upper == "CAL:COUN?":
            self._reply(f"+{s.count}")
        elif upper == "CAL:SEC:STAT?":
            self._reply("1" if s.secured else "0")
        elif upper.startswith("CAL:SEC:STAT "):
            arg = command.split(" ", 1)[1]
            state, _, code = arg.partition(",")
            if code.strip().upper() != s.code:
                s.errors.append('-224,"Illegal parameter value"')
            else:
                s.secured = state.strip().upper() in ("ON", "1")
        elif upper == "SYST:VERS?":
            self._reply("1991.0")
        elif upper == "ROUT:TERM?":
            self._reply("FRON")
        elif upper == "SYST:ERR?":
            self._reply(s.errors.pop(0) if s.errors else '+0,"No error"')
        elif upper == "*CLS":
            s.errors.clear()
        elif upper == "*RST":
            s.reset()
        elif upper == "*TST?":
            self._reply("+0", delay=0.5)
        elif upper.startswith("CONF:"):
            body, _, args = upper[5:].partition(" ")
            s.function = body if body in _BASE_VALUES else s.function
            parts = [part.strip() for part in args.split(",")] if args.strip() else []
            s.range = None
            if parts and parts[0] not in ("DEF", "MIN", "MAX", "AUTO"):
                s.range = float(parts[0])
            if len(parts) > 1:
                keyword = {"MAX": 4, "DEF": 5, "MIN": 6}
                if parts[1] in keyword:
                    s.ac_digits = keyword[parts[1]]
                elif s.range:
                    s.ac_digits = max(4, min(6, round(-math.log10(float(parts[1]) / s.range))))
            s.configured_at = time.monotonic()
            s.math_on = False
            s.null_offset = None
            s.stats = []
        elif ":RANG:AUTO " in upper:
            if upper.endswith("ON") and not upper.startswith(("FREQ:", "PER:")):
                s.range = None
        elif ":RANG " in upper:
            if not upper.startswith(("FREQ:", "PER:")):   # frequency: input voltage range
                s.range = float(upper.rsplit(" ", 1)[1])
        elif upper.endswith(":NPLC") or ":NPLC " in upper:
            s.nplc = float(upper.rsplit(" ", 1)[1])
        elif upper.startswith("SAMP:COUN "):
            s.samples = int(float(upper.split(" ", 1)[1]))
        elif upper.startswith("CALC:FUNC "):
            s.math = upper.split(" ", 1)[1]
        elif upper.startswith("CALC:STAT "):
            s.math_on = upper.endswith("ON")
            s.null_offset = None
            s.stats = []
        elif upper.startswith("CALC:NULL:OFFS "):
            s.null_offset = float(upper.split(" ", 1)[1])
        elif upper in ("READ?", "FETC?"):
            if s.function in ("CONT", "DIOD"):
                integration = 0.02
            else:
                integration = s.nplc / 50.0
            values = [self._value() for _ in range(s.samples)]
            s.stats.extend(values)
            self._reply(",".join(f"{v:+.8E}" for v in values),
                        delay=min(MAX_READING_TIME, s.samples * (integration + 0.01)))
        elif upper == "CALC:AVER:MIN?":
            self._reply(f"{min(s.stats, default=0):+.8E}")
        elif upper == "CALC:AVER:MAX?":
            self._reply(f"{max(s.stats, default=0):+.8E}")
        elif upper == "CALC:AVER:AVER?":
            avg = sum(s.stats) / len(s.stats) if s.stats else 0.0
            self._reply(f"{avg:+.8E}")
        elif upper == "CALC:AVER:COUN?":
            self._reply(f"+{len(s.stats)}")
        elif upper.endswith("?"):
            self._reply("+0")
        # every other command is accepted silently


class SimulatedHP34401A(HP34401A):
    """Driver with a simulated serial port."""

    def __init__(self, port: str, message: str = ""):
        super().__init__(port)
        with _STATES_LOCK:
            if port not in _STATES:
                count = 253 if port.endswith("1") else 219
                _STATES[port] = _State(port, message, count)
            self._state = _STATES[port]

    def _open_serial(self):
        time.sleep(0.05)
        return _FakeSerial(self.port, self._state, seed=hash(self.port) & 0xFFFF)

    def discard_pending_output(self, quiet_time=0.0, max_time=0.0):
        if self.connection is not None:
            self.connection.reset_input_buffer()


SIMULATED = [("SIM-1", "Demo-1"), ("SIM-2", "Demo-2")]


def simulated_devices() -> list[DeviceInfo]:
    devices = []
    for port, message in SIMULATED:
        meter = SimulatedHP34401A(port, message)
        identification = meter.connect()
        info = DeviceInfo(
            port=port, identification=identification,
            calibration_message=meter.calibration_message(),
            calibration_count=meter.calibration_count(),
            firmware=meter.query("SYST:VERS?"), terminals=meter.terminals(),
            usb_serial="SIMULATION", port_description="Simulated instrument", simulated=True,
        )
        meter.close()
        devices.append(info)
    return devices
