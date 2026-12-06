"""Deterministic Python AST feature-flag scanner and dead-branch pruner."""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Tuple


FLAG_DICT_NAMES = {"FLAGS", "FEATURE_FLAGS", "flags", "feature_flags"}
FLAG_FUNC_NAMES = {
    "is_enabled",
    "feature_enabled",
    "is_feature_enabled",
    "flag_enabled",
    "get_flag",
}


@dataclass(frozen=True)
class FlagMatch:
    flag: str
    line: int
    column: int
    pattern: str
    negated: bool
    file: Optional[str] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        if data["file"] is None:
            del data["file"]
        return data


@dataclass(frozen=True)
class PruneResult:
    flag: str
    value: bool
    replacements: int
    code: str

    def to_dict(self) -> dict:
        return asdict(self)


def _extract_flag_expr(node: ast.AST) -> Optional[Tuple[str, str, bool]]:
    """Inspect a test expression and return (flag_name, pattern, negated) if it is a feature flag check."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = _extract_flag_expr(node.operand)
        if inner is not None:
            flag_name, pattern, negated = inner
            return flag_name, f"not {pattern}", not negated
        return None

    # Pattern 1: FLAGS["my_flag"]
    if isinstance(node, ast.Subscript):
        if isinstance(node.value, ast.Name) and node.value.id in FLAG_DICT_NAMES:
            if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                return node.slice.value, f"{node.value.id}[...]", False

    # Pattern 2: FLAGS.get("my_flag", ...) or flags.is_enabled("my_flag")
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in FLAG_FUNC_NAMES:
            if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                return node.args[0].value, f"{node.func.id}(...)", False

        if isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if attr in FLAG_FUNC_NAMES or (
                attr == "get"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in FLAG_DICT_NAMES
            ):
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    return node.args[0].value, f"*.{attr}(...)", False

    return None


class FlagScanner(ast.NodeVisitor):
    """Collects all feature-flag usages in an AST."""

    def __init__(self, filename: Optional[str] = None) -> None:
        self.filename = filename
        self.matches: List[FlagMatch] = []

    def _check_test(self, test_node: ast.AST) -> None:
        extracted = _extract_flag_expr(test_node)
        if extracted is not None:
            flag_name, pattern, negated = extracted
            self.matches.append(
                FlagMatch(
                    flag=flag_name,
                    line=getattr(test_node, "lineno", 0),
                    column=getattr(test_node, "col_offset", 0),
                    pattern=pattern,
                    negated=negated,
                    file=self.filename,
                )
            )

    def visit_If(self, node: ast.If) -> None:
        self._check_test(node.test)
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        self._check_test(node.test)
        self.generic_visit(node)


class FeatureFlagPruner(ast.NodeTransformer):
    """Rewrites AST nodes by resolving a target boolean feature flag and pruning dead branches."""

    def __init__(self, flag_name: str, flag_value: bool) -> None:
        self.flag_name = flag_name
        self.flag_value = flag_value
        self.replacements = 0

    def _resolve_test(self, test_node: ast.AST) -> Optional[bool]:
        extracted = _extract_flag_expr(test_node)
        if extracted is None:
            return None
        name, _pattern, negated = extracted
        if name != self.flag_name:
            return None
        return (not self.flag_value) if negated else self.flag_value

    def visit_If(self, node: ast.If):
        self.generic_visit(node)
        resolved = self._resolve_test(node.test)
        if resolved is None:
            return node

        self.replacements += 1
        winning_branch = node.body if resolved else node.orelse
        if not winning_branch:
            return []
        return winning_branch

    def visit_IfExp(self, node: ast.IfExp):
        self.generic_visit(node)
        resolved = self._resolve_test(node.test)
        if resolved is None:
            return node

        self.replacements += 1
        return node.body if resolved else node.orelse

    def _ensure_non_empty_body(self, body: List[ast.stmt]) -> List[ast.stmt]:
        return body if body else [ast.Pass()]

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        self.generic_visit(node)
        node.body = self._ensure_non_empty_body(node.body)
        return node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        self.generic_visit(node)
        node.body = self._ensure_non_empty_body(node.body)
        return node

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.ClassDef:
        self.generic_visit(node)
        node.body = self._ensure_non_empty_body(node.body)
        return node


def scan_source(source: str, filename: Optional[str] = None) -> List[FlagMatch]:
    """Scan Python source code string for feature flag checks."""
    tree = ast.parse(source)
    scanner = FlagScanner(filename=filename)
    scanner.visit(tree)
    return scanner.matches


def scan_directory(directory: str | Path) -> List[FlagMatch]:
    """Recursively scan all .py files in a directory for feature flags."""
    root = Path(directory)
    results: List[FlagMatch] = []
    for py_file in sorted(root.rglob("*.py")):
        try:
            text = py_file.read_text(encoding="utf-8")
            results.extend(scan_source(text, filename=str(py_file)))
        except (OSError, SyntaxError):
            continue
    return results


def prune_source(source: str, flag_name: str, flag_value: bool) -> PruneResult:
    """Deterministically prune dead branches for a given boolean feature flag."""
    tree = ast.parse(source)
    pruner = FeatureFlagPruner(flag_name=flag_name, flag_value=flag_value)
    new_tree = pruner.visit(tree)
    ast.fix_missing_locations(new_tree)
    new_code = ast.unparse(new_tree) + ("\n" if source.endswith("\n") else "")
    return PruneResult(
        flag=flag_name,
        value=flag_value,
        replacements=pruner.replacements,
        code=new_code,
    )
