"""Independent domestic demand, public debt, monetary and generation models."""

from dataclasses import dataclass

from .balances import Balance, simulate_sim
from .demography import PensionYear, PopulationPath, france_pensions
from .figaro import replay_figaro
from .fiscal import DebtDrivers, DebtYear, SteadyDebt, project_debt, steady_debt
from .france import france_table
from .generations import Cohorts, Generation, project_generations
from .production import DemandResponse, InputOutput, propagate

__all__ = [
    "Balance",
    "Cohorts",
    "DebtDrivers",
    "DebtYear",
    "DemandResponse",
    "FranceScenario",
    "Generation",
    "InputOutput",
    "PensionYear",
    "PopulationPath",
    "france_pensions",
    "SteadyDebt",
    "france_scenario",
    "france_table",
    "project_debt",
    "project_generations",
    "propagate",
    "replay_figaro",
    "simulate_sim",
    "steady_debt",
]


@dataclass(frozen=True, slots=True)
class FranceScenario:
    """Independent 2023 FIGARO unit shock and 2025–2054 fiscal projection."""

    sectors: tuple[str, ...]
    response: DemandResponse
    debt: tuple[DebtYear, ...]


def france_scenario() -> FranceScenario:
    """Raise D35 demand by EUR 1M and separately project debt from 2024."""
    table = france_table()
    response = propagate(
        table, tuple(float(code == "D") for code in table.sectors)
    )
    debt = project_debt(1.126, (DebtDrivers(0.03, 0.025, 0.005),) * 30)
    return FranceScenario(table.sectors, response, debt)
