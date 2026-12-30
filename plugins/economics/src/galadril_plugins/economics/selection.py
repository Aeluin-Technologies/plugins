"""Horizon-specific point combinations and separate predictive distributions."""

from dataclasses import dataclass
from math import fsum, isfinite
from statistics import fmean, quantiles

from .forecasts import bvar

type Pair = tuple[float, float, float]


def estimate_weight(pairs: tuple[Pair, ...]) -> float | None:
    """Fit the second model's share from matched (first, second, truth) rows."""
    if len(pairs) < 16:
        return None
    if not all(isfinite(x) for pair in pairs for x in pair):
        raise ValueError("Nonfinite forecast panel")
    distance = fsum((b - a) ** 2 for a, b, _ in pairs)
    if distance <= 1e-12:
        return None
    return max(
        0.0, min(1.0, fsum((b - a) * (y - a) for a, b, y in pairs) / distance)
    )


@dataclass(frozen=True, slots=True)
class Outlook:
    """Growth in percent. Only the single-model distribution has intervals."""

    ahead: int
    persistence: float
    bayesian_mean: float
    bayesian_p05: float
    bayesian_p95: float
    bayesian_weight: float | None
    combined: float | None


def _sample(
    history: tuple[float, ...], steps: int
) -> tuple[tuple[float, ...], ...]:
    paths = bvar(tuple((v,) for v in history), steps, draws=500, seed=0).paths
    if any(v[0] <= -100 or not isfinite(v[0]) for path in paths for v in path):
        raise ValueError("Predictive draws outside positive GDP support")
    return tuple(tuple(s[i][0] for s in paths) for i in range(steps))


def outlook(growth: tuple[float, ...], steps: int) -> tuple[Outlook, ...]:
    """Estimate only with observed targets, using the same final 16 at every horizon."""
    if (
        type(steps) is not int
        or not 1 <= steps <= 8
        or not 48 <= len(growth) <= 255
        or any(v <= -100 or not isfinite(v) for v in growth)
    ):
        raise ValueError("Unsupported forecast window")
    start = len(growth) - 16
    rolling = {
        end: _sample(growth[:end], steps)
        for end in range(start - steps + 1, len(growth))
    }
    result: list[Outlook] = []
    for h, draws in enumerate(_sample(growth, steps), 1):
        training = tuple(
            (growth[t - h], fmean(rolling[t - h + 1][h - 1]), growth[t])
            for t in range(start, len(growth))
        )
        weight = estimate_weight(training)
        point = fmean(draws)
        base = growth[-1]
        bounds = quantiles(draws, n=20, method="inclusive")
        result.append(
            Outlook(
                h,
                base,
                point,
                bounds[0],
                bounds[-1],
                weight,
                None if weight is None else base + weight * (point - base),
            )
        )
    return tuple(result)
