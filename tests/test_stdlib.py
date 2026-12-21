"""Independent checks for the dependency-free entry points."""

import json
import os
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch

from ssrfdiff import CASES, report
from urlens import URL, URLParseError, parse
from urlens.adapters import matrix

from .corpus import run, run_idna


class OfflineContracts(unittest.TestCase):
    def test_constructor_fixtures(self):
        results = run()
        print(
            f"WPT constructors {results['passed']}/987 ({results['passed'] / 987:.2%})"
        )
        self.assertEqual(results, {"passed": 987, "unsupported": 0, "failures": []})

    def test_domain_fixtures(self):
        results = run_idna()
        print(f"WPT domains {results['passed']}/2676 ({results['passed'] / 2676:.2%})")
        self.assertEqual(results, {"passed": 2676, "failures": []})

    def test_original_scalar_offsets(self):
        for url, code, offset in [
            (" \t\n", "missing-scheme", 3),
            ("  https://\U0001f30d@x:1\t2z", "port-invalid", 17),
            ("https://x:65536/", "port-range", 10),
            ("file://a@b/x", "domain-invalid", 7),
            ("https://", "host-missing", 8),
            ("https://x:bad\\z:1", "port-invalid", 10),
            ("custom://x:1z?q:2", "port-invalid", 12),
            ("file://[bad]/x", "ipv6-invalid", 7),
            ("https://a@b@[::1::]/", "ipv6-invalid", 12),
            ("https://a\x00b/", "domain-invalid", 8),
            ("https://x/" + "a" * 1048566, "input-limit", 4096),
            ("https://x/\ud800", "non-scalar", 10),
            ("custom://x\\y:bad/", "opaque-host", 9),
        ]:
            with self.subTest(code=code, offset=offset):
                error = parse(url)["error"]
                self.assertEqual((error["code"], error["position"]), (code, offset))
        self.assertEqual(parse("//[bad]/", "file:///a")["error"]["position"], 2)
        self.assertEqual(parse("//x:bad", "https://a/")["error"]["position"], 4)
        self.assertEqual(parse("x", "  https://x:bad")["error"]["position"], 12)
        self.assertEqual(parse(None)["error"]["position"], 0)
        with self.assertRaises(URLParseError) as exc:
            URL("child", "  https://x:65536")
        self.assertEqual((exc.exception.source, exc.exception.position), ("base", 12))

    def test_bidi_numeral_classes(self):
        # RFC 5893 rule 4 disallows mixing EN and AN in an RTL label.
        self.assertTrue(parse("https://\u06271/")["ok"])
        self.assertTrue(parse("https://\u0627\u0661/")["ok"])
        self.assertEqual(
            parse("https://\u06271\u0661/")["error"]["code"], "domain-idna"
        )

    def test_numeric_hosts_and_credentials(self):
        for host in ("0x7f.1", "0177.0.0.1", "2130706433"):
            self.assertEqual(parse("http://" + host)["href"], "http://127.0.0.1/", host)
        self.assertEqual(parse("https://a@b@x/")["href"], "https://a%40b@x/")

    def test_percent_escapes_and_unicode(self):
        self.assertEqual(
            parse("https://x/a/%2e%2E/b%2Fc%zz")["href"], "https://x/b%2Fc%zz"
        )
        self.assertEqual(parse("https://%FF/")["error"]["code"], "domain-idna")
        self.assertEqual(
            parse("https://b\u00fccher.de/\u96ea")["href"],
            "https://xn--bcher-kva.de/%E9%9B%AA",
        )

    def test_host_size_boundary(self):
        accepted = "https://" + "a" * 4087 + "/"
        self.assertEqual(parse(accepted)["href"], accepted)
        self.assertEqual(parse(accepted + "x")["error"]["code"], "input-limit")

    def test_mixed_case_and_backslashes(self):
        self.assertEqual(
            parse(r"hTtPs:\\ExAmPle.Org:443\a")["href"], "https://example.org/a"
        )
        self.assertEqual(parse("https://x/a\tb\nc")["href"], "https://x/abc")

    def test_deep_segments_and_controls(self):
        self.assertEqual(
            parse("https://x/" + "a/../" * 750 + "z")["href"], "https://x/z"
        )
        self.assertEqual(parse("https://x/a\0b\x01c")["href"], "https://x/a%00b%01c")

    def test_no_site_packages_or_node(self):
        output = subprocess.check_output(
            [sys.executable, "-S", "-m", "ssrfdiff", "report"],
            env={**os.environ, "PATH": ""},
            timeout=10,
        )
        data = json.loads(output)
        self.assertEqual(data["unavailable"], ["Node"])
        self.assertEqual(len(data["cases"]), 8)
        for case in data["cases"]:
            self.assertIsNone(case["runtimes"]["Node"]["differences"])

    def test_validator_priorities(self):
        with (
            patch.dict(os.environ, PATH=""),
            patch.object(socket, "getaddrinfo", side_effect=AssertionError),
            patch.object(socket, "socket", side_effect=AssertionError),
        ):
            self.assertEqual(report(), report())
            row = matrix(CASES["numeric loopback with userinfo"])["Python"]
            fields = {d["field"]: d for d in row["differences"]}
            self.assertEqual(set(fields), {"hostname", "port", "pathname", "href"})
            host = fields["hostname"]
            self.assertEqual(
                (host["severity"], host["reference"], host["observed"]),
                ("high", "127.0.0.1", "0x7f.1"),
            )
            self.assertEqual(matrix("../guide")["Python"]["delta"], ["ok"])
            self.assertEqual(
                matrix("https://x:65536")["SpecCore"]["error"]["position"], 10
            )

    def test_origin_delta(self):
        ref = matrix("https://x/")["SpecCore"]["result"]
        other = {"version": "test", "result": {**ref, "origin": "null"}}
        with patch("urlens.adapters.run_node", return_value=json.dumps(other).encode()):
            rows = matrix("https://x/")
        self.assertEqual(rows["Node"]["delta"], ["origin"])
        self.assertEqual(rows["Node"]["differences"][0]["severity"], "high")
        self.assertEqual(rows["Python"]["uncompared"], ["origin"])
