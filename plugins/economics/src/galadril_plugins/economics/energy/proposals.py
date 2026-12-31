"""Compare paired quarterly production and import-price observations."""

from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, JsonValue, TypeAdapter

from ..handlers import Clock, Digest, ProposalContract, run_proposal
from ..sdmx.observations import instant, validate_period
from .composition import ImportedEnergy, case

type _Level = Annotated[float, Field(ge=-100, le=100, allow_inf_nan=False)]
type _Quarter = Annotated[str, Field(pattern=r"^[1-9][0-9]{3}-Q[1-4]$")]
type _Table = Annotated[
    tuple[tuple[_Quarter, _Level, _Level], ...],
    Field(min_length=13, max_length=512),
]
_ROWS = TypeAdapter(_Table, config=ConfigDict(hide_input_in_errors=True))


class _Provenance(ProposalContract):
    model_artifact_sha256: Digest
    contributor: Digest
    sha256: Digest
    acquired_at: Clock
    as_of: Clock
    train: int = Field(ge=12, le=511)


class _Capture(_Provenance):
    snapshot: str = Field(min_length=1, max_length=131072)


class _Scores(ProposalContract):
    bias: float
    rmse: float = Field(ge=0)
    mae: float = Field(ge=0)
    crps: float = Field(ge=0)
    coverage90: float = Field(ge=0, le=1)


class ComparisonProposal(_Provenance):
    """Uncompiled GOL input digests and scores for one supplied snapshot."""

    evidence: Literal["single_snapshot_holdout"]
    unit: Literal["log_real_gross_output"]
    origin: _Quarter
    holdout: int = Field(ge=1, le=500)
    baseline_sha256: Digest
    candidate_sha256: Digest
    baseline: _Scores
    candidate: _Scores
    persistence: _Scores
    energy_share: float = Field(gt=0, lt=1)


def _table(capture: _Capture) -> _Table:
    raw = capture.snapshot.encode()
    if sha256(raw).hexdigest() != capture.sha256:
        raise ValueError("Quarterly snapshot identity mismatch")
    acquired = instant(datetime.fromisoformat(capture.acquired_at))
    if acquired > instant(datetime.fromisoformat(capture.as_of)):
        raise ValueError("Snapshot unavailable at comparison cutoff")
    rows = _ROWS.validate_json(raw, strict=True)
    previous: int | None = None
    for period, _, _ in rows:
        validate_period("Q", period)
        quarter = int(period[:4]) * 4 + int(period[-1]) - 1
        if previous is not None and quarter != previous + 1:
            raise ValueError("Noncontiguous gross production or price series")
        if quarter >= acquired.year * 4 + (acquired.month - 1) // 3:
            raise ValueError("Unfinished observation quarter")
        previous = quarter
    return rows


def _compare(data: JsonValue) -> ComparisonProposal:
    capture = _Capture.model_validate(data)
    rows = _table(capture)
    study = case(
        tuple(row[1] for row in rows),
        ImportedEnergy(tuple(row[2] for row in rows), capture.contributor),
        capture.train,
        capture.model_artifact_sha256,
        capture.sha256,
    )
    result = study.comparison
    return ComparisonProposal(
        model_artifact_sha256=capture.model_artifact_sha256,
        contributor=capture.contributor,
        sha256=capture.sha256,
        acquired_at=capture.acquired_at,
        as_of=capture.as_of,
        train=capture.train,
        evidence="single_snapshot_holdout",
        unit="log_real_gross_output",
        origin=rows[capture.train - 1][0],
        holdout=len(rows) - capture.train,
        baseline_sha256=sha256(study.baseline).hexdigest(),
        candidate_sha256=sha256(study.candidate).hexdigest(),
        baseline=_Scores.model_validate(
            result.baseline.score, from_attributes=True
        ),
        candidate=_Scores.model_validate(
            result.candidate.score, from_attributes=True
        ),
        persistence=_Scores.model_validate(
            result.persistence, from_attributes=True
        ),
        energy_share=result.candidate.model.eta,
    )


async def compare(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Estimate a structural replacement without granting publication or compilation."""
    return await run_proposal(_compare, data, parameters)
