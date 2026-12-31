"""Two-period Diamond economy with PAYG and labour-augmenting progress."""

from dataclasses import dataclass
from math import isfinite, pow


@dataclass(frozen=True, slots=True)
class Cohorts:
    """Workers, retirees, efficiency per worker and the payroll tax in a period.

    Population counts are in a common unit. Survivors pool the capital
    of their entire cohort through actuarially fair annuities.
    """

    workers: float
    retirees: float
    productivity: float
    payroll_tax: float

    def __post_init__(self) -> None:
        if not (
            0 < self.workers <= 1e12
            and 0 < self.retirees <= 1e12
            and 0 < self.productivity <= 1e12
            and 0 <= self.payroll_tax < 1
        ):
            raise ValueError("Invalid population, efficiency or payroll tax")


@dataclass(frozen=True, slots=True)
class Generation:
    """Per-person consumption, wage and pension with aggregate capital and output."""

    capital: float
    output: float
    wage: float
    pension: float
    young_consumption: float
    old_consumption: float
    next_capital: float
    euler_residual: float


def _prices(k: float, c: Cohorts, alpha: float) -> tuple[float, float, float]:
    y = pow(k, alpha) * pow(c.productivity * c.workers, 1 - alpha)
    wage = (1 - alpha) * y / c.workers
    pension = c.payroll_tax * wage * c.workers / c.retirees
    if not all(isfinite(x) and x > 0 for x in (y, wage)) or not isfinite(
        pension
    ):
        raise ValueError("Nonfinite or zero production")
    return y, wage, pension


def project_generations(
    initial_capital: float,
    cohorts: tuple[Cohorts, ...],
    capital_share: float,
    discount: float,
) -> tuple[Generation, ...]:
    """Solve log-utility perfect foresight transitions with full depreciation.

    Each step spans one generation. The final cohort schedule supplies the
    retirement environment for the last saving decision.
    """
    if not (
        0 < initial_capital <= 1e15
        and 2 <= len(cohorts) <= 201
        and 0 < capital_share < 1
        and 0 < discount <= 1
    ):
        raise ValueError("Invalid generation path")
    path: list[Generation] = []
    k = initial_capital
    for c, future in zip(cohorts[:-1], cohorts[1:], strict=True):
        survival = future.retirees / c.workers
        if not 0 < survival <= 1:
            raise ValueError("Retirees must survive from preceding workers")
        y, w, pension = _prices(k, c, capital_share)
        disposable = w * (1 - c.payroll_tax)
        effective_discount = discount * survival
        # The next pension divided by annuity income is independent of K'.
        pension_ratio = future.payroll_tax * (1 - capital_share) / capital_share
        saving = (
            disposable
            * effective_discount
            / (1 + effective_discount + pension_ratio)
        )
        next_k = c.workers * saving
        if not isfinite(next_k) or next_k <= 0 or saving >= disposable:
            raise ValueError("Invalid capital transition")
        young = disposable - saving
        old = capital_share * y / c.retirees + pension
        next_y, _, next_pension = _prices(next_k, future, capital_share)
        annuity = capital_share * next_y / future.retirees
        euler = abs(
            (annuity + next_pension) * saving
            - effective_discount * annuity * young
        )
        scale = annuity * young
        if (
            not isfinite(scale)
            or scale <= 0
            or not euler < 1e-10 * scale
            or not abs(c.workers * young + c.retirees * old + next_k - y)
            < 1e-10 * y
        ):
            raise ValueError("Euler or resource residual exceeds tolerance")
        path.append(
            Generation(k, y, w, pension, young, old, next_k, euler / scale)
        )
        k = next_k
    return tuple(path)
