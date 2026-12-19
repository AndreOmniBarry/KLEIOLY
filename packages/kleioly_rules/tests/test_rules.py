from __future__ import annotations

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from kleioly_rules import (
    FreeThrowAward,
    LongRangeLine,
    RuleSet,
    VerificationStatus,
    classify_shot_location,
    load,
    penalty_for_common_foul,
    team_foul_bucket,
    to_basket_local,
)
from kleioly_schema import RuleSetId

ALL = list(RuleSetId)
FIBA_LINE = LongRangeLine(radius_m=6.75, corner_m=6.60, basket_from_endline_m=1.575)


@pytest.mark.parametrize("rid", ALL)
def test_every_rule_set_loads_and_cites_sources(rid: RuleSetId) -> None:
    rs = load(rid)
    assert rs.id is rid
    statuses = rs.statuses()
    assert statuses, "rule-set exposes its verification statuses"
    # Nothing is 'official' until a rulebook has been read and cited (data/SOURCES.md).
    assert VerificationStatus.OFFICIAL not in statuses.values()


def test_claimed_values_must_cite_a_source() -> None:
    raw = load(RuleSetId.FIBA).model_dump()
    raw["court"]["length_m"] = {"value": 28.0, "status": "secondary", "source": None}
    with pytest.raises(ValidationError, match="cite a source"):
        RuleSet.model_validate(raw)


def test_inconsistent_court_geometry_rejected() -> None:
    raw = load(RuleSetId.FIBA).model_dump()
    raw["court"]["three_point_corner_distance_m"]["value"] = 7.0  # beyond the arc radius
    with pytest.raises(ValidationError):
        RuleSet.model_validate(raw)


def test_strongest_claim_is_the_weakest_dependency() -> None:
    rs = load(RuleSetId.FIBA)
    assert rs.strongest_claim("court.three_point_arc_radius_m") is VerificationStatus.SECONDARY
    assert (
        rs.strongest_claim("court.three_point_arc_radius_m", "court.basket_center_from_endline_m")
        is VerificationStatus.UNVERIFIED
    )
    with pytest.raises(KeyError):
        rs.strongest_claim("court.does_not_exist")


def test_3x3_scores_one_and_two() -> None:
    rs = load(RuleSetId.FIBA_3X3)
    assert (rs.scoring.inside_arc_points.value, rs.scoring.outside_arc_points.value) == (1, 2)
    assert rs.clock.score_limit is not None
    assert rs.clock.score_limit.value == 21


# --- geometry --------------------------------------------------------------------------------


def test_break_point_matches_pythagoras() -> None:
    assert FIBA_LINE.break_u_m == pytest.approx(math.sqrt(6.75**2 - 6.60**2))


@pytest.mark.parametrize(
    ("u", "v", "expected"),
    [
        (7.75, 0.0, 1.0),  # top of the key, 1 m beyond the arc
        (5.75, 0.0, -1.0),  # 1 m inside the arc
        (0.0, 7.10, 0.5),  # right corner, 0.5 m beyond the straight segment
        (0.0, -6.10, -0.5),  # left corner, 0.5 m inside
        (6.75, 0.0, 0.0),  # exactly on the arc
    ],
)
def test_signed_distance_known_points(u: float, v: float, expected: float) -> None:
    assert FIBA_LINE.signed_distance_m(u, v) == pytest.approx(expected, abs=1e-9)


def test_point_on_the_line_is_two_points() -> None:
    assert FIBA_LINE.is_inside(6.75, 0.0) is False  # boundary itself: decided by review, see doc
    est = classify_shot_location(FIBA_LINE, 6.75, 0.0, sigma_m=0.2)
    assert est.foot_on_line
    assert est.needs_review
    assert est.p_long_range == pytest.approx(0.5)


@given(
    u=st.floats(min_value=-1.5, max_value=12.0, allow_nan=False),
    v=st.floats(min_value=-7.4, max_value=7.4, allow_nan=False),
)
def test_sign_agrees_with_membership(u: float, v: float) -> None:
    d = FIBA_LINE.signed_distance_m(u, v)
    if d < 0:
        assert FIBA_LINE.is_inside(u, v)
    elif d > 0:
        assert not FIBA_LINE.is_inside(u, v)


@given(
    u=st.floats(min_value=-1.5, max_value=12.0, allow_nan=False),
    v=st.floats(min_value=-7.4, max_value=7.4, allow_nan=False),
    du=st.floats(min_value=-0.05, max_value=0.05, allow_nan=False),
    dv=st.floats(min_value=-0.05, max_value=0.05, allow_nan=False),
)
def test_distance_is_1_lipschitz(u: float, v: float, du: float, dv: float) -> None:
    a = FIBA_LINE.signed_distance_m(u, v)
    b = FIBA_LINE.signed_distance_m(u + du, v + dv)
    assert abs(a - b) <= math.hypot(du, dv) + 1e-9


def test_probability_is_phi_of_d_over_sigma() -> None:
    est = classify_shot_location(FIBA_LINE, 7.15, 0.0, sigma_m=0.2)  # 0.4 m beyond = 2 sigma
    assert est.p_long_range == pytest.approx(0.9772498680518208)
    assert not est.needs_review  # exactly 2 sigma is outside the review band
    assert not est.foot_on_line


def test_uncertain_location_goes_to_review_even_away_from_line() -> None:
    est = classify_shot_location(FIBA_LINE, 7.15, 0.0, sigma_m=0.5)
    assert est.needs_review
    assert not est.foot_on_line


def test_negative_sigma_rejected() -> None:
    with pytest.raises(ValueError, match="sigma"):
        classify_shot_location(FIBA_LINE, 7.0, 0.0, sigma_m=-0.1)


def test_basket_local_transform_both_directions() -> None:
    # FIBA court 28 m: baskets at x = ±(14 - 1.575) = ±12.425.
    assert to_basket_local(12.425, 0.0, 28.0, True, 1.575) == pytest.approx((0.0, 0.0))
    assert to_basket_local(5.675, 2.0, 28.0, True, 1.575) == pytest.approx((6.75, 2.0))
    assert to_basket_local(-5.675, 2.0, 28.0, False, 1.575) == pytest.approx((6.75, -2.0))


# --- fouls -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rid", "fouls", "expected"),
    [
        (RuleSetId.FIBA, 4, FreeThrowAward.NONE),
        (RuleSetId.FIBA, 5, FreeThrowAward.TWO),
        (RuleSetId.NBA, 4, FreeThrowAward.NONE),
        (RuleSetId.NBA, 5, FreeThrowAward.TWO),
        (RuleSetId.NCAA_M, 6, FreeThrowAward.NONE),
        (RuleSetId.NCAA_M, 7, FreeThrowAward.ONE_AND_ONE),
        (RuleSetId.NCAA_M, 9, FreeThrowAward.ONE_AND_ONE),
        (RuleSetId.NCAA_M, 10, FreeThrowAward.TWO),
        (RuleSetId.NCAA_W, 5, FreeThrowAward.TWO),
        (RuleSetId.FIBA_3X3, 6, FreeThrowAward.NONE),
        (RuleSetId.FIBA_3X3, 7, FreeThrowAward.TWO),
        (RuleSetId.FIBA_3X3, 10, FreeThrowAward.TWO_PLUS_POSSESSION),
    ],
)
def test_penalty_thresholds(rid: RuleSetId, fouls: int, expected: FreeThrowAward) -> None:
    assert penalty_for_common_foul(load(rid), team_fouls_in_window=fouls).award is expected


def test_nba_last_two_minutes_rule() -> None:
    nba = load(RuleSetId.NBA)
    early = penalty_for_common_foul(nba, team_fouls_in_window=3, fouls_in_last_two_minutes=1)
    late = penalty_for_common_foul(nba, team_fouls_in_window=3, fouls_in_last_two_minutes=2)
    assert early.award is FreeThrowAward.NONE
    assert late.award is FreeThrowAward.TWO


def test_ncaa_team_control_fouls_never_award_bonus() -> None:
    d = penalty_for_common_foul(
        load(RuleSetId.NCAA_M), team_fouls_in_window=12, is_team_control_foul=True
    )
    assert d.award is FreeThrowAward.NONE


def test_penalty_claim_reflects_unverified_overtime_rule() -> None:
    d = penalty_for_common_foul(load(RuleSetId.FIBA), team_fouls_in_window=5)
    assert d.claim is VerificationStatus.UNVERIFIED  # FIBA overtime counting not yet sourced


@pytest.mark.parametrize(
    ("rid", "period", "bucket"),
    [
        (RuleSetId.FIBA, 1, 0),
        (RuleSetId.FIBA, 4, 3),
        (RuleSetId.FIBA, 5, 3),  # overtime continues the 4th quarter
        (RuleSetId.NCAA_M, 1, 0),
        (RuleSetId.NCAA_M, 2, 1),
        (RuleSetId.NCAA_M, 3, 1),  # second-half fouls carry into overtime
        (RuleSetId.NBA, 5, 4),  # NBA overtime counted on its own (unverified, see data)
        (RuleSetId.FIBA_3X3, 2, 0),
    ],
)
def test_team_foul_buckets(rid: RuleSetId, period: int, bucket: int) -> None:
    assert team_foul_bucket(load(rid), period) == bucket


def test_team_fouls_must_include_current_foul() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        penalty_for_common_foul(load(RuleSetId.FIBA), team_fouls_in_window=0)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("key_width_m", 20.0, "key must be narrower"),
        ("free_throw_line_from_endline_m", 40.0, "free-throw line must lie on the court"),
    ],
)
def test_calibration_landmark_values_checked(field: str, value: float, message: str) -> None:
    raw = load(RuleSetId.FIBA).model_dump()
    raw["court"][field]["value"] = value
    with pytest.raises(ValidationError, match=message):
        RuleSet.model_validate(raw)
