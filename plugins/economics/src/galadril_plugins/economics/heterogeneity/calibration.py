"""Minimum-distance sensitivity to ECB WP 2170 Figure 7 (HFCS wave 2)."""

from dataclasses import dataclass
from itertools import product

import numpy as np

from .equilibrium import Parameters
from .households import stationary


@dataclass(frozen=True, slots=True)
class Fit:
    """Stationary model shares and the parameters used to obtain them."""

    params: Parameters
    poor: float
    wealthy: float

    @property
    def loss(self) -> float:
        """Return equally weighted squared deviations from euro area shares."""
        return (self.poor - 0.107) ** 2 + (self.wealthy - 0.133) ** 2


def fit_hfcs(liquid_points: int = 9) -> Fit:
    """Fit two HANK household parameters on a fixed, bounded candidate grid."""
    candidates: list[Fit] = []
    for discount, services in product(
        (0.96, 0.97, 0.98, 0.99), (0.02, 0.03, 0.04, 0.045)
    ):
        params = Parameters(
            liquid_points=liquid_points,
            household_discount=discount,
            illiquid_services=services,
        )
        state = stationary(True, liquid_points, discount, services)
        grid = state.grid
        liquid = grid.wealth - grid.illiquid
        constrained = np.less_equal(liquid, grid.earnings[:, None] / 6 + 1e-12)
        poor = float(state.mass[constrained & np.equal(grid.illiquid, 0)].sum())
        wealthy = float(
            state.mass[constrained & np.greater(grid.illiquid, 0)].sum()
        )
        candidates.append(Fit(params, poor, wealthy))
    return min(candidates, key=lambda fit: fit.loss)
