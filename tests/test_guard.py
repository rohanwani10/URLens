"""Offline transport spies prove that rejected hops never send a request."""

import json
import socket
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from urlens.__main__ import cli
from urlens.api import app
from urlens.guard import Response, enforce

SITE = "docs.example.org"
URL = f"https://{SITE}/a?q=1#discard"
IP = "93.184.216.34"
V6 = "2606:4700:4700::1111"


class Spy:
    def __init__(self, answers, responses=(), peer=None):
        self.answers = iter(answers)
        self.responses = iter(responses)
        self.peer_override = peer
        self.events = []

    def resolve(self, host):
        self.events.append(("dns", host))
        result = next(self.answers)
        if isinstance(result, Exception):
            raise result
        return result

    @contextmanager
    def connect(self, ip, port, host):
        self.events.append(("connect", ip, port, host))
        self.remote = self.peer_override or (ip, port)
        try:
            yield self
        finally:
            self.events.append(("close", ip))

    def peer(self):
        return self.remote

    def get(self, host, target):
        self.events.append(("get", host, target))
        return next(self.responses)

    def run(self, url=URL, allow=(SITE,), **options):
        return enforce(
            url, allow=allow, resolve=self.resolve, connect=self.connect, **options
        )


@pytest.mark.parametrize(
    "unsafe",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.0.1",
        "169.254.169.254",
        "168.63.129.16",
        "0.0.0.0",
        "224.0.0.1",
        "100.64.0.1",
        "::",
        "::1",
        "fe80::1",
        "fc00::1",
        "::ffff:127.0.0.1",
        "::ffff:8.8.8.8",
        "64:ff9b::a00:1",
        "2002:7f00:1::",
        "2001:db8::1",
        "ff02::1",
    ],
)
def test_mixed_answers_rejected_before_connect(unsafe):
    spy = Spy([[IP, V6, unsafe]])
    assert spy.run()["reason"] == "non-public-address"
    assert spy.events == [("dns", SITE)]


def test_rebinding_between_lookup_and_use():
    spy = Spy([[IP], ["10.0.0.1"]], [Response(200)])
    assert spy.run()["decision"] == "allow"
    # A second lookup would have rebound. Only the checked IP reaches connect.
    assert spy.events == [
        ("dns", SITE),
        ("connect", IP, 443, SITE),
        ("get", SITE, "/a?q=1"),
        ("close", IP),
    ]
    assert spy.run()["reason"] == "non-public-address"


@pytest.mark.parametrize(
    "second,reason", [("10.2.3.4", "non-public-address"), ("8.8.8.8", "dns-changed")]
)
def test_rebinding_on_redirect(second, reason):
    spy = Spy([[IP], [second]], [Response(302, "/b")])
    assert spy.run(max_redirects=1)["reason"] == reason
    assert [e[0] for e in spy.events] == ["dns", "connect", "get", "close", "dns"]


@pytest.mark.parametrize(
    "peer,reason",
    [
        (("127.0.0.1", 443), "non-public-address"),
        (("8.8.8.8", 443), "peer-mismatch"),
        ((IP, 80), "peer-mismatch"),
    ],
)
def test_peer_checked_before_sending(peer, reason):
    spy = Spy([[IP]], peer=peer)
    assert spy.run()["reason"] == reason
    assert [e[0] for e in spy.events] == ["dns", "connect", "close"]


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize(
    "location",
    [
        "https://192.168.1.1/",
        "//10.1.2.3/private",
        "https://[::1]/",
        "https://169.254.169.254/",
    ],
)
def test_private_redirect_before_second_connection(status, location):
    spy = Spy([[IP]], [Response(status, location)])
    assert spy.run(max_redirects=1)["reason"] == "non-public-ip"
    assert [e[0] for e in spy.events] == ["dns", "connect", "get", "close"]


def test_redirect_name_resolves_private():
    spy = Spy([[IP], ["192.168.1.2"]], [Response(307, "//cdn.example.org/b")])
    assert (
        spy.run(allow=[SITE, "cdn.example.org"], max_redirects=1)["reason"]
        == "non-public-address"
    )
    assert spy.events[-1] == ("dns", "cdn.example.org")


@pytest.mark.parametrize(
    "location,reason",
    [
        (None, "invalid-location"),
        (" \t", "invalid-location"),
        ("/x\r\nfoo", "invalid-location"),
        ("#frag", "redirect-loop"),
        ("http://docs.example.org/", "https-required"),
        ("https://other.example.org/", "outside-allowlist"),
        ("https://x:bad/", "invalid-url"),
    ],
)
def test_redirect_policy(location, reason):
    assert (
        Spy([[IP]], [Response(302, location)]).run(max_redirects=1)["reason"] == reason
    )


def test_explicit_redirect_budget():
    assert Spy([[IP]], [Response(302, "/b")]).run()["reason"] == "redirect-limit"
    spy = Spy([[IP, V6], [V6, IP]], [Response(303, "../b?#fragment"), Response(200)])
    assert spy.run(max_redirects=1)["decision"] == "allow"
    assert ("get", SITE, "/b?") in spy.events
    assert ("connect", V6, 443, SITE) in spy.events


def test_limits_and_failures():
    assert Spy([]).run(allow=[])["reason"] == "allowlist-required"
    assert Spy([]).run(max_redirects=6)["reason"] == "redirect-budget"
    assert Spy([]).run(url=URL + "é" * 1400)["reason"] == "expanded-url-limit"
    assert Spy([[IP] * 33]).run()["reason"] == "dns-answer-count"
    assert Spy([[]]).run()["reason"] == "dns-answer-count"
    assert Spy([TimeoutError()]).run()["reason"] == "adapter-failure"
    assert Spy([["bad"]]).run()["reason"] == "invalid-address"
    assert Spy([["fe80::1%eth0"]]).run()["reason"] == "invalid-address"
    assert Spy([[IP]]).run(deny_cidrs=["93.184.216.0/24"])["reason"] == "denied-network"
    assert Spy([[IP]], [Response(600)]).run()["reason"] == "invalid-response"
    assert Spy([[IP]], [Response(305)]).run()["reason"] == "unsupported-redirect"


def test_offline_surfaces(monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr(socket, "getaddrinfo", offline)

    data = json.loads(Path("web/rebinding.json").read_text(encoding="utf-8-sig"))
    with TestClient(app) as c:
        # Windows asyncio creates its internal socket pair during startup.
        monkeypatch.setattr(socket.socket, "connect", offline)

        def post():
            return c.post("/api/simulate", json=data)

        assert post().json()["reason"] == "non-public-address"
        data["observations"].pop()
        assert post().json()["reason"] == "dns-answer-count"
        data["observations"][0].update(status=200, peer="127.0.0.1")
        assert post().json()["reason"] == "non-public-address"
        data["observations"][0].pop("peer")
        assert post().json()["decision"] == "allow"
        data["max_redirects"] = 99
        assert post().status_code == 422
    result = CliRunner().invoke(cli, ["guard", "web/rebinding.json"])
    assert result.exit_code == 1
    assert json.loads(result.stdout)["reason"] == "non-public-address"
