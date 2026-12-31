"""Offline replay of a digest-pinned Eurostat JSON-stat 2.0 capture."""

from hashlib import sha256
from math import fsum

from pydantic import BaseModel, ConfigDict

from .production import InputOutput

FIGARO_SHA256 = (
    "283d2922dd003f749dad215159ddc8149b3c2713761370e0d3f67821499ce47b"
)


class _Category(BaseModel):
    index: dict[str, int]


class _Dimension(BaseModel):
    category: _Category


class _Capture(BaseModel):
    model_config = ConfigDict(strict=True)
    dimension: dict[str, _Dimension]
    value: dict[str, float]


def replay_figaro(payload: bytes) -> InputOutput:
    """Rebuild the France 2023 section table from the original pinned bytes.

    Reject substitutions before decoding. The digest fixes dimensions, order,
    absence of flags, reference period, units, population and data revision.
    """
    if len(payload) != 2891320 or sha256(payload).hexdigest() != FIGARO_SHA256:
        raise ValueError("Unrecognised FIGARO release")
    source = _Capture.model_validate_json(payload)
    france = source.dimension["c_dest"].category.index["FR"]
    industries = source.dimension["ind_ava"].category.index
    sections = tuple("ABCDEFGHIJKLMNOPQRSTU")
    groups = tuple(
        tuple(
            i
            for code, i in industries.items()
            if i < 64 and code.startswith(section)
        )
        for section in sections
    )

    def cell(i: int, j: int, k: int) -> float:
        return source.value[str((j * 70 + i) * 50 + k)]

    gross = tuple(
        fsum(cell(i, j, k) for i in group for j in range(69) for k in range(50))
        for group in groups
    )
    flows = tuple(
        tuple(
            fsum(cell(i, j, france) for i in suppliers for j in users)
            for users in groups
        )
        for suppliers in groups
    )
    if gross[-1] != 0 or any(flows[-1]) or any(row[-1] for row in flows):
        raise ValueError("Cannot drop active extraterritorial sector")
    return InputOutput(
        sections[:-1], tuple(row[:-1] for row in flows[:-1]), gross[:-1]
    )
