"""KLEIOLY evaluation harness: matching, per-event metrics with CIs, certification decisions."""

from kleioly_eval.certification import (
    Decision,
    EventThresholds,
    State,
    decide,
    decide_all,
    load_thresholds,
)
from kleioly_eval.intervals import (
    Interval,
    cluster_bootstrap_ratio,
    min_trials_for_lower_bound,
    paired_regression_probability,
    wilson_interval,
)
from kleioly_eval.matching import DEFAULT_TOLERANCE_S, EvalEvent, Match, MatchResult, match_events
from kleioly_eval.metrics import EventTypeReport, Quantiles, evaluate

__all__ = [
    "DEFAULT_TOLERANCE_S",
    "Decision",
    "EvalEvent",
    "EventThresholds",
    "EventTypeReport",
    "Interval",
    "Match",
    "MatchResult",
    "Quantiles",
    "State",
    "cluster_bootstrap_ratio",
    "decide",
    "decide_all",
    "evaluate",
    "load_thresholds",
    "match_events",
    "min_trials_for_lower_bound",
    "paired_regression_probability",
    "wilson_interval",
]
