from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_PATH = Path(__file__).resolve().parents[1] / "check_licenses.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_licenses", _PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_licenses"] = module
    spec.loader.exec_module(module)
    return module


cl = _load()

REGISTER: dict[str, Any] = {
    "allowed_spdx": ["MIT", "Apache-2.0", "BSD-3-Clause"],
    "first_party": ["kleioly-rules"],
    "metadata_exceptions": {"scipy": "bundled runtime with GCC exception"},
    "packages": {
        "good": "MIT",
        "dual": "Apache-2.0 OR MIT",
        "bad": "AGPL-3.0-only",
        "scipy": "BSD-3-Clause",
    },
}


def dist(name: str, declared: str = "MIT") -> dict[str, str]:
    return {"Name": name, "License": declared}


def test_spdx_terms() -> None:
    assert cl.spdx_terms("BSD-3-Clause AND (MIT OR Apache-2.0)") == {
        "BSD-3-Clause",
        "MIT",
        "Apache-2.0",
    }


def test_clean_environment_passes() -> None:
    assert cl.audit([dist("good"), dist("dual"), dist("kleioly-rules", "UNKNOWN")], REGISTER) == []


@pytest.mark.parametrize(
    ("d", "fragment"),
    [
        (dist("unknown"), "not in tools/licenses.yaml"),
        (dist("bad", "AGPL-3.0"), "blocked/unknown terms"),
        (dist("good", "CC BY-NC 4.0 Non-Commercial"), "metadata mentions a blocked license"),
        (dist("good", "GNU General Public License v3"), "metadata mentions a blocked license"),
    ],
)
def test_blocked_cases(d: dict[str, str], fragment: str) -> None:
    problems = cl.audit([d], REGISTER)
    assert any(fragment in p for p in problems)


def test_lgpl_is_not_flagged_as_gpl_but_needs_registration() -> None:
    assert not cl.BLOCKED.search("LGPL-3.0")


def test_reviewed_exception_suppresses_metadata_flag() -> None:
    assert cl.audit([dist("scipy", "BSD; bundles GNU General Public License text")], REGISTER) == []
