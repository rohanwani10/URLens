# URLens

**Code Olympics Winter 2026 · Precision** · Offline URL parser and test suite

URLens parses and normalizes URLs in Python and JavaScript. The CLI and
playground show the parser trace, compare runtimes and explain why a destination
passes or fails a separate policy check.

What host does `https://trusted.example@0x7f.1:443/x/../y` actually name? URLens
reads `trusted.example` as the username, converts the numeric host to
`127.0.0.1`, removes the default port and resolves the path to `/y`. Parsing
succeeds. The destination policy blocks it. The CLI, playground and tests do
this without fetching the destination.

[Playground](#playground) · [CLI](#try-to-break-it) ·
[Verification](#run-the-tests) · [Browser checks](#browser-checks) ·
[Integration and deployment](#integration-and-deployment)

## Offline judging with Python 3.12

From the repository root, both commands run without installing packages.

```sh
python -m unittest
python -m ssrfdiff report
```

The [standard-library suite](tests/test_stdlib.py) runs both WPT corpora,
hostile inputs and differential contracts. The full suite below additionally
checks the app, SDKs, fuzzing, coverage and mutation detection.

The [offline report](ssrfdiff.py) compares eight named inputs with Python
and, when available, Node. Each difference shows the field, reference and
observed values, review priority and a suggested validation check. Missing
Node produces an unavailable row with null differences. Python's splitter
does not expose an origin, so that field is marked uncompared.

For example, the numeric loopback case gives Python hostname `0x7f.1`
and URLens hostname `127.0.0.1`. Review this **high** priority difference
before applying a host allowlist. **Medium** covers credentials, path and
query handling. **Low** covers fragments and serialization. Priorities
describe fields and do not establish exploitability. An explicit default
port and an omitted port can refer to the same endpoint.

## Playground

From the repository root, start the local server with **uv**. Use **Node.js
26.15.1** for runtime comparisons and the strict host audit.

```sh
uv run --locked uvicorn urlens.api:app --host 127.0.0.1 --port 8742
```

Open the [playground](http://127.0.0.1:8742/) and try **Normalization**,
**Loopback** or **Invalid port**. Use **Runtimes** to compare the current
browser, Python and Node with URLens. In **Evidence**, edit a saved result and
verify it again. **Tests** reads the latest local `report.json`.

The [API docs](http://127.0.0.1:8742/docs) and
[developer guide](http://127.0.0.1:8742/developers/) use the same server. Keep
it on loopback. It has no authentication.

## Run the tests

Install **uv** and select the Node version in [.node-version](.node-version).
Run one command from the repository root.

```sh
uv run --locked verify.py
```

uv provisions Python 3.12 and the locked dependencies on first use. The
JavaScript bundles are included. No npm install, API keys, Docker or running
server are needed. The command prints the result and writes `report.json` with
fixture failures, coverage, fuzz seed and individual mutation outcomes.

The default suite passed on Windows with Python 3.12.12 under both Node
24.20.0 and 26.15.1. The
counts below overlap. For example, pytest includes the Python host regressions
and the cross-language comparisons.

| Default verification                         |                  Result |
| -------------------------------------------- | ----------------------: |
| pytest                                       | 1,352 passed, 13 subtests, 0 skipped |
| Host regressions per SDK build               |           1,126 / 1,126 |
| Python and JavaScript result comparisons     |           8,000 / 8,000 |
| Offline security scenarios                   |                 23 / 23 |
| Upstream URL constructor cases               |               987 / 987 |
| Upstream internationalized domain cases      |           2,676 / 2,676 |
| Seeded fuzz cases                            |           10,000 passed |
| Branch coverage in the ten measured modules |                    100% |
| Coverage-guided comparisons with native Node |            2,000 passed |
| Deliberate code changes detected             |               398 / 398 |

The separate [host audit](#reproduce-the-host-audit) passed all 24,866 cases
on Node 26.15.1. Node 24.20.0 disagrees on 14 inputs. The strict
[browser comparison](#browser-checks) still fails on conflicting engine
results. Neither strict check runs inside `verify.py`.
See the [development status](DEVELOPMENT_STATUS.md) for the measured results and
limits.

## Try to break it

```sh
uv run --locked python -m urlens inspect "../a" --base "https://example.org/docs/"
uv run --locked python -m urlens inspect "https://trusted.example@0x7f.1:443/x/../y"
uv run --locked python -m urlens inspect "https://example.org:65536"
uv run --locked python -m urlens diff "../guide" --base "https://example.org/docs/"
```

The first resolves to `https://example.org/a`. The second shows why parsing and
policy have separate results. The third exits **1** and includes this error in
its JSON report.

```json
{
  "ok": false,
  "error": { "code": "port-range", "source": "input", "state": "port", "position": 20 }
}
```

Positions are zero-based Unicode scalar offsets into the original input or
base. Host and range errors point to the start of the component. Invalid
port characters and unpaired surrogates point to the offending character.
The size limit points to the first excess scalar. A missing component can
point to the end of input. See [offset tests](tests/test_stdlib.py).

`inspect` also exits 1 for an invalid base or comparison URL. A valid URL
blocked by policy still exits 0. The last command compares URLens, Python's
`urllib.parse` and Node's native URL constructor.

| Other CLI commands                                     | What they do                                                                         |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------ |
| `uv run --locked python -m urlens check evidence.json` | Recompute a saved inspection report and exit 1 on a mismatch.                        |
| `uv run --locked python -m urlens guard scenario.json` | Simulate a request using [supplied DNS and HTTP observations](urlens/simulation.py). |
| `uv run --locked python -m urlens stats`               | Print the latest local verification report.                                          |

Inspection reports include the original inputs in plain text. The checksum
detects edits but cannot establish authorship.

## Edge cases and tests

| Case                                                                         | Expected behavior                                                                                   | Test                                                                             |
| ---------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Empty input without a base, missing IPv6 bracket, invalid base               | Identify the source, parser state and error code                                                    | [CLI failures](tests/test_hostile.py)                                            |
| Ports `00065535`, `65536`, `100000`                                          | Normalize the first to 65535 and reject the rest                                                    | [Numeric boundaries](tests/test_precision.py)                                    |
| Octal IPv4 at and above the 32-bit maximum                                   | Accept `037777777777` and reject `040000000000`                                                     | [IPv4 boundaries](tests/test_precision.py)                                       |
| Single-letter schemes, Windows drive letters and file hosts                  | Check 14 explicit acceptance, URL and origin expectations in both SDKs                              | [Browser boundaries](tests/browser_boundaries.json)                              |
| Credentials before a numeric loopback host                                   | Parse the real host and block it                                                                    | [Ambiguous authority](tests/test_hostile.py)                                     |
| Encoded parent segment followed by empty query and fragment                  | Shorten the path and preserve `?#`                                                                  | [Path boundaries](tests/test_precision.py)                                       |
| A million-character path                                                     | Return `input-limit` during preprocessing                                                           | [Large inputs](tests/test_hostile.py)                                            |
| 4,096 vs 4,097 Unicode scalars in the URL, base or comparison                | Accept the boundary and return HTTP 422 above it                                                    | [Unicode limits](tests/test_hostile.py)                                          |
| Percent encoding expands a valid base beyond 4,096 characters                | Resolve from the parsed base while retaining raw input limits                                       | [Python](tests/test_public.py) · [JavaScript](js/test.mjs)                       |
| Blob path crosses 4,096 encoded characters                                   | Preserve the embedded HTTPS origin for 679 and 680 copies of é and for a maximum-length emoji input | [Python](tests/test_public.py) · [JavaScript](js/test.mjs)                       |
| Broken JSON, invalid UTF-8, duplicate keys, 33 nested containers             | Return HTTP 400, including for an empty innermost container                                         | [JSON limits](tests/test_hostile.py) · [Duplicate keys](tests/test_precision.py) |
| Local body above 2,000,000 bytes or production body above 131,072 bytes      | Return HTTP 413                                                                                     | [Local API](tests/test_hostile.py) · [Production API](tests/test_production.py)  |
| More than 32 allowlist entries, non-ASCII names or names over 254 characters | Return HTTP 422                                                                                     | [Allowlist limits](tests/test_hostile.py)                                        |
| Edited evidence, changing DNS answers, private redirects                     | Reject the edited report or block the simulated request                                             | [Replay](tests/test_precision.py) · [Guard](tests/test_guard.py)                 |

## How correctness is checked

- [The fixture runner](tests/corpus.py) compares acceptance and supplied fields
  against pinned Web Platform Tests for
  [URL construction](https://github.com/web-platform-tests/wpt/blob/74846a081d792ea143b2ec6861b4f4e2abed79ca/url/resources/urltestdata.json)
  and
  [domain conversion](https://github.com/web-platform-tests/wpt/blob/74846a081d792ea143b2ec6861b4f4e2abed79ca/url/resources/IdnaTestV2.json).
  [Integrity tests](tests/test_precision.py) check the original bytes.
  [Upstream license](tests/LICENSE.md).
- [Handwritten tests](tests/test_precision.py) specify boundary results.
  Hypothesis checks round trips and computes dotted IPv4 independently from
  integer bytes. [Cross-language tests](tests/test_parity.py) compare 8,000
  generated Python and JavaScript results. Agreement alone cannot prove
  correctness.
- [Grammar fuzzing](fuzz.py) and [guided fuzzing](guided.py) use seed 2026. The
  guided run retains inputs that reach new parser line transitions and compares
  acceptance, href, origin and serialized search parameters with Node's native
  URL constructor. On a discrepancy it prints the original case and tries
  progressively smaller deletions to reduce it.
- [Mutation testing](mutate.py) changes one parser or analysis expression at a
  time and reruns targeted checks. Tests observe the conversion of numeric
  inputs at the IPv4 and port digit limits and verify a valid Punycode host
  whose decoded label includes an underscore. All 398 changes were detected.
- [Verification](verify.py) requires zero fixture mismatches, passing security
  scenarios, at least 95% branch coverage per measured module and at least 90%
  mutation detection. Coverage excludes the browser UI.

### Reproduce the host audit

The default suite checks [1,126 frozen inputs](tests/host_regressions.json)
against explicit rejection codes in Python and all three JavaScript builds.
Check that `node --version` prints `v26.15.1` before running
`uv run --locked audit_hosts.py`. The audit uses the Node executable on PATH.
It exits nonzero on any difference and saves both `dist/testcase-replay.json`
and a version-specific report. Node 24.20.0 accepts six labels ending in
joiners and eight domains with invalid siblings of right-to-left labels.
Both SDKs and Node 26.15.1 reject them.

### Browser checks

Run the separate Playwright suite from the repository root. Installation
downloads browser binaries. The tests serve the playground on an ephemeral
loopback port and block external page requests.

```sh
npm ci --prefix js
node js/node_modules/playwright/cli.js install --only-shell chromium firefox webkit
uv run --locked browser_check.py
```

Each engine compares both SDKs with its native URL constructor on 453 cases
including file paths, relative references, IDNA, percent escapes and blob
origins. The playground must normalize a URL, reject a bad port and recover when
given a valid internationalized URL. Tests also verify a fresh evidence report
and check that an edited result is rejected. Each engine separately exercises
the browser SDK on the 1,126 host regressions and records native acceptances in
`browser-hosts-<engine>.json`.

The default browser check requires both SDKs to agree with native Node on the
453 cases and rejects any href or origin contradicted unanimously by the three
browsers. It also requires all three playground runs to pass. Every engine
discrepancy is saved in `browser-<engine>.json` and uploaded by CI. Run
`uv run --locked browser_check.py --strict` to fail on **any** difference. The
last Windows run passed the default browser check. Strict mode exited with
code 1. The three engines disagreed with one another on 309 inputs, recorded
in `browser-conflicts.json`. The table counts cases where acceptance, the
URL string or the origin string differed. The last column counts raw differences
where reparsing URLens' absolute URL reproduced both strings.

| Engine       | Raw differences out of 453 | Matched after absolute serialization |
| ------------ | -------------------------: | -----------------------------------: |
| Chromium 141 |                        308 |                                    0 |
| Firefox 142  |                         82 |                                   15 |
| WebKit 26    |                        166 |                                    1 |

On Windows the default and strict runs also compare the exact conflicts with
[the Playwright 1.56.1 baseline](tests/browser_windows.json). Each row stores
the input, base, URLens pair, Chromium pair, Firefox pair and WebKit pair.
Each pair contains href and origin. New, changed or resolved conflicts fail
the check and appear in `browser-changes.json`. Review the before and after
values when upgrading browsers. Strict mode still fails on every raw difference.

`browser-unmatched.json` lists inputs where no single browser reproduced
the full URLens pair. On Windows, 75 had matches for each field separately
(`combination`) and three had no matching href. For code that needs the
current browser's exact result, use `compareBrowser(value, base, result).native`
from the adapter below. It returns null when the browser rejects the input.

This set emphasizes drive letters, file origins and single-letter schemes. The
counts describe these cases on Windows. All three browsers rejected the separate
1,126 invalid host inputs and passed the playground checks.

CI runs the browser suite on Windows Server 2025 and the core verification job
on Linux. To reproduce the
[eight Linux browser disagreements](https://github.com/rohanwani10/URLens/actions/runs/50725841423),
select **Precision → Run workflow → ubuntu-24.04** in GitHub Actions. The same
assertions apply on both platforms. Playwright 1.56.1 cannot install its browser
builds on Ubuntu 26.04.

### Check a URL in the current browser

In **Runtimes**, compare the browser's interpretation of the raw input with the
parser's result. Try `http:/` with base `http://a/a` or `file://server/C:/x`
without a base. The browser adapter also reparses the absolute URL without the
base. A raw difference remains visible even when the absolute URL works.

For browser code, serve [browser.js](web/developers/browser.js) beside the
browser bundle. Use the same input and base for both calls.

```js
import { parse } from "./urlens.js";
import { compareBrowser } from "./browser.js";

const value = "http:/";
const base = "http://a/a";
const result = parse(value, base);
const { differences, compatibleHref } = compareBrowser(value, base, result);
```

`compatibleHref` is null unless reparsing preserves both href and origin
strings. This does not establish origin identity, authorize navigation or fetch
the destination. In particular, distinct opaque origins can both serialize as
`"null"`.

## Scope and limitations

[Python](urlens/core.py) and [JavaScript](js/src/index.js) implement URL
construction and serialization for HTTP(S), WS(S), FTP, file and custom schemes.
[Runtime comparisons](urlens/adapters.py) run separately. The fixtures cover
part of the [WHATWG URL standard](https://url.spec.whatwg.org/). Mixed-direction
labels, unusual Punycode, Unicode versions and blob origins can differ from
browsers. URL setters, mutable URLSearchParams, live blob registries, legacy
encodings and navigation are outside scope.

Both pinned fixture runners include every non-comment row and compare
against upstream expectations. Neither corpus measures the excluded
operations above. Those operations have no measured pass or failure count.

## Integration and deployment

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

The latest Windows run checked 103,235 analysis responses in 120.01 seconds on
one worker with eight persistent clients. Throughput was 860.2 requests/s and
p95 latency was 17.15 ms. This loopback measurement excludes gateway and TLS
costs. Other local checks ran concurrently.

</details>
