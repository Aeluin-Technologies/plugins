"""Numeric evaluation of official derivative strings and calibration values."""

import ast
import math
import re
from collections.abc import Mapping

from .wire import Derivatives


def finite(value: float) -> float:
    """Fail closed on overflow, NaN and infinities."""
    if not math.isfinite(value):
        raise ValueError("Non-finite model value")
    return value


def _number(node: ast.expr, values: Mapping[str, float], depth: int) -> float:
    if depth > 64:
        raise ValueError("Excessive nesting")
    if isinstance(node, ast.Constant):
        value: object = node.value
        if type(value) in (float, int) and isinstance(value, (int, float)):
            return finite(float(value))
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_number(node.operand, values, depth + 1)
    if isinstance(node, ast.BinOp):
        a, b = (
            _number(child, values, depth + 1)
            for child in (node.left, node.right)
        )
        match node.op:
            case ast.Add():
                return finite(a + b)
            case ast.Sub():
                return finite(a - b)
            case ast.Mult():
                return finite(a * b)
            case ast.Div():
                return finite(a / b)
            case ast.Pow():
                return finite(math.pow(a, b))
            case _:
                raise ValueError("Unsupported operator")
    raise ValueError("Unsupported numeric syntax")


def numeric(text: str, values: Mapping[str, float]) -> float:
    """Interpret scalar arithmetic only. Never compile or execute expressions."""
    if (
        len(text) > 4096
        or not re.fullmatch(r"[a-zA-Z0-9_().+*/^ -]+", text)
        or any(t in text for t in ("**", "//"))
    ):
        raise ValueError("Invalid numeric expression")
    try:
        tree = ast.parse(text.strip().replace("^", "**"), mode="eval")
        return _number(tree.body, values, 0)
    except (ArithmeticError, SyntaxError, RecursionError) as error:
        raise ValueError("Invalid numeric expression") from error


def offsets(
    dynamic: Derivatives, values: dict[str, float], states: tuple[str, ...]
) -> tuple[float, ...]:
    """Evaluate native residuals at zero to detect rounded AST intercepts."""
    scope = values | dict.fromkeys(states, 0.0)

    def at_zero(text: str) -> float:
        if len(text) > 4096:
            raise ValueError("Oversized Dynare residual")
        return numeric(
            re.sub(r"\b([A-Za-z][A-Za-z0-9_]*)\([+-]?1\)", r"\1", text), scope
        )

    return tuple(
        finite(at_zero(row.residual.lhs) - at_zero(row.residual.rhs))
        for row in dynamic.residuals
    )
