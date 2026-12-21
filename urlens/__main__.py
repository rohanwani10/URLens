import json
from pathlib import Path

import typer

from .adapters import matrix
from .analysis import analyze
from .api import Query, replay, report, strict_json
from .simulation import Scenario, simulate

cli = typer.Typer()


def show(value):
    typer.echo(json.dumps(value, indent=2))


@cli.command()
def inspect(
    url: str,
    base: str | None = None,
    other: str | None = None,
    allow: list[str] | None = None,
):
    try:
        q = Query(url=url, base=base, other=other, allow=allow or [])
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e
    report = analyze(**q.model_dump())
    show(report)
    comparison = report["comparison"]
    if not report["result"]["ok"] or (comparison and not comparison["second"]["ok"]):
        raise typer.Exit(1)


@cli.command()
def diff(url: str, base: str | None = None):
    try:
        q = Query(url=url, base=base)
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e
    show(matrix(q.url, q.base))


@cli.command()
def check(path: Path):
    try:
        valid = replay(strict_json(path.read_bytes()))
    except (OSError, ValueError, RecursionError):
        valid = False
    show({"verified": valid})
    raise typer.Exit(int(not valid))


@cli.command()
def guard(path: Path):
    """Simulate an outbound chain using local DNS and HTTP observations."""
    try:
        scenario = Scenario.model_validate(strict_json(path.read_bytes()))
    except (OSError, ValueError, RecursionError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    decision = simulate(scenario)
    show(decision)
    raise typer.Exit(int(decision["decision"] != "allow"))


@cli.command()
def stats():
    show(report())


if __name__ == "__main__":
    cli()
