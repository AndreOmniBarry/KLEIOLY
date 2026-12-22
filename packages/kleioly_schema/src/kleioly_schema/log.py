"""Reading an event log: which events still stand after review.

The log is append-only. Review marks an event ``rejected`` (not a real event) or appends a
``corrected`` event that ``supersedes`` it. Readers that want the current picture of a game use
:func:`effective_events`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any


def effective_events(events: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Events that still stand: drop rejected events and any event another one supersedes.

    Works on wire-format dicts (as in events.json) so tools need not parse full models.
    """
    events = list(events)
    replaced = {e["supersedes"] for e in events if e.get("supersedes")}
    return [
        e for e in events if e.get("status") != "rejected" and e.get("event_id") not in replaced
    ]
