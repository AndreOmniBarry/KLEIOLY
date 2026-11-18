# ADR-0001: Record architecture decisions as ADRs

- Status: Proposed · Date: 2026-11-18

## Context
One owner reviews and one AI engineer implements, across many sessions. Decisions must survive context loss.

## Options
1. ADRs in the repo (Markdown, numbered, immutable once Accepted).
2. A wiki or issue tracker.
3. No formal record.

## Decision
Option 1. ADRs live in `docs/adr/`, follow `0000-template.md`, and are reviewed in PRs. An Accepted ADR is
never edited for substance; a new ADR supersedes it.

## Consequences
Overhead of about 20 minutes per decision. In return, future sessions (human or AI) can reconstruct why a choice
was made. CLAUDE.md points sessions here.
