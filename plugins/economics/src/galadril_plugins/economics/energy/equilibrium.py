"""Exact quarterly competitive equilibrium with an imported intermediate."""

from dataclasses import dataclass
from math import exp, isfinite, log, pow


def _positive(*values: float) -> None:
    if any(isinstance(v, bool) or not isfinite(v) or v <= 0 for v in values):
        raise ValueError("positive finite real levels required")


@dataclass(frozen=True, slots=True)
class Allocation:
    """Gross output in final goods, end-of-period capital and real factor prices."""

    output: float
    capital: float
    consumption: float
    labor: float
    energy: float
    wage: float
    rent: float
    marginal_cost: float

    def __post_init__(self) -> None:
        _positive(
            self.output,
            self.capital,
            self.consumption,
            self.labor,
            self.wage,
            self.rent,
            self.marginal_cost,
        )
        if self.labor >= 1 or not isfinite(self.energy) or self.energy < 0:
            raise ValueError("infeasible labor or energy")


@dataclass(frozen=True, slots=True)
class Model:
    """Cobb-Douglas elasticities, discount factor and log leisure weight."""

    alpha: float = 0.33
    eta: float = 0.0
    beta: float = 0.99
    chi: float = 2.0

    def __post_init__(self) -> None:
        _positive(self.alpha, self.beta, self.chi)
        if (
            isinstance(self.eta, bool)
            or not 0 <= self.eta < 1 - self.alpha
            or self.beta >= 1
        ):
            raise ValueError(
                "positive labor share and discount below one required"
            )

    @property
    def labor_share(self) -> float:
        """Gross labor income per output unit under constant returns."""
        return 1 - self.alpha - self.eta

    @property
    def savings(self) -> float:
        """Full depreciation and log utility imply constant gross investment share."""
        return self.alpha * self.beta

    @property
    def labor(self) -> float:
        """Hours as a fraction of available time from the household FOC."""
        return self.labor_share / (
            self.labor_share + self.chi * (1 - self.eta - self.savings)
        )

    @property
    def roots(self) -> tuple[float, float]:
        """Log capital persistence and forward investment-share root."""
        return self.alpha / (1 - self.eta), (1 - self.eta) / self.savings

    def unit_cost(self, rent: float, wage: float, price: float) -> float:
        """Dual marginal cost at unit TFP, holding all input prices fixed."""
        _positive(rent, wage, price)
        cost = self.alpha * log(rent / self.alpha) + self.labor_share * log(
            wage / self.labor_share
        )
        if self.eta:
            cost += self.eta * log(price / self.eta)
        return exp(cost)

    def step(self, capital: float, tfp: float, price: float) -> Allocation:
        """Solve from predetermined capital, current productivity and relative price."""
        _positive(capital, tfp, price)
        technology = (
            log(tfp)
            + self.alpha * log(capital)
            + self.labor_share * log(self.labor)
        )
        if self.eta:
            technology += self.eta * log(self.eta / price)
        y = exp(technology / (1 - self.eta))
        wage = self.labor_share * y / self.labor
        rent = self.alpha * y / capital
        return Allocation(
            y,
            self.savings * y,
            (1 - self.eta - self.savings) * y,
            self.labor,
            self.eta * y / price,
            wage,
            rent,
            self.unit_cost(rent, wage, price) / tfp,
        )

    def steady(self) -> Allocation:
        """Deterministic fixed point with normalized productivity and price."""
        k = exp(log(self.step(1, 1, 1).capital) / (1 - self.roots[0]))
        return self.step(k, 1, 1)

    def residuals(
        self,
        previous_capital: float,
        tfp: float,
        price: float,
        allocation: Allocation,
    ) -> tuple[float, ...]:
        """Primal, dual, resource, labor and pathwise Euler checks in levels."""
        _positive(previous_capital, tfp, price)
        x = allocation
        y = x.output
        production = (
            tfp
            * pow(previous_capital, self.alpha)
            * pow(x.labor, self.labor_share)
            * pow(x.energy, self.eta)
        )
        future = self.step(x.capital, 1, 1)
        return (
            production - y,
            y - x.consumption - x.capital - price * x.energy,
            y - x.wage * x.labor - x.rent * previous_capital - price * x.energy,
            x.wage * (1 - x.labor) - self.chi * x.consumption,
            x.wage * x.labor - self.labor_share * y,
            x.rent * previous_capital - self.alpha * y,
            price * x.energy - self.eta * y,
            x.marginal_cost - 1,
            self.unit_cost(x.rent, x.wage, price) / tfp - x.marginal_cost,
            1 / x.consumption - self.beta * future.rent / future.consumption,
        )
