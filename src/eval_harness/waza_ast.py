"""Responsibility: Evaluate allowlisted Python AST assertion expressions safely without eval().
Public interface:
+-- _as_str_list(val)
+-- _eval_safe_ast_node(node, env)
`-- _evaluate_safe_assertion(expr, env)
"""

from __future__ import annotations

import ast
import operator
from pathlib import Path
import re
from typing import Callable

_SAFE_AST_FUNCS: dict[str, Callable[..., object]] = {
    "len": len,
    "any": any,
    "all": all,
    "set": set,
    "list": list,
    "tuple": tuple,
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "min": min,
    "max": max,
    "sum": sum,
    "sorted": sorted,
}
_SAFE_STR_METHODS = {
    "lower",
    "upper",
    "strip",
    "lstrip",
    "rstrip",
    "startswith",
    "endswith",
    "split",
    "splitlines",
    "count",
    "find",
    "rfind",
    "index",
    "replace",
}


def _eval_safe_ast_node(
    node: ast.AST,
    scope: dict[str, object],
    funcs: dict[str, Callable[..., object]],
) -> object:
    if isinstance(node, ast.Expression):
        return _eval_safe_ast_node(node.body, scope, funcs)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in scope:
            return scope[node.id]
        if node.id == "True":
            return True
        if node.id == "False":
            return False
        if node.id == "None":
            return None
        raise ValueError(f"Disallowed identifier in code assertion: {node.id!r}")
    if isinstance(node, ast.List):
        return [_eval_safe_ast_node(elt, scope, funcs) for elt in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_eval_safe_ast_node(elt, scope, funcs) for elt in node.elts)
    if isinstance(node, ast.Set):
        return {_eval_safe_ast_node(elt, scope, funcs) for elt in node.elts}
    if isinstance(node, ast.Dict):
        return {
            _eval_safe_ast_node(k, scope, funcs) if k is not None else None: _eval_safe_ast_node(v, scope, funcs)
            for k, v in zip(node.keys, node.values)
        }
    if isinstance(node, ast.UnaryOp):
        operand = _eval_safe_ast_node(node.operand, scope, funcs)
        if isinstance(node.op, ast.Not):
            return not bool(operand)
        if isinstance(node.op, ast.USub) and isinstance(operand, (int, float)):
            return -operand
        if isinstance(node.op, ast.UAdd) and isinstance(operand, (int, float)):
            return +operand
        raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            for val_node in node.values:
                if not bool(_eval_safe_ast_node(val_node, scope, funcs)):
                    return False
            return True
        if isinstance(node.op, ast.Or):
            for val_node in node.values:
                if bool(_eval_safe_ast_node(val_node, scope, funcs)):
                    return True
            return False
        raise ValueError(f"Unsupported boolean operator: {type(node.op).__name__}")
    if isinstance(node, ast.BinOp):
        left = _eval_safe_ast_node(node.left, scope, funcs)
        right = _eval_safe_ast_node(node.right, scope, funcs)
        if isinstance(node.op, ast.Add):
            return operator.add(left, right)
        if isinstance(node.op, ast.Sub):
            return operator.sub(left, right)
        if isinstance(node.op, ast.Mult):
            return operator.mul(left, right)
        if isinstance(node.op, ast.Mod):
            return operator.mod(left, right)
        raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
    if isinstance(node, ast.Compare):
        left_val = _eval_safe_ast_node(node.left, scope, funcs)
        for op, comp_node in zip(node.ops, node.comparators):
            right_val = _eval_safe_ast_node(comp_node, scope, funcs)
            if isinstance(op, ast.Eq):
                matched = left_val == right_val
            elif isinstance(op, ast.NotEq):
                matched = left_val != right_val
            elif isinstance(op, ast.Lt):
                matched = bool(operator.lt(left_val, right_val))
            elif isinstance(op, ast.LtE):
                matched = bool(operator.le(left_val, right_val))
            elif isinstance(op, ast.Gt):
                matched = bool(operator.gt(left_val, right_val))
            elif isinstance(op, ast.GtE):
                matched = bool(operator.ge(left_val, right_val))
            elif isinstance(op, ast.In):
                matched = bool(operator.contains(right_val, left_val))
            elif isinstance(op, ast.NotIn):
                matched = not bool(operator.contains(right_val, left_val))
            elif isinstance(op, ast.Is):
                matched = left_val is right_val
            elif isinstance(op, ast.IsNot):
                matched = left_val is not right_val
            else:
                raise ValueError(f"Unsupported comparison operator: {type(op).__name__}")
            if not matched:
                return False
            left_val = right_val
        return True
    if isinstance(node, ast.Subscript):
        container = _eval_safe_ast_node(node.value, scope, funcs)
        if isinstance(node.slice, ast.Slice):
            lo = _eval_safe_ast_node(node.slice.lower, scope, funcs) if node.slice.lower else None
            hi = _eval_safe_ast_node(node.slice.upper, scope, funcs) if node.slice.upper else None
            step = _eval_safe_ast_node(node.slice.step, scope, funcs) if node.slice.step else None
            return operator.getitem(container, slice(lo, hi, step))
        idx = _eval_safe_ast_node(node.slice, scope, funcs)
        return operator.getitem(container, idx)
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
        if len(node.generators) != 1:
            raise ValueError("Nested comprehensions are not supported in code assertions")
        gen = node.generators[0]
        if not isinstance(gen.target, ast.Name):
            raise ValueError("Only simple loop target variables are supported in code assertions")
        iterable = _eval_safe_ast_node(gen.iter, scope, funcs)
        if not isinstance(iterable, (list, tuple, set, dict, str)):
            raise ValueError("Comprehension iterable must be a list, tuple, set, dict, or str")
        items: list[object] = []
        for item in iterable:
            child_scope = dict(scope)
            child_scope[gen.target.id] = item
            if all(bool(_eval_safe_ast_node(cond, child_scope, funcs)) for cond in gen.ifs):
                items.append(_eval_safe_ast_node(node.elt, child_scope, funcs))
        return set(items) if isinstance(node, ast.SetComp) else items
    if isinstance(node, ast.Call):
        if node.keywords:
            raise ValueError("Keyword arguments are not supported in safe code assertions")
        args = [_eval_safe_ast_node(a, scope, funcs) for a in node.args]
        if isinstance(node.func, ast.Name) and node.func.id in funcs:
            callee = funcs[node.func.id]
            return callee(*args)
        if isinstance(node.func, ast.Attribute) and not node.func.attr.startswith("_"):
            receiver = _eval_safe_ast_node(node.func.value, scope, funcs)
            if isinstance(receiver, str) and node.func.attr in _SAFE_STR_METHODS:
                return getattr(receiver, node.func.attr)(*args)
        raise ValueError("Disallowed function or method call in code assertion")
    raise ValueError(f"Disallowed AST construct in code assertion: {type(node).__name__}")


def _evaluate_safe_assertion(expr: str, scope: dict[str, object], workspace_dir: Path) -> bool:
    ws_resolved = workspace_dir.resolve()

    def _safe_file_exists(rel_path: object) -> bool:
        cand = (ws_resolved / str(rel_path)).resolve()
        return cand.is_relative_to(ws_resolved) and cand.exists()

    def _safe_read_file(rel_path: object) -> str:
        cand = (ws_resolved / str(rel_path)).resolve()
        if not cand.is_relative_to(ws_resolved) or not cand.is_file():
            raise ValueError(f"Cannot read file outside workspace or missing file: {rel_path!r}")
        return cand.read_text(encoding="utf-8", errors="replace")

    def _safe_re_search(pattern: object, text: object) -> bool:
        return bool(re.search(str(pattern), str(text), re.M))

    funcs = {
        **_SAFE_AST_FUNCS,
        "file_exists": _safe_file_exists,
        "read_file": _safe_read_file,
        "re_search": _safe_re_search,
    }
    tree = ast.parse(expr, mode="eval")
    return bool(_eval_safe_ast_node(tree, scope, funcs))


def _as_str_list(raw: object) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [str(x) for x in raw]
    return []
