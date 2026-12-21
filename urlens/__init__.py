"""URLens offline URL parser."""

from .public import URL, ParseResult, URLParseError, parse, validate

__all__ = ["URL", "URLParseError", "ParseResult", "parse", "validate"]


def __getattr__(name: str):
    if name == "GuardedClient":
        from .sdk import GuardedClient

        return GuardedClient
    raise AttributeError(name)
