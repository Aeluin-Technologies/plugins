"""Immutable observation identity and strict point-in-time selection."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from re import fullmatch

type Dimensions = tuple[tuple[str, str], ...]
type Key = tuple[str, Dimensions, str]


def instant(value: datetime) -> datetime:
    """Normalize absolute instants and reject local times without an offset."""
    if value.utcoffset() is None:
        raise ValueError("timezone required")
    return value.astimezone(UTC)


def validate_period(frequency: str, period: str) -> None:
    """Require the SDMX period encoding for the declared frequency."""
    patterns = {
        "M": r"[1-9][0-9]{3}-(?:0[1-9]|1[0-2])",
        "Q": r"[1-9][0-9]{3}-Q[1-4]",
        "A": r"[1-9][0-9]{3}",
    }
    pattern = patterns.get(frequency)
    if not pattern or not fullmatch(pattern, period):
        raise ValueError("invalid reference period")


@dataclass(frozen=True, slots=True)
class Observation:
    """One source observation, including missing values and unresolved release metadata.

    A provider revision identifier is opaque. It cannot order publications.
    Never backdate a current snapshot with its reference period or LAST UPDATE.
    """

    dataflow: str
    dimensions: Dimensions
    period: str
    value: Decimal | None
    flag: str
    confidentiality: str
    source_updated: str
    acquired_at: datetime
    payload_sha256: str
    structure_sha256: str | None = None
    published_at: datetime | None = None
    vintage: str | None = None
    revision: str | None = None

    def __post_init__(self) -> None:
        dims = dict(self.dimensions)
        if (
            len(dims) != len(self.dimensions)
            or not dims.get("geo")
            or not dims.get("unit")
        ):
            raise ValueError("invalid series dimensions")
        validate_period(dims.get("freq", ""), self.period)
        if self.value is not None and not self.value.is_finite():
            raise ValueError("nonfinite value")
        for digest in (self.payload_sha256, self.structure_sha256):
            if digest is not None and not fullmatch("[0-9a-f]{64}", digest):
                raise ValueError("invalid source digest")
        object.__setattr__(self, "acquired_at", instant(self.acquired_at))
        if self.published_at is not None:
            object.__setattr__(self, "published_at", instant(self.published_at))
        elif self.vintage is not None or self.revision is not None:
            raise ValueError(
                "archive identity needs a documented publication time"
            )

    @property
    def key(self) -> Key:
        """Identity across provider revisions of the same observation."""
        return self.dataflow, self.dimensions, self.period

    @property
    def geo(self) -> str:
        """Exact geographic perimeter, including union membership version."""
        return dict(self.dimensions)["geo"]


def as_of(
    observations: Iterable[Observation], cutoff: datetime
) -> tuple[Observation, ...]:
    """Select the latest eligible observation for each series period.

    Require both acquisition and any explicit release by cutoff. An older
    archived publication arriving late cannot displace a newer one. Reject
    mixed clocks or conflicting releases rather than using input order.
    """
    when = instant(cutoff)
    latest: dict[Key, Observation] = {}
    seen: dict[tuple[Key, datetime], Observation] = {}
    for obs in observations:
        release = obs.published_at or obs.acquired_at
        if max(obs.acquired_at, release) > when:
            continue
        if seen.setdefault((obs.key, release), obs) != obs:
            raise ValueError("ambiguous simultaneous revisions")
        current = latest.get(obs.key)
        if current is not None:
            if (current.published_at is None) != (obs.published_at is None):
                raise ValueError("cannot order archived and undated revisions")
            if release <= (current.published_at or current.acquired_at):
                continue
        latest[obs.key] = obs
    return tuple(latest[key] for key in sorted(latest))
