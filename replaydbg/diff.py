"""Compare two recorded traces and report the first point where they differ."""

from __future__ import annotations

from typing import List, Optional

from .tape import Event


def first_difference(a: List[Event], b: List[Event]) -> Optional[dict]:
    """Return a description of the first difference, or None if identical."""
    for i in range(min(len(a), len(b))):
        ea, eb = a[i], b[i]
        if ea.fingerprint != eb.fingerprint:
            return {
                "index": i,
                "reason": "different call",
                "a": f"{ea.kind}:{ea.name}",
                "b": f"{eb.kind}:{eb.name}",
            }
        if ea.error != eb.error or ea.response != eb.response:
            return {
                "index": i,
                "reason": "same call, different result",
                "a": ea.error or ea.response,
                "b": eb.error or eb.response,
            }
    if len(a) != len(b):
        return {
            "index": min(len(a), len(b)),
            "reason": "trace length differs",
            "a": f"{len(a)} calls",
            "b": f"{len(b)} calls",
        }
    return None
