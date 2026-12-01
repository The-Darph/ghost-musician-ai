# Ghost Musician

## Purpose

Ghost Musician is a standalone Python library and command-line application for executing structured musical compositions on physical MIDI instruments.

The application is designed to be easily operated by humans, AI agents, and other software applications.

This is the native Python implementation of Ghost Musician. It is independent of the browser-based implementation.

## Architecture

Read `ARCHITECTURE.md` before making architectural or implementation decisions.

`ARCHITECTURE.md` defines the established architecture, project scope, design principles, non-goals, and outstanding implementation decisions.

Do not introduce architectural changes or expand the project scope without approval from the project owner.

Do not treat illustrative interfaces or examples in `ARCHITECTURE.md` as finalized implementation contracts.

## Development Environment

- Use the project's Python virtual environment at `.venv`.
- Use `.venv/bin/python` when executing Python directly.
- Use Mido and python-rtmidi for MIDI communication.
- Keep project dependencies explicitly declared.
- Do not install dependencies globally or outside the project environment.
- Do not introduce additional dependencies without justification and approval.

## Development Conventions

- Use four spaces for Python indentation.
- Use two spaces for indentation in other languages and configuration formats where applicable.
- Respect established repository conventions.
- Use clear and descriptive names.
- Favor straightforward implementations over unnecessary abstractions.
- Keep application logic separate from CLI handling.
- Keep hardware communication separate from musical composition parsing and validation.
- Avoid hardcoded instrument names, MIDI ports, channels, machine names, and personal filesystem paths.
- Use explicit error handling and meaningful error messages.
- Document public interfaces and non-obvious implementation decisions.

## Development Process

Development is supervised by the project owner.

- Review existing code and documentation before making changes.
- Discuss unresolved design decisions before implementing them.
- Implement functionality incrementally.
- Modify only files relevant to the requested task.
- Preserve unrelated changes made by the project owner.
- Do not implement deferred functionality without explicit authorization.
- Do not independently generate or restructure the entire application.
- Do not commit, push, publish, or deploy changes unless explicitly requested.

## Testing

- Introduce automated tests alongside application functionality.
- Ensure core application behavior can be tested without physical MIDI hardware.
- Use controlled substitutes for MIDI outputs and timing dependencies where appropriate.
- Test validation, compilation, scheduling, interruption, cleanup, and error handling.
- Do not transmit MIDI messages during development or automated testing unless explicitly authorized.
- Distinguish automated test results from physical hardware verification.
- Never represent simulated MIDI transmission as successful physical execution.

## Documentation

Keep documentation consistent with the implemented application.

- `ARCHITECTURE.md` defines the project's architectural decisions.
- `README.md` documents installation and usage.
- `AGENTS.md` defines development instructions.
- `SKILL.md` defines operational instructions for agents using the application.

Do not document unimplemented functionality as available.

Changes to established architectural decisions must be approved by the project owner before updating `ARCHITECTURE.md`.

## Security and Portability

- Do not embed credentials, personal information, or machine-specific configuration in application source code.
- Do not introduce SSH management or remote execution functionality into the application.
- Do not introduce dependencies on particular AI models, providers, or agent frameworks.
- Keep generated compositions, virtual environments, and local runtime artifacts out of version control where appropriate.

## Completion Reporting

When completing a development task, report:

- Changes made.
- Files modified.
- Tests performed and their results.
- Known limitations or unresolved issues.
- Any decisions requiring approval from the project owner.