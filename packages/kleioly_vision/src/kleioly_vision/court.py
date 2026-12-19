"""Court calibration for a fixed camera: pixels <-> court metres, and 2-vs-3 from foot position.

The camera sees the floor as a plane, so a homography H maps floor pixels to court coordinates.
It is fitted from landmarks the user taps on one frame (at least 4, ideally 6 or more spread
over the court). Only points on the floor map correctly: use the shooter's feet, never the ball
or the rim.

Court frame (matches ``kleioly_schema.CourtXY``): metres, origin at centre court, ``x`` along the
length towards the **right** basket as the camera sees it, ``y`` across, positive on the **far**
side (away from the camera).

Uncertainty: a foot's court position gets ``sigma_m = sqrt((J * sigma_px)^2 + residual_m^2)``,
where ``J`` is the local metres-per-pixel scale of H at that pixel (largest singular value of the
Jacobian),
``sigma_px`` is the foot-localisation error in pixels, and ``residual_m`` is the calibration's RMS
landmark error. That sigma feeds ``kleioly_rules.geometry.classify_shot_location``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from kleioly_rules.geometry import (
    LongRangeLine,
    ShotZoneEstimate,
    classify_shot_location,
    to_basket_local,
)
from kleioly_rules.ruleset import RuleSet

CALIBRATION_FORMAT = "kleioly-court-calibration/1"
DEFAULT_FOOT_SIGMA_PX = 6.0
"""Typical error of a foot point taken from the bottom of a person box (to be measured)."""
MAX_RESIDUAL_M = 0.30
"""A calibration whose landmark RMS error exceeds this is rejected as mistapped."""

Point = tuple[float, float]


class CalibrationError(ValueError):
    """Too few, degenerate or inconsistent landmark taps."""


def landmarks(rule_set: RuleSet) -> dict[str, Point]:
    """Named floor landmarks in court metres for a rule-set's court.

    Names read from the camera's point of view: ``left``/``right`` basket end, ``near``/``far``
    sideline. Full courts only; a 3x3 half court uses the ``right`` end only.
    """
    c = rule_set.court
    half_l, half_w = c.length_m.value / 2, c.width_m.value / 2
    k, ft = c.key_width_m.value / 2, c.free_throw_line_from_endline_m.value
    corner = c.three_point_corner_distance_m.value
    pts: dict[str, Point] = {}
    for end, sx in (("left", -1.0), ("right", 1.0)):
        x_end = sx * half_l
        x_ft = sx * (half_l - ft)
        for side, sy in (("near", -1.0), ("far", 1.0)):
            pts[f"{end} baseline / {side} sideline"] = (x_end, sy * half_w)
            pts[f"{end} baseline / {side} edge of key"] = (x_end, sy * k)
            pts[f"{end} free-throw line / {side} edge of key"] = (x_ft, sy * k)
            pts[f"{end} baseline / {side} corner-three line"] = (x_end, sy * corner)
    pts["half-court line / near sideline"] = (0.0, -half_w)
    pts["half-court line / far sideline"] = (0.0, half_w)
    pts["centre of court"] = (0.0, 0.0)
    return pts


def _normaliser(p: NDArray[np.float64]) -> NDArray[np.float64]:
    """Hartley normalisation: centroid to origin, mean distance sqrt(2)."""
    c = p.mean(axis=0)
    d = float(np.mean(np.linalg.norm(p - c, axis=1)))
    s = math.sqrt(2) / d if d > 0 else 1.0
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1.0]])


def _apply(h: NDArray[np.float64], pts: NDArray[np.float64]) -> NDArray[np.float64]:
    q = np.c_[pts, np.ones(len(pts))] @ h.T
    out: NDArray[np.float64] = q[:, :2] / q[:, 2:3]
    return out


def fit_homography(src: Sequence[Point], dst: Sequence[Point]) -> NDArray[np.float64]:
    """Normalised DLT: H with dst ~ H @ src (least squares for more than 4 points)."""
    a, b = np.asarray(src, dtype=np.float64), np.asarray(dst, dtype=np.float64)
    if a.shape != b.shape or a.ndim != 2 or a.shape[1] != 2:
        raise CalibrationError("need matching lists of (x, y) points")
    if len(a) < 4:
        raise CalibrationError("need at least 4 landmarks")
    ta, tb = _normaliser(a), _normaliser(b)
    an, bn = _apply(ta, a), _apply(tb, b)
    rows = []
    for (x, y), (u, v) in zip(an, bn, strict=True):
        rows.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        rows.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    _, sv, vt = np.linalg.svd(np.asarray(rows))
    if sv[-2] < 1e-9 * sv[0]:
        raise CalibrationError("landmarks are degenerate (three or more on one line?)")
    hn = vt[-1].reshape(3, 3)
    h: NDArray[np.float64] = np.linalg.inv(tb) @ hn @ ta
    out: NDArray[np.float64] = h / h[2, 2]
    return out


@dataclass(frozen=True)
class Calibration:
    """Image->court homography plus how well it fits its own landmarks."""

    image_to_court_h: NDArray[np.float64]
    residual_m: float
    """RMS distance (metres) between each tapped landmark's mapped and true positions."""
    n_landmarks: int
    image_size: tuple[int, int]

    @classmethod
    def fit(
        cls,
        taps: Mapping[str, Point],
        rule_set: RuleSet,
        image_size: tuple[int, int],
        max_residual_m: float = MAX_RESIDUAL_M,
    ) -> Calibration:
        known = landmarks(rule_set)
        unknown = sorted(set(taps) - set(known))
        if unknown:
            raise CalibrationError(f"unknown landmark names: {unknown}")
        names = sorted(taps)
        src = [taps[n] for n in names]
        dst = [known[n] for n in names]
        h = fit_homography(src, dst)
        mapped = _apply(h, np.asarray(src, dtype=np.float64))
        err = np.linalg.norm(mapped - np.asarray(dst), axis=1)
        residual = float(np.sqrt(np.mean(err**2)))
        if len(names) > 4 and residual > max_residual_m:
            worst = names[int(np.argmax(err))]
            raise CalibrationError(
                f"landmarks disagree by {residual:.2f} m RMS; check the tap for '{worst}'"
            )
        w = np.c_[np.asarray(src), np.ones(len(src))] @ h[2]
        if not (np.all(w > 0) or np.all(w < 0)):
            raise CalibrationError("taps cross over each other; are two landmarks swapped?")
        return cls(h, residual, len(names), image_size)

    @classmethod
    def from_json(cls, doc: Mapping[str, Any], rule_set: RuleSet) -> Calibration:
        if doc.get("format") != CALIBRATION_FORMAT:
            raise CalibrationError(f"expected format {CALIBRATION_FORMAT!r}")
        taps = {str(t["name"]): (float(t["px"]), float(t["py"])) for t in doc["taps"]}
        w, hgt = doc["image_size"]
        return cls.fit(taps, rule_set, (int(w), int(hgt)))

    def to_court(self, px: float, py: float) -> Point:
        x, y = _apply(self.image_to_court_h, np.array([[px, py]], dtype=np.float64))[0]
        return float(x), float(y)

    def to_image(self, x_m: float, y_m: float) -> Point:
        inv = np.linalg.inv(self.image_to_court_h)
        px, py = _apply(inv, np.array([[x_m, y_m]], dtype=np.float64))[0]
        return float(px), float(py)

    def metres_per_pixel(self, px: float, py: float) -> float:
        """Largest local scale of the mapping at a pixel (worst-direction metres per pixel)."""
        h = self.image_to_court_h
        q = h @ np.array([px, py, 1.0])
        w = q[2]
        jac = (h[:2, :2] * w - np.outer(q[:2], h[2, :2])) / w**2
        return float(np.linalg.svd(jac, compute_uv=False)[0])

    def sigma_m(self, px: float, py: float, sigma_px: float = DEFAULT_FOOT_SIGMA_PX) -> float:
        return math.hypot(self.metres_per_pixel(px, py) * sigma_px, self.residual_m)


@dataclass(frozen=True, slots=True)
class ShotLocation:
    x_m: float
    y_m: float
    sigma_m: float
    attacking_right: bool
    zone: ShotZoneEstimate


def locate_shot(
    cal: Calibration,
    foot_px: Point,
    rule_set: RuleSet,
    attacking_right: bool | None = None,
    sigma_px: float = DEFAULT_FOOT_SIGMA_PX,
) -> ShotLocation:
    """Court position and 2/3 probability of a shot from the shooter's foot pixel.

    The attacked basket defaults to the one on the shooter's half of the court; pass it explicitly
    when known (for example from the rim the ball went to).
    """
    x, y = cal.to_court(*foot_px)
    right = x >= 0 if attacking_right is None else attacking_right
    court = rule_set.court
    u, v = to_basket_local(
        x, y, court.length_m.value, right, court.basket_center_from_endline_m.value
    )
    sigma = cal.sigma_m(*foot_px, sigma_px=sigma_px)
    zone = classify_shot_location(LongRangeLine.from_rule_set(rule_set), u, v, sigma)
    return ShotLocation(x, y, sigma, right, zone)
