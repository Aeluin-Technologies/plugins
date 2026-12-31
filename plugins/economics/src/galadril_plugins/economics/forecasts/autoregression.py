"""One-lag vector autoregressions and joint posterior predictive simulation."""

from dataclasses import dataclass

import numpy as np

type Array = np.ndarray[tuple[int, ...], np.dtype[np.float64]]
type Vector = tuple[float, ...]
type Series = tuple[Vector, ...]


def matrix(rows: Series, minimum: int = 12) -> Array:
    """Check time-major observations before numerical operations."""
    if not minimum <= len(rows) <= 4096 or not 1 <= len(rows[0]) <= 32:
        raise ValueError("outside supported sample or variable count")
    values = np.asarray(rows, dtype=np.float64)
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError("expected finite rectangular matrix")
    return values


def freeze(values: Array) -> Series:
    """Materialize finite time-major output."""
    if not np.isfinite(values).all():
        raise ValueError("nonfinite model output")
    return tuple(
        tuple(float(values.item(i, j)) for j in range(values.shape[1]))
        for i in range(len(values))
    )


def steps(horizon: int) -> range:
    """Validate bounded forecast horizon."""
    if type(horizon) is not int or not 1 <= horizon <= 40:
        raise ValueError("expected 1 to 40 periods")
    return range(horizon)


def _design(lags: Array) -> Array:
    return np.column_stack((np.ones(len(lags)), lags))


def regression(x: Array, y: Array) -> Array:
    """Fit identified least squares only."""
    coefficients, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    if rank != x.shape[1]:
        raise ValueError("unidentified regression")
    return coefficients


@dataclass(frozen=True, slots=True)
class VarFit:
    """Estimated VAR(1) with recursive SVAR identification in input order."""

    coefficients: Series
    covariance: Series
    last: Vector

    def forecast(self, horizon: int) -> Series:
        """Return conditional means at steps one through horizon."""
        return project(
            np.asarray(self.coefficients), np.asarray(self.last), horizon
        )

    def responses(self, horizon: int) -> tuple[Series, ...]:
        """Return Cholesky impulse responses [lag, response, shock] from lag zero."""
        impact = np.linalg.cholesky(np.asarray(self.covariance))
        result = [freeze(impact)]
        for _ in steps(horizon):
            impact = np.asarray(self.coefficients[1:]).T @ impact
            result.append(freeze(impact))
        return tuple(result)


def project(beta: Array, last: Array, horizon: int) -> Series:
    """Recursively propagate fixed regression parameters."""
    result: list[Array] = []
    for _ in steps(horizon):
        last = beta[:1].ravel() + last @ beta[1:]
        result.append(last)
    return freeze(np.stack(result))


def var(history: Series) -> VarFit:
    """Estimate a VAR with intercept and degrees-of-freedom corrected covariance."""
    data = matrix(history)
    x = _design(data[:-1])
    y = data[1:]
    if len(x) <= x.shape[1]:
        raise ValueError("no residual degrees of freedom")
    beta = regression(x, y)
    residual = y - x @ beta
    return VarFit(
        freeze(beta),
        freeze(residual.T @ residual / (len(x) - x.shape[1])),
        history[-1],
    )


@dataclass(frozen=True, slots=True)
class Predictive:
    """Joint draws indexed by simulation, forecast step and variable."""

    paths: tuple[Series, ...]


@dataclass(frozen=True, slots=True)
class Posterior:
    """Matrix-normal inverse-Wishart posterior on standardized data."""

    mean: Array
    scale: Array
    beta: Array
    covariance: Array
    scatter: Array
    degrees: int
    last: Array


def posterior(panel: Array) -> Posterior:
    """Estimate common slopes with one shrinkage intercept per economy."""
    mean = panel.mean(axis=(0, 1))
    scale = panel.std(axis=(0, 1))
    if np.any(scale <= 0):
        raise ValueError("constant series")
    standardized = (panel - mean) / scale
    groups, n, k = panel.shape
    dummies = np.repeat(np.eye(groups), n - 1, axis=0)
    x = np.column_stack((dummies, standardized[:, :-1].reshape(-1, k)))
    y = standardized[:, 1:].reshape(-1, k)
    prior = np.diag(np.concatenate((np.ones(groups), np.full(k, 4.0))))
    covariance = np.linalg.inv(prior + x.T @ x)
    beta = covariance @ x.T @ y
    residual = y - x @ beta
    scatter = np.eye(k) + residual.T @ residual + beta.T @ prior @ beta
    return Posterior(
        mean,
        scale,
        beta,
        covariance,
        scatter,
        len(y) + k + 2,
        standardized[:, -1],
    )


def _simulate(
    post: Posterior, horizon: int, draws: int, seed: int
) -> tuple[Predictive, ...]:
    groups, k = post.last.shape
    periods = steps(horizon)
    if (
        type(draws) is not int
        or not 1 <= draws <= 10000
        or type(seed) is not int
        or not 0 <= seed < 2**64
        or draws * k * (groups + k) > 2000000
        or draws * groups * horizon * k > 1000000
    ):
        raise ValueError("outside simulation budget")
    rng = np.random.default_rng(seed)
    bartlett = np.tril(rng.standard_normal((draws, k, k)), -1)
    diag = np.arange(k)
    bartlett[:, diag, diag] = np.sqrt(
        rng.chisquare(post.degrees - diag, size=(draws, k))
    )
    root = np.linalg.solve(bartlett, np.linalg.cholesky(post.scatter).T)
    coefficients = (
        post.beta
        + np.linalg.cholesky(post.covariance)
        @ rng.standard_normal((draws, k + groups, k))
        @ root
    )
    last = post.last
    paths: list[Array] = []
    for _ in periods:
        last = (
            coefficients[:, :groups]
            + last @ coefficients[:, groups:]
            + rng.standard_normal((draws, groups, k)) @ root
        )
        paths.append(post.mean + last * post.scale)
    cube = np.stack(paths, axis=1)
    return tuple(
        Predictive(tuple(freeze(cube[d, :, g, :]) for d in range(draws)))
        for g in range(groups)
    )


def panel_bvar(
    panel: tuple[Series, ...], horizon: int, *, draws: int = 500, seed: int = 0
) -> tuple[Predictive, ...]:
    """Draw aligned paths for a balanced panel with shared slopes and innovation law."""
    if not 1 <= len(panel) <= 32:
        raise ValueError("expected 1 to 32 economies")
    return _simulate(
        posterior(np.stack([matrix(h) for h in panel])), horizon, draws, seed
    )


def bvar(
    history: Series, horizon: int, *, draws: int = 500, seed: int = 0
) -> Predictive:
    """Sample coefficients and variances once per path, innovations every period."""
    return panel_bvar((history,), horizon, draws=draws, seed=seed)[0]
