# URLens

Offline URL analysis for Code Olympics Winter 2026 · Precision

## Run the test suite

Install uv and Node.js 24. From a fresh checkout, run this single command.

```sh
uv run --locked verify.py
```

uv provisions Python 3.12 and the locked dependencies on first use. The JavaScript
bundles are committed, so verification needs no npm install or running server.
The command runs pytest, measures branch coverage, checks JavaScript syntax and
conformance, and runs seeded fuzz and mutation tests. It writes `report.json`.
See [PrecisionLab](#precisionlab) for the independent fixtures and pass criteria.

## Edge cases

| Input | Expected behavior | Regression test |
| --- | --- | --- |
| Empty URL without a base, malformed IPv6, invalid base | Report the failing source, parser state and error code | [test_inspect_rejects_invalid_urls](tests/test_hostile.py) |
| Ports 65535, 65536 and 100000 | Accept only 65535, including with leading zeros | [test_boundaries](tests/test_precision.py) |
| Octal IPv4 at and above the 32-bit maximum | Normalize the maximum to 255.255.255.255 and reject overflow | [test_boundaries](tests/test_precision.py) |
| `https://trusted.example@0x7f.1:443/x/../y` | Identify 127.0.0.1 as the host and block by policy | [test_ambiguous_authority](tests/test_hostile.py) |
| Million-character path | Return `input-limit` during preprocessing | [test_million_character_path](tests/test_hostile.py) |
| URL, base or comparison with 4096 or 4097 Unicode scalars | Accept 4096 and return HTTP 422 above it | [test_unicode_scalar_limit](tests/test_hostile.py) |
| Allowlist with 33 entries, 255-character entries or non-ASCII entries | Return HTTP 422 | [test_allowlist_limits](tests/test_hostile.py) |
| Malformed JSON, invalid UTF-8 or duplicate keys | Return HTTP 400 | [test_malformed_json](tests/test_hostile.py), [test_duplicate_json](tests/test_precision.py) |
| 32 or 33 nested JSON containers, including empty ones | Allow 32 through JSON validation and reject 33 with HTTP 400 | [test_container_depth](tests/test_hostile.py) |
| JSON body of 2,000,000 or 2,000,001 bytes | Accept the first and return HTTP 413 for the second | [test_request_bytes](tests/test_hostile.py) |

Try `uv run --locked python -m urlens inspect https://example.org:65536`.
The CLI prints the JSON report with error code `port-range` and exits with
status 1. Invalid bases and comparison URLs also cause exit 1. A successfully
parsed URL can still be blocked by policy and exit 0. The HTTP analysis endpoint
reports URL parse errors in the JSON result. See [Design and scope](#design-and-scope)
for browser differences and unsupported operations.

## Integrate the standalone parser

[Developer guide](http://127.0.0.1:8742/developers/) | [Python API](PARSER.md) |
[JavaScript and TypeScript API](js/README.md) | [Release checks](RELEASING.md)

For a source checkout, first [build the release packages](RELEASING.md).
The generated `dist/` directory is excluded from Git. From the project root,
install the package for your language into your application environment.

```sh
python -m pip install ./dist/urlens_parser-1.1.0-py3-none-any.whl
npm install ./dist/urlens-parser-1.1.0.tgz
```

The Python parser uses only idna. The JavaScript package includes its Unicode
tables and supports browser ESM, Node ESM, CommonJS and typed imports. Both
expose URL, parse and validate, with no service calls. The separate optional
Python guard requires Node and application-supplied adapters. Use a clean
environment when upgrading from SDK 1.0.0.

## Run the playground

Start the local server from the repository root.

```sh
uv run --locked uvicorn urlens.api:app --port 8742
```

Open [the playground](http://127.0.0.1:8742/) or
[API docs](http://127.0.0.1:8742/docs). Run
`uv run --locked fuzz.py` to repeat just the fuzz campaign. CI also checks
formatting, Ruff and mypy.

Keep this local developer service on loopback. It has no authentication, tenant
isolation or request rate limits.

## Production API

Docker starts the authenticated API only. See [deployment and monitoring](PRODUCTION.md)
for required credentials, resource limits, isolation and rollback. Build and
exercise an isolated container with temporary test credentials using
`docker build -t urlens:smoke .` followed by `uv run --locked smoke_container.py`.
Run `uv run --locked benchmark.py` for the separate loopback benchmark.
Regression tests cover [production controls](tests/test_production.py) and
[resolution of percent-expanded bases](tests/test_public.py).

## SSRF controls

Open Tests to replay security scenarios in Policy. See
[security coverage and SDK](SECURITY_COVERAGE.md) for installation, lab mappings
and application boundaries. The local API and CLI use supplied observations. The
Python guard supports application-provided resolver and pinned TLS adapters. See
[SSRF enforcement](SSRF.md) for integration requirements, deployment isolation
and limitations.

## Real URL examples

The playground opens with Normalization. Select GitHub for default port
handling. Select Wikipedia for UTF-8 encoding, Google Maps for plus versus
percent-encoded spaces, YouTube for a timestamp parameter, or MDN for relative
resolution with a fragment. Open Compare to compare the pair.
tests/test_public_links.py reads the displayed inputs and checks independent
expectations, policy, replay and Node agreement. No destinations are requested.
These tests do not establish availability or site behavior.

## Demo

1. Choose Normalization. Inspect the removal of port 443 and the parent segment.
   Open Trace and drag the slider. Choose Compare to see the canonical spelling.
2. Choose Loopback. Open Runtimes to compare numeric host handling. Policy
   blocks this destination even if you add it to the allowlist.
3. Select Relative and inspect the inherited authority. Try Invalid port to see
   a structured error. Paste a different base under options and press Analyze.
4. In Evidence verify the JSON, edit a value and verify again. Download the
   original only if its inputs are safe to share. Open Tests for the most recent
   local report.

```sh
uv run python -m urlens inspect ../a --base https://example.org/docs/ --other https://example.org/a --allow example.org > proof.json
uv run python -m urlens check proof.json
uv run python -m urlens diff http://0x7f.1
uv run python -m urlens stats
```

POST JSON to /api/analyze or /api/matrix. Only url is required. The matrix
consumes url and base. POST the complete analysis object to /api/replay. GET
/api/report returns measurements or a message before the first run.

```json
{
  "url": "../a",
  "base": "https://example.org/docs/",
  "other": "https://example.org/a",
  "allow": ["example.org"]
}
```

Invalid URLs are analysis results with ok=false. Invalid request shapes return
422, malformed JSON, duplicate keys or nesting beyond 32 levels 400 and
oversized bodies 413. Each URL, base or comparison is limited to 4096 Unicode
scalar values. POST bodies are capped at 2,000,000 bytes. Supply up to 32 ASCII
hostnames of at most 254 characters. An empty list imposes no host restriction.

## Design and scope

- SpecCore in urlens/core.py implements
  [WHATWG URL](https://url.spec.whatwg.org/) constructor and serialization
  behavior with explicit state transitions over chunks. TraceLens records
  visited states, including path reductions, in execution order. It does not log
  each character or every nonfatal validation warning. Scheme handling covers
  HTTP(S), WS(S), FTP, file including drive letters, hierarchical custom schemes
  and opaque paths. No OS file operations are involved. IPv6 uses ipaddress.
  Domain conversion uses UTS 46 remapping, Unicode checks and Punycode. ASCII
  labels avoid strict DNS length and ACE validation. Unusual mixed-direction
  labels, Unicode version differences, nonstandard ACE and blob origins can
  differ from browsers. Live blob registries, setters, legacy encodings, mutable
  URLSearchParams and browser navigation are outside scope.
- PolyParse in adapters.py invokes Node URL through fixed code with JSON stdin
  and a two-second timeout. Python urlsplit/urljoin provides a second
  independent interpretation. Rows compare acceptance, href and individual
  authority, path and scheme fields. Rows distinguish absent and empty queries
  and fragments. Brackets are restored around Python IPv6 hostnames before
  comparison. Python is a splitter and can accept non-URLs. Missing Node is
  marked unavailable. Runtime disagreements do not vote on correctness.
- PolicyGuard evaluates the parsed record. Require HTTPS, no nondefault port or
  credentials, multi-label DNS syntax, no local suffix or IP literal and
  optional exact host membership after lowercasing and removing a terminal dot.
  Use ASCII Punycode in allowlists. No destination requests, resolution or
  redirects. A static allow cannot guarantee SSRF protection. DNS rebinding,
  public names resolving privately, browser differences and redirects require
  separate enforcement by the network client.
- Equivalence compares complete serialized URLs, preserving query order, percent
  escapes and empty delimiters. Invalid pairs return null. ProofCore uses sorted
  compact ASCII JSON and SHA-256 over a versioned body. Replay recomputes the
  whole document under the installed engine. The checksum is unsigned and cannot
  establish authorship. Inputs, passwords and query values appear in clear text.
  Runtime comparisons and clocks stay outside proofs.
- FastAPI serves a dependency-free JS/CSS client to keep the UI usable without a
  frontend build or CDN. Typer and HTTP share request validation. The Python
  analysis core imports neither presentation layer. Portable AST mutations and
  seeded grammar fuzzing avoid Unix process assumptions and native
  instrumentation on Windows. These measure a narrower range than general
  mutation and coverage-guided fuzzing.

## PrecisionLab

tests/wpt.json is the
[upstream constructor fixture](https://github.com/web-platform-tests/wpt/blob/74846a081d792ea143b2ec6861b4f4e2abed79ca/url/resources/urltestdata.json)
with its license in tests/LICENSE.md. The integrity test pins its bytes. Every
object counts. String comments are metadata. Compare acceptance, serialized href
and supplied getters including origin and searchParams. The runner records
failing indices and inputs. This fixture is one part of WPT.

The second pinned
[IDNA fixture](https://github.com/web-platform-tests/wpt/blob/74846a081d792ea143b2ec6861b4f4e2abed79ca/url/resources/IdnaTestV2.json)
is stored as tests/idna.json. Its object rows exercise domain conversion
directly. An empty mapping is permitted at this layer. HTTP host parsing
independently rejects empty domains. The upstream generator limits coverage of
IPv4-like, STD3 and bidi cases.

Verification enforces zero mismatches, 95% branch coverage per core module and
90% mutation detection. Hypothesis checks round trips and independently computes
dotted decimal from integer bytes. The report contains exact per-mutant changes,
outcomes, measured coverage, runtime versions and the fuzz seed. See
[the rubric audit](PRECISION_AUDIT.md) for mutation methodology and
[development status](DEVELOPMENT_STATUS.md) for remaining limitations and AI
disclosure.
