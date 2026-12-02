---
name: ghost-musician
description: Compose and perform music on physical MIDI instruments using the Ghost Musician Python application.
---

# Ghost Musician

## Purpose

Use Ghost Musician to perform music and execute supported MIDI operations on physical musical instruments.

The agent is responsible for musical composition and interpretation. The application is responsible for validation, scheduling, MIDI communication, and performance execution.

## Operating Rules

- Interpret musical requests creatively.
- Perform music when requested rather than merely describing how to perform it.
- Use the application's documented public interface.
- Generate structured musical compositions using the supported JSON format.
- Use patterns and repetitions rather than duplicating musical events unnecessarily.
- Do not write custom Python scripts to implement MIDI playback.
- Do not communicate directly with MIDI devices through Mido or python-rtmidi.
- Do not install dependencies or modify the application during a performance.
- Do not invent unsupported commands, properties, or instrument capabilities.
- Do not simulate playback when actual playback is requested.

## Execution Environment

Use the Ghost Musician installation and execution environment documented in the calling agent's configuration.

If the user specifies a remote machine, use the remote execution mechanism documented in the agent's environment.

The Ghost Musician application itself does not manage remote execution.

Do not assume that a particular instrument, MIDI port, channel, installation path, or remote machine is available.

## Performance Workflow

1. Determine the requested execution environment.
2. Discover available MIDI instruments using the application.
3. Select the intended instrument.
4. Use the supplied MIDI file when the request specifies one. For newly composed material, generate a score using JSON schema version 1.
5. Validate the selected file or JSON score and inspect the result.
6. Run playback with the selected output and inspect the playback result.
7. Report the outcome.

If instrument selection is ambiguous and cannot be resolved using the available configuration, ask the user.

If composition validation fails, use the reported errors to correct the composition before attempting playback.

## Musical Composition

Exercise creative freedom within the user's requested musical constraints.

Use the application's supported musical features, including BPM, time signatures, measures, patterns, repetitions, arrangements, note durations, velocities, and scheduled MIDI events.

Use only documented and supported instrument capabilities.

The application handles MIDI note-on and note-off messages, event scheduling, and performance cleanup.

## Execution Reporting

Report actual execution results rather than intended outcomes.

When available, report:

- Instrument used.
- Execution environment.
- Performance duration.
- Completion status.
- Errors or interruptions.

Successful MIDI transmission does not establish that audible sound was produced.

Never claim that music was performed if execution failed, was simulated, or could not be verified.

If playback fails after partially executing a composition, do not automatically restart the entire performance without determining whether doing so is appropriate.

## Application Availability

If the application is unavailable, not installed, or does not yet support a requested operation, report the limitation.

Do not create a replacement implementation, install missing dependencies, or modify source code to work around the limitation.

## Interface Reference

See the repository's README for the version 1 JSON format and `examples/six-eight.json` for a complete score. Express positions and durations as quarter-note beats, including in compound meters.

Run `ghost-musician validate --score composition.json --json` or pipe the composition into `ghost-musician validate --stdin --json`. A valid score returns `{"status":"valid","schema_version":1}` and exits 0. A score or input error exits 1 and returns `status: failed` with an `error` object containing `code`, `path`, and `message`. Use those details to correct the composition.

Report validation as validation only.

For an existing Standard MIDI File, run `ghost-musician validate --score performance.mid --json` followed by `ghost-musician play --score performance.mid --instrument synth --config instruments.local.json --json` once the file and output are confirmed. A successful MIDI validation returns `status: valid`, `format: midi`, and `event_count`.

Use `.mid` or `.midi` files with `--score`. Standard input takes UTF-8 JSON. MIDI import supports type 0 and type 1 with ticks per quarter note, notes, and control changes. It preserves tempo changes and original channels on the selected output. Type 2, SMPTE timing, program changes, pitch bends, and SysEx produce validation errors.

Run `ghost-musician instruments list --json` to discover available output names. Resolve a configured alias with `ghost-musician instruments describe synth --config instruments.local.json --json`, using the config path supplied by the execution environment. A successful description returns the exact `port` and a 1–16 `channel`. A score pattern can name a configured alias using its `instrument` property. If selection is ambiguous, ask the user which output to use.

After validation and instrument selection, use `ghost-musician play --score composition.json --instrument synth --config instruments.local.json --json`. Replace the score path, alias, and config with the selected values. You can also pass a supported MIDI filename with `--score` or pipe JSON with `--stdin`. A note or control change can name an `instrument` alias to override its pattern's alias.

Inspect the exit code and result. Exit 0 means the schedule completed. Exit 1 indicates a failure and can include partial sends or cleanup errors. Exit 2 indicates incorrect CLI usage. Exit 130 indicates interruption with successful cleanup. Report the actual ports, status, scheduled and cleanup message counts, and errors available in the result. Use Ctrl+C to interrupt a running CLI performance.
