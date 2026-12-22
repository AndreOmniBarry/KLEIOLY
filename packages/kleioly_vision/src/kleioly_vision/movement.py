"""Track joining and per-player movement: distance, speed, sprints, time on court, heatmap.

Tracks break when a player is hidden behind another for a moment, so one person ends up as
several track ids. :func:`stitch` joins a track that ends to one that starts soon after, close
enough that a player could have run there, and on the same team (or a team not known yet). It
works in court metres when the camera is calibrated, capped at about 9 m/s (doc 04 court
continuity), and otherwise in body heights per second. Every track gets at most one successor, so
joined tracks never overlap in time. A join is a likely continuation, not a confirmed identity.

:func:`movement` needs court positions (calibrated, fixed camera). Feet positions jitter by tens
of centimetres, which naively adds up to phantom distance for a player standing still, so
positions are averaged into short bins (default 0.5 s), and distance is only added once the player
is ``deadband_m`` away from where it was last counted (so jitter around one spot adds nothing,
while slow movement still adds up in full). A step faster than a person can run is dropped as a
tracking glitch. Across a short gap (up to ``max_gap_s``, e.g. hidden behind a screen) the
straight line is counted, which is a lower bound on the real path; longer gaps add nothing.
The sprint speed and duration are starting values to tune on reviewed games (unverified), not
published thresholds.
"""

from __future__ import annotations

import itertools
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Obs:
    """One player box in one analysed frame."""

    k: int
    tid: int
    foot_px: Point
    height_px: float
    court: Point | None = None
    """Feet on the court in metres, when calibrated."""


@dataclass(frozen=True, slots=True)
class Tracklet:
    tid: int
    first: Obs
    last: Obs
    n: int


def tracklets(obs: Sequence[Obs]) -> dict[int, Tracklet]:
    by: dict[int, list[Obs]] = defaultdict(list)
    for o in obs:
        by[o.tid].append(o)
    out = {}
    for tid, os in by.items():
        os.sort(key=lambda o: o.k)
        out[tid] = Tracklet(tid, os[0], os[-1], len(os))
    return out


def _reach(
    a: Obs, b: Obs, seconds: float, *, max_speed: float, slack_m: float, hps: float
) -> float:
    """Distance from a to b as a share of the most a player could cover; <= 1 means possible."""
    if a.court is not None and b.court is not None:
        d = math.dist(a.court, b.court)
        return d / (max_speed * seconds + slack_m)
    h = max((a.height_px + b.height_px) / 2, 1.0)
    return math.dist(a.foot_px, b.foot_px) / (hps * h * seconds + 0.5 * h)


def stitch(
    obs: Sequence[Obs],
    fps: float,
    team_of: Mapping[int, str],
    *,
    max_gap_s: float = 3.0,
    max_speed_mps: float = 9.0,
    slack_m: float = 1.0,
    heights_per_s: float = 5.0,
) -> dict[int, int]:
    """Track id -> id of the first track in its chain. Unjoined tracks map to themselves.

    Candidate joins (a ends, b starts within ``max_gap_s``, reachable, teams compatible) are
    taken best first, so each end and each start is used at most once.
    """
    ts = tracklets(obs)
    pairs = []
    for a in ts.values():
        for b in ts.values():
            gap = b.first.k - a.last.k
            if gap <= 0 or gap > max_gap_s * fps:
                continue
            ta, tb = team_of.get(a.tid), team_of.get(b.tid)
            if ta and tb and ta != tb:
                continue
            r = _reach(
                a.last,
                b.first,
                gap / fps,
                max_speed=max_speed_mps,
                slack_m=slack_m,
                hps=heights_per_s,
            )
            if r <= 1.0:
                pairs.append((r + gap / (max_gap_s * fps), a.tid, b.tid))
    nxt: dict[int, int] = {}
    prev: dict[int, int] = {}
    for _, ta_id, tb_id in sorted(pairs):
        if ta_id in nxt or tb_id in prev:
            continue
        nxt[ta_id], prev[tb_id] = tb_id, ta_id
    root = {}
    for tid in ts:
        r = tid
        while r in prev:
            r = prev[r]
        root[tid] = r
    return root


def chain_teams(root: Mapping[int, int], team_of: Mapping[int, str]) -> dict[int, str]:
    """Team of each chain: the team of any of its tracks (stitching never mixes two teams)."""
    out: dict[int, str] = {}
    for tid, r in root.items():
        if tid in team_of:
            out.setdefault(r, team_of[tid])
    return out


@dataclass(slots=True)
class PlayerMovement:
    seconds_on_court: float = 0.0
    distance_m: float = 0.0
    peak_speed_mps: float = 0.0
    """Fastest average over about one second."""
    sprints: int = 0
    glitches: int = 0
    """Steps dropped as faster than a person can run."""
    heatmap: list[list[float]] = field(default_factory=list)
    """Seconds spent per cell; rows run near sideline to far, columns left baseline to right."""

    @property
    def avg_speed_mps(self) -> float:
        return self.distance_m / self.seconds_on_court if self.seconds_on_court else 0.0


def _bins(samples: list[tuple[int, Point]], frames_per_bin: float) -> list[tuple[float, Point]]:
    """Average per time bin: (mean frame, mean point), so steps across a gap get their true time."""
    acc: dict[int, list[tuple[int, Point]]] = defaultdict(list)
    for k, p in samples:
        acc[int(k // frames_per_bin)].append((k, p))
    out = []
    for b in sorted(acc):
        ks = acc[b]
        n = len(ks)
        mean = (sum(p[0] for _, p in ks) / n, sum(p[1] for _, p in ks) / n)
        out.append((sum(k for k, _ in ks) / n, mean))
    return out


def _peak_and_sprints(
    steps: list[float], bin_s: float, sprint_mps: float, sprint_min_s: float
) -> tuple[float, int]:
    """Fastest one-second average, and runs at sprint speed lasting at least ``sprint_min_s``."""
    peak, win = 0.0, max(1, round(1.0 / bin_s))
    for i in range(len(steps) - win + 1):
        w = steps[i : i + win]
        if not any(math.isnan(v) for v in w):
            peak = max(peak, sum(w) / win)
    sprints, run, need = 0, 0, max(1, round(sprint_min_s / bin_s))
    for v in [*steps, math.nan]:
        if not math.isnan(v) and v >= sprint_mps:
            run += 1
            continue
        sprints += run >= need
        run = 0
    return peak, sprints


def movement(
    obs: Sequence[Obs],
    fps: float,
    root: Mapping[int, int],
    court_length_m: float,
    court_width_m: float,
    *,
    bin_s: float = 0.5,
    deadband_m: float = 0.25,
    max_gap_s: float = 2.0,
    max_speed_mps: float = 9.0,
    sprint_mps: float = 5.0,
    sprint_min_s: float = 1.0,
    margin_m: float = 1.0,
    grid: tuple[int, int] = (14, 8),
) -> dict[int, PlayerMovement]:
    """Movement per chain (root id), from observations with court positions.

    Positions more than ``margin_m`` outside the court lines (benches, spectators, bad feet)
    are left out. Only chains with at least one usable position appear.
    """
    half_l, half_w = court_length_m / 2, court_width_m / 2
    per: dict[int, list[tuple[int, Point]]] = defaultdict(list)
    for o in obs:
        if o.court is None:
            continue
        x, y = o.court
        if abs(x) <= half_l + margin_m and abs(y) <= half_w + margin_m:
            per[root.get(o.tid, o.tid)].append((o.k, o.court))
    fpb = bin_s * fps
    cols, rows = grid
    out: dict[int, PlayerMovement] = {}
    for pid, samples in per.items():
        samples.sort(key=lambda s: s[0])
        m = PlayerMovement(heatmap=[[0.0] * cols for _ in range(rows)])
        bins = _bins(samples, fpb)
        m.seconds_on_court = len(bins) * bin_s
        for _, (x, y) in bins:
            c = min(cols - 1, max(0, int((x + half_l) / court_length_m * cols)))
            r = min(rows - 1, max(0, int((y + half_w) / court_width_m * rows)))
            m.heatmap[r][c] += bin_s
        steps: list[float] = []  # speed per step; NaN breaks a stretch
        anchor = bins[0][1]
        for (ka, pa), (kb, pb) in itertools.pairwise(bins):
            dt = (kb - ka) / fps
            d = math.dist(pa, pb)
            if dt > max_gap_s or d / dt > max_speed_mps:
                m.glitches += dt <= max_gap_s
                steps.append(math.nan)
                anchor = pb  # never count distance across a gap or a glitch
                continue
            moved = math.dist(anchor, pb)
            if moved >= deadband_m:
                m.distance_m += moved
                anchor = pb
            steps.append(d / dt)
        m.peak_speed_mps, m.sprints = _peak_and_sprints(steps, bin_s, sprint_mps, sprint_min_s)
        out[pid] = m
    return out
