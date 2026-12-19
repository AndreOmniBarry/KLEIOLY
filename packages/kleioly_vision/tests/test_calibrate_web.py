"""The calibration page embeds court sizes and landmark names; keep them in step with Python."""

import json
import re
from pathlib import Path

import pytest

from kleioly_rules.ruleset import load
from kleioly_vision.court import landmarks

PAGE = Path(__file__).resolve().parents[3] / "apps" / "calibrate-web" / "index.html"
FIELDS = (
    "length_m",
    "width_m",
    "basket_center_from_endline_m",
    "three_point_arc_radius_m",
    "three_point_corner_distance_m",
    "key_width_m",
    "free_throw_line_from_endline_m",
)


def _courts() -> dict[str, dict[str, float]]:
    html = PAGE.read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="courts">\s*(.*?)\s*</script>', html, re.S)
    assert m is not None
    data: dict[str, dict[str, float]] = json.loads(m.group(1))
    return data


@pytest.mark.parametrize("rule_set", ["fiba", "nba", "ncaa_m", "ncaa_w"])
def test_page_court_sizes_match_rules(rule_set: str) -> None:
    court = load(rule_set).court
    page = _courts()[rule_set]
    for field in FIELDS:
        assert page[field] == pytest.approx(getattr(court, field).value), field


def test_page_landmark_names_match_python() -> None:
    html = PAGE.read_text(encoding="utf-8")
    names = set(re.findall(r'out\["([^"]+)"\]', html))
    for template in re.findall(r"out\[`([^`]+)`\]", html):
        for end in ("left", "right"):
            for side in ("near", "far"):
                names.add(template.replace("${end}", end).replace("${side}", side))
    assert names == set(landmarks(load("fiba")))
