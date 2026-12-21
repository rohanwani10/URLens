"""Exercise the same links served to the playground, without navigating."""

import json
import re
import socket
from pathlib import Path

import pytest

from urlens.adapters import matrix
from urlens.analysis import analyze
from urlens.api import replay

HTML = Path("web/index.html").read_text(encoding="utf-8")
LINKS = json.loads(
    re.search(r'<script[^>]*id="public-links"[^>]*>(.*?)</script>', HTML, re.S)[1]
)
EXPECTED = {
    "GitHub": ("https://github.com/python/cpython/blob/main/README.rst", True),
    "Wikipedia": ("https://en.wikipedia.org/wiki/S%C3%A3o_Paulo", True),
    "Google Maps": ("https://www.google.com/maps/search/?api=1&query=New+York", False),
    "YouTube": ("https://www.youtube.com/watch?v=jNQXAC9IVRw&t=10s", False),
    "MDN": ("https://developer.mozilla.org/en-US/docs/Web/API/URL#examples", True),
}


@pytest.mark.parametrize("name", EXPECTED)
def test_public_link(name, monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr(socket, "getaddrinfo", offline)
    monkeypatch.setattr(socket.socket, "connect", offline)
    [(_, url, base, other, _)] = [row for row in LINKS if row[0] == name]
    href, equal = EXPECTED[name]
    proof = analyze(url, base or None, other)
    assert proof["result"]["href"] == href
    assert proof["policy"] == {"decision": "allow", "reasons": []}
    assert proof["comparison"]["equal"] is equal
    assert proof["comparison"]["differences"] == ([] if equal else ["query"])
    if name == "Google Maps":
        assert (
            proof["comparison"]["second"]["searchParams"]
            == proof["result"]["searchParams"]
        )
    assert replay(proof)
    assert matrix(url, base or None)["Node"]["delta"] == []
    assert matrix(other, base or None)["Node"]["delta"] == []
