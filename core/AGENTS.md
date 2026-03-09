# Core Layer Guide

## Scope
- Own domain models, enums, repository contracts, and app settings.
- Keep `core/` free from external API details and rendering logic.

## Rules
- New features should start with domain models/interfaces here when they affect system shape.
- Keep models explicit and typed; avoid leaking infrastructure concerns into `core/`.
