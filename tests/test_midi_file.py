import json
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from mido import Message, MetaMessage, MidiFile

from ghost_musician import ControlChange, NoteOff, NoteOn, ScoreError, TempoChange, load_midi_file


class MidiFileTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "example.MID"

    def make_file(self, file_type=0):
        midi = MidiFile(type=file_type, ticks_per_beat=480)
        midi.add_track()
        return midi

    def test_type_zero_preserves_order_and_default_tempo(self):
        midi = self.make_file()
        midi.tracks[0].extend([
            Message("note_on", channel=3, note=64, velocity=90, time=240),
            Message("control_change", channel=3, control=74, value=56),
            Message("note_on", channel=3, note=64, velocity=0, time=240),
            MetaMessage("end_of_track", time=480),
        ])
        midi.save(self.path)

        timeline = load_midi_file(self.path)
        self.assertEqual(timeline.bpm, 120)
        self.assertEqual(timeline.duration_beats, 2)
        self.assertEqual(timeline.tempo_changes, ())
        self.assertEqual(timeline.events, (
            NoteOn(Fraction(1, 2), 64, 90, channel=3),
            ControlChange(Fraction(1, 2), 74, 56, channel=3),
            NoteOff(Fraction(1), 64, channel=3),
        ))

    def test_type_one_merges_tracks_and_keeps_tempo_and_trailing_rest(self):
        midi = self.make_file(1)
        midi.tracks[0].extend([
            MetaMessage("set_tempo", tempo=600_000),
            MetaMessage("set_tempo", tempo=400_000, time=480),
            MetaMessage("end_of_track", time=960),
        ])
        midi.add_track().extend([
            Message("note_on", channel=9, note=38, velocity=80),
            Message("note_off", channel=9, note=38, velocity=20, time=720),
        ])
        midi.add_track().append(Message("control_change", control=7, value=25, time=240))
        midi.save(self.path)

        timeline = load_midi_file(str(self.path))
        self.assertEqual(timeline.bpm, 100)
        self.assertEqual(timeline.tempo_changes, (TempoChange(Fraction(1), Fraction(150)),))
        self.assertEqual(timeline.duration_beats, 3)
        self.assertEqual(timeline.events, (
            NoteOn(Fraction(0), 38, 80, channel=9),
            ControlChange(Fraction(1, 2), 7, 25, channel=0),
            NoteOff(Fraction(3, 2), 38, 20, channel=9),
        ))

    def test_unsupported_inputs_have_structured_errors(self):
        for case, code in (
            ("type_two", "UNSUPPORTED_MIDI_FORMAT"),
            ("smpte", "UNSUPPORTED_MIDI_TIMING"),
            ("program_change", "UNSUPPORTED_MIDI_MESSAGE"),
            ("zero_tempo", "INVALID_MIDI"),
            ("truncated", "INVALID_MIDI"),
        ):
            with self.subTest(case=case):
                midi = self.make_file(2 if case == "type_two" else 0)
                if case == "smpte":
                    midi.ticks_per_beat = -6360
                elif case == "program_change":
                    midi.tracks[0].append(Message("program_change", program=10))
                elif case == "zero_tempo":
                    midi.tracks[0].append(MetaMessage("set_tempo", tempo=0))
                midi.save(self.path)
                if case == "truncated":
                    self.path.write_bytes(self.path.read_bytes()[:-1])
                with self.assertRaises(ScoreError) as caught:
                    load_midi_file(self.path)
                self.assertEqual(caught.exception.code, code)

    def test_cli_validates_midi_filename_and_reports_file_errors(self):
        midi = self.make_file()
        midi.tracks[0].append(Message("note_on", note=60, velocity=80))
        midi.save(self.path)
        command = [
            sys.executable, "-m", "ghost_musician", "validate",
            "--score", str(self.path), "--json",
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout),
                         {"status": "valid", "format": "midi", "event_count": 1})

        self.path.unlink()
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)["error"]["code"], "INPUT_ERROR")
