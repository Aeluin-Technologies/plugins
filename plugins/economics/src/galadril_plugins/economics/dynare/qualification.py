"""Consume GOL materialized equations for restricted differential runs only."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import Field

from .importer import LinearModel, Row
from .reference import Comparison, compare
from .solution import Policy, solve
from .wire import Record, reject_ambiguous


class _Read(Record, extra="forbid"):
    ref: str
    shift: int = 0


class _Literal(Record, extra="forbid"):
    value: float


class _Operator(Record, extra="forbid"):
    op: Literal["add", "mul", "sub"]


class _Equation(Record, extra="forbid"):
    output: str
    relation: Literal["identity", "measurement"]
    expression: tuple[_Read | _Literal | _Operator, ...] = Field(
        min_length=1, max_length=4096
    )


class _Action(Record, extra="forbid"):
    id: str
    kind: Literal["structure"]
    solver: Literal["economics.linear"] | None = None
    point: None = None
    priority: None = None
    equations: tuple[_Equation, ...] = Field(min_length=1, max_length=64)
    reads: tuple[()] = ()
    after: tuple[()] = ()


class _Projection(Record):
    actions: tuple[_Action, ...] = Field(min_length=1, max_length=2)


class _Certificate(Record):
    format: Literal["gol.science.v1"]
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    order: tuple[str, ...]


class _Effective(_Projection, extra="forbid"):
    certificate: _Certificate


@dataclass(frozen=True, slots=True)
class Qualification:
    """Private result for a compiler invocation. Does not authorize publication."""

    recipe: bytes
    effective: bytes
    fingerprint: str
    policy: Policy
    comparison: Comparison


def _residual(equation: _Equation) -> Row:
    # Only the fixed template emitted by LinearModel.gol is admitted. Treat
    # identity x = x - R as R = 0 and measurement y = f as y - f = 0.
    expression = equation.expression
    weights: dict[tuple[str, int], float] = {}
    sign = 1.0
    if equation.relation == "identity":
        expression = expression[1:-1]
    else:
        sign = -1.0
        weights[(equation.output.removeprefix("economics.v_"), 0)] = 1.0
    if not expression or not isinstance(expression[0], _Literal):
        raise ValueError("Missing GOL intercept")
    for start in range(1, len(expression), 4):
        read, weight, mul, add = expression[start : start + 4]
        if (
            not isinstance(read, _Read)
            or not isinstance(weight, _Literal)
            or mul != _Operator(op="mul")
            or add != _Operator(op="add")
        ):
            raise ValueError("Unsupported GOL term")
        weights[(read.ref.removeprefix("economics.v_"), read.shift)] = (
            sign * weight.value
        )
    return sign * expression[0].value, tuple(sorted(weights.items()))


def qualify(
    model: LinearModel,
    plugin_sha256: str,
    history_sha256: str,
    compile_effective: Callable[[bytes], bytes],
) -> Qualification:
    """Run a trusted GOL compiler and solve its effective affine equations.

    The host supplies the compiler callback, authenticates the implementation
    and controls all scopes. No user command or receipt is accepted in its place.
    Opposing definitions or unexpected transformations require another profile.
    """
    recipe = model.gol(plugin_sha256, history_sha256)
    effective = compile_effective(recipe)
    if len(effective) > 1048576:
        raise ValueError("Excessive GOL response")
    source = _Projection.model_validate_json(recipe)
    reject_ambiguous(effective)
    result = _Effective.model_validate_json(effective)
    expected = tuple(_ordered(action) for action in source.actions)
    if result.actions != expected or result.certificate.order != tuple(
        action.id for action in expected
    ):
        raise ValueError("Unexpected GOL actions")
    rows = tuple(
        _residual(eq) for action in result.actions for eq in action.equations
    )
    policy = solve(replace(model, rows=rows))
    return Qualification(
        recipe, effective, result.certificate.sha256, policy, compare(policy)
    )


def _ordered(action: _Action) -> _Action:
    return action.model_copy(
        update={
            "equations": tuple(
                sorted(action.equations, key=lambda eq: eq.output)
            )
        }
    )
