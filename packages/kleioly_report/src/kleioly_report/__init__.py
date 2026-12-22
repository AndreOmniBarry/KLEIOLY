"""KLEIOLY game report: shots from auto events or a scorer log, rendered as one HTML file."""

from kleioly_report.model import (
    Game,
    Other,
    ReportInputError,
    Shot,
    box,
    load,
    other_counts,
    points_known,
    shooters,
    team_keys,
    windows,
)
from kleioly_report.render import render

__all__ = [
    "Game",
    "Other",
    "ReportInputError",
    "Shot",
    "box",
    "load",
    "other_counts",
    "points_known",
    "render",
    "shooters",
    "team_keys",
    "windows",
]
