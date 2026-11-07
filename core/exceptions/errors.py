"""Domain exceptions for the market pipeline."""


class NotFoundError(Exception):
    """Resource not found."""


class AlreadyExistsError(Exception):
    """Resource already exists."""


class ValidationError(Exception):
    """Input validation failure."""


class ExternalAPIError(Exception):
    """External service / API error."""


class UnknownAssetError(KeyError):
    """A symbol the asset registry (``core/market/assets.py``) does not know.

    Raised before any provider, newspaper or crowd code runs, so a typo in a symbol
    fails at once with the registration hint instead of a silent empty day.
    """

    def __init__(self, symbol: str, known: list[str]) -> None:
        self.symbol = symbol
        self.known = known
        super().__init__(
            f"unknown asset {symbol!r}; registered: {', '.join(known)}. "
            f"Register it with: python main.py assets-register --symbol {symbol}"
        )

    def __str__(self) -> str:  # KeyError would repr() the message
        return self.args[0]
