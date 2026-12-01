# Ghost Musician

> A bridge between local or remote AI models and physical musical hardware

Ghost Musician is a Python library and command-line application in development. The calling agent supplies the musical ideas as a structured score. Ghost Musician will validate the score and translate it into timed MIDI messages for physical instruments.

The project is meant to be part of a creative act. You might ask an agent for a spooky four-bar melody, record the result from a hardware synth, and decide what to loop or play over.

## Installation

From the repository root, run `./setup.sh` with Python 3.9 or newer available as `python3`. The script creates or reuses `.venv` and installs the project in editable mode.

```bash
.venv/bin/ghost-musician --help
.venv/bin/ghost-musician --version
.venv/bin/python -m ghost_musician --version
.venv/bin/python -m unittest discover -s tests -v
```

The package is importable as `ghost_musician`. The current CLI exposes help and version information. Score validation, instrument discovery, and playback are pending.

## Where to pick up

Start with a one-measure score fixture in 6/8 that contains a fractional note position and a control change. Decide how the JSON declares its schema version and what a beat means in that fixture. Write down the expected validation result before implementing the parser. See sections 5, 6, 10, and 20 of [ARCHITECTURE.md](ARCHITECTURE.md).

See [AGENTS.md](AGENTS.md) for development instructions and the [portable skill](skills/ghost-musician/SKILL.md) for the planned agent workflow.
