"""Typed adapter for the pinned PyMC conditional Gaussian log density."""

import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from typing import Protocol, SupportsFloat, runtime_checkable

from arx import Density, Sample


class _Tensor(Protocol):
    def __mul__(self, vector: list[float]) -> "_Tensor": ...
    def __add__(self, other: "_Tensor") -> "_Tensor": ...


class _Math(Protocol):
    def exp(self, value: _Tensor) -> _Tensor: ...


class _Model(Protocol):
    def compile_logp(self) -> Callable[[dict[str, float]], SupportsFloat]: ...


@runtime_checkable
class _PyMC(Protocol):
    math: _Math

    def Model(self) -> AbstractContextManager[_Model]: ...
    def Flat(self, name: str) -> _Tensor: ...
    def Normal(
        self, name: str, *, mu: _Tensor, sigma: _Tensor, observed: list[float]
    ) -> object: ...


def compile_density(sample: Sample, root: Path) -> Density:
    """Compile the 99 observed transitions in PyMC without a sign restriction."""
    for key in (
        "HOME",
        "XDG_CACHE_HOME",
        "MPLCONFIGDIR",
        "NUMBA_CACHE_DIR",
        "IPYTHONDIR",
    ):
        os.environ[key] = str(root)
    if version("pymc") != "6.5.1":
        raise RuntimeError("Unapproved PyMC version")
    pm = import_module("pymc")
    if not isinstance(pm, _PyMC):
        raise RuntimeError("Missing conditional density API")
    with pm.Model() as model:
        intercept = pm.Flat("a")
        persistence = pm.Flat("g")
        price = pm.Flat("d")
        log_sd = pm.Flat("s")
        mean = (
            intercept
            + persistence * list(sample.lag)
            + price * list(sample.price)
        )
        _ = pm.Normal(
            "production",
            mu=mean,
            sigma=pm.math.exp(log_sd),
            observed=list(sample.y),
        )
        evaluate = model.compile_logp()

    def logp(point: dict[str, float]) -> float:
        return float(evaluate(point))

    return logp
