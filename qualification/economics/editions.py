"""Independently replay French GDP forecasts on OECD monthly editions."""

import csv
from collections import defaultdict
from collections.abc import Iterator
from hashlib import sha256
from math import expm1, log
from pathlib import Path
from statistics import linear_regression
from sys import argv, stderr

from galadril_plugins.economics.forecasts import Quarter
from galadril_plugins.economics.qpm import (
    QpmHistory,
    Shock,
    quarterly_projection,
)
from replay import nowcasts, prediction, projections
from score import FIRST, START, STOP, Prediction, report

GDP = "963cddf927ffc296775632a2efbecfad02c245ba5a4c0168a190bc7eca030720"
IP = "b9770ae49911f25e0b2bca0b2ec2f8e7e426ea3ab98e75583b789df562ad85b0"
type Editions = dict[int, dict[int, float]]


def _read(path: Path, pin: str) -> Editions:
    if sha256(path.read_bytes()).hexdigest() != pin:
        raise ValueError(f"source drift {path.name}")
    history: Editions = defaultdict(dict)
    with path.open(newline="") as stream:
        for record in csv.DictReader(stream):
            if record["OBS_STATUS"] != "A":
                continue
            year, part = record["TIME_PERIOD"].split("-")
            scale = 4 if pin == GDP else 12
            key = int(year) * scale + int(part.removeprefix("Q")) - 1
            edition = int(record["EDITION"])
            month = 12 * (edition // 100) + edition % 100 - 1
            history[month][key] = float(record["OBS_VALUE"])
    return history


def _change(levels: dict[int, float], t: int) -> float:
    return 100 * (levels[t] / levels[t - 1] - 1)


def _qpm(
    levels: dict[int, float], origin: int, truth: dict[int, float]
) -> Iterator[Prediction]:
    logs = [log(levels[t]) for t in range(origin - 39, origin + 1)]
    slope, intercept = linear_regression(range(40), logs)
    initial = 100 * (logs[-1] - intercept - 39 * slope)
    path = quarterly_projection(
        (Shock(),) * 8, history=QpmHistory(output_gap=initial)
    ).path
    previous = initial
    for h, state in enumerate(path, 1):
        if origin + h >= STOP:
            break
        growth = 100 * expm1(slope + (state.output_gap - previous) / 100)
        yield prediction("FR", origin, h, "qpm", truth[origin + h], growth)
        previous = state.output_gap


def historical(root: Path, timing: str) -> Iterator[Prediction]:
    """Match the two edition series, requiring complete same-edition inputs."""
    lag = {"SECOND": 2, "THIRD": 3, "NOWCAST": 3}[timing]
    gdp = _read(root / "gdp.csv", GDP)
    ip = _read(root / "industry.csv", IP)
    first = {
        q: min(d for d, v in gdp.items() if q in v and q - 1 in v)
        for q in range(FIRST + 1, STOP)
    }
    truth = {q: _change(gdp[d], q) for q, d in first.items()}
    for t in range(FIRST, STOP - 1):
        edition = 3 * t + 2 + lag
        y = gdp.get(edition, {})
        x = ip.get(edition, {})
        if not (
            all(y.get(q, 0) > 0 for q in range(START - 1, t + 1))
            and all(
                x.get(m, 0) > 0
                for m in range(
                    3 * START - 1, 3 * t + 3 + int(timing == "NOWCAST")
                )
            )
            and first[t + 1] > edition
        ):
            print("excluded", t // 4, t % 4 + 1, file=stderr)
            continue
        history = tuple(
            Quarter(
                _change(y, q),
                tuple((_change(x, m),) for m in range(3 * q, 3 * q + 3)),
            )
            for q in range(START, t + 1)
        )
        if timing == "NOWCAST":
            current = ((_change(x, 3 * t + 3),),)
            yield from nowcasts("FR", t + 1, history, current, truth)
            continue
        yield from projections("FR", t, history, truth)
        yield from _qpm(y, t, truth)


if __name__ == "__main__":
    report(Path(argv[1]), historical(Path(argv[2]), argv[3]))
