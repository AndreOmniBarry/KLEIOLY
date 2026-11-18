# ADR-0017: Certification is computed, never set by hand

- Status: Proposed · Date: 2026-11-18

## Decision
CertificationState rows are written only by the evaluation harness from gate reports (doc 08). The key includes
identity_regime and mode. The UI reads the state at render time; each event also stores the state at write time.

## Consequences
Widening coverage requires data, never configuration. Demotions happen automatically from monitoring.
