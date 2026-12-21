"""Security checks on request intent and independent URL interpretations."""

from collections.abc import Mapping

from .adapters import matrix


def context_error(
    method: str, source: str, headers: Mapping[str, str] | None
) -> str | None:
    """Only deliberate GET requests, with no inherited HTTP metadata."""
    if source != "explicit":
        return "implicit-fetch"
    if method != "GET":
        return "method-not-allowed"
    if headers is not None and (not isinstance(headers, Mapping) or headers):
        return "forwarded-headers"
    return None


def ambiguity(url: str, base: str | None, record: dict) -> str | None:
    """Require Node agreement and equivalent Python authority and request target."""
    if (
        "\\" in url
        or any(ord(c) < 32 or ord(c) == 127 for c in url)
        or record["pathname"].startswith("//")
    ):
        return "ambiguous-syntax"
    rows = matrix(url, base)
    if rows["Node"]["delta"] is None:
        return "parser-unavailable"
    if rows["Node"]["delta"]:
        return "parser-disagreement"
    py = rows["Python"]["result"]
    if not py.get("ok"):
        return "parser-disagreement"
    # Python omits empty delimiters, explicit HTTPS 443 and an empty path
    # are equivalent at the transport boundary. Never reparse the sent target.
    if (
        py["scheme"] != record["scheme"]
        or py["hostname"] != record["hostname"]
        or py["port"] not in ("", "443")
        or py["username"]
        or py["password"]
        or (py["pathname"] or "/") != record["pathname"]
        or (py["query"] or "") != (record["query"] or "")
    ):
        return "parser-disagreement"
    return None
