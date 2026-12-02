import json
import subprocess
import sys
import unittest
from pathlib import Path

from ghost_musician import ScoreError, parse_score


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "six-eight.json"


class ScoreTests(unittest.TestCase):
    def test_fractional_compound_meter_and_defaults(self):
        score = parse_score(EXAMPLE.read_text(encoding="utf-8"))
        phrase = score["patterns"]["phrase"]
        self.assertEqual(phrase["notes"][0],
                         {"beat": 0.5, "note": 60, "duration": 2.5, "velocity": 80})
        self.assertEqual(phrase["events"][0]["beat"], 1.5)
        self.assertEqual(score["arrangement"][0]["repeat"], 2)

    def test_invalid_fields_report_paths(self):
        cases = [
            ("schema_version", True, "UNSUPPORTED_VERSION", "$.schema_version"),
            ("bpm", 0, "INVALID_SCORE", "$.bpm"),
            ("time_signature", [6, 3], "INVALID_SCORE", "$.time_signature[1]"),
            ("arrangement", [{"pattern": "missing"}], "INVALID_SCORE", "$.arrangement[0].pattern"),
            ("defaults", {"velocity": 0}, "INVALID_SCORE", "$.defaults.velocity"),
        ]
        for field, value, code, path in cases:
            with self.subTest(field=field):
                score = json.loads(EXAMPLE.read_text(encoding="utf-8"))
                score[field] = value
                with self.assertRaises(ScoreError) as caught:
                    parse_score(json.dumps(score))
                self.assertEqual((caught.exception.code, caught.exception.path), (code, path))

    def test_note_end_and_control_change_boundaries(self):
        for section, field, value in (("notes", "duration", 2.51), ("events", "beat", 3)):
            with self.subTest(section=section):
                score = json.loads(EXAMPLE.read_text(encoding="utf-8"))
                score["patterns"]["phrase"][section][0][field] = value
                with self.assertRaises(ScoreError) as caught:
                    parse_score(json.dumps(score))
                self.assertEqual(caught.exception.path, f'$.patterns["phrase"].{section}[0].{field}')

    def test_malformed_json_is_rejected(self):
        for text in ('{', '{"bpm": 100, "bpm": 120}', '{"bpm": NaN}'):
            with self.subTest(text=text), self.assertRaises(ScoreError) as caught:
                parse_score(text)
            self.assertEqual(caught.exception.code, "INVALID_JSON")


class ValidateCommandTests(unittest.TestCase):
    def run_validate(self, *arguments, text=None):
        return subprocess.run(
            [sys.executable, "-m", "ghost_musician", "validate", *arguments],
            input=text, capture_output=True, text=True, check=False,
        )

    def test_file_and_stdin(self):
        expected = {"status": "valid", "schema_version": 1}
        results = (
            self.run_validate("--score", str(EXAMPLE), "--json"),
            self.run_validate("--stdin", "--json", text=EXAMPLE.read_text(encoding="utf-8")),
        )
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual(json.loads(result.stdout), expected)

    def test_json_error(self):
        result = self.run_validate("--stdin", "--json", text="{")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)["error"]["code"], "INVALID_JSON")
