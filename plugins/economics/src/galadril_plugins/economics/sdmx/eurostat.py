"""Bounded Eurostat SDMX-CSV decoder for immutable Intake captures."""

import csv
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from re import fullmatch

from .observations import Dimensions, Key, Observation, instant
from .structure import MAX_BYTES, DataStructure

_PREFIX = ("DATAFLOW", "LAST UPDATE")
_SUFFIX = ("TIME_PERIOD", "OBS_VALUE", "OBS_FLAG", "CONF_STATUS")


@dataclass(frozen=True, slots=True)
class SeriesProfile:
    """Reviewed ordered non-geographic dimensions and geographic perimeter."""

    identifier: str
    dimensions: Dimensions
    areas: tuple[str, ...]

    def __post_init__(self) -> None:
        names = dict(self.dimensions)
        if (
            len(names) != len(self.dimensions)
            or "geo" in names
            or not {"unit", "freq"} <= names.keys()
        ):
            raise ValueError(
                "profile needs unique dimensions including frequency and unit"
            )
        if not self.areas or len(self.areas) != len(set(self.areas)):
            raise ValueError("invalid geographic selection")
        for token in (self.identifier, *names, *names.values(), *self.areas):
            if not fullmatch(r"[a-zA-Z0-9_-]{1,64}", token):
                raise ValueError("invalid SDMX code")

    @property
    def dataflow(self) -> str:
        """CSV flow identity, distinct from DSD revision."""
        return f"ESTAT:{self.identifier}(1.0)"

    @property
    def header(self) -> tuple[str, ...]:
        """Expected SDMX-CSV header in DSD order."""
        return (
            *_PREFIX,
            *(name for name, _ in self.dimensions),
            "geo",
            *_SUFFIX,
        )


PROFILES = (
    SeriesProfile(
        "NAMQ_10_GDP",
        (
            ("freq", "Q"),
            ("unit", "CLV20_MEUR"),
            ("s_adj", "SCA"),
            ("na_item", "B1GQ"),
        ),
        ("FR", "EA20", "EA21"),
    ),
    SeriesProfile(
        "PRC_HICP_MANR",
        (("freq", "M"), ("unit", "RCH_A"), ("coicop", "CP00")),
        ("FR", "EA20"),
    ),
    SeriesProfile(
        "PRC_HICP_MINR",
        (("freq", "M"), ("unit", "I25"), ("coicop18", "TOTAL")),
        ("FR", "EA20", "EA21"),
    ),
    SeriesProfile(
        "UNE_RT_M",
        (
            ("freq", "M"),
            ("s_adj", "SA"),
            ("age", "TOTAL"),
            ("unit", "PC_ACT"),
            ("sex", "T"),
        ),
        ("FR", "EA21"),
    ),
    SeriesProfile(
        "STS_INPR_M",
        (
            ("freq", "M"),
            ("indic_bt", "PRD"),
            ("nace_r2", "B-D"),
            ("s_adj", "SCA"),
            ("unit", "I21"),
        ),
        ("FR", "EA21"),
    ),
)


def _check_structure(profile: SeriesProfile, structure: DataStructure) -> None:
    fields = tuple(name for name, _ in structure.dimensions)
    attributes = tuple(name for name, _ in structure.attributes)
    if (
        structure.identifier != profile.identifier
        or fields != profile.header[2:-4]
        or attributes != _SUFFIX[-2:]
    ):
        raise ValueError("SDMX structure mismatch")


def _number(raw: str) -> Decimal | None:
    if raw in ("", ":"):
        return None
    if not fullmatch(r"-?[0-9]{1,30}(?:\.[0-9]{1,30})?", raw):
        raise ValueError("invalid SDMX decimal")
    return Decimal(raw)


def _dimensions(
    row: list[str], profile: SeriesProfile, structure: DataStructure | None
) -> Dimensions:
    if len(row) != len(profile.header) or row[0] != profile.dataflow:
        raise ValueError("unexpected dataflow or column count")
    dimensions = tuple(zip(profile.header[2:-4], row[2:-4], strict=True))
    if dimensions[:-1] != profile.dimensions or row[-5] not in profile.areas:
        raise ValueError("series outside selected profile")
    if structure is not None:
        pairs = (*dimensions, ("OBS_FLAG", row[-2]), ("CONF_STATUS", row[-1]))
        for (_, code), (_, codes) in zip(
            pairs, (*structure.dimensions, *structure.attributes), strict=True
        ):
            if code and code not in codes.codes:
                raise ValueError("code absent from SDMX enumeration")
    if row[-1] or not fullmatch("[a-z]{0,8}", row[-2]):
        raise ValueError("unsupported confidentiality or observation flag")
    return dimensions


def parse_eurostat(
    payload: bytes,
    *,
    acquired_at: datetime,
    structure: DataStructure | None = None,
    profile: SeriesProfile | None = None,
) -> tuple[Observation, ...]:
    """Decode one capture without network access or retrospective release inference.

    Supply a reviewed profile for custom flows. Supply its DSD to enforce
    codelists and bind the raw metadata digest. Raises ValueError on drift,
    duplicate series periods, malformed data or non-public status.
    """
    acquired = instant(acquired_at)
    if not 0 < len(payload) <= MAX_BYTES or b"\0" in payload:
        raise ValueError("invalid SDMX payload size or encoding")
    digest = sha256(payload).hexdigest()
    dsd_digest = structure.digest if structure else None
    reader = csv.reader(
        StringIO(payload.decode("utf-8-sig"), newline=""), strict=True
    )
    records: dict[Key, Observation] = {}
    update: str | None = None
    try:
        header = tuple(next(reader, ()))
        candidates = (profile,) if profile else PROFILES
        matches = [item for item in candidates if item.header == header]
        if len(matches) != 1:
            raise ValueError("unknown or ambiguous SDMX schema")
        selected = matches[0]
        if structure:
            _check_structure(selected, structure)
        for row in reader:
            dimensions = _dimensions(row, selected, structure)
            if update is None:
                update = row[1]
                datetime.strptime(update, "%d/%m/%y %H:%M:%S")
            if update != row[1]:
                raise ValueError("mixed dataset updates")
            obs = Observation(
                row[0],
                dimensions,
                row[-4],
                _number(row[-3]),
                row[-2],
                row[-1],
                update,
                acquired,
                digest,
                dsd_digest,
            )
            if obs.key in records or len(records) >= 50_000:
                raise ValueError("duplicate or excessive SDMX observations")
            records[obs.key] = obs
    except csv.Error as error:
        raise ValueError("malformed SDMX CSV") from error
    if not records:
        raise ValueError("empty SDMX snapshot")
    return tuple(records.values())
