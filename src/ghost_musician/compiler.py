"""Turn validated scores into hardware-independent MIDI event timelines."""

from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Any, Optional, Union

from .score import ScoreError, _as_fraction, _measure_length


@dataclass(frozen=True)
class NoteOn:
    """Start a MIDI note at an absolute quarter-note position."""

    beat: Fraction
    note: int
    velocity: int
    channel: Optional[int] = None
    instrument: Optional[str] = None


@dataclass(frozen=True)
class NoteOff:
    """Release a MIDI note at an absolute quarter-note position."""

    beat: Fraction
    note: int
    velocity: int = 0
    channel: Optional[int] = None
    instrument: Optional[str] = None


@dataclass(frozen=True)
class ControlChange:
    """Set a MIDI controller at an absolute quarter-note position."""

    beat: Fraction
    control: int
    value: int
    channel: Optional[int] = None
    instrument: Optional[str] = None


MidiEvent = Union[NoteOn, NoteOff, ControlChange]
_EVENT_ORDER = {NoteOff: 0, ControlChange: 1, NoteOn: 2}
_MAX_EVENTS = 100_000


@dataclass(frozen=True)
class TempoChange:
    """Set the tempo in quarter notes per minute from an absolute beat."""

    beat: Fraction
    bpm: Fraction


@dataclass(frozen=True)
class Timeline:
    """Ordered MIDI events and total score length, including trailing rests."""

    bpm: Fraction
    duration_beats: Fraction
    events: tuple[MidiEvent, ...]
    tempo_changes: tuple[TempoChange, ...] = ()


def compile_score(score: dict[str, Any]) -> Timeline:
    """Compile the dictionary returned by parse_score without modifying it."""
    measure_length = _measure_length(score["time_signature"])
    events = []
    offset = Fraction(0)
    for index, entry in enumerate(score["arrangement"]):
        pattern = score["patterns"][entry["pattern"]]
        length = pattern["measures"] * measure_length
        repeat = entry["repeat"]
        event_count = 2 * len(pattern["notes"]) + len(pattern["events"])
        if len(events) + event_count * repeat > _MAX_EVENTS:
            raise ScoreError(
                "TOO_MANY_EVENTS",
                f"$.arrangement[{index}].repeat",
                f"Compiled timeline may contain at most {_MAX_EVENTS:,} events.",
            )
        if event_count == 0:
            offset += length * repeat
            continue

        pattern_events = _compile_pattern(pattern)
        for _ in range(repeat):
            events.extend(replace(event, beat=offset + event.beat) for event in pattern_events)
            offset += length

    return Timeline(_as_fraction(score["bpm"]), offset, tuple(events))


def _compile_pattern(pattern: dict[str, Any]) -> list[MidiEvent]:
    events: list[MidiEvent] = []
    default_instrument = pattern.get("instrument")
    for note in pattern["notes"]:
        beat = _as_fraction(note["beat"])
        instrument = note.get("instrument", default_instrument)
        events.append(NoteOn(beat, note["note"], note["velocity"], instrument=instrument))
        events.append(NoteOff(beat + _as_fraction(note["duration"]), note["note"], instrument=instrument))
    for event in pattern["events"]:
        events.append(ControlChange(
            _as_fraction(event["beat"]), event["control"], event["value"],
            instrument=event.get("instrument", default_instrument),
        ))
    # At a pattern boundary, only releases from the previous pattern can be
    # present, so concatenating sorted repetitions preserves the same order.
    events.sort(key=lambda event: (event.beat, _EVENT_ORDER[type(event)]))
    return events
