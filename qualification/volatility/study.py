"""Reproduce the registered Arch, quantile and BVAR tail comparison."""

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from sys import argv, stdout

from galadril_plugins.economics import vintages
from galadril_plugins.economics.forecasts import Series, growth_at_risk
from galadril_plugins.economics.forecasts.evaluation import (
    END,
    FIRST,
    Comparison,
    Snapshot,
    eurostat,
    period,
    quarterly,
    revised,
)
from galadril_plugins.economics.sdmx import parse_eurostat
from volatility import Fit, Interval, fit, limits, score

from qualification.economics.snapshots import PINS


@dataclass(frozen=True, slots=True)
class Decision:
    """One matched quarterly truth and its forecasts or fit failures."""

    q: int
    truth: float
    baseline: Interval
    arch: Fit
    quantile: Interval | None
    bvar: Interval

    @property
    def stress(self) -> bool:
        """Assign stress by target quarter."""
        return 2020 * 4 <= self.q < 2022 * 4


def evaluate(history: Series, benchmark: Comparison, q: int) -> Decision:
    """Use only quarterly history at origin with the qualified BVAR draws."""
    if (
        benchmark.horizon != 1
        or benchmark.origin != period(q - 1)
        or len(benchmark.draws) != 500
    ):
        raise ValueError("unmatched quarterly forecast")
    growth = tuple(row[0] for row in history)
    pairs = tuple(
        (a[1], b[0]) for a, b in zip(history[:-1], history[1:], strict=True)
    )
    low = growth_at_risk(pairs, history[-1][1])
    high = growth_at_risk(pairs, history[-1][1], quantile=0.95)
    return Decision(
        q,
        benchmark.truth,
        limits(growth),
        fit(growth),
        Interval(low, high) if low <= high else None,
        limits(benchmark.draws),
    )


def _panel(snapshot: Snapshot, benchmark: Comparison, q: int) -> Decision:
    return evaluate(quarterly(snapshot.history(q)), benchmark, q)


def revised_cases(root: Path) -> Iterator[tuple[str, tuple[Decision, ...]]]:
    """Use the four fixed revised Eurostat captures and plugin forecasts."""
    with (root / "receipts.csv").open(newline="") as stream:
        clocks = {
            r["file"]: datetime.fromisoformat(r["acquired_at"])
            for r in csv.DictReader(stream)
        }
    observed = tuple(
        obs
        for name in PINS
        for obs in parse_eurostat(
            (root / name).read_bytes(), acquired_at=clocks[name]
        )
        if obs.payload_sha256 == PINS[name]
    )
    for area in ("FR", "EA21"):
        data = eurostat(area, observed)
        candidates = (
            row
            for row in revised(area, data)
            if row.model == "bvar" and row.horizon == 1
        )
        yield (
            "Eurostat_" + area,
            tuple(
                _panel(data, row, q)
                for q, row in zip(
                    range(FIRST + 1, END), candidates, strict=True
                )
            ),
        )


def historical(root: Path) -> tuple[Decision, ...]:
    """Use the registered French third-edition monthly archive protocol."""
    gdp = vintages.parse_archive(
        (root / "gdp.csv").read_bytes(),
        datetime.fromisoformat("2026-12-30T22:52:01Z"),
    )
    ip = vintages.parse_archive(
        (root / "industry.csv").read_bytes(),
        datetime.fromisoformat("2026-12-30T22:52:11Z"),
    )
    if (
        gdp.payload_sha256
        != "963cddf927ffc296775632a2efbecfad02c245ba5a4c0168a190bc7eca030720"
        or ip.payload_sha256
        != "b9770ae49911f25e0b2bca0b2ec2f8e7e426ea3ab98e75583b789df562ad85b0"
    ):
        raise ValueError("OECD capture drift")
    result = vintages.replay(gdp, ip, vintages.Timing.THIRD)
    candidates = (
        r for r in result.rows if r.model == "bvar" and r.horizon == 1
    )
    cases: list[Decision] = []
    for q, (origin, edition), row in zip(
        range(FIRST + 1, END), result.origins, candidates, strict=True
    ):
        if row.origin != origin:
            raise ValueError("OECD edition mismatch")
        cases.append(
            _panel(Snapshot(gdp.levels(edition), ip.levels(edition)), row, q)
        )
    return tuple(cases)


def _pairs(
    selected: tuple[Decision, ...], model: str, common: bool
) -> tuple[
    int,
    tuple[tuple[int, float, Interval], ...],
    tuple[tuple[int, float, Interval], ...],
]:
    valid = 0
    triples: list[tuple[int, float, Interval]] = []
    reference: list[tuple[int, float, Interval]] = []
    for row in selected:
        band = {
            "baseline": row.baseline,
            "arch": row.arch.band,
            "quantile": row.quantile,
            "bvar": row.bvar,
        }[model]
        if band is None:
            continue
        valid += 1
        if common and (row.arch.band is None or row.quantile is None):
            continue
        triples.append((row.q, row.truth, band))
        reference.append((row.q, row.truth, row.baseline))
    return valid, tuple(triples), tuple(reference)


def _summary(
    cohort: str, rows: tuple[Decision, ...], common: bool
) -> Iterator[tuple[object, ...]]:
    for regime in ("all", "regular", "stress"):
        selected = tuple(
            r
            for r in rows
            if regime == "all" or r.stress == (regime == "stress")
        )
        for model in ("baseline", "arch", "quantile", "bvar"):
            if model == "baseline" and not common:
                continue
            valid, triples, reference = _pairs(selected, model, common)
            head = (cohort, regime, model, len(selected), valid, len(triples))
            if not triples:
                yield (*head, *([None] * 8))
                continue
            ref = score(reference)
            s = score(triples)
            accepted = None
            if common and regime == "all" and model != "baseline":
                accepted = (
                    valid == 43
                    and s.coverage >= 0.8
                    and 1 <= s.lower <= 4
                    and s.pinball < ref.pinball
                    and s.interval_score < ref.interval_score
                )
            yield (
                *head,
                s.lower,
                s.upper,
                s.longest,
                s.coverage,
                s.pinball,
                s.width,
                s.interval_score,
                accepted,
            )
            if not common:
                yield (
                    cohort,
                    regime,
                    "baseline_" + model,
                    len(selected),
                    len(selected),
                    len(reference),
                    ref.lower,
                    ref.upper,
                    ref.longest,
                    ref.coverage,
                    ref.pinball,
                    ref.width,
                    ref.interval_score,
                    None,
                )


def report(
    samples: dict[str, tuple[Decision, ...]], trace: Path, additional: Path
) -> None:
    """Emit paired scores and a diagnostic by date, without source observations."""
    metrics = csv.writer(stdout, lineterminator="\n")
    header = (
        "cohort",
        "regime",
        "model",
        "eligible",
        "valid",
        "paired",
        "lower",
        "upper",
        "longest",
        "coverage",
        "pinball",
        "width",
        "interval_score",
        "pass",
    )
    metrics.writerow(header)
    with (
        trace.open("x", newline="") as stream,
        additional.open("x", newline="") as offset,
    ):
        diagnostics = csv.writer(stream, lineterminator="\n")
        diagnostics.writerow(
            ("cohort", "target", "arch", "persistence", "warnings", "quantile")
        )
        sensitivity = csv.writer(offset, lineterminator="\n")
        sensitivity.writerow(header)
        for cohort, rows in samples.items():
            for case in rows:
                diagnostics.writerow(
                    (
                        cohort,
                        period(case.q),
                        case.arch.status,
                        case.arch.persistence,
                        "|".join(case.arch.warnings),
                        "crossed" if case.quantile is None else "ok",
                    )
                )
            metrics.writerows(_summary(cohort, rows, True))
            sensitivity.writerows(_summary(cohort, rows, False))


if __name__ == "__main__":
    results = dict(revised_cases(Path(argv[1])))
    results["OECD_FR"] = historical(Path(argv[2]))
    report(results, Path(argv[3]), Path(argv[4]))
