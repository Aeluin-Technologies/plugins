"""Check point-in-time selection and decode pinned Eurostat series independently."""

import csv
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from sys import argv

from galadril_plugins.economics.sdmx import as_of, parse_eurostat

PINS = {
    "gdp21.csv": "7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b",
    "industry21.csv": "7b52b1deeb33fc38b599beaf440e7ed846e050f29ca4f90da8404cae63f169a5",
    "unem.csv": "976561bab57476792af7d6a13b7aadf2f005901bf23a5cc6fca7efb79182fb37",
    "hicp21.csv": "010634f8872b2cb2afe1a5614a34f90dee5b91df8de248bc56b906bea1dc5579",
}
type Levels = dict[tuple[str, int], float]


def verify(root: Path, name: str, at: datetime) -> Levels:
    """Compare precise levels, flags, series, acquisition cutoffs and digest."""
    path = root / name
    data = path.read_bytes()
    if sha256(data).hexdigest() != PINS[name]:
        raise ValueError(f"source drift {name}")
    observations = parse_eurostat(data, acquired_at=at)
    if as_of(observations, at - timedelta(microseconds=1)):
        raise ValueError("available before acquisition")
    values = as_of(reversed(observations), at)
    if values != as_of(observations, at):
        raise ValueError("order dependence")
    actual = {
        (o.geo, o.period): (o.value, o.flag, o.payload_sha256) for o in values
    }
    levels: Levels = {}
    with path.open(newline="") as stream:
        for record in csv.DictReader(stream):
            geo, period = record["geo"], record["TIME_PERIOD"]
            expected = Decimal(record["OBS_VALUE"])
            if actual.pop((geo, period)) != (
                expected,
                record["OBS_FLAG"],
                PINS[name],
            ):
                raise ValueError("different source observation")
            year, part = period.split("-")
            scale = 4 if part.startswith("Q") else 12
            levels[geo, int(year) * scale + int(part.removeprefix("Q")) - 1] = (
                float(expected)
            )
    if actual or len(levels) != len(observations):
        raise ValueError("incomplete or duplicate series")
    return levels


def read_series(root: Path) -> dict[str, Levels]:
    """Require the captured UTC receipts for all four sources."""
    with (root / "receipts.csv").open(newline="") as stream:
        times = {
            r["file"]: datetime.fromisoformat(r["acquired_at"])
            for r in csv.DictReader(stream)
        }
    return {name: verify(root, name, times[name]) for name in PINS}


if __name__ == "__main__":
    for filename, series in read_series(Path(argv[1])).items():
        print(filename, len(series))
