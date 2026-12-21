# SSRF coverage and integration

## Reproduce the dashboard

Run `uv run --locked verify.py` and open Tests. The SSRF panel uses the JUnit outcomes of the named scenarios in [web/security.json](web/security.json). Each case asserts the independent expected decision, reason, count of outbound requests and absence of premature connections using test doubles. It also compares the SDK result with the HTTP simulator. Selecting a case opens its inputs in Policy. An edited simulation has no effect on the recorded test result. Failure, omission or skipping of a scenario fails the security gate.

These are original defensive examples mapped to the [PortSwigger SSRF curriculum](https://portswigger.net/web-security/ssrf). No live labs or vulnerable services were contacted.

| Lab category | Corpus IDs | What is established |
| --- | --- | --- |
| Local server | local | A local name is rejected before resolution. |
| Other backend | backend | A permitted hostname with a private answer is rejected before connection. |
| Denylist bypass | numeric | Canonical IP identity is examined before host approval. |
| Allowlist bypass | allow-suffix, credentials | Exact host membership and rejection of credentials are independently checked. |
| Open redirect | redirect, parser-hop | No second request is made when a redirect changes to an unauthorized host or parsers disagree. |
| Blind SSRF | blind, callback | Analytics-originated fetches and unapproved callback hosts are rejected even when response content is irrelevant. |
| Blind SSRF and Shellshock | downstream, downstream-host | Inherited client headers and connections to private services are denied. There is no shell payload or downstream vulnerability test. Patch and isolate downstream systems independently. |

Additional cases exercise relative assembly, changed origins, implicit XML, image and document requests, delegated headers, disallowed methods, parser disagreement, rebinding and positive controls. The separate guard suite covers mixed DNS results, redirects to literal private addresses, peer mismatches and resource limits. See [test_security.py](tests/test_security.py) and [test_guard.py](tests/test_guard.py).

## Application SDK

Use Python 3.12, uv and Node 24 on PATH. Build from the repository with `uv run --locked build_sdk.py` or install the included wheel into a separate application environment with `uv pip install dist/urlens_parser-1.1.0-py3-none-any.whl dist/urlens_sdk-1.1.0-py3-none-any.whl`. The SDK exports the same Python package name as the repository and omits the web service.

```python
from urlens import GuardedClient


def build_client(resolver, pinned_tls):
    return GuardedClient(
        allow=("docs.example.org",),
        resolve=resolver,
        connect=pinned_tls,
        base="https://docs.example.org/guide/",
        max_redirects=0,
    )


def check_page(client, page):
    return client.request(page, method="GET", source="explicit")
```

Configure the client once in trusted application code. See [SSRF.md](SSRF.md) for the resolver, TLS channel, deadline and peer requirements. The guard calls the supplied channel itself. Never perform a second fetch from the result. The optional trusted base resolves partial references and constrains the initial origin. It does not enforce path-level permissions. The allowlist applies to every hop, including separately approved cross-host redirects.

Only an explicit GET with no inherited headers is accepted. The application must derive source from trusted routing logic. Use source values such as referer, xml, document or image for implicit resource requests. All sources other than explicit are denied. Passing a nonempty headers mapping rejects the operation, including custom Host, User-Agent, cookies and credentials. Construct protocol-required headers in the trusted transport. Do not submit secrets in simulation JSON.

Before resolution the guard checks the URL with SpecCore, Node and Python. Node must agree with the serialized record. Python must agree on authority and the request target with default HTTPS port, empty path and empty query normalization. Fragments are omitted from requests. Backslashes, control characters and ambiguous double-slash targets are rejected. Node unavailability blocks guarded requests. Strict checks can reject valid Unicode or normalized paths that runtimes interpret differently. The static inspector remains available for diagnosis.

## Limits

The host application must actually route every relevant request through the SDK. A destination check cannot intercept a third-party renderer, header processor or XML library that opens its own sockets. Disable automatic external resource loading, isolate processors, enforce egress controls and patch vulnerable infrastructure. No live DNS, TLS, cluster policy, out-of-band callback or downstream execution was tested. The dashboard counts scenario outcomes only. The mutation score applies to the original parser and static analysis modules.
