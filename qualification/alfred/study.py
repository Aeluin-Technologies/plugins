"""Offline advance-to-third US real GDP revision study for 2024."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
from math import sqrt
from pathlib import Path
from re import fullmatch
from statistics import fmean
from sys import argv

DATES = tuple(
    (date.fromisoformat(first), date.fromisoformat(third))
    for first, third in (
        ("2024-04-25", "2024-06-27"),
        ("2024-07-25", "2024-09-26"),
        ("2024-10-30", "2024-12-19"),
        ("2025-01-30", "2025-03-27"),
    )
)


def growth(payload: bytes, vintage: date, quarter: int) -> float:
    """Decode a single ALFRED vintage and compute nonannualized real growth."""
    if len(payload) > 15000 or not 1 <= quarter <= 4:
        raise ValueError("outside study bounds")
    if vintage not in DATES[quarter - 1]:
        raise ValueError("outside declared release pair")
    lines = payload.decode("ascii").splitlines()
    if not lines or lines[0] != f"observation_date,GDPC1_{vintage:%Y%m%d}":
        raise ValueError("series or vintage mismatch")
    levels: dict[date, Decimal] = {}
    target = date(2024, quarter * 3 - 2, 1)
    previous = (
        date(2024, quarter * 3 - 5, 1) if quarter > 1 else date(2023, 10, 1)
    )
    for line in lines[1:]:
        period, raw = line.split(",")
        observation = date.fromisoformat(period)
        if (
            observation.day != 1
            or observation.month not in (1, 4, 7, 10)
            or observation in levels
            or observation > target
            or observation >= vintage
            or not fullmatch(r"[0-9]{1,6}(\.[0-9]{1,6})?", raw)
            or Decimal(raw) <= 0
        ):
            raise ValueError("invalid or duplicate quarterly level")
        levels[observation] = Decimal(raw)
    if target not in levels or previous not in levels:
        raise ValueError("missing target or predecessor")
    return float(100 * (levels[target] / levels[previous] - 1))


@dataclass(frozen=True, slots=True)
class Result:
    """One matched pair and expanding real GDP growth revision metrics."""

    quarter: int
    advance: float
    third: float
    revision: float
    bias: float
    mae: float
    rms: float


def rolling(pairs: tuple[tuple[float, float], ...]) -> tuple[Result, ...]:
    """Summarize every prefix without incorporating later revisions."""
    if len(pairs) != 4:
        raise ValueError("require four matched quarters")
    rows: list[Result] = []
    revisions: list[float] = []
    for quarter, (advance, third) in enumerate(pairs, 1):
        revisions.append(third - advance)
        rows.append(
            Result(
                quarter,
                advance,
                third,
                revisions[-1],
                fmean(revisions),
                fmean(map(abs, revisions)),
                sqrt(fmean(r * r for r in revisions)),
            )
        )
    return tuple(rows)


def run(directory: Path) -> tuple[Result, ...]:
    """Verify exact source identity before evaluating either side of each pair."""
    pins = {
        name: digest
        for line in Path(__file__)
        .with_name("sources.sha256")
        .read_text(encoding="ascii")
        .splitlines()
        for digest, name in (line.split(),)
    }

    def read(release: date, quarter: int) -> float:
        name = f"{release}.csv"
        with (directory / name).open("rb") as stream:
            data = stream.read(15001)
        if pins.get(name) != sha256(data).hexdigest():
            raise ValueError(f"source drift {name}")
        return growth(data, release, quarter)

    return rolling(
        tuple((read(a, q), read(b, q)) for q, (a, b) in enumerate(DATES, 1))
    )


if __name__ == "__main__":
    for result in run(Path(argv[1])):
        print(result)
