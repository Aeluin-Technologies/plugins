"""Independent, bounded Dynare dynamic-file computation for differential checks."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .arithmetic import finite, numeric, offsets
from .solution import Policy
from .wire import Dynamic

type _Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Comparison:
    """Maximum absolute discrepancies for one invocation of the two methods."""

    iterations: int
    steady: float
    transition: float
    impact: float
    irf: float
    forecast: float


def _maximum(matrix: _Array) -> float:
    return finite(float(np.linalg.norm(matrix.reshape(-1), ord=np.inf)))


def _iterate(
    lag: _Array, current: _Array, lead: _Array, innovation: _Array
) -> tuple[int, _Array, _Array]:
    transition = np.zeros_like(current)
    for count in range(1, 4097):
        lhs: _Array = current + lead @ transition
        updated: _Array = np.linalg.solve(lhs, -lag)
        if _maximum(updated - transition) < 1e-13:
            return count, updated, np.linalg.solve(lhs, -innovation)
        transition = updated
    raise ValueError("Finite-horizon transition did not converge")


def _paths(transition: _Array, initial: _Array) -> _Array:
    rows = [initial]
    for _ in range(7):
        rows.append(transition @ rows[-1])
    return np.stack(rows)


def _compare(policy: Policy) -> Comparison:
    model = policy.model
    dynamic = Dynamic.model_validate_json(model.evidence.dynamic).dynamic_model
    n = len(model.variables)
    matrices = {k: np.zeros((n, n), dtype=np.float64) for k in (-1, 0, 1)}
    shocks = np.zeros((n, len(model.shocks)), dtype=np.float64)
    values = dict(model.calibration)
    for temp in (*dynamic.temporary_terms_, *dynamic.temporary_terms_jacobian):
        values[temp.temporary_term] = numeric(temp.value, values)
    for entry in dynamic.jacobian.entries:
        value = numeric(entry.val, values)
        if entry.var in model.shocks:
            shocks[entry.eq - 1, model.shocks.index(entry.var)] = value
        else:
            matrices[entry.shift][
                entry.eq - 1, model.variables.index(entry.var)
            ] = value
    lag, current, lead = matrices.values()
    constants = -np.asarray(
        offsets(dynamic, values, model.variables + model.shocks),
        dtype=np.float64,
    )
    steady: _Array = np.linalg.solve(lag + current + lead, constants)
    steps, transition, impact = _iterate(lag, current, lead, shocks)
    discrepancy = 0.0
    for i, name in enumerate(model.shocks):
        expected = _paths(transition, impact[:, i] * model.deviations[i])
        discrepancy = max(
            discrepancy, _maximum(expected - np.asarray(policy.irf(name, 8)))
        )
    start = tuple(x + 0.01 for x in policy.steady)
    forecast = (
        _paths(transition, transition @ (np.asarray(start) - steady)) + steady
    )
    return Comparison(
        steps,
        _maximum(steady - np.asarray(policy.steady)),
        _maximum(transition - np.asarray(policy.transition)),
        _maximum(impact - np.asarray(policy.impact)),
        discrepancy,
        _maximum(forecast - np.asarray(policy.forecast(start, 8))),
    )


def compare(policy: Policy) -> Comparison:
    """Compare QZ against a finite-horizon solution of Dynare's dynamic file.

    Reject failure to converge or discrepancy beyond the preregistered limits.
    """
    try:
        result = _compare(policy)
    except np.linalg.LinAlgError as error:
        raise ValueError("Singular finite-horizon system") from error
    if (
        max(
            result.steady,
            result.transition,
            result.impact,
            result.irf,
            result.forecast,
        )
        > 1e-8
    ):
        raise ValueError("Dynare dynamic system discrepancy")
    return result
