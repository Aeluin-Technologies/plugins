"""Bilateral goods clearing with a single policy rate and separate budgets."""

from dataclasses import astuple, dataclass

import numpy as np

from .projection import validate_inputs


@dataclass(frozen=True, slots=True)
class Budget:
    """Fiscal deviations in pp of baseline quarterly GDP plus technology and cost shocks."""

    purchases: float = 0.0
    taxes: float = 0.0
    productivity: float = 0.0
    energy: float = 0.0

    def __post_init__(self) -> None:
        validate_inputs(
            self.purchases, self.taxes, self.productivity, self.energy
        )


@dataclass(frozen=True, slots=True)
class Economy:
    """National transmission coefficients and debt relative to annual GDP."""

    tax_rate: float
    debt_ratio: float
    productivity_memory: float
    credit_sensitivity: float
    hiring: float
    energy_pass_through: float
    import_propensity: float

    def __post_init__(self) -> None:
        validate_inputs(
            self.tax_rate,
            self.debt_ratio,
            self.productivity_memory,
            self.credit_sensitivity,
            self.hiring,
            self.energy_pass_through,
            self.import_propensity,
        )
        if not (
            0 <= self.tax_rate < 1
            and 0 <= self.debt_ratio <= 4
            and 0 <= self.productivity_memory < 1
            and 0 <= self.credit_sensitivity <= 2
            and 0 < self.hiring <= 1
            and 0 <= self.energy_pass_through <= 1
            and 0 <= self.import_propensity < 1
        ):
            raise ValueError("Invalid national transmission parameters")


@dataclass(frozen=True, slots=True)
class Member:
    """GDP contributions, labor and productivity gaps, annualized inflation and fiscal flows."""

    output: float = 0.0
    consumption: float = 0.0
    investment: float = 0.0
    exports: float = 0.0
    imports: float = 0.0
    employment: float = 0.0
    productivity: float = 0.0
    credit: float = 0.0
    inflation: float = 0.0
    taxes: float = 0.0
    interest: float = 0.0
    debt: float = 0.0


@dataclass(frozen=True, slots=True)
class UnionQuarter:
    """Two economies and their common annualized nominal policy rate deviation."""

    members: tuple[Member, Member] = (Member(), Member())
    policy: float = 0.0


@dataclass(frozen=True, slots=True)
class UnionProjection:
    """Deterministic quarterly outcomes and stability and accounting diagnostics."""

    path: tuple[UnionQuarter, ...]
    stable_radius: float
    max_residual: float


@dataclass(frozen=True, slots=True)
class _Demand:
    consumption: float
    investment: float
    productivity: float
    credit: float
    taxes: float


def _demand(e: Economy, lag: Member, b: Budget, policy: float) -> _Demand:
    real = policy - lag.inflation
    credit = 0.7 * lag.credit - e.credit_sensitivity * real - 0.002 * lag.debt
    taxes = b.taxes + 0.06 * lag.debt
    consumption = (
        0.55 * lag.consumption
        + 0.06 * lag.employment
        - 0.15 * taxes
        - 0.04 * real
    )
    investment = (
        0.5 * lag.investment + 0.12 * lag.output + 0.1 * credit - 0.04 * real
    )
    productivity = e.productivity_memory * lag.productivity + b.productivity
    return _Demand(consumption, investment, productivity, credit, taxes)


def _member(
    e: Economy,
    lag: Member,
    b: Budget,
    d: _Demand,
    y: float,
    exports: float,
    policy: float,
) -> Member:
    employment = (1 - e.hiring) * lag.employment + e.hiring * (
        y - d.productivity
    )
    inflation = (
        0.6 * lag.inflation
        + 0.25 * (y - d.productivity)
        + e.energy_pass_through * b.energy
    )
    taxes = d.taxes + e.tax_rate * y
    interest = 0.005 * lag.debt + e.debt_ratio * policy
    debt = lag.debt + interest + b.purchases - taxes
    consumption = d.consumption + 0.15 * (1 - e.tax_rate) * y
    return Member(
        y,
        consumption,
        d.investment,
        exports,
        e.import_propensity * y,
        employment,
        d.productivity,
        d.credit,
        inflation,
        taxes,
        interest,
        debt,
    )


def _advance(
    lag: UnionQuarter,
    home: Economy,
    foreign: Economy,
    weight: float,
    a: Budget,
    b: Budget,
    shock: float,
) -> UnionQuarter:
    one, two = lag.members
    da = _demand(home, one, a, lag.policy)
    db = _demand(foreign, two, b, lag.policy)

    # Goods clearing after disposable-income feedback and reciprocal imports.
    ratio = weight / (1 - weight)
    ma = home.import_propensity
    mb = foreign.import_propensity
    ca = 1 + ma - 0.15 * (1 - home.tax_rate)
    cb = 1 + mb - 0.15 * (1 - foreign.tax_rate)
    ya = da.consumption + da.investment + a.purchases
    yb = db.consumption + db.investment + b.purchases
    det = ca * cb - ma * mb
    x = (cb * ya + mb * yb / ratio) / det
    y = (ca * yb + ma * ya * ratio) / det
    left = _member(home, one, a, da, x, mb * y / ratio, lag.policy)
    right = _member(foreign, two, b, db, y, ma * x * ratio, lag.policy)
    inflation = weight * left.inflation + (1 - weight) * right.inflation
    gap = weight * (x - left.productivity) + (1 - weight) * (
        y - right.productivity
    )
    rate = 0.65 * lag.policy + 0.35 * (1.5 * inflation + 0.5 * gap) + shock
    return UnionQuarter((left, right), rate)


def _radius(home: Economy, foreign: Economy, weight: float) -> float:
    columns: list[tuple[float, ...]] = []
    for basis in np.eye(25):
        state = UnionQuarter(
            (
                Member(*map(float, basis[:12])),
                Member(*map(float, basis[12:24])),
            ),
            next(map(float, basis[-1:])),
        )
        outcome = _advance(
            state, home, foreign, weight, Budget(), Budget(), 0.0
        )
        a, b = outcome.members
        columns.append((*astuple(a), *astuple(b), outcome.policy))
    return max(map(float, np.abs(np.linalg.eigvals(np.array(columns)))))


_HOME = Economy(0.4, 1.1, 0.8, 0.25, 0.3, 0.2, 0.2)
_FOREIGN = Economy(0.34, 0.8, 0.7, 0.35, 0.4, 0.3, 0.05)


def monetary_union(
    budgets: tuple[Budget, ...],
    *,
    partner: tuple[Budget, ...] | None = None,
    policy: tuple[float, ...] | None = None,
    home: Economy = _HOME,
    foreign: Economy = _FOREIGN,
    weight: float = 0.2,
) -> UnionProjection:
    """Simulate a stable two-member monetary union with lagged debt-service repricing."""
    validate_inputs(weight)
    n = len(budgets)
    if not 1 <= n <= 400 or not 0.01 <= weight <= 0.99:
        raise ValueError("Expected 1–400 quarters and bounded GDP share")
    other = (Budget(),) * n if partner is None else partner
    rates = (0.0,) * n if policy is None else policy
    if len(other) != n or len(rates) != n:
        raise ValueError("Shock paths must have identical horizons")
    if any(type(x) is not Budget for x in (*budgets, *other)):
        raise ValueError("Both members require quarterly budget inputs")
    validate_inputs(*rates)
    radius = _radius(home, foreign, weight)
    if radius >= 1 - 1e-7:
        raise ValueError("Unstable monetary union")
    path: list[UnionQuarter] = []
    lag = UnionQuarter()
    error = 0.0
    for a, b, shock in zip(budgets, other, rates, strict=True):
        point = _advance(lag, home, foreign, weight, a, b, shock)
        left, right = point.members
        error = max(
            error,
            abs(weight * left.exports - (1 - weight) * right.imports),
            abs(weight * left.imports - (1 - weight) * right.exports),
        )
        for previous, current, budget in zip(
            lag.members, point.members, (a, b), strict=True
        ):
            error = max(
                error,
                abs(
                    current.output
                    - current.consumption
                    - current.investment
                    - budget.purchases
                    - current.exports
                    + current.imports
                ),
                abs(
                    current.debt
                    - previous.debt
                    - current.interest
                    - budget.purchases
                    + current.taxes
                ),
            )
        path.append(point)
        lag = point
    if error >= 1e-9:
        raise ValueError("National accounts failed to clear")
    return UnionProjection(tuple(path), radius, error)
