"""Build parser and optional guard extension as non-overlapping Python wheels."""

import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


def build(kind: str) -> None:
    parser = kind == "parser"
    files = (
        ("__init__", "core", "public", "domain")
        if parser
        else ("analysis", "guard", "sdk", "security", "adapters")
    )
    dependencies = [] if parser else ["urlens-parser==" + VERSION]
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        package = root / "src" / "urlens"
        package.mkdir(parents=True)
        for name in files:
            shutil.copyfile(ROOT / "urlens" / (name + ".py"), package / (name + ".py"))
        if parser:
            (package / "py.typed").touch()
            for asset in ("unicode18.json", "IDNA-LICENSE.md"):
                shutil.copyfile(ROOT / "urlens" / asset, package / asset)
        # Package only the relevant public instructions from the project README.
        heading = "Python parser" if parser else "Python guard"
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        section = readme.split(f"### {heading}\n", 1)[1].split("\n### ", 1)[0]
        (root / "README.md").write_text(
            f"# URLens {heading}\n\n{section.strip()}\n", encoding="utf8"
        )
        (root / "pyproject.toml").write_text(
            f"""[project]
name="urlens-{kind}"
version="{VERSION}"
description="URLens {"standalone offline URL parser" if parser else "optional SSRF guard extension"}"
readme="README.md"
requires-python=">=3.12"
dependencies={dependencies}
[build-system]
requires=["uv_build>=0.10.5,<0.11"]
build-backend="uv_build"
[tool.uv.build-backend]
module-name="urlens"
namespace={str(not parser).lower()}
""",
            encoding="utf8",
        )
        subprocess.run(
            ["uv", "build", "--out-dir", str(ROOT / "dist")], cwd=root, check=True
        )


if __name__ == "__main__":
    for name in ("parser", "sdk"):
        build(name)
