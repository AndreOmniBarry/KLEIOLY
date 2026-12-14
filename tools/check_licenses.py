"""License gate for installed Python distributions.

Every installed distribution must appear in tools/licenses.yaml with an allowed SPDX expression.
Usage: ``uv run python tools/check_licenses.py``. Exits non-zero, explaining why, if a package is
unregistered, registered with a blocked license, or its declared metadata mentions a blocked
license family without a reviewed exception.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

REGISTER = Path(__file__).with_name("licenses.yaml")
BLOCKED = re.compile(
    r"\bAGPL|Affero|(?<!L)GPL\b|GNU General Public|Non-?Commercial|\bNC\b|SSPL", re.IGNORECASE
)


def spdx_terms(expression: str) -> set[str]:
    """Licence identifiers in an SPDX expression (operators and parentheses removed)."""
    return {t.strip() for t in re.split(r"\s+(?:AND|OR|WITH)\s+|[()]", expression) if t.strip()}


def audit(dists: Iterable[Mapping[str, str]], register: Mapping[str, Any]) -> list[str]:
    """Return a list of problems; empty means the environment passes the gate."""
    allowed = set(register["allowed_spdx"])
    first_party = set(register["first_party"])
    reviewed: dict[str, str] = register["packages"]
    exceptions: dict[str, str] = register.get("metadata_exceptions") or {}
    problems: list[str] = []
    for dist in dists:
        name, declared = dist["Name"], dist["License"]
        if name in first_party:
            continue
        if name not in reviewed:
            problems.append(f"{name}: not in tools/licenses.yaml (declared: {declared[:80]!r})")
            continue
        disallowed = spdx_terms(reviewed[name]) - allowed
        if disallowed:
            problems.append(f"{name}: register lists blocked/unknown terms {sorted(disallowed)}")
        if BLOCKED.search(declared) and name not in exceptions:
            problems.append(f"{name}: metadata mentions a blocked license: {declared[:120]!r}")
    return problems


def installed_distributions() -> list[dict[str, str]]:
    raw = subprocess.run(
        [sys.executable, "-m", "piplicenses", "--format=json", "--with-system"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    result: list[dict[str, str]] = json.loads(raw)
    return result


def main() -> int:
    register = yaml.safe_load(REGISTER.read_text("utf-8"))
    problems = audit(installed_distributions(), register)
    for p in problems:
        print(f"LICENSE GATE: {p}", file=sys.stderr)
    if not problems:
        print("license gate: all installed distributions are registered and allowed")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
