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
}


def report():
    counts: Counter[str] = Counter()
    unavailable = set()
    cases = []
    for name, url in CASES.items():
        rows = matrix(url)
        for runtime, row in rows.items():
            if row["differences"] is None:
                unavailable.add(runtime)
            else:
                counts.update(d["severity"] for d in row["differences"])
        cases.append({"name": name, "input": url, "runtimes": rows})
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
