"""Offline differential examples. No installations or network access required."""

import argparse
import json
from collections import Counter

from urlens.adapters import matrix

CASES = {
    "numeric loopback with userinfo": "https://trusted.example@0x7f.1:443/x/../y",
    "octal host": "http://0177.0.0.1/",
    "empty delimiters": "https://example.org/?#",
    "encoded parent": "https://example.org/a/%2e%2E/b",
    "relative without base": "../guide",
    "invalid port": "https://example.org:65536",
    "internationalized host": "https://b\u00fccher.example/",
    "IPv6 default port": "https://[::1]:443/",
    "decimal loopback": "http://2130706433/",
    "short IPv4": "http://127.1/",
    "IPv4 overflow": "http://4294967296/",
    "invalid octal": "http://08/",
    "IPv6 compression": "https://[0:0:0:0:0:0:0:1]/",
    "broken IPv6": "http://[:::1]/",
    "IPv6 repeated port": "https://[::1]:4:3/",
    "repeated port": "http://x:1:2/",
    "non-default port": "https://example.org:8443/",
    "port zero": "http://example.org:0/",
    "HTTP default port": "http://example.org:80/",
    "multiple at signs": "https://a@b@x/",
    "backslash authority": "https://example.org\\@other.example/",
    "escaped hostname": "https://%65xample.org/",
    "encoded slash in host": "https://a%2Fb/",
    "fullwidth dot": "https://example\uff0eorg/",
    "invalid joiner": "https://a\u200d.test/",
    "embedded tab": "https://exa\tmple.org/",
    "path NUL": "https://example.org/a\0b",
    "encoded separator": "https://example.org/a%2Fb",
    "malformed percent": "https://example.org/%zz",
    "fragment only": "#part",
    "relative encoded parent": "%2e%2e/guide",
    "network path": "//other.example/docs",
}
BASES = {
    "fragment only": "https://example.org/docs/?q=1",
    "relative encoded parent": "https://example.org/docs/",
    "network path": "https://example.org/docs/",
}


def report():
    counts: Counter[str] = Counter()
    unavailable = set()
    cases = []
    for name, url in CASES.items():
        base = BASES.get(name)
        rows = matrix(url, base)
        for runtime, row in rows.items():
            if row["differences"] is None:
                unavailable.add(runtime)
            else:
                counts.update(d["severity"] for d in row["differences"])
        cases.append({"name": name, "input": url, "base": base, "runtimes": rows})
    return {
        "field_counts": dict(counts),
        "unavailable": sorted(unavailable),
        "cases": cases,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=["report"])
    cli.parse_args()
    print(json.dumps(report(), indent=2))
