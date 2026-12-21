import hashlib
import ipaddress
import json

from .core import parse


def policy(result, allow):
    if not result["ok"]:
        return ["invalid-url"]
    r = result["record"]
    reasons = []
    if r["scheme"] != "https":
        reasons.append("https-required")
    if r["username"] or r["password"]:
        reasons.append("credentials")
    if r["port"]:
        reasons.append("custom-port")
    host = (r["hostname"] or "").removesuffix(".")
    if not host or host.endswith("."):
        reasons.append("invalid-destination")
    elif host.startswith("[") or host.replace(".", "").isdigit():
        try:
            addr = ipaddress.ip_address(host.strip("[]"))
            if not addr.is_global or addr.is_multicast:
                reasons.append("non-public-ip")
            else:
                reasons.append("ip-literal")
        except ValueError:
            reasons.append("invalid-ip")
    elif "." not in host or host.endswith((".localhost", ".local", ".internal")):
        reasons.append("local-name")
    elif (
        any(
            not label
            or len(label) > 63
            or label.startswith("-")
            or label.endswith("-")
            or not label.replace("-", "").isalnum()
            for label in host.split(".")
        )
        or len(host) > 253
    ):
        reasons.append("dns-syntax")
    if allow and host not in allow:
        reasons.append("outside-allowlist")
    return reasons


def analyze(
    url: str,
    base: str | None = None,
    other: str | None = None,
    allow: list[str] | None = None,
):
    hosts = sorted(set(h.lower().rstrip(".") for h in allow or []))
    result = parse(url, base)
    reasons = policy(result, hosts)
    comparison = None
    if other is not None:
        second = parse(other, base)
        valid = result["ok"] and second["ok"]
        comparison = dict(
            second=second,
            equal=result["href"] == second["href"] if valid else None,
            differences=[
                k for k, v in result["record"].items() if second["record"][k] != v
            ]
            if valid
            else [],
        )
    body = dict(
        version=1,
        request=dict(url=url, base=base, other=other, allow=hosts),
        result=result,
        policy=dict(decision="block" if reasons else "allow", reasons=reasons),
        comparison=comparison,
    )
    digest = hashlib.sha256(canonical(body)).hexdigest()
    return dict(**body, sha256=digest)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode()
