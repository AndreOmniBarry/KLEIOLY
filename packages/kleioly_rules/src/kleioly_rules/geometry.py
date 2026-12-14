"""Court geometry: where is a point relative to the three-point (or 3x3 two-point) line?

Coordinates are *basket-local*, in metres:

* ``u``: distance from the basket centre towards midcourt (negative is behind the basket, towards
  the endline at ``u = -basket_center_from_endline``);
* ``v``: lateral offset from the basket centre (either sign).

The long-range line is two straight segments parallel to the sideline at ``|v| = corner`` that run
from the endline to where they meet an arc of radius ``R`` around the basket, at
``u0 = sqrt(R^2 - corner^2)``. The line itself belongs to the shorter-range area in all supported
rule-sets, so a foot *on* the line is a two-pointer; we measure the shooter's foot position, which
is why points close to the line are routed to review rather than decided (doc 03, doc 07 §2.2).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from scipy.stats import norm

from kleioly_rules.ruleset import RuleSet

FOOT_ON_LINE_BAND_M = 0.10
"""Annotation guideline band: a foot within 10 cm of the line is labelled ``foot_on_line``."""

REVIEW_SIGMAS = 2.0
"""Route to review when the line lies within this many location standard deviations."""


@dataclass(frozen=True, slots=True)
class LongRangeLine:
    radius_m: float
    corner_m: float
    basket_from_endline_m: float

    @classmethod
    def from_rule_set(cls, rule_set: RuleSet) -> LongRangeLine:
        court = rule_set.court
        return cls(
            radius_m=court.three_point_arc_radius_m.value,
            corner_m=court.three_point_corner_distance_m.value,
            basket_from_endline_m=court.basket_center_from_endline_m.value,
        )

    @property
    def break_u_m(self) -> float:
        """``u`` at which the straight corner segments meet the arc."""
        return math.sqrt(self.radius_m**2 - self.corner_m**2)

    def is_inside(self, u: float, v: float) -> bool:
        """True if the point is strictly inside the short-range area (not on the line)."""
        if u <= self.break_u_m:
            return abs(v) < self.corner_m
        return math.hypot(u, v) < self.radius_m

    def signed_distance_m(self, u: float, v: float) -> float:
        """Euclidean distance to the line; positive beyond the line, negative inside, 0 on it."""
        av = abs(v)  # the line is symmetric in v
        u0 = self.break_u_m
        # Distance to the straight corner segment from (-b, c) to (u0, c).
        uc = min(max(u, -self.basket_from_endline_m), u0)
        d_segment = math.hypot(u - uc, av - self.corner_m)
        # Distance to the arc, restricted to the part with u >= u0.
        r = math.hypot(u, av)
        phi_max = math.atan2(self.corner_m, u0)
        phi = math.atan2(av, u)
        if r > 0 and abs(phi) <= phi_max:
            d_arc = abs(r - self.radius_m)
        else:
            d_arc = math.hypot(u - u0, av - self.corner_m)  # nearest arc point is its endpoint
        distance = min(d_segment, d_arc)
        if distance == 0.0:
            return 0.0
        return -distance if self.is_inside(u, v) else distance


@dataclass(frozen=True, slots=True)
class ShotZoneEstimate:
    """Probabilistic long-range classification of a shot location."""

    signed_distance_m: float
    p_long_range: float
    foot_on_line: bool
    needs_review: bool


def classify_shot_location(
    line: LongRangeLine, u: float, v: float, sigma_m: float
) -> ShotZoneEstimate:
    """Probability that the shooter's foot was beyond the line, given isotropic Gaussian error.

    Uses the local linearisation of the line around the nearest boundary point, so
    ``P(beyond) = Phi(d / sigma)``. The approximation is exact for straight sections and accurate
    on the arc while ``sigma`` is small relative to the radius (sigma ≤ 0.5 m vs R ≥ 6.6 m).
    """
    if sigma_m < 0 or not math.isfinite(sigma_m):
        raise ValueError("sigma_m must be a finite, non-negative standard deviation")
    d = line.signed_distance_m(u, v)
    p = (1.0 if d > 0 else 0.0) if sigma_m == 0.0 else float(norm.cdf(d / sigma_m))
    near_line = abs(d) < FOOT_ON_LINE_BAND_M
    return ShotZoneEstimate(
        signed_distance_m=d,
        p_long_range=p,
        foot_on_line=near_line,
        needs_review=near_line or abs(d) < REVIEW_SIGMAS * sigma_m,
    )


def to_basket_local(
    x_m: float,
    y_m: float,
    court_length_m: float,
    attacking_positive_x: bool,
    basket_from_endline_m: float,
) -> tuple[float, float]:
    """Convert centre-origin court coordinates to basket-local ``(u, v)``.

    ``x`` runs along the court length with 0 at centre court; the attacked basket sits at
    ``x = ±(L/2 - b)``. ``u`` grows towards midcourt.
    """
    basket_x = court_length_m / 2 - basket_from_endline_m
    if attacking_positive_x:
        return basket_x - x_m, y_m
    return x_m + basket_x, -y_m
