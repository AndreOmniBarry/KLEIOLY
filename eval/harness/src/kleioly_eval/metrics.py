"""Per-event-type metrics with game-clustered confidence intervals (doc 07 §5).

Never blend event types: :func:`evaluate` returns one :class:`EventTypeReport` per type.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

import numpy as np

from kleioly_eval.intervals import Interval, cluster_bootstrap_ratio
from kleioly_eval.matching import (
    DEFAULT_TOLERANCE_S,
    EvalEvent,
    Match,
    MatchResult,
    match_events,
)


@dataclass(frozen=True, slots=True)
class Quantiles:
    median: float
    p90: float
    n: int


@dataclass(frozen=True, slots=True)
class EventTypeReport:
    event_type: str
    games: int
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: Interval | None
    recall: Interval | None
    attribution_accuracy: Interval | None
    outcome_accuracy: Interval | None
    timing_error_s: Quantiles | None
    location_error_m: Quantiles | None


def _ratio(
    per_game: Mapping[str, MatchResult],
    numerator: Callable[[MatchResult], int],
    denominator: Callable[[MatchResult], int],
    *,
    n_boot: int,
    seed: int,
) -> Interval | None:
    games = sorted(per_game)
    nums = [numerator(per_game[g]) for g in games]
    dens = [denominator(per_game[g]) for g in games]
    if sum(dens) == 0:
        return None
    return cluster_bootstrap_ratio(nums, dens, n_boot=n_boot, seed=seed)


def _scored(matches: Iterable[Match], attr: str) -> list[tuple[object, object]]:
    pairs = []
    for m in matches:
        truth_value = getattr(m.truth, attr)
        if truth_value is not None:
            pairs.append((getattr(m.predicted, attr), truth_value))
    return pairs


def _quantiles(values: list[float]) -> Quantiles | None:
    if not values:
        return None
    arr = np.asarray(values)
    return Quantiles(float(np.median(arr)), float(np.quantile(arr, 0.9)), arr.size)


def evaluate(
    predicted: Iterable[EvalEvent],
    truth: Iterable[EvalEvent],
    *,
    tolerance_s: Mapping[str, float] = DEFAULT_TOLERANCE_S,
    n_boot: int = 10_000,
    seed: int = 0,
) -> dict[str, EventTypeReport]:
    """Evaluate predictions against ground truth, one report per event type.

    Games that appear only in ground truth still count (all their events are misses), and games
    that appear only in predictions count as false positives, because ``match_events`` groups by
    the union of games.
    """
    reports: dict[str, EventTypeReport] = {}
    for etype, per_game in match_events(predicted, truth, tolerance_s).items():
        all_matches = [m for r in per_game.values() for m in r.matches]
        tp = len(all_matches)
        fp = sum(len(r.false_positives) for r in per_game.values())
        fn = sum(len(r.false_negatives) for r in per_game.values())
        reports[etype] = EventTypeReport(
            event_type=etype,
            games=len(per_game),
            true_positives=tp,
            false_positives=fp,
            false_negatives=fn,
            precision=_ratio(
                per_game,
                lambda r: len(r.matches),
                lambda r: len(r.matches) + len(r.false_positives),
                n_boot=n_boot,
                seed=seed,
            ),
            recall=_ratio(
                per_game,
                lambda r: len(r.matches),
                lambda r: len(r.matches) + len(r.false_negatives),
                n_boot=n_boot,
                seed=seed,
            ),
            attribution_accuracy=_ratio(
                per_game,
                lambda r: sum(p == t for p, t in _scored(r.matches, "actor")),
                lambda r: len(_scored(r.matches, "actor")),
                n_boot=n_boot,
                seed=seed,
            ),
            outcome_accuracy=_ratio(
                per_game,
                lambda r: sum(p == t for p, t in _scored(r.matches, "outcome")),
                lambda r: len(_scored(r.matches, "outcome")),
                n_boot=n_boot,
                seed=seed,
            ),
            timing_error_s=_quantiles([m.time_error_s for m in all_matches]),
            location_error_m=_quantiles(
                [e for m in all_matches if (e := m.location_error_m) is not None]
            ),
        )
    return reports
