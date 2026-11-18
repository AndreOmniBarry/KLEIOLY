# Working agreement for AI sessions in this repo

- Project: KLEIOLY, basketball game intelligence from a phone camera. Read README.md first, then docs/phase0/.
- Current phase is recorded in README.md. While it says Phase 0, do not write product code: docs, ADRs, schemas and research only.
- One human owner reviews and decides. Engineering proposals go in as ADRs (docs/adr/, copy 0000-template.md). Never silently change an Accepted ADR: write a new one that supersedes it.
- Licenses: never add a dependency, model weight or dataset without a row in docs/phase0/01-research-brief.md §License table. AGPL, GPL and any non-commercial (NC) license are blocked by default.
- Data: never use footage or labels without a consent/license record (docs/phase0/06-data-access-strategy.md §Data use rule).
- Accuracy claims: only from the evaluation harness on the frozen test set, per event type, with 95% CIs. Never quote a blended number.
- Identity: support numbered, colour-only, shirts-vs-skins and pinnie games (docs/phase0/04-identity-regimes.md). Never use face recognition or skin tone as a signal.
- Do not put model identifiers or personal data in commits or code.
