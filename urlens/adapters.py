"""Isolated comparisons. Neither oracle participates in SpecCore."""

import json
import os
import platform
import subprocess
from threading import BoundedSemaphore
from urllib.parse import urljoin, urlsplit

from .core import parse

NODE_SLOTS = BoundedSemaphore(4)


def run_node(payload: bytes) -> bytes:
    """Never queue processes or forward application credentials to Node."""
    if not NODE_SLOTS.acquire(blocking=False):
        raise OSError("Node capacity exhausted")
    try:
        return subprocess.run(
            ["node", "-e", NODE],
            input=payload,
            capture_output=True,
            timeout=2,
            check=True,
            env={k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ},
        ).stdout
    finally:
        NODE_SLOTS.release()


NODE = """
const [s,b]=JSON.parse(require('fs').readFileSync(0,'utf8'));
let result={ok:false};
try {
 const u=new URL(s,b===null?undefined:b);
 const {origin,href,hostname,port,username,password,pathname}=u;
 const [main,...fragment]=href.split('#');
 const query=main.indexOf('?');
 result={ok:true,origin,query:query<0?null:main.slice(query+1),fragment:fragment.length?fragment.join('#'):null,href,hostname,port,username,password,pathname,scheme:u.protocol.slice(0,-1)};
} catch {}
console.log(JSON.stringify({version:process.version,result}));
"""


def python_split(url: str, base: str | None) -> dict:
    try:
        value = urlsplit(urljoin(base, url) if base is not None else url)
        host = value.hostname or ""
        href = value.geturl()
        return dict(
            ok=True,
            href=href,
            query=value.query if "?" in href.partition("#")[0] else None,
            fragment=value.fragment if "#" in href else None,
            scheme=value.scheme,
            hostname=f"[{host}]" if ":" in host else host,
            port="" if value.port is None else str(value.port),
            username=value.username or "",
            password=value.password or "",
            pathname=value.path,
        )
    except ValueError:
        return {"ok": False}


# Priority for validator review, not an assertion that the URL is malicious.
GUIDANCE = {
    "ok": (
        "high",
        "Acceptance differs. Require the consuming parser to accept the same absolute URL.",
    ),
    "hostname": ("high", "Compare normalized hosts before applying an allowlist."),
    "origin": (
        "high",
        "Origin serialization differs. Check scheme, host and effective port.",
    ),
    "scheme": ("high", "Restrict the protocol before handing off the URL."),
    "port": ("high", "Compare effective ports, including the scheme default."),
    "username": (
        "medium",
        "Credentials may obscure the destination. Reject unexpected userinfo.",
    ),
    "password": ("medium", "Reject unexpected credentials and avoid logging them."),
    "pathname": ("medium", "Check path restrictions after segment normalization."),
    "query": (
        "medium",
        "Check parameter handling and empty delimiters before signing.",
    ),
    "fragment": ("low", "Fragment serialization differs. Check client-side routing."),
    "href": ("low", "Full serialization differs. Inspect the component differences."),
}


def matrix(url: str, base: str | None = None) -> dict:
    p = parse(url, base)
    reference = {"ok": p["ok"]}
    if p["ok"]:
        reference.update(
            href=p["href"],
            origin=p["origin"],
            query=p["record"]["query"],
            fragment=p["record"]["fragment"],
            **{
                k: p["record"][k] or ""
                for k in (
                    "scheme",
                    "hostname",
                    "port",
                    "username",
                    "password",
                    "pathname",
                )
            },
        )
    rows: dict[str, dict] = {
        "SpecCore": {"version": "1", "result": reference},
        "Python": {
            "version": platform.python_version(),
            "result": python_split(url, base),
        },
    }
    if not p["ok"]:
        rows["SpecCore"]["error"] = p["error"]
    # urllib has no native origin property. Do not fabricate it.
    rows["Python"]["uncompared"] = ["origin"]
    try:
        rows["Node"] = json.loads(run_node(json.dumps([url, base]).encode()))
    except (OSError, subprocess.SubprocessError, ValueError):
        rows["Node"] = {"version": "unavailable", "result": {}}
    for row in rows.values():
        val = row["result"]
        if not val:
            row["differences"] = row["delta"] = None
            continue
        row["delta"] = (
            [
                k
                for k in reference
                if k not in row.get("uncompared", ()) and reference[k] != val.get(k)
            ]
            if val.get("ok") == reference["ok"]
            else ["ok"]
        )
        row["differences"] = [
            {
                "field": field,
                "severity": GUIDANCE[field][0],
                "guidance": GUIDANCE[field][1],
                "reference": reference[field],
                "observed": val[field],
            }
            for field in row["delta"]
        ]
    return rows
