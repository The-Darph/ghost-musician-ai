"""Parse and validate versioned JSON scores without accessing MIDI devices."""

import json
import math
from fractions import Fraction
from typing import Any


class ScoreError(ValueError):
    """A score error with a stable code and a JSON path."""

    def __init__(self, code: str, path: str, message: str):
        super().__init__(message)
        self.code = code
        self.path = path


def parse_score(text: str) -> dict[str, Any]:
    """Parse JSON into a validated score with note defaults and repeats resolved."""
    try:
        score = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    except json.JSONDecodeError as error:
        raise ScoreError("INVALID_JSON", "$", str(error)) from error
    except ScoreError:
        raise
    except (ValueError, RecursionError) as error:
        raise ScoreError("INVALID_JSON", "$", str(error)) from error

    if not isinstance(score, dict):
        raise ScoreError("INVALID_SCORE", "$", "Expected an object.")
    version = score.get("schema_version")
    if type(version) is not int or version != 1:
        raise ScoreError("UNSUPPORTED_VERSION", "$.schema_version", "Expected schema version 1.")
    _object(score, "$", required=("schema_version", "bpm", "time_signature", "patterns", "arrangement"),
            optional=("defaults",))
    _positive_number(score["bpm"], "$.bpm")
    signature = _array(score["time_signature"], "$.time_signature")
    if len(signature) != 2:
        _invalid("$.time_signature", "Expected [numerator, denominator].")
    numerator, denominator = signature
    _integer(numerator, "$.time_signature[0]", minimum=1)
    _integer(denominator, "$.time_signature[1]", minimum=1)
    if denominator & (denominator - 1):
        _invalid("$.time_signature[1]", "Expected a power of two.")

    defaults = _object(score.get("defaults", {}), "$.defaults", optional=("duration", "velocity"))
    if "duration" in defaults:
        _positive_number(defaults["duration"], "$.defaults.duration")
    if "velocity" in defaults:
        _integer(defaults["velocity"], "$.defaults.velocity", minimum=1, maximum=127)

    patterns = score["patterns"]
    if not isinstance(patterns, dict) or not patterns:
        _invalid("$.patterns", "Expected a nonempty object of named patterns.")
    measure_length = _measure_length(signature)
    for name, pattern in patterns.items():
        path = f"$.patterns[{json.dumps(name)}]"
        if not name.strip():
            _invalid(path, "Expected a nonblank pattern name.")
        _validate_pattern(pattern, path, measure_length, defaults)

    arrangement = _array(score["arrangement"], "$.arrangement")
    if not arrangement:
        _invalid("$.arrangement", "Expected at least one pattern reference.")
    for index, entry in enumerate(arrangement):
        path = f"$.arrangement[{index}]"
        _object(entry, path, required=("pattern",), optional=("repeat",))
        name = entry["pattern"]
        if not isinstance(name, str) or name not in patterns:
            _invalid(f"{path}.pattern", "Expected the name of a defined pattern.")
        _integer(entry.setdefault("repeat", 1), f"{path}.repeat", minimum=1)

    return score


def _validate_pattern(pattern, path, measure_length, defaults):
    _object(pattern, path, required=("measures",), optional=("notes", "events", "instrument"))
    _validate_instrument(pattern, path)
    _integer(pattern["measures"], f"{path}.measures", minimum=1)
    length = pattern["measures"] * measure_length

    notes = _array(pattern.setdefault("notes", []), f"{path}.notes")
    for index, note in enumerate(notes):
        note_path = f"{path}.notes[{index}]"
        _object(note, note_path, required=("beat", "note"), optional=("duration", "velocity", "instrument"))
        _validate_instrument(note, note_path)
        beat = _beat(note["beat"], f"{note_path}.beat", length)
        _integer(note["note"], f"{note_path}.note", minimum=0, maximum=127)
        for key in ("duration", "velocity"):
            if key not in note and key in defaults:
                note[key] = defaults[key]
            if key not in note:
                _invalid(f"{note_path}.{key}", f"Specify {key} on the note or in score defaults.")
        duration = _positive_number(note["duration"], f"{note_path}.duration")
        if beat + duration > length:
            _invalid(f"{note_path}.duration", "Note must end within the pattern.")
        _integer(note["velocity"], f"{note_path}.velocity", minimum=1, maximum=127)

    events = _array(pattern.setdefault("events", []), f"{path}.events")
    for index, event in enumerate(events):
        event_path = f"{path}.events[{index}]"
        _object(event, event_path, required=("beat", "type", "control", "value"),
                optional=("instrument",))
        _validate_instrument(event, event_path)
        if event["type"] != "control_change":
            _invalid(f"{event_path}.type", "Expected control_change.")
        _beat(event["beat"], f"{event_path}.beat", length)
        for key in ("control", "value"):
            _integer(event[key], f"{event_path}.{key}", minimum=0, maximum=127)


def _validate_instrument(value, path):
    if "instrument" in value:
        name = value["instrument"]
        if not isinstance(name, str) or not name.strip():
            _invalid(f"{path}.instrument", "Expected a nonblank instrument alias.")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ScoreError("INVALID_JSON", "$", f"Duplicate property {key!r}.")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ScoreError("INVALID_JSON", "$", f"{value} is not a JSON number.")


def _invalid(path, message):
    raise ScoreError("INVALID_SCORE", path, message)


def _object(value, path, *, required=(), optional=()):
    if not isinstance(value, dict):
        _invalid(path, "Expected an object.")
    for key in required:
        if key not in value:
            _invalid(f"{path}.{key}", "Required property is missing.")
    for key in value:
        if key not in required and key not in optional:
            _invalid(f"{path}[{json.dumps(key)}]", "Unknown property.")
    return value


def _array(value, path):
    if not isinstance(value, list):
        _invalid(path, "Expected an array.")
    return value


def _integer(value, path, *, minimum, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        bounds = f"from {minimum} through {maximum}" if maximum is not None else f"at least {minimum}"
        _invalid(path, f"Expected an integer {bounds}.")


def _measure_length(signature):
    numerator, denominator = signature
    return Fraction(4 * numerator, denominator)


def _as_fraction(value):
    # Use the decoded decimal spelling so 0.1 + 0.2 can end exactly on a boundary.
    return Fraction(str(value)) if type(value) is float else Fraction(value)


def _number(value, path):
    if type(value) is int or (type(value) is float and math.isfinite(value)):
        return _as_fraction(value)
    _invalid(path, "Expected a finite number.")


def _positive_number(value, path):
    number = _number(value, path)
    if number <= 0:
        _invalid(path, "Expected a number greater than zero.")
    return number


def _beat(value, path, length):
    beat = _number(value, path)
    if not 0 <= beat < length:
        _invalid(path, "Expected a position within the pattern, before its end.")
    return beat
