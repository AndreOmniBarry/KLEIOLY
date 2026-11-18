# ADR-0016: Statistical rigor: cluster bootstrap CIs, empirical-Bayes shrinkage, pre-registered thresholds

- Status: Proposed · Date: 2026-11-18

## Decision
- Model evaluation: game-level cluster bootstrap 95% CIs; Wilson intervals for sample-size planning; paired
  bootstrap for candidate vs production.
- Player analytics: beta-binomial empirical-Bayes shrinkage for rates (FG%, 3P%, FT%), with the prior fitted per
  cohort (level, rule-set, position where known); credible intervals displayed; cohort percentiles with
  minimum-sample rules. A 4/12 night is shown with its interval and its shrunk estimate.
- Every metric formula is documented in `docs/metrics/` and unit-tested against known published values
  (for example box-score-derived TS%, eFG%, Game Score and PER from public reference games).

## Consequences
The UI needs a consistent way to show uncertainty (interval bars, "small sample" markers). Ranking defaults to
shrunk estimates.
