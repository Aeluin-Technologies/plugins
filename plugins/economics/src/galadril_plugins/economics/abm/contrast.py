"""One-factor-at-a-time comparisons of matched native simulations."""

from dataclasses import dataclass
from math import isfinite
from statistics import fmean

from .scenarios import Simulation
from .trajectory import Observation, read_path


@dataclass(frozen=True, slots=True)
class Effect:
    """Treatment minus baseline, in shares and HHI units on the unit scale."""

    growth: float
    employment_hhi: float
    intermediate_hhi: float
    insolvent_share: float
    rationed_share: float


def _growth(path: tuple[Observation, ...]) -> float:
    growth = path[-1].real_gdp / path[0].real_gdp - 1
    if not isfinite(growth):
        raise ValueError("nonfinite cumulative growth")
    return growth


def contrast(
    baseline: Simulation,
    baseline_output: str,
    treatment: Simulation,
    treatment_output: str,
) -> Effect:
    """Compare final cumulative growth and mean post-origin diagnostics.

    Hold country, origin, horizon and seed fixed. Change exactly one of
    fidelity, intervention strength and monetary shock. With unchanged
    fidelity the synthetic starting aggregates must match exactly.
    """
    if (baseline.country, baseline.seed, baseline.quarters) != (
        treatment.country,
        treatment.seed,
        treatment.quarters,
    ):
        raise ValueError("incomparable samples")
    scale_changed = baseline.denominator != treatment.denominator
    if (
        sum(
            (
                scale_changed,
                baseline.response_bps != treatment.response_bps,
                baseline.rate_shock_bps != treatment.rate_shock_bps,
            )
        )
        != 1
    ):
        raise ValueError("expected exactly one treatment")
    base = read_path(baseline, baseline_output)
    treated = read_path(treatment, treatment_output)
    if not scale_changed and base[0] != treated[0]:
        raise ValueError("different initial conditions")
    growth = _growth(treated) - _growth(base)
    pairs = tuple(zip(treated[1:], base[1:], strict=True))
    return Effect(
        growth,
        fmean(a.employment_hhi - b.employment_hhi for a, b in pairs),
        fmean(a.intermediate_hhi - b.intermediate_hhi for a, b in pairs),
        fmean(a.insolvent_share - b.insolvent_share for a, b in pairs),
        fmean(a.rationed_share - b.rationed_share for a, b in pairs),
    )
