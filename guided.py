"""Seeded edge-guided URL mutations with a native Node oracle."""

import json
import random
import subprocess
import sys

from urlens.core import parse

BASE = "https://example.org/a/b"
ORACLE = """
const values = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(values.map(s => {
  try {
    const u = new URL(s, 'https://example.org/a/b');
    return [u.href, u.origin, u.searchParams.toString()];
  } catch (e) {
    if (!(e instanceof TypeError)) throw e;
    return [null, null, null];
  }
})));
"""


def native(values):
    return json.loads(
        subprocess.check_output(
            ["node", "-e", ORACLE], input=json.dumps(values).encode(), timeout=10
        )
    )


def minimize(value, fails):
    """Delete progressively smaller chunks while preserving a failure."""
    width = len(value)
    while width:
        start = 0
        while start + width <= len(value):
            candidate = value[:start] + value[start + width :]
            if fails(candidate):
                value = candidate
            else:
                start += width
        width //= 2
    return value


def fields(value):
    r = parse(value, BASE)
    return [r.get(k) for k in ("href", "origin", "searchParams")]


def measured(value, edges):
    def trace(frame, event, arg):
        if frame.f_globals.get("__name__") != "urlens.core":
            return None
        previous = frame.f_lineno

        def line(frame, event, arg):
            nonlocal previous
            if event == "line":
                edges.add((previous, frame.f_lineno))
                previous = frame.f_lineno
            return line

        return line

    before = sys.gettrace()
    try:
        sys.settrace(trace)
        return fields(value)
    finally:
        sys.settrace(before)


def run(count=2000):
    rng = random.Random(2026)
    seeds = [
        "https://bücher.example/",
        "https://[::1]/",
        "https://127.1/",
        "../",
        "https://u:p@example.org:443/",
        "blob:https://example.org/",
    ]
    tokens = [
        "%2e",
        "%2E.",
        "%FF",
        "%C3%A9",
        "%",
        "/",
        "\\",
        "?",
        "#",
        "@",
        "é",
        "😀",
        "a",
        "0",
        " ",
        "\x00",
        "\t",
        "+",
        "&",
        "=",
        "..",
        ":",
        "例",
    ]
    edges = set()
    rows = []
    for _ in range(count):
        parent = rng.choice(seeds)
        i = rng.randrange(len(parent) + 1)
        value = parent[:i] + rng.choice(tokens) + parent[i + rng.randrange(3) :]
        before = len(edges)
        try:
            actual = measured(value, edges)
        except Exception as error:
            error_type = type(error)

            def crashes(s):
                try:
                    fields(s)
                except Exception as other:
                    return type(other) is error_type
                return False

            raise AssertionError((value, minimize(value, crashes))) from error
        if len(edges) > before:
            seeds.append(value)
        rows.append((value, actual))
    expected = native([v for v, _ in rows])
    for (value, actual), reference in zip(rows, expected, strict=True):
        if actual != reference:
            key = next(i for i in range(3) if actual[i] != reference[i])
            small = minimize(value, lambda s: fields(s)[key] != native([s])[0][key])
            raise AssertionError(
                dict(original=value, actual=actual, native=reference, reduced=small)
            )
    return dict(passed=count, edges=len(edges), corpus=len(seeds), seed=2026)


if __name__ == "__main__":
    print(json.dumps(run()))
