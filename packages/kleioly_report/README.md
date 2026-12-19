# kleioly_report

Builds a one-file HTML game report from the pipeline's events (auto, labelled uncertified) or from a
scorer log. The report shows each team's FG% with makes and shots, free throws, every shot on a
timeline, shooting by 5-minute stretch, and named shooters when the scorer typed them.

```bash
uv run python -m kleioly_report events.json report.html --title "White vs Black" --subtitle "Rec centre, 18 Dec"
```

The report shows no points until the camera is calibrated, because it can't yet tell 2s from 3s.
Percentages use `kleioly_analytics.box`, the same formulas as everywhere else in the repo.
