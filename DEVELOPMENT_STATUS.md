# URLens development status

## Documentation scope

The [README](README.md) now covers judging, limitations, integration and deployment.
The Python package build extracts its parser and guard descriptions from the README.
The npm package retains its own README. Runtime behavior and fixtures are unchanged.

## Local benchmarks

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
