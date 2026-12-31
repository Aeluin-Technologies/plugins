"""Extract only pinned INSEE Niveaux cells with an isolated xlrd wheel."""

import sys
from hashlib import sha256
from importlib import import_module
from math import isfinite
from pathlib import Path
from typing import Protocol, runtime_checkable

_PINS = {
    "t_prod_vol.xls": "ee66f0c3d3fb4b923f2aae1705eac8dce5868d75ffc1d9729e0631cc2ccabf79",
    "t_prod_val.xls": "857942b4c9c233bbbfd395243a23d345847f8d51c04407959f949b80bdb35fe5",
    "t_imports_vol.xls": "b435e05a7257ca25db0988e076c94f053c84d8dfe36d1b1ad8ac4cee99304200",
    "t_imports_val.xls": "fab136f962dae07be88e99b8017919d8dd690aa2034ed0e4cbcdc474ed39cc23",
}


class _Sheet(Protocol):
    def cell_value(self, row: int, col: int) -> object: ...


class _Book(Protocol):
    def sheet_by_name(self, name: str) -> _Sheet: ...


@runtime_checkable
class _Reader(Protocol):
    __version__: str

    def open_workbook(self, *, file_contents: bytes) -> _Book: ...


def _sheet(folder: Path, name: str, reader: _Reader) -> _Sheet:
    with (folder / name).open("rb") as source:
        payload = source.read(1_048_577)
    if sha256(payload).hexdigest() != _PINS[name]:
        raise ValueError("Unrecognized workbook")
    sheet = reader.open_workbook(file_contents=payload).sheet_by_name("Niveaux")
    if (
        "CVS-CJO" not in str(sheet.cell_value(1, 0))
        or sheet.cell_value(2, 1) != "Milliards d'euros"
    ):
        raise ValueError("Adjustment or unit mismatch")
    if name.startswith("t_prod"):
        if str(sheet.cell_value(4, 22)).strip() != "TOTAL":
            raise ValueError("Expected total production")
    elif sheet.cell_value(7, 5) != "C2" or sheet.cell_value(7, 2) != "DE":
        raise ValueError("Unexpected import categories")
    return sheet


def extract(folder: Path) -> str:
    """Emit deterministic decimal round trips without rounding the XLS binary64 cells."""
    reader = import_module("xlrd")
    if not isinstance(reader, _Reader) or reader.__version__ != "2.0.2":
        raise RuntimeError("Expected xlrd 2.0.2")
    yq, yv, mq, mv = (_sheet(folder, name, reader) for name in _PINS)
    result = [
        "period,output_volume,output_value,c2_volume,c2_value,de_volume,de_value"
    ]
    for index in range(124):
        period = f"{1995 + index // 4}T{index % 4 + 1}"
        row = 192 + index
        fields = [period.replace("T", "-Q")]
        for sheet, col in (
            (yq, 22),
            (yv, 22),
            (mq, 5),
            (mv, 5),
            (mq, 2),
            (mv, 2),
        ):
            value = sheet.cell_value(row, col)
            if (
                sheet.cell_value(row, 0) != period
                or not isinstance(value, float)
                or not isfinite(value)
                or value <= 0
            ):
                raise ValueError("Misaligned or invalid published level")
            fields.append(repr(value))
        result.append(",".join(fields))
    return "\n".join(result) + "\n"


if __name__ == "__main__":
    sys.stdout.write(extract(Path(sys.argv[1])))
