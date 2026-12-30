"""Reconstruct quarter-end ECB releases and first-release growth independently."""

import csv
from collections import defaultdict
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from sys import argv, stderr

from galadril_plugins.economics.forecasts import Quarter
from replay import generate
from score import FIRST, START, STOP, Prediction, report

GDP = "96163b0f2e79d805606cf7fe7c89dfb2f15284543602382f214eb26f983da5bc"
IP = "9dc5723ce6fa3c53e26d8eb2c09ca707f7764122905d8001cbe0e94ea24d22ae"
type Archive = dict[int, dict[datetime, float | None]]


def _read(path: Path, pin: str) -> Archive:
    if sha256(path.read_bytes()).hexdigest() != pin:
        raise ValueError(f"source drift {path.name}")
    history: Archive = defaultdict(dict)
    with path.open(newline="") as stream:
        for record in csv.DictReader(stream):
            year, part = record["TIME_PERIOD"].split("-")
            scale = 4 if pin == GDP else 12
            key = int(year) * scale + int(part.removeprefix("Q")) - 1
            date = datetime.fromisoformat(
                record["VALID_FROM"] or record["VALID_TO"]
            )
            if date in history[key] or record["ACTION"] not in (
                "Replace",
                "Delete",
            ):
                raise ValueError("ambiguous revision")
            history[key][date] = (
                None
                if record["ACTION"] == "Delete"
                else float(record["OBS_VALUE"])
            )
    return history


def as_of(archive: Archive, t: int, cutoff: datetime) -> float | None:
    """Find the last action on this period by the inclusive UTC cutoff."""
    versions = archive.get(t, {})
    latest = max((s for s in versions if s <= cutoff), default=None)
    return None if latest is None else versions[latest]


def _growth(archive: Archive, t: int, cutoff: datetime) -> float | None:
    current = as_of(archive, t, cutoff)
    previous = as_of(archive, t - 1, cutoff)
    if current is None or previous is None:
        return None
    return 100 * (current / previous - 1)


def _truth(archive: Archive) -> dict[int, float]:
    truth: dict[int, float] = {}
    for t in range(FIRST, STOP):
        first = min(k for k, v in archive[t].items() if v is not None)
        value = _growth(archive, t, first)
        if value is None:
            raise ValueError("unavailable denominator")
        truth[t] = value
    return truth


def historical(root: Path) -> Iterator[Prediction]:
    """Use only fully released GDP history and a nonempty current IP prefix."""
    gdp = _read(root / "gdp.csv", GDP)
    ip = _read(root / "industrial.csv", IP)
    truth = _truth(gdp)
    for t in range(FIRST, STOP):
        end = datetime(
            (t + 1) // 4, 1 + 3 * ((t + 1) % 4), 1, tzinfo=UTC
        ) - timedelta(microseconds=1)
        if as_of(gdp, t, end) is not None:
            raise ValueError("target already observed")
        quarters: list[Quarter] = []
        current: list[tuple[float, ...]] = []
        for q in range(START, t + 1):
            current = []
            for m in range(3 * q, 3 * q + 3):
                x = _growth(ip, m, end)
                if x is None:
                    break
                current.append((x,))
            y = _growth(gdp, q, end)
            if q == t or y is None or len(current) != 3:
                break
            quarters.append(Quarter(y, tuple(current)))
        if not current or len(quarters) != t - START:
            print("excluded", end.date(), file=stderr)
            continue
        yield from generate(
            "S0", t, tuple(quarters), tuple(current), truth, vintage=True
        )


if __name__ == "__main__":
    report(Path(argv[1]), historical(Path(argv[2])))
