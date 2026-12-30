"""Read-only projection of the BIS debt-service bulk capture, France."""

from csv import reader
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from hashlib import sha256
from io import BytesIO, StringIO
from zipfile import ZipFile

from ..sdmx import Observation
from ._france import FRANCE

ACQUIRED_AT = datetime(2026, 12, 30, 23, 12, 51, tzinfo=UTC)
_ARCHIVE = "c27090584e9d5b1345992aa6724fa578dc3515f5670e5c98ff0708c246b06d51"
_CSV = "a6432359898cf0f88b69d78063a51273f7b4461de739794e757d8aa7d8d221eb"
_ROWS = "94dbccaab5f8c2c093ddb0afea55656edcba43c85ed48f957f8ec6f1a7690373"
_QUARTERS = tuple(f"{1999 + i // 4}-Q{i % 4 + 1}" for i in range(110))


class Borrower(StrEnum):
    """WS_DSR borrower codes. Households include NPISHs."""

    HOUSEHOLDS = "H"
    FIRMS = "N"
    PRIVATE = "P"


def _observations(projection: str) -> tuple[Observation, ...]:
    if sha256(projection.encode()).hexdigest() != _ROWS:
        raise ValueError("Unexpected France WS_DSR projection")
    result: list[Observation] = []
    for borrower, line in zip(Borrower, projection.splitlines(), strict=True):
        dimensions = (
            ("freq", "Q"),
            ("geo", "FR"),
            ("DSR_BORROWERS", borrower.value),
            ("unit", "PC_INCOME"),
        )
        for period, cell in zip(_QUARTERS, line.split(","), strict=True):
            result.append(
                Observation(
                    dataflow="BIS:WS_DSR(1.0)",
                    dimensions=dimensions,
                    period=period,
                    value=Decimal(cell),
                    flag="",
                    confidentiality="",
                    source_updated="",
                    acquired_at=ACQUIRED_AT,
                    payload_sha256=_ARCHIVE,
                )
            )
    return tuple(result)


def france_dsr() -> tuple[Observation, ...]:
    """Return all captured French observations. Select by decision time before use."""
    return _observations(FRANCE)


def replay_bis(payload: bytes) -> tuple[Observation, ...]:
    """Verify the exact public ZIP before bounded, in-memory CSV decoding.

    The compiled capture identity fixes dimensions, order, decimal precision,
    member name and decompressed size. No arbitrary archive is opened.
    """
    if len(payload) != 10805 or sha256(payload).hexdigest() != _ARCHIVE:
        raise ValueError("Unrecognised BIS WS_DSR capture")
    with (
        ZipFile(BytesIO(payload)) as archive,
        archive.open("WS_DSR_csv_col.csv") as stream,
    ):
        raw = stream.read(40651)
    if sha256(raw).hexdigest() != _CSV:
        raise ValueError("BIS member digest mismatch")
    records = reader(StringIO(raw.decode()), strict=True)
    header = next(records)
    if tuple(header[10:]) != _QUARTERS:
        raise ValueError("WS_DSR period mismatch")
    rows = {
        Borrower(row[4]): ",".join(row[10:])
        for row in records
        if row[2] == "FR" and row[0] == "Q"
    }
    return _observations("\n".join(rows[b] for b in Borrower))
