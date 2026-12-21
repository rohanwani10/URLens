"""Exercise the actual image entry point with no external network or published port."""

import json
import os
import secrets
import subprocess

CHECK = """
import http.client
import json
import os
import time

assert os.getuid() != 0
for _ in range(60):
    try:
        c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=3)
        c.request("GET", "/readyz")
        assert c.getresponse().status == 200
        c.close()
        break
    except ConnectionRefusedError:
        time.sleep(0.2)
else:
    raise RuntimeError("Startup timeout")
headers = {"Content-Type":"application/json"}
for status in (401, 200):
    c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=5)
    c.request("POST", "/api/matrix", '{"url":"https://example.org/"}', headers)
    response = c.getresponse()
    assert response.status == status, response.status
    if status == 200:
        assert json.loads(response.read())["Node"]["delta"] == []
    headers["Authorization"] = "Bearer " + json.loads(os.environ["URLENS_KEYS"])[0]
    c.close()
print("Container readiness, authentication and Node comparison passed")
"""


def main() -> None:
    env = dict(
        os.environ,
        URLENS_KEYS=json.dumps([secrets.token_urlsafe(32)]),
        URLENS_MONITOR_KEY=secrets.token_urlsafe(32),
    )
    container = subprocess.check_output(
        [
            "docker",
            "run",
            "-d",
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "-e",
            "URLENS_KEYS",
            "-e",
            "URLENS_MONITOR_KEY",
            "urlens:smoke",
        ],
        env=env,
        text=True,
    ).strip()
    try:
        subprocess.run(
            ["docker", "exec", container, "/app/.venv/bin/python", "-c", CHECK],
            check=True,
            timeout=30,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        subprocess.run(["docker", "logs", container], check=False)
        raise
    finally:
        subprocess.run(["docker", "rm", "-f", container], check=True)


if __name__ == "__main__":
    main()
