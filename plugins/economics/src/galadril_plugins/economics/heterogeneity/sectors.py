"""Two-sector HANK with state-dependent expenditure shares and a common CPI."""

from dataclasses import dataclass

import numpy as np

from .equilibrium import Parameters
from .households import Demand, Series, Stationary, Vector, stationary


def _bounded(value: float, lower: float, upper: float) -> None:
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError("sector parameter outside the local specification")


@dataclass(frozen=True, slots=True)
class SectorMix:
    """Staples expenditure shares and slopes per own-sector output gap."""

    low_share: float = 0.65
    high_share: float = 0.35
    public_share: float = 0.5
    staples_slope: float = 0.14
    services_slope: float = 0.05

    def __post_init__(self) -> None:
        _bounded(self.low_share, 0.2, 0.8)
        _bounded(self.high_share, 0.2, 0.8)
        _bounded(self.public_share, 0.0, 1.0)
        _bounded(self.staples_slope, 0.01, 0.25)
        _bounded(self.services_slope, 0.01, 0.25)


@dataclass(frozen=True, slots=True)
class Quarter:
    """Quantity gaps in GDP units, price gaps and conditional CPI spending gaps."""

    staples: float
    services: float
    staples_inflation: float
    services_inflation: float
    inflation: float
    relative_price: float
    rate: float
    low: float
    high: float


@dataclass(frozen=True, slots=True)
class SectorPath:
    """Stationary expenditure weight, equilibrium and maximum goods residual."""

    staples_weight: float
    quarters: tuple[Quarter, ...]
    residual: float
    iterations: int


@dataclass(frozen=True, slots=True)
class _Markets:
    goods: Vector
    observations: tuple[
        Vector, Vector, Vector, Vector, Vector, Vector, Vector, Vector, Vector
    ]


@dataclass(frozen=True, slots=True)
class _Economy:
    households: Stationary
    tax: Vector
    mix: SectorMix
    floor: float
    weight: float
    discount: Vector

    def markets(self, quantities: Vector) -> _Markets:
        """Return both dated excess supplies and the implied household paths."""
        n = len(self.tax)
        x, z = quantities[:n], quantities[n:]
        w = self.weight
        first = self.discount @ x * (self.mix.staples_slope / w)
        second = self.discount @ z * (self.mix.services_slope / (1 - w))
        relative = np.cumsum(first - second)
        cpi = w * first + (1 - w) * second
        nominal = np.maximum(1.5 * cpi + 0.25 * (x + z), self.floor)
        real = nominal - np.append(cpi[1:], 0.0)
        demand = self.households.demand(x + z, self.tax, real)
        staples = self.staples_demand(demand, relative)
        services = demand.consumption + self.tax - staples
        return _Markets(
            np.concatenate((x - staples, z - services)),
            (
                x,
                z,
                first,
                second,
                cpi,
                relative,
                nominal,
                demand.low,
                demand.high,
            ),
        )

    def staples_demand(self, demand: Demand, relative: Vector) -> Vector:
        """Convert private and public staples budgets into baseline quantities."""
        private = (
            self.mix.low_share * demand.low + self.mix.high_share * demand.high
        ) / 2
        return (
            private
            + self.mix.public_share * self.tax
            - self.weight * (1 - self.weight) * relative
        )

    def excess(self, quantities: Vector) -> Vector:
        """Expose the stacked residual for numerical differentiation."""
        return self.markets(quantities).goods


def _economy(levy: Series, mix: SectorMix, params: Parameters) -> _Economy:
    if type(levy) is not tuple or not 1 <= len(levy) <= 16:
        raise ValueError("expected one to sixteen quarterly levies")
    for value in levy:
        _bounded(value, -0.05, 0.05)
    steady = stationary(
        True,
        params.liquid_points,
        params.household_discount,
        params.illiquid_services,
    )
    spending = (steady.mass * steady.spending).sum(axis=1)
    weight = mix.low_share * spending.item(0) + mix.high_share * spending.item(
        1
    )
    dates = np.arange(len(levy))
    discount = np.triu(0.96 ** (dates[None, :] - dates[:, None]))
    return _Economy(
        steady,
        np.asarray(levy, dtype=np.float64),
        mix,
        params.rate_floor,
        weight,
        np.asarray(discount, dtype=np.float64),
    )


def _step(economy: _Economy, quantities: Vector, imbalance: Vector) -> Vector:
    matrix = np.empty((len(quantities), len(quantities)), dtype=np.float64)
    for i in range(len(quantities)):
        offset = np.zeros_like(quantities)
        offset[i] = 1e-6
        matrix[:, i] = (
            economy.excess(quantities + offset)
            - economy.excess(quantities - offset)
        ) / 2e-6
    if not np.linalg.cond(matrix) < 1e9:
        raise ArithmeticError("ill-conditioned sector equilibrium")
    candidate = quantities - np.linalg.solve(matrix, imbalance)
    scale = np.repeat([economy.weight, 1 - economy.weight], len(economy.tax))
    if not np.all(np.abs(candidate) <= 0.2 * scale):
        raise ArithmeticError("quantity gap beyond local sector approximation")
    return candidate


_DEFAULT_MIX = SectorMix()
_DEFAULT_PARAMETERS = Parameters()


def simulate_sectors(
    levy: Series,
    mix: SectorMix = _DEFAULT_MIX,
    params: Parameters = _DEFAULT_PARAMETERS,
) -> SectorPath:
    """Clear two goods markets under a simultaneous, announced quarterly levy.

    Raises:
        ValueError: Invalid levy, parameters or horizon.
        ArithmeticError: Unstable step or failure to clear either market.
    """
    economy = _economy(levy, mix, params)
    quantities = np.zeros(2 * len(levy), dtype=np.float64)
    for iteration in range(16):
        state = economy.markets(quantities)
        error = max(abs(state.goods.item(i)) for i in range(len(state.goods)))
        if error < 1e-10:
            quarters = tuple(
                Quarter(*(v.item(i) for v in state.observations))
                for i in range(len(levy))
            )
            return SectorPath(economy.weight, quarters, error, iteration)
        quantities = _step(economy, quantities, state.goods)
    raise ArithmeticError("two-sector equilibrium did not converge")
