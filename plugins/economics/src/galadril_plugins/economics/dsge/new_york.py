"""FRBNY Model 1002 ss10 fixed-parameter reference system."""

from dataclasses import dataclass
from hashlib import sha256

import numpy as np
from numpy.typing import NDArray

from .equilibrium import Matrix

type _Array = NDArray[np.float64]
_TRANSITION = "a41d1c73722e4ff6b38d54fdf7c1ea2d26b5c0fe8fe480047ec0096c043a4bc8"
_MEASUREMENT = (
    "2a4df3192df201937063213930407003cad3952161c91a34fb337c7cf585dd21"
)


@dataclass(frozen=True, slots=True)
class Model1002Paths:
    """Rows are quarters, columns are all 19 ss10 observables in FRBNY units.

    The unconditional monetary impulse is a deviation. Conditional moments
    include observation intercepts and assume a known zero initial state.
    """

    monetary_impulse: Matrix
    mean: Matrix
    standard_deviation: Matrix


def _check(data: bytes, length: int, digest: str) -> None:
    if (
        type(data) is not bytes
        or len(data) != length
        or sha256(data).hexdigest() != digest
    ):
        raise ValueError("FRBNY ss10 fixture identity mismatch")


def _block(file: bytes, offset: int, rows: int, columns: int) -> _Array:
    # Only for the authenticated byte layouts above, in Julia column order.
    return np.frombuffer(
        file, dtype="<f8", count=rows * columns, offset=offset
    ).reshape((rows, columns), order="F")


def _observations(array: _Array, horizon: int) -> Matrix:
    return tuple(
        tuple(array.item(19 * t + i) for i in range(19)) for t in range(horizon)
    )


def model1002(
    transition: bytes,
    measurement: bytes,
    horizon: int = 20,
    *,
    rates: tuple[float, ...] = (),
) -> Model1002Paths:
    """Propagate the exact FRBNY test solution from its two pinned HDF5 files.

    Optionally condition the first quarters on observed nominal rate levels
    in quarterly percentage points. Raises ValueError for unsupported files,
    invalid conditions or a horizon outside 1–40 quarters.
    """
    if type(horizon) is not int or not 1 <= horizon <= 40:
        raise ValueError("Expected 1 to 40 quarters")
    if len(rates) > horizon or any(
        type(x) not in (int, float) or not abs(x) <= 100 for x in rates
    ):
        raise ValueError("Invalid quarterly nominal rate condition")
    _check(transition, 75296, _TRANSITION)
    _check(measurement, 24512, _MEASUREMENT)
    # CCC and EE are identically zero, QQ is diagonal in this fixture.
    dynamics = _block(transition, 2048, 84, 84)
    impact = _block(transition, 58496, 84, 24)
    loading = _block(measurement, 2048, 19, 84)
    intercept = _block(measurement, 14816, 19, 1)
    covariance = _block(measurement, 14968, 24, 24)
    response = impact * np.sqrt(covariance.diagonal())
    path = np.zeros((19 * horizon, 24 * horizon))
    for lag in range(horizon):
        effects = loading @ response
        for start in range(horizon - lag):
            row = 19 * (start + lag)
            path[row : row + 19, start * 24 : start * 24 + 24] = effects
        response = dynamics @ response
    mean = np.tile(intercept.ravel(), horizon)
    residual = path
    if rates:
        # Project iid innovations onto the affine space of rate observations.
        selectors = slice(5, 19 * len(rates), 19)
        q, r = np.linalg.qr(path[selectors].T)
        projected = path @ q
        mean += projected @ np.linalg.solve(
            r.T, np.asarray(rates) - mean[selectors]
        )
        residual = path - projected @ q.T
    return Model1002Paths(
        _observations(path[:, 6], horizon),
        _observations(mean, horizon),
        _observations(np.linalg.norm(residual, axis=1), horizon),
    )
