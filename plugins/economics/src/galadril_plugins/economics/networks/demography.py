"""French conditional productivity and pension paths using EUROPOP2023."""

from dataclasses import dataclass
from enum import StrEnum
from math import pow


class PopulationPath(StrEnum):
    """Eurostat projection codes for France."""

    BASELINE = "BSL"
    NO_MIGRATION = "NMIGR"


@dataclass(frozen=True, slots=True)
class PensionYear:
    """Dependency and tax fractions, estimated contributors and real GDP proxy."""

    year: int
    dependency: float
    contributors: float
    payroll_tax: float
    output_index: float


def france_pensions(
    path: PopulationPath,
    employment: float,
    replacement: float,
    productivity_growth: float,
) -> tuple[PensionYear, ...]:
    """Project the balancing PAYG contribution at a fixed wage replacement rate.

    Treat every person aged 65+ as a pensioner and assume contributors are
    a constant fraction of people aged 20–64. Productivity is output per job.
    """
    if not (
        0 < employment <= 1
        and 0 <= replacement <= 1
        and -1 < productivity_growth <= 1
    ):
        raise ValueError("Invalid employment, replacement or productivity")
    years: list[PensionYear] = []
    schedule = _PROJECTIONS[path]
    for i, (population, working_age_share, dependency) in enumerate(schedule):
        contributors = population * working_age_share / 100 * employment
        tax = dependency / 100 * replacement / employment
        if tax >= 1 or contributors <= 0:
            raise ValueError(
                "Invalid contribution base or infeasible payroll tax"
            )
        output = (
            100.0
            if i == 0
            else 100
            * (contributors / years[0].contributors)
            * pow(1 + productivity_growth, i)
        )
        if output <= 0:
            raise ValueError("Vanishing real output")
        years.append(
            PensionYear(2025 + i, dependency / 100, contributors, tax, output)
        )
    return tuple(years)


# EUROPOP2023 JAN (persons), PC_Y20_64 and OLDDEP3 (percent), 2025–2055.
_PROJECTIONS: dict[PopulationPath, tuple[tuple[int, float, float], ...]] = {
    PopulationPath.BASELINE: (
        (68658223, 54.9, 39.8),
        (68828579, 54.7, 40.5),
        (68981139, 54.6, 41.2),
        (69115954, 54.5, 41.9),
        (69251760, 54.3, 42.6),
        (69386211, 54.2, 43.4),
        (69519142, 54.0, 44.1),
        (69650285, 53.9, 44.8),
        (69777352, 53.8, 45.4),
        (69901472, 53.6, 46.0),
        (70026306, 53.5, 46.6),
        (70146754, 53.3, 47.3),
        (70260672, 53.1, 48.0),
        (70361168, 52.8, 48.8),
        (70451362, 52.6, 49.5),
        (70527060, 52.4, 50.0),
        (70587568, 52.2, 50.3),
        (70634002, 52.1, 50.6),
        (70670568, 52.1, 50.8),
        (70695165, 52.0, 51.0),
        (70709758, 51.9, 51.3),
        (70717939, 51.8, 51.8),
        (70714336, 51.7, 52.2),
        (70700903, 51.6, 52.6),
        (70674366, 51.5, 52.8),
        (70641762, 51.5, 53.1),
        (70603509, 51.4, 53.4),
        (70560384, 51.3, 53.7),
        (70511976, 51.3, 54.0),
        (70460377, 51.2, 54.2),
        (70405341, 51.2, 54.5),
    ),
    PopulationPath.NO_MIGRATION: (
        (68374522, 54.8, 40.0),
        (68435285, 54.7, 40.8),
        (68488294, 54.6, 41.5),
        (68534855, 54.5, 42.3),
        (68576059, 54.3, 43.1),
        (68612747, 54.2, 43.9),
        (68645487, 54.1, 44.7),
        (68674515, 53.9, 45.4),
        (68699704, 53.8, 46.1),
        (68720630, 53.7, 46.7),
        (68736600, 53.5, 47.4),
        (68746763, 53.4, 48.1),
        (68750050, 53.1, 48.9),
        (68745338, 52.8, 49.7),
        (68731513, 52.6, 50.4),
        (68707578, 52.4, 51.0),
        (68672640, 52.2, 51.4),
        (68626016, 52.1, 51.7),
        (68567177, 52.0, 51.9),
        (68495888, 51.9, 52.2),
        (68412186, 51.8, 52.6),
        (68316265, 51.6, 53.1),
        (68208456, 51.5, 53.6),
        (68089639, 51.3, 54.0),
        (67960684, 51.3, 54.3),
        (67822519, 51.2, 54.6),
        (67676062, 51.1, 54.9),
        (67522323, 51.0, 55.2),
        (67362250, 51.0, 55.5),
        (67196877, 50.9, 55.7),
        (67027198, 50.9, 55.9),
    ),
}
