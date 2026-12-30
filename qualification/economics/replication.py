"""Check 41 monetary responses against the pinned MMB Excel workbook."""

from hashlib import sha256
from math import isfinite
from pathlib import Path
from struct import pack, unpack, unpack_from
from sys import argv

from galadril_plugins.economics.dsge import Policy, smets_wouters

PIN = "14d8c105c64804cb35c09791540de515e931039ae9774c39ced03437b9ac1109"


def _cells(data: bytes) -> dict[tuple[int, int], float]:
    if len(data) != 24064 or sha256(data).hexdigest() != PIN:
        raise ValueError("unrecognized workbook")
    # For this exact digest only, CFB sectors 0..27 are contiguous.
    # Sheet one occupies BIFF records at bytes [3333, 11048).
    cursor = 3333
    cells: dict[tuple[int, int], float] = {}
    while cursor < 11048:
        tag, size = unpack_from("<HH", data, cursor)
        body = cursor + 4
        cursor = body + size
        if tag not in (0x203, 0xBD):
            continue
        row, col = unpack_from("<HH", data, body)
        if tag == 0x203:
            cells[row, col] = float(unpack_from("<d", data, body + 6)[0])
        else:
            # MULRK records in this workbook carry compressed floating
            # values, each prefixed by a two-byte format identifier.
            for i, offset in enumerate(range(body + 6, cursor - 2, 6)):
                bits = int.from_bytes(data[offset : offset + 4], "little")
                if bits & 2:
                    raise ValueError("unexpected integer record")
                raw = pack("<II", 0, bits & ~3)
                cells[row, col + i] = float(unpack("<d", raw)[0]) / (
                    100 if bits & 1 else 1
                )
    return cells


def check(path: Path) -> tuple[float, ...]:
    """Return max absolute discrepancies for inflation, gap and annual rate."""
    cells = _cells(path.read_bytes())
    shocks = smets_wouters(41, 400 * 0.0808 * 3.1479, Policy.MMB)
    errors = [0.0, 0.0, 0.0]
    if len(shocks) != 41:
        raise ValueError("incomplete path")
    for row, response in enumerate(shocks, 6):
        actual = (
            response.inflation_yoy_pp,
            response.output_gap_pct,
            response.policy_annualized_pp,
        )
        for k, value in enumerate(actual):
            if not isfinite(value):
                raise ValueError("nonfinite response")
            errors[k] = max(errors[k], abs(value - cells[row, 2 * k]))
    return tuple(errors)


if __name__ == "__main__":
    discrepancies = check(Path(argv[1]))
    print(discrepancies)
    if max(discrepancies) > 0.000051:
        raise SystemExit(1)
