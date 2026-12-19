"""KLEIOLY game report: shots from auto events or a scorer log, rendered as one HTML file."""

from kleioly_report.model import (
    Game,
    ReportInputError,
    Shot,
    box,
    load,
    shooters,
    team_keys,
    windows,
)
from kleioly_report.render import render

__all__ = [
    "Game",
    "ReportInputError",
    "Shot",
    "box",
    "load",
    "render",
    "shooters",
    "team_keys",
    "windows",
]
