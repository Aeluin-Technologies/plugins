"""Reconcile business demography and structural statistics across four input vintages."""

import csv
import hashlib
import math
import re
import sys
import tempfile
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

import duckdb
from national import farm_counts
from snapshot import materialize
from source import digest

_YEARS = range(2010, 2024)
_DEMOGRAPHY = frozenset(
    "K64 K65 K66 P Q86 Q87_Q88 R90-R92 R93 S94 S95 S96".split()
)
_RATIO = {"A01": 5, "A02": 5, "A03": 3, "K64": 50, "K65": 20, "K66": 15}
type Cells = dict[tuple[str, str, int], float]


def complete(
    sector: str, known: dict[int, int], employees: list[float]
) -> tuple[list[int], str]:
    """Record the source and imputation method for each annual sector count."""
    if len(employees) != len(_YEARS) or not set(known).issubset(_YEARS):
        raise ValueError("invalid annual axis")
    if len(known) == len(_YEARS):
        return [known[year] for year in _YEARS], "O" * len(_YEARS)
    if len(known) >= 4:
        mask = "".join(
            "O" if y in known else "I" if min(known) < y < max(known) else "E"
            for y in _YEARS
        )
        return farm_counts(known), mask
    counts = [
        known.get(year, max(1, round(jobs / _RATIO.get(sector, 10))))
        for year, jobs in zip(_YEARS, employees, strict=True)
    ]
    return counts, "".join("O" if year in known else "F" for year in _YEARS)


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
            COPY (SELECT nace,regex FROM read_parquet(?) WHERE nace NOT IN ('T','U','L68A') ORDER BY nace)
            TO ? (FORMAT CSV,HEADER FALSE)
        """,
            [str(work / name) for name in ("nace64.parquet", "lookup.csv")],
        )
        _ = connection.execute(
            """
            COPY (SELECT geo,nace_r2,time,value
                  FROM read_parquet(?) WHERE geo IN ('FR','IT') AND time BETWEEN '2010' AND '2023'
                    AND na_item='SAL_DC' AND unit='THS_PER' AND freq='A')
            TO ? (FORMAT CSV,HEADER FALSE)
        """,
            [
                str(work / name)
                for name in ("nama_10_a64_e.parquet", "labor.csv")
            ],
        )
        for table, item in (
            ("sbs_na_sca_r2", "V11110"),
            ("sbs_ovw_act", "ENT_NR"),
            ("bd_9ac_l_form_r2", "V11910"),
            ("bd_l_form", "ENT_NR"),
        ):
            old = table.endswith("_r2")
            src = str(work / (table + ".parquet"))
            _ = connection.execute(
                "COPY (SELECT DISTINCT nace_r2 FROM read_parquet(?)) TO ? (FORMAT CSV,HEADER FALSE)",
                [src, str(work / (table + ".codes"))],
            )
            field = "indic_sb" if old else "indic_sbs"
            legal = "AND leg_form='TOTAL'" if table.startswith("bd") else ""
            _ = connection.execute(
                f"""
                COPY (SELECT geo,nace_r2,time,value FROM read_parquet(?)
                      WHERE geo IN ('FR','IT') AND time BETWEEN ? AND ? AND {field}=? {legal})
                TO ? (FORMAT CSV,HEADER FALSE)
            """,
                [
                    src,
                    "2010" if old else "2021",
                    "2020" if old else "2023",
                    item,
                    str(work / (table + ".csv")),
                ],
            )


def _sector_rows(work: Path, lookup: dict[str, str]) -> Cells:
    groups: dict[tuple[str, str, int], list[float]] = defaultdict(list)
    for table in (
        "sbs_na_sca_r2",
        "sbs_ovw_act",
        "bd_9ac_l_form_r2",
        "bd_l_form",
    ):
        demography = table.startswith("bd")
        with (work / (table + ".codes")).open(newline="") as stream:
            direct = {row[0] for row in csv.reader(stream)}
        mapping: dict[str, str] = {}
        for code in direct:
            for sector, pattern in lookup.items():
                if demography != (sector in _DEMOGRAPHY):
                    continue
                if code == sector:
                    mapping[code] = sector
                elif (
                    sector not in direct
                    and code not in lookup
                    and re.fullmatch(pattern, code)
                ):
                    if (demography and re.fullmatch("[A-Z][0-9]{3}", code)) or (
                        not demography and sector in ("O", "P", "Q")
                    ):
                        continue
                    if code in mapping:
                        raise ValueError("overlapping classification")
                    mapping[code] = sector
        seen: set[tuple[str, str, int]] = set()
        with (work / (table + ".csv")).open(newline="") as stream:
            for country, code, date, value in csv.reader(stream):
                if code not in mapping or not value:
                    continue
                if (country, code, int(date)) in seen:
                    raise ValueError("duplicate business observation")
                seen.add((country, code, int(date)))
                groups[country, mapping[code], int(date)].append(float(value))
    return {key: math.fsum(values) for key, values in groups.items()}


def _rebuild(work: Path) -> tuple[str, str]:
    _records(work)
    with (work / "lookup.csv").open(newline="") as stream:
        lookup = {key: expr for key, expr in csv.reader(stream)}
    if len(lookup) != 62:
        raise ValueError("unexpected classification")
    jobs: Cells = {}
    with (work / "labor.csv").open(newline="") as stream:
        for country, sector, date, value in csv.reader(stream):
            if sector not in lookup:
                continue
            key = country, sector, int(date)
            if key in jobs:
                raise ValueError("duplicate employment record")
            jobs[key] = float(value) * 1000 if value else 100.0
    data = _sector_rows(work, lookup)
    masks: list[str] = []
    vectors: list[str] = []
    for country in ("FR", "IT"):
        matrix: list[list[int]] = []
        for sector in lookup:
            annual = [jobs[country, sector, year] for year in _YEARS]
            values = {
                y: data[country, sector, y]
                for y in _YEARS
                if (country, sector, y) in data
            }
            if not all(v.is_integer() for v in values.values()):
                raise ValueError("non-integral firm count")
            counts, mask = complete(
                sector, {y: int(v) for y, v in values.items()}, annual
            )
            matrix.append(counts)
            masks.append(f"{country}\t{sector}\t{mask}\n")
        for i, year in enumerate(_YEARS):
            commitment = digest([float(row[i]) for row in matrix], True)
            vectors.append(f"{country}\t{year}\t{commitment}\n")
    return "".join(masks), "".join(vectors)


def reconstruct(archive: Path) -> tuple[str, str]:
    """Only derived method masks and commitments leave the private workspace."""
    if version("duckdb") != "2.0.0":
        raise ValueError("pinned DuckDB 2.0.0 required")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory) / "tables"
        hashes = materialize(archive, work)
        manifest = "".join(f"{key}\t{value}\n" for key, value in hashes.items())
        if manifest != Path(__file__).with_name("raw_checksums.tsv").read_text(
            encoding="ascii"
        ):
            raise ValueError("unexpected table inventory")
        return _rebuild(work)


if __name__ == "__main__":
    mask, hashes = reconstruct(Path(sys.argv[1]))
    for name, payload in (
        ("business_mask.tsv", mask),
        ("business.tsv", hashes),
    ):
        with (Path(sys.argv[2]) / name).open("x", encoding="ascii") as output:
            _ = output.write(payload)
        print(name, hashlib.sha256(payload.encode()).hexdigest())
