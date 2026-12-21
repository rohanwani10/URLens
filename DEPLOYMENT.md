# Integration and deployment

[Back to URLens](README.md)

### Try a partner webhook registration

Run `uv run --locked uvicorn examples.webhooks:app --host 127.0.0.1 --port 8743`
and open the [interactive form](http://127.0.0.1:8743/docs). In
`POST /webhooks/preview`, try
`{"callback":"https://hooks.example.org:443/old/../events"}`. The preview
returns `https://hooks.example.org/events`. Change the callback to
`https://hooks.example.org@0x7f.1/events` to see the rejection reasons. The
[example](examples/webhooks.py) performs static checks only. It never registers
or contacts a destination. Recheck policy and DNS at delivery time.

<details>
<summary>Parser libraries and optional Python guard</summary>

### Python parser

Install `urlens-parser` in a clean Python 3.12 environment. The standalone
parser uses only the standard library and bundled Unicode 18 mapping and
joining data. [The generator](generate_unicode.py) uses idna 3.22 only to
rebuild those tables. The [table license](urlens/IDNA-LICENSE.md) ships in
the wheel. Normalization and character properties use Python's Unicode
database, so results can vary with the Python version.

```python
from urlens import URL, parse, validate

page = URL("../guide", "https://Example.org:443/docs/start")
assert page.href == "https://example.org/guide"
assert page.resolve("faq").pathname == "/faq"
assert parse("https://example.org:65536")["error"]["code"] == "port-range"
assert not validate("child")
```

`parse` returns a result with `ok`, a trace and either parsed fields or an
error. `URL` returns an immutable object or raises `URLParseError`. `validate`
checks parseability only. Each raw URL, base or reference accepts up to 4,096
Unicode scalars. Use `page.resolve` when percent encoding makes `page.href` too
long to pass back as raw input. Never log sensitive URLs.

### Python guard

The optional `urlens-sdk` extension requires the matching `urlens-parser`,
Node.js 24 and trusted application adapters. Upgrade from 1.0.0 in a clean
environment. Static URL checks cannot guarantee SSRF protection.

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
```

Only pass explicit GET requests without inherited headers. Use an exact ASCII
hostname allowlist. Supply all DNS answers and a connector that dials the
approved numeric IP, verifies TLS for the original host and reports the actual
peer before sending HTTP on that same connection. Disable automatic redirects,
proxies and secondary DNS lookups. Enforce deadlines, response limits and
independent egress controls. The guard executes the request through the adapter.
Never fetch again from its report. A peer check cannot undo a connection already
made by a faulty adapter.

### JavaScript and TypeScript

See the [npm package README](js/README.md) for ESM, CommonJS and browser
imports. Serve the accompanying notices with the browser bundle.

### Build and check packages

```sh
npm ci --prefix js
npm run build --prefix js
uv run --locked build_sdk.py
cd js
npm pack --pack-destination ../dist
cd ..
uv run --locked check_packages.py
```

Install the relevant wheels or npm archive from `dist/`. The generated artifacts
are excluded from Git. [CI](.github/workflows/precision.yml) also checks bundle
reproducibility, formatting, typing and package metadata.

</details>

<details>
<summary>Production API, isolation and benchmarks</summary>

Docker starts `urlens.production:create_app` with one worker. Inject
`URLENS_KEYS` as a JSON array of 1–64 independent bearer tokens and
`URLENS_MONITOR_KEY` as a separate monitoring token. Generate each with
`secrets.token_urlsafe(32)` and use a secret manager. Startup rejects missing or
duplicate keys. Rotate by replacing secrets and rolling out new workers.

```sh
docker build -t urlens:smoke .
uv run --locked smoke_container.py
docker run --rm -p 127.0.0.1:8742:8000 --read-only --cap-drop=ALL --security-opt=no-new-privileges -e URLENS_KEYS -e URLENS_MONITOR_KEY urlens:smoke
```

Use a TLS gateway with connection timeouts, global throttling and sensitive
logging disabled. Restrict direct access and probes. Use separate deployments
for tenant isolation. Deny outbound traffic for the offline service and verify
[network policy](deny-egress.yaml) enforcement. Roll back to a verified
authenticated image if checks fail.

Send `Authorization: Bearer <token>` and `Content-Type: application/json` to
`/api/analyze`, `/api/matrix`, `/api/replay` or `/api/simulate`. Analysis
returns `ok=false` inside the result for invalid URLs. Simulation uses supplied
observations. The playground and report routes are excluded.

Each worker allows 120 requests per key per rolling minute, 16 active API
handlers and four concurrent Node comparisons. Body reads time out after 10
seconds. Node comparisons time out after two seconds. Missing Node results block
guarded requests. Monitor HTTP 429 and 503. The `GET /healthz` and `GET /readyz`
probes require no token. Restrict their network access. `GET /metrics` requires
the separate monitoring token. Counters and quotas reset on restart. Run
`uv run --locked benchmark.py` for short loopback measurements. Use
`uv run --locked benchmark.py --seconds 120` for eight persistent local clients
checking the status and normalized URL on every analysis response. Both modes
raise the request quota for the benchmark process only.

The [measured Windows run](EVIDENCE.md) includes environment details and
the raw summary. The loopback measurement excludes gateway and TLS costs.

</details>
