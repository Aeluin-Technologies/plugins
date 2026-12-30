"""Lower Dynare's official compute AST to an affine system and verify its Jacobian."""

import json
import math
from dataclasses import dataclass
from hashlib import sha256

from . import wire
from .arithmetic import finite, numeric, offsets
from .evidence import Evidence

_SW = "cd2790c33f253d6b8e6205423935642bf9b103a9217bfa261eb75b55be5de9c8"

type Coordinate = tuple[str, int]
type Row = tuple[float, tuple[tuple[Coordinate, float], ...]]


@dataclass(frozen=True, slots=True)
class LinearModel:
    """Quarterly residuals ordered as in the transformed model, with source evidence."""

    evidence: Evidence
    variables: tuple[str, ...]
    shocks: tuple[str, ...]
    deviations: tuple[float, ...]
    rows: tuple[Row, ...]
    calibration: tuple[tuple[str, float], ...]
    jacobian_error: float
    horizon: int | None
    losses: tuple[str, ...]

    def gol(self, plugin_sha256: str, history_sha256: str) -> bytes:
        """Serialize GOL's scientific IR for a pinned implementation and history."""
        symbols = [
            {
                "id": _id(name),
                "unit": "scalar",
                "frequency": "quarterly",
                "role": "shock" if name in self.shocks else "endogenous",
                "external": name in self.shocks,
            }
            for name in self.variables + self.shocks
        ]
        actions = _actions(self)
        plan = {
            "format": "gol.science.v1",
            "plugins": [
                {"id": "economics", "version": "0.1.0", "sha256": plugin_sha256}
            ],
            "symbols": symbols,
            "actions": actions,
            "native": [
                *self.evidence.pins,
                sha256(
                    json.dumps((self.calibration, self.deviations)).encode()
                ).hexdigest(),
            ],
            "history": history_sha256,
            "assumptions": [
                "Quarterly scalar model with independent innovations"
            ],
            "restrictions": [
                "Affine structural equations with one lead and lag"
            ],
            "losses": self.losses,
            "diagnostics": [
                f"Maximum Jacobian discrepancy {self.jacobian_error:.12g}"
            ],
        }
        return json.dumps(
            plan, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()


def _id(name: str) -> str:
    return f"economics.v_{name}"


def _rpn(name: str, row: Row) -> list[dict[str, str | int | float]]:
    # Any square implicit system R=0 can be written as x=x-R. Pairing is
    # positional, including equations with duplicate left-hand variables.
    result: list[dict[str, str | int | float]] = [
        {"ref": _id(name)},
        {"value": row[0]},
    ]
    for (variable, shift), weight in row[1]:
        result.extend(
            (
                {"ref": _id(variable), "shift": shift},
                {"value": weight},
                {"op": "mul"},
                {"op": "add"},
            )
        )
    result.append({"op": "sub"})
    return result


@dataclass(slots=True)
class _Affine:
    intercept: float
    weights: dict[Coordinate, float]

    def scaled(self, c: float) -> "_Affine":
        return _Affine(
            finite(self.intercept * c),
            {k: finite(w * c) for k, w in self.weights.items()},
        )

    def add(self, other: "_Affine") -> "_Affine":
        result = self.weights.copy()
        for key, value in other.weights.items():
            result[key] = finite(result.get(key, 0.0) + value)
        return _Affine(finite(self.intercept + other.intercept), result)


def _combine(op: str, left: _Affine, right: _Affine) -> _Affine:
    if op == "+":
        return left.add(right)
    if op == "-":
        return left.add(right.scaled(-1))
    if op == "*" and not left.weights:
        return right.scaled(left.intercept)
    if not right.weights:
        if op == "*":
            return left.scaled(right.intercept)
        if op == "/" and right.intercept:
            return left.scaled(1 / right.intercept)
        if op == "^" and not left.weights:
            return _Affine(
                finite(math.pow(left.intercept, right.intercept)), {}
            )
    raise ValueError("Nonlinear or undefined expression")


@dataclass(slots=True)
class _Context:
    parameters: dict[str, float]
    endogenous: tuple[str, ...]
    exogenous: tuple[str, ...]

    def term(self, node: wire.Expression) -> _Affine:
        if isinstance(node, wire.Scalar):
            return _Affine(node.value, {})
        if isinstance(node, wire.Unary):
            return self.term(node.arg).scaled(-1)
        if isinstance(node, wire.Binary):
            return _combine(node.op, self.term(node.arg1), self.term(node.arg2))
        if (
            node.type == "parameter"
            and node.name in self.parameters
            and not node.lag
        ):
            return _Affine(self.parameters[node.name], {})
        if (
            node.type == "endogenous"
            and node.name in self.endogenous
            or node.type == "exogenous"
            and node.name in self.exogenous
            and not node.lag
        ):
            return _Affine(0.0, {(node.name, node.lag): 1.0})
        raise ValueError(
            "Missing calibration, invalid role or shifted innovation"
        )

    def row(self, index: int, equation: wire.Equation) -> Row:
        if equation.number != index:
            raise ValueError("Unexpected equation order")
        expression = equation.AST
        residual = self.term(expression.arg1).add(
            self.term(expression.arg2).scaled(-1)
        )
        return residual.intercept, tuple(sorted(residual.weights.items()))


def _compare(raw: bytes, rows: tuple[Row, ...], context: _Context) -> float:
    dynamic = wire.Dynamic.model_validate_json(raw).dynamic_model
    values = context.parameters.copy()
    for temp in (*dynamic.temporary_terms_, *dynamic.temporary_terms_jacobian):
        if temp.temporary_term in values:
            raise ValueError("Shadowed temporary")
        values[temp.temporary_term] = numeric(temp.value, values)
    if dynamic.jacobian.nrows != len(rows) or len(dynamic.residuals) != len(
        rows
    ):
        raise ValueError("Jacobian row mismatch")
    native = offsets(dynamic, values, context.endogenous + context.exogenous)
    if any(
        abs(row[0] - constant) > 1e-9
        for row, constant in zip(rows, native, strict=True)
    ):
        raise ValueError("Dynare intercept mismatch")
    expected = {
        (i, key): value
        for i, row in enumerate(rows, 1)
        for key, value in row[1]
    }
    error = 0.0
    for entry in dynamic.jacobian.entries:
        key = entry.eq, (entry.var, entry.shift)
        if key not in expected:
            raise ValueError("Unexpected Jacobian entry")
        error = max(error, abs(expected.pop(key) - numeric(entry.val, values)))
    error = max(error, max(map(abs, expected.values()), default=0.0))
    if error > 1e-9:
        raise ValueError("Dynare Jacobian mismatch")
    return error


def _estimates(
    stmt: wire.Estimates, params: dict[str, float], shocks: dict[str, float]
) -> None:
    for start in stmt.params:
        if start.param and not start.var:
            params[start.param] = numeric(start.init_val, {})
        elif start.var and not start.param and start.var in shocks:
            shocks[start.var] = numeric(start.init_val, {})
        else:
            raise ValueError("Unknown estimate")


def _calibration(
    model: wire.ModFile, sw: bool
) -> tuple[dict[str, float], dict[str, float], int | None]:
    params: dict[str, float] = {}
    shocks: dict[str, float] = {}
    horizon = None
    for statement in model.statements:
        kind = statement.get("statementName")
        payload = json.dumps(statement, allow_nan=False)
        if kind == "param_init":
            assignment = wire.Assignment.model_validate_json(payload)
            if assignment.name in params:
                raise ValueError("Repeated assignment")
            params[assignment.name] = numeric(assignment.value, params)
        elif kind == "shocks" and not shocks:
            for std in wire.Shocks.model_validate_json(payload).stderr:
                if std.name in shocks:
                    raise ValueError("Repeated shock")
                shocks[std.name] = numeric(std.stderr, params)
        elif kind == "stoch_simul" and horizon is None:
            options = wire.Simulation.model_validate_json(payload).options
            if (
                set(options) != {"order", "irf"}
                or options["order"] != 1
                or not 1 <= options["irf"] <= 512
            ):
                raise ValueError("Unsupported simulation")
            horizon = options["irf"]
        elif sw and kind == "estimated_params":
            _estimates(
                wire.Estimates.model_validate_json(payload), params, shocks
            )
        elif sw and kind in ("native", "estimation", "shock_decomposition"):
            continue
        else:
            raise ValueError("Unsupported instruction")
    return params, shocks, horizon


def import_model(
    evidence: Evidence, *, sw2007_initial: bool = False
) -> LinearModel:
    """Import a checked affine fragment, rejecting unknown executable semantics.

    Set sw2007_initial only for the pinned replication to opt into its
    structural equations evaluated at the declared initial estimates.
    """
    if (
        sw2007_initial
        and sha256(evidence.source.files[0][1]).hexdigest() != _SW
    ):
        raise ValueError("Not the reviewed replication")
    for raw in (evidence.original, evidence.transformed, evidence.dynamic):
        wire.reject_ambiguous(raw)
    model = wire.ModFile.model_validate_json(evidence.transformed)
    original = wire.Original.model_validate_json(evidence.original)
    if (
        original.statements != model.statements
        or len(original.model) != len(model.abstract_syntax_tree)
        or len(original.abstract_syntax_tree) != len(original.model)
    ):
        raise ValueError("Inconsistent original and transformed files")
    if not sw2007_initial and (model.steady_state_model or model.varobs):
        raise ValueError("Unsupported steady state or measurement metadata")
    variables = tuple(item.name for item in model.endogenous)
    shocks = tuple(item.name for item in model.exogenous)
    declarations = tuple(item.name for item in model.parameters)
    names = variables + shocks + declarations
    if len(set(name.lower() for name in names)) != len(names) or len(
        variables
    ) != len(model.abstract_syntax_tree):
        raise ValueError("Duplicate declaration or nonsquare system")
    try:
        params, std, horizon = _calibration(model, sw2007_initial)
        if (
            not params.keys() <= set(declarations)
            or set(std) != set(shocks)
            or any(x <= 0.0 for x in std.values())
        ):
            raise ValueError("Invalid declarations or shock scales")
        ctx = _Context(params, variables, shocks)
        rows = tuple(
            ctx.row(i, eq) for i, eq in enumerate(model.abstract_syntax_tree)
        )
        error = _compare(evidence.dynamic, rows, ctx)
    except ArithmeticError as exc:
        raise ValueError("Invalid calibration") from exc
    losses = (
        "Parameters substituted at calibration; source and tags retained separately",
    )
    if sw2007_initial:
        losses += (
            "Initial estimates only; no native statements, priors, estimation, mode, steady-state program, varobs binding or shock decomposition",
        )
    return LinearModel(
        evidence,
        variables,
        shocks,
        tuple(std[s] for s in shocks),
        rows,
        tuple(sorted(params.items())),
        error,
        horizon,
        losses,
    )


def _actions(model: LinearModel) -> list[dict[str, object]]:
    # Peel off terminal measurements identified by the reviewed varobs. A
    # measurement entering any other equation cannot leave the solver.
    measurements = set(
        wire.ModFile.model_validate_json(model.evidence.transformed).varobs
    )
    outputs = [name for name in model.variables if name not in measurements]
    equations: list[dict[str, object]] = []
    observers: list[dict[str, object]] = []
    seen: set[str] = set()
    for intercept, terms in model.rows:
        observed = [
            (key, weight) for key, weight in terms if key[0] in measurements
        ]
        if observed:
            (name, shift), weight = observed[0]
            if len(observed) != 1 or shift or weight != 1.0 or name in seen:
                raise ValueError("Non-terminal measurement")
            seen.add(name)
            expression: list[dict[str, str | int | float]] = [
                {"value": -intercept}
            ]
            for (variable, offset), coefficient in terms:
                if variable != name:
                    expression.extend(
                        (
                            {"ref": _id(variable), "shift": offset},
                            {"value": -coefficient},
                            {"op": "mul"},
                            {"op": "add"},
                        )
                    )
            observers.append(
                {
                    "output": _id(name),
                    "relation": "measurement",
                    "expression": expression,
                }
            )
        else:
            if len(equations) >= len(outputs):
                raise ValueError("Missing measurement")
            name = outputs[len(equations)]
            equations.append(
                {
                    "output": _id(name),
                    "relation": "identity",
                    "expression": _rpn(name, (intercept, terms)),
                }
            )
    if seen != measurements:
        raise ValueError("Unknown observation")
    result: list[dict[str, object]] = [
        {
            "id": "economics.dynare",
            "kind": "structure",
            "solver": "economics.linear",
            "equations": equations,
        }
    ]
    if observers:
        result.append(
            {
                "id": "economics.measure",
                "kind": "structure",
                "equations": observers,
            }
        )
    return result
