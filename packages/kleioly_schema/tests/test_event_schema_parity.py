"""The Python Event model and docs/schemas/event.v1.schema.json must agree."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any
from uuid import uuid4

import jsonschema
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from kleioly_schema import Event, EventType, IdentityRegime, RuleSetId

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "docs" / "schemas" / "event.v1.schema.json"
SCHEMA: dict[str, Any] = json.loads(SCHEMA_PATH.read_text())
VALIDATOR = jsonschema.Draft202012Validator(
    SCHEMA, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER
)


def auto_shot() -> dict[str, Any]:
    participant = str(uuid4())
    return {
        "event_id": str(uuid4()),
        "game_id": str(uuid4()),
        "seq": 41,
        "event_type": "shot_attempt",
        "outcome": {"made": True, "points": 3, "shot_type": "3pt"},
        "participant_id": participant,
        "team_side": "A",
        "game_time": {"period": 2, "clock_ms": 312_400, "shot_clock_ms": 4_100},
        "wall_time": {
            "capture_ts": "2026-12-14T18:03:11.250000Z",
            "session_id": str(uuid4()),
            "frame_index": 90_211,
        },
        "court_xy": {"x_m": 7.1, "y_m": 5.2, "sigma_m": 0.31},
        "confidence": {"overall": 0.91, "detection": 0.99, "outcome": 0.98, "attribution": 0.93},
        "source": "auto",
        "status": "pending",
        "actor": {"kind": "model", "id": "release-2026-12-01"},
        "model_versions": {"detector": "rfdetr-s-ft-0.3.0", "event_engine": "0.1.0"},
        "rule_set": {"id": "fiba", "version": "2024.1"},
        "identity_regime": "colour_only",
        "certification": "uncertified",
        "video_ref": {"segment_seq_range": [1500, 1503]},
    }


def json_valid(doc: dict[str, Any]) -> bool:
    return VALIDATOR.is_valid(doc)


def model_valid(doc: dict[str, Any]) -> bool:
    try:
        Event.model_validate(doc)
    except ValidationError:
        return False
    return True


def test_schema_itself_is_valid_draft_2020_12() -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


def test_reference_event_is_valid_in_both() -> None:
    doc = auto_shot()
    assert json_valid(doc)
    assert model_valid(doc)


def test_round_trip_output_is_schema_valid() -> None:
    event = Event.model_validate(auto_shot())
    assert json_valid(event.to_json_dict())
    assert Event.model_validate(event.to_json_dict()) == event


def test_enums_match_schema() -> None:
    props = SCHEMA["properties"]
    assert {e.value for e in EventType} == set(props["event_type"]["enum"])
    assert {e.value for e in IdentityRegime} == set(props["identity_regime"]["enum"])
    assert {e.value for e in RuleSetId} == set(props["rule_set"]["properties"]["id"]["enum"])


def test_required_fields_match_schema() -> None:
    required_in_model = {name for name, field in Event.model_fields.items() if field.is_required()}
    assert required_in_model == set(SCHEMA["required"])


INVALID_MUTATIONS: list[tuple[str, Any]] = [
    ("seq", -1),
    ("event_type", "dunk_contest"),
    ("identity_regime", "faces"),
    ("source", "guess"),
    ("unexpected_field", 1),
]


@pytest.mark.parametrize(("field", "value"), INVALID_MUTATIONS)
def test_invalid_top_level_values_rejected_by_both(field: str, value: Any) -> None:
    doc = auto_shot()
    doc[field] = value
    assert not json_valid(doc)
    assert not model_valid(doc)


@pytest.mark.parametrize("missing", ["model_versions", "video_ref"])
def test_auto_events_need_provenance_in_both(missing: str) -> None:
    doc = auto_shot()
    del doc[missing]
    assert not json_valid(doc)
    assert not model_valid(doc)


def test_corrected_event_needs_supersedes_in_both() -> None:
    doc = auto_shot()
    doc["source"] = "corrected"
    assert not json_valid(doc)
    assert not model_valid(doc)
    doc["supersedes"] = str(uuid4())
    assert json_valid(doc)
    assert model_valid(doc)


def test_player_requires_participant_in_both() -> None:
    doc = auto_shot()
    del doc["participant_id"]
    doc["player_id"] = str(uuid4())
    assert not json_valid(doc)
    assert not model_valid(doc)


def test_semantic_rules_beyond_json_schema() -> None:
    doc = auto_shot()
    doc["source"] = "corrected"
    doc["supersedes"] = doc["event_id"]
    assert json_valid(doc), "JSON Schema cannot express this; the model must catch it"
    assert not model_valid(doc)

    doc = auto_shot()
    doc["video_ref"] = {"segment_seq_range": [10, 3]}
    assert not model_valid(doc)


@settings(max_examples=200)
@given(
    x=st.floats(min_value=-20, max_value=20, allow_nan=False),
    y=st.floats(min_value=-12, max_value=12, allow_nan=False),
    sigma=st.floats(min_value=-1, max_value=3, allow_nan=False),
    conf=st.floats(min_value=-0.5, max_value=1.5, allow_nan=False),
    period=st.integers(min_value=-2, max_value=10),
)
def test_numeric_bounds_agree(x: float, y: float, sigma: float, conf: float, period: int) -> None:
    doc = deepcopy(auto_shot())
    doc["court_xy"] = {"x_m": x, "y_m": y, "sigma_m": sigma}
    doc["confidence"] = {"overall": conf}
    doc["game_time"]["period"] = period
    assert json_valid(doc) == model_valid(doc)
