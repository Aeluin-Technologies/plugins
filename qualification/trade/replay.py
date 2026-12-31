"""Reproduce the fixed 2023 FIGARO trade comparison from approved local slices."""

import csv
import sys
from dataclasses import dataclass
from math import fsum, isfinite
from pathlib import Path
from typing import TextIO

from galadril_plugins.economics.networks import (
    InputOutput,
    france_table,
    propagate,
)
from ledger import Accounts, Network, Vector, read_accounts

_TOL = 1e-10
_AREAS = ("FR", "IT", "DE")


@dataclass(frozen=True, slots=True)
class Effect:
    """Signed changes in M EUR and independent error diagnostics."""

    output: Vector
    external_imports: float
    primary: float
    rounding: float
    max_error: float
    residual: float
    account_error: float
    rounds: int


def oracle(table: InputOutput, shock: Vector) -> tuple[Vector, int]:
    """Independently follow purchases until the 1-norm tail bound is tiny."""
    if len(shock) != len(table.output) or not all(map(isfinite, shock)):
        raise ValueError("Invalid demand vector")
    columns = tuple(
        tuple(row[j] for row in table.flows) for j in range(len(table.output))
    )
    contraction = max(
        fsum(col) / level
        for col, level in zip(columns, table.output, strict=True)
    )
    if contraction >= 1:
        raise ValueError("No contraction bound")
    current = shock
    total = list(shock)
    for step in range(1, 513):
        new = [0.0] * len(current)
        for purchases, activity, base in zip(
            columns, current, table.output, strict=True
        ):
            for i, spending in enumerate(purchases):
                new[i] += spending * (activity / base)
        for i, value in enumerate(new):
            total[i] += value
        if fsum(map(abs, new)) * contraction / (1 - contraction) < 1e-12:
            return tuple(total), step
        current = tuple(new)
    raise ValueError("Insufficient convergence within 512 rounds")


def evaluate(network: Network, changes: dict[str, float]) -> Effect:
    """Reject unsupported demand, verify independent propagation and flow balance."""
    table = network.table
    if not changes or not changes.keys() <= set(table.sectors):
        raise ValueError("Unknown or empty shock")
    demand = tuple(changes.get(label, 0.0) for label in table.sectors)
    # Historical inventory drawdowns can make the baseline negative.
    if any(
        not isfinite(d) or d < -max(base, 0.0)
        for d, base in zip(demand, network.exogenous, strict=True)
    ):
        raise ValueError("Invalid final demand")
    response = propagate(table, demand)
    if any(
        x < -y
        for x, y in zip(response.output_change, table.output, strict=True)
    ):
        raise ValueError("Shock implies negative gross production")
    reference, rounds = oracle(table, demand)
    actual = response.output_change
    error = max(abs(x - y) for x, y in zip(actual, reference, strict=True))
    if (min(demand) >= 0 and min(actual) < -_TOL) or (
        max(demand) <= 0 and max(actual) > _TOL
    ):
        raise ValueError("Response sign violation")

    def scale(base: Vector) -> float:
        return fsum(
            v * x / y
            for v, x, y in zip(base, actual, table.output, strict=True)
        )

    imports = scale(network.imports)
    primary = scale(network.primary)
    rounding = scale(network.rounding)
    account_error = abs(fsum(demand) - imports - primary - rounding)
    if not max(error, response.residual, account_error) < _TOL:
        raise ValueError("Independent or accounting error above tolerance")
    return Effect(
        actual,
        imports,
        primary,
        rounding,
        error,
        response.residual,
        account_error,
        rounds,
    )


def _sum_country(table: InputOutput, country: str, values: Vector) -> float:
    return fsum(
        value
        for label, value in zip(table.sectors, values, strict=True)
        if label.startswith(country + ":")
    )


def _check_france(table: InputOutput) -> None:
    original = france_table()
    if tuple("FR:" + label for label in original.sectors) != table.sectors:
        raise ValueError("French labels changed")
    for a, b in zip(
        (*table.flows, table.output),
        (*original.flows, original.output),
        strict=True,
    ):
        if any(abs(x - y) > 1e-8 for x, y in zip(a, b, strict=True)):
            raise ValueError("French domestic benchmark mismatch")


def scenarios(network: Network, *, detailed: bool) -> dict[str, Effect]:
    """Run only feasible shocks and verify the joint simulation componentwise."""
    energy = "D35" if detailed else "D"
    car = "C29" if detailed else "C"
    fr = "FR:" + energy
    it = "IT:" + energy
    auto = "IT:" + car
    labels = network.table.sectors
    cases: dict[str, Effect] = {}
    if fr in labels:
        cases["FR_energy"] = evaluate(network, {fr: 1.0})
    if it in labels:
        cases["IT_energy"] = evaluate(network, {it: 1.0})
        cases["IT_manufacturing"] = evaluate(network, {auto: -1.0})
    if fr in labels and it in labels:
        cases["joint"] = evaluate(network, {fr: 1.0, auto: -1.0})
        if any(
            abs(x + y - z) >= _TOL
            for x, y, z in zip(
                cases["FR_energy"].output,
                cases["IT_manufacturing"].output,
                cases["joint"].output,
                strict=True,
            )
        ):
            raise ValueError("Signed superposition failed")
    return cases


def report(accounts: Accounts, stream: TextIO) -> None:
    """Write all experiments together only after verification succeeds."""
    rows: list[tuple[str, ...]] = []
    for areas, detailed in (
        (("FR",), False),
        (("IT",), False),
        (_AREAS[:2], False),
        (_AREAS[:2], True),
        (_AREAS, False),
    ):
        scope = "+".join(areas)
        network = accounts.network(areas, detailed=detailed)
        table = network.table
        if areas == ("FR",):
            _check_france(table)
        for name, result in scenarios(network, detailed=detailed).items():
            by_country = tuple(
                format(_sum_country(table, area, result.output), ".12f")
                if area in areas
                else ""
                for area in _AREAS
            )
            amounts = (
                fsum(result.output),
                result.external_imports,
                result.primary,
                result.rounding,
            )
            errors = (result.max_error, result.residual, result.account_error)
            rows.append(
                (
                    scope,
                    str(len(table.sectors)),
                    name,
                    *by_country,
                    *(format(x, ".12f") for x in amounts),
                    *(format(x, ".5e") for x in errors),
                    str(result.rounds),
                )
            )
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "scope",
            "nodes",
            "shock",
            *_AREAS,
            "total",
            "external_imports",
            "primary",
            "rounding",
            "oracle_error",
            "residual",
            "balance_error",
            "rounds",
        )
    )
    writer.writerows(rows)


def main() -> None:
    """Print verified outcomes to stdout and transaction diagnostics to stderr."""
    if len(sys.argv) != 2:
        raise SystemExit("usage: replay.py CAPTURE_DIRECTORY")
    accounts = read_accounts(Path(sys.argv[1]))
    table = accounts.network(_AREAS).table
    for buyer in _AREAS:
        demand = tuple(_sum_country(table, buyer, row) for row in table.flows)
        for supplier in _AREAS:
            print(
                supplier,
                buyer,
                format(_sum_country(table, supplier, demand), ".3f"),
                file=sys.stderr,
            )
    print(
        "Maximum discrepancy (thousands EUR)",
        max(map(abs, accounts.discrepancy)),
        file=sys.stderr,
    )
    report(accounts, sys.stdout)


if __name__ == "__main__":
    main()
