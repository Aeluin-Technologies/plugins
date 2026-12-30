"""Produce raw forecast rows using the plugin's own evaluation code."""

import csv
import json
from collections.abc import Iterator
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from sys import argv

from galadril_plugins.economics import vintages
from galadril_plugins.economics.forecasts.evaluation import (
    Comparison,
    eurostat,
    replay,
    revised,
)
from galadril_plugins.economics.sdmx import parse_eurostat, parse_rtd
from snapshots import PINS


def predictions(cohort: str, root: Path) -> Iterator[Comparison]:
    """Run a local cohort without network access or changes to the sources."""
    if cohort == "ecb":
        yield from replay(
            parse_rtd((root / "gdp.csv").read_bytes()),
            parse_rtd((root / "industrial.csv").read_bytes()),
        ).comparisons
    elif cohort == "eurostat":
        with (root / "receipts.csv").open(newline="") as stream:
            observations = tuple(
                o
                for r in csv.DictReader(stream)
                if r["file"] in PINS
                for o in parse_eurostat(
                    (root / r["file"]).read_bytes(),
                    acquired_at=datetime.fromisoformat(r["acquired_at"]),
                )
            )
        for country in ("FR", "EA21"):
            yield from revised(country, eurostat(country, observations))
    elif cohort in ("SECOND", "THIRD", "NOWCAST"):
        gdp = vintages.parse_archive(
            (root / "gdp.csv").read_bytes(),
            datetime.fromisoformat("2026-12-30T22:52:01Z"),
        )
        ip = vintages.parse_archive(
            (root / "industry.csv").read_bytes(),
            datetime.fromisoformat("2026-12-30T22:52:11Z"),
        )
        yield from vintages.replay(gdp, ip, vintages.Timing[cohort]).rows
    else:
        raise ValueError("unknown cohort")


if __name__ == "__main__":
    for row in predictions(argv[1], Path(argv[2])):
        print(json.dumps(asdict(row), allow_nan=False))
