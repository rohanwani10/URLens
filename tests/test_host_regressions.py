"""Frozen rejection expectations from the offline host audit."""

import json
from pathlib import Path

import pytest

from urlens import parse

CASES = json.loads(Path(__file__).with_name("host_regressions.json").read_text("ascii"))


def test_audit_inventory():
    assert len(CASES) == len({value for value, _ in CASES}) == 1126


@pytest.mark.parametrize("value,code", CASES)
def test_host_rejection(value, code):
    result = parse(value)
    assert result["ok"] is False
    assert result["error"] == {"state": "host", "source": "input", "code": code}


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
