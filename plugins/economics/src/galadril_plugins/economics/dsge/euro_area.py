"""Smets–Wouters euro-area log-linear economy, equations 28–37."""

from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from math import isfinite, sumprod
from typing import NamedTuple

from .equilibrium import Equilibrium, Matrix, solve

type _Vector = tuple[float, ...]


class Policy(StrEnum):
    """SW03 equation 36 or the separate MMB annual-inflation experiment."""

    SW03 = "sw03"
    MMB = "mmb"


class Shock(StrEnum):
    """Innovation in the paper's structural equation units, not standard deviations."""

    RATE = "rate"
    TECHNOLOGY = "technology"
    TARGET = "target"
    PREFERENCE = "preference"
    GOVERNMENT = "government"
    LABOR = "labor"
    INVESTMENT = "investment"
    EQUITY = "equity"
    PRICE = "price"
    WAGE = "wage"


@dataclass(frozen=True, slots=True)
class Response:
    """Impact is quarter 1. Quantities are log deviations times 100."""

    quarter: int
    output_pct: float
    output_gap_pct: float
    consumption_pct: float
    investment_pct: float
    employment_pct: float
    wage_pct: float
    inflation_yoy_pp: float
    inflation_annualized_pp: float
    policy_annualized_pp: float


class _Sector(NamedTuple):
    consumption: float
    investment: float
    q: float
    capital: float
    rent: float
    labor: float
    wage: float
    output: float
    rate: float
    inflation: float


class _Drivers(NamedTuple):
    technology: float
    target: float
    preference: float
    government: float
    labor: float
    investment: float


_BETA = 0.99
_DELTA = 0.025
_HABIT = 0.5732
_RISK = 1.3533
_LABOR = 2.3995
_PERSISTENCE = _Drivers(0.8232, 0.9238, 0.8545, 0.9493, 0.8894, 0.9273)
_WIDTH = len(_Sector._fields)
_SIZE = 2 * _WIDTH + len(_Drivers._fields) + 4


def _slope(calvo: float) -> float:
    return (1 - calvo) * (1 - _BETA * calvo) / calvo


def _sector(
    lag: _Sector,
    now: _Sector,
    future: _Sector,
    drivers: _Drivers,
    innovations: _Vector,
    flexible: bool,
) -> _Vector:
    real = now.rate - future.inflation
    services = lag.capital + now.rent / 0.1690
    mc = 0.3 * now.rent + 0.7 * now.wage - drivers.technology
    marginal = (
        _RISK * (now.consumption - _HABIT * lag.consumption) / (1 - _HABIT)
    )
    wedge = now.wage - _LABOR * now.labor - marginal - drivers.labor
    equity, price, wage = innovations[-3:]
    if flexible:
        pricing, bargaining = mc, wedge
        equity = 0.0
    else:
        pricing = (
            (1 + _BETA * 0.4694) * now.inflation
            - _BETA * future.inflation
            - 0.4694 * lag.inflation
            - _slope(0.9082) * (mc + price)
        )
        bargaining = (
            (1 + _BETA) * now.wage
            - _BETA * future.wage
            - lag.wage
            - _BETA * future.inflation
            + (1 + _BETA * 0.7627) * now.inflation
            - 0.7627 * lag.inflation
            + _slope(0.7367) / (1 + 3 * _LABOR) * (wedge - wage)
        )
    return (
        (1 + _HABIT) * now.consumption
        - _HABIT * lag.consumption
        - future.consumption
        + (1 - _HABIT)
        / _RISK
        * (real - (1 - _PERSISTENCE.preference) * drivers.preference),
        (1 + _BETA) * now.investment
        - lag.investment
        - _BETA * future.investment
        - now.q / 6.7711
        + (_BETA * _PERSISTENCE.investment - 1) * drivers.investment,
        now.q
        + real
        - _BETA * (1 - _DELTA) * future.q
        - (1 - _BETA * (1 - _DELTA)) * future.rent
        - equity,
        now.capital - (1 - _DELTA) * lag.capital - _DELTA * lag.investment,
        pricing,
        bargaining,
        now.labor + now.wage - now.rent - services,
        now.output
        - 0.6 * now.consumption
        - 0.22 * now.investment
        - 0.18 * drivers.government,
        now.output
        - 1.4077 * (drivers.technology + 0.3 * services + 0.7 * now.labor),
    )


def _residuals(
    lag: _Vector,
    now: _Vector,
    future: _Vector,
    innovations: _Vector,
    policy: Policy,
) -> _Vector:
    previous, actual, expected = (
        _Sector(*v[:_WIDTH]) for v in (lag, now, future)
    )
    prior, natural, forward = (
        _Sector(*v[_WIDTH : 2 * _WIDTH]) for v in (lag, now, future)
    )
    drivers = _Drivers(*now[2 * _WIDTH : -4])
    gap = actual.output - natural.output
    previous_gap = previous.output - prior.output
    employment, first, second, third = now[-4:]
    if policy is Policy.SW03:
        target = (
            drivers.target
            + 1.6841 * (previous.inflation - drivers.target)
            + 0.0988 * gap
        )
        rule = (
            0.9613 * previous.rate
            + (1 - 0.9613) * target
            + 0.1398 * (actual.inflation - previous.inflation)
            + 0.1586 * (gap - previous_gap)
        )
    else:
        annual = actual.inflation + first + second + third
        persistence = 0.87**3
        rule = (
            persistence * previous.rate
            + (1 - persistence) * (1.93 * annual + 0.28 * gap) / 4
        )
    processes = tuple(
        x - rho * y - e
        for x, rho, y, e in zip(
            drivers,
            _PERSISTENCE,
            lag[2 * _WIDTH : -4],
            innovations[1:-3],
            strict=True,
        )
    )
    return (
        *_sector(previous, actual, expected, drivers, innovations, False),
        actual.rate - rule - innovations[0],
        *_sector(prior, natural, forward, drivers, innovations, True),
        natural.inflation,
        *processes,
        employment
        - _BETA * future[-4]
        - _slope(0.599) * (actual.labor - employment),
        first - previous.inflation,
        second - lag[-3],
        third - lag[-2],
    )


@lru_cache(maxsize=2)
def _equilibrium(policy: Policy) -> Equilibrium:
    # Linear residuals evaluated on basis vectors give exact coefficients.
    def block(index: int) -> Matrix:
        columns: list[_Vector] = []
        for column in range(len(Shock) if index == 3 else _SIZE):
            inputs = [(0.0,) * _SIZE] * 3 + [(0.0,) * len(Shock)]
            inputs[index] = tuple(
                float(i == column) for i in range(len(inputs[index]))
            )
            columns.append(
                _residuals(inputs[0], inputs[1], inputs[2], inputs[3], policy)
            )
        return tuple(zip(*columns, strict=True))

    return solve(block(0), block(1), block(2), block(3))


def euro_equilibrium(policy: Policy = Policy.SW03) -> Equilibrium:
    """Return the rule in Shock order for the selected policy closure."""
    if type(policy) is not Policy:
        raise ValueError("Unknown monetary rule")
    return _equilibrium(policy)


def impulse(
    shock: Shock, size: float, horizon: int = 20, policy: Policy = Policy.SW03
) -> tuple[Response, ...]:
    """Apply one unexpected innovation in quarterly percentage units.

    Raises ValueError outside 1–200 quarters or for invalid shock magnitudes.
    The MMB comparison is defined for the monetary experiment alone.
    """
    if type(horizon) is not int or not 1 <= horizon <= 200:
        raise ValueError("Expected 1 to 200 quarters")
    if (
        type(size) not in (int, float)
        or not abs(size) <= 100
        or not isfinite(size)
    ):
        raise ValueError("Invalid innovation")
    if type(shock) is not Shock or (
        policy is Policy.MMB and shock is not Shock.RATE
    ):
        raise ValueError("Unsupported shock for monetary rule")
    system = euro_equilibrium(policy)
    index = tuple(Shock).index(shock)
    state = tuple(row[index] * size for row in system.impact)
    responses: list[Response] = []
    for quarter in range(1, horizon + 1):
        actual = _Sector(*state[:_WIDTH])
        natural = _Sector(*state[_WIDTH : 2 * _WIDTH])
        responses.append(
            Response(
                quarter,
                actual.output,
                actual.output - natural.output,
                actual.consumption,
                actual.investment,
                state[-4],
                actual.wage,
                actual.inflation + sum(state[-3:]),
                4 * actual.inflation,
                4 * actual.rate,
            )
        )
        state = tuple(sumprod(row, state) for row in system.transition)
    return tuple(responses)


def smets_wouters(
    horizon: int = 20, shock_bp: float = 25.0, policy: Policy = Policy.SW03
) -> tuple[Response, ...]:
    """Shock the rule by annualized basis points, allowing policy feedback."""
    if type(shock_bp) not in (float, int) or not abs(shock_bp) <= 40000:
        raise ValueError("Invalid rate shock")
    return impulse(Shock.RATE, shock_bp / 400, horizon, policy)
