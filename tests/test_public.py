import json
from dataclasses import FrozenInstanceError

import pytest

from urlens import URL, URLParseError, parse, validate


def test_typed_url():
    page = URL("../guide?q=a+b#install", "https://DOCS.example.org:443/library/index")
    assert page.href == str(page) == "https://docs.example.org/guide?q=a+b#install"
    assert page.scheme == "https" and page.port == ""
    assert page.hostname == "docs.example.org"
    assert page.origin == "https://docs.example.org"
    assert page.search_params == "q=a+b" and page.fragment == "install"
    assert page.resolve("next") == URL("https://docs.example.org/next")
    with pytest.raises(FrozenInstanceError):
        page.pathname = "/changed"


def test_typed_error():
    with pytest.raises(URLParseError) as caught:
        URL("https://example.org:99999")
    assert caught.value.code == "port-range" and caught.value.state == "port"
    assert caught.value.trace[-1] == "port"
    assert not validate("docs", "bad")
    assert parse("docs", "bad")["error"]["source"] == "base"


def test_optional_parts():
    assert URL("x:a").hostname is None
    assert URL("x:a?#").query == URL("x:a?#").fragment == ""
    assert "secret" not in repr(URL("https://user:secret@example.org/"))
    assert validate("file:///docs")
    assert json.loads(json.dumps(parse("https://example.org/")))["ok"]
