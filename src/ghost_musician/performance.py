"""Blocking performance execution against a monotonic clock."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import chain
from threading import Event
from time import monotonic
from typing import Callable, Optional

from mido import Message

from .instruments import InstrumentError, RoutedTimeline, _BACKEND, _MIDI_FAILURES, open_outputs


_HOLD_CONTROLS = {64, 66, 69}
_CLEANUP_FAILURES = _MIDI_FAILURES + (KeyboardInterrupt,)



@dataclass(frozen=True)
class PerformanceResult:
    """Final status and transmission counts for one performance."""

    status: str
    ports: tuple[str, ...]
    duration_beats: str
    scheduled_seconds: float
    elapsed_seconds: float
    messages_sent: int
    cleanup_messages_sent: int
    active_notes_remaining: int
    cleanup_errors: tuple[str, ...]
    error: Optional[str] = None
    error_code: Optional[str] = None
    interrupted: bool = False


def _schedule(timeline):
    """Integrate tempo changes to get exact offsets before converting to seconds."""
    beat = seconds = Fraction(0)
    bpm = timeline.bpm
    changes = iter(timeline.tempo_changes)
    change = next(changes, None)
    for target in chain((event.beat for event in timeline.events), (timeline.duration_beats,)):
        while change is not None and change.beat <= target:
            seconds += (change.beat - beat) * 60 / bpm
            beat, bpm = change.beat, change.bpm
            change = next(changes, None)
        yield float(seconds + (target - beat) * 60 / bpm)


def play_timeline(
    timeline: RoutedTimeline,
    *,
    stop: Optional[Event] = None,
    backend=_BACKEND,
    clock: Callable[[], float] = monotonic,
    wait: Optional[Callable[[float], object]] = None,
) -> PerformanceResult:
    """Play a routed timeline; set the stop event to interrupt a blocking run.

    The optional clock and wait callables allow deterministic testing.
    """
    stop = Event() if stop is None else stop
    wait = stop.wait if wait is None else wait
    try:
        deadlines = tuple(_schedule(timeline))
    except (ArithmeticError, ValueError):
        return PerformanceResult(
            "failed", (), str(timeline.duration_beats), 0, 0, 0, 0, 0, (),
            "The timeline duration cannot be scheduled.", "INVALID_TIMING",
        )

    def wait_until(deadline):
        while not stop.is_set():
            remaining = deadline - clock()
            if remaining <= 0:
                return True
            wait(remaining)
        return False

    started = None
    sent = cleanup_sent = 0
    active = Counter()
    held = set()
    cleanup_errors = []
    used_ports = ()
    status = "stopped" if stop.is_set() else "completed"
    error = error_code = None
    port = None

    try:
        if not stop.is_set():
            with open_outputs(timeline, backend=backend) as outputs:
                used_ports = tuple(outputs)
                started = clock()
                try:
                    for event, offset in zip(timeline.events, deadlines):
                        if not wait_until(started + offset):
                            status = "stopped"
                            break
                        port, message = event.port, event.message
                        _track_before_send(active, held, port, message)
                        outputs[port].send(message)
                        sent += 1
                        _track_after_send(active, held, port, message)
                    else:
                        if not wait_until(started + deadlines[-1]):
                            status = "stopped"
                except KeyboardInterrupt:
                    status = "stopped"
                except _MIDI_FAILURES as failure:
                    status = "failed"
                    error_code = "OUTPUT_SEND_FAILED"
                    error = f"Playback failed on {port!r}: {failure}"
                finally:
                    cleanup_sent, cleanup_errors = _cleanup(outputs, active, held)
    except KeyboardInterrupt:
        if status != "failed":
            status = "stopped"
    except InstrumentError as failure:
        while isinstance(failure, InstrumentError) and failure.code == "OUTPUT_CLOSE_FAILED":
            cleanup_errors.append(str(failure))
            failure = failure.__context__
        if isinstance(failure, InstrumentError):
            status, error_code, error = "failed", failure.code, str(failure)
        elif isinstance(failure, KeyboardInterrupt) and status != "failed":
            status = "stopped"

    interrupted = status == "stopped"
    if cleanup_errors and status != "failed":
        status = "failed"
        error_code = "CLEANUP_FAILED"
        error = "One or more MIDI cleanup operations failed."

    return PerformanceResult(
        status, used_ports, str(timeline.duration_beats), deadlines[-1],
        clock() - started if started is not None else 0, sent, cleanup_sent,
        sum(active.values()), tuple(cleanup_errors), error, error_code, interrupted,
    )


def _track_before_send(active, held, port, message):
    # A failed send can leave delivery uncertain. Track activations before it.
    if message.type == "note_on" and message.velocity > 0:
        active[(port, message.channel, message.note)] += 1
    elif message.type == "control_change" and message.control in _HOLD_CONTROLS and message.value >= 64:
        held.add((port, message.channel, message.control))


def _track_after_send(active, held, port, message):
    if message.type == "note_off" or (message.type == "note_on" and message.velocity == 0):
        key = (port, message.channel, message.note)
        if active[key] > 1:
            active[key] -= 1
        else:
            active.pop(key, None)
    elif message.type == "control_change" and message.value < 64:
        held.discard((port, message.channel, message.control))


def _cleanup(outputs, active, held):
    sent = 0
    errors = []
    for port, channel, control in sorted(held):
        try:
            outputs[port].send(Message("control_change", channel=channel, control=control, value=0))
            sent += 1
        except _CLEANUP_FAILURES as error:
            errors.append(f"Could not reset controller {control} on {port!r}, channel {channel + 1}: {error}")

    for (port, channel, note), count in tuple(active.items()):
        for _ in range(count):
            try:
                outputs[port].send(Message("note_off", channel=channel, note=note))
                sent += 1
                active[(port, channel, note)] -= 1
            except _CLEANUP_FAILURES as error:
                errors.append(f"Could not release note {note} on {port!r}, channel {channel + 1}: {error}")
    return sent, errors
