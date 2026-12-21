"""Offline adapters for deterministic DNS and redirect scenarios."""

from contextlib import contextmanager
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .core import LIMIT
from .guard import MAX_ANSWERS, MAX_REDIRECTS, Response, enforce

Address = Annotated[str, Field(max_length=64)]
Host = Annotated[
    str, Field(max_length=254, pattern=r"^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)*\.?$")
]


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    host: Host
    answers: list[Address] = Field(max_length=MAX_ANSWERS)
    peer: Address | None = None
    status: int = Field(default=200, ge=200, le=599)
    location: str | None = Field(default=None, max_length=LIMIT)


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: str = Field(max_length=LIMIT)
    base: str | None = Field(default=None, max_length=LIMIT)
    method: str = Field(default="GET", max_length=32)
    source: str = Field(default="explicit", max_length=64)
    headers: dict[
        Annotated[str, Field(max_length=128)], Annotated[str, Field(max_length=LIMIT)]
    ] = Field(default_factory=dict, max_length=32)
    allow: list[Host] = Field(default_factory=list, max_length=32)
    max_redirects: int = Field(default=0, ge=0, le=MAX_REDIRECTS)
    observations: list[Observation] = Field(max_length=MAX_REDIRECTS + 1)


def simulate(scenario: Scenario) -> dict:
    rows = iter(scenario.observations)
    current: Observation

    def resolve(host):
        nonlocal current
        row = next(rows, None)
        if row is None or row.host.lower().removesuffix(".") != host:
            return []
        current = row
        return current.answers

    @contextmanager
    def connect(ip, port, identity):
        row = current

        class SimulatedChannel:
            def peer(self):
                return (ip if row.peer is None else row.peer, port)

            def get(self, host, target):
                return Response(row.status, row.location)

        yield SimulatedChannel()

    return {
        "mode": "simulation",
        **enforce(
            scenario.url,
            base=scenario.base,
            method=scenario.method,
            source=scenario.source,
            headers=scenario.headers,
            allow=scenario.allow,
            resolve=resolve,
            connect=connect,
            max_redirects=scenario.max_redirects,
        ),
    }
