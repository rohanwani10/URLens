import json
from pathlib import Path

from urlens.core import parse


def run(parser=parse):
    counts = {"passed": 0, "unsupported": 0, "failures": []}
    for i, t in enumerate(json.loads(Path("tests/wpt.json").read_text("utf8"))):
        if isinstance(t, str):
            continue
        result = parser(t["input"], t["base"])
        actual = {}
        if result["ok"]:
            r = result["record"]
            actual = {
                **r,
                "origin": result["origin"],
                "searchParams": result["searchParams"],
                "href": result["href"],
                "hostname": r["hostname"] or "",
                "protocol": r["scheme"] + ":",
                "host": (r["hostname"] or "") + (":" + r["port"] if r["port"] else ""),
                "hash": "#" + r["fragment"] if r["fragment"] else "",
                "search": "?" + r["query"] if r["query"] else "",
            }
        expected = {
            k: v
            for k, v in t.items()
            if k not in {"input", "base", "relativeTo", "comment", "failure"}
        }
        mismatches = {
            key: {"expected": value, "actual": actual.get(key)}
            for key, value in expected.items()
            if key not in actual or actual[key] != value
        }
        if result["ok"] != (not t.get("failure", False)):
            mismatches["ok"] = {
                "expected": not t.get("failure", False),
                "actual": result["ok"],
            }
        if mismatches:
            counts["failures"].append(
                dict(
                    index=i,
                    input=t["input"],
                    base=t["base"],
                    differences=mismatches,
                    error=result.get("error"),
                )
            )
        else:
            counts["passed"] += 1
    return counts


def run_idna(convert=None):
    from urlens.core import domain_to_ascii

    convert = convert or domain_to_ascii
    counts = {"passed": 0, "failures": []}
    for i, row in enumerate(json.loads(Path("tests/idna.json").read_text("utf8"))):
        if isinstance(row, str):
            continue
        try:
            actual = convert(row["input"])
        except ValueError:
            actual = None
        if actual == row["output"]:
            counts["passed"] += 1
        else:
            counts["failures"].append([i, row["input"], row["output"], actual])
    return counts
