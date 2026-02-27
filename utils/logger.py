"""
Singleton logger for the application.

Backward-compat shim — re-exports from infra.libs.logger which is the
canonical logger location per the Phase 1/2 template structure.
"""
from infra.libs.logger import get_logger, logger  # noqa: F401
