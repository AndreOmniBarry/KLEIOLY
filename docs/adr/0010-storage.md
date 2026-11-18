# ADR-0010: Postgres event store + Parquet/DuckDB analytics + object storage; no TSDB yet

- Status: Proposed · Date: 2026-11-18

## Context
We need an immutable event log, rebuildable projections, high-volume tracking data (10–20 M rows/game) and
analytics queries, all operable by one person.

## Options
1. Postgres (events, read models) + Parquet on object storage (tracking, analytics mirror) + DuckDB.
2. A dedicated event store (EventStoreDB/Kurrent) + TimescaleDB + a warehouse.
3. Kafka-based event streaming.

## Decision
Option 1. The event table is insert-only (DB role permissions + trigger), unique on `(game_id, seq)`.
Projectors are idempotent and replayable. Tracking data is written per game as Parquet. TimescaleDB is not
chosen (extra component; parts are under TSL).

## Consequences
Few moving parts. Cross-game tracking analytics run through DuckDB over Parquet. Revisit if concurrent live games
exceed what a single Postgres primary handles (expected in the thousands, far beyond the pilot).
