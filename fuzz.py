"""Deterministic grammar-fragment fuzzing with replay checks."""

import json
import random

from urlens.analysis import analyze
from urlens.api import replay
from urlens.core import parse


def run(n=10000):
    if not __debug__:
        raise RuntimeError("Assertions disabled")
    rng = random.Random(2026)
    tokens = [
        "@",
        "%",
        "%2e",
        "%FF",
        "?",
        "#",
        "[",
        "]",
        "::",
        "/",
        "\\",
        "..",
        "0xff",
        "0",
        "a",
        "1",
        " ",
        "\x00",
        "\t",
        "\u200c",
        "☃",
        "ß",
        "。",
        "\U0010ffff",
        ":65536",
    ]
    for _ in range(n):
        value = rng.choice(["https://", "//", "ftp:", "x:", "x://", ""]) + "".join(
            rng.choices(tokens, k=rng.randrange(40))
        )
        proof = analyze(value, "https://a.test/path")
        assert replay(proof), repr(value)
        result = proof["result"]
        assert type(result["ok"]) is bool, value
        if not result["ok"]:
            error = result["error"]
            assert error["code"] and error["state"] == result["trace"][-1], value
            assert error["source"] == "input", value
            assert type(error["position"]) is int and 0 <= error["position"] <= len(
                value
            ), value
        else:
            href = proof["result"]["href"]
            assert parse(href).get("href") == href, (value, href, parse(href))
    return {"passed": n, "seed": 2026}


if __name__ == "__main__":
    print(json.dumps(run()))
