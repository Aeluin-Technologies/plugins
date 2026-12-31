"""JAX CPU binary64 differentiation of NumPyro observation log probabilities."""

from collections.abc import Callable
from importlib import import_module
from importlib.metadata import version
from typing import Protocol, runtime_checkable

from arx import Series
from differential import Kernel, Point, Regression


class _Array(Protocol):
    shape: tuple[int, ...]

    def __getitem__(self, index: int) -> "_Array": ...
    def __add__(self, x: "_Array") -> "_Array": ...
    def __mul__(self, x: "_Array") -> "_Array": ...
    def sum(self) -> "_Array": ...
    def __float__(self) -> float: ...


type _Function = Callable[[_Array], _Array]


@runtime_checkable
class _Jax(Protocol):
    def default_backend(self) -> str: ...
    def value_and_grad(
        self, f: _Function
    ) -> Callable[[_Array], tuple[_Array, _Array]]: ...
    def hessian(self, f: _Function) -> _Function: ...
    def jit[T](self, f: Callable[[_Array], T]) -> Callable[[_Array], T]: ...


@runtime_checkable
class _Jnp(Protocol):
    def asarray(self, values: Series) -> _Array: ...
    def exp(self, value: _Array) -> _Array: ...


class _Normal(Protocol):
    def log_prob(self, y: _Array) -> _Array: ...


@runtime_checkable
class _Distributions(Protocol):
    def Normal(self, loc: _Array, scale: _Array) -> _Normal: ...


def compiled(regression: Regression) -> Kernel:
    """JIT the full value, gradient and observed Hessian of the conditional model."""
    if (
        version("jax") != "0.12.2"
        or version("jaxlib") != "0.12.2"
        or version("numpyro") != "0.23.0"
    ):
        raise RuntimeError("Unexpected JAX profile")
    jax = import_module("jax")
    jnp = import_module("jax.numpy")
    dist = import_module("numpyro.distributions")
    if (
        not isinstance(jax, _Jax)
        or not isinstance(jnp, _Jnp)
        or not isinstance(dist, _Distributions)
    ):
        raise RuntimeError("Missing JAX or NumPyro API")
    if (
        jax.default_backend() != "cpu"
        or float(jnp.asarray((1.0 + 2.0**-40,))[0]) == 1.0
    ):
        raise RuntimeError("CPU and binary64 required")
    x = jnp.asarray(regression.data.lag)
    z = jnp.asarray(regression.data.price)
    y = jnp.asarray(regression.data.y)

    def objective(point: _Array) -> _Array:
        mu = point[0] + point[1] * x + point[2] * z
        return dist.Normal(mu, jnp.exp(point[3])).log_prob(y).sum()

    score = jax.jit(jax.value_and_grad(objective))
    curvature = jax.jit(jax.hessian(objective))

    def kernel(point: Point) -> Series:
        theta = jnp.asarray(point)
        value, gradient = score(theta)
        matrix = curvature(theta)
        if (
            value.shape != ()
            or gradient.shape != (4,)
            or matrix.shape != (4, 4)
        ):
            raise ValueError("Invalid derivative dimensions")
        return (
            float(value),
            *(float(gradient[i]) for i in range(4)),
            *(float(matrix[i][j]) for i in range(4) for j in range(4)),
        )

    return kernel
