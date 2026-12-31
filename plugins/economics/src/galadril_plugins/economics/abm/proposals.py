"""Project a bounded GOL behavior into a simulation request, without effects."""

from typing import Annotated, Literal, Self

from galadril_plugin_sdk.instances import InstanceProposal
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    TypeAdapter,
    model_validator,
)

from .scenarios import Simulation

_RECORD = TypeAdapter(dict[str, JsonValue])
type _Strength = Annotated[
    str,
    Field(
        min_length=1,
        max_length=4,
        pattern=r"^([1-9][0-9]{0,2}|[1-4][0-9]{3}|5000)$",
    ),
]


class _Closed(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", strict=True, hide_input_in_errors=True
    )


class _Body[T: BaseModel](_Closed):
    fields: T


class _RuleFields(_Closed):
    response_bps: _Strength


class RuleProposal(_Closed):
    """Proposed sensitivity cap for the fixed prudential investment rule."""

    symbol: Literal["AdaptiveRule"]
    body: _Body[_RuleFields]


class _ScenarioFields(_Closed):
    country: Literal["FR", "IT"]
    denominator: Literal["10000", "1000", "100", "10", "1"]
    seed: str = Field(
        min_length=1, max_length=10, pattern=r"^(0|[1-9][0-9]{0,9})$"
    )
    quarters: str = Field(
        min_length=1, max_length=2, pattern=r"^([1-9]|1[012])$"
    )
    rate_shock_bps: str = Field(
        min_length=1, max_length=4, pattern=r"^(0|-?([1-9][0-9]?|100))$"
    )
    response_bps: str = Field(
        min_length=1,
        max_length=4,
        pattern=r"^(0|[1-9][0-9]{0,2}|[1-4][0-9]{3}|5000)$",
    )


class ScenarioProposal(_Closed):
    """Closed fields for an unexecuted national run."""

    symbol: Literal["SimulationRun"]
    body: _Body[_ScenarioFields]

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        """Apply the same value limits to received and generated proposals."""
        _ = self.simulation()
        return self

    def simulation(self) -> Simulation:
        """Decode canonical decimal GOL fields, enforcing the native bounds."""
        f = self.body.fields
        return Simulation(
            f.country,
            int(f.denominator),
            int(f.seed),
            int(f.quarters),
            int(f.response_bps),
            int(f.rate_shock_bps),
        )


class _RuleInput(_Closed):
    response_bps: int = Field(ge=1, le=5000)


class _ScenarioInput(_Closed):
    country: Literal["FR", "IT"]
    denominator: int
    seed: int
    quarters: int
    rate_shock_bps: int
    contribution: RuleProposal | None = None


def _record(result: ScenarioProposal | RuleProposal) -> dict[str, JsonValue]:
    instance = InstanceProposal.model_validate_json(result.model_dump_json())
    return _RECORD.validate_json(
        instance.model_dump_json(exclude_defaults=True)
    )


async def rule(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Accept an investment cap, never code, routing, scope or an artifact."""
    if parameters:
        raise ValueError("rule requires an isolated projection")
    request = _RuleInput.model_validate(data)
    fields = _RuleFields(response_bps=str(request.response_bps))
    return _record(
        RuleProposal(
            symbol="AdaptiveRule", body=_Body[_RuleFields](fields=fields)
        )
    )


async def scenario(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Apply the projected rule to an untreated national simulation request."""
    if parameters:
        raise ValueError("scenario requires an isolated projection")
    request = _ScenarioInput.model_validate(data)
    contribution = request.contribution
    fields = _ScenarioFields.model_validate(
        {
            "country": request.country,
            "denominator": str(request.denominator),
            "seed": str(request.seed),
            "quarters": str(request.quarters),
            "rate_shock_bps": str(request.rate_shock_bps),
            "response_bps": contribution.body.fields.response_bps
            if contribution
            else "0",
        }
    )
    result = ScenarioProposal(
        symbol="SimulationRun", body=_Body[_ScenarioFields](fields=fields)
    )
    return _record(result)
