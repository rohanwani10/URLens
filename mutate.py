"""Single-site AST changes, each loaded in an independent module namespace."""

import ast
import json
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import pytest

from tests import corpus, test_stdlib
from tests import test_host_regressions as hosts
from tests import test_precision as suite
from urlens import analysis, core

COMPARISONS = {
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Gt: ast.LtE,
    ast.LtE: ast.Gt,
    ast.Lt: ast.GtE,
    ast.GtE: ast.Lt,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}
ARITHMETIC = {
    ast.Sub: ast.Add,
    ast.Pow: ast.Mult,
    ast.Mult: ast.Add,
    ast.LShift: ast.RShift,
}


def changes(node):
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            yield (
                "comparison",
                "ops",
                node.ops[:i] + [COMPARISONS[type(op)]()] + node.ops[i + 1 :],
            )
    elif isinstance(node, ast.BoolOp):
        yield "logical", "op", ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        yield "operand", "right", node.left
    elif isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add):
        yield "append", "value", ast.copy_location(ast.Constant(""), node.value)
    elif isinstance(node, (ast.BinOp, ast.AugAssign)) and type(node.op) in ARITHMETIC:
        yield "arithmetic", "op", ARITHMETIC[type(node.op)]()
    elif isinstance(node, ast.Constant):
        if type(node.value) is int:
            yield "integer", "value", node.value + 1
        elif type(node.value) is bool:
            yield "boolean", "value", not node.value
    elif isinstance(node, (ast.If, ast.IfExp)):
        yield (
            "condition",
            "test",
            ast.copy_location(ast.UnaryOp(ast.Not(), node.test), node.test),
        )
    elif isinstance(node, ast.Return) and node.value is not None:
        yield "return", "value", ast.copy_location(ast.Constant(None), node.value)


def check(module):
    if module.__name__ == core.__name__:
        with (
            patch.object(suite, "parse", module.parse),
            patch.object(suite, "core", module),
        ):
            with patch.object(test_stdlib, "parse", module.parse):
                test_stdlib.OfflineContracts().test_original_scalar_offsets()
                test_stdlib.OfflineContracts().test_repeated_port_separator()
            suite.test_numeric_conversion_budget()
            suite.test_limits()
            suite.test_parser_contract()
            suite.test_file_and_form()
            for args in suite.BOUNDARIES:
                suite.test_boundaries(*args)
            assert not corpus.run(module.parse)["failures"]
            assert not corpus.run_idna(module.domain_to_ascii)["failures"]
            with patch.object(hosts, "parse", module.parse):
                for value, code in hosts.CASES:
                    hosts.test_host_rejection(value, code)
    else:
        with (
            patch.object(suite, "analyze", module.analyze),
            pytest.MonkeyPatch.context() as mp,
        ):
            suite.test_policy(mp)
            suite.test_evidence()
            suite.test_policy_contract()


def load(tree, original):
    module = ModuleType(original.__name__)
    module.__package__ = original.__package__
    exec(compile(tree, original.__file__, "exec"), module.__dict__)
    return module


def run():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    records = []
    groups = {}
    for original in (core, analysis):
        tree = ast.parse(Path(original.__file__).read_text(encoding="utf-8-sig"))
        check(load(tree, original))
        for node in ast.walk(tree):
            for family, key, replacement in changes(node):
                previous = getattr(node, key)
                before = ast.unparse(node).splitlines()[0]
                setattr(node, key, replacement)
                try:
                    mutant = load(tree, original)
                    change = ast.unparse(node).splitlines()[0]
                    outcome = "survived"
                    try:
                        check(mutant)
                    except AssertionError:
                        outcome = "assertion"
                    except Exception as exc:
                        outcome = type(exc).__name__
                    counts = groups.setdefault(family, dict(total=0, killed=0))
                    counts["total"] += 1
                    counts["killed"] += outcome != "survived"
                    records.append(
                        dict(
                            module=original.__name__,
                            line=node.lineno,
                            column=node.col_offset,
                            family=family,
                            before=before,
                            after=change,
                            outcome=outcome,
                        )
                    )
                finally:
                    setattr(node, key, previous)
    survivors = [row for row in records if row["outcome"] == "survived"]
    return dict(
        total=len(records),
        killed=len(records) - len(survivors),
        families=groups,
        survivors=survivors,
        records=records,
    )


if __name__ == "__main__":
    print(json.dumps(run()))
