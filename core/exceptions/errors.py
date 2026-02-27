"""Domain exceptions for the market pipeline."""


class NotFoundError(Exception):
    """Resource not found."""


class AlreadyExistsError(Exception):
    """Resource already exists."""


class ValidationError(Exception):
    """Input validation failure."""


class ExternalAPIError(Exception):
    """External service / API error."""
