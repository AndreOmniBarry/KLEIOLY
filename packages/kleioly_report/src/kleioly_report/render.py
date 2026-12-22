"""Render a :class:`Game` to one self-contained HTML file (no network needed to open it)."""

from __future__ import annotations

from html import escape

from kleioly_analytics.box import BoxLine, fg_pct, ft_pct
from kleioly_report.model import (
    UNKNOWN_TEAM,
    Game,
    box,
    other_counts,
    points_known,
    shooters,
    team_keys,
    windows,
)

PALETTE = ("#1240e0", "#e0571b", "#0f8a5f", "#8a2be2")

CSS = """
svg.heat{width:84px;min-width:0;height:48px;display:block;--heat:light-dark(#1240e0,#7d97ff)}
.where{text-align:left!important}
:root{color-scheme:light dark;--bg:light-dark(#f4f6fb,#0a0d18);--card:light-dark(#fff,#121829);
--ink:light-dark(#0c1020,#eef1fa);--dim:light-dark(#5a6478,#9aa3b8);--line:light-dark(#dfe4ef,#252d44);
--brand:#1240e0;--made:#0f8a5f;--miss:#c4381c}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Inter,-apple-system,system-ui,sans-serif;overflow-x:clip}
.band{padding:clamp(20px,4vw,44px) max(5vw,16px)}
.top{background:var(--brand);color:#fff}
.top h1{font:700 clamp(30px,6vw,46px)/1.05 system-ui,sans-serif;margin:0 0 8px}
.top p{margin:0;opacity:.9}
.tag{display:inline-block;margin-top:12px;padding:4px 10px;border-radius:999px;background:#ffffff26;font-size:14px}
.inner{max-width:1100px;margin:0 auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card h2{font-size:18px;margin:0 0 10px;display:flex;align-items:center;gap:8px}
.dot{width:12px;height:12px;border-radius:50%;display:inline-block;flex:none}
.big{font:700 44px/1 system-ui,sans-serif}
.sub{color:var(--dim);font-size:14px}
.kv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}
.kv div{border-top:1px solid var(--line);padding-top:6px}
.kv strong{display:block;font-size:20px}
h3{font-size:20px;margin:28px 0 10px}
svg{width:100%;min-width:640px;height:auto;display:block}
.bars{display:grid;gap:6px}
.bar{display:grid;grid-template-columns:auto minmax(0,1fr) auto;white-space:nowrap;gap:10px;align-items:center;font-size:14px}
.track{height:14px;background:var(--line);border-radius:7px;overflow:hidden}
.fill{height:100%;background:var(--made)}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:15px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}
th{color:var(--dim);font-weight:600}
.note{color:var(--dim);font-size:14px;margin-top:24px}
.legend{display:flex;gap:16px;font-size:14px;color:var(--dim);margin:6px 0}
"""


def _pct(v: float | None) -> str:
    return "–" if v is None else f"{v:.0%}"


def _clock(t: float) -> str:
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def _team_name(game: Game, key: str) -> str:
    if key == UNKNOWN_TEAM:
        return "Team not identified"
    return game.teams.get(key) or f"Team {key}"


def _team_card(name: str, colour: str, b: BoxLine, with_points: bool) -> str:
    pts = (
        f'<div><span class="sub">Points</span><strong>{b.points()}</strong></div>'
        f'<div><span class="sub">3-pointers</span><strong>{b.long_m}/{b.long_a}</strong></div>'
        if with_points
        else ""
    )
    return (
        f'<div class="card"><h2><span class="dot" style="background:{colour}"></span>{escape(name)}</h2>'
        f'<div class="big">{_pct(fg_pct(b))}</div><div class="sub">field-goal percentage</div>'
        f'<div class="kv"><div><span class="sub">Made</span><strong>{b.fgm}</strong></div>'
        f'<div><span class="sub">Shots</span><strong>{b.fga}</strong></div>'
        f'<div><span class="sub">Free throws</span><strong>{b.ftm}/{b.fta}</strong></div>{pts}</div></div>'
    )


def _timeline(game: Game, keys: list[str]) -> str:
    end = max((s.t_s for s in game.shots), default=60.0)
    end = max(60.0, end * 1.03)
    w, row, left = 1000, 56, 150
    h = row * len(keys) + 34
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Shot timeline">']
    for i, k in enumerate(keys):
        y = 20 + i * row + row / 2
        colour = PALETTE[i % len(PALETTE)]
        parts.append(
            f'<text x="0" y="{y + 5}" font-size="18" fill="currentColor">'
            f"{escape(_team_name(game, k))[:16]}</text>"
            f'<line x1="{left}" x2="{w}" y1="{y}" y2="{y}" stroke="{colour}" stroke-opacity=".35" stroke-width="2"/>'
        )
        for s in (s for s in game.shots if s.team == k):
            x = left + (w - left) * s.t_s / end
            r = 7 if s.kind == "fg" else 5
            title = (
                f"{_clock(s.t_s)} {'made' if s.made else 'missed'}{' FT' if s.kind == 'ft' else ''}"
            )
            if s.player:
                title += f" · {s.player}"
            fill = "var(--made)" if s.made else "none"
            stroke = "var(--made)" if s.made else "var(--miss)"
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="3">'
                f"<title>{escape(title)}</title></circle>"
            )
    step = 60 if end <= 900 else 300
    t = 0.0
    while t <= end:
        x = left + (w - left) * t / end
        parts.append(
            f'<text x="{x:.1f}" y="{h - 4}" font-size="14" fill="currentColor" opacity=".6" '
            f'text-anchor="middle">{_clock(t)}</text>'
        )
        t += step
    parts.append("</svg>")
    return "".join(parts)


def _windows(game: Game) -> str:
    rows = []
    for start, b in windows(game):
        p = fg_pct(b)
        width = 0 if p is None else round(100 * p)
        rows.append(
            f'<div class="bar"><span>{_clock(start)}–{_clock(start + 300)}</span>'
            f'<div class="track"><div class="fill" style="width:{width}%"></div></div>'
            f"<span>{b.fgm}/{b.fga} · {_pct(p)}</span></div>"
        )
    return '<div class="bars">' + "".join(rows) + "</div>"


def _shooters(game: Game) -> str:
    rows = shooters(game)
    if not rows:
        return ""
    body = "".join(
        f"<tr><td>{escape(p)}</td><td>{escape(_team_name(game, t))}</td>"
        f"<td>{b.fgm}/{b.fga}</td><td>{_pct(fg_pct(b))}</td><td>{b.ftm}/{b.fta} ({_pct(ft_pct(b))})</td></tr>"
        for t, p, b in rows
    )
    return (
        "<h3>Named shooters</h3><div class='scroll'><table><thead><tr><th>Shooter</th><th>Team</th>"
        f"<th>Field goals</th><th>FG%</th><th>Free throws</th></tr></thead><tbody>{body}</tbody></table></div>"
    )


def _others(game: Game, keys: list[str]) -> str:
    if not game.others:
        return ""
    body = ""
    for k in keys:
        c = other_counts(game, k)
        if not any(c.values()):
            continue
        body += (
            f"<tr><td>{escape(_team_name(game, k))}</td><td>{c['reb']} ({c['oreb']} off, {c['dreb']} def)</td>"
            f"<td>{c['ast']}</td><td>{c['stl']}</td><td>{c['tov']}</td><td>{c['pf']}</td></tr>"
        )
    pending = sum(not o.reviewed for o in game.others)
    note = (
        f"{pending} of {len(game.others)} are automatic estimates not yet checked by a person. "
        "They come from who holds the ball, frame by frame, and are less reliable than shots."
        if pending
        else "All logged or checked by a person."
    )
    return (
        "<h3>Rebounds, assists, steals, turnovers, fouls</h3><div class='scroll'><table><thead><tr>"
        "<th>Team</th><th>Rebounds</th><th>Assists</th><th>Steals</th><th>Turnovers</th><th>Fouls</th>"
        f"</tr></thead><tbody>{body}</tbody></table></div><p class='note'>{escape(note)}</p>"
    )


def _heat(grid: tuple[tuple[float, ...], ...]) -> str:
    """Small court with time spent per cell (darker = longer). Rows are drawn far side on top."""
    top = max((v for row in grid for v in row), default=0.0)
    if not grid or top <= 0:
        return ""
    rows, cols = len(grid), len(grid[0])
    cells = "".join(
        f"<rect x='{c}' y='{rows - 1 - r}' width='1' height='1' fill='var(--heat)' "
        f"fill-opacity='{0.08 + 0.92 * v / top:.2f}'/>"
        for r, row in enumerate(grid)
        for c, v in enumerate(row)
        if v > 0
    )
    return (
        f"<svg class='heat' viewBox='0 0 {cols} {rows}' role='img' aria-label='where this player spent time'>"
        f"<rect width='{cols}' height='{rows}' fill='none' stroke='var(--line)' stroke-width='0.15'/>"
        f"<line x1='{cols / 2}' y1='0' x2='{cols / 2}' y2='{rows}' stroke='var(--line)' stroke-width='0.1'/>"
        f"{cells}</svg>"
    )


def _movement(game: Game) -> str:
    if not game.players:
        return ""
    body = "".join(
        f"<tr><td>{escape(p.label)}</td><td class='where'>{_heat(p.heatmap)}</td>"
        f"<td>{p.distance_m:.0f}</td><td>{p.peak_mps * 3.6:.1f}</td><td>{p.sprints}</td>"
        f"<td>{p.seconds / 60:.1f}</td><td>{p.avg_mps * 3.6:.1f}</td>"
        f"<td>{escape(_team_name(game, p.team))}</td></tr>"
        for p in game.players
    )
    return (
        "<h3>Player movement</h3><div class='scroll'><table><thead><tr><th>Player</th>"
        "<th class='where'>Where on court</th><th>Distance (m)</th><th>Top km/h</th><th>Sprints</th>"
        "<th>Minutes seen</th><th>Avg km/h</th><th>Team</th></tr></thead>"
        f"<tbody>{body}</tbody></table></div><p class='note'>"
        "Automatic, not checked by a person. P numbers are tracked players: one person can still "
        "appear as two, and two people can merge after a collision. Distance counts only what the "
        "camera saw (short hidden stretches as a straight line), so it is a lower bound. Needs a fixed, "
        "calibrated camera. Sprints are runs above 18 km/h for 1 s or more, a starting value we will "
        "tune on real games.</p>"
    )


def render(game: Game, title: str = "Game report", subtitle: str = "") -> str:
    keys = team_keys(game) or [UNKNOWN_TEAM]
    with_points = points_known(game)
    total = box(game.shots)
    if game.source == "scorer":
        tag = "Source: courtside scorer log (manual)"
    elif game.certified:
        tag = "Source: KLEIOLY auto · certified"
    else:
        tag = "Source: KLEIOLY auto · uncertified, needs review"
    cards = "".join(
        _team_card(
            _team_name(game, k),
            PALETTE[i % len(PALETTE)],
            box(s for s in game.shots if s.team == k),
            with_points,
        )
        for i, k in enumerate(keys)
    )
    headline = f"{total.fgm} of {total.fga} shots made ({_pct(fg_pct(total))})"
    if with_points:
        headline += f" · {total.points()} points"
    note = (
        "Points use each shot's 2-or-3 estimate from the shooter's feet on a calibrated court; "
        "shots near the line are flagged for review."
        if with_points
        else "Points are not shown: telling 2-pointers from 3-pointers needs a fixed, calibrated camera."
    )
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{escape(title)}</title><style>{CSS}</style></head><body>"
        f"<header class='band top'><div class='inner'><h1>{escape(title)}</h1>"
        f"<p>{escape(subtitle) + ' · ' if subtitle else ''}{escape(headline)}</p>"
        f"<span class='tag'>{escape(tag)}</span></div></header>"
        f"<main class='band'><div class='inner'><div class='grid'>{cards}</div>"
        "<h3>Every shot, in order</h3>"
        "<div class='legend'><span>● made</span><span>○ missed</span><span>small = free throw</span></div>"
        f"<div class='card scroll'>{_timeline(game, keys)}</div>"
        f"<h3>Shooting by 5-minute stretch</h3><div class='card'>{_windows(game)}</div>"
        f"{_shooters(game)}"
        f"{_others(game, keys)}"
        f"{_movement(game)}"
        f"<p class='note'>{escape(note)} Auto results are estimates until reviewed; accuracy figures "
        "come only from the KLEIOLY evaluation harness.</p>"
        "</div></main></body></html>"
    )
