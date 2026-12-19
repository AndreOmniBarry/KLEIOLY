"""Team assignment from kit colour (docs/phase0/04-identity-regimes.md).

Pipeline per player track:
1. take the torso band of each person box (the shirt or pinnie, not the face, legs or floor);
2. convert to CIELAB and take the per-crop median colour (robust to numbers, logos, shadows);
3. take the median over the track's crops;
4. split all tracks into two kit clusters (2-means in Lab), then reject tracks that fit neither
   (referees, spectators) or sit between the two (ambiguous) instead of guessing.

Policy guards:
- ``shirts_skins`` is refused: separating bare torsos by colour would be a skin-tone signal, which
  KLEIOLY never uses. That regime needs a garment-presence classifier (doc 04 §2), not this module.
- ``mixed`` is refused: kits are inconsistent there and doc 04 infers teams from play direction.

The colour words used to name clusters ("white", "navy", ...) are rough sRGB anchors for matching
a user's description to a cluster, not measured kit colours.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import permutations

import numpy as np
from numpy.typing import NDArray

Lab = NDArray[np.float64]

SUPPORTED_REGIMES = frozenset({"numbered", "colour_only", "pinnies"})

MIN_SEPARATION_DE = 15.0
"""Kit centroids closer than this (CIE76 ΔE) are treated as not separable."""
MIN_MARGIN = 0.2
"""(d_other - d_own) / (d_other + d_own) below this is ambiguous."""
OUTLIER_FACTOR = 3.0
"""A track farther than this many times its cluster's median spread (and > 20 ΔE) is an outlier."""

COLOUR_WORDS: Mapping[str, tuple[int, int, int]] = {
    "white": (240, 240, 240),
    "black": (25, 25, 25),
    "grey": (128, 128, 128),
    "gray": (128, 128, 128),
    "red": (200, 30, 40),
    "maroon": (110, 20, 35),
    "orange": (240, 120, 20),
    "yellow": (240, 210, 30),
    "gold": (200, 160, 40),
    "green": (30, 140, 60),
    "lime": (150, 220, 50),
    "blue": (30, 80, 200),
    "navy": (20, 30, 80),
    "sky": (110, 180, 230),
    "purple": (110, 40, 150),
    "pink": (240, 120, 170),
    "brown": (110, 70, 40),
}


class Reason(StrEnum):
    ASSIGNED = "assigned"
    AMBIGUOUS = "ambiguous"
    OUTLIER = "outlier"
    TOO_FEW_TRACKS = "too_few_tracks"
    NOT_SEPARABLE = "teams_not_separable"
    REGIME_SHIRTS_SKINS = "needs_garment_presence_classifier"
    REGIME_MIXED = "mixed_kits_need_play_direction"


@dataclass(frozen=True, slots=True)
class Assignment:
    team: str | None
    """'A', 'B' or None when not assigned."""
    confidence: float
    reason: Reason


@dataclass(frozen=True, slots=True)
class TeamSplit:
    assignments: Mapping[int, Assignment]
    centroids: Mapping[str, tuple[float, float, float]] = field(default_factory=dict)
    separation_de: float | None = None
    named_from_descriptors: bool = False


# ---------------------------------------------------------------- colour


def srgb_to_lab(rgb: NDArray[np.generic]) -> Lab:
    """sRGB (uint8 or 0-1 floats, ..., 3) to CIELAB (D65)."""
    a = np.asarray(rgb, dtype=np.float64)
    if a.shape[-1] != 3:
        raise ValueError("last axis must be RGB")
    if a.max(initial=0.0) > 1.0:
        a = a / 255.0
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ]
    )
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    eps = 216 / 24389
    f = np.where(xyz > eps, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    lab: Lab = np.stack(
        [116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])],
        axis=-1,
    )
    return lab


def torso_band(crop: NDArray[np.generic]) -> NDArray[np.generic]:
    """Upper-torso region of a person crop (H, W, 3): rows 20-50 %, columns 25-75 %."""
    h, w = crop.shape[:2]
    return crop[
        int(0.20 * h) : max(int(0.50 * h), int(0.20 * h) + 1),
        int(0.25 * w) : max(int(0.75 * w), int(0.25 * w) + 1),
    ]


def crop_descriptor(crop: NDArray[np.generic]) -> Lab:
    """Median Lab colour of the torso band of one RGB person crop."""
    band = torso_band(crop)
    if band.size == 0:
        raise ValueError("empty crop")
    lab = srgb_to_lab(band.reshape(-1, 3))
    out: Lab = np.median(lab, axis=0)
    return out


def track_descriptor(descriptors: Sequence[Lab]) -> Lab:
    """Median over a track's per-crop descriptors."""
    if not descriptors:
        raise ValueError("track has no descriptors")
    out: Lab = np.median(np.stack(descriptors), axis=0)
    return out


def word_to_lab(text: str) -> Lab | None:
    """First known colour word in a description ("white tops" -> white), else None."""
    for token in text.lower().replace("-", " ").split():
        if token in COLOUR_WORDS:
            return srgb_to_lab(np.array(COLOUR_WORDS[token], dtype=np.float64))
    return None


# ---------------------------------------------------------------- clustering


TRIM_DE = 25.0
"""Distances above this count as this cap in the clustering cost, so odd shirts can't drag a kit."""


def _two_means(x: Lab) -> tuple[Lab, NDArray[np.intp]]:
    """Outlier-resistant 2-clustering.

    Every pair of tracks is tried as the two kit medoids; the pair with the lowest truncated cost
    (each distance capped at TRIM_DE) wins. Each centroid is then the mean of the tracks within
    TRIM_DE of that medoid. Exhaustive, deterministic, fine for the tens of tracks in a game.
    """
    d = np.linalg.norm(x[:, None, :] - x[None, :, :], axis=-1)
    capped = np.minimum(d, TRIM_DE)
    best, pair = np.inf, (0, 1)
    for i in range(len(x)):
        for j in range(i + 1, len(x)):
            cost = float(np.minimum(capped[i], capped[j]).sum())
            if cost < best:
                best, pair = cost, (i, j)
    labels = np.where(d[pair[0]] <= d[pair[1]], 0, 1).astype(np.intp)
    c = np.stack([x[(labels == k) & (d[pair[k]] <= TRIM_DE)].mean(axis=0) for k in (0, 1)])
    labels = np.argmin(np.linalg.norm(x[:, None, :] - c[None, :, :], axis=-1), axis=1)
    return c, labels


def _name_clusters(c: Lab, team_words: Mapping[str, str] | None) -> tuple[tuple[str, str], bool]:
    """Map clusters 0/1 to team keys: the user's colour words if both parse, else lighter = A."""
    if team_words:
        anchors = {k: word_to_lab(v) for k, v in team_words.items()}
        named = {k: a for k, a in anchors.items() if a is not None}
        if len(named) == 2:
            keys = list(named)
            best = min(
                permutations(keys),
                key=lambda p: sum(float(np.linalg.norm(c[n] - named[p[n]])) for n in (0, 1)),
            )
            return (best[0], best[1]), True
    order = ("A", "B") if c[0][0] >= c[1][0] else ("B", "A")
    return order, False


def split_teams(
    regime: str,
    tracks: Mapping[int, Lab],
    team_words: Mapping[str, str] | None = None,
) -> TeamSplit:
    """Assign each track to team 'A'/'B' or leave it unassigned with a reason."""
    if regime == "shirts_skins":
        return TeamSplit({t: Assignment(None, 0.0, Reason.REGIME_SHIRTS_SKINS) for t in tracks})
    if regime not in SUPPORTED_REGIMES:
        return TeamSplit({t: Assignment(None, 0.0, Reason.REGIME_MIXED) for t in tracks})
    ids = list(tracks)
    if len(ids) < 4:
        return TeamSplit({t: Assignment(None, 0.0, Reason.TOO_FEW_TRACKS) for t in ids})
    x = np.stack([np.asarray(tracks[t], dtype=np.float64) for t in ids])
    c, labels = _two_means(x)
    sep = float(np.linalg.norm(c[0] - c[1]))
    if sep < MIN_SEPARATION_DE:
        return TeamSplit(
            {t: Assignment(None, 0.0, Reason.NOT_SEPARABLE) for t in ids}, separation_de=sep
        )
    names, from_words = _name_clusters(c, team_words)
    dist = np.linalg.norm(x[:, None, :] - c[None, :, :], axis=-1)
    spread = [
        float(np.median(dist[labels == k, k])) if np.any(labels == k) else 0.0 for k in (0, 1)
    ]
    out: dict[int, Assignment] = {}
    for n, t in enumerate(ids):
        k = int(labels[n])
        own, other = float(dist[n, k]), float(dist[n, 1 - k])
        margin = (other - own) / (other + own) if other + own > 0 else 0.0
        if own > max(20.0, OUTLIER_FACTOR * spread[k]):
            out[t] = Assignment(None, 0.0, Reason.OUTLIER)
        elif margin < MIN_MARGIN:
            out[t] = Assignment(None, round(margin, 3), Reason.AMBIGUOUS)
        else:
            out[t] = Assignment(names[k], round(margin, 3), Reason.ASSIGNED)
    cents = {names[k]: (float(c[k][0]), float(c[k][1]), float(c[k][2])) for k in (0, 1)}
    return TeamSplit(out, cents, sep, from_words)
