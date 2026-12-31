"""Decode the reviewed French, Italian and German FIGARO transaction ledgers."""

from dataclasses import dataclass
from hashlib import sha256
from math import fsum, isfinite
from pathlib import Path
from typing import Literal

from galadril_plugins.economics.networks import InputOutput
from galadril_plugins.economics.networks.figaro import FIGARO_SHA256
from pydantic import BaseModel, ConfigDict

type Side = Literal["orig", "dest"]
type Vector = tuple[float, ...]
_COUNTRIES = ("FR", "IT", "DE")
_PINS = {
    ("FR", "orig"): FIGARO_SHA256,
    (
        "FR",
        "dest",
    ): "6eae34202d530b5bf88e426dc2655d5bd86f189eb5595c7b60f6f241a9f63092",
    (
        "IT",
        "orig",
    ): "fa2ec475192a694b9107147ab839acc62a73998905119c93c4ad30f68f50a6f7",
    (
        "IT",
        "dest",
    ): "4cd1171b05ad04327a685b35aea63de3ba9e50facc540c02882455f3c457069f",
    (
        "DE",
        "orig",
    ): "88c468ab4de62966975f387ad851355b274bbcc3c29bf2e09a32ac5048dab9fb",
    (
        "DE",
        "dest",
    ): "0e5cb9458cf6156a050b36560d7ca833b7c052e06c18b736d808217063f66fe6",
}
_LIMIT = 4_500_000


class _Category(BaseModel):
    index: dict[str, int]


class _Dimension(BaseModel):
    category: _Category


class _Capture(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    updated: Literal["2026-07-20T11:00:00+0200"]
    id: list[str]
    size: list[int]
    dimension: dict[str, _Dimension]
    value: dict[str, float]


@dataclass(frozen=True, slots=True)
class Slice:
    """One origin or destination at published thousand-euro precision."""

    industries: tuple[str, ...]
    partners: tuple[str, ...]
    values: tuple[int | None, ...]

    def cell(self, supplier: int, user: int, partner: int) -> int:
        """Reject absent cells instead of treating them as zero."""
        result = self.values[
            (user * 70 + supplier) * len(self.partners) + partner
        ]
        if result is None:
            raise ValueError("Missing FIGARO transaction")
        return result


def decode(country: str, side: Side, payload: bytes) -> Slice:
    """Verify source identity before decoding JSON-stat offsets and units."""
    if len(payload) > _LIMIT or sha256(payload).hexdigest() != _PINS.get(
        (country, side)
    ):
        raise ValueError("Unrecognised FIGARO slice")
    data = _Capture.model_validate_json(payload)
    if data.id != [
        "freq",
        "ind_use",
        "ind_ava",
        "c_dest",
        "unit",
        "c_orig",
        "time",
    ]:
        raise ValueError("Unexpected dimension order")
    origin = side == "orig"
    expected = [1, 69, 70, 50, 1, 1, 1] if origin else [1, 69, 70, 1, 1, 51, 1]
    if data.size != expected or len(data.value) != (
        220800 if origin else 221214
    ):
        raise ValueError("Unexpected dimensions or missing cells")

    def axis(name: str) -> tuple[str, ...]:
        index = data.dimension[name].category.index
        return tuple(sorted(index, key=index.__getitem__))

    for name, value in (
        ("freq", "A"),
        ("time", "2023"),
        ("unit", "MIO_EUR"),
        ("c_" + side, country),
    ):
        if axis(name) != (value,):
            raise ValueError("Mismatched geography, period or measure")
    suppliers = axis("ind_ava")
    industries = suppliers[:64]
    if (
        industries[-1] != "U"
        or suppliers[64:]
        != ("B2A3G", "D1", "D21X31", "D29X39", "OP_RES", "OP_NRES")
        or axis("ind_use")
        != industries + ("P3_S13", "P3_S14", "P3_S15", "P5M", "P51G")
    ):
        raise ValueError("Industry axes or adjustment rows changed")
    partners = axis("c_dest" if origin else "c_orig")
    values: list[int | None] = [None] * (69 * 70 * len(partners))
    for raw, amount in data.value.items():
        units = round(amount * 1000)
        if units / 1000 != amount:
            raise ValueError("Unexpected FIGARO precision")
        values[int(raw)] = units
    return Slice(industries, partners, tuple(values))


@dataclass(frozen=True, slots=True)
class Network:
    """Open economy in M EUR with separately observed inputs and sales."""

    table: InputOutput
    exogenous: Vector
    imports: Vector
    primary: Vector
    rounding: Vector

    def __post_init__(self) -> None:
        n = len(self.table.sectors)
        for vector in (
            self.exogenous,
            self.imports,
            self.primary,
            self.rounding,
        ):
            if len(vector) != n or not all(map(isfinite, vector)):
                raise ValueError("Unaligned or nonfinite national accounts")
        if min(self.imports) < 0:
            raise ValueError("Negative intermediate imports")
        for i, output in enumerate(self.table.output):
            sales = fsum(self.table.flows[i]) + self.exogenous[i]
            costs = (
                fsum(row[i] for row in self.table.flows)
                + self.imports[i]
                + self.primary[i]
                + self.rounding[i]
            )
            if max(abs(output - sales), abs(output - costs)) > 1e-8:
                raise ValueError("Unbalanced national accounts")


def _read(directory: Path, country: str, side: Side) -> Slice:
    name = country + side + ".json"
    with (directory / name).open("rb") as stream:
        return decode(country, side, stream.read(_LIMIT + 1))


@dataclass(frozen=True, slots=True)
class Accounts:
    """All modeled country-industry pairs, using integer thousands of euros."""

    labels: tuple[tuple[str, str], ...]
    transactions: tuple[tuple[int, ...], ...]
    output: tuple[int, ...]
    external_sales: tuple[int, ...]
    external_inputs: tuple[int, ...]
    primary: tuple[int, ...]
    discrepancy: tuple[int, ...]

    def network(
        self, countries: tuple[str, ...], *, detailed: bool = False
    ) -> Network:
        """Collapse industries only after summing flows, preserving excluded trade."""
        if (
            not countries
            or len(set(countries)) != len(countries)
            or not set(countries) <= set(_COUNTRIES)
        ):
            raise ValueError("Unknown or duplicate country")
        groups: dict[str, list[int]] = {}
        outside: list[int] = []
        for i, (country, code) in enumerate(self.labels):
            if country in countries:
                key = country + ":" + (code if detailed else code[0])
                groups.setdefault(key, []).append(i)
            else:
                outside.append(i)

        def aggregate(series: tuple[int, ...]) -> Vector:
            return tuple(
                sum(series[i] for i in group) / 1000
                for group in groups.values()
            )

        def flow(sellers: list[int], buyers: list[int]) -> int:
            return sum(self.transactions[i][j] for i in sellers for j in buyers)

        matrix = tuple(
            tuple(flow(row, col) / 1000 for col in groups.values())
            for row in groups.values()
        )
        sales = tuple(
            (sum(self.external_sales[i] for i in group) + flow(group, outside))
            / 1000
            for group in groups.values()
        )
        imports = tuple(
            (sum(self.external_inputs[i] for i in group) + flow(outside, group))
            / 1000
            for group in groups.values()
        )
        table = InputOutput(tuple(groups), matrix, aggregate(self.output))
        return Network(
            table,
            sales,
            imports,
            aggregate(self.primary),
            aggregate(self.discrepancy),
        )


def mirrored(supply: Slice, use: Slice, seller: str, buyer: str) -> None:
    """Require agreement of all 4,416 transactions including final demand."""
    origin = use.partners.index(seller)
    dest = supply.partners.index(buyer)
    for i in range(64):
        for j in range(69):
            if supply.cell(i, j, dest) != use.cell(i, j, origin):
                raise ValueError("Bilateral mirror mismatch")


def read_accounts(directory: Path) -> Accounts:
    """Build the three-country ledger and verify raw identities before grouping."""
    supply = {c: _read(directory, c, "orig") for c in _COUNTRIES}
    use = {c: _read(directory, c, "dest") for c in _COUNTRIES}
    industries = supply["FR"].industries
    partners = set(supply["FR"].partners)
    for c in _COUNTRIES:
        if (
            supply[c].industries != industries
            or use[c].industries != industries
            or set(supply[c].partners) != partners
            or set(use[c].partners) != partners | {"DOM"}
        ):
            raise ValueError("Unaligned FIGARO axes")
        for other in _COUNTRIES:
            mirrored(supply[c], use[other], c, other)

    labels: list[tuple[str, str]] = []
    transactions: list[tuple[int, ...]] = []
    output: list[int] = []
    sales: list[int] = []
    imports: list[int] = []
    primary: list[int] = []
    wedge: list[int] = []
    for country in _COUNTRIES:
        src = supply[country]
        dst = use[country]
        dom = dst.partners.index("DOM")
        modeled = tuple(src.partners.index(c) for c in _COUNTRIES)
        for i, code in enumerate(industries):
            gross = outside = inputs = other_inputs = 0
            for k, partner in enumerate(src.partners):
                for j in range(69):
                    value = src.cell(i, j, k)
                    if (code == "U" and value) or (j < 64 and value < 0):
                        raise ValueError("Invalid industry supply")
                    gross += value
                    if j >= 64 or partner not in _COUNTRIES:
                        outside += value
            for k, partner in enumerate(dst.partners):
                if partner == "DOM":
                    continue
                for j in range(64):
                    value = dst.cell(j, i, k)
                    if value < 0 or (code == "U" and value):
                        raise ValueError("Invalid industry purchases")
                    inputs += value
                    if partner not in _COUNTRIES:
                        other_inputs += value
            factors = sum(dst.cell(r, i, dom) for r in range(64, 68))
            if any(dst.cell(r, i, dom) for r in (68, 69)) or (
                code == "U" and factors
            ):
                raise ValueError("Unhandled adjustment")
            if code == "U":
                continue
            difference = gross - inputs - factors
            if gross <= 0 or abs(difference) > 3327:
                raise ValueError("National accounts exceed rounding bound")
            labels.append((country, code))
            transactions.append(
                tuple(src.cell(i, j, k) for k in modeled for j in range(63))
            )
            output.append(gross)
            sales.append(outside)
            imports.append(other_inputs)
            primary.append(factors)
            wedge.append(difference)
    return Accounts(
        tuple(labels),
        tuple(transactions),
        tuple(output),
        tuple(sales),
        tuple(imports),
        tuple(primary),
        tuple(wedge),
    )
