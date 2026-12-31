"""Closed-economy monetary equilibria with fully announced shock paths."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite

import numpy as np
from numpy.typing import NDArray

type _Vector = NDArray[np.float64]
type _Complex = NDArray[np.complex128]


def validate_inputs(*values: float) -> None:
    """Require bounded finite scalar inputs for percentage-based scenarios."""
    if any(
        type(x) not in (float, int) or abs(x) > 1e4 or not isfinite(x)
        for x in values
    ):
        raise ValueError("Expected finite, bounded economic inputs")


@dataclass(frozen=True, slots=True)
class Shock:
    """Additive demand in log percent and supply and policy in annual pp."""

    demand: float = 0.0
    supply: float = 0.0
    policy: float = 0.0

    def __post_init__(self) -> None:
        validate_inputs(self.demand, self.supply, self.policy)


@dataclass(frozen=True, slots=True)
class Quarter:
    """Output log gap and annualized inflation and nominal rate deviations."""

    output_gap: float
    inflation: float
    policy: float


@dataclass(frozen=True, slots=True)
class Projection:
    """Bounded equilibrium with absolute equation errors and BK root margins."""

    path: tuple[Quarter, ...]
    max_residual: float
    stable_radius: float
    unstable_radius: float


@dataclass(frozen=True, slots=True)
class NkParameters:
    """Quarterly discount, inverse EIS, Phillips slope and rate rule."""

    discount: float = 0.99
    risk_aversion: float = 1.0
    slope: float = 0.1
    inflation_response: float = 1.5
    output_response: float = 0.5

    def __post_init__(self) -> None:
        validate_inputs(
            self.discount,
            self.risk_aversion,
            self.slope,
            self.inflation_response,
            self.output_response,
        )
        if not (
            1e-8 <= self.discount < 1
            and self.risk_aversion >= 1e-8
            and self.slope > 0
        ):
            raise ValueError("Invalid preferences or price adjustment")


@dataclass(frozen=True, slots=True)
class QpmParameters:
    """Hybrid IS, Phillips curve and forecast-based policy coefficients."""

    demand_lead: float = 0.1
    demand_lag: float = 0.85
    real_rate: float = 0.1
    inflation_lead: float = 0.2
    slope: float = 0.3
    smoothing: float = 0.5
    inflation_response: float = 2.0
    output_response: float = 0.5

    def __post_init__(self) -> None:
        validate_inputs(
            self.demand_lead,
            self.demand_lag,
            self.real_rate,
            self.inflation_lead,
            self.slope,
            self.smoothing,
            self.inflation_response,
            self.output_response,
        )
        if not (
            1e-8 <= self.demand_lead <= 1
            and 0 <= self.demand_lag < 1
            and 1e-8 <= self.inflation_lead <= 1
            and 0 <= self.smoothing < 1
            and self.real_rate > 0
            and self.slope > 0
        ):
            raise ValueError("Invalid QPM transmission coefficients")


@dataclass(frozen=True, slots=True)
class QpmHistory:
    """Previous gaps, including the ex ante real rate and newest inflation first."""

    output_gap: float = 0.0
    real_rate: float = 0.0
    policy: float = 0.0
    inflation: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        if type(self.inflation) is not tuple or len(self.inflation) != 3:
            raise ValueError("Three quarterly inflation observations required")
        validate_inputs(
            self.output_gap, self.real_rate, self.policy, *self.inflation
        )


type _Transition = Callable[[_Vector, Shock], tuple[_Vector, Quarter]]
type _Residual = Callable[[_Vector, _Vector, Quarter, Shock], float]


def _solve(
    shocks: tuple[Shock, ...],
    initial: tuple[float, ...],
    jumps: int,
    step: _Transition,
    residual: _Residual,
) -> Projection:
    if (
        type(shocks) is not tuple
        or not 1 <= len(shocks) <= 400
        or any(type(s) is not Shock for s in shocks)
    ):
        raise ValueError("Expected 1 to 400 quarterly shocks")
    n = len(initial)
    size = n + jumps
    zero = np.zeros(size, dtype=np.float64)
    matrix = np.column_stack([step(v, Shock())[0] for v in np.eye(size)])
    roots, left = np.linalg.eig(matrix.T.astype(np.complex128))
    radii = np.abs(roots)
    unstable = radii > 1
    if np.min(np.abs(radii - 1)) < 1e-7 or np.count_nonzero(unstable) != jumps:
        raise ValueError("No unique bounded monetary equilibrium")
    projection: _Complex = left[:, unstable].T
    boundary = projection[:, n:]
    if (
        np.linalg.cond(boundary) > 1e8
        or np.linalg.matrix_rank(boundary) != jumps
    ):
        raise ValueError("Unstable modes do not identify the jumps")

    # The unstable coordinates vanish after the last innovation. Backsolve
    # only those coordinates. Re-project at each date to avoid explosive drift.
    target = np.zeros(jumps, dtype=np.complex128)
    targets = [target]
    for shock in reversed(shocks):
        target = (target - projection @ step(zero, shock)[0]) / roots[unstable]
        targets.append(target)

    def state(history: _Vector, goal: _Complex) -> _Vector:
        solution = np.linalg.solve(boundary, goal - projection[:, :n] @ history)
        if np.max(np.abs(solution.imag)) > 1e-9:
            raise ValueError("Non-real equilibrium")
        return np.concatenate((history, solution.real))

    current = state(np.array(initial, dtype=np.float64), targets.pop())
    path: list[Quarter] = []
    error = 0.0
    for shock in shocks:
        predicted, point = step(current, shock)
        following = state(predicted[:n], targets.pop())
        if not np.all(np.isfinite(following)) or not np.all(
            np.isfinite(predicted)
        ):
            raise ValueError("Non-finite equilibrium")
        error = max(
            error,
            max(map(abs, map(float, predicted - following))),
            residual(current, following, point, shock),
        )
        path.append(point)
        current = following
    if error >= 1e-9:
        raise ValueError("Equilibrium residual exceeds tolerance")
    return Projection(
        tuple(path),
        error,
        max(map(float, radii[~unstable]), default=0.0),
        min(map(float, radii[unstable])),
    )


_NK = NkParameters()
_QPM = QpmParameters()
_HISTORY = QpmHistory()


def new_keynesian(
    shocks: tuple[Shock, ...], *, parameters: NkParameters = _NK
) -> Projection:
    """Solve the Euler, Calvo Phillips and Taylor equations or reject indeterminacy."""
    p = parameters

    def step(v: _Vector, s: Shock) -> tuple[_Vector, Quarter]:
        x, pi = map(float, v)
        i = p.inflation_response * pi + p.output_response * x + s.policy
        lead_pi = (pi - 4 * p.slope * x - s.supply) / p.discount
        lead_x = x + (i - lead_pi) / (4 * p.risk_aversion) - s.demand
        return np.array([lead_x, lead_pi]), Quarter(x, pi, i)

    def residual(v: _Vector, w: _Vector, q: Quarter, s: Shock) -> float:
        x, pi = map(float, v)
        future, expected = map(float, w)
        return max(
            abs(
                x
                - future
                + (q.policy - expected) / (4 * p.risk_aversion)
                - s.demand
            ),
            abs(pi - p.discount * expected - 4 * p.slope * x - s.supply),
            abs(
                q.policy
                - p.inflation_response * pi
                - p.output_response * x
                - s.policy
            ),
        )

    return _solve(shocks, (), 2, step, residual)


def quarterly_projection(
    shocks: tuple[Shock, ...],
    *,
    parameters: QpmParameters = _QPM,
    history: QpmHistory = _HISTORY,
) -> Projection:
    """Solve a closed-economy Berg-style QPM with an exact stable continuation."""
    p = parameters

    def step(v: _Vector, s: Shock) -> tuple[_Vector, Quarter]:
        lag, real, rate, a, b, c, x, pi, f, g, h = map(float, v)
        future = (
            x - p.demand_lag * lag + p.real_rate * real - s.demand
        ) / p.demand_lead
        j = (
            pi - (1 - p.inflation_lead) * a - p.slope * lag - s.supply
        ) / p.inflation_lead
        target = (
            (pi + a + b + c) / 4
            + p.inflation_response * (f + g + h + j) / 4
            + p.output_response * x
        )
        i = p.smoothing * rate + (1 - p.smoothing) * target + s.policy
        return np.array([x, i - f, i, pi, a, b, future, f, g, h, j]), Quarter(
            x, pi, i
        )

    def residual(v: _Vector, w: _Vector, q: Quarter, s: Shock) -> float:
        lag, real, rate, a, b, c, x, pi, _, _, _ = map(float, v)
        future, f, g, h, j = map(float, w[6:])
        target = (
            (pi + a + b + c) / 4
            + p.inflation_response * (f + g + h + j) / 4
            + p.output_response * x
        )
        return max(
            abs(
                x
                - p.demand_lead * future
                - p.demand_lag * lag
                + p.real_rate * real
                - s.demand
            ),
            abs(
                pi
                - p.inflation_lead * j
                - (1 - p.inflation_lead) * a
                - p.slope * lag
                - s.supply
            ),
            abs(
                q.policy
                - p.smoothing * rate
                - (1 - p.smoothing) * target
                - s.policy
            ),
        )

    initial = (
        history.output_gap,
        history.real_rate,
        history.policy,
        *history.inflation,
    )
    return _solve(shocks, initial, 5, step, residual)


def project_gdp(
    levels: tuple[float, ...], horizon: int, *, parameters: QpmParameters = _QPM
) -> tuple[float, ...]:
    """Project real GDP from 40 consecutive quarterly levels and neutral rate and inflation gaps."""
    from math import exp, log

    if len(levels) != 40 or type(horizon) is not int or not 1 <= horizon <= 40:
        raise ValueError("Expected 40 levels and a 1–40 quarter horizon")
    if any(
        type(y) not in (int, float) or not 1e-15 <= y <= 1e15 for y in levels
    ):
        raise ValueError("Positive bounded real GDP levels required")
    values = tuple(map(log, levels))
    mean = sum(values) / 40
    slope = sum((t - 19.5) * (y - mean) for t, y in enumerate(values)) / sum(
        (t - 19.5) ** 2 for t in range(40)
    )
    trend = mean + 19.5 * slope
    history = QpmHistory(output_gap=100 * (values[-1] - trend))
    result = quarterly_projection(
        (Shock(),) * horizon, history=history, parameters=parameters
    )
    return tuple(
        exp(trend + h * slope + q.output_gap / 100)
        for h, q in enumerate(result.path, 1)
    )
