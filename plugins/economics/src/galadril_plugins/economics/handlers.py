"""Pure, bounded proposals for the isolated v1 worker. No publication authority."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter

from .sdmx import as_of, parse_eurostat
from .sdmx.observations import instant
from .selection import Outlook, outlook

type Area = Literal["FR", "EA20", "EA21"]
type Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
type Horizon = Annotated[int, Field(ge=1, le=40)]
type MonetaryModel = Literal["sw03", "nk", "qpm"]
type Household = Literal["rank", "tank", "hank_one", "hank_two"]
type Clock = Annotated[
    str,
    Field(
        pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])$"
    ),
]
_OBJECT = TypeAdapter(dict[str, JsonValue])


class ProposalContract(BaseModel):
    """Strict, immutable input or response for a bounded worker call."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
        frozen=True,
        hide_input_in_errors=True,
    )


class _Capture(ProposalContract):
    area: Area
    acquired_at: Clock
    as_of: Clock
    sha256: Digest
    snapshot: str = Field(min_length=1, max_length=131072)
    horizon: int = Field(ge=1, le=8)


class Forecast(ProposalContract):
    """A statistical forecast from one capture, distinct from a vintage backtest."""

    evidence: Literal["latest_snapshot"]
    unit: Literal["real_gdp_qoq_percent"]
    area: Area
    acquired_at: Clock
    as_of: Clock
    sha256: Digest
    origin: str = Field(pattern=r"^\d{4}-Q[1-4]$")
    path: tuple[Outlook, ...] = Field(min_length=1, max_length=8)


def _quarter(period: str) -> int:
    return int(period[:4]) * 4 + int(period[-1]) - 1


def _forecast(data: JsonValue) -> Forecast:
    capture = _Capture.model_validate(data)
    raw = capture.snapshot.encode()
    if sha256(raw).hexdigest() != capture.sha256:
        raise ValueError("Capture mismatch")
    acquired = instant(datetime.fromisoformat(capture.acquired_at))
    cutoff = datetime.fromisoformat(capture.as_of)
    records = parse_eurostat(raw, acquired_at=acquired)
    rows = tuple(
        row for row in as_of(records, cutoff) if row.geo == capture.area
    )
    if (
        not 49 <= len(rows) <= 256
        or rows[0].dataflow != "ESTAT:NAMQ_10_GDP(1.0)"
    ):
        raise ValueError("Expected complete GDP series")
    # LAST UPDATE is an unzoned dataset stamp. Use UTC as a conservative
    # floor for Central European wall times, never as a release timestamp.
    stamp = datetime.strptime(rows[0].source_updated, "%d/%m/%y %H:%M:%S")
    if stamp.replace(tzinfo=UTC) > acquired:
        raise ValueError("Dataset updated after capture")
    start = _quarter(rows[0].period)
    levels: list[float] = []
    for i, row in enumerate(rows):
        if (
            _quarter(row.period) != start + i
            or row.value is None
            or row.value <= 0
        ):
            raise ValueError("Invalid quarterly history")
        levels.append(float(row.value))
    if (
        _quarter(rows[-1].period)
        >= acquired.year * 4 + (acquired.month - 1) // 3
    ):
        raise ValueError("Incomplete reference period")
    growth = tuple(
        100 * (y / x - 1) for x, y in zip(levels[:-1], levels[1:], strict=True)
    )
    return Forecast(
        evidence="latest_snapshot",
        unit="real_gdp_qoq_percent",
        area=capture.area,
        sha256=capture.sha256,
        acquired_at=capture.acquired_at,
        as_of=capture.as_of,
        origin=rows[-1].period,
        path=outlook(growth, capture.horizon),
    )


class _Monetary(ProposalContract):
    model: MonetaryModel
    shock_bp: int = Field(ge=-200, le=200)
    quarters: Horizon


class MonetaryPath(_Monetary):
    """Quarterly log output gaps in percent from a monetary innovation."""

    kind: Literal["structural_shock"]
    output_gap_pct: tuple[float, ...] = Field(min_length=1, max_length=40)
    inflation_annualized_pp: tuple[float, ...] = Field(
        min_length=1, max_length=40
    )
    policy_annualized_pp: tuple[float, ...] = Field(min_length=1, max_length=40)


def _monetary(data: JsonValue) -> MonetaryPath:
    from .dsge import smets_wouters
    from .qpm import Shock, new_keynesian, quarterly_projection

    spec = _Monetary.model_validate(data)
    if spec.model == "sw03":
        irf = smets_wouters(spec.quarters, spec.shock_bp)
        gap = tuple(row.output_gap_pct for row in irf)
        inflation = tuple(row.inflation_annualized_pp for row in irf)
        rate = tuple(row.policy_annualized_pp for row in irf)
    else:
        solve = new_keynesian if spec.model == "nk" else quarterly_projection
        traced = solve(
            (Shock(policy=spec.shock_bp / 100),)
            + (Shock(),) * (spec.quarters - 1)
        ).path
        gap = tuple(v.output_gap for v in traced)
        inflation = tuple(v.inflation for v in traced)
        rate = tuple(v.policy for v in traced)
    return MonetaryPath(
        model=spec.model,
        shock_bp=spec.shock_bp,
        quarters=spec.quarters,
        kind="structural_shock",
        output_gap_pct=gap,
        inflation_annualized_pp=inflation,
        policy_annualized_pp=rate,
    )


class _Fiscal(ProposalContract):
    family: Household
    tax_bp: int = Field(ge=-200, le=200)
    quarters: Horizon


class FiscalPath(_Fiscal):
    """One-quarter wage levy financing public purchases, relative deviations."""

    kind: Literal["conditional_simulation"]
    output_fraction: tuple[float, ...] = Field(min_length=1, max_length=40)
    consumption_fraction: tuple[float, ...] = Field(min_length=1, max_length=40)
    residual: float = Field(ge=0)


def _fiscal(data: JsonValue) -> FiscalPath:
    from .heterogeneity import Family, simulate

    spec = _Fiscal.model_validate(data)
    response = simulate(
        Family(spec.family),
        (spec.tax_bp / 10000,) + (0.0,) * (spec.quarters - 1),
    )
    return FiscalPath(
        family=spec.family,
        tax_bp=spec.tax_bp,
        quarters=spec.quarters,
        kind="conditional_simulation",
        output_fraction=response.output,
        consumption_fraction=response.consumption,
        residual=response.residual,
    )


async def run_proposal(
    operation: Callable[[JsonValue], ProposalContract],
    data: JsonValue,
    parameters: dict[str, JsonValue],
) -> dict[str, JsonValue]:
    """Reject unsupported parameters and keep scientific computation off the event loop."""
    if parameters:
        raise ValueError("Unexpected parameters")
    result = await asyncio.to_thread(operation, data)
    return _OBJECT.validate_json(result.model_dump_json())


async def forecast(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Project GDP from an admitted, hash-bound SDMX release."""
    return await run_proposal(_forecast, data, parameters)


async def monetary(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Compare monetary responses under a single approved model per invocation."""
    return await run_proposal(_monetary, data, parameters)


async def fiscal(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Evaluate one household closure without inferring an identified effect."""
    return await run_proposal(_fiscal, data, parameters)
