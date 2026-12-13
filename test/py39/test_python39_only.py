#!/usr/bin/env python3
"""The Python that the pack ships promises Python 3.9, which macOS ships.

The tests of the scripts run on 3.9 only where they reach a line. A line that no test reaches can still use
syntax or a library call of 3.10 or later and fail there (`zip(..., strict=False)` did). This test reads every
shipped `.py` file with the grammar of 3.9 and looks for the calls, names and runtime annotations of later versions.
"""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHIPPED = ("skills", "plugins")

#: names that exist only in Python 3.10 or later
LATE_ATTRIBUTES = {"pairwise", "batched", "aiter", "anext", "bit_count", "is_relative_to_strict"}
LATE_NAMES = {"ExceptionGroup", "BaseExceptionGroup", "StrEnum", "aiter", "anext", "EncodingWarning"}
LATE_IMPORTS = {
    ("itertools", "pairwise"),
    ("itertools", "batched"),
    ("typing", "ParamSpec"),
    ("typing", "TypeAlias"),
    ("typing", "Self"),
    ("typing", "override"),
    ("typing", "TypeGuard"),
    ("typing", "Concatenate"),
    ("typing", "Required"),
    ("typing", "NotRequired"),
    ("typing", "LiteralString"),
    ("typing", "Never"),
    ("typing", "assert_never"),
    ("datetime", "UTC"),
    ("enum", "StrEnum"),
}
LATE_MODULES = {"tomllib"}
BUILTIN_TYPES = {"int", "str", "float", "bool", "bytes", "list", "dict", "tuple", "set", "frozenset", "type", "object"}
LATE_CALL_KEYWORDS = {("zip", "strict"), ("dataclass", "slots"), ("dataclass", "kw_only"), ("open", "encoding_warning")}


def findings(source: str, name: str = "<source>"):
    """What in the source needs a Python later than 3.9. The source must parse with the grammar of 3.9."""
    try:
        tree = ast.parse(source, filename=name, feature_version=(3, 9))
    except SyntaxError as error:
        return [f"{name}:{error.lineno}: not Python 3.9 syntax: {error.msg}"]
    lazy = any(
        isinstance(node, ast.ImportFrom) and node.module == "__future__" and any(a.name == "annotations" for a in node.names)
        for node in tree.body
    )
    annotations = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            annotations += [a.annotation for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs if a.annotation]
            for extra in (node.args.vararg, node.args.kwarg):
                if extra is not None and extra.annotation is not None:
                    annotations.append(extra.annotation)
            if node.returns is not None:
                annotations.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
    in_annotation = {id(inner) for a in annotations for inner in ast.walk(a)}
    found = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        where = f"{name}:{line}"
        if isinstance(node, ast.Call):
            callee = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else None
            for keyword in node.keywords:
                if (callee, keyword.arg) in LATE_CALL_KEYWORDS:
                    found.append(f"{where}: {callee}(..., {keyword.arg}=) needs Python 3.10 or later")
        if isinstance(node, ast.Attribute) and node.attr in LATE_ATTRIBUTES:
            found.append(f"{where}: .{node.attr} needs Python 3.10 or later")
        if isinstance(node, ast.Name) and node.id in LATE_NAMES:
            found.append(f"{where}: {node.id} needs Python 3.10 or later")
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if (node.module, alias.name) in LATE_IMPORTS:
                    found.append(f"{where}: from {node.module} import {alias.name} needs Python 3.10 or later")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in LATE_MODULES:
                    found.append(f"{where}: import {alias.name} needs Python 3.11 or later")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            sides = (node.left, node.right)
            none_side = any(isinstance(s, ast.Constant) and s.value is None for s in sides)
            type_side = any(isinstance(s, ast.Name) and s.id in BUILTIN_TYPES for s in sides)
            if (none_side or type_side) and not (lazy and id(node) in in_annotation):
                found.append(f"{where}: a `|` between types runs only on Python 3.10 or later (use Optional or Union, or `from __future__ import annotations` in an annotation)")
    return found


class Python39Only(unittest.TestCase):
    def test_every_shipped_script_is_python_39(self):
        problems = []
        count = 0
        for top in SHIPPED:
            for path in sorted((ROOT / top).rglob("*.py")):
                if "__pycache__" in path.parts:
                    continue
                count += 1
                problems += findings(path.read_text(encoding="utf-8"), str(path.relative_to(ROOT)))
        self.assertGreater(count, 50, "the scan found the scripts")
        self.assertEqual(problems, [])

    def test_the_scan_catches_what_it_is_for(self):
        for source in (
            "z = list(zip([1], [2], strict=False))\n",
            "import itertools\nlist(itertools.pairwise([1, 2]))\n",
            "from itertools import pairwise\n",
            "from typing import Self\n",
            "import tomllib\n",
            "x = isinstance(3, int | None)\n",
            "def f(a: int | None): return a\n",
            "match 1:\n    case 1:\n        pass\n",
            "try:\n    pass\nexcept* ValueError:\n    pass\n",
            "(3).bit_count()\n",
            "raise ExceptionGroup('x', [ValueError()])\n",
            "from dataclasses import dataclass\n@dataclass(slots=True)\nclass A:\n    pass\n",
        ):
            self.assertNotEqual(findings(source), [], source)

    def test_the_scan_lets_python_39_through(self):
        for source in (
            "from __future__ import annotations\ndef f(a: int | None) -> dict | None: return a\n",
            "z = list(zip([1], [2]))\n",
            "from pathlib import Path\nPath('.').resolve(strict=True)\n",
            "x = 3 | 4\nflags = a | b\n",
            "'abc'.removeprefix('a')\n",
            "from typing import Optional\ndef f(a: Optional[int]): return a\n",
        ):
            self.assertEqual(findings(source), [], source)


if __name__ == "__main__":
    unittest.main()
