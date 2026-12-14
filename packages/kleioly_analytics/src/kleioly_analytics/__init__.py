"""Basketball analytics with documented formulas and honest uncertainty."""

from kleioly_analytics.box import (
    FIVE_ON_FIVE,
    THREE_X_THREE,
    TS_FTA_COEFFICIENT_5X5,
    BoxLine,
    MetricNotApplicableError,
    Scoring,
    efg_pct,
    estimated_possessions,
    fg_pct,
    ft_pct,
    game_score,
    long_pct,
    per_minutes,
    per_possessions,
    points_per_shot_attempt,
    ts_pct,
)
from kleioly_analytics.shrinkage import BetaPrior, ShrunkRate, fit_beta_prior, shrink

__all__ = [
    "FIVE_ON_FIVE",
    "THREE_X_THREE",
    "TS_FTA_COEFFICIENT_5X5",
    "BetaPrior",
    "BoxLine",
    "MetricNotApplicableError",
    "Scoring",
    "ShrunkRate",
    "efg_pct",
    "estimated_possessions",
    "fg_pct",
    "fit_beta_prior",
    "ft_pct",
    "game_score",
    "long_pct",
    "per_minutes",
    "per_possessions",
    "points_per_shot_attempt",
    "shrink",
    "ts_pct",
]
