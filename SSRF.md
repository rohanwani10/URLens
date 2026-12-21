# SSRF enforcement and offline verification

Read [security coverage and SDK](SECURITY_COVERAGE.md) for parser agreement, request context, SDK usage and named scenarios. Guarded flows require a working Node installation.

## Try it locally

Open **Policy** and choose **DNS rebinding** or **Private redirect**. The simulator has a separate, editable scenario. The URL in the playground still receives a static policy verdict. No server endpoint makes a DNS lookup or connects to an analyzed destination.

Run `uv run python -m urlens guard web/rebinding.json` or POST the same JSON to `/api/simulate`. A simulated block is an HTTP 200 result and a CLI exit code of 1. Replace the second answer with the same public IP as the first to see a successful chain. Change its peer to a different address to demonstrate a connection mismatch. The supplied observations are untrusted test data. Never authorize a real connection based on a simulation result.

Each observation represents the next expected hostname, its complete A/AAAA answer list, optional connected peer IP (defaults to the pin), response status and optional Location. Missing observations and incorrect host order fail closed. Follow at most five redirects with a maximum of 32 answers per observation. Redirects default to disabled.

## Integration contract

The Python library exposes a synchronous, GET-only control point in [urlens/guard.py](urlens/guard.py). The application that owns the network client must supply both adapters. URLens ships only simulated adapters to preserve the offline constraint.

```python
from urlens.guard import enforce


def guarded_get(url, resolver, pinned_tls):
    return enforce(
        url,
        allow=("docs.example.org",),
        resolve=resolver,
        connect=pinned_tls,
        max_redirects=0,
        deny_cidrs=("203.0.113.0/24",),
    )
```

The example names and ranges are placeholders. Supply exact trusted ASCII hosts and your own internal network ranges from deployment configuration. Never accept caller-controlled overrides in production. The guard invokes the supplied channel during enforcement. Do not perform another fetch after receiving the verdict.

1. The guard parses and applies static rules before DNS, including on every relative or absolute redirect. It rejects credentials, non-HTTPS schemes, nondefault ports, literal IPs, local names and off-list hosts.
2. The resolver accepts the canonical hostname and returns all final A and AAAA addresses as a bounded sequence of strings. Resolve as an absolute DNS name without search suffixes, apply deadlines and raise OSError on lookup failures or incomplete results. Any non-public address, prohibited range, zone identifier or malformed address blocks the whole answer. Configure additional deny_cidrs for internal public space, cloud-specific infrastructure and translation prefixes.
3. Within one chain the guard rejects changes to an already observed host's address set. Legitimate DNS rotation may also trigger a block. Each new operation independently rechecks DNS. The guard selects one validated numeric address and calls connect(ip, 443, hostname). The adapter must dial only that numeric IP. Use the hostname for TLS SNI, certificate verification and the Host field. Disable proxies, redirects, implicit retries, discovery, cross-origin connection reuse and fallback resolution. Reject TLS errors. Set bounded connect, read and overall deadlines.
4. The connector returns a context manager with a verified TLS channel. Its peer() must read the underlying connected socket's numeric address and port. Only after verification does the guard invoke get(host, target) on that same channel. Send the origin-form target verbatim, without reinterpreting the path as a URL. Never forward cookies or credentials. Return Response(status, location) with at most one Location header. Reject ambiguous headers and bound response sizes. Close on exit without suppressing errors. Any exception must abort the operation.
5. Only 301, 302, 303, 307 and 308 can advance the chain when explicitly enabled. Each hop gets a fresh decision and a separate checked connection. A final allow describes the destination check, not HTTP success. Error pages can have an allowed destination. Protect logs because traces may contain raw URLs.

The guard relies on honest adapters, TLS verification, correct routing and independent egress controls. A misbehaving connector could contact the wrong IP before returning its peer. The guard can stop the HTTP request in that case but cannot undo a TCP connection. The checks follow the [OWASP SSRF prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

## Deployment boundary

[deny-egress.yaml](deny-egress.yaml) defines a Kubernetes NetworkPolicy selecting pods labeled `app.kubernetes.io/name=urlens` in the namespace where it is installed. It grants no egress, including DNS. It is intended for the offline analyzer only. The manifest has not been applied to a cluster. Verify plugin enforcement, pod labels, other additive policies, host networking, node and metadata routes in the target environment. Additional firewall and cloud metadata controls may be necessary. See [Kubernetes NetworkPolicy documentation](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

## Tests

Run `uv run --locked pytest tests/test_guard.py -q` for the isolated tests or `uv run --locked verify.py` for all gates. Transport spies assert the order and absence of DNS, connection and HTTP operations. No private service, live DNS or external endpoint is used. The mutation campaign remains scoped to SpecCore and static analysis.
