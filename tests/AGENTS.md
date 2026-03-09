# Test Guide

## Style
- Prefer async pytest functions.
- For integration-sensitive flows, prefer real-data tests over deep mocking.
- Keep tests function-based; avoid class-based test organization.

## Coverage
- Put report end-to-end checks under `tests/service_tests/`.
- Use existing shared fixtures from `tests/conftest.py` where possible.
- Generate artifacts in `tmp_path` for tests; reserve `outputs/` for manual runs.
