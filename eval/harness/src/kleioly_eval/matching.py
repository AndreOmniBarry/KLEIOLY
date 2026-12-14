"""Matching predicted events to ground-truth events (doc 07 §5).

Within one game and one event type, a prediction may match at most one ground-truth event and vice
versa, and only if their times differ by at most the type's tolerance. Among all valid one-to-one
assignments we take the one that maximises the number of matches and, among those, minimises the
total absolute time error (Hungarian algorithm). Greedy nearest-neighbour matching is *not* used:
it can lose matches when events are close together (for example a miss followed by a tip-in).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

DEFAULT_TOLERANCE_S: Mapping[str, float] = {
    "shot_attempt": 1.0,
    "rebound": 1.0,
    "foul": 1.0,
    "assist": 1.5,
    "turnover": 1.5,
    "steal": 1.0,
    "block": 1.0,
    "free_throw": 0.5,
    "substitution": 5.0,
}


@dataclass(frozen=True, slots=True)
class EvalEvent:
    """Minimal view of an event for evaluation (predictions and ground truth alike)."""

    game_id: str
    event_type: str
    t_s: float
    """Event time in seconds on the capture timeline (not the game clock, which stops)."""
    actor: Hashable | None = None
    """Participant or person id the event is attributed to, if any."""
    outcome: Hashable | None = None
    x_m: float | None = None
    y_m: float | None = None


@dataclass(frozen=True, slots=True)
class Match:
    predicted: EvalEvent
    truth: EvalEvent

    @property
    def time_error_s(self) -> float:
        return abs(self.predicted.t_s - self.truth.t_s)

    @property
    def location_error_m(self) -> float | None:
        p, t = self.predicted, self.truth
        if None in (p.x_m, p.y_m, t.x_m, t.y_m):
            return None
        return float(np.hypot(p.x_m - t.x_m, p.y_m - t.y_m))  # type: ignore[operator]


@dataclass(slots=True)
class MatchResult:
    matches: list[Match] = field(default_factory=list)
    false_positives: list[EvalEvent] = field(default_factory=list)
    false_negatives: list[EvalEvent] = field(default_factory=list)


def _match_group(
    predicted: list[EvalEvent], truth: list[EvalEvent], tolerance_s: float
) -> MatchResult:
    result = MatchResult()
    if not predicted or not truth:
        result.false_positives.extend(predicted)
        result.false_negatives.extend(truth)
        return result
    dt = np.abs(
        np.array([p.t_s for p in predicted])[:, None] - np.array([t.t_s for t in truth])[None, :]
    )
    valid = dt <= tolerance_s
    # Every valid pair costs less than the cheapest "no match" alternative, so the optimum first
    # maximises the number of matches, then minimises total time error.
    big = 1.0 + tolerance_s * (min(len(predicted), len(truth)) + 1)
    cost = np.where(valid, dt, big)
    rows, cols = linear_sum_assignment(cost)
    matched_p: set[int] = set()
    matched_t: set[int] = set()
    for r, c in zip(rows, cols, strict=True):
        if valid[r, c]:
            result.matches.append(Match(predicted[r], truth[c]))
            matched_p.add(int(r))
            matched_t.add(int(c))
    result.false_positives.extend(p for i, p in enumerate(predicted) if i not in matched_p)
    result.false_negatives.extend(t for j, t in enumerate(truth) if j not in matched_t)
    return result


def match_events(
    predicted: Iterable[EvalEvent],
    truth: Iterable[EvalEvent],
    tolerance_s: Mapping[str, float] = DEFAULT_TOLERANCE_S,
) -> dict[str, dict[str, MatchResult]]:
    """Match per event type and per game. Returns ``{event_type: {game_id: MatchResult}}``."""
    groups: dict[tuple[str, str], tuple[list[EvalEvent], list[EvalEvent]]] = defaultdict(
        lambda: ([], [])
    )
    for p in predicted:
        groups[(p.event_type, p.game_id)][0].append(p)
    for t in truth:
        groups[(t.event_type, t.game_id)][1].append(t)
    out: dict[str, dict[str, MatchResult]] = defaultdict(dict)
    for (etype, game), (preds, truths) in sorted(groups.items()):
        if etype not in tolerance_s:
            raise KeyError(f"no matching tolerance defined for event type {etype!r}")
        out[etype][game] = _match_group(preds, truths, tolerance_s[etype])
    return dict(out)
