"""Strict offline replay of the full 24,866-case host and resolution audit."""

import itertools
import json
import subprocess
from pathlib import Path

from urlens import parse

JS = """
const {parse} = require('./js/lib/index.cjs');
const rows = JSON.parse(require('node:fs').readFileSync(0));
console.log(JSON.stringify(rows.map(([value, base]) => {
  const result = parse(value, base);
  let native;
  try {
    native = new URL(value, base ?? undefined);
  } catch (e) {
    if (!(e instanceof TypeError)) throw e;
  }
  return [[result.href, result.origin, result.searchParams],
          [native?.href, native?.origin, native?.searchParams.toString()],
          result.error?.code];
})));
"""


def cases():
    unicode_tokens = [
        "a",
        "1",
        "-",
        "\u0301",
        "é",
        "\u05d0",
        "\u0627",
        "\u0661",
        "\u200c",
        "\u200d",
        "\u00ad",
        "。",
        "ß",
        "Ａ",
        "%41",
        "xn--",
        "\u094d",
        "\u0915",
        "\u061c",
        "\ufeff",
    ]
    numbers = [
        "0",
        "1",
        "00",
        "01",
        "08",
        "255",
        "256",
        "65535",
        "65536",
        "0x",
        "0xff",
        "0xffffffff",
        "4294967295",
        "4294967296",
        "",
        "-1",
        "%30",
        "０",
    ]
    paths = ["/", "\\", "..", ".", "%2e", "C:", "D|", "a", "?", "#", "@", ":", " "]
    for parts in itertools.product(unicode_tokens, repeat=3):
        yield "https://" + "".join(parts) + ".test/", None
    for parts in itertools.product(numbers, repeat=3):
        yield "https://" + ".".join(parts) + "/", None
    for parts in itertools.product(paths, repeat=3):
        for base in [
            "file:///C:/d/f",
            "file://host/x",
            "x://a",
            "https://h/a",
            "x:opaque",
        ]:
            yield "".join(parts), base
    for prefix in [
        "https://x/",
        "http://x:8080/",
        "ftp://x/",
        "file:///",
        "https://é.test/",
        "https://u:p@x/",
        "https://x:65536/",
    ]:
        for suffix in ["", "a", "é" * 680, "😀" * 4000, "%2F", " #f", "?x"]:
            yield "blob:" + prefix + suffix, None


def main():
    rows = list(cases())
    results = json.loads(
        subprocess.check_output(
            ["node", "-e", JS], input=json.dumps(rows).encode(), timeout=60
        )
    )
    fields = ["href", "origin", "searchParams"]
    failures = []
    for (value, base), (js, node, code) in zip(rows, results, strict=True):
        result = parse(value, base)
        python = [result.get(k) for k in fields]
        error = result.get("error", {}).get("code")
        if python != js or js != node or error != code:
            failures.append(
                dict(
                    input=value,
                    base=base,
                    python=python,
                    javascript=js,
                    node=node,
                    python_error=error,
                    js_error=code,
                )
            )
    version = subprocess.check_output(["node", "--version"], text=True).strip()
    report = dict(node_version=version, total=len(rows), fields=fields, rows=failures)
    Path("dist").mkdir(exist_ok=True)
    for suffix in ("", f"-{version}"):
        Path(f"dist/testcase-replay{suffix}.json").write_text(
            json.dumps(report, indent=2), encoding="ascii"
        )
    print(
        version,
        len(rows),
        "cases,",
        len(failures),
        "differences. See dist/testcase-replay.json",
    )
    if failures or len(rows) != 24866:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
