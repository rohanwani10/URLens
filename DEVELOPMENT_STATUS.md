# URLens development status

## Submission README update, 21 December 2026

Added explicit Precision discipline, setup/run/test instructions, design decisions
and AI-tool disclosure to the README. Preserved the existing live API guide,
measured results, strict-check failures and limitations. No parser, adapter,
UI, fixture or test assertion changed.

- Windows, Python 3.12.12 and Node 24.20.0: `uv run verify.py` started and
  passed 987/987 WPT URL constructors and 2,676/2,676 IDNA cases. Pytest
  stalled after 55 passed items. An isolated reproduction of
  `tests/test_guard.py::test_offline_surfaces` timed out in Windows asyncio's
  internal socket-pair `accept()` during TestClient startup in this sandbox.
  Both runs were interrupted; the full verification did not complete and
  `report.json` retained its `running` state. No new full-suite pass is claimed.
- `uv run python -m unittest`: 15 tests passed, including both pinned corpora.
- `node js/test.mjs`: 987 constructor, 2,676 domain and 1,126 host regression
  cases passed in ESM, CommonJS and browser-module builds, with no failures.
- Rerun `uv run verify.py` in a normal local terminal for a fresh full report.

## Live API quick start

The README now links to the deployed playground, Swagger UI, developer guide
and OpenAPI schema. All four returned HTTP 200 without authentication.
PowerShell and curl requests to `POST /api/analyze` returned
`https://trusted.example@127.0.0.1/y` and the policy decision `block`.
The Playwright installation command passed a dry run. With Python 3.12.12
and Node 24.20.0, `uv run verify.py` passed 1,355 tests and 23 subtests
and detected 403/403 mutations. Only documentation changed.

## SDK packaging follow-up, 21 December 2026

The builder now reads the Python parser and guard sections from DEPLOYMENT.md.
`uv run --locked build_sdk.py` produced both wheels and source archives.
Both wheel descriptions were checked. The isolated Python and TypeScript
package checks passed, followed by 1,355 tests, 23 subtests and 403/403
detected mutations in `uv run verify.py`.

## Judge follow-up and regression replay, 21 December 2026

Port parsing now separates the first colon outside IPv6 brackets after
userinfo. Python and the three JS builds agree on repeated separators.
The 32-case offline report includes relative bases, effective port comparisons
and native exception types. See [evidence](EVIDENCE.md) for sources, measured
browser conflicts and the two-minute benchmark. Extended integration notes
moved to [the deployment guide](DEPLOYMENT.md). No fixture or baseline changed.

- Python 3.12.7 ran 15 unittest methods in 0.968 s. All 987 constructors and
  2,676 IDNA rows passed. The missing-Node subprocess also passed.
- Python 3.12.12 and Node 24.20.0 passed `uv run verify.py` with 1,355 tests,
  23 subtests, 100% branches across the ten measured modules, 10,000 seeded
  cases, 2,000 guided comparisons and 403/403 mutations detected. The first
  implementation left four survivors. Added offset tests and simplified the
  bracket check. One intermediate guard run returned `parser-unavailable`
  instead of `unsupported-redirect`. The isolated rerun passed with the
  original assertions, timeout and guard logic.
- The offline report counted 14 high, 8 medium and 20 low field differences
  with both runtimes available. The Node 24 strict host audit still exits 1
  with 14 differences. Default Windows browser checks passed with 309
  conflicting inputs and zero baseline changes. No new Node 26 result claimed.

## Precision review follow-up, 21 December 2026

The standalone Python parser now uses standard-library logic and bundled
Unicode 18 mapping and joining data generated from idna 3.22. Its license
is included. Python and JavaScript failures expose original scalar positions.
The eight-case offline comparison adds per-field priorities, validation
guidance and explicit missing-runtime handling. The parser remains independent
of runtime comparisons. No upstream fixtures or browser baselines changed.

- Python 3.12.7 `python -m unittest` passed 12 tests in 0.407 s. The same
  suite passed with `-S` in 0.391 s. Both executed all 987 constructor and
  2,676 domain rows with zero failures. The report worked with Node absent.
- Python 3.12.12 with Node 24.20.0 and 26.15.1 passed verification. Pytest
  reported 1,352 tests plus 13 subtests (1,365 JUnit entries), zero skips.
  All ten measured modules reached 100% branch coverage. The first offset
  implementation left 25 of 413 mutants alive. After simplifying offset
  calculation and extending the mutation checks, all 398 core and analysis
  mutations were detected. The Unicode module has branch and fixture checks
  but is outside the mutation targets.
- Both fuzz runs retained seed 2026 (10,000 grammar and 2,000 guided cases).
  All 23 security scenarios passed. The strict 24,866-input audit found
  zero differences on Node 26.15.1 and 14 on Node 24.20.0.
- The Windows browser run passed all three playgrounds with zero snapshot
  changes. Raw differences out of 453 remain 308 Chromium, 82 Firefox and
  166 WebKit. There were 309 conflicting and 78 unmatched inputs.
- Installed wheel and TypeScript ESM/CommonJS checks passed, including a
  parser-only install without idna. Ruff and mypy passed. Docker was not
  rerun after moving application requirements to the app extra.


## Windows browser regression checks

The browser harness now checks the exact 309 conflicting inputs and outputs
against a snapshot of the prior Windows report, including resolved conflicts.
The snapshot measures changes only. It cannot establish parser correctness.
The parser and upstream fixtures are unchanged by this work.

Local verification with Python 3.12.12 and Node 24.20.0 passed 1,340 tests
with zero skips, all measured branches and 357/357 mutations. Default
Playwright passed with zero snapshot changes. Strict mode exited 1 with
308 Chromium, 82 Firefox and 166 WebKit differences out of 453 cases each.
All three playgrounds and 1,126 host cases per browser passed.

The new browser-unmatched.json report identified 75 pairs matched only
field by field and three hrefs matched by no browser. The latter were
`file:..` against `file:///C:` and `./C|/..` against `file://server/a` and
`file:///`. Both SDKs agreed with Node on all three.

## Domain-wide bidirectional validation and strict checks

Both parsers now validate every nonempty sibling label in a bidirectional
domain after Unicode mapping and Punycode decoding. Eight new negative
cases cover numeric and hyphen siblings of Hebrew and Arabic labels.
Controls cover valid siblings, decoded RTL labels and newer Plane 3
characters. The original upstream fixtures and strict comparisons remain intact.

The strict replay passed all 24,866 cases on Node 26.15.1. The previous
runtime, Node 24.20.0, accepted 14 inputs rejected by both SDKs. The
version-specific reports retain both results. A new CI job uses the pinned
runtime for this audit alongside the existing Node 24 jobs. Hosted execution
of these changes is pending.

All 309 inputs differing from at least one native browser also produced
conflicting answers between browsers. The new browser-conflicts.json
shows each engine's unmodified result. For an empty reference against
`file:///C:/x`, Chromium and WebKit returned origin `file://` and Firefox
returned `null`. The strict command still exited 1 with 308 Chromium,
82 Firefox and 166 WebKit differences. The default browser job passed locally.

Rebuilt the local SDK 1.0.0 wheel with README metadata and verified all
eight payload files remained byte-identical. The original is preserved in
`dist/originals/`. The unchanged wildcard Twine check passed all five
archives. Docker, isolated packaging, both benchmarks and the default suite
passed locally. The sustained loopback run under concurrent testing checked
103,235 responses in 120.01 seconds at 860.2 requests/s with 17.15 ms p95.

## Local test rerun on e48e643

Windows, Python 3.12.12 and Node 24.20.0. Default verification passed
1,331 tests with no skips and detected 352/352 mutations. The default
browser suite, bundle rebuild, CLI examples, lint, formatting, typing,
Docker smoke test and isolated package checks passed. Strict comparisons
still exited 1 with six Node differences and 308 Chromium, 82 Firefox
and 166 WebKit differences. The Ubuntu replay was not rerun.

The wildcard Twine check failed on an older local 1.0.0 SDK wheel missing
its long description and content type. All four newly built Python 1.1.0
distributions passed strict validation. Both loopback benchmarks passed.
The 120.01-second run checked 62,670 responses at 522.2 requests/s and
28.0 ms p95 while other tests ran concurrently.

## README refresh

Rechecked the documentation against the CLI, production routes and saved
browser reports. The README now separates default verification from strict
comparisons and clarifies probe and metrics authentication. A fresh
`uv run verify.py` on Python 3.12.12 and Node 24.20.0 passed all 1,331 tests
with zero skips and detected all 352 mutations. This documentation update
did not change runtime behavior, fixtures or tests.

## Mutation and browser compatibility follow-up

All 352 mutations were detected. The three former survivors failed explicit
assertions. The numeric test observes integer conversion so it can distinguish
early rejection of 12 octal digits or six port digits from a later range
error. It also checks the largest valid values with leading zeros. A mixed
Unicode host containing `xn--_-bga` exercises non-strict STD3 handling for
decoded `_é`. Of all 352 mutations, 278 failed assertions and 74 raised
other exceptions. The mutation operators and pass thresholds are unchanged.

Fourteen independent boundary cases cover drive letters, file hosts,
custom schemes, relative paths and an invalid joiner. The browser adapter
runs separately from the parsers. It exposes native results and checks
whether the serialized absolute URL preserves href and origin strings.
The playground displays the original difference even if this second check
passes. All 453 comparisons per engine include checks of the adapter.

| Windows engine | Raw differences | Reproduced via absolute URL | Still incompatible |
| --- | ---: | ---: | ---: |
| Chromium 141 | 308 | 0 | 308 |
| Firefox 142 | 82 | 15 | 67 |
| WebKit 26 | 166 | 1 | 165 |

The strict browser command still exits 1. No engine-specific result replaces
the standard parser output. The separate strict 24,866-input replay still
exits 1 for the six native Node differences documented below. The two SDKs
agree throughout. All three engines passed the playground checks including
the new browser comparison and rejected all 1,126 host regression cases.

The Docker smoke test, isolated SDK installation checks, lint, formatting
and mypy passed again. An eight-client loopback rerun checked 124,170
responses in 120.01 seconds (1,034.7 requests/s, p95 12.16 ms) with
persistent connections and a raised quota. Other local checks overlapped
the run. These figures do not establish a production throughput limit.

## Host audit follow-up

The 1,126 frozen inputs match the original audit in order. Each has an
explicit host rejection code, tested by Python and all three JavaScript
builds. Before the fixes, 230 Python cases and 938 cases per JavaScript
build failed. All now pass. Valid controls cover entirely ASCII hosts,
valid Punycode in Unicode domains and a valid contextual joiner.

The ASCII shortcut now applies to the whole domain. Both SDKs validate
mapped Punycode labels, distinguish joiner-only failures from other IDNA
errors and reject an overflowing IPv4 component before parsing later ones.
Existing assertions, fixture bytes and strict checks were preserved.

`uv run audit_hosts.py` replayed 24,866 inputs. SDK acceptance, href,
origin, serialized search parameters and error codes agreed throughout.
The strict replay exited 1 with six native Node differences in
`dist/testcase-replay.json`. All 1,126 inputs were rejected by native
Chromium, Firefox and WebKit and passed their browser SDK checks.

The six labels combine U+05D0, U+0627 or U+0661 with U+094D and a final
U+200C or U+200D. The final joiner has bidi class BN, which cannot end an
RTL label. U+0661 also has an invalid starting class. The SDKs retain
rejection under [RFC 5893 section 2](https://www.rfc-editor.org/rfc/rfc5893#section-2)
and [UTS #46](https://www.unicode.org/reports/tr46/#Validity_Criteria).
The separate 453-case browser comparison still fails strict equality
with the counts below. The default browser gate and playground flows pass.

The rebuilt image passed the isolated Docker smoke test. Rebuilt Python
and npm packages passed isolated installation and consumer tests. The
short benchmark checked 540 responses with p95 latencies of 20.52 ms
(one analysis client), 14.00 ms (eight) and 58.89 ms (four matrix clients).

## Original offline testcase audit before fixes

The default verification rerun passed 185 tests, 23 security scenarios and
both seeded fuzz runs. Strict browser checks again exited 1 with the same
per-engine counts recorded below. No parser or test assertions changed.

An additional 24,866 generated cases compared acceptance, href, origin and
serialized search parameters across Python, the CommonJS build and Node 24.20.0.
All 10,985 relative-reference and 49 blob cases agreed. The 5,832 numeric
host cases agreed on these fields but produced 62 SDK error-code differences.
Among 8,000 Unicode host cases, 69 were accepted only by Python, 38 by both
SDKs but rejected by Node, and 6 only by Node. A further 951 rejections had
different SDK error codes. The follow-up above records the disposition
of all 113 acceptance discrepancies.

Local audit output `dist/testcase-audit.json` contains all 1,126 differences
with escaped input and actual results. This is a separate one-off audit,
outside the default suite. Examples include `https://\u00adxn--a.test/`
(Python alone accepts) and `https://a\u3002xn--.test/` (Node alone rejects).

## Hackathon follow-up

Both SDKs now apply the 4,096-scalar input limit before parsing. Blob origin
extraction uses the already checked, percent-expanded path internally.
The old 705-character failure now returns `https://example.org` in both
SDKs. Regression tests cover 679 and 680 copies of é, 4,071 emoji and
oversized raw inputs. Upstream fixtures and the original assertions are intact.

The default verification command now also runs a seeded Python parser
fuzzer that retains new line transitions, compares results with native Node
and reduces counterexamples. The optional Playwright job runs separately
from core verification. The webhook registration preview demonstrates
offline partner allowlisting in FastAPI. It performs no delivery.

## Browser results on Windows

Both SDKs agreed with native Node on all 453 inputs. All three engines
passed the playground flows for normalization, rejection, recovery, evidence
verification and tampering. The SDKs matched every field on which the three
engines agreed unanimously. Strict cross-engine equality failed. Only 144
cases matched all three browsers on both href and origin.

| Playwright engine | Cases differing from URLens | href differences | Origin differences |
| --- | ---: | ---: | ---: |
| Chromium 141.0.7390.37 | 308 | 184 | 307 |
| Firefox 142.0.1 | 82 | 82 | 0 |
| WebKit 26.0 | 166 | 12 | 166 |

Counts overlap. The set intentionally emphasizes file paths and single-letter
schemes. Chromium treated many `x:` references as Windows drives. Chromium
and WebKit returned `file://` for many origins where Node and URLens returned
`null`. Firefox dropped some file hosts. Chromium also accepted a joiner
in nine host cases rejected by the other engines. These results describe
the tested versions and inputs only. The default CI gate checks native
Node and unanimous browser fields independently. Use `--strict` to reproduce
the per-engine failures. All mismatches are recorded in browser JSON reports.

## Local benchmarks

Two Windows loopback runs completed 540 checked requests each. The benchmark
used one Uvicorn worker, fresh TCP connections and a raised quota. Numbers
are short-run observations and exclude gateway and TLS costs.

| Endpoint | Clients | Requests per run | Requests/s, runs 1 and 2 | p95 ms, runs 1 and 2 |
| --- | ---: | ---: | --- | --- |
| analyze | 1 | 100 | 137.3, 184.0 | 18.64, 16.37 |
| analyze | 8 | 400 | 716.6, 729.3 | 14.04, 13.49 |
| matrix | 4 | 40 | 80.2, 74.1 | 61.74, 64.22 |

A separate 120.02-second Windows run with eight persistent loopback clients
checked 114,691 analysis responses on one worker (955.6 requests/s,
13.87 ms p95, raised quota). The initial sustained test using a fresh
connection per request exhausted Windows ephemeral ports (10048). Sustained
mode now reuses connections. The short benchmark above still opens fresh
connections.

In earlier testing the Docker image passed readiness, authentication and Node checks with no
external network, a read-only filesystem and all Linux capabilities dropped.
Both Python distributions and the npm package were rebuilt after the blob
fix and passed isolated installation and consumer checks.
The [first hosted browser run](https://github.com/rohanwani10/URLens/actions/runs/50725348614)
passed verification but failed during Playwright installation. The browser
job failed because Playwright 1.56.1 does not support Ubuntu 26.04.
The [Ubuntu 24.04 rerun](https://github.com/rohanwani10/URLens/actions/runs/50725841423)
installed the browsers and passed all playground checks but failed the
unanimous browser gate on eight fields. For example, all three Linux browsers
resolved `..` against `file:///C:` to `file:///`. Node and URLens preserved
the drive as `file:///C:/`. Push and pull request browser checks now target
Windows Server 2025 for the Windows drive-letter corpus. Select Ubuntu 24.04
in Run workflow to reproduce the Linux failures with all assertions enabled.
The separate verification and Docker job stays on Linux. Local verification
passed 1,331 tests and detected 352 of 352 mutations after the workflow change.
Production traffic and sustained multi-worker loads remain untested.

## Verification

Windows, CPython 3.12.12, uv 0.10.5, Node 24.20.0 and 26.15.1. See report.json for the Node 26 run.

| Check | Result |
| --- | --- |
| pytest | 1,340 passed, no skips |
| Host regressions | 1,126 / 1,126 in Python and per JavaScript build |
| WPT URL constructor | 987 / 987 |
| WPT IDNA conversion | 2,676 / 2,676 |
| SpecCore branches | 144 / 144 |
| Python public API branches | 4 / 4 |
| JavaScript per build (ESM, CommonJS, browser module under Node) | 987 URL and 2,676 domain cases passed |
| Seeded Python and JavaScript result parity | 8,000 / 8,000 |
| API and production branches | 14 / 14 and 26 / 26 |
| Analysis branches | 22 / 22 |
| Guard and simulation branches | 42 / 42 and 2 / 2 |
| Security checks and SDK branches | 16 / 16 and 2 / 2 |
| Named security scenarios | 23 / 23 |
| Mutation detection | 357 / 357 (100%) |
| Guided differential fuzz | 2,000 passed, 294 line transitions, 35 corpus entries, seed 2026 |
| Grammar fuzz | 10,000 passed, seed 2026 |
| Ruff lint, formatting and mypy with untyped bodies checked | Passed |

## Remaining work

Track cross-engine differences on other platforms, expand mixed-direction IDNA checks across Unicode
versions and measure multi-worker deployments. No input destinations were
fetched. Static policy cannot guarantee SSRF protection.
