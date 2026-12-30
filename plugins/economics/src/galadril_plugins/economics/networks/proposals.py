"""Isolated simulation of sector demand changes against the France release."""

from math import fsum
from typing import Annotated, Literal

from pydantic import Field, JsonValue

from ..handlers import ProposalContract, run_proposal
from .figaro import FIGARO_SHA256
from .france import france_table
from .production import propagate as solve_demand

type _Section = Annotated[
    str, Field(pattern=r"^[A-T]$", min_length=1, max_length=1)
]


class _Reference(ProposalContract):
    area: Literal["FR"]
    year: int = Field(ge=2023, le=2023)
    unit: Literal["MIO_EUR"]
    sha256: str = Field(
        pattern=f"^{FIGARO_SHA256}$", min_length=64, max_length=64
    )


class _Request(_Reference):
    demand: dict[_Section, float] = Field(min_length=1, max_length=20)


class SectorImpact(ProposalContract):
    """Gross output change attributed to direct and upstream demand in M EUR."""

    section: _Section
    direct: float
    indirect: float
    output_change: float


class Impact(_Reference):
    """Conditional domestic effects at fixed 2023 basic prices in M EUR."""

    kind: Literal["conditional_simulation"]
    sectors: tuple[SectorImpact, ...] = Field(min_length=20, max_length=20)
    total_output_change: float
    residual: float = Field(ge=0)


def _impact(data: JsonValue) -> Impact:
    request = _Request.model_validate(data)
    table = france_table()
    direct = tuple(
        request.demand.get(section, 0.0) for section in table.sectors
    )
    if not any(direct):
        raise ValueError("Expected a nonzero demand change")
    for shock, output, row in zip(
        direct, table.output, table.flows, strict=True
    ):
        # Exogenous sales consist of domestic final uses and all exports.
        if abs(shock) > round(output - fsum(row), 3):
            raise ValueError("Demand change exceeds base exogenous sales")
    response = solve_demand(table, direct)
    return Impact(
        area=request.area,
        year=request.year,
        unit=request.unit,
        sha256=request.sha256,
        kind="conditional_simulation",
        sectors=tuple(
            SectorImpact(
                section=code,
                direct=shock,
                indirect=indirect,
                output_change=total,
            )
            for code, shock, indirect, total in zip(
                table.sectors,
                direct,
                response.indirect,
                response.output_change,
                strict=True,
            )
        ),
        total_output_change=fsum(response.output_change),
        residual=response.residual,
    )


async def propagate(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Resolve a bounded signed demand vector using the pinned domestic table."""
    return await run_proposal(_impact, data, parameters)
