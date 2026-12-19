import math

import numpy as np
import pytest

from kleioly_rules.ruleset import load
from kleioly_vision.court import (
    CALIBRATION_FORMAT,
    Calibration,
    CalibrationError,
    fit_homography,
    landmarks,
    locate_shot,
)

FIBA = load("fiba")
W, H = 1920, 1080


def _camera(height: float = 5.0, back: float = 12.0) -> np.ndarray:
    """Court(x, y, 1) -> image homography of a pinhole camera at the near sideline, half court."""
    f, cx, cy = 1100.0, W / 2, H / 2
    k = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]])
    eye = np.array([0.0, -7.5 - back, height])
    target = np.array([0.0, 0.0, 0.0])
    z = (target - eye) / np.linalg.norm(target - eye)
    x = np.cross(z, [0.0, 0.0, 1.0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    r = np.stack([x, y, z])
    t = -r @ eye
    return k @ np.c_[r[:, 0], r[:, 1], t]


def _project(h: np.ndarray, pt: tuple[float, float]) -> tuple[float, float]:
    q = h @ np.array([pt[0], pt[1], 1.0])
    return float(q[0] / q[2]), float(q[1] / q[2])


def _taps(names: list[str], noise_px: float = 0.0, seed: int = 0) -> dict[str, tuple[float, float]]:
    rng = np.random.default_rng(seed)
    h, lm = _camera(), landmarks(FIBA)
    out = {}
    for n in names:
        px, py = _project(h, lm[n])
        out[n] = (px + rng.normal(0, noise_px), py + rng.normal(0, noise_px))
    return out


SIX = [
    "left baseline / near sideline",
    "left baseline / far sideline",
    "right baseline / near sideline",
    "right baseline / far sideline",
    "half-court line / near sideline",
    "right free-throw line / far edge of key",
]


def test_landmarks_follow_rule_set() -> None:
    lm = landmarks(FIBA)
    assert lm["right baseline / far sideline"] == (14.0, 7.5)
    assert lm["left free-throw line / near edge of key"] == pytest.approx((-8.2, -2.45))
    assert lm["right baseline / near corner-three line"] == (14.0, -6.6)
    assert len(lm) == 19


def test_exact_fit_recovers_court_positions() -> None:
    cal = Calibration.fit(_taps(SIX), FIBA, (W, H))
    assert cal.residual_m < 1e-6
    assert cal.n_landmarks == 6
    px = _project(_camera(), (9.1, 3.2))
    x, y = cal.to_court(*px)
    assert (x, y) == pytest.approx((9.1, 3.2), abs=1e-6)
    assert cal.to_image(9.1, 3.2) == pytest.approx(px, abs=1e-4)


def test_noisy_taps_small_residual_and_sigma_grows_with_distance() -> None:
    cal = Calibration.fit(_taps(SIX, noise_px=1.5), FIBA, (W, H))
    assert cal.residual_m < 0.15
    near = cal.sigma_m(*_project(_camera(), (0.0, -6.0)))
    far = cal.sigma_m(*_project(_camera(), (12.0, 7.0)))
    assert far > near > 0


def test_mistapped_landmark_is_rejected_and_named() -> None:
    taps = _taps(SIX)
    bad = "right free-throw line / far edge of key"
    taps[bad] = (taps[bad][0] + 120, taps[bad][1])
    with pytest.raises(CalibrationError, match="check the tap"):
        Calibration.fit(taps, FIBA, (W, H))


def test_input_errors() -> None:
    with pytest.raises(CalibrationError, match="at least 4"):
        fit_homography([(0, 0), (1, 0), (0, 1)], [(0, 0), (1, 0), (0, 1)])
    with pytest.raises(CalibrationError, match="matching"):
        fit_homography([(0, 0)], [(0, 0), (1, 1)])
    with pytest.raises(CalibrationError, match="degenerate"):
        fit_homography([(0, 0), (1, 1), (2, 2), (3, 3)], [(0, 0), (1, 1), (2, 2), (3, 3)])
    with pytest.raises(CalibrationError, match="unknown landmark"):
        Calibration.fit({"top of the rim": (1.0, 2.0)}, FIBA, (W, H))
    with pytest.raises(CalibrationError, match="format"):
        Calibration.from_json({"format": "x"}, FIBA)


def test_crossed_taps_detected() -> None:
    taps = _taps(SIX[:4])
    a, b = "left baseline / far sideline", "right baseline / far sideline"
    taps[a], taps[b] = taps[b], taps[a]  # bow-tie: exact fit, but folds the court over itself
    with pytest.raises(CalibrationError, match="swapped"):
        Calibration.fit(taps, FIBA, (W, H))


def test_from_json_roundtrip() -> None:
    taps = _taps(SIX)
    doc = {
        "format": CALIBRATION_FORMAT,
        "image_size": [W, H],
        "taps": [{"name": n, "px": p[0], "py": p[1]} for n, p in taps.items()],
    }
    cal = Calibration.from_json(doc, FIBA)
    assert cal.image_size == (W, H)


@pytest.mark.parametrize(
    ("court_pt", "expect_three", "review"),
    [
        ((14.0 - 1.575 - 4.0, 0.0), False, False),  # mid-range, straight on
        ((14.0 - 1.575 - 8.5, 0.0), True, False),  # deep three
        ((13.0, -7.2), True, False),  # corner three, near side
        ((14.0 - 1.575 - 6.75, 0.0), None, True),  # on the arc: review
    ],
)
def test_locate_shot_two_or_three(
    court_pt: tuple[float, float], expect_three: bool | None, review: bool
) -> None:
    cal = Calibration.fit(_taps(SIX, noise_px=0.5), FIBA, (W, H))
    loc = locate_shot(cal, _project(_camera(), court_pt), FIBA)
    assert loc.attacking_right
    assert loc.zone.needs_review is review
    if expect_three is True:
        assert loc.zone.p_long_range > 0.95
    elif expect_three is False:
        assert loc.zone.p_long_range < 0.05
    assert math.isfinite(loc.sigma_m)


def test_locate_shot_explicit_direction() -> None:
    cal = Calibration.fit(_taps(SIX), FIBA, (W, H))
    loc = locate_shot(cal, _project(_camera(), (-1.0, 0.0)), FIBA, attacking_right=True)
    assert loc.attacking_right
    assert loc.zone.p_long_range > 0.99
