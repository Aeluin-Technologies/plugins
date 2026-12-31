"""Verify the complete February release and materialize its fixed Parquet inventory."""

import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SIZE = 1_025_923_434
SHA256 = "5adf593e9e9265e97e251d7afce132038181814c83c3a7d0e828d0e4ca0ba39b"
_MD5 = "ac6467f8b00924a5a918257d98582a71"
_BLOCK = 1024**2
_PREFIX = "data/010_eurostat_tables/"
_TABLES = frozenset(
    """
bd_9ac_l_form_r2 bd_l_form cens_11an_r2 ef_m_farmleg gov_10a_exp gov_10a_main
gov_10q_ggdebt gov_10q_ggnfa irt_st_a irt_st_q nace64 naio_10_fcp_ii1
naio_10_fcp_ii2 naio_10_fcp_ii3 naio_10_fcp_ii4 nama_10_a10 nama_10_a64
nama_10_a64_e nama_10_an6 nama_10_gdp nama_10_nfa_st nama_10_pe namq_10_a10
namq_10_gdp namq_10_pe nasa_10_nf_tr nasq_10_f_bs nasq_10_nf_tr
sbs_na_sca_r2 sbs_ovw_act une_rt_a une_rt_a_h une_rt_q une_rt_q_h
""".split()
)
_PARQUET = {name + ".parquet" for name in _TABLES}
_TSV = {name + ".tsv" for name in _TABLES if name != "nace64"}


def check_entry(item: ZipInfo) -> str:
    """Accept only flat named regular members under the published directory."""
    name = item.filename.removeprefix(_PREFIX)
    if (
        item.filename != _PREFIX + name
        or item.orig_filename != item.filename
        or name not in _PARQUET | _TSV
        or item.flag_bits
        or item.external_attr >> 16 != 0o100644
        or item.compress_type != ZIP_DEFLATED
    ):
        raise ValueError("unexpected archive entry")
    cap = 71_560_463 if name in _PARQUET else 524_595_485
    if not 0 < item.file_size <= cap:
        raise ValueError("unexpected uncompressed member size")
    return name


def _inventory(data: ZipFile) -> dict[str, ZipInfo]:
    entries = data.infolist()
    if (
        len(entries) != 68
        or sum(item.file_size for item in entries) != 3_757_596_935
    ):
        raise ValueError("incorrect February archive inventory")
    by_name: dict[str, ZipInfo] = {}
    for item in entries:
        if (
            item.filename == _PREFIX
            and item.is_dir()
            and item.file_size == 0
            and item.external_attr >> 16 == 0o40755
        ):
            continue
        name = check_entry(item)
        if name in by_name:
            raise ValueError("repeated archive entry")
        by_name[name] = item
    if (
        by_name.keys() != _PARQUET | _TSV
        or sum(by_name[name].file_size for name in _PARQUET) != 585_810_414
    ):
        raise ValueError("incomplete raw table set")
    return by_name


def _inflate(data: ZipFile, tables: Path) -> dict[str, str]:
    entries = _inventory(data)
    tables.mkdir(parents=True, exist_ok=False)
    hashes: dict[str, str] = {}
    for name in sorted(_PARQUET):
        entry = entries[name]
        remaining = entry.file_size
        checksum = hashlib.sha256()
        with data.open(entry) as source, (tables / name).open("xb") as target:
            while block := source.read(min(remaining + 1, _BLOCK)):
                remaining -= len(block)
                if remaining < 0:
                    raise ValueError("uncompressed member too large")
                checksum.update(block)
                _ = target.write(block)
        if remaining:
            raise ValueError("truncated archive member")
        hashes[name] = checksum.hexdigest()
    return hashes


def materialize(archive: Path, tables: Path) -> dict[str, str]:
    """Use a private fresh output path and immutable operator-owned input."""
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    with archive.open("rb") as stream:
        if stream.seek(0, 2) != SIZE:
            raise ValueError("unexpected archive length")
        _ = stream.seek(0)
        remaining = SIZE
        while remaining:
            block = stream.read(min(_BLOCK, remaining))
            if not block:
                raise ValueError("incomplete archive")
            sha.update(block)
            md5.update(block)
            remaining -= len(block)
        if (
            stream.read(1)
            or md5.hexdigest() != _MD5
            or sha.hexdigest() != SHA256
        ):
            raise ValueError("archive hash mismatch")
        _ = stream.seek(0)
        with ZipFile(stream) as data:
            return _inflate(data, tables)
