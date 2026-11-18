# ADR-0014: Typed query DSL; the LLM produces DSL, never SQL

- Status: Proposed · Date: 2026-11-18

## Context
Analysts ask things like "Andre, last 5 games, ranked by minutes-adjusted efficiency". Letting an LLM write raw
SQL against production is unsafe (tenancy, injection, cost) and unverifiable.

## Decision
A pydantic-typed DSL (entities, metrics from a registry, filters, time windows, grouping, ranking with explicit
weights, minimum-minutes rules). The LLM, with tool/structured output, maps NL to DSL. The DSL is validated
(schema, permissions, tenancy), and our compiler emits parameterised SQL/DuckDB. The interpreted query is shown
back to the user in plain words before the results. Provider-agnostic interface; Claude is the default.

## Consequences
New metrics need a registry entry (formula, unit tests, docs). The NL layer is evaluated with a test set of
queries → expected DSL.
