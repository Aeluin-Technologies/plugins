"""Offline comparison of an audited Snowdrop kernel with the economics QPM."""

from contextlib import redirect_stdout
from importlib import import_module
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np
from galadril_plugins.economics.qpm import (
    QpmParameters,
    Shock,
    quarterly_projection,
)
from numpy.typing import NDArray
from source import verify

type Matrix = NDArray[np.float64]
type Solution = tuple[Matrix, Matrix, Matrix, Matrix, Matrix]


@runtime_checkable
class Solver(Protocol):
    """The upstream function returns transition, constant, impact, news and inverse."""

    def solve_quadratic_equation(
        self,
        F: Matrix,
        C: Matrix,
        L: Matrix,
        c: Matrix,
        psi: Matrix,
        /,
        N: int,
        TOLERANCE: float,
    ) -> Solution: ...


def _load() -> Solver:
    spec = find_spec("verified_snowdrop_binder")
    if spec is None or spec.origin is None:
        raise ValueError("Pinned Snowdrop kernel absent")
    with Path(spec.origin).open("rb") as source:
        verify(source.read(3171))
    module = import_module("verified_snowdrop_binder")
    if not isinstance(module, Solver):
        raise ValueError("Missing upstream solver")
    return module


def _system(response: float) -> tuple[Matrix, Matrix, Matrix, Matrix]:
    # x, inflation, policy, real, forecasts 1–3, inflation lags 1–2.
    lead = np.zeros((9, 9), dtype=np.float64)
    now = np.eye(9, dtype=np.float64)
    lag = np.zeros_like(lead)
    innovations = -np.eye(9, 3, dtype=np.float64)
    lead[0, 0] = -0.1
    lag[0, 0] = -0.85
    lag[0, 3] = 0.1
    lead[1, 6] = -0.2
    lag[1, 0] = -0.3
    lag[1, 1] = -0.8
    lag[2, 2] = -0.5
    now[2, 0] = -0.25
    now[2, [1, 7, 8]] = -0.125
    lag[2, 8] = -0.125
    now[2, 4:7] = -0.125 * response
    lead[2, 6] = -0.125 * response
    now[3, 2] = -1.0
    lead[3, 1] = 1.0
    lead[4, 1] = lead[5, 4] = lead[6, 5] = -1.0
    lag[7, 1] = lag[8, 7] = -1.0
    return lead, now, lag, innovations


def _maximum(matrix: Matrix) -> float:
    if not np.all(np.isfinite(matrix)):
        raise ValueError("Nonfinite numeric result")
    return max(map(abs, map(float, matrix.flat)))


def _paths() -> tuple[tuple[Shock, ...], ...]:
    quiet = Shock()
    cases = tuple(
        (first,) + (quiet,) * 39
        for first in (
            quiet,
            Shock(policy=0.25),
            Shock(demand=1.0),
            Shock(supply=1.0),
        )
    )
    news = (
        (quiet,) * 4
        + (Shock(demand=-0.5), quiet, Shock(supply=0.75), Shock(policy=0.25))
        + (quiet,) * 32
    )
    return (*cases, news)


def _simulate(
    shocks: tuple[Shock, ...], transition: Matrix, impact: Matrix, news: Matrix
) -> tuple[Matrix, Matrix]:
    forcing = np.array(
        [(s.demand, s.supply, s.policy) for s in shocks], dtype=np.float64
    )
    # Backsolve the future shock contributions with no innovations after T.
    additions = np.zeros((len(shocks) + 1, 9), dtype=np.float64)
    for t in reversed(range(len(shocks))):
        additions[t] = impact @ forcing[t] + news @ additions[t + 1]
    states = np.zeros((len(shocks) + 2, 9), dtype=np.float64)
    for t in range(len(shocks) + 1):
        states[t + 1] = transition @ states[t] + additions[t]
    return states, forcing


def compare(solver: Solver, response: float) -> tuple[float, float, float]:
    """Require an admissible transition, original residuals and path agreement."""
    lead, now, lag, innovations = _system(response)
    log = StringIO()
    with redirect_stdout(log):
        transition, constant, impact, news, inverse = (
            solver.solve_quadratic_equation(
                lead,
                now,
                lag,
                np.zeros(9, dtype=np.float64),
                innovations,
                N=1000,
                TOLERANCE=1e-12,
            )
        )
    if log.getvalue():
        raise ValueError("Snowdrop reported a solver warning")
    reduced = now + lead @ transition
    if np.linalg.matrix_rank(now) != 9 or np.linalg.matrix_rank(reduced) != 9:
        raise ValueError("Rank-deficient current or reduced system")
    radius = max(map(float, np.abs(np.linalg.eigvals(transition))))
    if radius >= 1 - 1e-7:
        raise ValueError("Unstable transition")
    error = max(
        _maximum(reduced @ transition + lag),
        _maximum(reduced @ impact + innovations),
        _maximum(reduced @ news + lead),
        _maximum(reduced @ inverse - now),
        _maximum(constant),
    )
    if error >= 1e-9:
        raise ValueError(f"Disagreement in matrix equations: {error}")
    difference = 0.0
    for shocks in _paths():
        states, forcing = _simulate(shocks, transition, impact, news)
        residual = (
            states[2:] @ lead.T
            + states[1:-1] @ now.T
            + states[:-2] @ lag.T
            + forcing @ innovations.T
        )
        error = max(error, _maximum(residual))
        reference = quarterly_projection(
            shocks, parameters=QpmParameters(inflation_response=response)
        )
        expected = np.array(
            [(q.output_gap, q.inflation, q.policy) for q in reference.path],
            dtype=np.float64,
        )
        difference = max(
            difference,
            abs(reference.stable_radius - radius),
            _maximum(states[1:-1, :3] - expected),
        )
        if shocks[0].policy > 0 and states[2, 0] >= 0:
            raise ValueError("No second-quarter contraction")
    if error >= 1e-9 or difference >= 1e-8:
        raise ValueError(
            f"Disagreement: residual {error}, path/radius {difference}"
        )
    return radius, error, difference


if __name__ == "__main__":
    kernel = _load()
    for coefficient in (2.0, 1.5):
        print(coefficient, compare(kernel, coefficient))
