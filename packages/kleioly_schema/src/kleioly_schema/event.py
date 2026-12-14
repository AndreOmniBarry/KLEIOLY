"""Typed model of the KLEIOLY game event, version 1.

This module mirrors ``docs/schemas/event.v1.schema.json`` exactly. The JSON Schema is the
language-neutral contract (used by the iOS app and the web client); this module is the Python
implementation. ``tests/test_event_schema_parity.py`` checks that the two agree.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION: Literal["1"] = "1"

Probability = Annotated[float, Field(ge=0.0, le=1.0)]


class _Strict(BaseModel):
    """Base for all schema models: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class EventType(StrEnum):
    SHOT_ATTEMPT = "shot_attempt"
    REBOUND = "rebound"
    ASSIST = "assist"
    TURNOVER = "turnover"
    STEAL = "steal"
    BLOCK = "block"
    FOUL = "foul"
    FREE_THROW = "free_throw"
    SUBSTITUTION = "substitution"
    TIMEOUT = "timeout"
    PERIOD_START = "period_start"
    PERIOD_END = "period_end"
    JUMP_BALL = "jump_ball"
    VIOLATION = "violation"
    IDENTITY_BINDING = "identity_binding"


class TeamSide(StrEnum):
    A = "A"
    B = "B"


class RelatedRole(StrEnum):
    ASSISTER = "assister"
    BLOCKER = "blocker"
    STEALER = "stealer"
    FOULED_BY = "fouled_by"
    FOULED = "fouled"
    REBOUNDED_FROM = "rebounded_from"
    SUB_IN = "sub_in"
    SUB_OUT = "sub_out"
    SHOOTER = "shooter"


class Source(StrEnum):
    AUTO = "auto"
    HUMAN = "human"
    CORRECTED = "corrected"


class Status(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    NEEDS_REVIEW = "needs_review"
    REJECTED = "rejected"


class ActorKind(StrEnum):
    MODEL = "model"
    USER = "user"


class RuleSetId(StrEnum):
    FIBA = "fiba"
    NCAA_M = "ncaa_m"
    NCAA_W = "ncaa_w"
    NBA = "nba"
    FIBA_3X3 = "fiba_3x3"


class IdentityRegime(StrEnum):
    """How players can be told apart in a game (docs/phase0/04-identity-regimes.md)."""

    NUMBERED = "numbered"
    COLOUR_ONLY = "colour_only"
    SHIRTS_SKINS = "shirts_skins"
    PINNIES = "pinnies"
    MIXED = "mixed"


class Certification(StrEnum):
    CERTIFIED = "certified"
    PROVISIONAL = "provisional"
    UNCERTIFIED = "uncertified"


class ReviewReason(StrEnum):
    FOOT_ON_LINE = "foot_on_line"
    CONTACT = "contact"
    DEFLECTION = "deflection"
    TIP = "tip"
    LOW_ATTRIBUTION = "low_attribution"
    ID_SWITCH_RISK = "id_switch_risk"
    SIMULTANEOUS_POSSESSION = "simultaneous_possession"
    OCCLUDED_RELEASE = "occluded_release"
    UNBOUND_IDENTITY = "unbound_identity"
    OUT_OF_FRAME = "out_of_frame"


class Related(_Strict):
    participant_id: UUID
    role: RelatedRole


class GameTime(_Strict):
    period: Annotated[int, Field(ge=1)]
    clock_ms: Annotated[int, Field(ge=0)]
    shot_clock_ms: Annotated[int, Field(ge=0)] | None = None


class WallTime(_Strict):
    capture_ts: datetime
    session_id: UUID
    frame_index: Annotated[int, Field(ge=0)] | None = None


class CourtXY(_Strict):
    """Position in the court frame: metres, origin at centre court, x along the length."""

    x_m: Annotated[float, Field(ge=-16.0, le=16.0)]
    y_m: Annotated[float, Field(ge=-9.0, le=9.0)]
    sigma_m: Annotated[float, Field(ge=0.0)]


class Confidence(_Strict):
    overall: Probability
    detection: Probability | None = None
    outcome: Probability | None = None
    attribution: Probability | None = None
    location: Probability | None = None


class Actor(_Strict):
    kind: ActorKind
    id: str


class RuleSetRef(_Strict):
    id: RuleSetId
    version: str


class VideoRef(_Strict):
    clip_id: UUID | None = None
    segment_seq_range: tuple[int, int] | None = None
    t_in: datetime | None = None
    t_out: datetime | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.segment_seq_range is not None:
            first, last = self.segment_seq_range
            if first > last:
                raise ValueError("segment_seq_range must be [first, last] with first <= last")
        if self.t_in is not None and self.t_out is not None and self.t_in > self.t_out:
            raise ValueError("t_in must not be after t_out")
        return self


class Event(_Strict):
    """One immutable entry in a game's event log."""

    event_id: UUID
    game_id: UUID
    seq: Annotated[int, Field(ge=0)]
    event_type: EventType
    game_time: GameTime
    wall_time: WallTime
    confidence: Confidence
    source: Source
    status: Status
    actor: Actor
    rule_set: RuleSetRef
    identity_regime: IdentityRegime
    certification: Certification

    outcome: dict[str, Any] | None = None
    participant_id: UUID | None = None
    player_id: UUID | None = None
    team_side: TeamSide | None = None
    related: tuple[Related, ...] = ()
    court_xy: CourtXY | None = None
    supersedes: UUID | None = None
    model_versions: dict[str, str] | None = None
    video_ref: VideoRef | None = None
    review_reasons: tuple[ReviewReason, ...] = ()
    evidence: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _source_requirements(self) -> Self:
        if self.source is Source.AUTO and (self.model_versions is None or self.video_ref is None):
            raise ValueError("automated events must carry model_versions and video_ref")
        if self.source is Source.CORRECTED and self.supersedes is None:
            raise ValueError("corrected events must reference the event they supersede")
        if self.supersedes is not None and self.supersedes == self.event_id:
            raise ValueError("an event cannot supersede itself")
        if self.player_id is not None and self.participant_id is None:
            raise ValueError("player_id is resolved through a participant; set participant_id too")
        return self

    def to_json_dict(self) -> dict[str, Any]:
        """Serialise to the wire format defined by event.v1.schema.json (no null-only noise)."""
        return self.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
