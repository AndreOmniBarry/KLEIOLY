"""Shots from either source (auto events or a scorer log), and team box lines built from them.

Points need every field goal's 2-or-3 value, which only a calibrated fixed camera gives
(``outcome.points_value``). Without it the report shows makes and attempts instead of guessing.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from kleioly_analytics.box import BoxLine
from kleioly_schema.log import effective_events

SCORER_FORMAT = "kleioly-scorer-log/1"
UNKNOWN_TEAM = "?"

Kind = Literal["fg", "ft"]
Source = Literal["auto", "scorer"]


class ReportInputError(ValueError):
    """The input file is neither KLEIOLY events nor a scorer log."""


@dataclass(frozen=True, slots=True)
class Shot:
    t_s: float
    made: bool
    kind: Kind
    team: str = UNKNOWN_TEAM
    player: str | None = None
    value: int | None = None
    """2 or 3 for a located field goal; None when unknown (and for free throws)."""


@dataclass(frozen=True, slots=True)
class Game:
    source: Source
    shots: tuple[Shot, ...]
    teams: Mapping[str, str]
    """Team key -> display name."""
    certified: bool = False


def _kind(event_type: str) -> Kind | None:
    return {"shot_attempt": "fg", "free_throw": "ft"}.get(event_type)  # type: ignore[return-value]


def from_scorer(doc: Mapping[str, Any]) -> Game:
    shots = []
    for e in doc.get("events", []):
        kind = _kind(e.get("event_type", ""))
        if kind is None or e.get("deleted"):
            continue
        shots.append(
            Shot(
                t_s=float(e["t_s"]),
                made=bool(e["made"]),
                kind=kind,
                team=str(e.get("team") or UNKNOWN_TEAM),
                player=e.get("player") or None,
            )
        )
    teams = {str(k): str(v) for k, v in (doc.get("teams") or {}).items()}
    return Game("scorer", tuple(sorted(shots, key=lambda s: s.t_s)), teams)


def from_events(doc: Mapping[str, Any]) -> Game:
    start = datetime.fromisoformat(doc["video_start"])
    shots = []
    certified = True
    for e in effective_events(doc.get("events", [])):  # after review, if any
        kind = _kind(e.get("event_type", ""))
        if kind is None:
            continue
        certified &= e.get("certification") == "certified"
        outcome = e.get("outcome") or {}
        value = outcome.get("points_value") if kind == "fg" else None
        ts = datetime.fromisoformat(e["wall_time"]["capture_ts"])
        shots.append(
            Shot(
                t_s=(ts - start).total_seconds(),
                made=bool(outcome.get("made")),
                kind=kind,
                team=str(e.get("team_side") or UNKNOWN_TEAM),
                player=outcome.get("shooter_label") or None,
                value=int(value) if value in (2, 3) else None,
            )
        )
    names = (doc.get("review") or {}).get("teams") or {}  # typed on the review page
    teams = {str(k): str(v) for k, v in names.items() if v}
    return Game("auto", tuple(sorted(shots, key=lambda s: s.t_s)), teams, certified and bool(shots))


def load(doc: Mapping[str, Any]) -> Game:
    if doc.get("format") == SCORER_FORMAT:
        return from_scorer(doc)
    if "video_start" in doc and "events" in doc:
        return from_events(doc)
    raise ReportInputError("expected KLEIOLY events (with video_start) or a kleioly-scorer-log/1")


def box(shots: Iterable[Shot]) -> BoxLine:
    shots = list(shots)  # may be a generator: read it once
    fg = [s for s in shots if s.kind == "fg"]
    ft = [s for s in shots if s.kind == "ft"]
    long = [s for s in fg if s.value == 3]
    fgm, ftm = sum(s.made for s in fg), sum(s.made for s in ft)
    return BoxLine(
        fgm=fgm,
        fga=len(fg),
        long_m=sum(s.made for s in long),
        long_a=len(long),
        ftm=ftm,
        fta=len(ft),
    )


def points_known(game: Game) -> bool:
    """True when every field goal has a 2-or-3 value, so points can be totalled honestly."""
    return bool(game.shots) and all(s.value is not None for s in game.shots if s.kind == "fg")


def team_keys(game: Game) -> list[str]:
    keys = list(game.teams)
    for s in game.shots:
        if s.team not in keys:
            keys.append(s.team)
    return keys


def windows(game: Game, size_s: float = 300.0) -> list[tuple[float, BoxLine]]:
    """Field-goal box per time window (default 5 minutes), all teams together."""
    if not game.shots:
        return []
    n = int(max(s.t_s for s in game.shots) // size_s) + 1
    return [
        (i * size_s, box(s for s in game.shots if i * size_s <= s.t_s < (i + 1) * size_s))
        for i in range(n)
    ]


def shooters(game: Game) -> list[tuple[str, str, BoxLine]]:
    """(team, player, box) for every named shooter, most attempts first."""
    keys = {(s.team, s.player) for s in game.shots if s.player}
    rows = [
        (t, p, box(s for s in game.shots if s.team == t and s.player == p))
        for t, p in keys
        if p is not None
    ]
    return sorted(rows, key=lambda r: (-(r[2].fga + r[2].fta), r[0], r[1]))
