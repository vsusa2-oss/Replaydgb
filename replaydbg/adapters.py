"""Wrap existing functions so their calls are recorded or replayed.

Use these when you don't want to rewrite your agent around `tape.call`.
They work with any Python callable, so they also fit SDK clients
(for example, a `client.messages.create` method) without any SDK import
inside replaydbg.
"""

from __future__ import annotations

import functools
from typing import Any, Callable

from .tape import Tape


def traced(tape: Tape, kind: str, name: str | None = None,
           request_from: Callable[..., Any] | None = None) -> Callable:
    """Decorator that records or replays every call to the wrapped function.

    kind:         "llm" or "tool"
    name:         label stored in the trace (defaults to the function name)
    request_from: optional function that turns the call's arguments into a
                  JSON-serializable request. By default the positional and
                  keyword arguments are used.

    Example:
        @traced(tape, "tool", request_from=lambda item: {"item": item})
        def price_lookup(item): ...
    """

    def decorator(fn: Callable) -> Callable:
        label = name or fn.__name__

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if request_from is not None:
                request = request_from(*args, **kwargs)
            else:
                request = {"args": list(args), "kwargs": kwargs}
            return tape.call(kind, label, request, lambda: fn(*args, **kwargs))

        return wrapper

    return decorator
