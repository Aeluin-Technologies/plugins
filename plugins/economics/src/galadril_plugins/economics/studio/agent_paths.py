"""Map matched native BeforeIT outputs to comparable release exhibits."""

from csv import DictReader
from importlib.resources import files
from io import StringIO

from galadril_plugin_sdk.frontend import (
    FrontendStudy,
    StudyDetail,
    StudyRun,
    StudyText,
)
from pydantic import BaseModel, ConfigDict, Field

from ..abm import Simulation
from .text import literal, pair


class _Row(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    country: str
    denominator: int
    seed: int
    response_bps: int
    rate_shock_bps: int
    quarter: int = Field(ge=0, le=4)
    real_gdp_index: float = Field(gt=0)
    firms: int = Field(ge=62)
    changed_firms: int = Field(ge=0)
    insolvent_share: float = Field(ge=0, le=1)

    def job(self) -> Simulation:
        return Simulation(
            self.country,
            self.denominator,
            self.seed,
            4,
            self.response_bps,
            self.rate_shock_bps,
        )


def _paths(payload: str) -> dict[Simulation, tuple[_Row, ...]]:
    reader = DictReader(StringIO(payload))
    if reader.fieldnames != list(_Row.model_fields):
        raise ValueError("Invalid simulation columns")
    matrix: dict[Simulation, list[_Row]] = {}
    for record in reader:
        row = _Row.model_validate(record)
        job = row.job()
        prior = matrix.setdefault(job, [])
        if (
            row.quarter != len(prior)
            or row.changed_firms > row.firms
            or (not prior and row.real_gdp_index != 100)
            or (prior and row.firms != prior[0].firms)
            or (row.changed_firms and (not prior or not job.response_bps))
        ):
            raise ValueError("Inconsistent BeforeIT time series")
        prior.append(row)
    expected = tuple(
        Simulation(country, size, 1729, 4, rule, rate)
        for country in ("FR", "IT")
        for size in (1000, 10000)
        for rule, rate in ((0, 0), (2500, 0), (0, 25))
    )
    if set(expected) != matrix.keys() or any(
        len(rows) != 5 for rows in matrix.values()
    ):
        raise ValueError("Incomplete simulation matrix")
    return {job: tuple(matrix[job]) for job in expected}


def _run(job: Simulation, path: tuple[_Row, ...]) -> StudyRun:
    country = (
        pair("France", "France")
        if job.country == "FR"
        else pair("Italy", "Italie")
    )
    mode: str
    label: StudyText
    note: StudyText
    if job.response_bps:
        mode = "adaptive"
        label = pair("Adaptive", "Adaptation")
        note = pair(
            "Firms under stress can reduce planned replacement investment by up to 25%.",
            "Les entreprises sous tension peuvent réduire de 25 % au plus leurs projets d’investissement de remplacement.",
        )
    elif job.rate_shock_bps:
        mode = "shock"
        label = pair("Rate shock", "Choc de taux")
        note = pair(
            "The quarterly policy rate rises by 25 basis points in the first quarter only.",
            "Le taux directeur trimestriel augmente de 25 points de base au premier trimestre uniquement.",
        )
    else:
        mode = "native"
        label = pair("Baseline", "Référence")
        note = pair(
            "Original investment rule, no added rate shock.",
            "Règle d’investissement d’origine, sans choc de taux ajouté.",
        )
    return StudyRun(
        id=f"{job.country.lower()}_{job.denominator}_{mode}",
        name=pair(
            f"{country.en} · 1/{job.denominator} · {label.en}",
            f"{country.fr} · 1/{job.denominator} · {label.fr}",
        ),
        note=note,
        values=tuple(row.real_gdp_index for row in path),
    )


def agents() -> FrontendStudy:
    """Compare normalized trajectories without summing independent national models."""
    payload = (
        files("galadril_plugins.economics.abm")
        .joinpath("paths.csv")
        .read_text(encoding="ascii")
    )
    paths = _paths(payload)
    return FrontendStudy(
        id="agents",
        title=pair("Agent-Based Simulation", "Simulation multi-agents"),
        context=pair(
            "How does investment change output? Compare the baseline and adaptive rules within one country at the same scale. In France the effect reverses when the sample size changes.",
            "Comment l’investissement agit-il sur la production ? Comparez les règles de référence et adaptative à pays et échelle identiques. En France, l’effet change de signe selon la taille de l’échantillon.",
        ),
        assumptions=pair(
            "BeforeIT simulation from revised 2019 Q4 calibrations. Seed 1729. Each simulated agent represents 1,000 or 10,000 agents. An index below 100 means output fell.",
            "Simulation BeforeIT sur des calibrations révisées de fin 2019. Graine 1729. Un agent simulé représente 1 000 ou 10 000 agents. Un indice inférieur à 100 indique un recul.",
        ),
        uncertainty=pair(
            "One seed. The 1/1000 baselines missed the downturn over four quarters. France simulated +0.04% versus −3.96% observed, Italy −0.23% versus −5.52%. Forecast skill remains unproven.",
            "Une seule graine. Les références au 1/1000 ont sous-estimé le recul sur quatre trimestres. France +0,04 % simulé contre −3,96 % observé, Italie −0,23 % contre −5,52 %. La capacité prédictive reste à démontrer.",
        ),
        source=literal(
            "BeforeIT 0.6.0 · Reiter et al. · Zenodo 10.5281/zenodo.18698434 · BuildBuddy 71b09d08-59cf-4607-ad52-ee19e7fcf4ee"
        ),
        unit=pair(
            "Simulated real GDP, 2019 Q4 = 100",
            "PIB réel simulé, 2019 T4 = 100",
        ),
        periods=("2019Q4", "2020Q1", "2020Q2", "2020Q3", "2020Q4"),
        runs=tuple(_run(job, path) for job, path in paths.items()),
        details=(
            StudyDetail(
                name=pair("Simulated firms", "Entreprises simulées"),
                values=tuple(
                    literal(str(path[0].firms)) for path in paths.values()
                ),
            ),
            StudyDetail(
                name=pair(
                    "Firms changing plans in 2020 Q4",
                    "Entreprises modifiant leur plan au T4 2020",
                ),
                values=tuple(
                    literal(str(path[-1].changed_firms))
                    for path in paths.values()
                ),
            ),
            StudyDetail(
                name=pair(
                    "Peak share of insolvent firms",
                    "Part maximale d’entreprises insolvables",
                ),
                values=tuple(
                    literal(
                        f"{100 * max(row.insolvent_share for row in path):.3f} %"
                    )
                    for path in paths.values()
                ),
            ),
        ),
    )
