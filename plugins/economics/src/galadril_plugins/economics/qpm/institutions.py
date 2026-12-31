"""Isolated equation replications conditional on supplied institutional inputs."""

from .projection import validate_inputs


def ea_bdf_rate(
    previous: float,
    inflation_lag: float,
    output_lag: float,
    *,
    smoothing: float,
    inflation_response: float,
    output_response: float,
    shock: float = 0.0,
) -> float:
    """Return EA-BDF WP 883 equation 52 in deviations including the innovation."""
    validate_inputs(
        previous,
        inflation_lag,
        output_lag,
        smoothing,
        inflation_response,
        output_response,
        shock,
    )
    if not 0 <= smoothing < 1:
        raise ValueError("Invalid interest rate inertia")
    target = inflation_response * inflation_lag + output_response * output_lag
    return smoothing * previous + (1 - smoothing) * target + shock


def frbus_rates(
    core: tuple[float, float, float, float],
    *,
    target: float,
    neutral: float,
    output_gap: float,
    previous: float,
) -> tuple[float, float]:
    """Return RFFTAY and RFFINTAY in annual percent before switches or a floor.

    Use four annualized PICXFE quarters ending now, PITARG, RSTAR, XGAP2 and
    lagged RFF in the units of the February 2026 FRB/US release. Errors are zero.
    """
    if len(core) != 4:
        raise ValueError("Four inflation readings required")
    validate_inputs(*core, target, neutral, output_gap, previous)
    inflation = sum(core) / 4
    reference = neutral + inflation + 0.5 * (inflation - target) + output_gap
    return reference, 0.85 * previous + 0.15 * reference


def ecb_base_target(
    *,
    transfer: float,
    property_income: float,
    wealth: float,
    labor: float,
    trend: float = 0.0,
) -> float:
    """Compute log target consumption from log permanent resources and trend index.

    ECB WP 2315 equation 5 with the rounded Table D.1 estimates.
    """
    validate_inputs(transfer, property_income, wealth, labor, trend)
    return (
        0.504
        + 0.271 * transfer
        + 0.107 * property_income
        + 0.078 * wealth
        + 0.545 * labor
        - 0.0004 * trend
    )


def ecb_base_growth(
    *,
    previous_gap: float,
    previous_growth: float,
    spread: float,
    expected_adjustment: float,
    cash_income_growth: float,
    shock: float = 0.0,
) -> float:
    """Evaluate ECB WP 2315 equation 7 conditional on the PAC expectation.

    Gap is target minus actual log consumption. Supply the entire discounted
    expected target-change term, the lending spread and the change in labor
    plus transfer income as defined in the paper.
    """
    validate_inputs(
        previous_gap,
        previous_growth,
        spread,
        expected_adjustment,
        cash_income_growth,
        shock,
    )
    optimal = (
        0.343 * previous_gap
        + 0.011 * previous_growth
        - 0.003 * spread
        + expected_adjustment
    )
    return 0.639 * optimal + 0.361 * cash_income_growth + shock
