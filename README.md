# Ghost Musician

> A bridge between local or remote AI models and physical musical hardware

Ghost Musician is a Python library and command-line application that plays versioned JSON scores and supported Standard MIDI Files on physical instruments. It validates input, routes events to MIDI outputs, and reports playback and cleanup results.

The project is meant to be part of a creative act. You might ask an agent for a spooky four-bar melody, record the result from a hardware synth, and decide what to loop or play over.

## Installation

From the repository root, run `./setup.sh` with Python 3.9 or newer available as `python3`. The script creates or reuses `.venv` and installs the project in editable mode.

```bash
.venv/bin/ghost-musician --help
.venv/bin/ghost-musician --version
.venv/bin/python -m ghost_musician --version
.venv/bin/python -m unittest discover -s tests -v
```

## JSON scores

Validate a UTF-8 file or pipe JSON into the CLI. Use `--json` for a single result object on standard output. Exit status is 0 for a valid score, 1 for a score or input error, and 2 for incorrect command usage.

```bash
.venv/bin/ghost-musician validate --score examples/six-eight.json
.venv/bin/ghost-musician validate --stdin --json < examples/six-eight.json
```

In Python, pass JSON text to `parse_score`. It returns a dictionary with defaults applied and raises `ScoreError` with a code, JSON path, and message when validation fails.

```python
from pathlib import Path

from ghost_musician import parse_score

score = parse_score(Path("examples/six-eight.json").read_text(encoding="utf-8"))
```

### Score format version 1

- The top level requires integer `schema_version` set to 1, positive finite `bpm`, `time_signature` as `[numerator, denominator]`, a nonempty object of named `patterns`, and a nonempty `arrangement` array. The time signature takes positive integers and the denominator must be a power of two.
- Optional `defaults` supplies note `duration` and `velocity` when omitted from individual notes.
- Each pattern requires a positive integer `measures`. Its `notes` and `events` arrays default to empty.
- Each note requires `beat` and integer `note` (0–127), plus a positive `duration` and integer `velocity` (1–127), supplied directly or through defaults.
- Each event requires `beat`, `type` set to `control_change`, and integer `control` and `value` (0–127).
- Each arrangement entry references a defined `pattern`. Optional `repeat` is a positive integer and defaults to 1.
- A beat is one quarter note, including in compound meters. Positions are zero-based and pattern-relative. A 6/8 measure is three quarter-note beats long. Starts must precede the pattern end, and a note may end exactly there. Fractions use JSON numbers, decoded with standard Python numeric precision.
- Unknown properties and duplicate JSON keys are rejected.

See [the 6/8 example](examples/six-eight.json) for a note and control change in the same measure. See [ARCHITECTURE.md](ARCHITECTURE.md) for the design, [AGENTS.md](AGENTS.md) for development instructions, and the [portable skill](skills/ghost-musician/SKILL.md) for the agent workflow.

## MIDI event timeline

Pass the dictionary returned by `parse_score` to `compile_score` to prepare the timeline in Python:

```python
from ghost_musician import compile_score

timeline = compile_score(score)
for event in timeline.events:
    print(event)
```

For the 6/8 example, the first repetition produces note-on at beat 0.5, control change at 1.5, and note-off at 3. The second produces those events at 3.5, 4.5, and 6. Event positions are absolute quarter-note beats, represented as Python fractions. The timeline also carries BPM and the full duration, including trailing rests.

At a shared position, note-offs come first, then control changes, then note-ons. Ties within each event type preserve score order. Compilation emits a note-on and note-off for every note, including overlapping notes of the same pitch. Playback sends overlapping same-pitch events in timeline order. The receiving instrument determines their audible behavior.

The compiler raises `ScoreError` with code `TOO_MANY_EVENTS` if repetitions would expand the score past 100,000 events.

## MIDI files

Validate a Standard MIDI File from the CLI:

```bash
.venv/bin/ghost-musician validate --score performance.mid --json
```

Both `validate --score` and `play --score` recognize `.mid` and `.midi` filenames. Validation in JSON mode reports `format: midi` and `event_count`. Playback returns the performance result. Standard input continues to take JSON scores.

In Python, use `from ghost_musician import load_midi_file` and call `load_midi_file("performance.mid")` to get a `Timeline` directly. It preserves event order, zero-based MIDI channels, tempo changes, and trailing silence. The initial tempo defaults to 120 BPM. Note-on messages with zero velocity become note-offs.

Import supports type 0 and type 1 files with ticks per quarter note. It imports notes and control changes, reads tempo metadata, and skips other metadata, including MIDI port assignments. Files with unsupported messages such as program changes, pitch bends, or SysEx return a structured error. Type 2 and SMPTE-timed files also return an error. Import and validation require no MIDI hardware.

## Discovering and routing MIDI outputs

List the exact output names reported by the MIDI backend:

```bash
.venv/bin/ghost-musician instruments list --json
```

Save your aliases in a local JSON file, for example `instruments.local.json`. Replace the example port names with names from discovery.

```json
{
  "instruments": {
    "synth": {"port": "Example Synth", "channel": 1},
    "drums": {"port": "Example Drum Machine", "channel": 10}
  }
}
```

```bash
.venv/bin/ghost-musician instruments describe synth --config instruments.local.json --json
```

The config is opt-in. Pass its file path explicitly. Channels in the config run from 1 to 16 and default to 1. An alias takes precedence over an exact port name when both match. Without a selection, Ghost Musician uses the sole available output or asks for an explicit selection by returning an error.

A JSON score pattern can set `"instrument": "synth"` to name a configured alias. A note or control change may override that alias with its own `instrument`. Events without either alias use the caller's selection or single-output discovery. An imported MIDI file uses the selected port and retains its original event channels.

```python
from pathlib import Path

from ghost_musician import compile_score, load_instruments, parse_score, route_timeline

score = parse_score(Path("examples/six-eight.json").read_text(encoding="utf-8"))
aliases = load_instruments(Path("instruments.local.json"))
routed = route_timeline(compile_score(score), instruments=aliases, instrument="synth")
```

`route_timeline` prepares timed Mido messages without opening ports. `open_outputs(routed)` is a context manager that opens each required port once and closes opened ports on exit or partial failure.

## Playing a performance

```bash
.venv/bin/ghost-musician play --score examples/six-eight.json --instrument "Exact Output Name"
.venv/bin/ghost-musician play --score performance.mid --instrument synth --config instruments.local.json --json
.venv/bin/ghost-musician play --stdin --instrument synth --config instruments.local.json --json < examples/six-eight.json
```

The player validates and routes the complete input and opens all required outputs before sending MIDI. A single monotonic clock schedules events across the outputs, including tempo changes from MIDI files. A note or control change may specify an `instrument` alias to override its pattern's default, so one pattern can drive multiple outputs at the same beat.

Use Ctrl+C to stop. The player attempts to release active notes, reset hold pedals it enabled, and close the ports. Each scheduled note message is sent as written, including overlaps of the same pitch. The receiving instrument determines how that overlap sounds.

Exit codes are 0 for completion, 1 for input, output, or cleanup failure, 2 for incorrect arguments, and 130 for interruption with successful cleanup. A playback result includes `status`, `interrupted`, `ports`, `duration_beats`, `scheduled_seconds`, `elapsed_seconds`, `messages_sent`, `cleanup_messages_sent`, `active_notes_remaining`, `cleanup_errors`, and an optional error detail. Input and routing failures can return a shorter report before playback begins. Message counts describe successful sends to the MIDI backend. Audible output depends on the receiving device.

In Python, pass the result of `route_timeline` to `play_timeline(routed)` and inspect the returned `PerformanceResult`. To request a stop while it blocks, pass `stop=stop_event` and set that `threading.Event` from the caller.

The [two-instrument example](examples/two-instruments.json) uses the `synth` and `drums` aliases shown above. Run it with `--config` pointing to your instrument file.

## Verification

The automated suite runs without MIDI hardware. Live OP-1 checks covered discovery, connection, note and control-change transmission from a JSON score, audible two-note MIDI file playback, and audible interruption cleanup. Device response to control changes and synchronization across physical outputs still need verification.
