# Precision evidence

[Judge quick start](README.md#judge-quick-start) · [Integration guide](DEPLOYMENT.md)

## Which checks support each result?

| Claim | Independent check or measurement | Reproduce from the repository root |
| --- | --- | --- |
| Pinned constructors and domain conversion | [Fixture comparison](tests/corpus.py), [byte integrity](tests/test_precision.py), [revision](tests/rev.txt) | `python -m unittest` and `uv run --locked verify.py` |
| Original error positions and size limits | [Scalar offsets](tests/test_stdlib.py), [hostile CLI and HTTP inputs](tests/test_hostile.py), [JS expectations](js/test.mjs) | `python -m unittest` and `node js/test.mjs` |
| Missing Node, field priorities, effective ports and relative bases | [Offline contracts](tests/test_stdlib.py) run with empty PATH and socket guards | `python -m unittest` and `python -m ssrfdiff report` |
| SDK parity, policy and replay | [8,000 comparisons](tests/test_parity.py), [security scenarios](tests/test_security.py), [guard checks](tests/test_guard.py), [evidence checks](tests/test_precision.py) | `uv run --locked verify.py` |
| Fuzz, mutation and branch totals | [Grammar](fuzz.py), [native comparisons](guided.py), [single changes](mutate.py), [coverage selection](verify.py) | Inspect `report.json` after verification |
| Native host differences | [Generated cases](audit_hosts.py) and native Node URL | `uv run --locked audit_hosts.py` with the Node version recorded alongside the result |
| Browser and playground compatibility | [Three-engine runner](js/browser.mjs) and [Windows conflict baseline](tests/browser_windows.json) | Follow [browser setup](README.md#browser-checks), then run `uv run --locked browser_check.py` |
| Package and container checks | [Installed package checks](check_packages.py) and [container smoke test](smoke_container.py) | Follow [build instructions](DEPLOYMENT.md#build-and-check-packages) |
| Local throughput and latency | [Loopback client](benchmark.py) checks responses before counting samples | `uv run --locked benchmark.py --seconds 120` |

## Where the host expectations come from

The [1,126 frozen regressions](tests/host_regressions.json) came from the
offline host audit. The [inventory test](tests/test_host_regressions.py)
checks that each URL still occurs in the generator, checks uniqueness and
counts each error family. Python and all three JS builds must reproduce the
stored codes. Browser checks independently test rejection. Browsers do
not supply URLens error names or offsets.

| URLens code | Cases | Reason for the expectation |
| --- | ---: | --- |
| `domain-idna` | 940 | Domain conversion fails, including bidirectional label and mapping constraints. |
| `invalid-ace` | 122 | An ASCII-compatible encoded label fails validation during Unicode domain processing. |
| `ipv4-range` | 62 | A numeric IPv4 component exceeds its available range. |
| `domain-joiner` | 2 | A joiner lacks the required context. |

Review new cases against the relevant URL or domain rule and an independent
runtime. Keep the original audit result when runtimes disagree. The
[development history](DEVELOPMENT_STATUS.md) records earlier failures.
These locally named cases are separate from the pinned WPT totals.

## Windows measurements, 21 December 2026

Python 3.12.12, Node 24.20.0 and Playwright 1.56.1. Each browser exercised
453 comparisons and 1,126 host rejections. All playgrounds passed.
The browser check reported 309 conflicting inputs, 78 without a complete
pair match and zero changes to the Windows baseline.

| Native browser | Raw differences | Resolved by absolute serialization | Native acceptances of invalid hosts |
| --- | ---: | ---: | ---: |
| Chromium 141.0.7390.37 | 308 | 0 | 0 |
| Firefox 142.0.1 | 82 | 15 | 0 |
| WebKit 26.0 | 166 | 1 | 0 |

The default browser check permits known disagreements. Use `--strict` to
fail on any difference. The separate Node 24 host audit exited 1 with 14
differences across 24,866 cases.

The two-minute benchmark ran one loopback worker with eight persistent
clients. Other local work overlapped the run. These numbers describe this
machine and workload only.

```json
{"route":"analyze","concurrency":8,"seconds":120.01,"requests":139719,"requests_per_second":1164.3,"p95_ms":8.63}
```

The [Precision workflow](.github/workflows/precision.yml) collects browser
JSON in `browser-differences` and the verifier report and short benchmark
in `precision`. The short run covers three workloads and has different
connection behavior from the two-minute run. Compare runs of the same mode.
