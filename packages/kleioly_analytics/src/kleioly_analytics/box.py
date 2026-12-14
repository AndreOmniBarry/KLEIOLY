"""Box-score metrics with documented formulas (docs/metrics/box-score.md).

All functions are pure and return ``None`` when a metric is undefined (for example a percentage
with zero attempts) instead of inventing a value. Scoring values come from the rule-set, so the
same code serves 5x5 (2/3 points) and FIBA 3x3 (1/2 points) without silently mixing scales.
"""

from __future__ import annotations

from dataclasses import dataclass

TS_FTA_COEFFICIENT_5X5 = 0.44
"""Free-throw-attempt weight in true-shooting attempts (Hollinger; Basketball-Reference glossary).
Approximates the share of free-throw attempts that end a possession in NBA play. It has not been
re-estimated for other levels; KLEIOLY can measure it directly from its own possession data."""


class MetricNotApplicableError(ValueError):
    """The metric is not defined for this rule-set (for example TS% in 3x3)."""


@dataclass(frozen=True, slots=True)
class Scoring:
    inside_points: int
    outside_points: int
    free_throw_points: int

    def __post_init__(self) -> None:
        if not 0 < self.inside_points < self.outside_points:
            raise ValueError("long-range shots must be worth more than short-range shots")


FIVE_ON_FIVE = Scoring(inside_points=2, outside_points=3, free_throw_points=1)
THREE_X_THREE = Scoring(inside_points=1, outside_points=2, free_throw_points=1)


@dataclass(frozen=True, slots=True)
class BoxLine:
    """Counting stats for one player (or team) over one window."""

    fgm: int = 0
    fga: int = 0
    long_m: int = 0
    """Made long-range field goals (3PM in 5x5, 2PM in 3x3)."""
    long_a: int = 0
    ftm: int = 0
    fta: int = 0
    orb: int = 0
    drb: int = 0
    ast: int = 0
    stl: int = 0
    blk: int = 0
    tov: int = 0
    pf: int = 0
    minutes: float = 0.0

    def __post_init__(self) -> None:
        counts = (
            self.fgm,
            self.fga,
            self.long_m,
            self.long_a,
            self.ftm,
            self.fta,
            self.orb,
            self.drb,
            self.ast,
            self.stl,
            self.blk,
            self.tov,
            self.pf,
        )
        if any(c < 0 for c in counts) or self.minutes < 0:
            raise ValueError("counting stats and minutes must be non-negative")
        if self.fgm > self.fga or self.long_m > self.long_a or self.ftm > self.fta:
            raise ValueError("makes cannot exceed attempts")
        if self.long_a > self.fga or self.long_m > self.fgm:
            raise ValueError("long-range shots are a subset of field goals")

    def points(self, scoring: Scoring = FIVE_ON_FIVE) -> int:
        short_m = self.fgm - self.long_m
        return (
            short_m * scoring.inside_points
            + self.long_m * scoring.outside_points
            + self.ftm * scoring.free_throw_points
        )

    @property
    def trb(self) -> int:
        return self.orb + self.drb


def _ratio(num: float, den: float) -> float | None:
    return None if den == 0 else num / den


def fg_pct(b: BoxLine) -> float | None:
    return _ratio(b.fgm, b.fga)


def long_pct(b: BoxLine) -> float | None:
    return _ratio(b.long_m, b.long_a)


def ft_pct(b: BoxLine) -> float | None:
    return _ratio(b.ftm, b.fta)


def efg_pct(b: BoxLine, scoring: Scoring = FIVE_ON_FIVE) -> float | None:
    """Effective field-goal percentage, in units of a short-range make.

    ``eFG% = (FGM + w * LongM) / FGA`` with ``w = outside/inside - 1``. For 5x5, ``w = 0.5``, the
    standard formula. For 3x3 (1 and 2 points), ``w = 1.0``.
    """
    w = scoring.outside_points / scoring.inside_points - 1.0
    return _ratio(b.fgm + w * b.long_m, b.fga)


def ts_pct(
    b: BoxLine, scoring: Scoring = FIVE_ON_FIVE, fta_coefficient: float = TS_FTA_COEFFICIENT_5X5
) -> float | None:
    """True shooting percentage: ``PTS / (2 * (FGA + c * FTA))``.

    The factor 2 assumes a short-range make is worth 2 points; the metric is therefore defined only
    for 5x5 scoring. For 3x3 use :func:`points_per_shot_attempt`.
    """
    if scoring != FIVE_ON_FIVE:
        raise MetricNotApplicableError(
            "TS% is defined for 5x5 scoring; use points_per_shot_attempt"
        )
    return _ratio(b.points(scoring), 2.0 * (b.fga + fta_coefficient * b.fta))


def points_per_shot_attempt(
    b: BoxLine, scoring: Scoring = FIVE_ON_FIVE, fta_coefficient: float = TS_FTA_COEFFICIENT_5X5
) -> float | None:
    """Scale-free shooting efficiency: ``PTS / (FGA + c * FTA)``. Valid for any scoring."""
    return _ratio(b.points(scoring), b.fga + fta_coefficient * b.fta)


def game_score(b: BoxLine) -> float:
    """Hollinger Game Score (5x5)::

    PTS + 0.4 FGM - 0.7 FGA - 0.4 (FTA - FTM) + 0.7 ORB + 0.3 DRB + STL + 0.7 AST + 0.7 BLK
        - 0.4 PF - TOV
    """
    return (
        b.points(FIVE_ON_FIVE)
        + 0.4 * b.fgm
        - 0.7 * b.fga
        - 0.4 * (b.fta - b.ftm)
        + 0.7 * b.orb
        + 0.3 * b.drb
        + b.stl
        + 0.7 * b.ast
        + 0.7 * b.blk
        - 0.4 * b.pf
        - b.tov
    )


def estimated_possessions(team: BoxLine, fta_coefficient: float = TS_FTA_COEFFICIENT_5X5) -> float:
    """Box-score possession estimate ``FGA + c * FTA - ORB + TOV``.

    Only for imported box scores. Games processed by KLEIOLY count possessions directly from the
    event log, which is exact rather than estimated.
    """
    return team.fga + fta_coefficient * team.fta - team.orb + team.tov


def per_minutes(value: float, minutes: float, per: float = 36.0) -> float | None:
    """Rate scaled to ``per`` minutes (per-36 by default). Undefined for zero minutes."""
    if minutes < 0 or per <= 0:
        raise ValueError("minutes must be non-negative and per positive")
    return None if minutes == 0 else value * per / minutes


def per_possessions(value: float, possessions: float, per: float = 100.0) -> float | None:
    """Rate per ``per`` possessions (per-100 by default). Undefined for zero possessions."""
    if possessions < 0 or per <= 0:
        raise ValueError("possessions must be non-negative and per positive")
    return None if possessions == 0 else value * per / possessions
