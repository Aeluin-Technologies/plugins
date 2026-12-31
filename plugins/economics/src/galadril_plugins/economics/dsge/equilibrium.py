"""Local rational expectations equilibrium with one lead and one lag."""

from dataclasses import dataclass
from math import isfinite

import numpy as np
from numpy.typing import NDArray
from scipy.linalg import ordqz

type Matrix = tuple[tuple[float, ...], ...]
type _Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Equilibrium:
    """Stationary rule y(t) = transition y(t-1) + impact eps(t)."""

    transition: Matrix
    impact: Matrix
    radius: float
    residual: float


def _matrix(values: _Array) -> Matrix:
    return tuple(
        tuple(values.item(i, j) for j in range(len(values.T)))
        for i in range(len(values))
    )


def _coefficients(rows: Matrix, size: int, width: int) -> _Array:
    if len(rows) != size or any(len(row) != width for row in rows):
        raise ValueError("Inconsistent equilibrium dimensions")
    if any(
        type(x) not in (float, int) or abs(x) > 1e12 or not isfinite(x)
        for row in rows
        for x in row
    ):
        raise ValueError("Invalid equilibrium coefficient")
    return np.asarray(rows, dtype=np.float64)


def solve(
    lag: Matrix, current: Matrix, lead: Matrix, innovations: Matrix
) -> Equilibrium:
    """Solve L y(-1) + C y + F E[y(+1)] + D eps = 0 for iid surprises.

    Rows are equations. Columns follow the endogenous and innovation orders.
    Raises ValueError for unsupported sizes or unresolved determinacy.
    """
    n = len(current)
    if (
        not 1 <= n <= 256
        or not innovations
        or not 1 <= len(innovations[0]) <= 256
    ):
        raise ValueError("Expected 1 to 256 variables and shocks")
    past, now, future = (
        _coefficients(block, n, n) for block in (lag, current, lead)
    )
    shocks = _coefficients(innovations, n, len(innovations[0]))
    eye = np.eye(n)
    zero = np.zeros_like(eye)
    left = np.block([[-now, -past], [eye, zero]])
    right = np.block([[future, zero], [zero, eye]])
    try:
        _, _, alpha, beta, _, vectors = ordqz(
            left, right, sort="iuc", output="real"
        )
        a, b = np.abs(alpha), np.abs(beta)
        if (
            np.any(np.abs(a - b) <= 1e-9 * np.maximum(1.0, a + b))
            or np.count_nonzero(a < b) != n
        ):
            raise ValueError("No unique stable equilibrium")
        # A stable invariant subspace must project onto all lagged states.
        base = vectors[n:, :n]
        if np.linalg.cond(base) > 1e10:
            raise ValueError("Singular stable subspace")
        transition = np.linalg.solve(base.T, vectors[:n, :n].T).T
        system = now + future @ transition
        impact = np.linalg.solve(system, -shocks)
        radius = _maximum(np.abs(np.linalg.eigvals(transition)))
        errors = np.hstack(
            (system @ transition + past, system @ impact + shocks)
        )
        residual = _maximum(np.abs(errors))
    except np.linalg.LinAlgError as error:
        raise ValueError("Equilibrium decomposition failed") from error
    if not (radius < 1 and residual < 1e-8):
        raise ValueError("Equilibrium failed stability or residual check")
    return Equilibrium(_matrix(transition), _matrix(impact), radius, residual)


def _maximum(values: _Array) -> float:
    return values.item(values.argmax())
