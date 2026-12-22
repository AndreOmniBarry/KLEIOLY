"""Ball control and the stats that follow from it: rebounds, assists, turnovers, steals.

Works on what the shot pipeline already has per analysed frame: the ball's image position (or
nothing) and player boxes with track ids, plus each player's team where the team split placed them.

1. :func:`holder` picks the player whose upper body holds the ball in one frame.
2. :func:`controls` turns those per-frame guesses into control spells: one player holding the ball
   for at least ``min_hold_s``, with short gaps (dribbles, occlusion) bridged. A short spell in
   which the ball sweeps across the player's body is a pass or shot flying past, not control.
3. :func:`derive` reads the spells against the shots:

   - **rebound**: the first control after a missed shot; offensive when the same team shot.
   - **assist**: a made shot whose shooter received the ball from a teammate just before
     (pass flight up to ``pass_max_s``, shot within ``hold_max_s`` of the catch).
   - **turnover / steal**: control passes to the other team with no shot in between. A quick
     change (up to ``steal_gap_s``) is a steal; a slower one is a turnover with no stealer.

The time limits are heuristics to tune on reviewed games, not rule values: league definitions of an
assist are judgement calls (doc 09 risk register). Every output needs review. Without teams
(``mixed`` or ``shirts_skins`` games today) there are no turnovers, steals or assists, and
rebounds carry no offensive/defensive call.
"""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

Box = tuple[float, float, float, float]
Kind = Literal["rebound", "assist", "turnover", "steal"]


@dataclass(frozen=True, slots=True)
class Player:
    tid: int
    box: Box


@dataclass(frozen=True, slots=True)
class Frame:
    ball: tuple[float, float] | None
    players: Sequence[Player] = ()


@dataclass(frozen=True, slots=True)
class Control:
    """One player holding the ball from frame ``start`` to ``end`` (inclusive)."""

    tid: int
    team: str | None
    start: int
    end: int
    start_box: Box
    end_box: Box


@dataclass(frozen=True, slots=True)
class ShotRef:
    """A shot as the pipeline found it: release frame, frame it was decided, result, shooter."""

    key: str
    release: int
    end: int
    made: bool
    shooter: int | None
    team: str | None


@dataclass(frozen=True, slots=True)
class PossessionEvent:
    kind: Kind
    frame: int
    tid: int
    team: str | None
    other_tid: int | None = None
    """rebound: the shooter; assist: the shooter; turnover: the stealer; steal: who lost it."""
    shot_key: str | None = None
    offensive: bool | None = None
    reasons: list[str] = field(default_factory=list)


def holder(frame: Frame) -> Player | None:
    """The player whose upper body (widened by a quarter) contains the ball; nearest if several."""
    if frame.ball is None:
        return None
    bx, by = frame.ball
    best, best_d = None, float("inf")
    for p in frame.players:
        x1, y1, x2, y2 = p.box
        pad, h = 0.25 * (x2 - x1), y2 - y1
        if x1 - pad <= bx <= x2 + pad and y1 - 0.15 * h <= by <= y1 + 0.6 * h:
            d = abs(bx - (x1 + x2) / 2)
            if d < best_d:
                best, best_d = p, d
    return best


def _iou(a: Box, b: Box) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def controls(
    frames: Sequence[Frame],
    fps: float,
    team_of: Mapping[int, str],
    *,
    min_hold_s: float = 0.2,
    merge_gap_s: float = 0.5,
    sweep_s: float = 0.5,
    sweep_widths: float = 1.0,
) -> list[Control]:
    """Control spells in time order. A spell shorter than ``min_hold_s`` is noise; one shorter
    than ``sweep_s`` in which the ball crosses more than ``sweep_widths`` body widths is a ball
    flying past. The same player's spells closer than ``merge_gap_s`` join."""
    min_hold = max(1, round(min_hold_s * fps))
    merge_gap = max(1, round(merge_gap_s * fps))
    sweep = round(sweep_s * fps)
    raw: list[list[tuple[int, Box, float]]] = []  # runs of (frame, box, ball x across body)
    tids: list[int] = []
    for k, f in enumerate(frames):
        p = holder(f)
        if p is None or f.ball is None:
            continue
        x1, _, x2, _ = p.box
        across = (f.ball[0] - (x1 + x2) / 2) / max(x2 - x1, 1e-6)
        if tids and tids[-1] == p.tid and k - raw[-1][-1][0] <= merge_gap:
            raw[-1].append((k, p.box, across))
        else:
            tids.append(p.tid)
            raw.append([(k, p.box, across)])

    def held(r: list[tuple[int, Box, float]]) -> bool:
        n = r[-1][0] - r[0][0] + 1
        span = max(a for *_, a in r) - min(a for *_, a in r)
        return n >= min_hold and not (n < sweep and span > sweep_widths)

    kept = [(t, r) for t, r in zip(tids, raw, strict=True) if held(r)]
    out: list[Control] = []
    for tid, run in kept:
        if out and out[-1].tid == tid and run[0][0] - out[-1].end <= merge_gap:
            prev = out[-1]
            out[-1] = Control(tid, prev.team, prev.start, run[-1][0], prev.start_box, run[-1][1])
            continue
        out.append(Control(tid, team_of.get(tid), run[0][0], run[-1][0], run[0][1], run[-1][1]))
    return out


def _rebounds(cs: Sequence[Control], shots: Sequence[ShotRef], fps: float) -> list[PossessionEvent]:
    out = []
    releases = sorted(s.release for s in shots)
    for s in shots:
        if s.made:
            continue
        nxt_shot = next((r for r in releases if r > s.release), None)
        for c in cs:
            if c.start <= s.release or c.start < s.end - round(0.5 * fps):
                continue
            if c.start > s.end + round(5 * fps) or (nxt_shot is not None and c.start >= nxt_shot):
                break
            offensive = c.team == s.team if c.team and s.team else None
            reasons = [] if offensive is not None else ["low_attribution"]
            out.append(
                PossessionEvent(
                    "rebound", c.start, c.tid, c.team, s.shooter, s.key, offensive, reasons
                )
            )
            break
    return out


def _assists(
    cs: Sequence[Control],
    shots: Sequence[ShotRef],
    fps: float,
    pass_max_s: float,
    hold_max_s: float,
) -> list[PossessionEvent]:
    out = []
    for s in shots:
        if not s.made or s.shooter is None:
            continue
        mine = [
            i
            for i, c in enumerate(cs)
            if c.tid == s.shooter and c.start <= s.release <= c.end + round(1.0 * fps)
        ]
        if not mine or mine[-1] == 0:
            continue
        i = mine[-1]
        catch, prev = cs[i], cs[i - 1]
        if prev.tid == s.shooter or not prev.team or prev.team != catch.team:
            continue
        if catch.start - prev.end > pass_max_s * fps or s.release - catch.start > hold_max_s * fps:
            continue
        # A track that ends where another starts may be one player whose id switched.
        reasons = ["id_switch_risk"] if _iou(prev.end_box, catch.start_box) > 0.3 else []
        out.append(
            PossessionEvent(
                "assist", prev.end, prev.tid, prev.team, s.shooter, s.key, None, reasons
            )
        )
    return out


def _turnovers(
    cs: Sequence[Control],
    shots: Sequence[ShotRef],
    fps: float,
    steal_gap_s: float,
    turnover_gap_s: float,
) -> list[PossessionEvent]:
    out = []
    for a, b in itertools.pairwise(cs):
        if not a.team or not b.team or a.team == b.team:
            continue
        if any(a.start <= s.release <= b.start for s in shots):
            continue  # a shot in between: a rebound or an inbound after a make, not a turnover
        gap = b.start - a.end
        if gap <= steal_gap_s * fps:
            out.append(PossessionEvent("turnover", a.end, a.tid, a.team, b.tid))
            out.append(PossessionEvent("steal", b.start, b.tid, b.team, a.tid))
        elif gap <= turnover_gap_s * fps:
            out.append(
                PossessionEvent(
                    "turnover", a.end, a.tid, a.team, None, None, None, ["low_attribution"]
                )
            )
    return out


def derive(
    cs: Sequence[Control],
    shots: Sequence[ShotRef],
    fps: float,
    *,
    pass_max_s: float = 1.5,
    hold_max_s: float = 3.0,
    steal_gap_s: float = 1.0,
    turnover_gap_s: float = 4.0,
) -> list[PossessionEvent]:
    """Rebounds, assists, turnovers and steals from control spells and shots, in time order."""
    events = [
        *_rebounds(cs, shots, fps),
        *_assists(cs, shots, fps, pass_max_s, hold_max_s),
        *_turnovers(cs, shots, fps, steal_gap_s, turnover_gap_s),
    ]
    return sorted(events, key=lambda e: (e.frame, e.kind))
