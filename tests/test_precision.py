import json
import socket
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from typer.testing import CliRunner

from urlens import core
from urlens.__main__ import cli
from urlens.adapters import matrix
from urlens.analysis import analyze
from urlens.api import app, replay
from urlens.core import parse

from .corpus import run


@pytest.mark.parametrize(
    "value,base,href,origin",
    json.loads(Path(__file__).with_name("browser_boundaries.json").read_text("ascii")),
)
def test_browser_boundaries(value, base, href, origin):
    result = parse(value, base)
    assert result["ok"] == (href is not None)
    assert result.get("href") == href
    assert result.get("origin") == origin


def test_numeric_conversion_budget():
    """Check work done before range rejection, including stripped leading zeros."""
    converted = []

    def observe(text, radix=10):
        converted.append((text, radix))
        return int(text, radix)

    # Only instrument the parser's conversions. The public range errors alone
    # cannot distinguish early rejection from converting an oversized integer.
    with patch.object(core, "int", observe, create=True):
        assert core.parse("http://0100000000000/")["error"]["code"] == "ipv4-range"
        assert core.parse("https://x:100000/")["error"]["code"] == "port-range"
        assert converted == []
        assert core.parse("http://0037777777777/")["href"] == "http://255.255.255.255/"
        assert core.parse("https://x:00065535/")["href"] == "https://x:65535/"
        assert converted == [("37777777777", 8), ("65535", 10)]


def test_wpt():
    result = run()
    assert not result["failures"], result
    assert sum(result[k] for k in ("passed", "unsupported")) == 987


BOUNDARIES = [
    ("http://037777777777", "http://255.255.255.255/"),
    ("http://040000000000", None),
    ("http://0100000000000", None),
    ("https://x:100000", None),
    ("https://x:00065535", "https://x:65535/"),
    ("http://0xffffffff", "http://255.255.255.255/"),
    ("http://0x100000000", None),
    ("http://09", None),
    ("https://1.2.3.256", None),
    ("http://1.2.65535", "http://1.2.255.255/"),
    ("http://1.2.65536", None),
    ("http://256.1", None),
    ("http://1.2.3.4.5", None),
    ("https://x:65535", "https://x:65535/"),
    ("https://x:65536", None),
    ("https://x:000", "https://x:0/"),
    ("http://[fe80::1%lo]", None),
    ("https://%ff", None),
    ("http://a\u200db", None),
    ("file:///a", "file:///a"),
    ("file://user@host/a", None),
    ("child", None),
    ("https://x/%2e%2e/a?#", "https://x/a?#"),
    ("x:a b #", "x:a b%20#"),
    ("http://" + "1" * 4000, None),
    ("https://x:" + "9" * 4000, None),
    ("\ud800", None),
]


@pytest.mark.parametrize("url,expected", BOUNDARIES)
def test_boundaries(url, expected):
    assert parse(url).get("href") == expected


def test_limits():
    assert parse("x:" + "a" * 4094)["ok"]
    assert not parse("x:" + "a" * 4095)["ok"]
    assert parse("/", "bad")["error"]["source"] == "base"
    assert parse("https://x:wrong")["error"]["state"] == "port"
    assert parse("https://x/a/../")["trace"] == [
        "input",
        "preprocess",
        "scheme",
        "authority",
        "host",
        "path",
        "shorten",
        "serialize",
    ]


@settings(max_examples=500, deadline=None, derandomize=True)
@given(st.sampled_from(["https://", "ftp://", "a:", "x://", ""]), st.text(max_size=120))
def test_roundtrip(prefix, s):
    result = parse(prefix + s, "https://example.org/")
    if result["ok"]:
        href = result["href"]
        assert parse(href).get("href") == href


@given(st.integers(0, 2**32 - 1))
@settings(derandomize=True)
def test_radix(n):
    expected = ".".join(str(i) for i in n.to_bytes(4, "big"))
    for x in (str(n), hex(n), "0" + format(n, "o")):
        assert parse("http://" + x)["record"]["hostname"] == expected


def test_policy(monkeypatch):
    def denied(*args):
        raise AssertionError

    monkeypatch.setattr(socket, "getaddrinfo", denied)
    for x in [
        "bad",
        "http://example.org",
        "https://a@b.com",
        "https://example.org:81",
        "https://0177.1",
        "https://[::ffff:127.0.0.1]",
        "https://localhost",
        "https://x.local",
        "https://8.8.8.8",
        "https://a_b.org",
        "https://a.org..",
    ]:
        assert analyze(x)["policy"]["decision"] == "block"
    assert (
        analyze("https://example.org.", allow=["EXAMPLE.ORG"])["policy"]["decision"]
        == "allow"
    )
    assert (
        analyze("https://x.example.org", allow=["example.org"])["policy"]["decision"]
        == "block"
    )


def test_evidence():
    proof = analyze("../x", "https://X.org/a/b", "https://x.org:443/x")
    assert proof["comparison"]["equal"] and replay(proof)
    assert proof == analyze("../x", "https://X.org/a/b", "https://x.org:443/x")
    proof["policy"]["decision"] = "block"
    assert not replay(proof)
    assert analyze("x:a", other="x:a?")["comparison"]["differences"] == ["query"]
    assert analyze("bad", other="bad")["comparison"]["equal"] is None


def test_matrix():
    rows = matrix("http://0x7f.1:80")
    assert rows["Node"]["delta"] == []
    assert "hostname" in rows["Python"]["delta"]
    assert matrix("http://[")["Node"]["result"] == {"ok": False}


def test_api():
    with TestClient(app) as c:
        assert c.get("/").status_code == 200
        assert c.get("/api/report").is_success

        def send(url):
            return c.post("/api/analyze", json={"url": url})

        result = send("https://example.org").json()
        assert c.post("/api/replay", json=result).json()["verified"]
        assert not c.post("/api/replay", json={}).json()["verified"]
        assert send("a" * 4097).status_code == 422
        assert c.post("/api/analyze", content=b"!" * 2000001).status_code == 413
        assert c.post("/api/analyze", content=b'{"url":"\\ud800"}').status_code == 400
        assert c.post("/api/matrix", json={"url": "x:a"}).is_success


def test_cli():
    runner = CliRunner()
    result = runner.invoke(cli, ["inspect", "https://example.org"])
    assert json.loads(result.stdout)["result"]["ok"]
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile(delete=False, dir=".", suffix=".tmp") as tmp:
        from pathlib import Path

        path = Path(tmp.name)
    path.write_text(result.stdout)
    try:
        assert runner.invoke(cli, ["check", str(path)]).exit_code == 0
    finally:
        path.unlink()


def test_file_and_form():
    assert parse("a", "file:///C:")["href"] == "file:///C:/a"
    assert parse("file:///C:/a/../../b")["href"] == "file:///C:/b"
    assert parse("https://x/?s=+%20%FF&&t=~")["searchParams"] == "s=++%EF%BF%BD&t=%7E"
    assert parse("blob:https://x:444/id")["origin"] == "https://x:444"
    assert analyze("file:///a")["policy"]["decision"] == "block"


def test_fixture_integrity():
    import hashlib
    from pathlib import Path

    assert (
        hashlib.sha256(Path("tests/wpt.json").read_bytes()).hexdigest()
        == "3a3b289969b327a7801c62cc05001a441bb4b8acd64ef33c4b8b761f04640af3"
    )


def test_domain_corpus():
    import hashlib
    from pathlib import Path

    from .corpus import run_idna

    assert (
        hashlib.sha256(Path("tests/idna.json").read_bytes()).hexdigest()
        == "84de621e5239676e59e5a3e68ef3e2b1acde9da5480a633d2ef446ef03238b76"
    )
    assert run_idna() == {"passed": 2676, "failures": []}


def test_parser_contract():
    # A decoded RTL label requires bidi checks even on its ASCII siblings.
    assert not parse("https://1.xn--4db.é/")["ok"]
    # Decoded "_é" is permitted by non-strict URL host processing. Include
    # another Unicode label so the all-ASCII shortcut cannot mask this case.
    result = parse("https://xn--_-bga.é/")
    assert result["ok"] and result["href"] == "https://xn--_-bga.xn--9ca/"
    assert not parse("!https://example.org")["ok"]
    assert parse("https://a/a!")["href"] == "https://a/a!"
    assert parse("https://a/C:/../b")["href"] == "https://a/b"
    assert parse("https://a/c|/")["href"] == "https://a/c|/"
    assert parse("http://1.2.3.4.5")["error"]["code"] == "ipv4-parts"
    assert parse("https://xn--a-\u00e4.pt")["error"]["code"] == "invalid-ace"
    assert not parse("https://\u00e9%25.example")["ok"]
    assert parse("https://\u05d0.example")["href"] == "https://xn--4db.example/"
    assert not parse("https://a\u05d0.example")["ok"]
    assert parse("http://0x100000000000")["error"]["code"] == "ipv4-range"


def test_policy_contract():
    def reasons(host):
        return analyze("https://" + host)["policy"]["reasons"]

    assert reasons("0x7f.1") == ["non-public-ip"]
    assert reasons("[::1]") == ["non-public-ip"]
    assert reasons("224.0.0.1") == ["non-public-ip"]
    assert reasons("8.8.8.8") == ["ip-literal"]
    assert reasons("example.org..") == ["invalid-destination"]
    assert reasons("a" * 63 + ".org") == []
    assert reasons("a" * 64 + ".org") == ["dns-syntax"]
    prefix = ("a" * 63 + ".") * 3
    assert reasons(prefix + "b" * 61) == []
    assert reasons(prefix + "b" * 62) == ["dns-syntax"]
    assert analyze("https://x.test", other="invalid")["comparison"]["equal"] is None
    assert analyze("invalid", other="https://x.test")["comparison"]["equal"] is None
    assert replay(analyze("https://b\u00fccher.example/", allow=["X.TEST.", "x.test"]))


def test_matrix_ipv6():
    rows = matrix("https://[2001:db8::1]/?x#y")
    assert rows["Python"]["delta"] == []
    for row in rows.values():
        assert row["result"]["query"] == "x"
        assert row["result"]["fragment"] == "y"


def test_duplicate_json():
    with TestClient(app) as client:
        for route in ("analyze", "replay"):
            assert (
                client.post(
                    "/api/" + route,
                    content=b'{"url":"bad","url":"x:a"}',
                    headers={"content-type": "application/json"},
                ).status_code
                == 400
            )


def test_matrix_delimiters():
    rows = matrix("https://example.org/?#")
    assert rows["Node"]["delta"] == []
    assert set(rows["Python"]["delta"]) == {"href", "query", "fragment"}


def test_nested_json_limit():
    with TestClient(app) as client:
        assert (
            client.post("/api/replay", content=b"[" * 40 + b"]" * 40).status_code == 400
        )


def test_runtime_unavailable(monkeypatch):
    import subprocess

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("node", 2)

    monkeypatch.setattr(subprocess, "run", timeout)
    node = matrix("https://example.org")["Node"]
    assert node["version"] == "unavailable"
    assert node["delta"] is None


def test_replay_integrity():
    import hashlib

    proof = analyze("https://example.org/?q=%20", allow=["example.org"])
    digest = proof.pop("sha256")
    raw = json.dumps(
        proof, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("ascii")
    assert hashlib.sha256(raw).hexdigest() == digest
    assert not replay(proof)
    proof["sha256"] = digest
    assert replay(proof)
    proof["result"]["trace"].append("fake")
    assert not replay(proof)


def test_cli_duplicate_keys():
    runner = CliRunner()
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile(dir=".", suffix=".tmp", delete=False) as tmp:
        name = tmp.name
    try:
        from pathlib import Path

        proof = analyze("x:a")
        raw = json.dumps(proof)
        path = Path(name)
        path.write_text('{"version":2,' + raw[1:])
        assert runner.invoke(cli, ["check", str(path)]).exit_code == 1
    finally:
        path.unlink()
