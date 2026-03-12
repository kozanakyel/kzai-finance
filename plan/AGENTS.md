# Plan Guide

## Scope
Store implementation plans as Markdown. Plans are pre-implementation artifacts — written before coding begins, not after.

## File Naming
Use descriptive names: `phase_N_description.md` or `feature-name-plan.md`.
Example: `btcusdt-daily-financial-report-system.md`

## Format
- Prefer concise sections with a **Context** block explaining the motivation.
- Use Mermaid diagrams when architecture or flow matters.
- Keep plans decision-complete: list target files, reusable utilities, and verification steps.
- Include only the recommended approach — not all alternatives considered.

## Rules
1. Plans live here only; never check in plans as comments inside source files.
2. A plan is done when it can be implemented without guessing intent or asking clarifying questions.
3. Reference existing functions and file paths — do not describe code that needs to be found first.
