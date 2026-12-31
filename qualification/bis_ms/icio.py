"""BIS-MS France and fixed-membership euro area ICIO 2025 edition audit."""

import csv
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from io import TextIOWrapper
from pathlib import Path
from typing import BinaryIO

from replication import Cells, Vector, ces_checks, normalize, oecd_bridge

_DIGEST = "bde8e38f8f6308e609d1cc495657d4d9eb32d2b3556ee626980049bbddf51fbe"
_EA = frozenset(
    "AUT BEL CYP DEU EST ESP FIN FRA GRC HRV IRL ITA LTU LUX LVA MLT NLD PRT SVN SVK".split()
)
_SCALE = 10_000
_USES = ("Consumption", "Investment", "Government_Demand")


def checked_table(stream: BinaryIO) -> None:
    """Verify the bounded ICIO stream before reading table values."""
    checksum = sha256()
    remaining = 92_574_553
    while remaining:
        block = stream.read(min(remaining, 1 << 20))
        if not block:
            raise ValueError("Incomplete ICIO data")
        checksum.update(block)
        remaining -= len(block)
    if stream.read(1) or checksum.hexdigest() != _DIGEST:
        raise ValueError("Unexpected ICIO data")
    stream.seek(0)


def units(text: str) -> int:
    """Represent only finite four-place source amounts in ten-thousandths."""
    value = float(text)
    if not -1e9 < value < 1e9:
        raise ValueError("Invalid ICIO magnitude")
    scaled = round(value * _SCALE)
    if scaled / _SCALE != value:
        raise ValueError("Unexpected ICIO precision")
    return scaled


def split_code(code: str) -> tuple[str, str]:
    """Preserve OECD industry codes with embedded underscores."""
    area, _, sector = code.partition("_")
    if len(area) != 3 or not sector:
        raise ValueError("Invalid country and industry code")
    return area, sector


@dataclass(frozen=True, slots=True)
class Region:
    """Calibrated source totals and shares. Origins are France, other EA and outside EA."""

    intermediate_by_origin: tuple[float, ...]
    gross_output: float
    value_added: float
    tax: float
    final_totals: tuple[float, ...]
    spending_shares: Vector
    manufacturing_va_share: float
    imputed_labor_share: float
    closure: float
    cost: float
    expenditure_error: float
    derivative_error: float


@dataclass(frozen=True, slots=True)
class _Column:
    index: int
    buyer: int
    france: bool


def _columns(
    header: list[str], mapping: Cells, groups: tuple[str, ...]
) -> list[_Column]:
    if (
        len(header) != 4738
        or len(set(header)) != len(header)
        or header[0] != "V1"
        or header[-1] != "OUT"
    ):
        raise ValueError("Unexpected ICIO header")
    codes = {mapping[f"A{i}"]: mapping.get(f"B{i}", "") for i in range(2, 58)}
    names = groups + _USES
    result: list[_Column] = []
    for country in sorted(_EA):
        selected = {
            split_code(key)[1]: i
            for i, key in enumerate(header)
            if key.startswith(country + "_")
        }
        if selected.keys() != codes.keys():
            raise ValueError("Missing sector or use")
        for code, i in selected.items():
            label = codes[code]
            if code not in ("INVNT", "DPABR"):
                result.append(_Column(i, names.index(label), country == "FRA"))
    return result


@dataclass(slots=True)
class _RegionTotals:
    matrix: list[list[int]]
    origins: list[int]
    direct: list[int]


def _empty() -> _RegionTotals:
    return _RegionTotals([[0] * 21 for _ in range(21)], [0] * 3, [0] * 21)


def _fill(
    reader: Iterator[list[str]],
    rows: Cells,
    columns: Cells,
    groups: tuple[str, ...],
) -> tuple[_RegionTotals, _RegionTotals, float]:
    header = next(reader)
    selected = _columns(header, columns, groups)
    sellers = {rows[f"A{i}"]: groups.index(rows[f"B{i}"]) for i in range(2, 52)}
    france, area = _empty(), _empty()
    totals = [0] * len(selected)
    # This control bypasses the BIS crosswalk, grouping and numeric converter.
    french = tuple(i for i in range(1, 4251) if header[i].startswith("FRA_"))
    factories = tuple(i for i in french if header[i].startswith("FRA_C"))
    if len(french) != 50 or len(factories) != 19:
        raise ValueError("Unexpected French coverage")
    direct = Decimal(0)
    manufacturing = Decimal(0)
    primary = Decimal(0)
    for row_index, key in enumerate((*header[1:4251], "TLS", "VA", "OUT")):
        row = next(reader)
        if len(row) != len(header) or row[0] != key:
            raise ValueError("ICIO row and column axes disagree")
        if row_index < 4250:
            direct += sum(Decimal(row[i]) for i in french)
            manufacturing += sum(Decimal(row[i]) for i in factories)
            source, sector = split_code(key)
            seller = sellers[sector]
            origin = 0 if source == "FRA" else 1 if source in _EA else 2
        else:
            if key == "VA":
                primary = sum((Decimal(row[i]) for i in factories), Decimal(0))
            seller = 18 + row_index - 4250
            origin = 0
        for position, col in enumerate(selected):
            if seller >= 18 and col.buyer >= 18:
                continue
            amount = units(row[col.index])
            if col.buyer < 18:
                totals[position] += -amount if seller == 20 else amount
            area.matrix[seller][col.buyer] += amount
            if col.france:
                france.matrix[seller][col.buyer] += amount
            if seller < 18:
                area.direct[col.buyer] += amount
                if col.france:
                    france.direct[col.buyer] += amount
                if col.buyer < 18:
                    area.origins[origin] += amount
                    if col.france:
                        france.origins[origin] += amount
    if next(reader, None) is not None:
        raise ValueError("Unrecognized ICIO rows")
    factory = groups.index("Manufacturing")
    if (
        direct * _SCALE != sum(france.origins)
        or manufacturing * _SCALE != france.direct[factory]
        or primary * _SCALE != france.matrix[19][factory]
    ):
        raise ValueError("French raw sector comparison failed")
    residual = max(map(abs, totals)) / _SCALE
    if residual > 0.21265:
        raise ValueError(f"Outside rounding allowance {residual}")
    return france, area, residual


def _calibrate(
    data: _RegionTotals, groups: tuple[str, ...], ratios: dict[str, float]
) -> Region:
    totals = data.matrix
    sums = [sum(row[j] for row in totals[:18]) for j in range(21)]
    if sums != data.direct or sum(sums[:18]) != sum(data.origins):
        raise ValueError("Grouped ICIO flows do not reconcile")
    baskets: dict[str, Vector] = {}
    checks: list[Vector] = []
    labor = 0.0
    manufacturing = 0.0
    for j, group in enumerate(groups):
        inputs = tuple(row[j] + _SCALE for row in totals[:18])
        baskets[group] = normalize(inputs)
        primary = totals[19][j]
        labor += primary * ratios[group]
        checks.append((ratios[group], 1 - ratios[group]))
        production = normalize((primary, sum(inputs)))
        checks.append(production)
        if group == "Manufacturing":
            manufacturing = production[0]
    final: list[int] = []
    for j, name in enumerate(_USES, 18):
        uses = tuple(row[j] + 100 * _SCALE for row in totals[:18])
        baskets[name] = normalize(uses)
        final.append(sum(uses))
    shares = normalize(tuple(final))
    closure = max(abs(1 - sum(w)) for w in (*checks, *baskets.values(), shares))
    if closure > 1e-12:
        raise ValueError("Weight normalization failed")
    return Region(
        tuple(x / _SCALE for x in data.origins),
        sum(totals[20]) / _SCALE,
        sum(totals[19]) / _SCALE,
        sum(totals[18]) / _SCALE,
        tuple(x / _SCALE for x in final),
        shares,
        manufacturing,
        labor / sum(totals[19]),
        closure,
        *ces_checks(baskets, groups),
    )


def compare(
    icio: Path, use: Path, mapping: Path
) -> tuple[Region, Region, float]:
    """Audit the shared source once, yielding France, EA20 and the worst column discrepancy."""
    with use.open("rb") as bea, mapping.open("rb") as crosswalk:
        rows, columns, ratios = oecd_bridge(
            bea.read(55986), crosswalk.read(91674)
        )
    groups = tuple(dict.fromkeys(rows[f"B{i}"] for i in range(2, 52)))
    if len(groups) != 18 or not set(groups) <= ratios.keys():
        raise ValueError("Unmatched production sectors")
    with icio.open("rb") as stream:
        checked_table(stream)
        with TextIOWrapper(stream, encoding="ascii", newline="") as text:
            france, area, residual = _fill(
                csv.reader(text), rows, columns, groups
            )
    return (
        _calibrate(france, groups, ratios),
        _calibrate(area, groups, ratios),
        residual,
    )


if __name__ == "__main__":
    print(compare(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
