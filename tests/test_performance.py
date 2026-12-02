import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from ghost_musician import (
    ControlChange, Instrument, NoteOff, NoteOn, TempoChange, Timeline,
    compile_score, parse_score, play_timeline, route_timeline,
)
from ghost_musician.cli import main

from mido import Message, MidiFile


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.backend = Mock()
        self.backend.get_output_names.return_value = ("first", "second")
        self.outputs = {name: Mock() for name in ("first", "second")}
        self.backend.open_output.side_effect = lambda name, **kwargs: self.outputs[name]
        self.time = 10.0
        self.sent = []
        for name, output in self.outputs.items():
            output.send.side_effect = self.record(name)

    def record(self, name):
        def send(message):
            self.sent.append((self.time, name, message.type, message.channel))
        return send

    def wait(self, duration):
        self.time += duration

    def route(self, timeline):
        return route_timeline(timeline, backend=self.backend,
                              instruments={"a": Instrument("first"), "b": Instrument("second", 10)})

    def play(self, timeline, **kwargs):
        return play_timeline(self.route(timeline), backend=self.backend, clock=lambda: self.time,
                             wait=kwargs.pop("wait", self.wait), **kwargs)

    def test_tempo_changes_polyphony_multiple_ports_and_trailing_rest(self):
        timeline = Timeline(120, 4, (
            NoteOn(0, 60, 80, instrument="a"),
            NoteOn(0, 36, 90, instrument="b"),
            ControlChange(1, 74, 20, instrument="a"),
            NoteOff(2, 36, instrument="b"),
            NoteOff(3, 60, instrument="a"),
        ), (TempoChange(1, 60),))
        result = self.play(timeline)
        self.assertEqual(self.sent, [
            (10, "first", "note_on", 0), (10, "second", "note_on", 9),
            (10.5, "first", "control_change", 0), (11.5, "second", "note_off", 9),
            (12.5, "first", "note_off", 0),
        ])
        self.assertEqual((result.status, result.messages_sent, result.cleanup_messages_sent),
                         ("completed", 5, 0))
        self.assertEqual((result.elapsed_seconds, result.scheduled_seconds), (3.5, 3.5))
        for output in self.outputs.values():
            output.close.assert_called_once()

    def test_stop_releases_hold_pedal_and_active_note(self):
        stop = Event()
        timeline = Timeline(120, 8, (
            ControlChange(0, 64, 127, instrument="a"),
            NoteOn(0, 60, 80, instrument="a"),
            NoteOff(4, 60, instrument="a"),
        ))
        result = self.play(timeline, stop=stop, wait=lambda _: stop.set())
        self.assertEqual((result.status, result.messages_sent, result.cleanup_messages_sent,
                          result.active_notes_remaining), ("stopped", 2, 2, 0))
        messages = [call.args[0] for call in self.outputs["first"].send.call_args_list]
        self.assertEqual((messages[-2].type, messages[-2].control, messages[-2].value),
                         ("control_change", 64, 0))
        self.assertEqual((messages[-1].type, messages[-1].note), ("note_off", 60))

    def test_ctrl_c_cleans_up(self):
        def interrupt(_):
            raise KeyboardInterrupt

        result = self.play(Timeline(120, 4, (NoteOn(0, 60, 80, instrument="a"),)), wait=interrupt)
        self.assertEqual((result.status, result.messages_sent, result.cleanup_messages_sent),
                         ("stopped", 1, 1))
        self.outputs["first"].close.assert_called_once()

    def test_send_and_cleanup_failure_reports_remaining_note(self):
        self.outputs["first"].send.side_effect = [None, OSError("offline"), OSError("offline")]
        timeline = Timeline(120, 2, (NoteOn(0, 60, 80, instrument="a"),
                                     NoteOff(1, 60, instrument="a")))
        result = self.play(timeline)
        self.assertEqual((result.status, result.error_code, result.messages_sent,
                          result.active_notes_remaining), ("failed", "OUTPUT_SEND_FAILED", 1, 1))
        self.assertEqual(len(result.cleanup_errors), 1)
        self.outputs["first"].close.assert_called_once()

    def test_prepare_all_ports_before_transmitting(self):
        self.backend.open_output.side_effect = [self.outputs["first"], OSError("offline")]
        result = self.play(Timeline(120, 1, (NoteOn(0, 60, 80, instrument="a"),
                                            NoteOn(0, 36, 80, instrument="b"))))
        self.assertEqual((result.status, result.error_code, result.messages_sent),
                         ("failed", "OUTPUT_OPEN_FAILED", 0))
        self.assertEqual(self.sent, [])
        self.outputs["first"].close.assert_called_once()

    def test_close_failure_is_reported(self):
        self.outputs["first"].close.side_effect = OSError("close failed")
        result = self.play(Timeline(120, 1, (NoteOn(0, 60, 80, instrument="a"),
                                            NoteOff(1, 60, instrument="a"))))
        self.assertEqual((result.status, result.error_code), ("failed", "CLEANUP_FAILED"))
        self.assertIn("close failed", result.cleanup_errors[0])

    def test_joint_pattern_routes_to_both_ports_at_the_same_beat(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "two-instruments.json"
        timeline = compile_score(parse_score(example.read_text(encoding="utf-8")))
        aliases = {"synth": Instrument("first"), "drums": Instrument("second", 10)}
        routed = route_timeline(timeline, instruments=aliases, backend=self.backend)
        self.assertEqual([(event.beat, event.port) for event in routed.events[:2]],
                         [(0, "first"), (0, "second")])
        self.assertEqual(routed.events[1].message.channel, 9)

    def test_cli_plays_score_and_midi_with_fake_outputs(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "six-eight.json"
        with tempfile.TemporaryDirectory() as directory:
            midi_path = Path(directory) / "example.mid"
            midi = MidiFile(type=0)
            midi.add_track().extend([
                Message("note_on", note=60, velocity=80, channel=3),
                Message("note_off", note=60, time=480, channel=3),
            ])
            midi.save(midi_path)
            for source, expected in ((example, 6), (midi_path, 2)):
                with self.subTest(source=source):
                    output = io.StringIO()
                    with patch("ghost_musician.cli.route_timeline", side_effect=lambda timeline, **kw:
                               route_timeline(timeline, backend=self.backend, **kw)), patch(
                        "ghost_musician.cli.play_timeline", side_effect=lambda timeline:
                        play_timeline(timeline, backend=self.backend, clock=lambda: self.time, wait=self.wait)
                    ), redirect_stdout(output):
                        code = main(["play", "--score", str(source), "--instrument", "first", "--json"])
                    result = json.loads(output.getvalue())
                    self.assertEqual((code, result["status"], result["messages_sent"]),
                                     (0, "completed", expected))
