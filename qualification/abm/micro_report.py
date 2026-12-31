"""Recompute the aggregate heterogeneous-agent comparisons from attested stdout."""

import itertools
import math
import statistics
import sys
from collections.abc import Iterable
from dataclasses import dataclass

type Key = tuple[str, int, int, int, int]
type Panel = dict[Key, dict[str, float]]
_COUNTRIES = ("FR", "IT")
_SCALES = (10000, 1000)
_SEEDS = (1729, 1730, 1731)
_METRICS: tuple[str, ...] = (
    "gdp",
    "worker_gini",
    "firm_gini",
    "switches",
    "cross",
    "routes",
    "events",
    "repeats",
    "backlog",
    "charge",
    "high_debt",
    "low_debt",
    "small_jobs",
    "large_jobs",
)
_DESIGN = frozenset(
    itertools.product(_COUNTRIES, _SCALES, _SEEDS, (0, 2500), (0, 25))
)


@dataclass(frozen=True, slots=True)
class Contrast:
    """Three matched draws. Endpoints are levels and effects are changes."""

    baseline: float
    rate: float
    minimum: float
    maximum: float
    rule: float
    interaction: float


def panel(lines: Iterable[str]) -> Panel:
    """Require one finite, internally consistent observation per design cell."""
    result: Panel = {}
    for line in lines:
        if not line.startswith("MICRO\t"):
            continue
        _, country, scale, seed, cap, shock, *values = line.rstrip(
            "\r\n"
        ).split("\t")
        key = (country, int(scale), int(seed), int(cap), int(shock))
        if key not in _DESIGN or key in result:
            raise ValueError("unexpected or repeated experiment")
        record = dict(zip(_METRICS, map(float, values), strict=True))
        if not all(map(math.isfinite, record.values())) or record["gdp"] <= 0:
            raise ValueError("invalid level")
        if (
            not all(
                0 <= record[k] <= 1
                for k in (
                    "worker_gini",
                    "firm_gini",
                    "backlog",
                    "high_debt",
                    "low_debt",
                )
            )
            or not 0 <= record["cross"] <= record["switches"] <= 1
        ):
            raise ValueError("invalid share")
        if (
            min(record["events"], record["routes"], record["repeats"]) < 0
            or not record["repeats"].is_integer()
        ):
            raise ValueError("invalid count")
        result[key] = record
    if result.keys() != _DESIGN:
        raise ValueError("missing experiments")
    return result


def paired(rows: Panel, country: str, scale: int, metric: str) -> Contrast:
    """Compute each contrast before pooling seeds, using relative changes for GDP."""

    def effect(new: float, old: float) -> float:
        return new / old - 1 if metric == "gdp" else new - old

    base: list[float] = []
    rates: list[float] = []
    rules: list[float] = []
    interaction: list[float] = []
    for seed in _SEEDS:
        native, rate, rule, both = (
            rows[country, scale, seed, cap, shock][metric]
            for cap, shock in ((0, 0), (0, 25), (2500, 0), (2500, 25))
        )
        base.append(native)
        rates.append(effect(rate, native))
        rules.append(effect(rule, native))
        interaction.append(effect(both, rule) - rates[-1])
    return Contrast(
        statistics.fmean(base),
        statistics.fmean(rates),
        min(rates),
        max(rates),
        statistics.fmean(rules),
        statistics.fmean(interaction),
    )


if __name__ == "__main__":
    data = panel(sys.stdin)
    print(
        "country scale metric baseline rate min_rate max_rate rule interaction"
    )
    for nation, denominator, name in itertools.product(
        _COUNTRIES, _SCALES, _METRICS
    ):
        summary = paired(data, nation, denominator, name)
        print(
            nation,
            denominator,
            name,
            summary.baseline,
            summary.rate,
            summary.minimum,
            summary.maximum,
            summary.rule,
            summary.interaction,
        )
