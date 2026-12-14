# Box-score metric formulas

Implemented in `packages/kleioly_analytics/src/kleioly_analytics/box.py`; tests in
`packages/kleioly_analytics/tests/test_analytics.py`. Undefined metrics return `None`, never 0.

"Long" means the long-range shot: 3PT in 5x5, the 2-point arc shot in FIBA 3x3. Scoring values come
from the rule-set, so 5x5 and 3x3 never silently mix scales.

| Metric | Formula | Notes |
|---|---|---|
| PTS | `inside·(FGM − LongM) + outside·LongM + ft·FTM` | 5x5: 2/3/1. 3x3: 1/2/1 |
| FG% | `FGM / FGA` | |
| Long% | `LongM / LongA` | 3P% in 5x5 |
| FT% | `FTM / FTA` | |
| eFG% | `(FGM + w·LongM) / FGA`, `w = outside/inside − 1` | `w = 0.5` (5x5), `1.0` (3x3) |
| TS% | `PTS / (2·(FGA + 0.44·FTA))` | 5x5 only; raises `MetricNotApplicableError` for 3x3 |
| Points per shot attempt | `PTS / (FGA + 0.44·FTA)` | Scale-free; valid for every rule-set |
| Game Score (Hollinger) | `PTS + 0.4 FGM − 0.7 FGA − 0.4 (FTA − FTM) + 0.7 ORB + 0.3 DRB + STL + 0.7 AST + 0.7 BLK − 0.4 PF − TOV` | 5x5 |
| Possessions (estimate) | `FGA + 0.44·FTA − ORB + TOV` | Box-score imports only; KLEIOLY games count possessions exactly from events |
| Per-36 | `value · 36 / MIN` | |
| Per-100 | `value · 100 / POSS` | |

The 0.44 free-throw weight is the NBA-derived convention (Hollinger; Basketball-Reference glossary).
It has not been validated for FIBA, college or grassroots play. Because KLEIOLY logs every
possession, we will estimate the coefficient per level from our own data and record it in a
superseding version of this doc.

## Reference line (hand-verified)

FGM 10, FGA 20, 3PM 4, 3PA 9, FTM 6, FTA 8, ORB 2, DRB 5, AST 7, STL 2, BLK 1, TOV 3, PF 2, MIN 32.

- PTS = 2·6 + 3·4 + 6 = 30
- eFG% = (10 + 0.5·4) / 20 = 0.600
- TS% = 30 / (2·(20 + 3.52)) = 0.6378
- Game Score = 30 + 4 − 14 − 0.8 + 1.4 + 1.5 + 2 + 4.9 + 0.7 − 0.8 − 3 = 25.9
- PTS per 36 = 30·36/32 = 33.75

Tests against published league box scores (for example FIBA and NCAA official game stats) will be
added once those sources can be fetched into fixtures with their licenses recorded.

## Small samples (ADR-0016)

Rates (FG%, 3P%, FT%) are also reported as empirical-Bayes posterior means. A Beta(α, β) prior is
fitted per cohort by maximum likelihood on the beta-binomial marginal. Each estimate comes with a
90% central credible interval and its credibility `n / (n + α + β)`. With a prior of Beta(30, 70), a
4/12 night is reported as 30.4% (credibility 0.11), not 33.3%.
