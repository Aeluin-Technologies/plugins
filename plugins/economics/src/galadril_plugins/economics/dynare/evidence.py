"""Immutable inert evidence. No archive extraction, filesystem lookup or execution."""

import re
from dataclasses import dataclass
from hashlib import sha256

PINS = frozenset(
    {
        "86ca85cd19328a38bd650d720ab0bbfef33a5841768f6bd8a531042050e35e6e",
        "09e7fe133e95427d287dafa198aba9da7441984a56c73e439c96535016a40986",
    }
)


@dataclass(frozen=True, slots=True)
class Acquisition:
    """An opaque .mod and companion blobs from a single authorized snapshot."""

    files: tuple[tuple[str, bytes], ...]

    @classmethod
    def capture(
        cls, source: bytes, companions: tuple[tuple[str, bytes], ...] = ()
    ) -> "Acquisition":
        """Preserve exact bytes, including macros and inactive code."""
        return cls((("model.mod", source), *sorted(companions)))

    def __post_init__(self) -> None:
        if not 1 <= len(self.files) <= 64 or self.files[0][0] != "model.mod":
            raise ValueError("Invalid source bundle")
        names: set[str] = set()
        total = 0
        for name, content in self.files:
            if (
                not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", name)
                or name.lower() in names
            ):
                raise ValueError("Invalid or colliding source name")
            names.add(name.lower())
            total += len(content)
            if type(content) is not bytes or not content or total > 8388608:
                raise ValueError("Invalid source bytes")

    @property
    def digest(self) -> str:
        """Hash ordered, length-framed names and fixed-width file digests."""
        digest = sha256(b"dynare.source.v1")
        for name, content in self.files:
            digest.update(bytes([len(name)]))
            digest.update(name.encode("ascii"))
            digest.update(sha256(content).digest())
        return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class Evidence:
    """Rejoin a released isolated response to its original capture.

    The host must authenticate the producer and every output digest. A local
    consistency check cannot attest origin or supply execution authority.
    """

    source: Acquisition
    source_digest: str
    executable: str
    original: bytes
    transformed: bytes
    dynamic: bytes

    def __post_init__(self) -> None:
        if (
            self.source_digest != self.source.digest
            or self.executable not in PINS
        ):
            raise ValueError("Mismatched or unknown Dynare provenance")
        if not all(
            type(data) is bytes and 0 < len(data) <= 1048576
            for data in (self.original, self.transformed, self.dynamic)
        ):
            raise ValueError("Invalid Dynare output size")

    @property
    def pins(self) -> tuple[str, ...]:
        """Source bundle, executable and original, transformed and Jacobian files."""
        return (
            self.source_digest,
            self.executable,
            *(
                sha256(data).hexdigest()
                for data in (self.original, self.transformed, self.dynamic)
            ),
        )
