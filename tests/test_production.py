import json
import logging
import subprocess
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from urlens import adapters, api, production

A, B, ADMIN = ("a" * 32, "b" * 32, "m" * 32)
URL = "/api/analyze"
DATA = {"url": "https://example.org/"}


def auth(key=A):
    return {"Authorization": "Bearer " + key}


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("URLENS_KEYS", json.dumps([A, B]))
    monkeypatch.setenv("URLENS_MONITOR_KEY", ADMIN)
    return production.create_app


@pytest.mark.parametrize(
    "keys", ["", "{}", "[]", '["weak"]', json.dumps([A, A]), json.dumps([ADMIN])]
)
def test_refuse_unsafe_configuration(configured, monkeypatch, keys):
    monkeypatch.setenv("URLENS_KEYS", keys)
    with pytest.raises(RuntimeError):
        configured()


def test_production_roles_and_redaction(configured, caplog):
    secret = "private-value"
    with (
        TestClient(configured()) as c,
        caplog.at_level(logging.INFO, logger=production.LOG.name),
    ):
        assert c.get("/healthz").json() == {"live": True}
        assert c.get("/readyz").json() == {"ready": True}
        for path in [
            "/",
            "/api/report",
            "/docs",
            "/openapi.json",
            "/assets/app.js",
            "/" + secret,
        ]:
            assert c.get(path, headers=auth()).status_code == 404
        assert c.post(URL, json=DATA).status_code == 401
        assert c.post(URL, json=DATA, headers=auth("bad")).status_code == 401
        assert (
            c.post(URL, json=DATA, headers=list(auth().items()) * 2).status_code == 401
        )
        assert c.post(URL, json=DATA, headers=auth(ADMIN)).status_code == 403
        assert c.get("/metrics", headers=auth()).status_code == 403
        assert c.post(URL, headers=auth(), content="{}").status_code == 415
        invalid = c.post(URL, json={"other": secret}, headers=auth())
        assert invalid.status_code == 422 and secret not in invalid.text
        valid = c.post(
            URL + "?q=" + secret,
            json={"url": "https://example.org/" + secret},
            headers=auth(),
        )
        assert valid.json()["result"]["ok"]
        assert valid.headers["cache-control"] == "no-store"
        assert c.post("/api/replay", headers=auth(), json=valid.json()).json()[
            "verified"
        ]
        assert (
            c.post("/api/matrix", headers=auth(), json=DATA).json()["Node"]["delta"]
            == []
        )
        metrics = c.get("/metrics", headers=auth(ADMIN)).json()
        assert metrics["status_counts"]["401"] == 3 and metrics["total_seconds"] > 0
        assert metrics["active"] == 0
    logs = [
        json.loads(r.message) for r in caplog.records if r.name == production.LOG.name
    ]
    assert logs and all(set(row) == {"route", "status", "ms"} for row in logs)
    assert (
        secret not in caplog.text and A not in caplog.text and ADMIN not in caplog.text
    )


def test_capacity_body_and_quota(configured, monkeypatch):
    now = [0]
    monkeypatch.setattr(production, "monotonic", lambda: now[0])
    with TestClient(configured(rpm=2)) as c:
        headers = {**auth(), "Content-Type": "application/json"}
        body = b'{"url":"x:a"}'.ljust(131072)
        assert c.post(URL, content=body, headers=headers).status_code == 200
        assert c.post(URL, content=body + b" ", headers=headers).status_code == 413
        busy = c.post(URL, json=DATA, headers=headers)
        assert busy.status_code == 429 and int(busy.headers["retry-after"]) > 0
        assert c.post(URL, json=DATA, headers=auth(B)).status_code == 200
        now[0] = 60
        assert c.post(URL, json=DATA, headers=headers).status_code == 200


def test_concurrent_admission_and_recovery(configured, monkeypatch):
    entered, release = Event(), Event()
    original = api.analyze

    def slow(**kwargs):
        entered.set()
        assert release.wait(5)
        return original(**kwargs)

    monkeypatch.setattr(api, "analyze", slow)
    with TestClient(configured(capacity=1)) as c, ThreadPoolExecutor(1) as workers:
        task = workers.submit(c.post, URL, json=DATA, headers=auth())
        try:
            assert entered.wait(5)
            assert c.post(URL, json=DATA, headers=auth(B)).status_code == 503
            assert c.get("/healthz").status_code == 200
        finally:
            release.set()
        assert task.result().status_code == 200
        assert c.post(URL, json=DATA, headers=auth(B)).status_code == 200


def test_node_slots_and_timeout(configured):
    slots = adapters.NODE_SLOTS
    with slots, slots, slots, slots, patch.object(subprocess, "run") as run:
        assert adapters.matrix("x:a")["Node"]["delta"] is None
        run.assert_not_called()
    with patch.object(
        subprocess, "run", side_effect=subprocess.TimeoutExpired("node", 2)
    ) as run:
        with pytest.raises(RuntimeError, match="unavailable"):
            configured()
        assert "URLENS_KEYS" not in run.call_args.kwargs["env"]
    assert adapters.matrix("x:a")["Node"]["delta"] == []


def test_request_timeout_and_error_cleanup(configured):
    with TestClient(configured(capacity=1)) as c:
        with patch("urlens.api.asyncio.timeout", side_effect=TimeoutError):
            assert c.post(URL, json=DATA, headers=auth()).status_code == 408
        with patch.object(api, "analyze", side_effect=RuntimeError("private request")):
            response = c.post(URL, json=DATA, headers=auth())
            assert response.status_code == 500
            assert response.json() == {"detail": "Internal error"}
        assert c.post(URL, json=DATA, headers=auth()).status_code == 200


def test_probe_cache_and_recovery(configured, monkeypatch):
    now = [0]
    monkeypatch.setattr(production, "monotonic", lambda: now[0])
    with TestClient(configured()) as c:
        with patch.object(
            production, "matrix", return_value={"Node": {"delta": None}}
        ) as probe:
            assert c.get("/readyz").status_code == 200
            probe.assert_not_called()
            now[0] = 15
            assert c.get("/readyz").status_code == 503
            assert c.get("/healthz").status_code == 200
        now[0] = 30
        assert c.get("/readyz").status_code == 200
