"""Perfect-foresight aggregate blocks and finite-horizon sequence derivatives."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from math import isfinite

import numpy as np

from .households import Demand, Series, Vector, stationary


class Family(StrEnum):
    """Household block used to clear the quarterly goods market."""

    RANK = "rank"
    TANK = "tank"
    HANK_ONE = "hank_one"
    HANK_TWO = "hank_two"


@dataclass(frozen=True, slots=True)
class Parameters:
    """Scenario assumptions for behavioral sensitivity analysis."""

    hand_to_mouth: float = 0.35
    liquid_points: int = 9
    rate_floor: float = -0.01
    household_discount: float = 0.96
    illiquid_services: float = 0.045

    def __post_init__(self) -> None:
        if (
            not 0.96 <= self.household_discount <= 0.99
            or not 0.02 <= self.illiquid_services <= 0.045
        ):
            raise ValueError("outside supported HANK preferences")
        if (
            type(self.hand_to_mouth) is bool
            or not 0 <= self.hand_to_mouth < 0.95
        ):
            raise ValueError("invalid constrained share")
        if type(self.liquid_points) is not int or self.liquid_points not in (
            7,
            9,
            13,
        ):
            raise ValueError("unsupported grid resolution")
        if not -0.1 <= self.rate_floor < 0:
            raise ValueError("rate floor must lie below steady state")


@dataclass(frozen=True, slots=True)
class Response:
    """Fractional deviations and, for HANK, end-of-quarter portfolio levels."""

    output: Series
    inflation: Series
    consumption: Series
    rate: Series
    low_income: Series
    high_income: Series
    liquid: Series
    illiquid: Series
    no_liquid_assets: Series
    residual: float
    iterations: int


_DEFAULT = Parameters()


def _series(values: Vector) -> Series:
    return tuple(values.item(i) for i in range(len(values)))


def _prices(
    output: Vector, params: Parameters
) -> tuple[Vector, Vector, Vector]:
    inflation = np.zeros_like(output)
    future = 0.0
    for t in reversed(range(len(output))):
        future = 0.96 * future + 0.08 * output.item(t)
        inflation[t] = future
    nominal = np.maximum(1.5 * inflation + 0.25 * output, params.rate_floor)
    return inflation, nominal, nominal - np.append(inflation[1:], 0.0)


def _demand(
    family: Family, params: Parameters, output: Vector, levy: Vector
) -> Demand:
    _, _, real = _prices(output, params)
    if family in (Family.HANK_ONE, Family.HANK_TWO):
        return stationary(
            family == Family.HANK_TWO,
            params.liquid_points,
            params.household_discount,
            params.illiquid_services,
        ).demand(output, levy, real)
    share = params.hand_to_mouth if family == Family.TANK else 0.0
    savers = -np.cumsum(real[::-1])[::-1]
    empty = np.empty(0, dtype=np.float64)
    return Demand(
        (1 - share) * savers - share * levy, empty, empty, empty, empty, empty
    )


def _derivative(function: Callable[[Vector], Vector], origin: Vector) -> Vector:
    step = 1e-6
    basis = np.eye(len(origin), dtype=np.float64) * step
    columns = [
        (function(origin + basis[i, :]) - function(origin - basis[i, :]))
        / (2 * step)
        for i in range(len(origin))
    ]
    return np.column_stack(columns)


def _validate(family: Family, levy: Series) -> None:
    if (
        type(family) is not Family
        or type(levy) is not tuple
        or not 1 <= len(levy) <= 40
    ):
        raise ValueError("unknown household family or invalid horizon")
    if any(
        type(x) not in (float, int) or abs(x) > 0.05 or not isfinite(x)
        for x in levy
    ):
        raise ValueError("levy outside local scenario range")


def output_jacobian(
    family: Family, quarters: int, params: Parameters = _DEFAULT
) -> tuple[Series, ...]:
    """Differentiate all market-clearing conditions around the steady state."""
    if type(quarters) is not int or not 1 <= quarters <= 40:
        raise ValueError("invalid horizon")
    _validate(family, (0.0,))
    # The steady state is strictly interior. Keep both finite differences
    # on the smooth policy branch even if the actual floor is very close.
    params = replace(params, rate_floor=-0.1)
    base = np.zeros(quarters, dtype=np.float64)
    a = _derivative(
        lambda y: y - _demand(family, params, y, base).consumption, base
    )
    b = _derivative(
        lambda t: t + _demand(family, params, base, t).consumption, base
    )
    matrix = np.linalg.solve(a, b)
    return tuple(_series(matrix[i, :]) for i in range(quarters))


def simulate(
    family: Family, levy: Series, params: Parameters = _DEFAULT
) -> Response:
    """Clear the goods market with a damped Newton solve over dated output gaps."""
    _validate(family, levy)
    tax = np.array(levy, dtype=np.float64)
    output = np.zeros_like(tax)

    def excess(y: Vector) -> Vector:
        return y - tax - _demand(family, params, y, tax).consumption

    for iteration in range(25):
        gap = excess(output)
        error = max(map(abs, _series(gap)))
        if error < 1e-10:
            demand = _demand(family, params, output, tax)
            inflation, rate, _ = _prices(output, params)
            return Response(
                _series(output),
                _series(inflation),
                _series(demand.consumption),
                _series(rate),
                _series(demand.low),
                _series(demand.high),
                _series(demand.liquid),
                _series(demand.illiquid),
                _series(demand.constrained),
                error,
                iteration,
            )
        jacobian = _derivative(excess, output)
        if np.linalg.matrix_rank(jacobian) != len(output):
            raise ArithmeticError("singular market-clearing system")
        direction = np.linalg.solve(jacobian, gap)
        for power in range(12):
            candidate = output - direction * 0.5**power
            if (
                np.max(np.abs(candidate)) <= 0.2
                and np.max(np.abs(excess(candidate))) < error
            ):
                output = candidate
                break
        else:
            raise ArithmeticError("no locally admissible market-clearing step")
    raise ArithmeticError("market-clearing iteration limit")
