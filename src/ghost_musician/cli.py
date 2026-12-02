"""Command-line entry point for Ghost Musician."""

import argparse
import json
import sys
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from typing import Optional, Sequence

from .compiler import compile_score
from .instruments import InstrumentError, discover_outputs, load_instruments, resolve_instrument, route_timeline
from .midi_file import load_midi_file
from .performance import play_timeline
from .score import ScoreError, parse_score


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Handle command-line arguments and return the process exit status."""
    parser = argparse.ArgumentParser(
        prog="ghost-musician",
        description="Ghost Musician MIDI performance tools",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('ghost-musician')}",
    )
    commands = parser.add_subparsers(dest="command")
    validate = commands.add_parser("validate", help="Validate a JSON score or MIDI file")
    _score_arguments(validate)
    play = commands.add_parser("play", help="Play a JSON score or MIDI file")
    _score_arguments(play)
    play.add_argument("--config", type=Path, help="Read instrument aliases from a JSON file")
    play.add_argument("--instrument", help="Default instrument alias or exact MIDI output name")
    instruments = commands.add_parser("instruments", help="Discover and resolve MIDI outputs")
    actions = instruments.add_subparsers(dest="action", required=True)
    list_outputs = actions.add_parser("list", help="List available MIDI output ports")
    list_outputs.add_argument("--json", action="store_true", help="Report the result as JSON")
    describe = actions.add_parser("describe", help="Resolve an instrument alias or port name")
    describe.add_argument("name", nargs="?", help="Alias or exact output name")
    describe.add_argument("--config", type=Path, help="Read instrument aliases from a JSON file")
    describe.add_argument("--json", action="store_true", help="Report the result as JSON")
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.score, args.json)
    if args.command == "play":
        return _play(args)
    if args.command == "instruments":
        return _instruments(args)
    parser.print_help()
    return 0


def _validate(path: Optional[Path], structured: bool) -> int:
    try:
        if _is_midi(path):
            timeline = load_midi_file(path)
            result = {"status": "valid", "format": "midi", "event_count": len(timeline.events)}
        else:
            score = _read_json_score(path)
            result = {"status": "valid", "schema_version": score["schema_version"]}
    except (OSError, UnicodeError) as error:
        failure = ScoreError("INPUT_ERROR", "$", str(error))
    except ScoreError as error:
        failure = error
    else:
        if structured:
            print(json.dumps(result))
        else:
            print("Score is valid.")
        return 0

    if structured:
        print(json.dumps({
            "status": "failed",
            "error": {"code": failure.code, "path": failure.path, "message": str(failure)},
        }))
    else:
        print(f"{failure.path}: {failure}", file=sys.stderr)
    return 1


def _instruments(args: argparse.Namespace) -> int:
    try:
        if args.action == "list":
            ports = discover_outputs()
            result = {"status": "ok", "ports": ports}
            lines = ports or ("No MIDI outputs available.",)
        else:
            configured = load_instruments(args.config) if args.config is not None else {}
            instrument = resolve_instrument(args.name, instruments=configured)
            result = {"status": "ok", "port": instrument.port, "channel": instrument.channel}
            lines = (f"{instrument.port} (MIDI channel {instrument.channel})",)
    except InstrumentError as error:
        if args.json:
            print(json.dumps({
                "status": "failed",
                "error": {"code": error.code, "message": str(error)},
            }))
        else:
            print(error, file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result))
    else:
        print("\n".join(lines))
    return 0


def _score_arguments(command):
    source = command.add_mutually_exclusive_group(required=True)
    source.add_argument("--score", type=Path, help="Read a UTF-8 JSON file or a .mid file")
    source.add_argument("--stdin", action="store_true", help="Read UTF-8 JSON from standard input")
    command.add_argument("--json", action="store_true", help="Report the result as JSON")


def _is_midi(path):
    return path is not None and path.suffix.lower() in {".mid", ".midi"}


def _read_json_score(path):
    text = (path.read_text(encoding="utf-8") if path is not None
            else sys.stdin.buffer.read().decode("utf-8"))
    return parse_score(text)


def _play(args):
    try:
        source = args.score
        timeline = load_midi_file(source) if _is_midi(source) else compile_score(_read_json_score(source))
        aliases = load_instruments(args.config) if args.config is not None else {}
        routed = route_timeline(timeline, instruments=aliases, instrument=args.instrument)
        result = play_timeline(routed)
    except KeyboardInterrupt:
        if args.json:
            print(json.dumps({"status": "stopped", "interrupted": True, "messages_sent": 0}))
        else:
            print("Performance stopped.", file=sys.stderr)
        return 130
    except (ScoreError, InstrumentError, OSError, UnicodeError) as error:
        detail = {"code": getattr(error, "code", "INPUT_ERROR"), "message": str(error)}
        if isinstance(error, ScoreError):
            detail["path"] = error.path
        if args.json:
            print(json.dumps({"status": "failed", "messages_sent": 0, "error": detail}))
        else:
            print(error, file=sys.stderr)
        return 1

    if args.json:
        report = asdict(result)
        code = report.pop("error_code")
        if code is not None:
            report["error"] = {"code": code, "message": result.error}
        print(json.dumps(report))
    else:
        stream = sys.stdout if result.status == "completed" else sys.stderr
        print(f"Performance {result.status}. Sent {result.messages_sent} scheduled MIDI messages.",
              file=stream)
        if result.error:
            print(result.error, file=stream)
        for error in result.cleanup_errors:
            print(error, file=stream)
    return {"completed": 0, "failed": 1, "stopped": 130}[result.status]
