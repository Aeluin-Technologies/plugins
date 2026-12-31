"""Reproduce the two production recipes and check the pinned compiler's output."""

import math
import random
import sys
from collections.abc import Callable
from hashlib import sha256
from typing import Literal

from galadril_plugins.economics.energy import Model, specification
from pydantic import BaseModel, ConfigDict, Field


class Record(BaseModel):
    """The oracle accepts only the closed subset in this experiment."""

    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, allow_inf_nan=False
    )


class Number(Record):
    value: float


class Reference(Record):
    ref: str
    shift: Literal[-1, 0]


class Operation(Record):
    op: Literal["add", "sub", "mul", "div", "pow", "log"]


class Equation(Record):
    output: str
    relation: Literal[
        "identity",
        "constraint",
        "definition",
        "first_order",
        "objective",
        "transition",
    ]
    expression: tuple[Number | Reference | Operation, ...] = Field(
        min_length=1, max_length=128
    )


class Action(Record):
    id: str
    kind: Literal["structure"]
    point: str | None
    priority: None
    solver: str | None
    equations: tuple[Equation, ...]
    after: tuple[str, ...]
    reads: tuple[()]


class Certificate(Record):
    format: Literal["gol.science.v1"]
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    order: tuple[str, ...]
    predecessors: dict[str, tuple[str, ...]]
    obligations: dict[str, tuple[str, ...]]
    dependents: dict[str, tuple[str, ...]]


class Materialized(Record):
    actions: tuple[Action, ...]
    certificate: Certificate


_RECIPES = {
    "baseline": "edcd833f2a35e586a010ba32a168b7b1730fa6b66e36110ea4cce72255d0e599",
    "candidate": "aa646d21cb5b4c0a2d3049b74b085ce31e99ff36023f3882b3c7bbc2f7e169c5",
}
_PROGRAMS = {
    "baseline": "02f8c3e81fb0ea271fc64aa01b0bad0057dfbea3c8329825cc938d7f134c3fad",
    "candidate": "fcd12224f02bee407b88d8ebbdee8ae57da1b6b8d5998940c00ab57e9d0565a4",
}


def _model(name: str) -> Model:
    if name not in ("baseline", "candidate"):
        raise ValueError("unregistered specification")
    return Model(eta=0.1 if name == "candidate" else 0.0)


def recipe(name: str) -> bytes:
    """Emit the fixed synthetic pins, unrelated to any tenant deployment."""
    model = _model(name)
    raw = specification(
        model, "a" * 64, "b" * 64, "c" * 64 if model.eta else None
    )
    if sha256(raw).hexdigest() != _RECIPES[name]:
        raise ValueError("reviewed recipe changed")
    return raw


def _equations(model: Model, raw: bytes) -> tuple[Equation, ...]:
    result = Materialized.model_validate_json(raw)
    owner = "economics.solve"
    guest = "energy.production"
    order = (guest, owner) if model.eta else (owner,)
    after = (guest,) if model.eta else ()
    required = tuple(sorted(order))
    footprint = {"economics": required}
    dependencies = {owner: after}
    if model.eta:
        footprint["energy"] = required
        dependencies[guest] = ()
    proof = result.certificate
    if (
        proof.order != order
        or proof.dependents != footprint
        or proof.predecessors != dependencies
    ):
        raise ValueError("wrong order or invalidation footprint")
    if tuple(item.id for item in result.actions) != required:
        raise ValueError("action roster drift")
    solve, *others = result.actions
    if (
        solve.solver != "economics.growth"
        or solve.after != after
        or solve.point is not None
    ):
        raise ValueError("solver drift")
    for item in others:
        if (
            item.equations
            or item.solver
            or item.after
            or item.point != "economics.production"
        ):
            raise ValueError("unmerged contribution")
    outputs = {
        "economics." + key
        for key in ("k", "c", "l", "rent", "wage", "y", "mc", "utility")
    }
    if model.eta:
        outputs.add("economics.e")
    if (
        len(solve.equations) != len(outputs)
        or {e.output for e in solve.equations} != outputs
    ):
        raise ValueError("missing or duplicate output")
    return solve.equations


def _residual(
    equation: Equation, values: dict[str, float], capital: float
) -> float:
    binary: dict[str, Callable[[float, float], float]] = {
        "add": lambda a, b: a + b,
        "sub": lambda a, b: a - b,
        "mul": lambda a, b: a * b,
        "div": lambda a, b: a / b,
        "pow": math.pow,
    }
    stack: list[float] = []
    for token in equation.expression:
        if isinstance(token, Number):
            stack.append(token.value)
        elif isinstance(token, Reference):
            if token.ref not in values or (
                token.shift and token.ref != "economics.k"
            ):
                raise ValueError("unexpected input")
            stack.append(capital if token.shift else values[token.ref])
        elif token.op == "log" and stack:
            stack.append(math.log(stack.pop()))
        elif token.op != "log" and len(stack) >= 2:
            right = stack.pop()
            stack.append(binary[token.op](stack.pop(), right))
        else:
            raise ValueError("invalid expression")
    if len(stack) != 1 or not math.isfinite(stack[0]):
        raise ValueError("invalid result")
    return abs(values[equation.output] - stack[0])


def evaluate(name: str, raw: bytes) -> tuple[int, float]:
    """Substitute independent closed-form allocations at 500 positive states."""
    model = _model(name)
    recipe(name)
    if len(raw) > 32768 or sha256(raw).hexdigest() != _PROGRAMS[name]:
        raise ValueError("reviewed compiler output changed")
    equations = _equations(model, raw)
    rng = random.Random(92127)
    worst = 0.0
    for _ in range(500):
        k, tfp, price = (rng.uniform(0.1, 2.5) for _ in range(3))
        x = model.step(k, tfp, price)
        values = {
            "economics.k": x.capital,
            "economics.l": x.labor,
            "economics.c": x.consumption,
            "economics.rent": x.rent,
            "economics.wage": x.wage,
            "economics.tfp": tfp,
            "economics.y": x.output,
            "economics.utility": math.log(x.consumption)
            + model.chi * math.log(1 - x.labor),
            "economics.mc": x.marginal_cost,
        }
        if model.eta:
            values.update({"economics.e": x.energy, "energy.price": price})
        for eq in equations:
            worst = max(worst, _residual(eq, values, k))
    if worst >= 1e-10:
        raise ValueError("materialized equilibrium mismatch")
    return len(equations) * 500, worst


if __name__ == "__main__":
    _, command, profile = sys.argv
    if command == "emit":
        sys.stdout.buffer.write(recipe(profile))
    elif command == "verify":
        print(evaluate(profile, sys.stdin.buffer.read(32769)))
    else:
        raise ValueError("unknown command")
