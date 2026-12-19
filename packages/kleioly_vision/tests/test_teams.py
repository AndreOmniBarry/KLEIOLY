import numpy as np
import pytest

from kleioly_vision import (
    Reason,
    crop_descriptor,
    split_teams,
    srgb_to_lab,
    track_descriptor,
    word_to_lab,
)

RNG = np.random.default_rng(0)


def _person(shirt: tuple[int, int, int], noise: float = 8.0) -> np.ndarray:
    """100x40 synthetic person: head, shirt (torso band), shorts, floor-coloured legs."""
    img = np.zeros((100, 40, 3), dtype=np.float64)
    img[:18] = (150, 110, 90)  # head region: must not influence the descriptor
    img[18:55] = shirt
    img[55:75] = (40, 40, 160)
    img[75:] = (30, 60, 200)
    img += RNG.normal(0, noise, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def _track(shirt: tuple[int, int, int], n: int = 5) -> np.ndarray:
    return track_descriptor([crop_descriptor(_person(shirt)) for _ in range(n)])


def test_lab_reference_values() -> None:
    white = srgb_to_lab(np.array([255, 255, 255]))
    red = srgb_to_lab(np.array([255, 0, 0]))
    np.testing.assert_allclose(white, [100, 0, 0], atol=0.05)
    np.testing.assert_allclose(red, [53.24, 80.09, 67.20], atol=0.05)
    np.testing.assert_allclose(srgb_to_lab(np.array([1.0, 1.0, 1.0])), white)
    with pytest.raises(ValueError, match="RGB"):
        srgb_to_lab(np.zeros((2, 2)))


def test_descriptor_reads_shirt_not_head_or_legs() -> None:
    d = crop_descriptor(_person((240, 240, 240), noise=0))
    assert d[0] > 90
    assert abs(d[1]) < 2
    assert abs(d[2]) < 2
    with pytest.raises(ValueError, match="empty"):
        crop_descriptor(np.zeros((0, 0, 3), dtype=np.uint8))
    with pytest.raises(ValueError, match="no descriptors"):
        track_descriptor([])


def _game() -> dict[int, np.ndarray]:
    tracks = {i: _track((235, 235, 235)) for i in range(5)}
    tracks.update({10 + i: _track((30, 30, 30)) for i in range(5)})
    return tracks


def test_white_vs_black_split_lighter_is_a_without_words() -> None:
    split = split_teams("colour_only", _game())
    teams = {t: a.team for t, a in split.assignments.items()}
    assert {teams[i] for i in range(5)} == {"A"}
    assert {teams[10 + i] for i in range(5)} == {"B"}
    assert not split.named_from_descriptors
    assert split.separation_de is not None
    assert split.separation_de > 50
    assert all(
        a.reason is Reason.ASSIGNED and a.confidence > 0.5 for a in split.assignments.values()
    )


def test_names_follow_user_colour_words() -> None:
    split = split_teams("numbered", _game(), {"A": "black tops", "B": "White"})
    assert split.named_from_descriptors
    assert split.assignments[0].team == "B"
    assert split.assignments[10].team == "A"
    unparsed = split_teams("numbered", _game(), {"A": "dark", "B": "light"})
    assert not unparsed.named_from_descriptors


def test_referee_ambiguous_and_spectator_outlier() -> None:
    tracks = _game()
    tracks[90] = _track((128, 128, 128))  # grey: between the kits
    tracks[91] = _track((220, 30, 40))  # red: fits neither
    split = split_teams("pinnies", tracks)
    assert split.assignments[90].team is None
    assert split.assignments[91].team is None
    assert {split.assignments[90].reason, split.assignments[91].reason} <= {
        Reason.AMBIGUOUS,
        Reason.OUTLIER,
    }
    assert split.assignments[91].reason is Reason.OUTLIER


def test_policy_refusals_and_limits() -> None:
    skins = split_teams("shirts_skins", _game())
    assert all(
        a.team is None and a.reason is Reason.REGIME_SHIRTS_SKINS
        for a in skins.assignments.values()
    )
    mixed = split_teams("mixed", _game())
    assert all(a.reason is Reason.REGIME_MIXED for a in mixed.assignments.values())
    few = split_teams("colour_only", {1: _track((240, 240, 240)), 2: _track((20, 20, 20))})
    assert all(a.reason is Reason.TOO_FEW_TRACKS for a in few.assignments.values())
    same = split_teams("colour_only", {i: _track((200, 200, 200)) for i in range(6)})
    assert all(a.reason is Reason.NOT_SEPARABLE for a in same.assignments.values())


def test_word_to_lab() -> None:
    assert word_to_lab("Navy-blue bibs") is not None
    assert word_to_lab("dark") is None


def test_shading_within_kits_still_splits() -> None:
    tracks = {i: _track((200 + 10 * i, 200 + 10 * i, 205 + 9 * i)) for i in range(5)}
    tracks.update({10 + i: _track((20 + 10 * i, 22 + 10 * i, 25 + 10 * i)) for i in range(5)})
    split = split_teams("colour_only", tracks, {"A": "white", "B": "black"})
    assert all(split.assignments[i].team == "A" for i in range(5))
    assert all(split.assignments[10 + i].team == "B" for i in range(5))
