"""Certification decisions (doc 08 §2, ADR-0017).

A combination is *Certified* only if, for every threshold of its event type, the lower bound of the
95% interval clears the threshold, there is enough evidence, and the shadow gate has passed. It is
*Provisional* if every point estimate clears its threshold but the evidence is not yet conclusive.
Everything else is *Uncertified*. A rule-set value that is not yet officially sourced caps the
state at Provisional, because a stat cannot be more trustworthy than the rule it is computed under.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from kleioly_eval.intervals import Interval
from kleioly_eval.metrics import EventTypeReport, Quantiles


class State(StrEnum):
    CERTIFIED = "certified"
    PROVISIONAL = "provisional"
    UNCERTIFIED = "uncertified"


class RateThreshold(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    metric: Literal["precision", "recall", "attribution_accuracy", "outcome_accuracy"]
    minimum: float = Field(gt=0.0, lt=1.0)


class ErrorThreshold(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    metric: Literal["timing_error_s", "location_error_m"]
    max_median: float = Field(gt=0.0)


class EventThresholds(BaseModel):
    """Pre-registered thresholds for one event type (eval/thresholds/*.yaml)."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    event_type: str
    rates: tuple[RateThreshold, ...]
    errors: tuple[ErrorThreshold, ...] = ()
    n_provisional: int = Field(ge=1)
    n_certified: int = Field(ge=1)


def load_thresholds(path: Path) -> dict[str, EventThresholds]:
    raw = yaml.safe_load(path.read_text("utf-8"))
    items = [EventThresholds.model_validate(item) for item in raw["event_types"]]
    return {t.event_type: t for t in items}


@dataclass(frozen=True, slots=True)
class Decision:
    state: State
    reasons: tuple[str, ...]


def _check_metrics(
    report: EventTypeReport, thresholds: EventThresholds
) -> tuple[bool, bool, list[str]]:
    """Return (all point estimates pass, all lower bounds pass, reasons)."""
    reasons: list[str] = []
    points_pass = bounds_pass = True
    for t in thresholds.rates:
        interval: Interval | None = getattr(report, t.metric)
        if interval is None:
            reasons.append(f"{t.metric}: no evidence")
            points_pass = bounds_pass = False
        elif interval.estimate < t.minimum:
            points_pass = bounds_pass = False
            reasons.append(f"{t.metric}: estimate {interval.estimate:.3f} < {t.minimum}")
        elif interval.lower < t.minimum:
            bounds_pass = False
            reasons.append(f"{t.metric}: lower bound {interval.lower:.3f} < {t.minimum}")
    for e in thresholds.errors:
        q: Quantiles | None = getattr(report, e.metric)
        if q is None:
            reasons.append(f"{e.metric}: no evidence")
            points_pass = bounds_pass = False
        elif q.median > e.max_median:
            points_pass = bounds_pass = False
            reasons.append(f"{e.metric}: median {q.median:.3f} > {e.max_median}")
    return points_pass, bounds_pass, reasons


def decide(
    report: EventTypeReport,
    thresholds: EventThresholds,
    *,
    shadow_gate_passed: bool,
    rules_officially_sourced: bool,
) -> Decision:
    if report.event_type != thresholds.event_type:
        raise ValueError("report and thresholds are for different event types")
    all_points_pass, all_bounds_pass, reasons = _check_metrics(report, thresholds)

    support = report.true_positives + report.false_negatives  # ground-truth events
    if support < thresholds.n_provisional:
        reasons.append(f"support {support} < n_provisional {thresholds.n_provisional}")
        return Decision(State.UNCERTIFIED, tuple(reasons))
    if not all_points_pass:
        return Decision(State.UNCERTIFIED, tuple(reasons))

    certified_blockers = []
    if not all_bounds_pass:
        certified_blockers.append("lower bounds do not clear thresholds")
    if support < thresholds.n_certified:
        certified_blockers.append(f"support {support} < n_certified {thresholds.n_certified}")
    if not shadow_gate_passed:
        certified_blockers.append("shadow gate not passed")
    if not rules_officially_sourced:
        certified_blockers.append("rule values not yet officially sourced")
    if certified_blockers:
        return Decision(State.PROVISIONAL, tuple(reasons + certified_blockers))
    return Decision(State.CERTIFIED, tuple(reasons))


def decide_all(
    reports: Mapping[str, EventTypeReport],
    thresholds: Mapping[str, EventThresholds],
    *,
    shadow_gate_passed: bool,
    rules_officially_sourced: bool,
) -> dict[str, Decision]:
    """Decide every event type that has thresholds; types without reports are Uncertified."""
    out: dict[str, Decision] = {}
    for etype, t in thresholds.items():
        report = reports.get(etype)
        if report is None:
            out[etype] = Decision(State.UNCERTIFIED, ("no evaluation report",))
        else:
            out[etype] = decide(
                report,
                t,
                shadow_gate_passed=shadow_gate_passed,
                rules_officially_sourced=rules_officially_sourced,
            )
    return out
