# Ghost Musician — Architecture

## 1. Purpose

Ghost Musician is an open-source Python library and command-line application for composing and executing MIDI performances on physical musical instruments.

The application provides a deterministic execution engine that accepts structured musical instructions and translates them into timed MIDI messages. Its public interface is designed to be easily understood and used by humans, language models, and other software applications.

A primary design consideration is the ability of smaller, locally hosted language models to generate valid musical instructions without having to understand or implement low-level MIDI communication, scheduling, or hardware management.

Ghost Musician will also serve as the foundation for Ghost Conductor, a separate future application responsible for higher-level coordination of musical performances.

## 2. Design Principles

- Reliability and correctness take precedence over convenience.
- Musical instructions should be easy for local language models to generate.
- The application must execute musical instructions deterministically.
- Musical composition and MIDI execution are separate responsibilities.
- The application must not make creative decisions on behalf of its caller.
- The core library must be usable independently of the CLI.
- The application must support multiple MIDI instruments within a single performance.
- Musical notes and instrument-control messages must share a common timeline.
- Machine-specific configuration must remain separate from musical compositions and application source code.
- The application must remain independent of any particular AI model, provider, or agent framework.
- Development should favor simplicity over speculative extensibility.

## 3. Scope

### 3.1 Initial Release

The initial-release implementation includes:

- An installable Python package.
- A reusable Python library.
- A command-line interface.
- A versioned JSON composition format.
- Import of supported Standard MIDI Files.
- MIDI communication through Mido and python-rtmidi.
- Configurable BPM and time signatures.
- Single-measure and multi-measure musical patterns.
- Reusable patterns and pattern repetitions.
- Arrangements consisting of multiple patterns.
- Polyphonic note playback.
- Multiple simultaneous MIDI output connections.
- Scheduled MIDI control changes.
- A unified MIDI event scheduler.
- MIDI instrument discovery and configuration.
- Composition validation independent of playback.
- Graceful performance interruption and active-note cleanup.
- Structured execution results and meaningful process exit codes.
- Automated tests that do not require physical MIDI hardware.
- Example compositions and a portable agent skill.

### 3.2 Deferred Functionality

The following capabilities are anticipated but are not required for the initial release:

- Dynamic modification of active performances.
- Nonblocking performance execution through the Python API.
- Performance pause, resume, and seeking.
- Additional MIDI message types beyond initial note and control-change support.
- MIDI clock and transport synchronization.
- Device-specific instrument action profiles.
- Live parameter automation beyond explicitly scheduled control changes.
- Persistent performance services or network APIs.
- Integration with Ghost Conductor.

Deferred functionality should inform architectural decisions without requiring premature implementation.

### 3.3 Non-Goals

Ghost Musician is not intended to be:

- A digital audio workstation.
- A software synthesizer.
- An audio recording or processing application.
- A general-purpose music generation model.
- An AI agent or agent orchestration framework.
- A remote execution or SSH management application.
- A universal abstraction layer for non-MIDI hardware protocols.
- A replacement for the native functionality of physical musical instruments.

MIDI is the exclusive hardware communication protocol within the intended project scope.

## 4. System Architecture

Ghost Musician consists of a reusable execution library with a command-line interface built on top of it.

The CLI is a consumer of the library, not the primary location of application logic.

The execution pipeline is:

```text
JSON score -> validate -> compile --+
                                    +-> Timeline -> route -> schedule -> physical MIDI outputs
Standard MIDI File -> import -------+
```

The CLI validates either input independently of playback. JSON validation stops at the parser; MIDI validation parses and imports the file into a timeline. Playback uses the same routing and scheduler for both inputs.

### 4.1 Parser and Validator

Responsible for:

- Reading structured composition data.
- Validating the composition schema.
- Validating musical and MIDI values.
- Resolving applicable defaults.
- Identifying invalid or unsupported instructions.
- Producing actionable validation errors.

### 4.2 Score Compiler

Responsible for:

- Resolving musical patterns.
- Expanding pattern repetitions.
- Resolving arrangement order.
- Calculating measure lengths and beat positions.
- Translating musical note definitions into note-on and note-off events.
- Resolving instrument assignments.
- Translating supported instrument actions into MIDI messages when instrument profiles are introduced.
- Producing a unified, ordered MIDI event timeline.

### 4.3 Performance Scheduler

Responsible for:

- Scheduling MIDI events against a shared monotonic clock.
- Translating musical timing into execution timing.
- Dispatching events to the appropriate MIDI output ports.
- Maintaining timing relationships across multiple instruments.
- Tracking performance state.
- Supporting interruption and cleanup.
- Collecting execution results.

### 4.4 MIDI Output Management

Responsible for:

- Discovering available MIDI output ports.
- Resolving configured instruments to physical MIDI ports.
- Opening and closing MIDI connections.
- Sending MIDI messages.
- Tracking active notes as necessary for cleanup.
- Reporting communication failures.

Mido and python-rtmidi provide the underlying MIDI communication functionality. Ghost Musician should not reimplement functionality already adequately provided by these dependencies.

## 5. Musical Data Model

The application distinguishes between three primary concepts:

**Score:** Structured musical instructions describing what is to be performed.

**Instrument:** A configured or discovered MIDI destination.

**Performance:** An execution instance that applies a score to one or more instruments.

The score format represents musical concepts while remaining intentionally MIDI-oriented.

The format should allow a language model to express musical ideas without calculating MIDI ticks, absolute timestamps, delta times, or individual note-off messages.

### 5.1 Composition Format

JSON is the primary interchange format for musical compositions.

The current JSON schema requires integer `schema_version: 1`.

A composition supports:

- BPM.
- Time signature.
- Default musical values.
- Named patterns.
- Pattern lengths expressed in measures.
- Notes.
- Scheduled MIDI events.
- An arrangement defining pattern order and repetitions.
- Instrument assignments.

Property names should be explicit and understandable. Excessively abbreviated properties and positional arrays should be avoided when they introduce ambiguity for language models.

The [README](README.md#score-format-version-1) documents required fields and ranges. Score defaults supply omitted note durations and velocities. Patterns may omit their note and event arrays, and arrangement entries default to one repetition.

### 5.2 Musical Timing

Musical timing is expressed in beats and measures.

BPM refers to quarter-note beats per minute.

Patterns have explicit lengths expressed in measures. Their event positions are relative to the beginning of the pattern.

Beat positions are zero-indexed.

Fractional beat positions and durations must be supported.

The scheduler is responsible for translating musical timing into real-time execution timing.

Positions and durations use quarter-note beats in every meter. A measure lasts `4 × numerator / denominator` beats. For example, a 6/8 measure lasts three quarter-note beats. Starts must fall before the pattern end, and a note may end exactly there. JSON numbers use Python's standard numeric decoding, and the compiler converts them to fractions for timeline arithmetic.

### 5.3 Notes

A musical note contains:

- Starting beat.
- MIDI note number.
- Duration in beats.
- MIDI velocity.

MIDI note numbers range from 0 through 127.

Note-on velocities range from 1 through 127.

The application generates the corresponding note-on and note-off messages automatically.

Optional composition-level defaults may reduce the amount of repeated information required to describe notes.

Illustrative note definition:

```json
{
  "beat": 0,
  "note": 60,
  "duration": 1,
  "velocity": 80
}
```

### 5.4 Polyphony and Rests

Polyphony is represented by notes with overlapping durations or identical starting positions.

Chords do not require a separate data structure.

Rests are represented by gaps between scheduled notes.

Explicit pattern lengths preserve silence at the end of a measure or pattern, including when the pattern is repeated.

### 5.5 Patterns and Measures

A pattern represents a reusable musical phrase containing one or more measures.

Patterns may contain notes and scheduled MIDI events.

A composition may define multiple patterns with different musical content.

Pattern definitions allow repeated musical phrases to be expressed once rather than requiring the caller to generate every individual note for every repetition.

### 5.6 Arrangements

An arrangement defines the order in which patterns are performed and the number of times each pattern is repeated.

The following is a version 1 composition:

```json
{
  "schema_version": 1,
  "bpm": 110,
  "time_signature": [4, 4],
  "defaults": {
    "velocity": 80,
    "duration": 0.5
  },
  "patterns": {
    "A": {
      "measures": 1,
      "notes": [
        {"beat": 0, "note": 48},
        {"beat": 1, "note": 51},
        {"beat": 2, "note": 54},
        {"beat": 3, "note": 49}
      ]
    },
    "B": {
      "measures": 1,
      "notes": [
        {"beat": 0, "note": 60},
        {"beat": 1.5, "note": 61},
        {"beat": 3, "note": 55}
      ]
    }
  },
  "arrangement": [
    {"pattern": "A", "repeat": 4},
    {"pattern": "B", "repeat": 2},
    {"pattern": "A", "repeat": 2}
  ]
}
```

This represents an eight-measure composition consisting of four repetitions of pattern A, two repetitions of pattern B, and two additional repetitions of pattern A.

## 6. Unified MIDI Event Timeline

The internal execution model must not be limited to musical notes.

All MIDI messages are scheduled against a common timeline, regardless of whether they represent musical notes, parameter changes, transport commands, or other supported operations.

The initial implementation supports note-on, note-off, and control-change messages.

The architecture should accommodate additional MIDI message types, including:

- Program change.
- Pitch bend.
- Channel aftertouch.
- Polyphonic aftertouch.
- MIDI clock.
- Start, stop, and continue.
- System Exclusive messages.

The following illustrative pattern demonstrates control changes occurring while a note is sounding:

```json
{
  "measures": 2,
  "notes": [
    {"beat": 0, "note": 48, "duration": 4},
    {"beat": 4, "note": 51, "duration": 4}
  ],
  "events": [
    {
      "beat": 1,
      "type": "control_change",
      "control": 74,
      "value": 32
    },
    {
      "beat": 2,
      "type": "control_change",
      "control": 74,
      "value": 64
    },
    {
      "beat": 3,
      "type": "control_change",
      "control": 74,
      "value": 96
    }
  ]
}
```

The control changes are scheduled independently of the duration of the sounding note.

The meaning of a particular control-change number depends on the receiving instrument.

The scheduler must not block the execution of other events while a note is sounding.

### 6.1 Standard MIDI File import

`load_midi_file(path)` uses Mido to read type 0 and type 1 Standard MIDI Files with positive ticks per quarter note. It merges tracks in Mido playback order, retaining channel numbers, note release velocities, tempo changes, and trailing silence. The default is 120 BPM, and tempo events at tick zero set the initial tempo. A zero-velocity note-on becomes a note-off. The scheduler applies later tempo changes when calculating deadlines.

The importer accepts note-on, note-off, and control change. It uses tempo metadata and skips other metadata, including MIDI port metadata. Type 2, SMPTE timing, and messages such as program changes, pitch bends, or SysEx produce structured errors.

For compiled JSON scores, simultaneous events are ordered note-off, control change, then note-on, with stable order within each type. Imported MIDI events retain merged file order at a shared position.

## 7. Multiple Instruments

Ghost Musician must support multiple MIDI output connections within a single performance.

All instruments participating in a performance share a common musical timeline and scheduling clock.

The application must be capable of transmitting events to different MIDI destinations without waiting for one instrument's musical part to finish before executing another.

Separate application processes, servers, or threads for every instrument are not architectural requirements.

The implementation must account for:

- Instrument-specific MIDI output ports.
- Instrument-specific MIDI channels.
- Multiple instruments participating in a single composition.
- Independent musical parts and control events.
- Shared musical timing.
- Coordinated performance interruption and cleanup.

A JSON arrangement sequences pattern entries. A pattern can name a configured instrument alias, and an individual note or control change can override it. Events with different aliases can share a beat within one pattern. For an unassigned event, routing uses the caller's selected alias or exact port name, or the sole available output. An imported MIDI file uses one selected output and retains each event's original channel.

Timing accuracy across physical USB MIDI devices must be measured during hardware testing. The application must not assume sample-accurate synchronization or hard real-time guarantees.

## 8. Instrument Discovery and Configuration

The application distinguishes between MIDI ports, configured instruments, and instrument profiles.

### 8.1 MIDI Ports

A MIDI port is an actual connection discovered through Mido.

Port discovery must be available independently of performance execution.

### 8.2 Instrument Configuration

Instrument configuration is an explicit local JSON file. The library reads it with `load_instruments(path)`. The CLI takes `--config PATH` on `instruments describe` and `play`. Configuration is optional and the application does not search any default path.

```json
{
  "instruments": {
    "synth": {"port": "Example Synth", "channel": 1},
    "drums": {"port": "Example Drum Machine", "channel": 10}
  }
}
```

Port names must match discovery exactly. Config channels are 1–16 and default to 1. Mido messages use 0–15 internally. An alias takes precedence when a selection matches both an alias and a port name. Unavailable or ambiguous outputs produce errors. Keep machine-specific config outside source control. The repository ignores the root-level name `instruments.local.json`.

### 8.3 Instrument Profiles

Instrument profiles are optional definitions describing device-specific MIDI capabilities.

Generic MIDI playback must not require an instrument profile.

Future profiles may describe:

- Named control-change parameters.
- Supported parameter ranges.
- Device-specific MIDI actions.
- Transport capabilities.
- Supported recording operations.
- Program or pattern selection.
- Required MIDI message sequences.

A profile may allow a caller to express an action such as:

```json
{
  "beat": 0,
  "action": "arm_recording"
}
```

The application would translate the named action into the MIDI messages defined by the selected instrument profile.

Profiles should be declarative and extensible without requiring changes to the core Python source code.

A profile cannot provide functionality that the receiving instrument does not expose through MIDI. Device-specific capabilities must be verified against documentation and physical hardware.

Advanced instrument profiles are deferred beyond the initial release.

## 9. Performance Lifecycle

A performance is an execution instance with an explicit lifecycle.

The conceptual lifecycle is:

```
Created
  |
Validated
  |
Ready
  |
Playing
  |
  +-- Completed
  +-- Stopped
  +-- Failed
```

Validation and preparation may also fail before playback begins.

### 9.1 Preparation

Before transmitting MIDI messages, the application must:

- Parse and validate the complete composition.
- Resolve all required instruments.
- Compile the musical event timeline.
- Open all required MIDI output connections.
- Establish the initial performance state.

If preparation fails, playback must not begin.

### 9.2 Execution

During execution, the application must:

- Schedule events against a monotonic clock.
- Dispatch events to their intended MIDI destinations.
- Preserve musical timing relationships.
- Track active notes.
- Track execution status and errors.

### 9.3 Completion and Interruption

When a performance completes, is interrupted, or fails, the application must:

- Attempt to release any remaining active notes.
- Perform appropriate MIDI cleanup.
- Close MIDI output connections.
- Return an accurate execution result.

Graceful interruption, including interruption through Ctrl+C, must be supported.

Cleanup failures must be reported. The application must not guarantee that notes were released if the receiving device becomes disconnected or otherwise unavailable.

### 9.4 Reusability

A score must be reusable across multiple performance instances without requiring regeneration.

The CLI and Python player block until a performance completes, stops, or fails.

The Python library should be designed so that nonblocking execution and modification of active performances can be introduced later.

## 10. Validation and Error Handling

The application must validate musical instructions strictly and must not rely on the caller to recognize invalid input.

Validation includes:

- JSON syntax.
- Schema compatibility.
- Required and unknown properties.
- BPM and time signature values.
- MIDI note numbers and velocities.
- Note durations and event positions.
- Pattern definitions and references.
- Pattern lengths and repetitions.
- MIDI message types and values.
- Instrument assignments.
- Instrument availability when preparing playback.
- Supported instrument actions.

The application must not silently correct invalid musical values, substitute instruments, or make creative decisions.

Errors should identify the location and nature of the problem in a machine-readable format.

Illustrative error response:

```json
{
  "status": "failed",
  "error": {
    "code": "INVALID_NOTE",
    "path": "patterns.A.notes[3].note",
    "message": "MIDI note must be between 0 and 127.",
    "value": 132
  }
}
```

Composition validation must be available without initiating playback.

Pure composition validation should not require physical MIDI hardware. Hardware availability and instrument readiness must be checked before actual execution.

If an error occurs during playback, the application must stop the affected performance, attempt cleanup, and accurately report partial execution.

## 11. Command-Line Interface

The CLI is a thin interface to the reusable Python library.

The initial command surface is expected to include:

| Command | Responsibility |
|---|---|
| `play` | Execute a composition |
| `validate` | Validate a composition |
| `instruments list` | Discover available MIDI instruments |
| `instruments describe` | Describe an instrument and its known capabilities |
| `--help` | Display usage information |
| `--version` | Display package version |

The CLI must accept compositions through JSON files and standard input.

Illustrative invocations:

```bash
ghost-musician play --score composition.json
```

```bash
ghost-musician play --stdin
```

```bash
ghost-musician play \
  --instrument synth \
  --score composition.json \
  --json
```

```bash
ghost-musician validate --score composition.json
```

```bash
ghost-musician instruments list --json
```

```bash
ghost-musician instruments describe synth --json
```

CLI arguments should control application behavior rather than contain large musical compositions directly.

Human-readable output should be available by default.

Structured JSON output must be available for automated callers and language models.

In structured output mode, diagnostic logging must be directed to standard error so that standard output remains machine-readable.

The implemented CLI accepts `play` and `validate` with exactly one of `--score PATH` or `--stdin`. File extensions `.mid` and `.midi` select MIDI import. Standard input accepts UTF-8 JSON. `play` also accepts `--instrument NAME` and `--config PATH`. `instruments describe [NAME]` accepts `--config PATH`. Each subcommand accepts `--json` for machine-readable results.

## 12. Execution Reporting

The blocking player returns a `PerformanceResult` with `status` (`completed`, `stopped`, or `failed`), `interrupted`, opened `ports`, `duration_beats` as a string, `scheduled_seconds`, `elapsed_seconds`, `messages_sent`, `cleanup_messages_sent`, `active_notes_remaining`, and `cleanup_errors`. The Python result includes optional `error` and `error_code` fields. CLI JSON represents an error with a code and message. Input and routing errors can return before a full playback result exists.

CLI exit codes are 0 for completion, 1 for failure, 2 for command usage errors, and 130 for interruption with successful cleanup. Successful sends count MIDI messages accepted by the backend. Audibility and device-specific effects require independent verification.

## 13. Python Library Interface

The package exposes these library entry points:

| Operation | Public interface |
| --- | --- |
| Parse JSON and compile it | `parse_score(text)`, `compile_score(score)` |
| Import a Standard MIDI File | `load_midi_file(path)` |
| Discover, configure, and resolve outputs | `discover_outputs()`, `load_instruments(path)`, `resolve_instrument(...)` |
| Prepare routed Mido messages and open ports | `route_timeline(timeline, ...)`, `open_outputs(routed)` |
| Execute and retrieve the result | `play_timeline(routed, stop=stop_event)` |

The caller can set the supplied `threading.Event` to stop blocking playback. Each invocation owns its output connections and returns its own result, so callers can reuse a compiled or routed timeline. Automated tests can supply a substitute backend, clock, and wait function.

## 14. Ghost Conductor Integration

Ghost Conductor is a separate future application responsible for higher-level musical coordination.

Ghost Musician provides execution mechanisms. Ghost Conductor makes coordination and arrangement decisions.

Ghost Conductor may eventually be responsible for:

- Coordinating multiple physical instruments.
- Determining when instruments enter or exit a performance.
- Changing patterns and arrangements.
- Coordinating musical agents.
- Scheduling recording operations.
- Modifying instrument parameters.
- Managing evolving or improvised performances.

Ghost Conductor should be able to import Ghost Musician as a Python library and manage its own performance engine.

A persistent server is not required for this architecture.

Ghost Conductor may itself be a long-running application that maintains MIDI connections and performance state through the Ghost Musician library.

A persistent service or IPC interface may be introduced later if independently running applications need to interact with the same active performance.

The core library must remain independent of its invocation mechanism so that a future server interface can be added without replacing the execution engine.

## 15. Remote Execution

Ghost Musician operates exclusively on the machine where it is running.

The application must not:

- Establish SSH connections.
- Manage SSH credentials.
- Resolve remote machine identities.
- Transfer compositions between machines.
- Maintain network topology information.
- Manage remote Python environments.

Remote execution is the responsibility of the calling application or agent.

A caller may invoke Ghost Musician through an existing remote execution mechanism and provide the composition through a file or standard input.

The application must behave identically whether invoked through a local terminal, SSH session, Python application, or AI agent.

## 16. AI Agent Integration

Ghost Musician is designed to be operated by AI agents without depending on them.

A typical agent workflow consists of:

1. Resolve the requested execution environment.
2. Discover available instruments.
3. Determine the intended instrument and supported capabilities.
4. Generate a structured JSON composition.
5. Validate the composition.
6. Execute the composition through Ghost Musician.
7. Interpret the actual execution result.
8. Report the outcome accurately.

The agent must not be required to generate Python code, implement MIDI communication, calculate low-level scheduling information, or install dependencies during a performance.

The application must remain independent of:

- The model generating the composition.
- The agent executing the composition.
- The framework orchestrating the agents.
- The machine on which the model itself is running.

The division of responsibility between composition agents and orchestration agents remains an external integration decision.

A local model may generate and execute its own compositions, or a separate orchestration agent may handle execution on its behalf.

Neither approach should require changes to Ghost Musician.

## 17. Agent Skill and Documentation

The repository will include a portable skill describing how an AI agent operates Ghost Musician.

The skill should document:

- Instrument discovery.
- Composition schema and examples.
- Musical timing conventions.
- Pattern and arrangement generation.
- Validation commands.
- Performance commands.
- Structured execution results.
- Error correction procedures.
- Application limitations.

The skill must explicitly instruct agents to use the application rather than generate alternative MIDI implementations.

The skill must not contain personal machine names, SSH aliases, credentials, private installation paths, or environment-specific orchestration instructions.

Machine-specific knowledge belongs in the calling agent's environment configuration.

Artistic personality, creative preferences, and musical identity belong in the agent's own instructions rather than in the Ghost Musician execution library.

Repository documentation has the following responsibilities:

| Document | Responsibility |
|---|---|
| `README.md` | Installation, usage, and examples |
| `ARCHITECTURE.md` | Architectural decisions, scope, and rationale |
| `AGENTS.md` | Development instructions and repository conventions |
| `SKILL.md` | Instructions for agents operating the application |
| `LICENSE` | Open-source licensing terms |

Existing documentation should be revised as necessary to reflect the implemented architecture.

The operational skill should be finalized against the actual application interface rather than an assumed implementation.

## 18. Repository Organization

The source layout uses `pyproject.toml`, `src/ghost_musician/`, `tests/`, `examples/`, and `skills/ghost-musician/SKILL.md`. Implementation modules cover score validation, compilation, MIDI file import, instruments, performance, and CLI handling. The package targets Python 3.9 and newer, uses Setuptools, and carries the repository's Unlicense. `setup.sh` installs into the project virtual environment.

Keep machine-specific configuration, generated performances, virtual environments, and credentials out of source control.

## 19. Testing Strategy

The core application must be testable without physical MIDI hardware.

Automated tests should cover:

- Composition parsing.
- Schema validation.
- Default value resolution.
- Musical timing calculations.
- Measure and pattern lengths.
- Pattern repetition.
- Arrangement compilation.
- Note-on and note-off generation.
- Polyphonic event scheduling.
- Control-change scheduling.
- Multiple instrument assignments.
- MIDI event ordering.
- Invalid input handling.
- Performance interruption.
- Active-note cleanup.
- Structured execution results.
- CLI input and output behavior.

Automated tests substitute MIDI outputs and timing dependencies. The suite covers JSON score validation, MIDI file import, routing, tempo changes, polyphony, interruption, partial failures, cleanup, and CLI behavior.

The OP-1 hardware checks verified discovery, connection, transmission for a JSON score with control changes, audible two-note MIDI file playback, and audible release during an interrupted chord. The tests measured application elapsed time. Audible response to the control changes, cross-device synchronization, and physical disconnect handling still need hardware verification.

Physical hardware testing must separately verify:

- MIDI device discovery.
- MIDI connection establishment.
- Audible note playback.
- Polyphonic playback.
- Parameter changes during sustained notes.
- Multiple simultaneous MIDI destinations.
- Timing accuracy.
- Performance interruption and cleanup.
- Device disconnection behavior.
- Device-specific MIDI capabilities when introduced.

The Python application must be independently verified before its reliability is evaluated through AI agent integration.

Agent failures and application failures must be distinguishable.

## 20. Outstanding Implementation Decisions

Outstanding work includes cross-platform and multi-device hardware verification, distribution beyond local installation, and end-to-end verification of the portable skill in an agent workflow. The 100,000-event cap applies to JSON compilation. Broader input-size and performance-duration limits remain open.

Separate parallel arrangement syntax, instrument profile design, and future coordination APIs remain design work. Current scores express simultaneous parts with per-event instrument aliases. The player sends overlapping same-pitch events in timeline order, and the receiving device determines their audible behavior.

## 21. Development Approach

Development will proceed incrementally under the direction of the project owner.

AI coding assistants may assist with design review, implementation, testing, and documentation.

They must not independently determine the entire application design or implement the project without supervision.

The recommended development sequence is:

1. Review the existing repository and development instructions.
2. Establish package structure and supported Python environment.
3. Finalize the initial composition schema.
4. Implement composition parsing and validation.
5. Implement score compilation and MIDI event generation.
6. Implement instrument discovery and output management.
7. Implement the performance scheduler and lifecycle.
8. Implement the command-line interface.
9. Verify execution against physical MIDI hardware.
10. Complete operational documentation and example compositions.
11. Finalize the portable agent skill.
12. Test AI agent integration.

Automated tests should be introduced alongside the relevant implementation rather than deferred until the end of development.

The implementation sequence may be revised by the project owner.

## 22. Architectural Status

The initial-release code supports score validation, compilation, MIDI file import, instrument discovery and routing, and blocking playback from the Python library and CLI. The standalone execution model remains independent of AI providers and orchestration frameworks. Section 3.2 records deferred features, and section 19 records hardware verification.
