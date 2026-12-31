"""Reproduce the two deployed projection shapes against four pinned captures."""

import asyncio
import csv
import json
from hashlib import sha256
from pathlib import Path
from sys import argv

from galadril_plugins.economics.handlers import Forecast, forecast
from galadril_plugins.economics.nowcast import Nowcast, nowcast
from pydantic import JsonValue
from snapshots import PINS

_FILES = {
    "gdp": "gdp21.csv",
    "industry": "industry21.csv",
    "prices": "hicp21.csv",
    "unemployment": "unem.csv",
}
_CUTOFF = "2026-12-30T22:46:07Z"


def inputs(directory: Path) -> dict[str, dict[str, JsonValue]]:
    """Read only the four files covered by both the release and the study."""
    with Path(__file__).with_name("receipts.csv").open(newline="") as stream:
        dates = {
            row["file"]: row["acquired_at"]
            for row in csv.DictReader(stream)
            if row["file"] in PINS and PINS[row["file"]] == row["sha256"]
        }
    if dates.keys() != PINS.keys():
        raise ValueError("Missing or stale receipt")
    captures: dict[str, dict[str, JsonValue]] = {}
    for key, name in _FILES.items():
        with (directory / name).open("rb") as stream:
            raw = stream.read(131073)
        if sha256(raw).hexdigest() != PINS[name]:
            raise ValueError(f"source drift {name}")
        captures[key] = {
            "snapshot": raw.decode(),
            "acquired_at": dates[name],
            "sha256": PINS[name],
        }
    return captures


async def project(directory: Path) -> None:
    """Emit the full model disagreement and all eight horizon-specific weights."""
    captures = await asyncio.to_thread(inputs, directory)
    for area in ("FR", "EA21"):
        origin: dict[str, JsonValue] = {"area": area, "as_of": _CUTOFF}
        current = await nowcast({**origin, **captures}, {})
        future = await forecast({**origin, **captures["gdp"], "horizon": 8}, {})
        left = Nowcast.model_validate_json(json.dumps(current))
        right = Forecast.model_validate_json(json.dumps(future))
        if (
            left.sources.gdp.sha256 != right.sha256
            or left.origin != right.origin
        ):
            raise ValueError("Misaligned projections")
        print(
            json.dumps(
                {
                    "monthly_information": current,
                    "quarterly_information": future,
                },
                sort_keys=True,
                allow_nan=False,
            )
        )


if __name__ == "__main__":
    asyncio.run(project(Path(argv[1])))
