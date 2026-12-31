"""Read the GDP chapter of a digest-approved European Commission archive."""

from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from re import fullmatch
from zipfile import ZipFile

from ..sdmx.observations import instant
from .domain import Area, Spring, VolumePath

_SPRINGS = {
    "b459fffdc71ae4bf402b9d10d91adf549545fc96e3b88363dc568e4e235438f3": date(
        2023, 5, 15
    ),
    "271392bda9e7b06fd41f88aeb053dc7af7bb7c00efddc775959cf0b0f2b9b039": date(
        2024, 5, 15
    ),
    "20fbc937efea13ecba148745cbef82b8b81255be7c4988d4cf4e4e65c31cc745": date(
        2025, 5, 19
    ),
    "5f8760abad2b5d9b73a0eed09267fcaddb3f9944a6155ece146398484579cb00": date(
        2026, 6, 3
    ),
}


def _path(lines: list[bytes], year: int, area: Area) -> VolumePath:
    code = f"{area}.1.1.0.0.OVGD;"
    matches = [line for line in lines if line.startswith(code.encode("ascii"))]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous real GDP")
    fields = matches[0].decode("ascii").strip().split(";")
    if len(fields) != 5 + year + 2 - 1960:
        raise ValueError("missing annual columns")
    title = fullmatch(
        "Gross domestic product at (2015|2020) reference levels",
        fields[3].strip(),
    )
    if not title or any(
        not fullmatch(r"[0-9]{1,6}(\.[0-9]{1,8})?", x) for x in fields[-6:]
    ):
        raise ValueError("invalid GDP metadata or missing volume")
    return VolumePath(
        area,
        year,
        int(title.group(1)),
        fields[4],
        tuple(Decimal(x) for x in fields[-6:]),
    )


def parse_spring(payload: bytes, acquired_at: datetime) -> Spring:
    """Verify exact archive identity before opening a single bounded member in memory."""
    acquired = instant(acquired_at)
    if len(payload) > 8_000_000:
        raise ValueError("archive size limit")
    digest = sha256(payload).hexdigest()
    listed = _SPRINGS.get(digest)
    if listed is None:
        raise ValueError("unapproved AMECO archive")
    with ZipFile(BytesIO(payload)) as archive:
        info = archive.getinfo("AMECO6.TXT")
        if info.file_size > 4_000_000:
            raise ValueError("GDP member size limit")
        lines = archive.read(info).splitlines()
        modified = date(*info.date_time[:3])
    year = listed.year
    expected = "CODE;COUNTRY;SUB-CHAPTER;TITLE;UNIT;" + "".join(
        f"{y};" for y in range(1960, year + 2)
    )
    if not lines or lines[0].strip() != expected.encode("ascii"):
        raise ValueError("unexpected annual layout")
    return Spring(
        listed,
        modified,
        acquired,
        digest,
        _path(lines, year, Area.FRANCE),
        _path(lines, year, Area.EURO_AREA_20),
    )
