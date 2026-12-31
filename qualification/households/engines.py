"""Narrow interfaces to the pinned reference wheels, unavailable to the plugin."""

from __future__ import annotations

from importlib import import_module
from typing import Protocol, runtime_checkable

import numpy as np
from galadril_plugins.economics.heterogeneity import Family, Parameters
from galadril_plugins.economics.heterogeneity.households import stationary
from numpy.typing import NDArray

type Matrix = NDArray[np.float64]


class _Dated(Protocol):
    def __call__(self, shift: int) -> _Dated: ...
    def __mul__(self, other: float | _Dated) -> _Dated: ...
    def __add__(self, other: _Dated) -> _Dated: ...
    def __sub__(self, other: _Dated) -> _Dated: ...
    def __rsub__(self, other: float) -> _Dated: ...


class _Jacobian(Protocol):
    def __getitem__(self, pair: tuple[str, str]) -> Matrix: ...


class _Model(Protocol):
    def solve_jacobian(
        self,
        ss: object,
        unknowns: list[str],
        targets: list[str],
        inputs: list[str],
        outputs: list[str],
        T: int,
    ) -> _Jacobian: ...


@runtime_checkable
class _SSJ(Protocol):
    def simple(self, function: object) -> object: ...
    def create_model(self, blocks: list[object], name: str) -> _Model: ...
    def JacobianDict(
        self, values: dict[str, dict[str, Matrix]], name: str, T: int
    ) -> object: ...
    def SteadyStateDict(self, values: dict[str, float]) -> object: ...


def _pricing(
    output: _Dated, inflation: _Dated, markup: _Dated, policy: _Dated
) -> tuple[_Dated, _Dated]:
    phillips = inflation - inflation(1) * 0.96 - output * 0.08 - markup
    real = inflation * 1.5 + output * 0.25 - inflation(1) + policy
    return phillips, real


def _euler(
    savers: _Dated, real: _Dated, tax: _Dated, share: _Dated
) -> tuple[_Dated, _Dated]:
    euler = savers - savers(1) + real
    consumption = savers * (1.0 - share) - tax * share
    return euler, consumption


def _clearing(output: _Dated, consumption: _Dated, tax: _Dated) -> _Dated:
    goods = output - consumption - tax
    return goods


def _partials(two: bool, periods: int) -> dict[str, Matrix]:
    steady = stationary(two, 9, 0.96, 0.045)
    partials: dict[str, Matrix] = {}
    basis = np.eye(periods, dtype=np.float64) * 1e-5
    for channel, name in enumerate(("output", "tax", "real")):
        inputs = [np.zeros(periods, dtype=np.float64) for _ in range(3)]
        matrix = np.empty_like(basis)
        for t in range(periods):
            inputs[channel] = basis[t, :]
            plus = steady.demand(*inputs).consumption
            inputs[channel] = -basis[t, :]
            minus = steady.demand(*inputs).consumption
            matrix[:, t] = (plus - minus) / 2e-5
        partials[name] = matrix
    return partials


def ssj_jacobian(family: Family, periods: int) -> Matrix:
    """Compose the pricing, consumption and market blocks in SSJ."""
    sj = import_module("sequence_jacobian")
    if not isinstance(sj, _SSJ):
        raise TypeError("incompatible SSJ module")
    unknowns = ["output", "inflation"]
    targets = ["goods", "phillips"]
    if family in (Family.HANK_ONE, Family.HANK_TWO):
        household = sj.JacobianDict(
            {"consumption": _partials(family == Family.HANK_TWO, periods)},
            name="household",
            T=periods,
        )
    else:
        household = sj.simple(_euler)
        unknowns.append("savers")
        targets.append("euler")
    model = sj.create_model(
        [sj.simple(_pricing), household, sj.simple(_clearing)],
        name=family.value,
    )
    values = dict.fromkeys(
        [*unknowns, *targets, "tax", "markup", "policy", "real", "consumption"],
        0.0,
    )
    values["share"] = 0.35 if family == Family.TANK else 0.0
    solved = model.solve_jacobian(
        sj.SteadyStateDict(values),
        unknowns,
        targets,
        ["tax", "markup", "policy"],
        ["output"],
        T=periods,
    )
    return solved["output", "tax"]


class _PizzaModel(Protocol):
    def solve_stst(
        self, *, verbose: bool, tol: float, check_rank: bool
    ) -> object: ...
    def find_path(
        self,
        *,
        shock: tuple[str, float],
        horizon: int,
        tol: float,
        verbose: bool,
    ) -> tuple[Matrix, tuple[bool, object]]: ...


@runtime_checkable
class _Pizza(Protocol):
    def load(
        self, spec: dict[str, object], *, verbose: bool
    ) -> _PizzaModel: ...


def econpizza_path(
    family: Family, impulse: float, periods: int, params: Parameters
) -> Matrix:
    """Run only the reviewed aggregate equations, with a binding-capable floor."""
    if family not in (Family.RANK, Family.TANK):
        raise ValueError("unsupported Econpizza comparison")
    pizza = import_module("econpizza")
    if not isinstance(pizza, _Pizza):
        raise TypeError("incompatible Econpizza module")
    variables = ["consumption", "inflation", "output", "rate", "savers"]
    model = pizza.load(
        {
            "name": "fiscal",
            "variables": variables,
            "parameters": ["share", "lower"],
            "shocks": ["levy"],
            "equations": [
                "consumption = (1-share)*savers - share*levy",
                "inflation = 0.96*inflationPrime + 0.08*output",
                "output = consumption + levy",
                "rate = max(lower, 1.5*inflation + 0.25*output)",
                "savers = saversPrime - rate + inflationPrime",
            ],
            "steady_state": {
                "fixed_values": {
                    "share": params.hand_to_mouth
                    if family == Family.TANK
                    else 0.0,
                    "lower": params.rate_floor,
                },
                "init_guesses": dict.fromkeys(variables, 0.0001),
            },
        },
        verbose=False,
    )
    model.solve_stst(verbose=False, tol=1e-12, check_rank=True)
    path, (failed, _) = model.find_path(
        shock=("levy", impulse), horizon=periods + 1, tol=1e-12, verbose=False
    )
    result = np.asarray(path)
    if failed or result.shape != (periods + 2, 5) or result.dtype != np.float64:
        raise ArithmeticError("invalid Econpizza trajectory")
    return result[1:-1, :4]
