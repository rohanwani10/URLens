# URLens development status

## Production hardening

Both SDKs now resolve relative references from the parsed record. External
strings retain the 4096-scalar limit. The authenticated API factory, Docker
entry point, deployment requirements and monitoring are in PRODUCTION.md.
The developer playground remains loopback only. Production and API modules
now participate in the branch gate. Regression tests include authorization,
quota isolation, concurrency recovery, readiness, overload and error redaction.

Two Windows loopback runs completed 540 checked requests each. The benchmark
used one Uvicorn worker, fresh TCP connections and a raised quota. Numbers
are short-run observations and exclude gateway and TLS costs.

| Endpoint | Clients | Requests per run | Requests/s, runs 1 and 2 | p95 ms, runs 1 and 2 |
| --- | ---: | ---: | --- | --- |
| analyze | 1 | 100 | 137.3, 184.0 | 18.64, 16.37 |
| analyze | 8 | 400 | 716.6, 729.3 | 14.04, 13.49 |
| matrix | 4 | 40 | 80.2, 74.1 | 61.74, 64.22 |

The Docker image passed readiness, authentication and Node checks with no
external network, a read-only filesystem and all Linux capabilities dropped.
Both Python distributions and the npm package passed isolated install checks.
Hosted CI, production traffic and sustained multi-worker loads remain untested.

## Prior review before hardening

At 67495cf, verification passed 160 tests and detected 334 of 336 mutations.
Ruff lint, formatting and mypy passed. An independent check found a gap in
both SDKs. A base of https://example.org/ followed by 700 copies of U+00E9
expands from 720 characters to 4,220 when serialized. Resolving child against
the original base works in Python, but both URL.resolve implementations
reject the serialized base at the 4,096-character input limit. The round-trip
property currently generates at most 120 characters after the prefix.
This review made no runtime changes and did not measure concurrent load.

## Competition verification

The original clone of d0914b2 contained only README.md and .gitignore.
The submission now includes the source, tests, pinned fixtures, locked dependencies
and JavaScript bundles. The suite grew from 135 to 160 cases. CLI inspect
preserves the JSON report and exits 1 for invalid input, base or comparison.
JSON validation counts empty containers toward the 32-level limit. Tests
exercise exact size, depth, host, Unicode and numeric boundaries. The test
client now uses httpx2. Parser behavior and upstream fixtures are unchanged.

## Completed

Implemented the Python 3.12 modular monolith, custom constructor and serializer, TraceLens, static PolicyGuard, PolyParse adapters, equivalence and replay, CLI, API and eight web views. See README.md for installation and demos. PRECISION_AUDIT.md maps the engineering evidence to each rubric category.

The original constructor audit fixed 12 mismatches and added file support for the remaining 136 cases. The follow-up added an independent domain fixture, fixed ACE and Unicode handling, improved IPv6 comparison, separated query and fragment deltas, hardened replay and enabled nine mutation families. No upstream expected results were edited. The dashboard and CLI read the generated report. The mandatory command now includes fuzzing and gates on measured targets.

Added five public URL pairs to the playground and mandatory offline regression suite covering GitHub, Wikipedia, Google Maps, YouTube and MDN. Each pair is compared with Node.

Added transport-independent enforcement, a CLI and REST simulator, two Policy Studio examples, an optional Kubernetes egress policy and 56 offline guard tests. The deployment policy has not been applied. The analyzer does not perform DNS or HTTP requests to destinations. Real clients must supply trustworthy adapters as documented in SSRF.md.

Added a frozen application SDK, mandatory per-hop parser agreement, request context and origin checks, a 23-case defensive corpus and a dashboard derived from actual pytest outcomes. The SDK wheel was installed and smoke-tested in an isolated environment. Browser replay confirmed header and parser rejections. See SECURITY_COVERAGE.md for limits.

## Standalone parser 1.1.0

Added typed Python URL objects, the parse and validate entry points, a separate parser wheel, an optional SDK extension and the browser, ESM, CommonJS and TypeScript distribution. The developer guide includes live local parsing, integration recipes and API reference. The browser demo was checked with a relative URL and an invalid port. Both Python distributions passed strict Twine checks. Isolated Python imports and compiled TypeScript consumers passed. No registry upload was made. See RELEASING.md.

## Example dashboard

The playground now opens with a runnable normalization case, ten example buttons, a color-coded output with clickable components, quick checks and compact navigation. The Developer Guide has a dedicated header button. Local browser checks covered desktop and phone layouts, rejected ports, loopback policy, differing comparisons and guide navigation.

Both headers include a shared light and dark mode toggle. The first visit follows the system preference. An explicit choice persists in browser storage. Browser checks covered both pages, mobile layout and reload persistence.

## Verification

Windows, CPython 3.12.12, uv 0.10.5, Node 24.20.0. See report.json for exact changes, outcomes, branch counts and fixture results.

| Check | Result |
| --- | --- |
| pytest | 174 passed, no skips |
| WPT URL constructor | 987 / 987 |
| WPT IDNA conversion | 2,676 / 2,676 |
| SpecCore branches | 130 / 130 |
| Python public API branches | 4 / 4 |
| JavaScript per build (ESM, CommonJS, browser module under Node) | 987 URL and 2,676 domain cases passed |
| Seeded Python and JavaScript result parity | 8,000 / 8,000 |
| API and production branches | 14 / 14 and 26 / 26 |
| Analysis branches | 22 / 22 |
| Guard and simulation branches | 42 / 42 and 2 / 2 |
| Security checks and SDK branches | 16 / 16 and 2 / 2 |
| Named security scenarios | 23 / 23 |
| Mutation detection | 335 / 337 (99.41%) |
| Grammar fuzz | 10,000 passed, seed 2026 |
| Ruff lint, formatting and mypy with untyped bodies checked | Passed |

## Remaining work

Two redundant early range guard mutations survived. Their later numeric checks still reject out-of-range values. The pinned corpora cover a subset of the standard. Extend mixed-script IDNA testing, add coverage-guided fuzzing and browser automation. No network destination access is performed. Static policy cannot guarantee SSRF protection.

## AI assistance

OpenAI Codex implemented the project and conducted the follow-up audit from the supplied brief. Web Platform Tests data and its license are from upstream. No independent human review or competition certification is claimed.
