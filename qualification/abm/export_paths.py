"""Reproduce the published aggregate CSV from the native test's stdout."""

import csv
import re
import sys
from collections.abc import Iterable
from typing import TextIO

from galadril_plugins.economics.abm import Simulation, read_path

_ARMS = {"native": (0, 0), "adaptive": (2500, 0), "shock": (0, 25)}
_HEADERS = (
    "country",
    "denominator",
    "seed",
    "response_bps",
    "rate_shock_bps",
    "quarter",
    "real_gdp_index",
    "firms",
    "changed_firms",
    "insolvent_share",
)
_VALUES = (
    "gdp",
    "price",
    "firms",
    "employment_hhi",
    "input_hhi",
    "insolvency",
    "rationed",
    "changed",
    "investment",
    "income",
    "nominal",
    "real",
    "central",
    "commercial",
)


def export(lines: Iterable[str], output: TextIO) -> None:
    """Parse only the fixed 2019Q4 diagnostics and require every arm once."""
    paths: dict[Simulation, str] = {}
    for line in lines:
        match = re.match(
            r"^(FR|IT) (10000|1000) (native|adaptive|shock) @NamedTuple", line
        )
        if not match:
            continue
        country, scale, arm = match.groups()
        job = Simulation(country, int(scale), 1729, 4, *_ARMS[arm])
        if job in paths or len(line) > 8192:
            raise ValueError("ambiguous trajectory")
        rows = ["\t".join(("BeforeIT/0.6.0", *job.arguments()))]
        for index, row in enumerate(re.finditer(r"\((gdp = [^)]+)\)", line)):
            cells = tuple(
                item.partition(" = ") for item in row.group(1).split(", ")
            )
            if tuple(cell[0] for cell in cells) != _VALUES:
                raise ValueError("unexpected native fields")
            rows.append("\t".join((str(index), *(cell[2] for cell in cells))))
        paths[job] = "\n".join(rows)
    records: list[tuple[str | int | float, ...]] = []
    for country in ("FR", "IT"):
        for scale in (10000, 1000):
            for response, rate in _ARMS.values():
                job = Simulation(country, scale, 1729, 4, response, rate)
                if job not in paths:
                    raise ValueError("incomplete experiment")
                path = read_path(job, paths[job])
                for i, x in enumerate(path):
                    records.append(
                        (
                            country,
                            scale,
                            job.seed,
                            response,
                            rate,
                            i,
                            round(100 * x.real_gdp / path[0].real_gdp, 8),
                            x.firms,
                            x.changed_firms,
                            round(x.insolvent_share, 10),
                        )
                    )
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(_HEADERS)
    writer.writerows(records)


if __name__ == "__main__":
    export(sys.stdin, sys.stdout)
