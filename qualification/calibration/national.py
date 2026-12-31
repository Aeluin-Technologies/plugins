"""Reconstruct selected FIGARO, asset and farm records from the verified ZIP."""

import csv
import math
import sys
import tempfile
from bisect import bisect_right
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path

import duckdb
from snapshot import materialize
from source import digest

_COMPONENTS = {
    "D1": "compensation_employees",
    "D21X31": "taxes_products",
    "D29X39": "taxes_production",
    "B2A3G": "operating_surplus",
}


def farm_counts(points: dict[int, int]) -> list[int]:
    """Apply piecewise linear interpolation and boundary extrapolation to survey years."""
    if len(points) < 2:
        raise ValueError("insufficient agricultural survey dates")
    keys = sorted(points)
    counts: list[int] = []
    for year in range(2010, 2024):
        index = max(1, min(bisect_right(keys, year), len(keys) - 1))
        left, right = keys[index - 1], keys[index]
        fraction = Fraction(year - left, right - left)
        counts.append(
            max(
                1,
                round(points[left] + fraction * (points[right] - points[left])),
            )
        )
    return counts


def _records(work: Path) -> None:
    with duckdb.connect(
        config={
            "threads": 1,
            "memory_limit": "256MB",
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
        }
    ) as connection:
        _ = connection.execute(
            """
            COPY (
              WITH industries AS (
                SELECT nace_figaro FROM read_parquet(?) WHERE nace NOT IN ('T','U','L68A')
              )
              SELECT c_dest,ind_use,ind_ava,count(*),count(value),count(distinct c_orig),sum(value)
              FROM read_parquet(?)
              WHERE time='2019' AND unit='MIO_EUR' AND c_dest IN ('FR','IT')
                AND ind_use IN (SELECT nace_figaro FROM industries)
                AND (ind_ava IN (SELECT nace_figaro FROM industries)
                     OR ind_ava IN ('D1','D21X31','D29X39','B2A3G'))
              GROUP BY c_dest,ind_use,ind_ava ORDER BY c_dest,ind_use,ind_ava
            ) TO ? (FORMAT CSV,HEADER FALSE)
        """,
            [
                str(work / name)
                for name in (
                    "nace64.parquet",
                    "naio_10_fcp_ii3.parquet",
                    "flows.csv",
                )
            ],
        )
        _ = connection.execute(
            """
            COPY (
              SELECT geo,asset10,value FROM read_parquet(?)
              WHERE time='2019' AND unit='CRC_MEUR' AND nace_r2='TOTAL'
                AND geo IN ('FR','IT') AND asset10 IN ('N11N','N111N')
            ) TO ? (FORMAT CSV,HEADER FALSE)
        """,
            [
                str(work / name)
                for name in ("nama_10_nfa_st.parquet", "stocks.csv")
            ],
        )
        _ = connection.execute(
            """
            COPY (
              SELECT geo,time,sum(value) FROM read_parquet(?)
              WHERE geo IN ('FR','IT') AND time BETWEEN '2010' AND '2023'
                AND statinfo='TOTAL' AND unit='HLD' AND leg_form='TOTAL'
                AND so_eur='TOTAL' AND uaarea='TOTAL'
              GROUP BY geo,time HAVING count(value)>0
            ) TO ? (FORMAT CSV,HEADER FALSE)
        """,
            [
                str(work / name)
                for name in ("ef_m_farmleg.parquet", "farms.csv")
            ],
        )


def _nation(work: Path, country: str) -> dict[str, str]:
    groups: dict[str, list[float]] = {
        field: [] for field in _COMPONENTS.values()
    }
    groups["intermediate_consumption"] = []
    with (work / "flows.csv").open(newline="") as stream:
        for code, _, supplier, n, valid, origins, value in csv.reader(stream):
            if code != country:
                continue
            components = supplier in _COMPONENTS
            if (
                n != valid
                or int(n) != (1 if components else 50)
                or (not components and origins != n)
                or not math.isfinite(float(value))
            ):
                raise ValueError("incomplete FIGARO group")
            groups[
                _COMPONENTS.get(supplier, "intermediate_consumption")
            ].append(float(value))
    for field, values in groups.items():
        if len(values) != (
            62**2 if field == "intermediate_consumption" else 62
        ):
            raise ValueError("incomplete sector coverage")
    with (work / "stocks.csv").open(newline="") as stream:
        for code, asset, value in csv.reader(stream):
            if code == country:
                groups.setdefault(asset, []).append(float(value))
    if any(len(groups[key]) != 1 for key in ("N11N", "N111N")):
        raise ValueError("missing or duplicate aggregate")
    with (work / "farms.csv").open(newline="") as stream:
        points = {
            int(year): int(Fraction(value))
            for code, year, value in csv.reader(stream)
            if code == country
        }
    if set(points) != (
        {2010, 2013, 2016, 2020, 2023}
        if country == "FR"
        else {2010, 2013, 2016, 2020}
    ):
        raise ValueError("unexpected agricultural survey coverage")
    result = {
        country + "_" + key: digest(values, False)
        for key, values in groups.items()
    }
    result[country + "_agriculture"] = digest(list(farm_counts(points)), True)
    return result


def national(archive: Path) -> dict[str, str]:
    """Emit only digests. Source and temporary intermediates remain private."""
    if version("duckdb") != "2.0.0":
        raise ValueError("pinned DuckDB 2.0.0 required")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder) / "tables"
        hashes = materialize(archive, work)
        manifest = "".join(f"{key}\t{value}\n" for key, value in hashes.items())
        if manifest != Path(__file__).with_name("raw_checksums.tsv").read_text(
            encoding="ascii"
        ):
            raise ValueError("unexpected table inventory")
        _records(work)
        return _nation(work, "FR") | _nation(work, "IT")


if __name__ == "__main__":
    for key, value in national(Path(sys.argv[1])).items():
        print(key, value, sep="\t")
