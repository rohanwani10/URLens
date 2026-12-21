"""Regenerate the measured report. Publish failure state even on interrupted checks."""

import datetime
import json
import platform
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

from coverage import Coverage

from tests.corpus import run, run_idna

MODULES = (
    "core",
    "domain",
    "analysis",
    "guard",
    "simulation",
    "security",
    "sdk",
    "public",
    "production",
    "api",
)


def security_report(suite):
    cases = json.loads(Path("web/security.json").read_text(encoding="utf-8-sig"))
    results = {
        test.get("name"): test
        for test in suite.findall("testcase")
        if test.get("classname") == "tests.test_security"
    }
    rows = []
    for case in cases:
        node = results.get("test_scenario[" + case["id"] + "]")
        status = (
            "missing"
            if node is None
            else next(
                (
                    tag
                    for tag in ("failure", "error", "skipped")
                    if node.find(tag) is not None
                ),
                "passed",
            )
        )
        rows.append(
            dict(id=case["id"], group=case["group"], label=case["label"], status=status)
        )
    return {"cases": rows, "passed": sum(row["status"] == "passed" for row in rows)}


def publish(data):
    path = Path("report.json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="ascii")
    tmp.replace(path)


def main():
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    report = {
        "suite": "running",
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "python": platform.python_version(),
    }
    publish(report)
    try:
        report["node"] = subprocess.check_output(
            ["node", "--version"], text=True
        ).strip()
        report["revision"] = Path("tests/rev.txt").read_text().strip()
        report["wpt"] = run()
        report["idna"] = run_idna()
        for name in ("wpt", "idna"):
            result = report[name]
            passed = result["passed"]
            failed = len(result["failures"])
            excluded = result.get("unsupported", 0)
            total = passed + failed + excluded
            print(
                f"{name.upper()} {passed}/{total} ({passed / max(1, total):.2%}), {failed} failed, {excluded} unsupported",
                flush=True,
            )
        cov = Coverage(branch=True, source=["urlens"])
        cov.erase()
        check = subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "run",
                "--branch",
                "--source=urlens",
                "-m",
                "pytest",
                "-q",
                "--junitxml=.coverage.junit.xml",
            ]
        )
        suite = ElementTree.parse(".coverage.junit.xml").find(".//testsuite")
        report["pytest"] = {
            k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
        }
        report["security"] = security_report(suite)
        cov.load()
        cov.json_report(outfile=".coverage.json")
        scores = {}
        for name, row in json.loads(Path(".coverage.json").read_text())[
            "files"
        ].items():
            if Path(name).stem in MODULES:
                stats = row["summary"]
                scores[Path(name).stem] = [
                    stats["covered_branches"],
                    stats["num_branches"],
                ]
        report["branches"] = scores
        check.check_returncode()
        subprocess.run(["node", "--check", "web/app.js"], check=True)
        js = subprocess.run(["node", "js/test.mjs"], stdout=subprocess.PIPE, timeout=60)
        report["javascript"] = json.loads(js.stdout)
        js.check_returncode()
        report["fuzz"] = json.loads(
            subprocess.check_output([sys.executable, "fuzz.py"], timeout=120)
        )
        report["guided"] = json.loads(
            subprocess.check_output([sys.executable, "guided.py"], timeout=120)
        )
        m = json.loads(
            subprocess.check_output([sys.executable, "mutate.py"], timeout=180)
        )
        report["mutation"] = m
        gates = {
            "security": report["security"]["passed"]
            == len(report["security"]["cases"])
            > 0,
            "fixtures": not report["wpt"]["failures"]
            and not report["idna"]["failures"],
            "branches": all(scores[k][0] >= 0.95 * scores[k][1] > 0 for k in MODULES),
            "mutation": m["killed"] >= 0.90 * m["total"] > 0,
        }
        report["gates"] = gates
        if not all(gates.values()):
            raise SystemExit("Quality threshold missed: " + str(gates))
        report["suite"] = "passed"
    finally:
        if report["suite"] != "passed":
            report["suite"] = "failed"
        publish(report)
        print("See report.json for details:", report["suite"], report.get("branches"))
        if "mutation" in report:
            print("Mutation detection:", m["killed"], "/", m["total"])


if __name__ == "__main__":
    main()
