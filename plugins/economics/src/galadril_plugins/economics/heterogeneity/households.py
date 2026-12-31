"""Finite-state Bellman recursion and forward transport of household mass."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from numpy.typing import NDArray

type Vector = NDArray[np.float64]
type Series = tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Demand:
    """Aggregate and income-conditional consumption gaps plus asset stocks."""

    consumption: Vector
    low: Vector
    high: Vector
    liquid: Vector
    illiquid: Vector
    constrained: Vector


@dataclass(frozen=True, slots=True)
class Grid:
    """Cartesian product of two earnings states and allowable portfolios."""

    wealth: Vector
    illiquid: Vector
    earnings: Vector
    transition: Vector
    adjustment: float
    discount: float
    services: float

    def choose(
        self,
        continuation: Vector,
        net: float,
        profits: float,
        rate: float,
        supply: float,
    ) -> tuple[Vector, Vector, Vector]:
        """Integrate portfolio tastes conditional on access to illiquid wealth."""
        funds = (
            self.earnings[:, None] * net
            + profits
            + self.wealth
            + rate * (self.wealth - supply)
        )
        spending = funds[:, :, None] - self.wealth
        future = self.transition @ continuation
        service = self.services * self.illiquid
        scores = (
            np.log(np.maximum(spending, 1e-14))
            + self.discount * future[:, None, :]
            + service
        ) / 0.025
        scores[spending <= 0] = -np.inf
        value, policy = _inclusive(scores)
        if self.adjustment < 1:
            locked = np.not_equal(self.illiquid[:, None], self.illiquid)
            restricted, fixed = _inclusive(np.where(locked, -np.inf, scores))
            value = self.adjustment * value + (1 - self.adjustment) * restricted
            policy = self.adjustment * policy + (1 - self.adjustment) * fixed
        return value, policy, (policy * spending).sum(axis=2)

    def advance(self, mass: Vector, policy: Vector) -> Vector:
        """Transport the joint distribution through saving and earnings shocks."""
        return self.transition.T @ (mass[:, :, None] * policy).sum(axis=1)


def _inclusive(scores: Vector) -> tuple[Vector, Vector]:
    peak = np.max(scores, axis=2, keepdims=True)
    if not np.all(np.isfinite(peak)):
        raise ValueError("infeasible household budget")
    weights = np.exp(scores - peak)
    total = weights.sum(axis=2, keepdims=True)
    return 0.025 * (peak + np.log(total))[:, :, 0], weights / total


@dataclass(frozen=True, slots=True)
class Stationary:
    """Joint steady state, including the implicit public debt supply."""

    grid: Grid
    value: Vector
    mass: Vector
    spending: Vector
    supply: float

    def demand(self, output: Vector, levy: Vector, real: Vector) -> Demand:
        """Solve decisions backward, then measure consumption forward."""
        value, _, _ = self.grid.choose(
            self.value, 1, 0, real.item(-1), self.supply
        )
        decisions: list[tuple[Vector, Vector]] = []
        for t in reversed(range(len(output))):
            carry = real.item(t - 1) if t else 0.0
            value, policy, spending = self.grid.choose(
                value, 1 - levy.item(t), output.item(t), carry, self.supply
            )
            decisions.append((policy, spending))
        mass = self.mass
        baseline = (mass * self.spending).sum(axis=1)
        liquid = self.grid.wealth - self.grid.illiquid
        rows: list[tuple[float, float, float, float, float]] = []
        for policy, spending in reversed(decisions):
            change = 2 * ((mass * spending).sum(axis=1) - baseline)
            mass = self.grid.advance(mass, policy)
            rows.append(
                (
                    change.item(0),
                    change.item(1),
                    float((mass * liquid).sum()),
                    float((mass * self.grid.illiquid).sum()),
                    float(mass[:, liquid == 0].sum()),
                )
            )
        data = np.asarray(rows, dtype=np.float64)
        return Demand(
            data[:, :2].mean(axis=1),
            data[:, 0],
            data[:, 1],
            data[:, 2],
            data[:, 3],
            data[:, 4],
        )


@lru_cache(maxsize=6)
def stationary(
    two_assets: bool, points: int, discount: float, services: float
) -> Stationary:
    """Solve the normalized Bellman fixed point and invariant distribution."""
    liquid = np.linspace(0, 1.2, points)
    illiquid = np.repeat(
        np.array([0.0, 0.4, 0.8, 1.2] if two_assets else [0.0]), points
    )
    grid = Grid(
        np.tile(liquid, len(illiquid) // points) + illiquid,
        illiquid,
        np.array([0.6, 1.4]),
        np.array([[0.85, 0.15], [0.15, 0.85]]),
        0.25 if two_assets else 1.0,
        discount,
        services,
    )
    value = np.zeros((2, len(illiquid)), dtype=np.float64)
    for _ in range(1200):
        updated, policy, spending = grid.choose(value, 1, 0, 0, 0)
        updated -= updated.item(0, 0)
        if np.max(np.abs(updated - value)) < 1e-12:
            break
        value = updated
    else:
        raise ArithmeticError("household value failed to converge")
    mass = np.full_like(value, 1 / value.size)
    for _ in range(5000):
        new = grid.advance(mass, policy)
        if np.abs(new - mass).sum() < 1e-13:
            break
        mass = new
    else:
        raise ArithmeticError("wealth distribution failed to converge")
    if (
        abs(float(mass.sum()) - 1) > 1e-11
        or abs(float((mass * spending).sum()) - 1) > 1e-11
    ):
        raise ArithmeticError("invalid stationary mass or resource balance")
    for item in (
        grid.wealth,
        grid.illiquid,
        grid.earnings,
        grid.transition,
        value,
        mass,
        spending,
    ):
        item.flags.writeable = False
    return Stationary(
        grid, value, mass, spending, float((mass * grid.wealth).sum())
    )
