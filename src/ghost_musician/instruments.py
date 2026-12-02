"""Discover MIDI outputs, load instrument aliases, and prepare routes."""

import json
from collections import Counter
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Mapping, Optional

import mido

from .compiler import ControlChange, NoteOn, TempoChange, Timeline
from .score import _unique_object


_BACKEND = mido.Backend("mido.backends.rtmidi")
_MIDI_FAILURES = (OSError, RuntimeError, ImportError, ValueError)


class InstrumentError(ValueError):
    """A configuration or MIDI output error with a stable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Instrument:
    """A physical port name and a human-facing MIDI channel (1–16)."""

    port: str
    channel: int = 1


@dataclass(frozen=True)
class RoutedEvent:
    """A timed MIDI message assigned to one output port."""

    beat: Fraction
    port: str
    message: mido.Message


@dataclass(frozen=True)
class RoutedTimeline:
    """A timeline ready for output preparation."""

    bpm: Fraction
    duration_beats: Fraction
    events: tuple[RoutedEvent, ...]
    tempo_changes: tuple[TempoChange, ...]
    ports: tuple[str, ...]


def load_instruments(path: Path) -> dict[str, Instrument]:
    """Read a JSON file with an instruments object keyed by alias."""
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except OSError as error:
        raise InstrumentError("CONFIG_INPUT_ERROR", str(error)) from error
    except (ValueError, RecursionError) as error:
        raise InstrumentError("INVALID_CONFIG", str(error)) from error
    if not isinstance(config, dict) or set(config) != {"instruments"}:
        raise InstrumentError("INVALID_CONFIG", "Expected a top-level instruments object.")
    entries = config["instruments"]
    if not isinstance(entries, dict):
        raise InstrumentError("INVALID_CONFIG", "Expected instruments to be an object.")
    instruments = {}
    for alias, entry in entries.items():
        if not alias.strip() or not isinstance(entry, dict) or set(entry) - {"port", "channel"}:
            raise InstrumentError("INVALID_CONFIG", f"Invalid instrument definition for {alias!r}.")
        port = entry.get("port")
        channel = entry.get("channel", 1)
        if not isinstance(port, str) or not port.strip():
            raise InstrumentError("INVALID_CONFIG", f"Expected a nonblank port for {alias!r}.")
        if type(channel) is not int or not 1 <= channel <= 16:
            raise InstrumentError("INVALID_CONFIG", f"Expected a channel from 1 through 16 for {alias!r}.")
        instruments[alias] = Instrument(port, channel)
    return instruments


def discover_outputs(*, backend=_BACKEND) -> tuple[str, ...]:
    """Return output names advertised by the MIDI backend."""
    try:
        return tuple(backend.get_output_names())
    except _MIDI_FAILURES as error:
        raise InstrumentError("MIDI_DISCOVERY_FAILED", str(error)) from error


def resolve_instrument(
    name: Optional[str] = None,
    *,
    instruments: Optional[Mapping[str, Instrument]] = None,
    backend=_BACKEND,
) -> Instrument:
    """Resolve an alias, exact port name, or the sole available output."""
    return _resolve(name, instruments or {}, Counter(discover_outputs(backend=backend)))


def _resolve(name, instruments, ports, *, alias_only=False):
    if name is None:
        if not ports:
            raise InstrumentError("NO_OUTPUTS", "No MIDI outputs are available.")
        if len(ports) != 1:
            raise InstrumentError("AMBIGUOUS_OUTPUT", "Select an instrument alias or an exact output name.")
        instrument = Instrument(next(iter(ports)))
    elif name in instruments:
        instrument = instruments[name]
    elif alias_only:
        raise InstrumentError("UNKNOWN_INSTRUMENT", f"Instrument alias {name!r} is not configured.")
    else:
        instrument = Instrument(name)

    count = ports[instrument.port]
    if count == 0:
        raise InstrumentError("OUTPUT_UNAVAILABLE", f"MIDI output {instrument.port!r} is unavailable.")
    if count > 1:
        raise InstrumentError("AMBIGUOUS_OUTPUT", f"Multiple MIDI outputs are named {instrument.port!r}.")
    return instrument


def route_timeline(
    timeline: Timeline,
    *,
    instruments: Optional[Mapping[str, Instrument]] = None,
    instrument: Optional[str] = None,
    backend=_BACKEND,
) -> RoutedTimeline:
    """Assign every event a port and channel without opening connections."""
    configured = instruments or {}
    available = Counter(discover_outputs(backend=backend)) if timeline.events else Counter()
    resolved = {}
    events = []
    for event in timeline.events:
        alias = event.instrument
        if alias not in resolved:
            resolved[alias] = _resolve(
                alias if alias is not None else instrument,
                configured,
                available,
                alias_only=alias is not None,
            )
        destination = resolved[alias]
        channel = destination.channel - 1 if event.channel is None else event.channel
        if isinstance(event, ControlChange):
            message = mido.Message(
                "control_change", channel=channel, control=event.control, value=event.value,
            )
        else:
            message = mido.Message(
                "note_on" if isinstance(event, NoteOn) else "note_off",
                channel=channel, note=event.note, velocity=event.velocity,
            )
        events.append(RoutedEvent(event.beat, destination.port, message))

    ports = tuple(dict.fromkeys(event.port for event in events))
    return RoutedTimeline(timeline.bpm, timeline.duration_beats, tuple(events),
                          timeline.tempo_changes, ports)


@contextmanager
def open_outputs(timeline: RoutedTimeline, *, backend=_BACKEND):
    """Open each routed port once and close it on exit or partial failure."""
    with ExitStack() as stack:
        ports = {}
        available = Counter(discover_outputs(backend=backend)) if timeline.ports else Counter()
        for name in timeline.ports:
            _resolve(name, {}, available)
            try:
                output = backend.open_output(name, autoreset=False)
            except _MIDI_FAILURES as error:
                raise InstrumentError("OUTPUT_OPEN_FAILED", f"Could not open {name!r}: {error}") from error
            stack.callback(_close_output, output, name)
            ports[name] = output
        yield ports


def _close_output(output, name):
    try:
        output.close()
    except _MIDI_FAILURES as error:
        raise InstrumentError("OUTPUT_CLOSE_FAILED", f"Could not close {name!r}: {error}") from error
