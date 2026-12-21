import pytest
from fastapi.testclient import TestClient

from examples.webhooks import app
from guided import minimize


def test_reducer():
    assert minimize("junk%FFtail", lambda s: "%FF" in s) == "%FF"


def test_partner_preview():
    response = TestClient(app).post(
        "/webhooks/preview",
        json={"callback": "HTTPS://HOOKS.EXAMPLE.ORG:443/old/../events"},
    )
    assert response.status_code == 200
    assert response.json() == {"canonical": "https://hooks.example.org/events"}


@pytest.mark.parametrize(
    "value,reason",
    [
        ("https://hooks.example.org@0x7f.1/", "non-public-ip"),
        ("https://hooks.example.org.evil.test/", "outside-allowlist"),
        ("https://hooks.example.org/#", "fragment"),
        ("http://hooks.example.org/", "https-required"),
        ("https://hooks.example.org:65536", "invalid-url"),
        ("https://user:secret@hooks.example.org/", "credentials"),
    ],
)
def test_partner_rejection(value, reason):
    response = TestClient(app).post("/webhooks/preview", json={"callback": value})
    assert response.status_code == 422
    assert reason in response.json()["detail"]
    assert "secret" not in response.text
