"""Loopback-only HTTP benchmark. Credentials are generated in memory for each run."""

import argparse
import json
import os
import secrets
import socket
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from statistics import median, quantiles
from threading import Thread
from time import perf_counter, sleep
from unittest.mock import patch

import uvicorn

from urlens.production import create_app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--seconds", type=int, choices=range(1, 3601), metavar="1..3600"
    )
    seconds = parser.parse_args().seconds
    key = secrets.token_urlsafe(32)
    with patch.dict(
        os.environ,
        URLENS_KEYS=json.dumps([key]),
        URLENS_MONITOR_KEY=secrets.token_urlsafe(32),
    ):
        app = create_app(rpm=1000000 if seconds else 5000)
    config = uvicorn.Config(
        app,
        log_level="warning",
        access_log=False,
        proxy_headers=False,
        limit_concurrency=64,
    )
    server = uvicorn.Server(config)
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                sleep(0.025)
            if not server.started:
                raise RuntimeError("Local server startup failed")

            def request(route: str, persistent: HTTPConnection | None = None) -> float:
                conn = persistent or HTTPConnection("127.0.0.1", port, timeout=15)
                start = perf_counter()
                try:
                    conn.request(
                        "POST",
                        "/api/" + route,
                        b'{"url":"https://example.org:443/a/../b?q=1"}',
                        headers,
                    )
                    response = conn.getresponse()
                    data = json.loads(response.read())
                    if response.status != 200:
                        raise RuntimeError(f"Unexpected HTTP {response.status}")
                    if route == "matrix":
                        if data["Node"]["delta"] != []:
                            raise RuntimeError("Node comparison incomplete")
                    elif data["result"]["href"] != "https://example.org/b?q=1":
                        raise RuntimeError("Invalid normalized URL")
                finally:
                    if persistent is None:
                        conn.close()
                return (perf_counter() - start) * 1000

            if seconds:
                start = perf_counter()

                def exercise(_):
                    samples = []
                    conn = HTTPConnection("127.0.0.1", port, timeout=15)
                    try:
                        while perf_counter() - start < seconds:
                            samples.append(request("analyze", conn))
                    finally:
                        conn.close()
                    return samples

                with ThreadPoolExecutor(8) as pool:
                    samples = [
                        t for batch in pool.map(exercise, range(8)) for t in batch
                    ]
                elapsed = perf_counter() - start
                print(
                    json.dumps(
                        dict(
                            route="analyze",
                            concurrency=8,
                            seconds=round(elapsed, 2),
                            requests=len(samples),
                            requests_per_second=round(len(samples) / elapsed, 1),
                            p95_ms=round(
                                quantiles(samples, n=100, method="inclusive")[94], 2
                            ),
                        )
                    )
                )
                return

            for route, workers, count in [
                ("analyze", 1, 100),
                ("analyze", 8, 400),
                ("matrix", 4, 40),
            ]:
                request(route)
                with ThreadPoolExecutor(workers) as pool:
                    start = perf_counter()
                    timings = list(pool.map(request, [route] * count))
                    elapsed = perf_counter() - start
                print(
                    json.dumps(
                        dict(
                            route=route,
                            concurrency=workers,
                            requests=count,
                            requests_per_second=round(count / elapsed, 1),
                            p50_ms=round(median(timings), 2),
                            p95_ms=round(
                                quantiles(timings, n=100, method="inclusive")[94], 2
                            ),
                        )
                    )
                )
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__ == "__main__":
    main()
