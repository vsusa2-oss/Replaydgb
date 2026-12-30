"""Record and replay the LLM and tool calls made by an agent.

A Tape is an append-only JSONL trace. In record mode each call is executed
for real and its result (or error) is written to disk. In replay mode no
call is executed: each call is checked against the next recorded event and
the recorded result is returned instead. If the agent asks for something the
recording does not contain, a DivergenceError is raised at that exact point.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from typing import Any, Callable, List, Optional

RECORD = "record"
REPLAY = "replay"


class DivergenceError(RuntimeError):
    """The replayed run made a call that does not match the recording."""


class ReplayedError(RuntimeError):
    """A call that raised during recording, re-raised on replay.

    str() returns the original message unchanged, so code that formats the
    error produces the same output on replay as it did live. The original
    exception class name is available as `error_type`.
    """

    def __init__(self, error_type: str, message: str):
        super().__init__(message)
        self.error_type = error_type
        self.message = message


def fingerprint(kind: str, name: str, request: Any) -> str:
    """Stable hash of what the agent asked for (not of the answer)."""
    canonical = json.dumps(
        {"kind": kind, "name": name, "request": request},
        sort_keys=True,
        separators=(",", ":"),
        default=repr,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class Event:
    seq: int
    kind: str  # "llm" or "tool"
    name: str
    request: Any
    fingerprint: str
    response: Any = None
    error: Optional[dict] = None

    @property
    def failed(self) -> bool:
        return self.error is not None


def load_events(path: str) -> List[Event]:
    events: List[Event] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                events.append(Event(**json.loads(line)))
    return events


class Tape:
    """Records or replays calls. Use as a context manager so the file closes."""

    def __init__(self, path: str, mode: str = RECORD):
        if mode not in (RECORD, REPLAY):
            raise ValueError(f"mode must be 'record' or 'replay', got {mode!r}")
        self.path = path
        self.mode = mode
        self.events: List[Event] = []
        self._cursor = 0
        self._fh = None
        if mode == REPLAY:
            self.events = load_events(path)
        else:
            # A new recording replaces any old one at this path.
            self._fh = open(path, "w", encoding="utf-8")

    # -- context manager -------------------------------------------------
    def __enter__(self) -> "Tape":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    # -- public API ------------------------------------------------------
    def call(self, kind: str, name: str, request: Any, fn: Callable[[], Any]) -> Any:
        """Run (record mode) or replay (replay mode) one LLM or tool call.

        `fn` is only executed in record mode. Replay never runs live code,
        which is what makes the run deterministic.
        """
        if self.mode == RECORD:
            return self._record(kind, name, request, fn)
        return self._replay(kind, name, request)

    def assert_complete(self) -> None:
        """In replay mode, fail if the agent stopped before using the whole trace."""
        if self.mode != REPLAY:
            return
        if self._cursor != len(self.events):
            remaining = self.events[self._cursor]
            raise DivergenceError(
                f"run ended after {self._cursor} of {len(self.events)} recorded calls; "
                f"next expected was #{remaining.seq} {remaining.kind}:{remaining.name}"
            )

    # -- internals -------------------------------------------------------
    def _append(self, event: Event) -> None:
        self.events.append(event)
        self._fh.write(json.dumps(asdict(event), default=repr) + "\n")
        self._fh.flush()

    def _record(self, kind: str, name: str, request: Any, fn: Callable[[], Any]) -> Any:
        seq = len(self.events)
        fp = fingerprint(kind, name, request)
        try:
            response = fn()
        except Exception as exc:
            self._append(
                Event(seq, kind, name, request, fp,
                      error={"type": type(exc).__name__, "message": str(exc)})
            )
            raise
        self._append(Event(seq, kind, name, request, fp, response=response))
        return response

    def _replay(self, kind: str, name: str, request: Any) -> Any:
        i = self._cursor
        if i >= len(self.events):
            raise DivergenceError(
                f"call #{i} {kind}:{name} is beyond the recorded trace "
                f"of {len(self.events)} calls"
            )
        expected = self.events[i]
        fp = fingerprint(kind, name, request)
        if expected.kind != kind or expected.name != name:
            raise DivergenceError(
                f"call #{i}: recorded {expected.kind}:{expected.name}, "
                f"replay asked for {kind}:{name}"
            )
        if expected.fingerprint != fp:
            raise DivergenceError(
                f"call #{i} {kind}:{name}: arguments changed since recording\n"
                f"  recorded request: {json.dumps(expected.request, sort_keys=True, default=repr)}\n"
                f"  replay request:   {json.dumps(request, sort_keys=True, default=repr)}"
            )
        self._cursor += 1
        if expected.error is not None:
            raise ReplayedError(expected.error["type"], expected.error["message"])
        return expected.response
