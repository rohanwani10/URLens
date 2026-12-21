"""Stable, typed entry points for the offline parser."""

from dataclasses import dataclass, fields
from typing import Literal, TypedDict, cast

from .core import Record, _parse


class Components(TypedDict):
    scheme: str
    username: str
    password: str
    hostname: str | None
    port: str
    pathname: str
    query: str | None
    fragment: str | None
    opaque: bool


class ErrorInfo(TypedDict):
    code: str
    source: Literal["input", "base"]
    position: int
    state: str


class Parsed(TypedDict):
    ok: Literal[True]
    href: str
    origin: str
    searchParams: str
    record: Components
    trace: list[str]


class Rejected(TypedDict):
    ok: Literal[False]
    error: ErrorInfo
    trace: list[str]


ParseResult = Parsed | Rejected


class URLParseError(ValueError):
    def __init__(self, result: Rejected):
        error = result["error"]
        self.code = error["code"]
        self.source = error["source"]
        self.state = error["state"]
        self.position = error["position"]
        self.trace = tuple(result["trace"])
        super().__init__(f"{self.source}/{self.state}: {self.code}")


def parse(value: str, base: str | None = None) -> ParseResult:
    """Return a tagged result with parser trace, including for invalid inputs."""
    return cast(ParseResult, _parse(value, base))


def validate(value: str, base: str | None = None) -> bool:
    """Check parseability only. This does not authorize a network request."""
    return parse(value, base)["ok"]


@dataclass(frozen=True, slots=True, init=False, repr=False)
class URL:
    """An immutable parsed URL. Raises URLParseError on invalid input."""

    href: str
    origin: str
    scheme: str
    username: str
    password: str
    hostname: str | None
    port: str
    pathname: str
    query: str | None
    fragment: str | None
    opaque: bool
    search_params: str

    def __init__(self, value: str, base: str | None = None):
        self._initialize(parse(value, base))

    def _initialize(self, result: ParseResult) -> None:
        if not result["ok"]:
            raise URLParseError(result)
        parts = {
            **result["record"],
            "href": result["href"],
            "origin": result["origin"],
            "search_params": result["searchParams"],
        }
        for field in fields(self):
            object.__setattr__(self, field.name, parts[field.name])

    def __str__(self) -> str:
        return self.href

    def __repr__(self) -> str:
        return f"URL(origin={self.origin!r})"

    def resolve(self, reference: str) -> "URL":
        # Percent encoding can make a valid base longer than the raw input limit.
        parent = Record(**{f.name: getattr(self, f.name) for f in fields(Record)})
        resolved = object.__new__(URL)
        resolved._initialize(cast(ParseResult, _parse(reference, None, parent)))
        return resolved
