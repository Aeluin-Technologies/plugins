"""Conjugate reference and bounded integration of the compiled ARX density."""

from collections.abc import Callable
from dataclasses import dataclass
from math import erf, exp, fsum, hypot, isfinite, log, sqrt
from pathlib import Path
from statistics import covariance, fmean, variance

from qualification.energy.replay import read_rows

type Series = tuple[float, ...]
type Density = Callable[[dict[str, float]], float]


@dataclass(frozen=True, slots=True)
class Sample:
    """One conditional transition per row of the 1995–2019 training prefix."""

    y: Series
    lag: Series
    price: Series

    def __post_init__(self) -> None:
        for column in (self.y, self.lag, self.price):
            if len(column) != 99 or not all(map(isfinite, column)):
                raise ValueError("Invalid training design")


@dataclass(frozen=True, slots=True)
class Marginal:
    """Unrestricted log-price coefficient moments and negative sign probability."""

    mean: float
    sd: float
    negative: float


@dataclass(frozen=True, slots=True)
class Integral(Marginal):
    """The joint probability includes stationarity and positive capital elasticity."""

    joint: float


def design(source: Path) -> Sample:
    """Admit only the exact pinned INSEE release and discard all holdout rows."""
    with source.open("rb") as stream:
        training = read_rows(stream.read(65537))[:100]
    return Sample(
        tuple(x.output for x in training[1:]),
        tuple(x.output for x in training[:-1]),
        tuple(x.coke for x in training[1:]),
    )


def _student_cdf(x: float) -> float:
    # Transform t = sqrt(96) tan(theta) and integrate cos(theta)^95.
    s = x / hypot(x, sqrt(96.0))
    integral = s
    boundary = 1.0
    cosine2 = 1 - s * s
    power = 1.0
    for n in range(3, 96, 2):
        power *= cosine2
        integral = ((n - 1) * integral + s * power) / n
        boundary *= (n - 1) / n
    return 0.5 + 0.5 * integral / boundary


def _residual(values: Series, lag: Series) -> Series:
    slope = covariance(values, lag) / variance(lag)
    intercept = fmean(values) - slope * fmean(lag)
    return tuple(
        y - intercept - slope * x for x, y in zip(lag, values, strict=True)
    )


def reference(sample: Sample) -> Marginal:
    """Marginal Student t(96) from partial regression under flat log-scale prior."""
    if variance(sample.lag) <= 1.0e-14:
        raise ValueError("No lag variation")
    y = _residual(sample.y, sample.lag)
    p = _residual(sample.price, sample.lag)
    norm = fsum(x * x for x in p)
    if norm <= 1.0e-14:
        raise ValueError("Unidentified price slope")
    d = fsum(a * b for a, b in zip(y, p, strict=True)) / norm
    rss = fsum((a - d * b) * (a - d * b) for a, b in zip(y, p, strict=True))
    if rss <= 1.0e-14:
        raise ValueError("Degenerate innovations")
    scale = sqrt(rss / (96 * norm))
    return Marginal(d, scale * sqrt(96 / 94), _student_cdf(-d / scale))


def _weight(i: int, n: int) -> int:
    if i == 0 or i == n:
        return 1
    return 4 if i % 2 else 2


def integrate(sample: Sample, logp: Density, steps: int) -> Integral:
    """Simpson quadrature after integrating out intercept and autoregressive slope."""
    if steps not in (128, 256):
        raise ValueError("Unapproved integration resolution")
    x = sample.lag
    center = fmean(x)
    xx = fsum((v - center) * (v - center) for v in x)
    if xx <= 1.0e-14:
        raise ValueError("No lag variation")
    offset = logp({"a": 0.0, "g": 1.0, "d": 0.0, "s": log(0.0075)})
    masses: list[float] = []
    first: list[float] = []
    second: list[float] = []
    joint: list[float] = []
    signs: list[float] = []
    for i in range(steps + 1):
        d = (i - steps // 2) * (0.16 / steps)
        adjusted = tuple(
            y - d * p for y, p in zip(sample.y, sample.price, strict=True)
        )
        g = (
            fsum((u - center) * v for u, v in zip(x, adjusted, strict=True))
            / xx
        )
        a = fmean(adjusted) - g * center
        point_mass: list[float] = []
        stable_mass: list[float] = []
        for j in range(129):
            s = log(0.003) + j * (log(0.02) - log(0.003)) / 128
            height = logp({"a": a, "g": g, "d": d, "s": s})
            if not isfinite(height):
                raise ValueError("Nonfinite compiled density")
            weight = _weight(j, 128) * exp(height - offset + 2 * s)
            width = sqrt(xx / 2) / exp(s)
            stable = 0.5 * (erf((1 - g) * width) + erf(g * width))
            point_mass.append(weight)
            stable_mass.append(weight * stable)
        factor = _weight(i, steps)
        mass = fsum(point_mass) * factor
        masses.append(mass)
        first.append(mass * d)
        second.append(mass * d * d)
        if i <= steps // 2:
            share = 0.5 if i == steps // 2 else 1.0
            signs.append(mass * share)
            joint.append(fsum(stable_mass) * factor * share)
    total = fsum(masses)
    if not isfinite(total) or total <= 0:
        raise ValueError("Invalid posterior normalization")
    mean = fsum(first) / total
    return Integral(
        mean,
        sqrt(fsum(second) / total - mean * mean),
        fsum(signs) / total,
        fsum(joint) / total,
    )
