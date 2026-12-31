"""Research replay of the IMF October 2026 WEO DataMapper projection."""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, localcontext
from hashlib import sha256

from pydantic import AliasPath, BaseModel, ConfigDict, Field

from ..sdmx import Observation, as_of

WEO_ACQUIRED_AT = datetime(2026, 12, 30, 23, 14, 50, 659296, tzinfo=UTC)
_DIGEST = "5200170b0f19f025e4e0a4e7685d8d5182e11068bff6ef4c92aea400739f0148"
_YEARS = tuple(str(y) for y in range(2027, 2032))


class _France(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, hide_input_in_errors=True, allow_inf_nan=False
    )
    rates: dict[str, Decimal] = Field(
        validation_alias=AliasPath("values", "NGDP_RPCH", "FRA"),
        min_length=52,
        max_length=52,
    )


@dataclass(frozen=True, slots=True)
class Outlook:
    """Five institutional projections and a derived volume index, 2026 = 100."""

    forecasts: tuple[Observation, ...]
    real_gdp_index: tuple[Decimal, ...]


def growth_index(annual_pct: tuple[Decimal, ...]) -> tuple[Decimal, ...]:
    """Chain five annual percentage changes, excluding the initial base."""
    if len(annual_pct) != 5:
        raise ValueError("Expected five consecutive annual rates")
    levels: list[Decimal] = []
    level = Decimal(100)
    with localcontext() as context:
        context.prec = 34
        for rate in annual_pct:
            if not rate.is_finite() or not -100 < rate <= 100:
                raise ValueError("Growth outside projection envelope")
            level *= 1 + rate / 100
            levels.append(level)
    return tuple(levels)


def replay_weo(payload: bytes, cutoff: datetime) -> Outlook:
    """Resolve future French rates only from the reviewed IMF response.

    The clock selects this local research capture. No data are downloaded
    or independently licensed by invoking this function.
    """
    if len(payload) != 121784 or sha256(payload).hexdigest() != _DIGEST:
        raise ValueError("Unrecognised IMF DataMapper WEO payload")
    rates = _France.model_validate_json(payload).rates
    if not all(year in rates for year in _YEARS):
        raise ValueError("Incomplete WEO France projection")
    observations = tuple(
        Observation(
            dataflow="IMF.RES:WEO",
            dimensions=(
                ("freq", "A"),
                ("geo", "FRA"),
                ("indicator", "NGDP_RPCH"),
                ("unit", "PC_CHANGE"),
                ("status", "projection"),
            ),
            period=year,
            value=rates[year],
            flag="",
            confidentiality="",
            source_updated="",
            acquired_at=WEO_ACQUIRED_AT,
            payload_sha256=_DIGEST,
        )
        for year in _YEARS
    )
    eligible = as_of(observations, cutoff)
    if len(eligible) != 5:
        raise ValueError("IMF WEO capture unavailable at cutoff")
    return Outlook(
        eligible,
        growth_index(tuple(o.value for o in eligible if o.value is not None)),
    )
