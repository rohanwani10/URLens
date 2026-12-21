# Precision audit | URLens

This assessment uses the four original weights. Only judges can assign competition points. The pass counts and limitations below describe the submitted implementation.

See [security coverage](SECURITY_COVERAGE.md) for the subsequent strict guard, integration SDK and dashboard regressions.

## Functionality (30%)

The parser, serializer and trace share one code path across FastAPI, Typer and the playground. URL construction and relative resolution pass all 987 object rows of the pinned URL fixture. The separate conversion test covers 2,676 IDNA mappings. No object rows were excluded. Comparison now preserves absent versus empty delimiters and normalizes Python's IPv6 bracket convention. Missing Node returns an unavailable row with no computed delta. The API and CLI reject duplicate evidence keys, and editing the viewer clears a previous verification result. These fixes prevent ambiguous evidence and false comparisons.

Residual risk includes live browser blob origins, mutable URL setters, older character encodings and hosts outside the supplied Unicode fixtures. Comparison with Python is descriptive since it accepts relative and malformed strings. PolicyGuard retains its static verdict. The separate guard handles address pins and redirects using application-provided adapters. The playground evaluates supplied observations offline. See SSRF.md.

## Discipline mastery (30%)

The first domain cross-check found eight mixed ACE-label failures and ten Unicode direction-data failures. The empty mapping also required testing at the conversion boundary. Those corrections preserve the stricter HTTP host requirement. The runner now checks expected fields even when the actual record omits one and records per-field failures.

The suite checks hash-pinned upstream data, independent numeric and DNS boundaries, deterministic replay, malformed and large requests, CLI and REST behavior, and real Node subprocess results. Hypothesis tests normalization and IP representations. A reproducible 10,000-case campaign uses seed 2026. Coverage.py measured 130/130 parser branches and 22/22 analysis branches. This excludes the transport and presentation layers.

### Mutation evidence

The previous suite tested 46 comparison inversions in the parser. The new campaign runs 295 parser and 42 analysis mutations, each in a fresh module namespace. It checks the unmodified module first. Compile and load failures abort the campaign. Parser mutants face the limit, contract, file, form, boundary and both corpus checks. Analysis mutants face policy and evidence assertions. Checks stop at the first failure for each mutation. The harness restores the AST after each change. The record includes the exact source location, change and first outcome.

| Change | Detected | Generated |
| --- | ---: | ---: |
| Invert comparison | 55 | 55 |
| Negate condition | 94 | 94 |
| Swap AND and OR | 46 | 46 |
| Increment integer | 53 | 55 |
| Flip boolean | 12 | 12 |
| Replace right addition operand with left | 36 | 36 |
| Replace appended string with empty string | 7 | 7 |
| Substitute arithmetic operator | 6 | 6 |
| Return None | 26 | 26 |
| **Total** | **335** | **337** |

Detection was 99.41%. Assertions caught 275 changes and runtime exceptions exposed 60. Two integer changes survived and remain in the denominator. Allowing twelve significant digits instead of eleven in the IPv4 helper still exceeds the 32-bit numeric range even in octal. Allowing a six-digit significant decimal port still exceeds 65535. Both later range checks remain active. This is targeted mutation testing. It excludes adapters, UI and test infrastructure. The first expanded run detected 320 of 332 changes. The final denominator changed as domain code and parsed-base resolution evolved.

## Code quality (20%)

The deterministic core has no runtime adapter imports. The test harness now injects candidate parsers, retains individual failures, and avoids mutating production modules in place. The verification command publishes an atomic report, records runtime versions and fails when thresholds are missed. Locked dependencies, Ruff, mypy, CI and a source-only archive support independent reproduction. The web interface has no build dependency. The test transport has a pending Starlette deprecation. Automated browser regression and hosted CI remain follow-up work.

## Innovation (20%)

A single input connects the state trace, normalized record, semantic runtime deltas, destination decision and replayable proof. Demonstrate the loopback preset, compare the numeric hostname in Node and Python, then edit a policy reason in the evidence viewer and verify again. Recalculation detects the edit. The digest is unsigned and provides no author identity. Runtime results and verification timestamps deliberately stay outside deterministic evidence.

## Reproduction

Run `uv run --locked verify.py` in the extracted archive with Node 24. Inspect report.json for the entire campaign and any failing fixture indices. Repeat with `uv run --locked mutate.py` to print the mutation records alone. The dashboard displays the last run. Re-run after code changes.
