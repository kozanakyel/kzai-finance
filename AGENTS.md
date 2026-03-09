# Repo Guide

## Purpose
- `ai/`: orchestration, prompts, agents, ML, and report-generation logic.
- `core/`: domain models, interfaces, settings, and business contracts.
- `infra/`: external services, DB adapters, report renderers, and IO-heavy integrations.
- `tests/`: async pytest coverage, favoring real-data flows when integrations matter.
- `plan/`: implementation plans and architecture notes.

## Process
- Run the project with the repo venv: `venv\Scripts\python.exe`.
- Keep business rules in `core/`, orchestration in `ai/`, and side effects in `infra/`.
- For new report features, prefer structured domain models first, then render Markdown/PDF from the same source object.
- For Binance access in this repo, use direct local connections and do not add proxy-specific behavior back.
