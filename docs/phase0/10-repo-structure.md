# 10 · Repo structure, tooling and CI

A monorepo, so that one person sees everything, gets atomic changes across schema, pipeline and UI, and runs one CI.

```
kleioly/
├── README.md · CLAUDE.md · LICENSE (proprietary, TBD)
├── docs/
│   ├── phase0/            # this package
│   ├── adr/               # architecture decision records
│   ├── legal/             # consent and notice templates (counsel-reviewed versions only in production)
│   ├── schemas/           # JSON Schemas (event, segment manifest, rule-set)
│   ├── annotation/        # labelling guidelines (Phase 1)
│   ├── model-cards/       # one per component release (Phase 1+)
│   ├── metrics/           # formula documentation per analytics metric (Phase 3)
│   └── runbooks/          # operations: deploy, rollback, incident, data deletion, consent revocation
├── apps/
│   ├── capture-ios/       # Swift, AVFoundation, Core ML: capture, calibration wizard, ring buffer, SRT
│   ├── capture-android/   # Kotlin, CameraX (after M3)
│   └── web/               # TypeScript: bench PWA, post-game review, analyst, Passport
├── services/
│   ├── api/               # FastAPI: auth, tenancy, query DSL, exports, WebSocket
│   ├── ingest/            # MediaMTX config + segmenter + resumable upload endpoint
│   └── workers/           # perception worker, post-game refinement, clip cutter
├── packages/              # Python libraries (typed, unit-tested, no I/O at the core)
│   ├── kleioly_schema/    # pydantic models generated from/validated against docs/schemas
│   ├── kleioly_rules/     # rule-sets (FIBA/NCAA/NBA/3x3) as versioned data + game-state machine
│   ├── kleioly_vision/    # detection, tracking, re-ID, numbers, ball, pose, calibration wrappers
│   ├── kleioly_events/    # event detectors + engine
│   ├── kleioly_identity/  # participant stitching, binding, swap risk
│   ├── kleioly_analytics/ # metrics with documented formulas, shrinkage, CIs
│   └── kleioly_query/     # typed query DSL + SQL compiler + NL front end
├── ml/
│   ├── pipelines/         # DVC stages: dataset build (consent-filtered), train, export
│   ├── configs/
│   └── synthetic/         # court renders, ball trajectories
├── eval/
│   ├── harness/           # matching, metrics, bootstrap CIs, slicing, gate reports
│   ├── thresholds/        # pre-registered YAML per release unit
│   └── fixtures/          # small, consented, shareable smoke set
├── infra/                 # OpenTofu modules per residency zone; container definitions
└── .github/workflows/     # CI
```

## Tooling (boring on purpose)

| Concern | Choice |
|---|---|
| Python | 3.12, **uv** (lock file), ruff (lint + format), mypy --strict on packages, pytest + hypothesis |
| ML | PyTorch, ONNX export, TensorRT on GPU workers, Core ML on device; DVC + MLflow |
| Web | TypeScript strict, React + Vite, Playwright for E2E, axe-core accessibility checks |
| iOS | Swift 6, SwiftUI, XCTest; SwiftLint |
| Database | Postgres 16+ with migrations (Alembic); row-level security per org |
| Infra | OpenTofu, one container runtime, managed Postgres and object storage |
| Observability | OpenTelemetry → managed backend |

## CI (GitHub Actions)

| Job | When | Gate |
|---|---|---|
| lint + format | every push | ruff, eslint, swiftlint |
| types | every push | mypy --strict, tsc --noEmit |
| unit | every push | pytest (≥ 90% line coverage on `packages/` core logic), vitest |
| license scan | every push | blocks AGPL/GPL/NC in deps and in the model/dataset registry |
| schema compatibility | every push | event schema changes must be backward compatible or bump the major version |
| integration | every PR | docker compose: Postgres + API + worker on fixture video; projection rebuild test |
| eval smoke | every PR touching vision/events | harness on fixtures; must not regress fixture metrics |
| eval full | release candidates (manual dispatch, GPU runner) | frozen test set + gates; produces the gate report |
| iOS build + tests | PRs touching apps/capture-ios (macOS runner) | |
