"""Load Standard MIDI Files into Ghost Musician timelines."""

from fractions import Fraction
from os import PathLike
from pathlib import Path
from typing import Union

from mido import MidiFile

from .compiler import ControlChange, MidiEvent, NoteOff, NoteOn, TempoChange, Timeline
from .score import ScoreError


def load_midi_file(path: Union[str, PathLike[str]]) -> Timeline:
    """Read a type 0 or 1 MIDI file using quarter-note tick timing."""
    try:
        file = Path(path).open("rb")
    except OSError as error:
        raise ScoreError("INPUT_ERROR", "$", str(error)) from error

    try:
        with file:
            midi = MidiFile(file=file)
    except (EOFError, OSError, ValueError, IndexError, KeyError, OverflowError) as error:
        message = str(error) or "Unexpected end of MIDI file."
        raise ScoreError("INVALID_MIDI", "$", message) from error

    if midi.type not in (0, 1):
        raise ScoreError("UNSUPPORTED_MIDI_FORMAT", "$", "Expected a type 0 or type 1 MIDI file.")
    if not midi.tracks or (midi.type == 0 and len(midi.tracks) != 1):
        raise ScoreError("INVALID_MIDI", "$", "Invalid track count for this MIDI file type.")
    if midi.ticks_per_beat <= 0:
        raise ScoreError("UNSUPPORTED_MIDI_TIMING", "$", "Expected positive ticks per quarter note.")

    initial_bpm = Fraction(120)
    tempo_changes: list[TempoChange] = []
    events: list[MidiEvent] = []
    tick = 0
    for index, message in enumerate(midi.merged_track):
        tick += message.time
        beat = Fraction(tick, midi.ticks_per_beat)
        location = f"$.merged_track[{index}]"
        if message.type == "set_tempo":
            if message.tempo == 0:
                raise ScoreError("INVALID_MIDI", location, "MIDI tempo must be positive.")
            bpm = Fraction(60_000_000, message.tempo)
            if tick == 0:
                initial_bpm = bpm
            else:
                tempo_changes.append(TempoChange(beat, bpm))
        elif message.is_meta:
            continue
        elif message.type == "note_off":
            events.append(NoteOff(beat, message.note, message.velocity, message.channel))
        elif message.type == "note_on":
            if message.velocity == 0:
                events.append(NoteOff(beat, message.note, channel=message.channel))
            else:
                events.append(NoteOn(beat, message.note, message.velocity, message.channel))
        elif message.type == "control_change":
            events.append(ControlChange(beat, message.control, message.value, message.channel))
        else:
            raise ScoreError(
                "UNSUPPORTED_MIDI_MESSAGE", location,
                f"Unsupported MIDI message type: {message.type}.",
            )

    return Timeline(initial_bpm, Fraction(tick, midi.ticks_per_beat), tuple(events),
                    tuple(tempo_changes))
