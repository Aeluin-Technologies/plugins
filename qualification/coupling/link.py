"""Private, annual GOL co-simulation with an independent nominal ledger."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, localcontext
from hashlib import sha256
from math import isfinite
from typing import Literal

from galadril_plugins.economics.networks.demography import (
    PopulationPath,
    france_pensions,
)
from galadril_plugins.economics.networks.fiscal import DebtDrivers, project_debt
from generate import BASE, digest, recipe
from pydantic import BaseModel, ConfigDict, JsonValue

_RECIPE = "3a1b1decb7c59e404ce00a59657971cf42f9f531982fd610828b31aab682e311"
_PLAN = "b1428442fbc96fe19d66717eb6af1efd2204f8fdb82d636667e48026265b0d38"


class _Document(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class _Certificate(_Document):
    format: Literal["gol.science.v1"]
    sha256: str
    order: tuple[Literal["pensions.fund"], Literal["economics.rollover"]]
    dependents: dict[str, tuple[str, ...]]
    predecessors: dict[str, tuple[str, ...]]
    obligations: dict[str, tuple[str, ...]]


class _Program(_Document):
    certificate: _Certificate
    actions: tuple[dict[str, JsonValue], ...]


def verify_plan(raw: bytes) -> None:
    """Specialize only the reviewed two-step program, never dispatch by external name."""
    rebuilt = recipe()
    if (
        sha256(rebuilt).hexdigest() != _RECIPE
        or rebuilt != (BASE / "scenario.json").read_bytes()
        or sha256(raw).hexdigest() != _PLAN
    ):
        raise ValueError("Unreviewed program, history or native source")
    cert = _Program.model_validate_json(raw).certificate
    first, second = cert.order
    if cert.predecessors != {
        first: (),
        second: (first,),
    } or cert.dependents != {
        k: (second, first) for k in ("economics", "pensions")
    }:
        raise ValueError("Invalid execution or withdrawal plan")


@dataclass(frozen=True, slots=True)
class Case:
    """The frozen sample is the Cartesian product of these three dimensions."""

    population: PopulationPath
    interest: float
    response: float

    def __post_init__(self) -> None:
        if (
            type(self.population) is not PopulationPath
            or self.interest not in (0.03, 0.04)
            or type(self.response) is not float
            or self.response not in (0.0, 0.05)
        ):
            raise ValueError("Unregistered economy")


@dataclass(frozen=True, slots=True)
class Ledger:
    """One verified year-end stock, transfer and immutable path receipt."""

    year: int
    debt: float
    transfer: float
    error: Decimal
    receipt: str

    @classmethod
    def start(cls) -> "Ledger":
        """The verified opening census has a single scenario-independent stock."""
        return cls(2024, 1.126, 0.0, Decimal(0), digest(BASE / "opening.json"))


@dataclass(frozen=True, slots=True)
class Request:
    """Only these five fields cross to the pension process."""

    year: int
    receipt: str
    required: float
    response: float
    debt: float


def reply(row: Request, line: str) -> float:
    """Check current year and binding to the precise prior ledger and request."""
    year, receipt, value = line.split()
    gap = float(value)
    if year != str(row.year) or receipt != row.receipt or not isfinite(gap):
        raise ValueError("Invalid pension frame")
    return gap


@dataclass(frozen=True, slots=True)
class _Balance:
    gdp: Decimal
    stock: Decimal

    def advance(
        self,
        case: Case,
        year: int,
        index: float,
        dependency: float,
        transfer: float,
        debt: float,
    ) -> tuple["_Balance", Decimal]:
        """Reconstruct absolute pension spending, receipts and borrowing independently."""
        gdp = (
            Decimal("1.025")
            * Decimal(str(index))
            * Decimal("1.02") ** (year - 2025)
        )
        wages = Decimal("0.55") * gdp
        rate = Decimal("0.27") + Decimal(str(case.response)) * (
            self.stock / self.gdp - Decimal("1.126")
        )
        if not 0 <= rate < 1:
            raise ValueError("Infeasible payroll levy")
        spending = (
            Decimal(str(dependency)) * Decimal("0.5") * wages / Decimal("0.75")
        )
        borrowing = spending - wages * rate - Decimal("0.005") * gdp
        stock = (
            self.stock + self.stock * Decimal(str(case.interest)) + borrowing
        )
        error = max(
            abs(Decimal(transfer) - (spending - wages * rate) / gdp),
            abs(Decimal(debt) - stock / gdp),
        )
        if error >= Decimal("1e-11"):
            raise ValueError("Nominal budget does not reconcile")
        return _Balance(gdp, stock), error


def run(
    case: Case, fund: Callable[[Request], float], initial: Ledger | None = None
) -> tuple[Ledger, ...]:
    """Lockstep specialization of the two instructions in the checked schedule."""
    verify_plan((BASE / "plan.json").read_bytes())
    prior = Ledger.start()
    if initial is not None and initial != prior:
        raise ValueError(
            "Only a complete replay from the pinned stock is admissible"
        )
    population = france_pensions(case.population, 0.75, 0.5, 0.01)
    ledger: list[Ledger] = []
    balance = _Balance(Decimal(100), Decimal("112.6"))
    previous_index = 0.0
    with localcontext() as ctx:
        ctx.prec = 40
        for period in population:
            if period.year != prior.year + 1:
                raise ValueError("Noncontiguous pension projection")
            growth = (
                0.025
                if not ledger
                else 1.02 * period.output_index / previous_index - 1
            )
            header = f"{_PLAN} {case.population.value} {case.interest} {case.response} {prior.receipt} {period.year} {growth} {period.payroll_tax}"
            identity = sha256(header.encode("ascii")).hexdigest()
            request = Request(
                period.year,
                identity,
                period.payroll_tax,
                case.response,
                prior.debt,
            )
            gap = fund(request)
            if not isfinite(gap):
                raise ValueError("Nonfinite transfer")
            drivers = DebtDrivers(case.interest, growth, 0.005 - gap)
            (year,) = project_debt(prior.debt, (drivers,))
            balance, error = balance.advance(
                case,
                period.year,
                period.output_index,
                period.dependency,
                gap,
                year.ratio,
            )
            evidence = sha256(
                f"{identity} {gap} {year.ratio}".encode("ascii")
            ).hexdigest()
            prior = Ledger(period.year, year.ratio, gap, error, evidence)
            ledger.append(prior)
            previous_index = period.output_index
    if len(ledger) != 31:
        raise ValueError("Short co-simulation")
    return tuple(ledger)
