"""Errors Kirke raises on purpose."""


class DeskError(Exception):
    """Base of every error Kirke raises itself."""


class ExternalAPIError(DeskError):
    """An outside service failed or refused."""


class MissingKeyError(DeskError):
    """A source needs an API key that is not set."""

    def __init__(self, name: str) -> None:
        super().__init__(f"{name} is not set, so this source is unavailable")


class QueueRuleError(DeskError):
    """An intake rule said no (one open question per email, unknown run, wrong status)."""


class RenderError(DeskError):
    """A page or its PDF could not be made."""


class BudgetExceeded(DeskError):
    """A run reached its spending cap or its search budget."""
