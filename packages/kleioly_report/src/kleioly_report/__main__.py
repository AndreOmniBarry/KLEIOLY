"""CLI: ``python -m kleioly_report INPUT.json OUT.html [--title T] [--subtitle S]``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from kleioly_report.model import ReportInputError, load
from kleioly_report.render import render


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build a game report from events or a scorer log.")
    ap.add_argument("input", help="events.json from the pipeline, or a scorer log")
    ap.add_argument("output", help="HTML file to write")
    ap.add_argument("--title", default="Game report")
    ap.add_argument("--subtitle", default="")
    args = ap.parse_args(argv)
    try:
        with open(args.input) as fh:
            game = load(json.load(fh))
        with open(args.output, "w") as fh:
            fh.write(render(game, args.title, args.subtitle))
    except (OSError, json.JSONDecodeError, ReportInputError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {args.output}: {len(game.shots)} shots")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
