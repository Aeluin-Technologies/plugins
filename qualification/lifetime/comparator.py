"""Scoped adapters for two externally pinned scientific reference calculations."""

from dataclasses import dataclass
from functools import cache
from hashlib import sha256
from importlib import import_module
from importlib.metadata import distribution, version
from importlib.util import module_from_spec, spec_from_file_location
from math import isfinite, pow
from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np
from galadril_plugins.economics.networks import Cohorts
from numpy.typing import NDArray

type Vector = NDArray[np.float64]
type Components = tuple[float, float, float, float, float, float]
type Accounts = tuple[
    Vector, Vector, Vector, Vector, Vector, Vector, Vector, Vector
]
_FISCAL_SHA256 = (
    "933305f1a297500c09190f7a954c0895a1e140a763dbbf4f8c1ed80d69e7c794"
)


@dataclass(frozen=True)
class _Steady:
    debt_ratio_ss: float
    g_n_ss: float
    g_y: float
    zeta_D: tuple[float, ...]
    budget_balance: bool


@dataclass(frozen=True)
class _Transition:
    T: int
    g_n: Vector
    alpha_G: Vector
    zeta_D: Vector
    r_gov_scale: Vector
    r_gov_shift: Vector
    tG1: int
    tG2: int
    baseline: bool = True
    baseline_spending: bool = False
    budget_balance: bool = False
    g_n_preTP: float = 0.0
    g_y: float = 0.0
    initial_debt_ratio: float = 0.9
    debt_ratio_ss: float = 0.85
    initial_foreign_debt_ratio: float = 0.4
    r_gov_floor: float = 0.0
    r_gov_DY: float = 0.0
    r_gov_DY2: float = 0.0


@runtime_checkable
class _Fiscal(Protocol):
    def get_D_ss(
        self, rate: float, output: float, params: _Steady
    ) -> Components: ...
    def D_G_path(
        self,
        rates: Vector,
        flows: tuple[Vector | float, ...],
        params: _Transition,
    ) -> Accounts: ...


@cache
def _fiscal() -> _Fiscal:
    package = distribution("ogcore")
    path = Path(str(package.locate_file("ogcore/fiscal.py")))
    if (
        package.version != "0.25.4"
        or sha256(path.read_bytes()).hexdigest() != _FISCAL_SHA256
    ):
        raise ValueError("unapproved OG-Core source")
    spec = spec_from_file_location("ogcore_fiscal_reference", path)
    if spec is None or spec.loader is None:
        raise ImportError("missing fiscal module")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    if not isinstance(module, _Fiscal):
        raise TypeError("incompatible OG-Core interface")
    return module


def debt_levels(
    output: float,
    ratio: float,
    interest: float,
    population: float,
    productivity: float,
    foreign: float,
    balanced: bool,
) -> Components:
    """Evaluate OG-Core's steady fiscal closure at explicit parameter values."""
    params = _Steady(ratio, population, productivity, (foreign,), balanced)
    return _fiscal().get_D_ss(interest, output, params)


def debt_transition(
    rates: tuple[float, ...], growth: float
) -> tuple[Vector, Vector, Vector, Vector]:
    """Run the fiscal transition with endogenous final spending."""
    n = len(rates)
    if (
        not 3 <= n <= 40
        or not -0.02 <= growth <= 0.1
        or not all(0.0 < r < 0.2 for r in rates)
    ):
        raise ValueError("unsupported transition")
    ones = np.ones(n, dtype=np.float64)
    zeros = np.zeros(n, dtype=np.float64)
    params = _Transition(
        n, ones * growth, 0.2 * ones, 0.4 * ones, ones, zeros, n, n
    )
    inputs = (ones, 0.21 * ones, zeros, zeros, zeros, zeros, zeros, zeros, 0.9)
    debt, purchases, domestic, foreign, *_ = _fiscal().D_G_path(
        np.asarray(rates), inputs, params
    )
    return debt, purchases, domestic, foreign


class _Expr(Protocol):
    def __mul__(self, other: "_Expr") -> "_Expr": ...
    def __add__(self, other: "_Expr") -> "_Expr": ...
    def __sub__(self, other: "_Expr") -> "_Expr": ...


class _Symbols(Protocol):
    def sym(self, name: str) -> _Expr: ...


class _Value(Protocol):
    def __float__(self) -> float: ...


class _Derivatives(Protocol):
    def __call__(
        self,
        saving: float,
        net: float,
        annuity: float,
        pension: float,
        weight: float,
    ) -> tuple[_Value, _Value]: ...


@runtime_checkable
class _Casadi(Protocol):
    SX: _Symbols

    def log(self, x: _Expr) -> _Expr: ...
    def gradient(self, x: _Expr, y: _Expr) -> _Expr: ...
    def Function(
        self, name: str, inputs: list[_Expr], outputs: list[_Expr]
    ) -> _Derivatives: ...


@cache
def _marginals() -> _Derivatives:
    if version("casadi") != "3.8.2":
        raise ValueError("unapproved CasADi version")
    ca = import_module("casadi")
    if not isinstance(ca, _Casadi):
        raise TypeError("incompatible CasADi interface")
    symbols = [
        ca.SX.sym(name)
        for name in ("saving", "net", "annuity", "pension", "weight")
    ]
    saving, net, annuity, pension, weight = symbols
    utility = ca.log(net - saving) + weight * ca.log(annuity * saving + pension)
    first = ca.gradient(utility, saving)
    return ca.Function(
        "marginals", symbols, [first, ca.gradient(first, saving)]
    )


def _optimal_capital(
    net: float, workers: float, future: Cohorts, alpha: float, discount: float
) -> tuple[float, float]:
    survival = future.retirees / workers
    if not 0 < survival <= 1:
        raise ValueError("invalid cohort transition")
    lower, upper = 0.0, net
    for _ in range(64):
        saving = (lower + upper) / 2
        k = saving * workers
        product = pow(k, alpha) * pow(
            future.workers * future.productivity, 1 - alpha
        )
        annuity = alpha * product / k / survival
        pension = future.payroll_tax * (1 - alpha) * product / future.retirees
        first, second = _marginals()(
            saving, net, annuity, pension, discount * survival
        )
        slope = float(first)
        if (
            not isfinite(slope)
            or not isfinite(float(second))
            or not float(second) < 0
        ):
            raise ArithmeticError("invalid utility curvature")
        if abs(slope) < 1e-12:
            return k, abs(slope)
        if slope > 0:
            lower = saving
        else:
            upper = saving
    raise ArithmeticError("saving root did not converge")


def savings_path(
    initial: float, schedule: tuple[Cohorts, ...], alpha: float, discount: float
) -> tuple[tuple[float, ...], float]:
    """Solve price-taking Euler conditions and report the maximum gradient."""
    if not (
        0 < initial <= 100
        and 2 <= len(schedule) <= 40
        and 0 < alpha < 1
        and 0 < discount <= 1
    ):
        raise ValueError("outside comparison domain")
    path: list[float] = []
    residual = 0.0
    k = initial
    for current, future in zip(schedule[:-1], schedule[1:], strict=True):
        product = pow(k, alpha) * pow(
            current.workers * current.productivity, 1 - alpha
        )
        net = (
            (1 - current.payroll_tax) * (1 - alpha) * product / current.workers
        )
        k, error = _optimal_capital(
            net, current.workers, future, alpha, discount
        )
        residual = max(error, residual)
        path.append(k)
    return tuple(path), residual
