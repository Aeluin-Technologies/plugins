"""Regenerate the matched annual inputs and verify every simulated GDP draw."""

from csv import DictReader
from hashlib import sha256
from io import BytesIO, StringIO
from math import isclose
from pathlib import Path
from sys import argv
from zipfile import ZipFile

from galadril_plugins.economics.forecasts import bvar

from .chapters import load
from .study import evaluate


def _series(path: Path, issue: int, area: str) -> dict[int, float]:
    with path.open("rb") as stream:
        raw = stream.read(13_000_001)
    entry = f"{sha256(raw).hexdigest()}  {issue}.zip"
    if (
        len(raw) > 13_000_000
        or entry
        not in Path(__file__)
        .with_name("sources.sha256")
        .read_text()
        .splitlines()
    ):
        raise ValueError("unapproved archive")
    if issue == 2022:
        with ZipFile(BytesIO(raw)) as archive:
            raw = archive.read("ameco6.zip")
    with ZipFile(BytesIO(raw)) as archive:
        text = archive.read("AMECO6.TXT").decode("latin-1")
    rows = DictReader(StringIO(text), delimiter=";")
    row = next(r for r in rows if r["CODE"] == area + ".1.1.0.0.OVGD")
    return {y: float(row[str(y)]) for y in range(1995, issue + 2)}


def _change(values: dict[int, float], year: int) -> float:
    return 100 * (values[year] - values[year - 1]) / values[year - 1]


def _check(actual: float, expected: float) -> None:
    if not isclose(actual, expected, rel_tol=0, abs_tol=1e-9):
        raise ValueError("divergent historical comparison")


def verify(root: Path) -> int:
    """Check locked admission keys, point inputs and simulation paths independently."""
    rows, _ = evaluate(load(root))
    admitted = {"FRA": (2019, 2020, 2023, 2024), "EA20": (2023, 2024)}
    keys = {
        (a, y, y + h)
        for a, years in admitted.items()
        for y in years
        for h in (0, 1)
    }
    if (
        len(rows) != len(keys)
        or {(str(r.area), r.origin, r.target) for r in rows} != keys
    ):
        raise ValueError("unexpected historical cohort")
    for row in rows:
        year = row.origin
        x = _series(root / f"{year}.zip", year, row.area)
        companion = "DEU" if row.area == "FRA" else "FRA"
        y = _series(root / f"{year}.zip", year, companion)
        history = tuple(
            (_change(x, t), _change(y, t)) for t in range(1996, year)
        )
        paths = bvar(history, 2, draws=500, seed=0).paths
        for draw, path in zip(row.draws, paths, strict=True):
            _check(draw, path[row.target - year][0])
        _check(row.persistence, _change(x, year - 1))
        _check(row.commission, _change(x, row.target))
        truth_year = row.target + 1
        later = _series(root / f"{truth_year}.zip", truth_year, row.area)
        _check(row.estimate, _change(later, row.target))
    return len(rows)


if __name__ == "__main__":
    print(verify(Path(argv[1])), "matched observations verified")
