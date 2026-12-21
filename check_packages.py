"""Smoke-test release artifacts in isolated consumer projects after building."""

import hashlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
DIST = ROOT / "dist"


def check():
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)

        def run(*cmd):
            subprocess.run(cmd, cwd=work, check=True)

        run("uv", "venv", "--python", "3.12")
        python = work / (
            ".venv/Scripts/python.exe"
            if sys.platform == "win32"
            else ".venv/bin/python"
        )
        wheels = [
            DIST / f"urlens_{name}-{VERSION}-py3-none-any.whl"
            for name in ("parser", "sdk")
        ]
        for wheel in wheels:
            with zipfile.ZipFile(wheel) as z:
                for entry in z.namelist():
                    if entry.endswith(".py"):
                        assert z.read(entry) == (ROOT / entry).read_bytes(), entry
        run("uv", "pip", "install", "--python", python, wheels[0])
        run(
            python,
            "-I",
            "-c",
            """import sys,importlib.util
from urlens import URL,parse,validate
assert URL('../guide','https://example.org/docs/a').pathname=='/guide'
assert parse('bad')['ok'] is False and validate('x:a')
assert importlib.util.find_spec('idna') is None
assert URL('https://b\u00fccher.example/').hostname=='xn--bcher-kva.example'
assert importlib.util.find_spec('urlens.guard') is None
assert 'fastapi' not in sys.modules and 'urlens.adapters' not in sys.modules
""",
        )
        run("uv", "pip", "install", "--python", python, wheels[1])
        run(
            python,
            "-I",
            "-c",
            "from urlens import URL,GuardedClient; assert GuardedClient(('a.test',),lambda h:['10.0.0.3'],lambda *args:None).request('https://a.test')['decision']=='block'",
        )
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("Install npm first")
        (work / "package.json").write_text('{"private":true,"type":"module"}')
        run(
            npm,
            "install",
            "--offline",
            "--ignore-scripts",
            "--no-fund",
            "--no-audit",
            DIST / f"urlens-parser-{VERSION}.tgz",
        )
        ts = """import { URL as Link,parse,validate } from 'urlens-parser';
const page = new Link('/guide','https://example.org');
if(page.hostname!=='example.org'||!validate('x:a')) throw Error();
const result=parse('bad');
if(result.ok||result.error.code!=='missing-scheme')throw Error();
"""
        (work / "check.mts").write_text(ts)
        (work / "check.cts").write_text(ts)
        run(
            "node",
            ROOT / "js/node_modules/typescript/bin/tsc",
            "--strict",
            "--target",
            "ES2022",
            "--module",
            "NodeNext",
            "check.mts",
            "check.cts",
        )
        for suffix in ("mjs", "cjs"):
            run("node", "check." + suffix)
        print("Installed Python and TypeScript ESM/CommonJS checks passed.")
    files = sorted(
        p for p in DIST.glob("*" + VERSION + "*") if p.suffix in (".whl", ".gz", ".tgz")
    )
    if len(files) != 5:
        raise RuntimeError("Expected five distribution files")
    (DIST / "SHA256SUMS").write_bytes(
        "".join(
            hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n"
            for p in files
        ).encode()
    )


if __name__ == "__main__":
    check()
