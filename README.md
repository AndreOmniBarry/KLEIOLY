# KLEIOLY (working name)

Basketball game intelligence from a phone camera. The system watches a game, attributes every event to a
player (who did what, when, where, and how confident it is), stores it as an immutable event log, and
serves live and post-game analytics to coaches, scouts, athletes and sports scientists.

## Status: Phase 0 (design and research). No product code yet.

Phase 0 is documentation only. Product code starts after the Phase 0 package is reviewed and approved.

| # | Deliverable | File |
|---|---|---|
| 0 | Mission restatement, three hardest risks, clarifying questions, working assumptions | [docs/phase0/00-mission-risks-questions.md](docs/phase0/00-mission-risks-questions.md) |
| 1 | Research brief and license/risk table | [docs/phase0/01-research-brief.md](docs/phase0/01-research-brief.md) |
| 2 | Architecture and diagrams | [docs/phase0/02-architecture.md](docs/phase0/02-architecture.md) |
| 3 | Data model and event schema | [docs/phase0/03-data-model-and-event-schema.md](docs/phase0/03-data-model-and-event-schema.md), [docs/schemas/](docs/schemas/) |
| 4 | Identity without jersey numbers (scrimmages, colour-vs-colour, shirts vs skins) | [docs/phase0/04-identity-regimes.md](docs/phase0/04-identity-regimes.md) |
| 5 | Latency and cost budgets | [docs/phase0/05-latency-and-cost-budgets.md](docs/phase0/05-latency-and-cost-budgets.md) |
| 6 | Data Access Strategy | [docs/phase0/06-data-access-strategy.md](docs/phase0/06-data-access-strategy.md), [docs/legal/](docs/legal/) |
| 7 | Training and Release Gate | [docs/phase0/07-training-and-release-gate.md](docs/phase0/07-training-and-release-gate.md) |
| 8 | Certification model and thresholds | [docs/phase0/08-certification.md](docs/phase0/08-certification.md) |
| 9 | Risk register and honest feasibility per event type | [docs/phase0/09-risk-register.md](docs/phase0/09-risk-register.md) |
| 10 | Repo structure, tooling, CI | [docs/phase0/10-repo-structure.md](docs/phase0/10-repo-structure.md) |
| 11 | Milestones and first-demo-game proposal | [docs/phase0/11-milestones.md](docs/phase0/11-milestones.md) |
| — | Architecture Decision Records | [docs/adr/](docs/adr/) |

## Ground rules

- No placeholder logic, no fake data in production paths, no unmeasured accuracy claims.
- Accuracy is reported per event type, with confidence intervals, sliced by condition. Never one blended number.
- No stat is shown as automated-and-reliable unless its combination is **Certified** (see doc 8).
- No data is used without documented consent and license.
- Every significant decision is an ADR.
