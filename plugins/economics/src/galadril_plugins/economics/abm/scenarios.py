"""Matched national scenarios, independent of transport and scheduling."""

from dataclasses import dataclass, replace
from itertools import product


@dataclass(frozen=True, slots=True)
class Simulation:
    """One historical 2019Q4 run, with policy rates in quarterly basis points.

    Resource admission and contribution authorization belong to the host.
    A denominator of one is reserved for separately justified research.
    """

    country: str
    denominator: int
    seed: int
    quarters: int
    response_bps: int = 0
    rate_shock_bps: int = 0

    def __post_init__(self) -> None:
        if type(self.country) is not str or self.country not in ("FR", "IT"):
            raise ValueError("unapproved national calibration")
        if type(self.denominator) is not int or self.denominator not in (
            10000,
            1000,
            100,
            10,
            1,
        ):
            raise ValueError("unknown fidelity")
        for value, lower, upper in (
            (self.seed, 0, 2**32 - 1),
            (self.quarters, 1, 12),
            (self.response_bps, 0, 5000),
            (self.rate_shock_bps, -100, 100),
        ):
            if type(value) is not int or not lower <= value <= upper:
                raise ValueError("out-of-domain scenario")

    def arguments(self) -> tuple[str, ...]:
        """Return scalar worker arguments without executable names or paths."""
        return (
            self.country,
            str(self.denominator),
            str(self.seed),
            str(self.quarters),
            str(self.response_bps),
            str(self.rate_shock_bps),
        )


def ensemble(
    base: Simulation,
    seeds: tuple[int, ...],
    denominators: tuple[int, ...],
    response_bps: int,
    rate_shock_bps: int,
) -> tuple[Simulation, ...]:
    """Cross seeds and fidelities with four matched policy and behavior arms.

    The caller must enforce aggregate admission, in-flight bounds and cancellation.
    """
    if (
        base.response_bps
        or base.rate_shock_bps
        or not response_bps
        or not rate_shock_bps
    ):
        raise ValueError(
            "requires an untreated baseline and two distinct interventions"
        )
    if not 1 <= len(seeds) <= 128 or not 1 <= len(denominators) <= 5:
        raise ValueError("empty or oversized experiment")
    if len(set(seeds)) != len(seeds) or len(set(denominators)) != len(
        denominators
    ):
        raise ValueError("duplicate experiment axis")
    return tuple(
        replace(
            base,
            seed=seed,
            denominator=scale,
            response_bps=rule,
            rate_shock_bps=rate,
        )
        for seed, scale, rule, rate in product(
            seeds, denominators, (0, response_bps), (0, rate_shock_bps)
        )
    )
