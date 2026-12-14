# Architecture Decision Records

| ADR | Title | Status |
|---|---|---|
| [0001-record-decisions.md](0001-record-decisions.md) | Record architecture decisions as ADRs | Proposed |
| [0002-monorepo-and-languages.md](0002-monorepo-and-languages.md) | Monorepo; Python for backend/ML, Swift for iOS capture, TypeScript for web | Proposed |
| [0003-edge-cloud-split.md](0003-edge-cloud-split.md) | Edge/cloud split: phone captures and pre-filters, cloud GPU perceives | Proposed |
| [0004-streaming-transport.md](0004-streaming-transport.md) | SRT ingest + segment store-and-forward; 1080p60 main + 4K detail crops | Proposed |
| [0005-detector.md](0005-detector.md) | RF-DETR (Apache sizes only) as the detector family; no Ultralytics | Proposed |
| [0006-tracking.md](0006-tracking.md) | Online tracking-by-detection + offline global stitching | Proposed |
| [0007-identity-model.md](0007-identity-model.md) | Layered identity (track → participant → person), identity regimes, no face recognition | Proposed |
| [0008-jersey-numbers.md](0008-jersey-numbers.md) | Jersey numbers: legibility gate + PARSeq + tracklet Bayesian voting (own implementation) | Proposed |
| [0009-pose.md](0009-pose.md) | RTMPose (MMPose / rtmlib, Apache) for pose, gated to key players | Proposed |
| [0010-storage.md](0010-storage.md) | Postgres event store + Parquet/DuckDB analytics + object storage; no TSDB yet | Proposed |
| [0011-compute-orchestration.md](0011-compute-orchestration.md) | One GPU worker per live game, queue-driven; no Kubernetes initially | Proposed |
| [0012-annotation-tool.md](0012-annotation-tool.md) | CVAT for spatial annotation; the review UI becomes the event-labelling tool | Proposed |
| [0013-ml-ops.md](0013-ml-ops.md) | DVC for datasets, MLflow for experiments and model registry | Proposed |
| [0014-query-dsl-and-nl.md](0014-query-dsl-and-nl.md) | Typed query DSL; the LLM produces DSL, never SQL | Proposed |
| [0015-cloud-and-residency.md](0015-cloud-and-residency.md) | One cloud provider, one region per residency zone | Proposed (pending Q1) |
| [0016-statistical-rigor.md](0016-statistical-rigor.md) | Statistical rigor: cluster bootstrap CIs, empirical-Bayes shrinkage, pre-registered thresholds | Proposed |
| [0017-certification-state-machine.md](0017-certification-state-machine.md) | Certification is computed, never set by hand | Proposed |
| [0018-business-model.md](0018-business-model.md) | Tiered pricing: post-game for grassroots, live for college and above | Proposed (revisit with pilot data) |
| [0019-android.md](0019-android.md) | Android capture after the iOS reference passes M3 | Proposed |
| [0020-web-ui.md](0020-web-ui.md) | One web app (PWA) for bench, review, analyst and Passport | Proposed |
| [0021-free-tier-prototype-path.md](0021-free-tier-prototype-path.md) | Free-tier prototype path until proof of viability | Proposed |
