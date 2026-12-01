# Automation Principles

ASSISTAI should increase automation gradually.

## Rule 1 — Automate repeatable work

Prefer scripts and deterministic commands for setup, testing, packaging, and
diagnostics.

## Rule 2 — Validate before privilege

Do as much as possible without root privileges. Privileged operations should
be explicit and preceded by validation.

## Rule 3 — Make automation observable

Every automated action should produce:
- timestamp
- operation
- target
- result
- error information when applicable

## Rule 4 — Make automation reversible

Deployment should have rollback/recovery paths.

## Rule 5 — Preserve human approval boundaries

Increasing autonomy must not remove authorization boundaries for sensitive
operations.

## Rule 6 — Test small increments

Each architectural layer should have a test before the next layer depends on it.
