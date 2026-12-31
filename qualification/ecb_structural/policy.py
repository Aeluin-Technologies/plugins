"""Independent calculations on pinned ECB vector-figure output, offline only."""

from hashlib import sha256
from itertools import accumulate, pairwise
from math import isfinite
from pathlib import Path
from statistics import fmean
from sys import argv

type Values = tuple[float, ...]
type Points = tuple[tuple[int, float], ...]


def sample(points: Points, count: int = 40) -> Values:
    """Recover equally spaced ordinates, linearly filling omitted collinear vertices."""
    if (
        not points
        or points[0][0] != 1
        or points[-1][0] != count
        or not 1 <= count <= 40
    ):
        raise ValueError("unmatched endpoints")
    y = [points[0][1]]
    for (a, start), (b, end) in pairwise(points):
        if not a < b <= count or not isfinite(start + end):
            raise ValueError("invalid graph coordinates")
        y.extend(
            start + (end - start) * (i - a) / (b - a)
            for i in range(a + 1, b + 1)
        )
    return tuple(y)


def purchases() -> Values:
    """Solve the zero-history NAWM II purchase process and normalize to peak stock."""
    path = [0.0, 1.0]
    for _ in range(39):
        path.append(1.7 * path[-1] - 0.71 * path[-2])
    return tuple(11 * x / max(path) for x in path[1:])


def _changes(level: Values) -> Values:
    if len(level) < 12:
        raise ValueError("three complete years required")
    years = (0.0, *(fmean(level[i : i + 4]) for i in range(0, 12, 4)))
    return tuple(b - a for a, b in pairwise(years))


def annual(gdp: Values, inflation: Values) -> tuple[Values, Values]:
    """First-order annual-average level changes with quarterly price accumulation."""
    prices = tuple(accumulate(x / 4 for x in inflation))
    return _changes(gdp), _changes(prices)


def rule(
    lag: float,
    home_cpi: float,
    rest_cpi: float,
    home_growth: float,
    rest_growth: float,
) -> float:
    """EAGLE equations 71–74 in percentage points at first order, no new innovation."""
    inflation = (7 * home_cpi + 16 * rest_cpi) / 23
    growth = (7 * home_growth + 16 * rest_growth) / 23
    return 0.87 * lag + (1 - 0.87) * 1.70 * inflation + 0.10 * growth


def _read(root: Path, name: str) -> bytes:
    pins = (
        Path(__file__)
        .with_name("sources.sha256")
        .read_text(encoding="ascii")
        .splitlines()
    )
    with (root / name).open("rb") as stream:
        data = stream.read(3000001)
    if len(data) > 3000000 or f"{sha256(data).hexdigest()}  {name}" not in pins:
        raise ValueError(f"source mismatch {name}")
    return data


def _paths(root: Path, name: str) -> list[str]:
    return [
        s
        for s in _read(root, name).decode("utf-8").splitlines()
        if 'stroke="rgb(0%, 0%, 100%)"' in s and len(s) > 500
    ]


def _vertices(line: str) -> tuple[tuple[float, float], ...]:
    data = line.split(' d="')[1].split('"')[0].split()
    if len(data) % 3 or data[0] != "M" or set(data[3::3]) != {"L"}:
        raise ValueError("unsupported SVG path")
    return tuple(
        (float(x), float(y))
        for x, y in zip(data[1::3], data[2::3], strict=True)
    )


def _nawm_curve(line: str, zero: float, step: float) -> Values:
    transform = line.split('transform="matrix(')[1].split(")")[0]
    _, _, _, sy, _, shift = map(float, transform.split(","))
    points = _vertices(line)
    first = points[0][0]
    width = points[-1][0] - first
    return sample(
        tuple(
            (
                1 + round((x - first) * 39 / width),
                (zero - shift - sy * y) / step,
            )
            for x, y in points
        )
    )


def _variants(root: Path) -> tuple[tuple[Values, Values, Values], ...]:
    results: list[tuple[Values, Values, Values]] = []
    for page, gdp_tick, cpi_zero, cpi_tick in (
        (113, 195.123812, 347.303885, 304.581922),
        (114, 182.909409, 348.598549, 325.473418),
    ):
        paths = [
            s
            for s in _read(root, f"n{page}.svg").decode().splitlines()
            if 'stroke="rgb(100%, 0%, 0%)"' in s and len(s) > 500
        ]
        results.append(
            (
                _nawm_curve(
                    paths[0],
                    244.523888,
                    (244.523888 - (190.88819 if page == 113 else 190.887211))
                    / 10,
                ),
                _nawm_curve(
                    paths[1], 244.523888, (244.523888 - gdp_tick) / 0.20
                ),
                _nawm_curve(
                    paths[7],
                    cpi_zero,
                    (cpi_zero - cpi_tick) / (0.04 if page == 113 else 0.02),
                ),
            )
        )
    return tuple(results)


def _error(a: Values, b: Values) -> float:
    return max(abs(x - y) for x, y in zip(a, b, strict=True))


def nawm(root: Path) -> None:
    """Check stock dynamics and aggregate plotted responses against Table 9."""
    _read(root, "ecb.wp2200.pdf")
    curves = _paths(root, "n112.svg")
    table = (
        _read(root, "table.txt").decode("utf-8").replace("−", "-").splitlines()
    )
    refs = [
        tuple(map(float, s.split()[-6:]))
        for s in table
        if s.strip().startswith(
            ("Benchmark", "Higher riskiness", "No exchange-rate")
        )
    ]
    peg = _nawm_curve(curves[21], 476.621524, (476.621524 - 428.557101) / 0.10)
    print("peg maximum through q8", max(map(abs, peg[:8])), "q9", peg[8])
    benchmark = tuple(
        (
            _nawm_curve(curves[j], 244.453940, (244.453940 - 190.177933) / 10),
            _nawm_curve(
                curves[2 + j], 244.102303, (244.102303 - 182.024331) / 0.6
            ),
            _nawm_curve(
                curves[14 + j], 363.938730, (363.938730 - 308.515905) / 0.20
            ),
        )
        for j in (0, 1)
    )
    stock_path = purchases()
    print(
        "purchase balance max error",
        max(abs(0.2 * z + 0.8 * z - z) for z in stock_path),
    )
    for j, (stock, gdp, cpi) in enumerate(benchmark + _variants(root)):
        y, p = annual(gdp, cpi)
        simple = tuple(fmean(cpi[i : i + 4]) for i in range(0, 12, 4))
        print(
            ("floating", "peg", "higher risk", "UIP")[j],
            "stock max error",
            _error(stock, purchases()),
            "peak quarter",
            stock.index(max(stock)) + 1,
        )
        print(
            "GDP max error",
            _error(y, refs[j][:3]),
            "deflator max error",
            _error(p, refs[j][3:]),
            "simple diagnostic",
            _error(simple, refs[j][3:]),
        )
        print(
            "cells within 0.01",
            sum(
                abs(a - b) <= 0.01 for a, b in zip(y + p, refs[j], strict=True)
            ),
        )


def _region(root: Path, name: str) -> tuple[Values, Values, Values]:
    curves = _paths(root, name)

    def curve(index: int, left: float, base: float, scale: float) -> Values:
        return sample(
            tuple(
                (round((x - left) * 40 / 815.49), (y - base) / scale)
                for x, y in _vertices(curves[index])
            )
        )

    return (
        curve(0, 395.04, 2659.74, 316.70),
        curve(7, 1468.08, 1486.23, 293.84),
        curve(10, 395.04, 655.14, 97.95),
    )


def eagle(root: Path) -> None:
    """Test EAGLE common policy rates and one-step responses on simulated regional inputs."""
    _read(root, "eagle.pdf")
    x, p, r = _region(root, "e52.svg")
    y, q, s = _region(root, "e53.svg")
    print("impact", r[1], "common path max difference", _error(r, s))
    print(
        "GDP peak",
        max(x),
        x.index(max(x)) + 1,
        "CPI peak",
        max(p),
        p.index(max(p)) + 1,
    )
    for trailing in (False, True):
        predicted = propagate(x, y, p, q, r, trailing=trailing, recursive=False)
        simulated = propagate(x, y, p, q, r, trailing=trailing, recursive=True)
        print(
            "trailing CPI",
            trailing,
            "one-step max error",
            _error(predicted, r[2:]),
            "recursive max error",
            _error(simulated, r[2:]),
        )


def propagate(
    x: Values,
    y: Values,
    p: Values,
    q: Values,
    r: Values,
    *,
    trailing: bool,
    recursive: bool,
) -> Values:
    """Compare one-step and recursive policy propagation after the initial shock."""
    if len(r) < 3 or not len(x) == len(y) == len(p) == len(q) == len(r):
        raise ValueError("unmatched path lengths")

    def gap(values: Values, i: int) -> float:
        return sum(values[max(0, i - 3) : i + 1]) / 4 if trailing else values[i]

    path = [r[1]]
    for i in range(2, len(r)):
        lag = path[-1] if recursive else r[i - 1]
        path.append(
            rule(lag, gap(p, i), gap(q, i), x[i] - x[i - 1], y[i] - y[i - 1])
        )
    return tuple(path[1:])


if __name__ == "__main__":
    nawm(Path(argv[1]))
    eagle(Path(argv[1]))
