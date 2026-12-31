"""Offline static BIS-MS US BEA calibration checks against pinned workbooks."""

import sys
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from math import fsum, isfinite, pow
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

_USE = "47f5645561343a9048644a60aa930111a1dac4dba5557848deb9df24823b3d2a"
_MAP = "757b6a0dc89b7c0925024d35ad0af6c4646360c1fd6d05a4d3fd7490c0960bf6"
type Cells = dict[str, str]


@dataclass(frozen=True, slots=True)
class Evidence:
    """Maximum detailed rounding discrepancies and aggregate calibration diagnostics."""

    discrepancies: tuple[int, int, int]
    intermediate_total: int
    final_totals: tuple[int, ...]
    shares: tuple[float, ...]
    agriculture_labor: float
    manufacturing_va: float
    closure: float
    manufacturing_cost: float
    expenditure_error: float
    derivative_error: float


def _sheet(data: bytes, sheet: int) -> Cells:
    with ZipFile(BytesIO(data)) as book:

        def xml(path: str) -> ElementTree.Element:
            with book.open(path) as source:
                payload = source.read(300001)
            if len(payload) > 300000 or b"<!DOCTYPE" in payload:
                raise ValueError("Unexpected workbook XML")
            return ElementTree.fromstring(payload)

        strings = tuple(
            "".join(entry.itertext()) for entry in xml("xl/sharedStrings.xml")
        )
        rows = xml(f"xl/worksheets/sheet{sheet}.xml")
        cells: Cells = {}
        for cell in rows.findall(".//{*}c"):
            value = cell.findtext("{*}v")
            if value is not None:
                cells[cell.attrib["r"]] = (
                    strings[int(value)] if cell.get("t") == "s" else value
                )
        return cells


def _column(n: int) -> str:
    prefix, index = divmod(n - 1, 26)
    return (chr(64 + prefix) if prefix else "") + chr(65 + index)


def _value(table: Cells, row: int, col: int) -> int:
    value = table[_column(col) + str(row)]
    return 0 if value == "---" else int(value)


def _checks(table: Cells) -> tuple[int, int, int]:
    errors: list[tuple[int, int, int]] = []
    for col in range(3, 74):
        intermediate = sum(_value(table, r, col) for r in range(8, 81))
        primary = sum(_value(table, r, col) for r in range(82, 85))
        subtotal = _value(table, 81, col)
        va = _value(table, 85, col)
        errors.append(
            (
                abs(intermediate - subtotal),
                abs(primary - va),
                abs(subtotal + va - _value(table, 86, col)),
            )
        )
    result = (
        max(t[0] for t in errors),
        max(t[1] for t in errors),
        max(t[2] for t in errors),
    )
    if result[0] > 37 or result[1] > 2 or result[2] > 1.5:
        raise ValueError(f"Outside component rounding bounds {result}")
    return result


def normalize(values: tuple[int, ...]) -> tuple[float, ...]:
    """Return nonnegative weights on a positive aggregate."""
    total = sum(values)
    if total <= 0 or min(values) < 0:
        raise ValueError("Invalid input-output weights")
    return tuple(value / total for value in values)


def _labels(table: Cells, rows: Cells, columns: Cells) -> tuple[str, ...]:
    labels: list[str] = []
    for i in range(71):
        code = table["A" + str(i + 8)]
        label = rows["C" + str(i + 2)]
        if (
            code != table[_column(i + 3) + "6"]
            or rows["A" + str(i + 2)] != code
            or columns["A" + str(i + 2)]
            != ("x" + code if code[0].isdigit() else code)
            or label != columns["C" + str(i + 2)]
        ):
            raise ValueError(f"Inconsistent sector code {code}")
        labels.append(label)
    if len(set(labels)) != 20:
        raise ValueError("Wrong number of sectors")
    return tuple(labels)


type Vector = tuple[float, ...]


def unit_cost(weights: Vector, prices: Vector, elasticity: float) -> float:
    """Evaluate the dual CES price for a normalized nonnegative basket."""
    if not (
        0 < elasticity < 1
        and abs(fsum(weights) - 1) < 1e-12
        and all(0 <= w <= 1 for w in weights)
        and all(0 < p and isfinite(p) for p in prices)
    ):
        raise ValueError("Invalid CES inputs")
    exponent = 1 - elasticity
    return pow(
        fsum(
            w * pow(p, exponent) for w, p in zip(weights, prices, strict=True)
        ),
        1 / exponent,
    )


def ces_checks(
    baskets: dict[str, Vector], groups: tuple[str, ...]
) -> tuple[float, float, float]:
    """Check dual basket expenditure and marginal prices at fixed quantities."""
    prices = tuple(
        1.01 if group == "Manufacturing" else 1.0 for group in groups
    )
    step = 1e-5
    expenditure = derivative = 0.0
    for name, basket in baskets.items():
        elasticity = 0.4 if name in groups else 0.9
        cost = unit_cost(basket, prices, elasticity)
        if (
            abs(unit_cost(basket, (1.0,) * len(groups), elasticity) - 1.0)
            > 1e-12
        ):
            raise ValueError("Unit price normalization failed")
        demands = tuple(
            w * pow(p / cost, -elasticity)
            for w, p in zip(basket, prices, strict=True)
        )
        bill = fsum(x * p for x, p in zip(demands, prices, strict=True))
        expenditure = max(expenditure, abs(bill - cost))
        for i, demand in enumerate(demands):
            high = prices[:i] + (prices[i] + step,) + prices[i + 1 :]
            low = prices[:i] + (prices[i] - step,) + prices[i + 1 :]
            marginal = (
                unit_cost(basket, high, elasticity)
                - unit_cost(basket, low, elasticity)
            ) / (2 * step)
            derivative = max(derivative, abs(marginal - demand))
    if expenditure > 1e-12 or derivative > 1e-8:
        raise ValueError("CES price and demand are inconsistent")
    return (
        unit_cost(baskets["Manufacturing"], prices, 0.4),
        expenditure,
        derivative,
    )


def _verify_workbooks(use: bytes, mapping: bytes) -> None:
    if (
        len(use) != 55985
        or sha256(use).hexdigest() != _USE
        or len(mapping) != 91673
        or sha256(mapping).hexdigest() != _MAP
    ):
        raise ValueError("Unexpected BEA inputs")


def oecd_bridge(
    use: bytes, mapping: bytes
) -> tuple[Cells, Cells, dict[str, float]]:
    """Read the two ICIO concordances and compute labor ratios from US factor sums."""
    _verify_workbooks(use, mapping)
    table = _sheet(use, 1)
    labels = _labels(table, _sheet(mapping, 3), _sheet(mapping, 4))
    merged = tuple(
        "Wholesale and retail" if name in ("Wholesale", "Retail") else name
        for name in labels
    )
    fractions: dict[str, float] = {}
    for sector in dict.fromkeys(merged):
        factors = tuple(
            sum(
                _value(table, row, i + 3)
                for i, name in enumerate(merged)
                if name == sector
            )
            for row in (82, 84)
        )
        fractions[sector] = normalize(factors)[0]
    return _sheet(mapping, 7), _sheet(mapping, 8), fractions


def replicate(use: bytes, mapping: bytes) -> Evidence:
    """Rebuild the US domestic input weights, factors and final demand shares."""
    _verify_workbooks(use, mapping)
    table = _sheet(use, 1)
    rows = _sheet(mapping, 3)
    columns = _sheet(mapping, 4)
    labels = _labels(table, rows, columns)
    errors = _checks(table)
    groups = tuple(dict.fromkeys(labels))
    positions = {
        group: tuple(i for i, label in enumerate(labels) if label == group)
        for group in groups
    }
    weights: list[tuple[float, ...]] = []
    labor: dict[str, float] = {}
    value_added: dict[str, float] = {}
    baskets: dict[str, Vector] = {}
    total = 0
    for buyer in groups:
        inputs = tuple(
            1
            + sum(
                _value(table, 8 + i, 3 + j)
                for i in positions[seller]
                for j in positions[buyer]
            )
            for seller in groups
        )
        factors = tuple(
            sum(_value(table, r, 3 + j) for j in positions[buyer])
            for r in (82, 84)
        )
        total += sum(inputs)
        primary = normalize(factors)
        production = normalize((sum(factors), sum(inputs)))
        baskets[buyer] = normalize(inputs)
        weights.extend((baskets[buyer], primary, production))
        labor[buyer] = primary[0]
        value_added[buyer] = production[0]
    direct = sum(
        _value(table, r, c) for r in range(8, 79) for c in range(3, 74)
    )
    wages = int(table["C82"]) + int(table["D82"])
    surplus = int(table["C84"]) + int(table["D84"])
    if (
        direct + 400 != total
        or abs(labor["Agriculture"] - wages / (wages + surplus)) > 1e-12
    ):
        raise ValueError("Sector reconciliation failed")

    totals: list[int] = []
    for kind in ("Consumption", "Investment", "Government_Demand"):
        selected = tuple(
            c for c in range(75, 95) if columns["C" + str(c - 1)] == kind
        )
        if any(
            columns["A" + str(c - 1)] != table[_column(c) + "6"]
            for c in selected
        ):
            raise ValueError("Final use code mismatch")
        amounts = tuple(
            100
            + sum(
                _value(table, 8 + i, c)
                for i in positions[group]
                for c in selected
            )
            for group in groups
        )
        if sum(amounts) != 2000 + sum(
            _value(table, r, c) for r in range(8, 79) for c in selected
        ):
            raise ValueError("Final uses do not reconcile")
        baskets[kind] = normalize(amounts)
        weights.append(baskets[kind])
        totals.append(sum(amounts))
    shares = normalize(tuple(totals))
    weights.append(shares)
    closure = max(abs(1 - sum(w)) for w in weights)
    if closure > 1e-12:
        raise ValueError("Shares fail to sum to one")
    return Evidence(
        errors,
        total,
        tuple(totals),
        shares,
        labor["Agriculture"],
        value_added["Manufacturing"],
        closure,
        *ces_checks(baskets, groups),
    )


if __name__ == "__main__":
    with (
        Path(sys.argv[1]).open("rb") as source,
        Path(sys.argv[2]).open("rb") as mapping,
    ):
        print(replicate(source.read(55986), mapping.read(91674)))
