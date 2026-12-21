"""External contracts for invalid inputs and exact resource limits."""

import json

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from urlens import parse
from urlens.__main__ import cli
from urlens.api import app


@pytest.fixture
def client():
    with TestClient(app) as session:
        yield session


@pytest.mark.parametrize(
    "args,source,state,code,position",
    [
        ([""], "input", "scheme", "missing-scheme", 0),
        (["https://[::1"], "input", "host", "ipv6-invalid", 8),
        (["https://x:65536"], "input", "port", "port-range", 10),
        (["child", "--base", "bad"], "base", "scheme", "missing-scheme", 0),
        (["https://x", "--other", "https://x:no"], "input", "port", "port-invalid", 10),
    ],
)
def test_inspect_rejects_invalid_urls(args, source, state, code, position):
    result = CliRunner().invoke(cli, ["inspect", *args])
    assert result.exit_code == 1
    report = json.loads(result.stdout)
    error = report["comparison"]["second"] if "--other" in args else report["result"]
    assert error["ok"] is False
    assert error["error"] == {
        "position": position,
        "source": source,
        "state": state,
        "code": code,
    }


def test_ambiguous_authority():
    result = CliRunner().invoke(
        cli, ["inspect", "https://trusted.example@0x7f.1:443/x/../y"]
    )
    assert result.exit_code == 0
    report = json.loads(result.stdout)
    assert report["result"]["href"] == "https://trusted.example@127.0.0.1/y"
    assert report["policy"]["decision"] == "block"


def test_million_character_path():
    assert parse("https://x/" + "a" * 1_000_000)["error"] == {
        "code": "input-limit",
        "source": "input",
        "state": "preprocess",
        "position": 4096,
    }


@pytest.mark.parametrize("field", ["url", "base", "other"])
def test_unicode_scalar_limit(client, field):
    value = "https://x/" + "\U0001f600" * 4086
    data = {"url": "https://example.org", field: value}
    response = client.post("/api/analyze", json=data)
    assert response.status_code == 200
    assert response.json()["result"]["ok"]
    data[field] += "a"
    assert client.post("/api/analyze", json=data).status_code == 422


def test_allowlist_limits(client):
    def submit(hosts):
        return client.post(
            "/api/analyze", json={"url": "https://x.example", "allow": hosts}
        )

    hosts = [f"x{i}.example" for i in range(32)]
    assert submit([]).json()["policy"]["decision"] == "allow"
    assert submit(hosts).json()["policy"]["decision"] == "block"
    assert submit(hosts + ["x.example"]).status_code == 422
    longest = ("a" * 63 + ".") * 3 + "b" * 61 + "."
    assert submit([longest]).status_code == 200
    assert submit(["a" + longest]).status_code == 422
    assert submit(["é.example"]).status_code == 422


@pytest.mark.parametrize("leaf", [[], {}, [0], {"key": None}])
def test_container_depth(client, leaf):
    # The outer object and the leaf each contribute one container.
    for _ in range(30):
        leaf = [leaf]
    assert client.post("/api/replay", json={"x": leaf}).json() == {"verified": False}
    response = client.post("/api/replay", json={"x": [leaf]})
    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid JSON"}


def test_request_bytes(client):
    client.headers["Content-Type"] = "application/json"
    body = b"{}".ljust(2_000_000)
    assert client.post("/api/replay", content=body).status_code == 200
    assert client.post("/api/replay", content=body + b" ").status_code == 413


@pytest.mark.parametrize("body", [b"", b"{", b'{"url":NaN}', b'{"url":"\xff"}'])
def test_malformed_json(client, body):
    assert client.post("/api/analyze", content=body).status_code == 400
