"""Joint Gaussian Laplace approximation to the pinned conditional ARX."""

from contextlib import AbstractContextManager
from importlib import import_module
from importlib.metadata import version
from math import sqrt
from typing import Protocol, SupportsFloat, runtime_checkable

from differential import Regression


class _Tensor(Protocol):
    def __getitem__(self, index: int) -> "_Tensor": ...
    def __mul__(self, vector: list[float]) -> "_Tensor": ...
    def __add__(self, other: "_Tensor") -> "_Tensor": ...


class _Math(Protocol):
    def exp(self, value: _Tensor) -> _Tensor: ...


@runtime_checkable
class _PyMC(Protocol):
    math: _Math

    def Model(self) -> AbstractContextManager[object]: ...
    def Flat(self, name: str, *, shape: int) -> _Tensor: ...
    def Normal(
        self, name: str, *, mu: _Tensor, sigma: _Tensor, observed: list[float]
    ) -> object: ...


class _Array(Protocol):
    shape: tuple[int, ...]

    def item(self, *indices: int) -> SupportsFloat: ...


class _Variable(Protocol):
    values: _Array


class _Dataset(Protocol):
    def __getitem__(self, key: str) -> _Variable: ...


class _Result(Protocol):
    fit: _Dataset


@runtime_checkable
class _Extras(Protocol):
    def fit_laplace(
        self,
        *,
        draws: int,
        progressbar: bool,
        random_seed: int,
        initvals: dict[str, list[float]],
        include_transformed: bool,
    ) -> _Result: ...


def fit(regression: Regression) -> tuple[float, float]:
    """Recover the mode and curvature of the price slope in original units."""
    if version("pymc") != "6.5.1" or version("pymc-extras") != "0.20.0":
        raise RuntimeError("Unexpected Laplace profile")
    pm = import_module("pymc")
    extras = import_module("pymc_extras.inference")
    if not isinstance(pm, _PyMC) or not isinstance(extras, _Extras):
        raise RuntimeError("Laplace API missing")
    data = regression.data
    with pm.Model():
        # Graph freezing can reorder scalar variables. Give all four coefficients
        # a single event axis so the Hessian uses the same coordinate order.
        theta = pm.Flat("theta", shape=4)
        a, b, c, s = (theta[i] for i in range(4))
        mean = a + b * list(data.lag) + c * list(data.price)
        _ = pm.Normal(
            "growth", mu=mean, sigma=pm.math.exp(s), observed=list(data.y)
        )
        fit_data = extras.fit_laplace(
            draws=16,
            progressbar=False,
            random_seed=9026,
            initvals={"theta": [0.0] * 4},
            include_transformed=False,
        ).fit
    center = fit_data["mean_vector"].values
    covariance = fit_data["covariance_matrix"].values
    if center.shape != (4,) or covariance.shape != (4, 4):
        raise ValueError("Unexpected MAP dimension")
    return float(center.item(2)) * regression.conversion, sqrt(
        float(covariance.item(2, 2))
    ) * regression.conversion
