# ADR-0020: One web app (PWA) for bench, review, analyst and Passport

- Status: Proposed · Date: 2026-11-18

## Options
1. Native iPad app for the bench + web for the rest.
2. One TypeScript PWA (offline-capable, installable).

## Decision
Option 2. One codebase serves any tablet. The bench view works offline using a local event queue that syncs as
events (idempotent by client-generated UUIDv7). Accessibility: WCAG 2.2 AA, large tap targets for courtside use.
i18n from day one (English first; French and Spanish candidates).

## Consequences
Camera capture stays native (ADR-0002); the tablet never captures video.
