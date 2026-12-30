"""Closed monetary production with households, firms and government."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class Balance:
    """End-of-period household money and corresponding SIM flows."""

    money: float
    output: float
    taxes: float
    consumption: float
    saving: float
    deficit: float


def simulate_sim(
    money: float,
    purchases: tuple[float, ...],
    tax_rate: float,
    income_propensity: float,
    wealth_propensity: float,
) -> tuple[Balance, ...]:
    """Solve the Godley–Lavoie SIM equations with zero retained firm earnings."""
    if not (
        0 <= money <= 1e15
        and 1 <= len(purchases) <= 200
        and 0 < tax_rate < 1
        and 0 < income_propensity < 1
        and 0 < wealth_propensity < 1
    ):
        raise ValueError("Invalid SIM parameter or horizon")
    path: list[Balance] = []
    multiplier = 1 - income_propensity * (1 - tax_rate)
    if multiplier <= 1e-12:
        raise ValueError("Ill-conditioned spending multiplier")
    for g in purchases:
        if not 0 <= g <= 1e15:
            raise ValueError("Invalid government purchases")
        y = (g + wealth_propensity * money) / multiplier
        taxes = tax_rate * y
        disposable = y - taxes
        consumption = income_propensity * disposable + wealth_propensity * money
        saving = disposable - consumption
        deficit = g - taxes
        money += deficit
        if (
            not isfinite(money)
            or money < 0
            or abs(saving - deficit) > 1e-10 * max(1.0, y)
        ):
            raise ValueError("Inconsistent government and private balances")
        path.append(Balance(money, y, taxes, consumption, saving, deficit))
    return tuple(path)
