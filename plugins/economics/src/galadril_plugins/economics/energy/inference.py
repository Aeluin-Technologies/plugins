"""Interior Gaussian estimates and fixed-parameter, rolling one-step evaluation."""

import random
from dataclasses import dataclass
from math import erf, exp, fsum, hypot, isfinite, log, pi, sqrt
from statistics import fmean

from .equilibrium import Model

type Series = tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Score:
    """One-step log-output errors, forecast minus actual, and central coverage."""

    bias: float
    mae: float
    rmse: float
    crps: float
    coverage90: float


@dataclass(frozen=True, slots=True)
class Fit:
    """Identified structural parameters conditional on calibrated preferences."""

    model: Model
    mean_log_tfp: float
    sd_log_tfp: float
    forecast_sd: float
    score: Score


@dataclass(frozen=True, slots=True)
class Projection:
    """Conditional Gaussian law of log gross output at a future quarter."""

    mean: float
    sd: float


@dataclass(frozen=True, slots=True)
class Comparison:
    """Paired fits and common exogenous log price law with Gaussian innovations."""

    baseline: Fit
    candidate: Fit
    persistence: Score
    price_intercept: float
    price_persistence: float
    price_sd: float

    def forecast(
        self,
        log_output: float,
        log_price: float,
        horizon: int,
        *,
        imports: bool = True,
    ) -> tuple[Projection, ...]:
        """Propagate exact conditional moments over one to 80 future quarters.

        Sum squared impulse responses for each independent innovation.
        Parameter uncertainty is excluded.
        """
        validate_levels((log_output, log_price))
        if (
            type(horizon) is not int
            or not 1 <= horizon <= 80
            or type(imports) is not bool
        ):
            raise ValueError("invalid quarterly forecast request")
        fit = self.candidate if imports else self.baseline
        model = fit.model
        lag = model.roots[0]
        elasticity = -model.eta / (1 - model.eta)
        constant = (
            fit.mean_log_tfp
            + model.alpha * log(model.savings)
            + model.labor_share * log(model.labor)
        )
        if imports:
            constant += model.eta * log(model.eta)
        intercept = constant / (1 - model.eta)
        projections: list[Projection] = []
        tfp_response = fit.sd_log_tfp / (1 - model.eta)
        price_response = self.price_sd
        indirect = 0.0
        sd = 0.0
        for _ in range(horizon):
            log_price = (
                self.price_intercept + self.price_persistence * log_price
            )
            log_output = intercept + lag * log_output + elasticity * log_price
            indirect = lag * indirect + elasticity * price_response
            sd = hypot(sd, tfp_response, indirect)
            projections.append(Projection(log_output, sd))
            tfp_response *= lag
            price_response *= self.price_persistence
        return tuple(projections)


def experiment() -> tuple[Series, Series]:
    """Generate the registered synthetic quarterly experiment from the primal model."""
    rng = random.Random(12671)
    model = Model(eta=0.10)
    k = model.steady().capital
    p = 0.0
    prices: list[float] = []
    outputs: list[float] = []
    for _ in range(320):
        p = 0.8 * p + rng.gauss(0, 0.08)
        allocation = model.step(k, exp(rng.gauss(0, 0.01)), exp(p))
        k = allocation.capital
        prices.append(p)
        outputs.append(log(allocation.output))
    return tuple(outputs), tuple(prices)


def _score(errors: Series, sd: float) -> Score:
    def crps(error: float) -> float:
        z = error / sd
        return error * erf(z / sqrt(2)) + sd * (
            sqrt(2 / pi) * exp(-z * z / 2) - 1 / sqrt(pi)
        )

    return Score(
        fmean(errors),
        fmean(map(abs, errors)),
        sqrt(fmean(e * e for e in errors)),
        fmean(map(crps, errors)),
        fmean(abs(e) <= 1.6448536269514722 * sd for e in errors),
    )


def _dot(left: Series, right: Series) -> float:
    return fsum(x * y for x, y in zip(left, right, strict=True))


def _center(series: Series) -> Series:
    mean = fmean(series)
    return tuple(x - mean for x in series)


@dataclass(frozen=True, slots=True)
class _Regression:
    intercept: float
    lag: float
    price: float
    sd: float

    def predict(self, lag: float, price: float = 0.0) -> float:
        return self.intercept + self.lag * lag + self.price * price


def _regress(series: Series, prices: Series | None = None) -> _Regression:
    y = _center(series[1:])
    x = _center(series[:-1])
    xx = _dot(x, x)
    if xx <= 1e-14:
        raise ValueError("unidentified persistence")
    slope = 0.0
    beta = _dot(x, y) / xx
    intercept = fmean(series[1:])
    if prices is not None:
        z = _center(prices[1:])
        projection = _dot(z, x) / xx
        residual = tuple(a - projection * b for a, b in zip(z, x, strict=True))
        norm = _dot(residual, residual)
        if norm <= 1e-12 * max(1.0, _dot(z, z)):
            raise ValueError("price elasticity is unidentified")
        slope = _dot(residual, y) / norm
        beta -= projection * slope
        intercept -= slope * fmean(prices[1:])
    intercept -= beta * fmean(series[:-1])
    errors = tuple(
        series[i]
        - intercept
        - beta * series[i - 1]
        - (slope * prices[i] if prices is not None else 0.0)
        for i in range(1, len(series))
    )
    sd = sqrt(_dot(errors, errors) / len(errors))
    if sd < 1e-10 or abs(beta) >= 1:
        raise ValueError("singular innovations or nonstationary process")
    return _Regression(intercept, beta, slope, sd)


def validate_levels(series: Series) -> None:
    """Reject mutable, nonfinite or unbounded log observations."""
    if type(series) is not tuple or not 1 <= len(series) <= 10000:
        raise ValueError("bounded immutable observations required")
    if any(
        isinstance(v, bool) or not abs(v) <= 100 or not isfinite(v)
        for v in series
    ):
        raise ValueError("bounded finite log levels required")


def compare(log_output: Series, log_price: Series, train: int) -> Comparison:
    """Fit the nested and energy models on a common quarterly prefix.

    Supply contiguous, contemporaneous log gross output and real import prices.
    Reject singular data, unstable estimates and non-interior energy shares.
    The price process is fitted once. Forecasts condition on the preceding
    observation only, never on a realized future import price.
    """
    if (
        type(train) is not int
        or not 12 <= train < len(log_output) <= 10000
        or len(log_output) != len(log_price)
    ):
        raise ValueError("aligned training and holdout samples required")
    validate_levels(log_output)
    validate_levels(log_price)
    price = _regress(log_price[:train])
    origins = range(train, len(log_output))

    def fit(imports: bool) -> Fit:
        reg = _regress(
            log_output[:train], log_price[:train] if imports else None
        )
        if imports and reg.price >= 0:
            raise ValueError("no interior imported energy estimate")
        eta = -reg.price / (1 - reg.price) if imports else 0.0
        model = Model(alpha=reg.lag * (1 - eta), eta=eta)
        mean = (
            (1 - eta) * reg.intercept
            - model.alpha * log(model.savings)
            - model.labor_share * log(model.labor)
        )
        if imports:
            mean -= eta * log(eta)
        sd = hypot(reg.sd, reg.price * price.sd)
        errors = tuple(
            reg.predict(log_output[i - 1], price.predict(log_price[i - 1]))
            - log_output[i]
            for i in origins
        )
        return Fit(model, mean, (1 - eta) * reg.sd, sd, _score(errors, sd))

    changes = tuple(log_output[i - 1] - log_output[i] for i in range(1, train))
    volatility = sqrt(_dot(changes, changes) / len(changes))
    if volatility == 0:
        raise ValueError("constant gross output")
    naive = _score(
        tuple(log_output[i - 1] - log_output[i] for i in origins), volatility
    )
    return Comparison(
        fit(False), fit(True), naive, price.intercept, price.lag, price.sd
    )
