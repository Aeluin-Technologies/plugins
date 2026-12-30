"""Fiscal accounting in ratios to current GDP and steady-state levels."""

from dataclasses import dataclass
from math import exp, isfinite


@dataclass(frozen=True, slots=True)
class DebtDrivers:
    """Annual nominal rates and flows divided by current nominal GDP.

    A surplus retires debt. A positive stock-flow adjustment adds debt.
    """

    interest: float
    growth: float
    primary_surplus: float
    adjustment: float = 0.0

    def __post_init__(self) -> None:
        if not (
            -1 < self.interest <= 10
            and -1 < self.growth <= 10
            and abs(self.primary_surplus) <= 10
            and abs(self.adjustment) <= 10
        ):
            raise ValueError("Invalid annual debt drivers")


@dataclass(frozen=True, slots=True)
class DebtYear:
    """End-year gross debt and surplus holding last year's ratio constant."""

    ratio: float
    stabilizing_surplus: float
    drivers: DebtDrivers


def project_debt(
    opening: float, drivers: tuple[DebtDrivers, ...]
) -> tuple[DebtYear, ...]:
    """Project gross debt ratios. Reject paths requiring a net asset regime."""
    if not 0 <= opening <= 100 or not 1 <= len(drivers) <= 200:
        raise ValueError("Invalid opening ratio or horizon")
    path: list[DebtYear] = []
    debt = opening
    for d in drivers:
        stabilizer = (d.interest - d.growth) / (
            1 + d.growth
        ) * debt + d.adjustment
        debt = (
            debt * (1 + d.interest) / (1 + d.growth)
            - d.primary_surplus
            + d.adjustment
        )
        if not isfinite(debt) or debt < 0:
            raise ValueError("Outside gross debt regime")
        path.append(DebtYear(debt, stabilizer, d))
    return tuple(path)


@dataclass(frozen=True, slots=True)
class SteadyDebt:
    """Debt stocks and annual issuance and interest in common output units."""

    total: float
    domestic: float
    foreign: float
    borrowing: float
    service: float
    foreign_borrowing: float


def steady_debt(
    output: float,
    ratio: float,
    interest: float,
    population_growth: float,
    log_productivity_growth: float,
    foreign_share: float,
) -> SteadyDebt:
    """Apply OG-Core get_D_ss accounting with explicit continuous TFP growth.

    Use a zero target for the no-debt closure. All rates share a period.
    """
    if not (
        0 < output <= 1e15
        and 0 <= ratio <= 100
        and -1 < interest <= 10
        and -1 < population_growth <= 10
        and abs(log_productivity_growth) <= 10
        and 0 <= foreign_share <= 1
    ):
        raise ValueError("Outside steady debt domain")
    total = ratio * output
    foreign = foreign_share * total
    growth = (1 + population_growth) * exp(log_productivity_growth) - 1
    return SteadyDebt(
        total,
        total - foreign,
        foreign,
        total * growth,
        total * interest,
        foreign * growth,
    )
