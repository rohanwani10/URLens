"""Transport-independent SSRF controls. No default resolver or outbound client."""

import ipaddress
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol

from .analysis import policy
from .core import LIMIT, parse
from .security import ambiguity, context_error

MAX_REDIRECTS = 5
MAX_ANSWERS = 32
REDIRECTS = {301, 302, 303, 307, 308}
V6_UNICAST = ipaddress.ip_network("2000::/3")
# Exclude tunnel, protocol-assignment, documentation and provider control ranges
# even on Python versions with differing is_global tables.
EXCLUDED = tuple(
    map(
        ipaddress.ip_network,
        (
            "192.0.0.0/24",
            "192.88.99.0/24",
            "168.63.129.16/32",
            "2001::/23",
            "2002::/16",
            "3fff::/20",
        ),
    )
)


@dataclass(frozen=True)
class Response:
    status: int
    location: str | None = None


class Channel(Protocol):
    """A direct TLS connection with verified certificate and no automatic redirects."""

    def peer(self) -> tuple[str, int]: ...
    def get(self, host: str, target: str) -> Response: ...


Resolver = Callable[[str], Sequence[str]]
Connector = Callable[[str, int, str], AbstractContextManager[Channel]]


class Blocked(Exception):
    """A deterministic rejection code suitable for display."""


def address(value: str) -> str:
    if not isinstance(value, str) or "%" in value:
        raise Blocked("invalid-address")
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        raise Blocked("invalid-address") from None
    if (
        not ip.is_global
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_unspecified
        or (ip.version == 6 and ip not in V6_UNICAST)
        or any(ip in network for network in EXCLUDED)
    ):
        raise Blocked("non-public-address")
    return str(ip)


def enforce(
    url: str,
    *,
    allow: Sequence[str],
    resolve: Resolver,
    connect: Connector,
    max_redirects: int = 0,
    deny_cidrs: Sequence[str] = (),
    base: str | None = None,
    method: str = "GET",
    source: str = "explicit",
    headers: Mapping[str, str] | None = None,
) -> dict:
    """Authorize each hop against trusted application configuration and adapters.

    Connect receives only a validated numeric address, port and TLS identity.
    No request is released until the same channel reports that exact peer.
    """
    hops: list[dict] = []
    pins: dict[str, frozenset[str]] = {}
    seen: set[tuple[str, str]] = set()
    try:
        issue = context_error(method, source, headers)
        if issue:
            raise Blocked(issue)
        if not allow or isinstance(allow, str):
            raise Blocked("allowlist-required")
        hosts = {h.lower().removesuffix(".") for h in allow}
        if base is not None:
            trusted = parse(base)
            if policy(trusted, hosts) or ambiguity(base, None, trusted["record"]):
                raise Blocked("invalid-base")
            base = trusted["href"]
        denied = [ipaddress.ip_network(cidr) for cidr in deny_cidrs]
        if type(max_redirects) is not int or not 0 <= max_redirects <= MAX_REDIRECTS:
            raise Blocked("redirect-budget")
        while True:
            index = len(hops)
            result = parse(url, base)
            step = {"index": index, "url": result.get("href", url)}
            hops.append(step)
            reasons = policy(result, hosts)
            if reasons:
                step["reasons"] = reasons
                raise Blocked(reasons[0])
            r = result["record"]
            host = r["hostname"].removesuffix(".")
            target = r["pathname"] + (
                "?" + r["query"] if r["query"] is not None else ""
            )
            if len(result["href"]) > LIMIT:
                raise Blocked("expanded-url-limit")
            if (
                index == 0
                and base is not None
                and result["origin"] != trusted["origin"]
            ):
                raise Blocked("base-origin-change")
            issue = ambiguity(url, base, r)
            if issue:
                raise Blocked(issue)
            step["parsers"] = "agree"
            if (host, target) in seen:
                raise Blocked("redirect-loop")
            seen.add((host, target))
            step["host"] = host
            answers = resolve(host)
            if not answers or len(answers) > MAX_ANSWERS:
                raise Blocked("dns-answer-count")
            # Validate the entire A/AAAA set before selecting any address.
            checked = [address(item) for item in answers]
            if any(
                ipaddress.ip_address(item) in net for item in checked for net in denied
            ):
                raise Blocked("denied-network")
            current = frozenset(checked)
            if pins.setdefault(host, current) != current:
                raise Blocked("dns-changed")
            ip = checked[0]
            step["pinned"] = ip
            response = Response(0)
            with connect(ip, 443, host) as channel:
                peer, port = channel.peer()
                if address(peer) != ip or port != 443:
                    raise Blocked("peer-mismatch")
                step["peer"] = ip
                response = channel.get(host, target)
            status = response.status
            step["status"] = status
            if type(status) is not int or not 200 <= status <= 599:
                raise Blocked("invalid-response")
            if status not in REDIRECTS:
                if 300 <= status < 400:
                    raise Blocked("unsupported-redirect")
                return dict(decision="allow", hops=hops)
            if index == max_redirects:
                raise Blocked("redirect-limit")
            location = response.location
            if (
                not location
                or not location.strip()
                or any(ord(c) < 32 or ord(c) == 127 for c in location)
            ):
                raise Blocked("invalid-location")
            base = result["href"]
            url = location
    except Blocked as exc:
        return dict(decision="block", reason=str(exc), hops=hops)
    except (OSError, ValueError, TypeError):
        return dict(decision="block", reason="adapter-failure", hops=hops)
