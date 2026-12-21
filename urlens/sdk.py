"""Application entry point. Configure once with trusted dependencies."""

from collections.abc import Mapping
from dataclasses import dataclass

from .guard import Connector, Resolver, enforce


@dataclass(frozen=True, slots=True)
class GuardedClient:
    allow: tuple[str, ...]
    resolve: Resolver
    connect: Connector
    max_redirects: int = 0
    deny_cidrs: tuple[str, ...] = ()
    base: str | None = None

    def __post_init__(self):
        if (
            not isinstance(self.allow, tuple)
            or not self.allow
            or not isinstance(self.deny_cidrs, tuple)
        ):
            raise ValueError(
                "Use immutable host and network tuples with at least one host"
            )

    def request(
        self,
        url: str,
        *,
        method: str = "GET",
        source: str = "explicit",
        headers: Mapping[str, str] | None = None,
    ) -> dict:
        """Execute through the guard. Do not fetch again using the returned report."""
        return enforce(
            url,
            allow=self.allow,
            resolve=self.resolve,
            connect=self.connect,
            max_redirects=self.max_redirects,
            deny_cidrs=self.deny_cidrs,
            base=self.base,
            method=method,
            source=source,
            headers=headers,
        )
