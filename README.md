# URLens

**Code Olympics Winter 2026 · Precision** · Offline URL parser and test suite

What host does `https://trusted.example@0x7f.1:443/x/../y` actually name?
URLens reads `trusted.example` as the username, converts the numeric host to
`127.0.0.1`, removes the default port and resolves the path to `/y`.
Parsing succeeds. The destination policy blocks it. The CLI, playground and
tests do this without fetching the destination.

## Run the tests

Install **uv** and **Node.js 24**. Run one command from the repository root.

```sh
uv run --locked verify.py
```

uv provisions Python 3.12 and the locked dependencies on first use. The
JavaScript bundles are included. No npm install, API keys, Docker or running
server are needed. The command prints the result and writes `report.json`
with fixture failures, coverage, fuzz seed and individual mutation outcomes.

| Latest verified run | Result |
| --- | ---: |
| pytest | 174 passed, 0 skipped |
| Upstream URL constructor cases | 987 / 987 |
| Upstream internationalized domain cases | 2,676 / 2,676 |
| Seeded fuzz cases | 10,000 passed |
| Branch coverage in the nine measured modules | 100% |
| Deliberate code changes detected | 335 / 337 |

## Try to break it

```sh
uv run --locked python -m urlens inspect "../a" --base "https://example.org/docs/"
uv run --locked python -m urlens inspect "https://trusted.example@0x7f.1:443/x/../y"
uv run --locked python -m urlens inspect "https://example.org:65536"
```

The first resolves to `https://example.org/a`. The second shows why parsing
and policy have separate results. The third exits **1** and includes this error
in its JSON report.

```json
{"ok": false, "error": {"code": "port-range", "source": "input", "state": "port"}}
```

`inspect` also exits 1 for an invalid base or comparison URL. A valid URL
blocked by policy still exits 0. Use `diff` to compare Python and Node, or
`check` to verify a saved report. Reports include the original inputs in plain
text. The checksum detects edits but cannot establish authorship.

## Edge cases and tests

| Case | Expected behavior | Test |
| --- | --- | --- |
| Empty input without a base, missing IPv6 bracket, invalid base | Identify the source, parser state and error code | [CLI failures](tests/test_hostile.py) |
| Ports `00065535`, `65536`, `100000` | Normalize the first to 65535 and reject the rest | [Numeric boundaries](tests/test_precision.py) |
| Octal IPv4 at and above the 32-bit maximum | Accept `037777777777` and reject `040000000000` | [IPv4 boundaries](tests/test_precision.py) |
| Credentials before a numeric loopback host | Parse the real host and block it | [Ambiguous authority](tests/test_hostile.py) |
| Encoded parent segment followed by empty query and fragment | Shorten the path and preserve `?#` | [Path boundaries](tests/test_precision.py) |
| A million-character path | Return `input-limit` during preprocessing | [Large inputs](tests/test_hostile.py) |
| 4,096 vs 4,097 Unicode scalars in the URL, base or comparison | Accept the boundary and return HTTP 422 above it | [Unicode limits](tests/test_hostile.py) |
| Percent encoding expands a valid base beyond 4,096 characters | Resolve from the parsed base while retaining raw input limits | [Python](tests/test_public.py) · [JavaScript](js/test.mjs) |
| Broken JSON, invalid UTF-8, duplicate keys, 33 nested containers | Return HTTP 400, including for an empty innermost container | [JSON limits](tests/test_hostile.py) · [Duplicate keys](tests/test_precision.py) |
| Local body above 2,000,000 bytes or production body above 131,072 bytes | Return HTTP 413 | [Local API](tests/test_hostile.py) · [Production API](tests/test_production.py) |
| More than 32 allowlist entries, non-ASCII names or names over 254 characters | Return HTTP 422 | [Allowlist limits](tests/test_hostile.py) |
| Edited evidence, changing DNS answers, private redirects | Reject the edited report or block the simulated request | [Replay](tests/test_precision.py) · [Guard](tests/test_guard.py) |

## How correctness is checked

- [The fixture runner](tests/corpus.py) compares acceptance and supplied fields
  against pinned Web Platform Tests for [URL construction](https://github.com/web-platform-tests/wpt/blob/74846a081d792ea143b2ec6861b4f4e2abed79ca/url/resources/urltestdata.json)
  and [domain conversion](https://github.com/web-platform-tests/wpt/blob/74846a081d792ea143b2ec6861b4f4e2abed79ca/url/resources/IdnaTestV2.json).
  [Integrity tests](tests/test_precision.py) check the original bytes.
  [Upstream license](tests/LICENSE.md).
- [Handwritten tests](tests/test_precision.py) specify boundary results.
  Hypothesis checks round trips and computes dotted IPv4 independently from
  integer bytes. [Cross-language tests](tests/test_parity.py) compare 8,000
  generated Python and JavaScript results. Agreement alone cannot prove correctness.
- [Fuzzing](fuzz.py) uses seed 2026. [Mutation testing](mutate.py) changes one
  parser or analysis expression at a time and reruns targeted checks. Two
  mutations survived. They relax early digit limits for IPv4 and ports, where
  later numeric bounds still reject the same values.
- [Verification](verify.py) requires zero fixture mismatches, passing security
  scenarios, at least 95% branch coverage per measured module and at least
  90% mutation detection. Coverage excludes the browser UI.

## Scope and limitations

[Python](urlens/core.py) and [JavaScript](js/src/index.js) implement URL
construction and serialization for HTTP(S), WS(S), FTP, file and custom
schemes. [Runtime comparisons](urlens/adapters.py) run separately. The fixtures
cover part of the [WHATWG URL standard](https://url.spec.whatwg.org/).
Mixed-direction labels, unusual Punycode, Unicode versions and blob origins
can differ from browsers. URL setters, mutable URLSearchParams, live blob
registries, legacy encodings and navigation are outside scope.

## Playground

```sh
uv run --locked uvicorn urlens.api:app --port 8742
```

Open the [playground](http://127.0.0.1:8742/), [API docs](http://127.0.0.1:8742/docs)
or [developer guide](http://127.0.0.1:8742/developers/). Try **Normalization**,
**Loopback** and **Invalid port**. In **Evidence**, edit a saved result and
verify it again. **Tests** displays the latest local report. Keep this
unauthenticated server on loopback.

## Integration and deployment

<details>
<summary>Parser libraries and optional Python guard</summary>

### Python parser

Install `urlens-parser` in a clean Python 3.12 environment. The standalone
parser depends only on idna. It runs offline.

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
Unicode scalars. Use `page.resolve` when percent encoding makes `page.href`
too long to pass back as raw input. Never log sensitive URLs.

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

Only pass explicit GET requests without inherited headers. Use an exact
ASCII hostname allowlist. Supply all DNS answers and a connector that dials
the approved numeric IP, verifies TLS for the original host and reports the
actual peer before sending HTTP on that same connection. Disable automatic
redirects, proxies and secondary DNS lookups. Enforce deadlines, response
limits and independent egress controls. The guard executes the request through
the adapter. Never fetch again from its report. A peer check cannot undo a
connection already made by a faulty adapter.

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
are excluded from Git. [CI](.github/workflows/precision.yml) also checks
bundle reproducibility, formatting, typing and package metadata.

</details>

<details>
<summary>Production API, isolation and benchmarks</summary>

Docker starts `urlens.production:create_app` with one worker. Inject
`URLENS_KEYS` as a JSON array of 1–64 independent bearer tokens and
`URLENS_MONITOR_KEY` as a separate monitoring token. Generate each with
`secrets.token_urlsafe(32)` and use a secret manager. Startup rejects missing
or duplicate keys. Rotate by replacing secrets and rolling out new workers.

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
returns `ok=false` inside the result for invalid URLs. Simulation uses
supplied observations. The playground and report routes are excluded.

Each worker allows 120 requests per key per rolling minute, 16 active API
handlers and four concurrent Node comparisons. Body reads time out after
10 seconds. Node comparisons time out after two seconds. Missing Node results
block guarded requests. Monitor HTTP 429 and 503, `GET /healthz`, `GET /readyz`
and `GET /metrics` with the monitoring token. Counters and quotas reset on
restart. Run `uv run --locked benchmark.py` for short loopback measurements.

</details>

## Attribution

OpenAI Codex assisted with implementation and testing. Web Platform Tests
fixtures retain their upstream license. [Development status](DEVELOPMENT_STATUS.md)
records measured results and remaining verification limits.
