"""Errors the desk raises on purpose."""


class DeskError(Exception):
    """Base of every error the desk raises itself."""


class ExternalAPIError(DeskError):
    """An outside service failed or refused."""


class MissingKeyError(DeskError):
    """A source needs an API key that is not set."""

    def __init__(self, name: str) -> None:
        super().__init__(f"{name} is not set, so this source is unavailable")


class QueueRuleError(DeskError):
    """An intake rule said no (one open request per email, unknown report, wrong status)."""


class RenderError(DeskError):
    """The report did not fit the template (a page overflowed or the PDF is not 3 pages)."""
