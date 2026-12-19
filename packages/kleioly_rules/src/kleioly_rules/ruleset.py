"""Rule-sets as versioned, sourced data.

Every rule value carries a verification status (see ``data/SOURCES.md``). Code that turns a rule
into a user-facing stat must ask :meth:`RuleSet.strongest_claim` for the fields it depends on, so
that a stat can never look more certain than the rule it was computed under.
"""

from __future__ import annotations

from enum import StrEnum
from functools import cache
from importlib import resources
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from kleioly_schema import RuleSetId


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class VerificationStatus(StrEnum):
    OFFICIAL = "official"
    SECONDARY = "secondary"
    UNVERIFIED = "unverified"

    @property
    def rank(self) -> int:
        return {"official": 2, "secondary": 1, "unverified": 0}[self.value]


class RuleValue[T](_Strict):
    value: T
    status: VerificationStatus
    source: str | None = None

    @model_validator(mode="after")
    def _source_required_when_claimed(self) -> RuleValue[T]:
        if self.status is not VerificationStatus.UNVERIFIED and not self.source:
            raise ValueError("official and secondary values must cite a source")
        return self


class FreeThrowAward(StrEnum):
    NONE = "none"
    ONE_AND_ONE = "one_and_one"
    TWO = "two"
    TWO_PLUS_POSSESSION = "two_plus_possession"


class PenaltyStep(_Strict):
    from_foul: int = Field(ge=1)
    award: FreeThrowAward
    status: VerificationStatus
    source: str | None = None


class Court(_Strict):
    length_m: RuleValue[float]
    width_m: RuleValue[float]
    basket_center_from_endline_m: RuleValue[float]
    three_point_arc_radius_m: RuleValue[float]
    three_point_corner_distance_m: RuleValue[float]
    key_width_m: RuleValue[float]
    """Width of the restricted area (the 'key' or 'paint'); a court-calibration landmark."""
    free_throw_line_from_endline_m: RuleValue[float]
    """Endline (inner edge) to the free-throw line; a court-calibration landmark."""

    @model_validator(mode="after")
    def _geometry_consistent(self) -> Court:
        radius = self.three_point_arc_radius_m.value
        corner = self.three_point_corner_distance_m.value
        if not 0 < corner <= radius:
            raise ValueError("corner distance must be positive and no larger than the arc radius")
        if corner >= self.width_m.value / 2:
            raise ValueError("corner three-point line must lie inside the sidelines")
        if not 0 < self.key_width_m.value < self.width_m.value:
            raise ValueError("key must be narrower than the court")
        if not 0 < self.free_throw_line_from_endline_m.value < self.length_m.value:
            raise ValueError("free-throw line must lie on the court")
        return self


class Scoring(_Strict):
    inside_arc_points: RuleValue[int]
    outside_arc_points: RuleValue[int]
    free_throw_points: RuleValue[int]


class Clock(_Strict):
    periods: RuleValue[int]
    period_minutes: RuleValue[int]
    overtime_minutes: RuleValue[int] | None
    score_limit: RuleValue[int] | None
    overtime_points_to_win: RuleValue[int] | None = None


class ShotClock(_Strict):
    full_s: RuleValue[int]
    offensive_reset_s: RuleValue[int]


class Fouls(_Strict):
    personal_foul_limit: RuleValue[int | None]
    team_foul_period: RuleValue[Literal["quarter", "half", "game"]]
    overtime_counts_as: RuleValue[Literal["last_regulation_period", "own_period"]]
    penalty: tuple[PenaltyStep, ...]
    last_two_minutes_threshold: RuleValue[int] | None
    team_control_fouls_award_free_throws: RuleValue[bool] | None = None

    @model_validator(mode="after")
    def _penalty_ordered(self) -> Fouls:
        thresholds = [step.from_foul for step in self.penalty]
        if thresholds != sorted(set(thresholds)):
            raise ValueError("penalty steps must have strictly increasing from_foul")
        return self


class RuleSet(_Strict):
    id: RuleSetId
    version: str
    title: str
    players_on_court: int = Field(ge=1, le=5)
    court: Court
    scoring: Scoring
    clock: Clock
    shot_clock: ShotClock
    fouls: Fouls

    def statuses(self) -> dict[str, VerificationStatus]:
        """Flat map of dotted field path → verification status, for reports and gating."""
        out: dict[str, VerificationStatus] = {}

        def walk(prefix: str, node: Any) -> None:
            if isinstance(node, RuleValue | PenaltyStep):
                out[prefix] = node.status
            elif isinstance(node, BaseModel):
                for name in type(node).model_fields:
                    walk(f"{prefix}.{name}" if prefix else name, getattr(node, name))
            elif isinstance(node, tuple):
                for i, item in enumerate(node):
                    walk(f"{prefix}[{i}]", item)

        walk("", self)
        return out

    def strongest_claim(self, *paths: str) -> VerificationStatus:
        """The weakest status among ``paths``: the strongest claim a dependent stat may make."""
        statuses = self.statuses()
        missing = [p for p in paths if p not in statuses]
        if missing:
            raise KeyError(f"unknown rule fields: {missing}")
        return min((statuses[p] for p in paths), key=lambda s: s.rank)

    def unverified(self) -> list[str]:
        return sorted(p for p, s in self.statuses().items() if s is VerificationStatus.UNVERIFIED)


@cache
def load(rule_set_id: RuleSetId | str) -> RuleSet:
    """Load a bundled rule-set by id."""
    rid = RuleSetId(rule_set_id)
    text = resources.files("kleioly_rules.data").joinpath(f"{rid.value}.yaml").read_text("utf-8")
    return RuleSet.model_validate(yaml.safe_load(text))
