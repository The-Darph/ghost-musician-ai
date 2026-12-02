import json
import unittest
from fractions import Fraction
from pathlib import Path

from ghost_musician import ControlChange, NoteOff, NoteOn, ScoreError, compile_score, parse_score


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "six-eight.json"


class CompilerTests(unittest.TestCase):
    def load_example(self):
        return json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def compile(self, score):
        return compile_score(parse_score(json.dumps(score)))

    def test_repeats_expand_into_absolute_events(self):
        score = parse_score(EXAMPLE.read_text(encoding="utf-8"))
        before = json.dumps(score)
        timeline = compile_score(score)

        self.assertEqual(timeline.bpm, 120)
        self.assertEqual(timeline.duration_beats, 6)
        self.assertEqual(timeline.events, (
            NoteOn(Fraction(1, 2), 60, 80),
            ControlChange(Fraction(3, 2), 74, 64),
            NoteOff(Fraction(3), 60),
            NoteOn(Fraction(7, 2), 60, 80),
            ControlChange(Fraction(9, 2), 74, 64),
            NoteOff(Fraction(6), 60),
        ))
        self.assertEqual(json.dumps(score), before)

    def test_pattern_boundary_order_and_trailing_rest(self):
        score = self.load_example()
        score["patterns"]["next"] = {
            "measures": 2,
            "notes": [
                {"beat": 0, "note": 60, "duration": 1},
                {"beat": 0, "note": 55, "duration": 2},
            ],
            "events": [
                {"beat": 0, "type": "control_change", "control": 74, "value": 32},
                {"beat": 0, "type": "control_change", "control": 1, "value": 64},
                {"beat": 1, "type": "control_change", "control": 1, "value": 0},
            ],
        }
        score["arrangement"].append({"pattern": "next"})
        timeline = self.compile(score)

        self.assertEqual(timeline.duration_beats, 12)
        self.assertEqual(timeline.events[5:], (
            NoteOff(Fraction(6), 60),
            ControlChange(Fraction(6), 74, 32),
            ControlChange(Fraction(6), 1, 64),
            NoteOn(Fraction(6), 60, 80),
            NoteOn(Fraction(6), 55, 80),
            NoteOff(Fraction(7), 60),
            ControlChange(Fraction(7), 1, 0),
            NoteOff(Fraction(8), 55),
        ))

    def test_decimal_note_end_ties_with_control_change(self):
        score = self.load_example()
        pattern = score["patterns"]["phrase"]
        pattern["notes"][0].update(beat=0.1, duration=0.2)
        pattern["events"][0]["beat"] = 0.3
        timeline = self.compile(score)
        self.assertEqual(timeline.events[1], NoteOff(Fraction(3, 10), 60))
        self.assertEqual(timeline.events[2], ControlChange(Fraction(3, 10), 74, 64))

    def test_silent_repetitions_advance_the_timeline(self):
        score = self.load_example()
        score["patterns"]["rest"] = {"measures": 2}
        score["arrangement"].insert(0, {"pattern": "rest", "repeat": 100_000})
        timeline = self.compile(score)
        self.assertEqual(timeline.events[0].beat, Fraction(1_200_001, 2))
        self.assertEqual(timeline.duration_beats, 600_006)

    def test_event_limit_is_checked_before_expansion(self):
        score = self.load_example()
        score["arrangement"][0]["repeat"] = 100_000
        with self.assertRaises(ScoreError) as caught:
            self.compile(score)
        self.assertEqual(caught.exception.code, "TOO_MANY_EVENTS")
        self.assertEqual(caught.exception.path, "$.arrangement[0].repeat")
