"""Frozen rejection expectations from the offline host audit."""

import json
from collections import Counter
from pathlib import Path

import pytest

from audit_hosts import cases
from urlens import parse

CASES = json.loads(Path(__file__).with_name("host_regressions.json").read_text("ascii"))


def test_audit_inventory():
    # Check provenance without deriving any expected rejection from the parser.
    generated = {value for value, base in cases() if base is None}
    assert all(value in generated for value, _ in CASES)
    assert Counter(code for _, code in CASES) == {
        "domain-idna": 940,
        "invalid-ace": 122,
        "ipv4-range": 62,
        "domain-joiner": 2,
    }
    assert len(CASES) == len({value for value, _ in CASES}) == 1126


@pytest.mark.parametrize("value,code", CASES)
def test_host_rejection(value, code):
    result = parse(value)
    assert result["ok"] is False
    assert result["error"] == {
        "position": 8,
        "state": "host",
        "source": "input",
        "code": code,
    }


@pytest.mark.parametrize(
    "host,expected",
    [
        ("xn--.test", "xn--.test"),
        ("xn--tda.é", "xn--tda.xn--9ca"),
        ("\u00adxn--tda.test", "xn--tda.test"),
        ("क्\u200d.test", "xn--11b6iy14e.test"),
    ],
)
def test_host_controls(host, expected):
    assert parse("https://" + host)["href"] == "https://" + expected + "/"


@pytest.mark.parametrize("rtl", ["א", "ا"])
@pytest.mark.parametrize("sibling", ["1", "-"])
@pytest.mark.parametrize("reverse", [False, True])
def test_bidi_siblings(rtl, sibling, reverse):
    labels = [rtl, sibling] if reverse else [sibling, rtl]
    result = parse("https://" + "。".join(labels) + ".test/")
    assert result["ok"] is False
    assert result["error"] == {
        "position": 8,
        "state": "host",
        "source": "input",
        "code": "domain-idna",
    }


def test_bidi_controls():
    assert parse("https://1.example/")["ok"]
    assert parse("https://a1.א/")["href"] == "https://a1.xn--4db/"
    assert not parse("https://1.xn--4db.é/")["ok"]
    assert parse("https://\U0003e8ac.א/")["href"] == "https://xn--t92s.xn--4db/"
