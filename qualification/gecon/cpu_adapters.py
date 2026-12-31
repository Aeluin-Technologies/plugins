"""Independent symbolic sufficient statistics and nopython observation loops."""

from collections.abc import Callable
from importlib import import_module
from importlib.metadata import version
from math import exp, fsum, log, pi
from typing import Protocol, SupportsFloat, runtime_checkable

from arx import Series
from differential import Kernel, Point, Regression


class _Expr(Protocol):
    def __add__(self, value: "_Expr|float") -> "_Expr": ...
    def __mul__(self, value: "_Expr|float") -> "_Expr": ...
    def diff(self, variable: "_Expr") -> "_Expr": ...
    def subs(self, values: dict["_Expr", float]) -> SupportsFloat: ...


@runtime_checkable
class _Sympy(Protocol):
    def Symbol(self, name: str) -> _Expr: ...
    def exp(self, value: _Expr) -> _Expr: ...


def symbolic(regression: Regression) -> Kernel:
    """Differentiate the Gaussian sum of squares in sufficient-statistic form."""
    sympy = import_module("sympy")
    if version("sympy") != "1.14.0" or not isinstance(sympy, _Sympy):
        raise RuntimeError("Unexpected symbolic profile")
    data = regression.data
    coefficients = tuple(sympy.Symbol(name) for name in ("a", "b", "c"))
    s = sympy.Symbol("s")
    variables = (*coefficients, s)
    columns = ((1.0,) * len(data.y), data.lag, data.price)

    def dot(u: Series, v: Series) -> float:
        return fsum(x * y for x, y in zip(u, v, strict=True))

    rss = coefficients[0] * 0.0 + dot(data.y, data.y)
    for variable, x in zip(coefficients, columns, strict=True):
        rss = rss + variable * (-2 * dot(data.y, x))
        for other, z in zip(coefficients, columns, strict=True):
            rss = rss + variable * other * dot(x, z)
    value = (s + 0.5 * log(2 * pi)) * (-len(data.y)) + sympy.exp(
        s * (-2.0)
    ) * rss * (-0.5)
    gradient = tuple(value.diff(v) for v in variables)
    equations = (
        value,
        *gradient,
        *(g.diff(v) for g in gradient for v in variables),
    )

    def kernel(point: Point) -> Series:
        subs = dict(zip(variables, point, strict=True))
        return tuple(float(eq.subs(subs)) for eq in equations)

    return kernel


type _Loop = Callable[[Point, Series, Series, Series], list[float]]


class _Dispatcher(Protocol):
    nopython_signatures: list[object]

    def __call__(
        self, point: Point, y: Series, x: Series, z: Series
    ) -> list[float]: ...


@runtime_checkable
class _Numba(Protocol):
    def njit(self, kernel: _Loop) -> _Dispatcher: ...


def _loop(point: Point, y: Series, x: Series, z: Series) -> list[float]:
    a, b, c, s = point
    precision = exp(-2 * s)
    values = [0.0] * 21
    for i in range(len(y)):
        r = y[i] - a - b * x[i] - c * z[i]
        terms = (1.0, x[i], z[i])
        rss = precision * r * r
        values[0] -= s + 0.5 * (log(2 * pi) + rss)
        for j in range(3):
            score = precision * r * terms[j]
            values[j + 1] += score
            for k in range(3):
                values[5 + 4 * j + k] -= precision * terms[j] * terms[k]
            values[8 + 4 * j] -= 2 * score
            values[17 + j] -= 2 * score
        values[4] += rss - 1.0
        values[20] -= 2 * rss
    return values


def compiled(regression: Regression) -> Kernel:
    """Use Numba without object-mode fallback or fast-math reassociation."""
    numba = import_module("numba")
    if version("numba") != "0.68.1" or not isinstance(numba, _Numba):
        raise RuntimeError("Unexpected Numba profile")
    compute = numba.njit(_loop)
    data = regression.data

    def kernel(point: Point) -> Series:
        values = compute(point, data.y, data.lag, data.price)
        if not compute.nopython_signatures:
            raise RuntimeError("Missing compiled signature")
        return tuple(values)

    return kernel
