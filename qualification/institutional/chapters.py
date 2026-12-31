"""Pinned annual national accounts in Commission spring editions."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from re import fullmatch
from zipfile import ZipFile

DATES = tuple(
    map(
        date.fromisoformat,
        (
            "2019-05-07",
            "2020-05-06",
            "2021-05-12",
            "2022-05-16",
            "2023-05-15",
            "2024-05-15",
            "2025-05-19",
            "2026-06-03",
        ),
    )
)
BASE = 1995


class Area(StrEnum):
    """Annual GDP territories with fixed series codes."""

    FRANCE = "FRA"
    GERMANY = "DEU"
    EURO = "EA20"


_UNITS = {
    Area.FRANCE: "Mrd EURO-FRF",
    Area.GERMANY: "Mrd EURO-DEM",
    Area.EURO: "Mrd ECU/EUR, Weighted mean of t/t-1 national growth rates (weights: t-1 current prices in ECU/EUR)",
}

type Levels = tuple[Decimal, ...]


@dataclass(frozen=True, slots=True)
class Chapter:
    """One spring cross section with contiguous annual levels through year + 1."""

    listed: date
    modified: date
    rows: tuple[tuple[Area, Levels], ...]

    def __post_init__(self) -> None:
        if len(dict(self.rows)) != len(self.rows):
            raise ValueError("ambiguous territory")
        for _, values in self.rows:
            if len(values) != self.listed.year - BASE + 2 or any(
                not x.is_finite() or not 1 <= x <= 100000 for x in values
            ):
                raise ValueError("invalid annual history")

    def levels(self, area: Area) -> Levels:
        """Return the requested series or decline an incompatible geography."""
        values = dict(self.rows).get(area)
        if values is None:
            raise ValueError("missing territory")
        return values

    def growth(self, area: Area, target: int) -> float:
        """Get a growth observation strictly inside the requested edition."""
        if not BASE < target <= self.listed.year + 1:
            raise ValueError("outside release")
        values = self.levels(area)
        i = target - BASE
        return change(values[i], values[i - 1])


def change(level: Decimal, prior: Decimal) -> float:
    """Compute an annual change in percent from same-basis levels."""
    return float(100 * (level / prior - 1))


def _levels(lines: list[bytes], area: Area, year: int) -> Levels:
    prefix = f"{area}.1.1.0.0.OVGD;".encode("ascii")
    matches = [line for line in lines if line.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError("missing or duplicate GDP series")
    columns = matches[0].decode("ascii").strip().split(";")
    if (
        len(columns) != 5 + year + 2 - 1960
        or columns[4] != _UNITS[area]
        or not fullmatch(
            "Gross domestic product at (2010|2015|2020) reference levels",
            columns[3].strip(),
        )
    ):
        raise ValueError("unexpected volume basis or profile")
    cells = columns[5 + BASE - 1960 :]
    if any(not fullmatch(r"[0-9]{1,6}(\.[0-9]{1,8})?", x) for x in cells):
        raise ValueError("missing annual volume")
    return tuple(map(Decimal, cells))


def _member(payload: bytes, name: str, limit: int) -> tuple[date, bytes]:
    with ZipFile(BytesIO(payload)) as archive:
        info = archive.getinfo(name)
        if info.file_size > limit:
            raise ValueError("oversized member")
        return date(*info.date_time[:3]), archive.read(info)


def parse(payload: bytes, listed: date) -> Chapter:
    """Check a registered spring archive before reading its bounded GDP member."""
    pins = (
        Path(__file__)
        .with_name("sources.sha256")
        .read_text(encoding="ascii")
        .splitlines()
    )
    if (
        listed not in DATES
        or len(payload) > 13000000
        or f"{sha256(payload).hexdigest()}  {listed.year}.zip" not in pins
    ):
        raise ValueError("unapproved archive")
    if listed.year == 2022:
        _, payload = _member(payload, "ameco6.zip", 1000000)
    modified, table = _member(payload, "AMECO6.TXT", 4000000)
    lines = table.splitlines()
    header = "CODE;COUNTRY;SUB-CHAPTER;TITLE;UNIT;" + "".join(
        f"{y};" for y in range(1960, listed.year + 2)
    )
    if not lines or lines[0].strip() != header.encode("ascii"):
        raise ValueError("unexpected time columns")
    areas = (Area.FRANCE, Area.GERMANY) if listed.year < 2023 else tuple(Area)
    return Chapter(
        listed,
        modified,
        tuple((a, _levels(lines, a, listed.year)) for a in areas),
    )


def load(root: Path) -> dict[int, Chapter]:
    """Read the fixed panel and never substitute an archive for a missing year."""
    result: dict[int, Chapter] = {}
    for release in DATES:
        with (root / f"{release.year}.zip").open("rb") as stream:
            result[release.year] = parse(stream.read(13000001), release)
    return result
