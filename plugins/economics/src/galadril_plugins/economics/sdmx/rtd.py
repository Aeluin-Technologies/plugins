"""Replay ECB experimental real-time database SDMX history, including withdrawals."""

import csv
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from re import fullmatch

from .observations import instant, validate_period

_COLUMNS = tuple(
    """KEY FREQ REF_AREA ADJUSTMENT RT_ECON_CONCEPT RT_DENOM TIME_PERIOD
OBS_VALUE OBS_STATUS OBS_CONF OBS_PRE_BREAK OBS_COM TIME_FORMAT COLLECTION
COMPILING_ORG DISS_ORG DOM_SER_IDS PUBL_MU PUBL_PUBLIC UNIT_INDEX_BASE
UNIT_PRICE_BASE AGG_EQUN COMPILATION COVERAGE DECIMALS SOURCE_AGENCY
SOURCE_DETAIL TITLE TITLE_COMPL UNIT UNIT_MULT ACTION VALID_FROM VALID_TO""".split()
)
_UNITS = {
    "RTD.Q.S0.S.G_GDPM_TO_C.E": ("P3M", "EUR", "6", ""),
    "RTD.M.S0.Y.I_XCONS.X": ("P1M", "IX", "0", "2021=100"),
}


@dataclass(frozen=True, slots=True)
class RtdChange:
    """One exact archival change. Absence of a value means withdrawal."""

    effective: datetime
    value: Decimal | None
    status: str


@dataclass(frozen=True, slots=True)
class RtdSeries:
    """Single-key archive indexed by reference period and provider validity."""

    key: str
    payload_sha256: str
    histories: tuple[tuple[str, tuple[RtdChange, ...]], ...]
    acquired_at: datetime | None

    def first_release(self, period: str) -> datetime:
        """Return first RTD visibility or raise KeyError for an absent period."""
        for name, changes in self.histories:
            if name == period:
                return changes[0].effective
        raise KeyError(period)

    def as_of(self, cutoff: datetime) -> dict[str, float]:
        """Replay provider history, irrespective of local archive download date."""
        when = instant(cutoff)
        result: dict[str, float] = {}
        for period, changes in self.histories:
            index = bisect_right(
                changes, when, key=lambda change: change.effective
            )
            if index:
                value = changes[index - 1].value
                if value is not None:
                    result[period] = float(value)
        return result


def _timestamp(value: str) -> datetime:
    if not fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value
    ):
        raise ValueError("invalid RTD UTC timestamp")
    return datetime.fromisoformat(value)


def _change(row: list[str]) -> RtdChange:
    action, start, end = row[-3:]
    if action == "Delete" and not start and not any(row[7:-3]):
        return RtdChange(_timestamp(end), None, "")
    if action != "Replace" or end or row[8] not in ("A", "E") or row[9] != "F":
        raise ValueError("unsupported RTD change or confidentiality")
    if (row[12], row[29], row[30], row[19]) != _UNITS[row[0]]:
        raise ValueError("RTD unit drift")
    if not fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,20})?", row[7]):
        raise ValueError("invalid RTD decimal")
    value = Decimal(row[7])
    if value <= 0:
        raise ValueError("nonpositive RTD level")
    return RtdChange(_timestamp(start), value, row[8])


def _history(changes: list[RtdChange]) -> tuple[RtdChange, ...]:
    changes.sort(key=lambda change: change.effective)
    previous: RtdChange | None = None
    for change in changes:
        if previous is not None and previous.effective == change.effective:
            raise ValueError("ambiguous RTD revision")
        if change.value is None and (
            previous is None or previous.value is None
        ):
            raise ValueError("orphan RTD withdrawal")
        previous = change
    return tuple(changes)


def parse_rtd(
    payload: bytes, *, acquired_at: datetime | None = None
) -> RtdSeries:
    """Read one bounded, complete ECB csvdata history for GDP or production.

    Archive download time is provenance only. Rely exclusively on the RTD
    clock for retrospective simulation. Reject changes with ambiguous times.
    """
    if not 0 < len(payload) <= 16 * 1024 * 1024 or b"\x00" in payload:
        raise ValueError("invalid RTD payload")
    rows = csv.reader(
        StringIO(payload.decode("utf-8-sig"), newline=""), strict=True
    )
    records: dict[str, list[RtdChange]] = {}
    key = ""
    try:
        if tuple(next(rows, ())) != _COLUMNS:
            raise ValueError("unexpected RTD columns")
        for number, row in enumerate(rows, 1):
            if number > 50_000 or len(row) != len(_COLUMNS):
                raise ValueError("invalid RTD dimensions")
            if not key:
                key = row[0]
            if (
                key not in _UNITS
                or key != row[0]
                or key != "RTD." + ".".join(row[1:6])
            ):
                raise ValueError("unsupported or mixed RTD series")
            validate_period(row[1], row[6])
            records.setdefault(row[6], []).append(_change(row))
    except csv.Error as error:
        raise ValueError("malformed RTD CSV") from error
    if not records:
        raise ValueError("empty RTD history")
    return RtdSeries(
        key,
        sha256(payload).hexdigest(),
        tuple(
            (period, _history(records[period])) for period in sorted(records)
        ),
        instant(acquired_at) if acquired_at else None,
    )
