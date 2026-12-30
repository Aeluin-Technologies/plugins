"""Lower the solved equilibrium to the public GOL science compiler input."""

import json
import re
from dataclasses import dataclass

from .equilibrium import Model
from .inference import Comparison, Series, compare, validate_levels


def _equation(output: str, *tokens: float | str) -> dict[str, object]:
    expression: list[dict[str, object]] = []
    for token in tokens:
        if isinstance(token, (int, float)):
            expression.append({"value": token})
        elif token == "lag":
            expression.append({"ref": "economics.k", "shift": -1})
        elif "." in token:
            expression.append({"ref": token})
        else:
            expression.append({"op": token})
    relation = {
        "y": "constraint",
        "k": "transition",
        "c": "identity",
        "utility": "objective",
        "mc": "definition",
    }.get(output, "first_order")
    return {
        "output": "economics." + output,
        "expression": expression,
        "relation": relation,
    }


def _pin(plugin: str, digest: str) -> dict[str, str]:
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("invalid SHA-256 pin")
    return {
        "id": plugin,
        "version": "0.1.0" if plugin == "economics" else "1.0.0",
        "sha256": digest,
    }


def specification(
    model: Model, artifact: str, history: str, contributor: str | None = None
) -> bytes:
    """Emit the baseline or coupled replacement, with externally supplied immutable pins.

    Inputs are normalized real quantities. The caller must compile and verify
    these bytes and bind observations to history before authorizing a run.
    """
    if bool(model.eta) != (contributor is not None):
        raise ValueError("the import channel requires exactly one contributor")
    if not re.fullmatch("[0-9a-f]{64}", history):
        raise ValueError("invalid history digest")
    plugins = [_pin("economics", artifact)]
    y, labor, e, p = "economics.y", "economics.l", "economics.e", "energy.price"
    technology = (
        "economics.tfp",
        "lag",
        float(model.alpha),
        "pow",
        "mul",
        labor,
    )
    equations = [
        _equation("y", *technology, 1.0 - model.alpha, "pow", "mul"),
        _equation("k", y, model.savings, "mul"),
        _equation("l", model.labor),
        _equation(
            "utility",
            "economics.c",
            "log",
            1.0,
            labor,
            "sub",
            "log",
            float(model.chi),
            "mul",
            "add",
        ),
        _equation("rent", y, float(model.alpha), "mul", "lag", "div"),
        _equation("wage", y, model.labor_share, "mul", labor, "div"),
    ]
    external = ["economics.tfp"]
    outputs = ["y", "k", "l", "rent", "wage", "c", "mc", "utility"]
    actions: list[dict[str, object]] = [
        {
            "id": "economics.solve",
            "kind": "structure",
            "solver": "economics.growth",
            "equations": equations,
        }
    ]
    points: list[dict[str, object]] = []
    resources = (y, "economics.k", "sub")
    dual = (
        "economics.rent",
        float(model.alpha),
        "div",
        float(model.alpha),
        "pow",
        "economics.wage",
        model.labor_share,
        "div",
        model.labor_share,
        "pow",
        "mul",
    )
    if contributor is not None:
        plugins.append(_pin("energy", contributor))
        outputs.append("e")
        external.append(p)
        points.append(
            {
                "id": "economics.production",
                "mode": "coupled",
                "target": y,
                "allowed": ["energy"],
            }
        )
        actions.append(
            {
                "id": "energy.production",
                "kind": "structure",
                "point": "economics.production",
                "equations": [
                    _equation(
                        "y",
                        *technology,
                        model.labor_share,
                        "pow",
                        "mul",
                        e,
                        float(model.eta),
                        "pow",
                        "mul",
                    )
                ],
            }
        )
        equations.extend(
            (
                _equation("e", y, float(model.eta), "mul", p, "div"),
                _equation("c", *resources, p, e, "mul", "sub"),
                _equation(
                    "mc",
                    *dual,
                    p,
                    float(model.eta),
                    "div",
                    float(model.eta),
                    "pow",
                    "mul",
                    "economics.tfp",
                    "div",
                ),
            )
        )
    else:
        equations.extend(
            (
                _equation("c", *resources),
                _equation("mc", *dual, "economics.tfp", "div"),
            )
        )
    units = {"unit": "scalar", "frequency": "quarterly"}
    symbols: list[dict[str, object]] = [
        {"id": "economics." + name, "role": "endogenous", **units}
        for name in outputs
    ]
    symbols.extend(
        {"id": name, "external": True, "role": "exogenous", **units}
        for name in external
    )
    return json.dumps(
        {
            "format": "gol.science.v1",
            "plugins": plugins,
            "symbols": symbols,
            "actions": actions,
            "history": history,
            "points": points,
            "assumptions": [
                "full_depreciation",
                "perfect_competition",
                "log_consumption_and_leisure",
            ],
            "restrictions": ["positive_levels", "constant_returns"],
            "diagnostics": [
                "euler_residual",
                "gross_resources",
                "zero_profit",
                "dual_cost",
            ],
            "losses": [
                "optimization_lowered_to_policy",
                "normalized_scalar_units",
            ],
        },
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()


@dataclass(frozen=True, slots=True)
class ImportedEnergy:
    """Proposal to add competitive imported fuel at observed log real prices."""

    log_price: Series
    contributor: str

    def __post_init__(self) -> None:
        validate_levels(self.log_price)
        _pin("energy", self.contributor)


@dataclass(frozen=True, slots=True)
class Study:
    """Estimated comparison and exact bytes to submit separately for compilation."""

    comparison: Comparison
    baseline: bytes
    candidate: bytes


def case(
    log_output: Series,
    imports: ImportedEnergy,
    train: int,
    artifact: str,
    history: str,
) -> Study:
    """Fit and lower the paired models using the same externally pinned data vintage."""
    result = compare(log_output, imports.log_price, train)
    return Study(
        result,
        specification(result.baseline.model, artifact, history),
        specification(
            result.candidate.model, artifact, history, imports.contributor
        ),
    )
