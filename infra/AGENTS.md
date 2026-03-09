# Infra Layer Guide

## Scope
- Own DB persistence, external API clients, logging, report rendering, and file artifacts.

## Rules
- Keep provider-specific behavior isolated here.
- Prefer direct, deterministic adapters over business-heavy logic.
- Binance access in this repo should ignore host proxy env and use a direct session.
