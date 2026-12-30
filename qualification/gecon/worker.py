"""Evaluate gEconpy's generated equations in an isolated offline test process."""

import os
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import version
from math import isfinite, log
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol, SupportsFloat, runtime_checkable

from galadril_plugins.economics.energy import Model, gcn


class _Symbol(Protocol):
    name: str


class _Equation(Protocol):
    free_symbols: set[_Symbol]

    def subs(self, values: dict[_Symbol, float]) -> SupportsFloat: ...


class _SteadyState(Protocol):
    success: bool

    def __getitem__(self, key: str) -> SupportsFloat: ...


class _System(Protocol):
    equations: list[_Equation]
    variables: list[_Symbol]

    def steady_state(
        self, *, verbose: bool, progressbar: bool
    ) -> _SteadyState: ...


@runtime_checkable
class _Engine(Protocol):
    def model_from_gcn(
        self, path: Path, *, simplify_constants: bool, verbose: bool, mode: str
    ) -> _System: ...


@dataclass(frozen=True, slots=True)
class Evidence:
    """Summary at the authored allocation and the negative control."""

    equations: int
    max_residual: float
    steady_error: float
    fuel_conditions: int
    duplicate_error: float


def _allocation(model: Model, price: float) -> dict[str, float]:
    x = model.steady() if price == 1 else model.step(0.45, 1.08, price)
    return {
        "A": 1.0 if price == 1 else 1.08,
        "Y": x.output,
        "C": x.consumption,
        "K": x.capital,
        "L": x.labor,
        "mc": 1.0,
        "R": x.rent,
        "W": x.wage,
        "lambda": 1 / x.consumption,
        "TC": -x.output,
        "U": (log(x.consumption) + model.chi * log(1 - x.labor))
        / (1 - model.beta),
        "P": price,
        "Fuel": x.energy,
        "epsA": 0.0,
        "epsP": 0.0,
        "alpha": model.alpha,
        "eta": model.eta,
        "chi": model.chi,
        "beta": model.beta,
        "rho": 0.8,
    }


def _error(eq: _Equation, values: dict[str, float]) -> float:
    mapping = {
        sym: values[sym.name.partition("_t")[0]] for sym in eq.free_symbols
    }
    result = abs(float(eq.subs(mapping)))
    if not isfinite(result):
        raise ValueError("nonfinite symbolic residual")
    return result


def _fuel(system: _System) -> list[_Equation]:
    matches: list[_Equation] = []
    for eq in system.equations:
        symbols = {sym.name for sym in eq.free_symbols}
        if {"Fuel_t", "P_t"} <= symbols and "TC_t" not in symbols:
            matches.append(eq)
    return matches


def _compile(engine: _Engine, folder: Path, name: str, program: str) -> _System:
    path = folder / (name + ".gcn")
    path.write_text(program, encoding="utf-8")
    system = engine.model_from_gcn(
        path, simplify_constants=False, verbose=False, mode="FAST_COMPILE"
    )
    if len(system.variables) != len(system.equations) or not system.variables:
        raise ValueError("expected a nonempty square derived system")
    return system


def _evaluate(engine: _Engine, folder: Path, model: Model) -> Evidence:
    source = gcn(model)
    system = _compile(engine, folder, "model", source)
    normalized = _allocation(model, 1.0)
    errors = [_error(eq, normalized) for eq in system.equations]
    fuel = _fuel(system)
    errors.extend(_error(eq, _allocation(model, 1.5)) for eq in fuel)
    steady = system.steady_state(verbose=False, progressbar=False)
    if not steady.success:
        raise ValueError("engine steady state failed")
    names = [v.name.removesuffix("_t") for v in system.variables]
    levels = [abs(float(steady[n + "_ss"]) - normalized[n]) for n in names]
    if not all(map(isfinite, levels)):
        raise ValueError("nonfinite engine steady state")
    duplicate = 0.0
    if model.eta:
        changed = source.replace("P[] * Fuel[]", "2 * P[] * Fuel[]")
        revised = _compile(engine, folder, "duplicate", changed)
        (condition,) = _fuel(revised)
        duplicate = _error(condition, normalized)
    return Evidence(
        len(system.equations), max(errors), max(levels), len(fuel), duplicate
    )


def derive(model: Model) -> Evidence:
    """Compile only our generated GCN inside a Bazel test run directory."""
    root = Path(os.environ["TEST_TMPDIR"])
    for key in (
        "HOME",
        "XDG_CACHE_HOME",
        "MPLCONFIGDIR",
        "NUMBA_CACHE_DIR",
        "IPYTHONDIR",
    ):
        os.environ[key] = str(root)
    if version("geconpy") != "2.5.1":
        raise RuntimeError("unapproved engine version")
    # ArviZ Stats suppresses a missing optional xarray dependency on import.
    for module in (
        "arviz_base",
        "xarray_einstats",
        "arviz_stats.visualization",
    ):
        _ = import_module(module)
    engine = import_module("gEconpy")
    if not isinstance(engine, _Engine):
        raise RuntimeError("gEconpy model_from_gcn is unavailable")
    with TemporaryDirectory(dir=root) as folder:
        return _evaluate(engine, Path(folder), model)
