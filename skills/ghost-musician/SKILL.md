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
4. Generate a composition using the documented JSON schema.
5. Validate the composition.
6. Execute the composition using the application.
7. Inspect the actual execution result.
8. Report the outcome.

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

The application's CLI commands, JSON composition schema, supported MIDI operations, and execution result format will be documented here as they are implemented.

Until those interfaces are implemented and documented, do not assume they are available.