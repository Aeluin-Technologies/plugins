"""Exact edition selection for historical OECD STES releases."""

import csv
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from hashlib import sha256
from io import StringIO
from re import fullmatch
from types import MappingProxyType

from ..sdmx.observations import Observation, instant

_FLOW = "OECD.SDD.STES:DSD_STES_REVISIONS@DF_STES_REVISIONS(4.0)"
_HEADER = "DATAFLOW,REF_AREA,FREQ,MEASURE,UNIT_MEASURE,ACTIVITY,EDITION,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MULT,DECIMALS,BASE_PER".split(
    ","
)


class Profile(Enum):
    """Fixed series codes, decimal precision and base period in file order."""

    GDP = ("Q", "B1GQ_Q", "XDC", "_T", "0", "")
    INDUSTRY = ("M", "PRVM", "IX", "BTE", "1", "2015")


@dataclass(frozen=True, slots=True)
class Archive:
    """One capture with month-labelled editions, never backdated observations."""

    profile: Profile
    acquired_at: datetime
    payload_sha256: str
    editions: Mapping[str, tuple[Observation, ...]]

    def levels(self, edition: str) -> dict[str, float]:
        """Select normal levels from one edition only, excluding flagged breaks."""
        return {
            obs.period: float(obs.value)
            for obs in self.editions.get(edition, ())
            if obs.flag == "A" and obs.value is not None
        }


def parse_archive(payload: bytes, acquired_at: datetime) -> Archive:
    """Validate one bounded OECD 4.0 CSV, rejecting duplicate and mixed vintages per cell."""
    acquired = instant(acquired_at)
    if len(payload) > 12_000_000:
        raise ValueError("archive size limit")
    digest = sha256(payload).hexdigest()
    reader = csv.reader(
        StringIO(payload.decode("ascii"), newline=""), strict=True
    )
    if next(reader, None) != _HEADER:
        raise ValueError("unexpected STES header")
    editions: dict[str, dict[str, Observation]] = defaultdict(dict)
    profile = None
    for i, row in enumerate(reader):
        if i >= 90_000 or len(row) != len(_HEADER):
            raise ValueError("invalid STES row or count")
        (
            flow,
            geo,
            freq,
            measure,
            unit,
            activity,
            edition,
            period,
            value,
            flag,
            mult,
            decimals,
            base,
        ) = row
        current = Profile((freq, measure, unit, activity, decimals, base))
        if (
            flow != _FLOW
            or geo != "FRA"
            or mult != "0"
            or flag not in ("A", "B")
            or (profile is not None and current != profile)
        ):
            raise ValueError("unexpected STES profile")
        profile = current
        if not fullmatch(
            r"[1-9][0-9]{3}(0[1-9]|1[0-2])", edition
        ) or edition > acquired.strftime("%Y%m"):
            raise ValueError("invalid or future edition")
        if (
            period in editions[edition]
            or not fullmatch(r"[0-9]{1,15}(\.[0-9]{1,16})?", value)
            or Decimal(value) <= 0
        ):
            raise ValueError("duplicate or invalid level")
        dimensions = (
            ("geo", geo),
            ("freq", freq),
            ("measure", measure),
            ("unit", unit),
            ("activity", activity),
            ("edition", edition),
            ("unit_mult", mult),
            ("decimals", decimals),
            ("base_per", base),
        )
        obs = Observation(
            flow,
            dimensions,
            period,
            Decimal(value),
            flag,
            "",
            "",
            acquired,
            digest,
        )
        month = int(period[-1]) * 3 if freq == "Q" else int(period[-2:])
        if f"{period[:4]}{month:02}" >= edition:
            raise ValueError("premature reference period")
        editions[edition][period] = obs
    if profile is None:
        raise ValueError("empty STES archive")
    return Archive(
        profile,
        acquired,
        digest,
        MappingProxyType(
            {
                key: tuple(rows.values())
                for key, rows in sorted(editions.items())
            }
        ),
    )
