"""Defensive scenarios only. No lab hosts or external requests."""

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from urlens import GuardedClient
from urlens.api import app
from urlens.guard import Response

from .test_guard import IP, SITE, Spy

CASES = json.loads(Path("web/security.json").read_text(encoding="utf-8-sig"))


@pytest.mark.parametrize("case", CASES, ids=[row["id"] for row in CASES])
def test_scenario(case):
    inputs = case["scenario"]
    rows = inputs["observations"]
    spy = Spy(
        [row["answers"] for row in rows],
        [Response(row.get("status", 200), row.get("location")) for row in rows],
    )
    client = GuardedClient(
        tuple(inputs["allow"]),
        spy.resolve,
        spy.connect,
        max_redirects=inputs.get("max_redirects", 0),
        base=inputs.get("base"),
    )
    context = {k: inputs[k] for k in ("headers", "source", "method") if k in inputs}
    result = client.request(inputs["url"], **context)
    assert result["decision"] == ("block" if case["reason"] else "allow")
    assert result.get("reason") == case["reason"]
    assert sum(e[0] == "get" for e in spy.events) == case["sent"]
    assert sum(e[0] == "connect" for e in spy.events) == case["sent"]
    if case["reason"] != "non-public-address":
        assert sum(e[0] == "dns" for e in spy.events) == case["sent"]
    if case["id"] == "relative":
        assert ("get", SITE, "/guide/page") in spy.events
    with TestClient(app) as api:
        response = api.post("/api/simulate", json=inputs)
        assert response.status_code == 200
        assert response.json() == {"mode": "simulation", **result}


def test_sdk_configuration():
    spy = Spy([])
    with pytest.raises(ValueError):
        GuardedClient((), spy.resolve, spy.connect)
    assert spy.run(base="http://localhost/")["reason"] == "invalid-base"
    assert spy.run(source="unknown")["reason"] == "implicit-fetch"
    assert not spy.events


def test_missing_or_disagreeing_parser():
    spy = Spy([])
    with patch(
        "urlens.adapters.subprocess.run",
        side_effect=subprocess.TimeoutExpired("node", 2),
    ):
        assert spy.run()["reason"] == "parser-unavailable"
    with patch("urlens.adapters.python_split", return_value={"ok": False}):
        assert spy.run()["reason"] == "parser-disagreement"
    with patch(
        "urlens.adapters.subprocess.run",
        return_value=subprocess.CompletedProcess(
            [], 0, b'{"version":"test","result":{"ok":false}}'
        ),
    ):
        assert spy.run()["reason"] == "parser-disagreement"
    assert not spy.events


def test_no_forwarded_headers_or_method():
    spy = Spy([])
    for name in (
        "Host",
        "Cookie",
        "Authorization",
        "Proxy-Authorization",
        "Referer",
        "X-Forwarded-Host",
        "User-Agent",
        "X-Test",
    ):
        assert spy.run(headers={name: "placeholder"})["reason"] == "forwarded-headers"
    assert spy.run(method="CONNECT")["reason"] == "method-not-allowed"
    assert not spy.events


def test_same_target_default_port():
    spy = Spy([[IP]], [Response(200)])
    assert spy.run(url="https://DOCS.EXAMPLE.ORG:443")["decision"] == "allow"
    assert ("get", SITE, "/") in spy.events
