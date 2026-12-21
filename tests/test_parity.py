"""Compare complete results including traces and structured errors."""

import json
import random
import subprocess

from urlens import parse


def test_cross_language_parity():
    rng = random.Random(2026)
    prefixes = ["http://", "file:", "x:", "//", "https:", "foo://", ""]
    tokens = [
        "a",
        "\x00",
        "%ff",
        "?",
        "#",
        "\\",
        "/",
        "@",
        "..",
        ":",
        "[",
        "0",
        "\t",
        "\xe9",
        "\U0001f600",
        "%2e",
        "0x1",
        " ",
        "B",
        "|",
        "\n",
        "%23",
        "]",
    ]
    bases = [None, "https://example.org/x?q", "foo:/bar", "file:///C:/tmp", "a:b"]
    cases = [
        (
            rng.choice(prefixes) + "".join(rng.choices(tokens, k=rng.randrange(18))),
            rng.choice(bases),
        )
        for _ in range(8000)
    ]
    js = """const {parse}=require('./js/lib/index.cjs');
    const pairs=JSON.parse(require('node:fs').readFileSync(0));
    console.log(JSON.stringify(pairs.map(([s,b])=>parse(s,b))))"""
    actual = json.loads(
        subprocess.check_output(
            ["node", "-e", js], input=json.dumps(cases).encode(), timeout=30
        )
    )
    for pair, result in zip(cases, actual, strict=True):
        assert parse(*pair) == result, pair
