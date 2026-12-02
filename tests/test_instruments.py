import io
import json
import unittest
from contextlib import redirect_stdout
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from ghost_musician import (
    Instrument,
    InstrumentError,
    NoteOn,
    Timeline,
    compile_score,
    load_instruments,
    open_outputs,
    parse_score,
    resolve_instrument,
    route_timeline,
)
from ghost_musician.cli import main


class InstrumentTests(unittest.TestCase):
    def setUp(self):
        self.backend = Mock()
        self.backend.get_output_names.return_value = ["Synth Port", "Drum Port"]
        self.aliases = {"synth": Instrument("Synth Port", 3), "drums": Instrument("Drum Port", 10)}

    def test_config_and_cli_description(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "instruments.local.json"
            config.write_text(json.dumps({
                "instruments": {"drums": {"port": "Drum Port", "channel": 10}},
            }), encoding="utf-8")
            self.assertEqual(load_instruments(config), {"drums": Instrument("Drum Port", 10)})
            output = io.StringIO()
            with patch("ghost_musician.instruments.discover_outputs", return_value=("Drum Port",)):
                with redirect_stdout(output):
                    self.assertEqual(main(["instruments", "describe", "drums",
                                           "--config", str(config), "--json"]), 0)
            self.assertEqual(json.loads(output.getvalue()),
                             {"status": "ok", "port": "Drum Port", "channel": 10})
            config.write_text('{"instruments":{"bad":{"port":"Drum Port","channel":true}}}',
                              encoding="utf-8")
            with self.assertRaises(InstrumentError) as caught:
                load_instruments(config)
            self.assertEqual(caught.exception.code, "INVALID_CONFIG")

    def test_route_named_patterns_to_multiple_ports(self):
        score = parse_score(json.dumps({
            "schema_version": 1,
            "bpm": 120,
            "time_signature": [4, 4],
            "defaults": {"duration": 1, "velocity": 80},
            "patterns": {
                "A": {"measures": 1, "instrument": "synth", "notes": [{"beat": 0, "note": 60}]},
                "B": {"measures": 1, "instrument": "drums", "notes": [{"beat": 0, "note": 38}]},
            },
            "arrangement": [{"pattern": "A"}, {"pattern": "B"}],
        }))
        result = route_timeline(compile_score(score), instruments=self.aliases, backend=self.backend)
        self.assertEqual(result.ports, ("Synth Port", "Drum Port"))
        self.assertEqual(result.duration_beats, 8)
        self.assertEqual(
            [(event.beat, event.port, event.message.channel, event.message.type)
             for event in result.events],
            [
                (0, "Synth Port", 2, "note_on"),
                (1, "Synth Port", 2, "note_off"),
                (4, "Drum Port", 9, "note_on"),
                (5, "Drum Port", 9, "note_off"),
            ],
        )
        self.backend.open_output.assert_not_called()

    def test_preserve_imported_channel_and_close_output(self):
        timeline = Timeline(Fraction(120), Fraction(1), (NoteOn(Fraction(0), 60, 80, channel=0),))
        result = route_timeline(timeline, instruments=self.aliases, instrument="drums",
                                backend=self.backend)
        self.assertEqual(result.events[0].message.channel, 0)
        with open_outputs(result, backend=self.backend) as outputs:
            self.assertEqual(set(outputs), {"Drum Port"})
        self.backend.open_output.assert_called_once_with("Drum Port", autoreset=False)
        self.backend.open_output.return_value.close.assert_called_once()
        self.backend.open_output.return_value.send.assert_not_called()

    def test_partial_open_closes_first_port(self):
        timeline = Timeline(Fraction(120), Fraction(1), (
            NoteOn(Fraction(0), 60, 80, instrument="synth"),
            NoteOn(Fraction(0), 38, 80, instrument="drums"),
        ))
        result = route_timeline(timeline, instruments=self.aliases, backend=self.backend)
        first = Mock()
        self.backend.open_output.side_effect = [first, OSError("disconnected")]
        with self.assertRaises(InstrumentError) as caught:
            with open_outputs(result, backend=self.backend):
                self.fail("Ports were not ready")
        self.assertEqual(caught.exception.code, "OUTPUT_OPEN_FAILED")
        first.close.assert_called_once()
        first.send.assert_not_called()

    def test_selection_does_not_substitute_ports(self):
        with self.assertRaises(InstrumentError) as caught:
            resolve_instrument(backend=self.backend)
        self.assertEqual(caught.exception.code, "AMBIGUOUS_OUTPUT")
        with self.assertRaises(InstrumentError) as caught:
            resolve_instrument("Synth", backend=self.backend)
        self.assertEqual(caught.exception.code, "OUTPUT_UNAVAILABLE")
        self.backend.get_output_names.return_value = ["Drum Port"]
        self.assertEqual(resolve_instrument(backend=self.backend), Instrument("Drum Port"))
        with self.assertRaises(InstrumentError) as caught:
            resolve_instrument("synth", instruments=self.aliases, backend=self.backend)
        self.assertEqual(caught.exception.code, "OUTPUT_UNAVAILABLE")
