"""Offline browser conformance and playground tests on an ephemeral loopback port."""

import argparse
import itertools
import json
import socket
import subprocess
import time
from threading import Thread

import uvicorn

from urlens.api import app
from urlens.core import parse


def cases():
    bases = [
        "file:///C:",
        "file:///C:/x",
        "file://server/a",
        "file://server/C:/x",
        "file:///",
        "x://",
        "x://a",
        "x:/",
        "x:/.//a",
        "x:abc",
        "http://a/a",
        None,
    ]
    paths = [
        "",
        "..",
        ".",
        "../z",
        "?x",
        "#y",
        "/",
        "//",
        "///",
        "//x",
        "a",
        "./a",
        "/a",
        "/..",
        "D|",
        "D|/",
        "file:",
        "file:/",
        "file:..",
        "file:./",
        "file://C:",
        "x:/..",
        "x:/.//foo",
        "http:",
        "http:/",
        "///foo",
        "/C|/x",
        "./C|/..",
        "a#f",
        "?x#y",
    ]
    yield from itertools.product(paths, bases)
    for host, path in itertools.product(
        [
            "bücher.example",
            "例え.テスト",
            "مثال.example",
            "e\u0301.test",
            "%FF.test",
            "a\u200d.test",
            "127.1",
            "[::1]",
            "faß.de",
            "%65xample.org",
        ],
        ["é", "😀", "%2e%2E/b", "%", "%c3%a9", "%00", "?q=+%20#é", "%E2%82", "%2f"],
    ):
        yield f"https://{host}/a/{path}", None
    for char, n in [("é", 679), ("é", 680), ("😀", 4071)]:
        yield "blob:https://example.org/" + char * n, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--strict", action="store_true", help="Fail on any engine difference"
    )
    args = parser.parse_args()
    rows = []
    for value, base in cases():
        result = parse(value, base)
        rows.append([value, base, [result.get(k) for k in ("href", "origin")]])
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.025)
            if not server.started:
                raise RuntimeError("Playground failed to start")
            subprocess.run(
                ["node", "js/browser.mjs", str(sock.getsockname()[1])]
                + (["--strict"] if args.strict else []),
                input=json.dumps(rows).encode(),
                check=True,
                timeout=180,
            )
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__ == "__main__":
    main()
