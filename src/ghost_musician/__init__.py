"""Ghost Musician's Python library."""

from .compiler import ControlChange, MidiEvent, NoteOff, NoteOn, TempoChange, Timeline, compile_score
from .instruments import (
    Instrument,
    InstrumentError,
    RoutedEvent,
    RoutedTimeline,
    discover_outputs,
    load_instruments,
    open_outputs,
    resolve_instrument,
    route_timeline,
)
from .midi_file import load_midi_file
from .performance import PerformanceResult, play_timeline
from .score import ScoreError, parse_score

__all__ = [
    "ControlChange",
    "Instrument",
    "InstrumentError",
    "MidiEvent",
    "NoteOff",
    "NoteOn",
    "PerformanceResult",
    "RoutedEvent",
    "RoutedTimeline",
    "ScoreError",
    "TempoChange",
    "Timeline",
    "compile_score",
    "discover_outputs",
    "load_instruments",
    "load_midi_file",
    "open_outputs",
    "parse_score",
    "play_timeline",
    "resolve_instrument",
    "route_timeline",
]
