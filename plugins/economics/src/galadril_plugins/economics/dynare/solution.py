"""Compile affine rows to the common equilibrium backend and safe Dynare text."""

import re
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .. import dsge
from .arithmetic import finite
from .importer import LinearModel

type Vector = tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Policy:
    """Stationary rule, derivative discrepancies and state order are explicit."""

    model: LinearModel
    steady: Vector
    equilibrium: dsge.Equilibrium
    steady_residual: float

    @property
    def transition(self) -> dsge.Matrix:
        """Map one lagged deviation to the conditional mean."""
        return self.equilibrium.transition

    @property
    def impact(self) -> dsge.Matrix:
        """Map one innovation in original units to each endogenous variable."""
        return self.equilibrium.impact

    def _propagate(self, state: Vector) -> Vector:
        return tuple(
            finite(sum(x * y for x, y in zip(row, state, strict=True)))
            for row in self.transition
        )

    def irf(self, shock: str, horizon: int) -> dsge.Matrix:
        """Deviations for one standard deviation at period zero, including impact."""
        _check_horizon(horizon)
        j = self.model.shocks.index(shock)
        state = tuple(
            finite(row[j] * self.model.deviations[j]) for row in self.impact
        )
        result = [state]
        for _ in range(horizon - 1):
            result.append(self._propagate(result[-1]))
        return tuple(result)

    def forecast(self, initial: Vector, horizon: int) -> dsge.Matrix:
        """Return conditional means in levels starting next quarter."""
        _check_horizon(horizon)
        state = tuple(
            finite(x - y) for x, y in zip(initial, self.steady, strict=True)
        )
        result: list[Vector] = []
        for _ in range(horizon):
            state = self._propagate(state)
            result.append(
                tuple(
                    finite(x + y)
                    for x, y in zip(state, self.steady, strict=True)
                )
            )
        return tuple(result)


def _check_horizon(horizon: int) -> None:
    if type(horizon) is not int or not 1 <= horizon <= 512:
        raise ValueError("Unsupported horizon")


def solve(model: LinearModel) -> Policy:
    """Run the affine reference backend; no deployment or publication authority."""

    def block(names: tuple[str, ...], shift: int) -> dsge.Matrix:
        return tuple(
            tuple(weights.get((name, shift), 0.0) for name in names)
            for _, terms in model.rows
            for weights in [dict(terms)]
        )

    lag, current, lead = (block(model.variables, j) for j in (-1, 0, 1))
    shocks = block(model.shocks, 0)
    system: NDArray[np.float64] = (
        np.asarray(lag, dtype=np.float64)
        + np.asarray(current, dtype=np.float64)
        + np.asarray(lead, dtype=np.float64)
    )
    intercept: NDArray[np.float64] = np.asarray(
        [row[0] for row in model.rows], dtype=np.float64
    )
    try:
        if np.linalg.cond(system) > 1e10:
            raise ValueError("Ill-conditioned steady state")
        point: NDArray[np.float64] = np.linalg.solve(system, -intercept)
        residuals: NDArray[np.float64] = system @ point + intercept
        error = max(abs(residuals.item(i)) for i in range(len(point)))
    except np.linalg.LinAlgError as exc:
        raise ValueError("Invalid steady state") from exc
    if not error < 1e-8:
        raise ValueError("Excessive stationary residual")
    equilibrium = dsge.solve(lag, current, lead, shocks)
    return Policy(
        model,
        tuple(finite(point.item(i)) for i in range(len(point))),
        equilibrium,
        error,
    )


def export_model(model: LinearModel) -> bytes:
    """Emit only checked coefficients and declarations. Never replay native text."""
    # Dynare 7 rounds NumConstNode values to six significant digits.
    # Preserve precision via parameter initialization strings instead.
    valid = set(model.variables + model.shocks)
    if not all(
        re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,59}", name) for name in valid
    ):
        raise ValueError("Invalid export name")
    if model.horizon is not None:
        _check_horizon(model.horizon)
    coefficients: dict[float, str] = {}
    names = {name.lower() for name in model.variables + model.shocks}

    def literal(value: float) -> str:
        if value in (0.0, 1.0, -1.0):
            return f"({value:.0f})"
        name = f"coef_{len(coefficients)}"
        if name in names:
            raise ValueError("Coefficient name collision")
        return coefficients.setdefault(value, name)

    equations: list[str] = []
    for intercept, terms in model.rows:
        pieces = [literal(intercept)]
        for (name, shift), weight in terms:
            if (
                name not in valid
                or type(shift) is not int
                or shift not in (-1, 0, 1)
            ):
                raise ValueError("Invalid export coordinate")
            suffix = f"({shift})" if shift else ""
            pieces.append(f"{literal(weight)}*{name}{suffix}")
        equations.append("+".join(pieces) + " = 0;")
    if len(coefficients) > 256:
        raise ValueError("Too many distinct calibration constants")
    lines = [
        "var " + " ".join(model.variables) + ";",
        "varexo " + " ".join(model.shocks) + ";",
    ]
    if coefficients:
        lines.append("parameters " + " ".join(coefficients.values()) + ";")
        lines.extend(
            f"{name} = {value:.17g};" for value, name in coefficients.items()
        )
    lines.extend(["model(linear);", *equations])
    lines.extend(["end;", "shocks;"])
    for shock, std in zip(model.shocks, model.deviations, strict=True):
        lines.append(f"var {shock}; stderr {std:.17g};")
    lines.append("end;")
    if model.horizon:
        lines.append(f"stoch_simul(order=1,irf={model.horizon});")
    return ("\n".join(lines) + "\n").encode("ascii")
