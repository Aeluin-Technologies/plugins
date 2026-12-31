"""One fixed SDK-to-Julia experiment for the isolated qualification action."""

from .proposals import ScenarioProposal, rule, scenario
from .scenarios import Simulation
from .trajectory import read_path


async def experiment() -> Simulation:
    """Bind the predeclared adaptive rule through both SDK proposal handlers."""
    contribution = await rule({"response_bps": 2500}, {})
    proposal = await scenario(
        {
            "country": "FR",
            "denominator": 10000,
            "seed": 1729,
            "quarters": 4,
            "rate_shock_bps": 0,
            "contribution": contribution,
        },
        {},
    )
    return ScenarioProposal.model_validate(proposal).simulation()


def verify(job: Simulation, stdout: str) -> None:
    """Require one matched native path and at least one changed firm decision."""
    start, end = "ABM_BEGIN\n", "ABM_END\n"
    if stdout.count(start) != 1 or stdout.count(end) != 1:
        raise ValueError("missing or ambiguous native evidence")
    payload, sep, _ = stdout.partition(start)[2].partition(end)
    if not sep or not any(row.changed_firms for row in read_path(job, payload)):
        raise ValueError("inactive behavioral contribution")
