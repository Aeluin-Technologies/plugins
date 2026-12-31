"""Decode selected nominal ECB end-of-period stocks from SDMX csvdata."""

import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from re import fullmatch

from ..sdmx import Observation
from ..sdmx.observations import Dimensions, Key, instant
from ..sdmx.structure import MAX_BYTES
from .distribution import household_key

_DWA = tuple(
    """KEY FREQ REF_AREA REF_SECTOR ACCOUNT_ENTRY STO INSTR_ASSET DWA_GRP
UNIT_MEASURE VALUATION TRANSFORMATION TIME_PERIOD OBS_VALUE OBS_STATUS CONF_STATUS
PRE_BREAK_VALUE COMMENT_OBS TIME_FORMAT COMMENT_TS COMPILING_ORG DATA_COMP DECIMALS
DISS_ORG TIME_PER_COLLECT TITLE TITLE_COMPL UNIT_MULT""".split()
)
_BSI = tuple(
    """KEY FREQ REF_AREA ADJUSTMENT BS_REP_SECTOR BS_ITEM MATURITY_ORIG
DATA_TYPE COUNT_AREA BS_COUNT_SECTOR CURRENCY_TRANS BS_SUFFIX TIME_PERIOD OBS_VALUE
OBS_STATUS OBS_CONF OBS_PRE_BREAK OBS_COM TIME_FORMAT BREAKS COLLECTION COMPILING_ORG
DISS_ORG DOM_SER_IDS PUBL_ECB PUBL_MU PUBL_PUBLIC UNIT_INDEX_BASE COMPILATION DECIMALS
NAT_TITLE SOURCE_AGENCY TITLE TITLE_COMPL UNIT UNIT_MULT""".split()
)
_BSI_SERIES = (
    "BSI.M.U2.Y.V.M30.X.1.U2.2300.Z01.E",
    "BSI.M.U2.N.A.A20.A.1.U2.2250.Z01.E",
)
type _Row = dict[str, str]


def _wealth(row: _Row, shares: bool) -> Dimensions:
    key = household_key(row["REF_AREA"], row["DWA_GRP"], shares=shares)
    if tuple(row[k] for k in _DWA[1:11]) != tuple(code for _, code in key[:-1]):
        raise ValueError("DWA dimension mismatch")
    if (
        row["CONF_STATUS"] != "F"
        or row["TIME_FORMAT"] != "P3M"
        or row["TIME_PER_COLLECT"] != "E"
    ):
        raise ValueError("expected public DWA closing levels")
    return key


def _monetary(row: _Row) -> Dimensions:
    if row["KEY"] not in _BSI_SERIES or row["UNIT"] != "EUR":
        raise ValueError("unexpected BSI monetary stock")
    if (
        row["OBS_CONF"] != "F"
        or row["TIME_FORMAT"] != "P1M"
        or row["COLLECTION"] != "E"
    ):
        raise ValueError("expected public BSI closing levels")
    return (
        ("freq", row["FREQ"]),
        ("geo", row["REF_AREA"]),
        ("s_adj", row["ADJUSTMENT"]),
        *((k.lower(), row[k]) for k in _BSI[4:12]),
        ("unit", row["UNIT"]),
        ("unit_mult", row["UNIT_MULT"]),
    )


def _observation(
    row: _Row,
    header: tuple[str, ...],
    digest: str,
    acquired: datetime,
    shares: bool,
) -> Observation:
    wealth = header == _DWA
    flow = "DWA" if wealth else "BSI"
    source_codes = tuple(
        row[k] for k in header[1 : header.index("TIME_PERIOD")]
    )
    if row["KEY"] != ".".join((flow, *source_codes)) or any(
        "." in code or not code for code in source_codes
    ):
        raise ValueError("inconsistent ECB key")
    if row["UNIT_MULT"] != ("0" if shares else "6") or row[
        "OBS_STATUS"
    ] not in ("A", "P", "E"):
        raise ValueError("unsupported ECB unit or status")
    dimensions = _wealth(row, shares) if wealth else _monetary(row)
    if not fullmatch(r"-?[0-9]{1,16}(?:\.[0-9]{1,16})?", row["OBS_VALUE"]):
        raise ValueError("absent or invalid ECB stock")
    value = Decimal(row["OBS_VALUE"])
    if not wealth and value <= 0:
        raise ValueError("nonpositive monetary stock")
    return Observation(
        "ECB:" + flow,
        dimensions,
        row["TIME_PERIOD"],
        value,
        row["OBS_STATUS"],
        "F",
        "",
        acquired,
        digest,
    )


def parse_ecb_stocks(
    payload: bytes, *, acquired_at: datetime
) -> tuple[Observation, ...]:
    """Decode a single DWA or BSI snapshot using the shared SDMX capture clock.

    Preserve the payload separately for titles and notes. No provider vintage,
    publication time or revision can be recovered from these snapshot fields.
    Raise ValueError on schema drift, duplicate periods or unsupported series.
    """
    return _parse(payload, acquired_at, shares=False)


def parse_ecb_shares(
    payload: bytes, *, acquired_at: datetime
) -> tuple[Observation, ...]:
    """Decode ECB DWA percentage observations without inferring them from levels."""
    return _parse(payload, acquired_at, shares=True)


def _parse(
    payload: bytes, acquired_at: datetime, *, shares: bool
) -> tuple[Observation, ...]:
    acquired = instant(acquired_at)
    if not 0 < len(payload) <= MAX_BYTES or b"\x00" in payload:
        raise ValueError("invalid ECB snapshot")
    records: dict[Key, Observation] = {}
    digest = sha256(payload).hexdigest()
    reader = csv.reader(
        StringIO(payload.decode("utf-8-sig"), newline=""), strict=True
    )
    try:
        header = tuple(next(reader, ()))
        if header not in ((_DWA,) if shares else (_DWA, _BSI)):
            raise ValueError("unsupported ECB schema")
        for fields in reader:
            row = dict(zip(header, fields, strict=True))
            item = _observation(row, header, digest, acquired, shares)
            if item.key in records or len(records) >= 50_000:
                raise ValueError(
                    "duplicate or excessive ECB stock observations"
                )
            records[item.key] = item
    except csv.Error as error:
        raise ValueError("invalid ECB CSV") from error
    if not records:
        raise ValueError("empty ECB data")
    return tuple(records.values())
