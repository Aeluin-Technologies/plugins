"""Extract only reviewed byte ranges from the exact pinned solver."""

import sys
from hashlib import sha256
from pathlib import Path

_ORIGINAL = "6eaab3e95df087945381cb7f5c77e18628b14b95fb7b4031f026ccc8c8eda36d"
_KERNEL = "9cb9dbe588ef282aca3a3b1b10c02e728a0bd88f89634ac7b93d73f3b8a82dd6"


def verify(payload: bytes) -> None:
    """Reject any kernel other than the two manually reviewed source ranges."""
    if len(payload) != 3170 or sha256(payload).hexdigest() != _KERNEL:
        raise ValueError("Snowdrop kernel digest mismatch")


def extract(payload: bytes) -> bytes:
    """Keep author notice, numerical imports and one unmodified solver."""
    if len(payload) != 11340 or sha256(payload).hexdigest() != _ORIGINAL:
        raise ValueError("Snowdrop source digest mismatch")
    lines = payload.splitlines(keepends=True)
    kernel = b"".join(lines[:10] + lines[167:253])
    verify(kernel)
    return kernel


if __name__ == "__main__":
    with Path(sys.argv[1]).open("rb") as stream:
        result = extract(stream.read(11341))
    Path(sys.argv[2]).write_bytes(result)
