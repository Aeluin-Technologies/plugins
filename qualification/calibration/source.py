"""Verify fixed Zenodo ZIP slices and derive 2019 reference digests offline."""

import csv
import hashlib
import math
import struct
import sys
import tempfile
import zlib
from importlib.metadata import version
from pathlib import Path

import duckdb

_MEMBERS = {
    "nace64": (
        78261480,
        78265250,
        5413,
        "a484e154dfbe865cfb8d295f0c7316ed80141e2a85fb77b346239ff42429104b",
    ),
    "nama_10_a64": (
        497695675,
        533861093,
        43875181,
        "eb2b3f325a40fe5ef8af4c66a3247b8dda9688cb715da5eb8e938f5a3d3c5a8e",
    ),
    "nama_10_a64_e": (
        846796672,
        851064856,
        5216423,
        "ac24d2311b2ecbc96bf53f6a0c277622656401ab2d895241e0ea31274cfce18d",
    ),
}
_TWENTY = "AT BE BG HR CY CZ DK EE FI DE EL HU IT LV NL PT RO SK SI ES".split()
_SEVEN = "AT CZ DK EL FI LV SK".split()


def member(directory: Path, table: str) -> bytes:
    """Check length and SHA-256 before bounded inflation of a single ZIP member."""
    start, end, size, expected = _MEMBERS[table]
    with (directory / (table + ".slice")).open("rb") as stream:
        raw = stream.read(end - start + 2)
    if (
        len(raw) != end - start + 1
        or hashlib.sha256(raw).hexdigest() != expected
    ):
        raise ValueError("unapproved archive member")
    name_size = int.from_bytes(raw[26:28], "little")
    offset = 30 + name_size + int.from_bytes(raw[28:30], "little")
    expected_name = f"data/010_eurostat_tables/{table}.parquet".encode()
    if raw[30 : 30 + name_size] != expected_name or raw[8:10] != b"\x08\x00":
        raise ValueError("unexpected ZIP header")
    decoder = zlib.decompressobj(-15)
    payload = decoder.decompress(raw[offset:], size + 1)
    if (
        len(payload) != size
        or not decoder.eof
        or decoder.unused_data
        or zlib.crc32(payload) != int.from_bytes(raw[14:18], "little")
    ):
        raise ValueError("invalid Parquet member")
    return payload


def digest(values: list[float], exact: bool) -> str:
    """Preserve direct binary64 measures and round aggregate sums to whole euros."""
    result = hashlib.sha256()
    for value in values:
        result.update(
            struct.pack("<d", value)
            if exact
            else struct.pack("<q", round(value * 1e6))
        )
    return result.hexdigest()


def extract(directory: Path) -> dict[tuple[str, str, str], float]:
    """Decode only pinned Parquet data in a fresh private workspace."""
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for table in _MEMBERS:
            (work / (table + ".parquet")).write_bytes(member(directory, table))
        with duckdb.connect(config={"threads": 1}) as connection:
            _ = connection.execute(
                """
                COPY (
                  WITH source AS (
                    SELECT * FROM read_parquet(?) WHERE unit='CP_MEUR' AND na_item IN ('D11','P1','P51C')
                    UNION ALL
                    SELECT * FROM read_parquet(?) WHERE unit='THS_PER' AND na_item='SAL_DC'
                  )
                  SELECT geo, na_item, nace_r2, value
                  FROM source
                  WHERE freq='A' AND time='2019'
                  AND ((nace_r2 IN (SELECT nace FROM read_parquet(?))
                        AND nace_r2 NOT IN ('T','U','L68A'))
                       OR (geo='FR' AND na_item='P51C' AND nace_r2='TOTAL'))
                ) TO ? (FORMAT CSV, HEADER FALSE)
            """,
                [
                    str(work / name)
                    for name in (
                        "nama_10_a64.parquet",
                        "nama_10_a64_e.parquet",
                        "nace64.parquet",
                        "selected.csv",
                    )
                ],
            )
        values: dict[tuple[str, str, str], float] = {}
        with (work / "selected.csv").open(newline="") as stream:
            for country, item, sector, value in csv.reader(stream):
                if country not in (*_TWENTY, *_SEVEN, "FR"):
                    continue
                key = country, item, sector
                if key in values:
                    raise ValueError("ambiguous cell")
                values[key] = float(value) if value else math.nan
        return values


def fingerprints(directory: Path) -> dict[str, str]:
    """Fail on any missing or ambiguous selected cell. Return only aggregate hashes."""
    if version("duckdb") != "2.0.0":
        raise ValueError("use the pinned DuckDB 2.0.0 operator environment")
    cells = extract(directory)
    sectors = sorted(s for c, item, s in cells if c == "FR" and item == "D11")
    if len(sectors) != 62:
        raise ValueError("incomplete sector coverage")
    result: dict[str, str] = {}
    for country in ("FR", "IT"):
        for field, item in (
            ("employees", "SAL_DC"),
            ("wages_by_sector", "D11"),
        ):
            scale = 1000 if item == "SAL_DC" else 1
            values = [cells[country, item, s] * scale for s in sectors]
            if not all(map(math.isfinite, values)):
                raise ValueError("missing labor cell in reference vintage")
            result[country + "_" + field] = digest(values, True)
    result["FR_total"] = digest([cells["FR", "P51C", "TOTAL"]], False)
    for group, suffix in [(_TWENTY, "_eu20"), (_SEVEN, "_eu7"), (["IT"], "")]:
        for item, field in (
            ("P1", "nominal_nace64_output"),
            ("P51C", "nace64_capital_consumption"),
        ):
            if suffix == "_eu7" and item == "P51C":
                continue
            values = [
                math.fsum(cells[c, item, s] for c in group) for s in sectors
            ]
            result[field + suffix] = digest(values, False)
    return result


if __name__ == "__main__":
    for key, value in fingerprints(Path(sys.argv[1])).items():
        print(key, value, sep="\t")
