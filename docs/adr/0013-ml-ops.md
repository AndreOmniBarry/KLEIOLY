# ADR-0013: DVC for datasets, MLflow for experiments and model registry

- Status: Proposed · Date: 2026-11-18

## Options
1. DVC + MLflow (both Apache, self-hostable).
2. Weights & Biases (SaaS; data leaves our residency zone).
3. Custom.

## Decision
Option 1. The MLflow registry aliases (`production`, `shadow-*`) are the source of truth for deployed versions, and
rollback repoints the alias.

## Consequences
We host the MLflow server ourselves (small). Reproducibility = git SHA + DVC hash + uv.lock + container digest.
