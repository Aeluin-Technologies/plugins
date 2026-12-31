"""Reconcile DWA household groups to the separately supplied aggregate."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, localcontext

from ..sdmx import Observation, as_of
from ..sdmx.observations import Dimensions, validate_period

_GROUPS = ("B50", "D6", "D7", "D8", "D9", "D10")
_ALL = (*_GROUPS, "_Z")
_AREAS = ("FR", "I9", "I10")


def household_key(geo: str, group: str, *, shares: bool = False) -> Dimensions:
    """Canonical source dimensions for one approved household net wealth series."""
    if geo not in _AREAS or group not in (("T10", "B50") if shares else _ALL):
        raise ValueError("unapproved DWA area or group")
    return (
        ("freq", "Q"),
        ("geo", geo),
        ("ref_sector", "S14"),
        ("account_entry", "_Z" if shares else "N"),
        ("sto", "_Z" if shares else "LE"),
        ("instr_asset", "NWA"),
        ("dwa_grp", group),
        ("unit", "PT" if shares else "EUR"),
        ("valuation", "S"),
        ("transformation", "N"),
        ("unit_mult", "0" if shares else "6"),
    )


@dataclass(frozen=True, slots=True)
class WealthDistribution:
    """One reconciled quarter. Signed household balances stay in EUR millions."""

    geo: str
    period: str
    groups: tuple[tuple[str, Decimal], ...]
    total_millions: Decimal
    payload_sha256: str
    acquired_at: datetime

    def __post_init__(self) -> None:
        validate_period("Q", self.period)
        if (
            self.geo not in _AREAS
            or tuple(k for k, _ in self.groups) != _GROUPS
        ):
            raise ValueError("incomplete net wealth partition")
        if (
            not self.total_millions.is_finite()
            or self.total_millions <= 0
            or not all(v.is_finite() for _, v in self.groups)
        ):
            raise ValueError("invalid net wealth stock")
        if abs(self.residual_millions) > Decimal("0.05"):
            raise ValueError("net wealth groups do not reconcile")

    @property
    def residual_millions(self) -> Decimal:
        """Return the signed difference between the parts and published total."""
        with localcontext() as context:
            context.prec = 48
            return (
                sum((v for _, v in self.groups), Decimal(0))
                - self.total_millions
            )

    def share_percent(self, group: str) -> Decimal:
        """Return signed group wealth as a percentage of the published total."""
        if group not in _GROUPS:
            raise ValueError("unknown household wealth partition")
        with localcontext() as context:
            context.prec = 28
            return Decimal(100) * dict(self.groups)[group] / self.total_millions


def wealth_distribution(
    observations: Iterable[Observation],
    *,
    geo: str,
    period: str,
    cutoff: datetime,
) -> WealthDistribution:
    """Compute one distribution only from a single complete visible snapshot.

    Later partial updates cannot borrow stale groups from an earlier capture.
    Raise ValueError on incomplete evidence, mixed vintages or invalid stocks.
    """
    eligible = as_of(
        (
            row
            for row in observations
            if row.dataflow == "ECB:DWA"
            and dict(row.dimensions).get("unit") == "EUR"
            and row.geo == geo
            and row.period == period
        ),
        cutoff,
    )
    captures = {(row.payload_sha256, row.acquired_at) for row in eligible}
    if len(captures) != 1 or len(eligible) != len(_ALL):
        raise ValueError("expected one complete DWA capture")
    ((digest, acquired),) = captures
    values: dict[str, Decimal] = {}
    for row in eligible:
        group = dict(row.dimensions).get("dwa_grp", "")
        if (
            row.dimensions != household_key(geo, group)
            or row.value is None
            or row.confidentiality != "F"
        ):
            raise ValueError("ineligible DWA observation")
        values[group] = row.value
    return WealthDistribution(
        geo,
        period,
        tuple((g, values[g]) for g in _GROUPS),
        values["_Z"],
        digest,
        acquired,
    )


@dataclass(frozen=True, slots=True)
class ShareComparison:
    """One explicitly labelled calculation and the independent ECB percentage."""

    group: str
    computed_percent: Decimal
    official_percent: Decimal
    levels_sha256: str
    percentage_sha256: str

    @property
    def difference_pp(self) -> Decimal:
        """Return the signed ratio-minus-published error in percentage points."""
        return self.computed_percent - self.official_percent

    @property
    def within_tolerance(self) -> bool:
        """Apply the predeclared two-decimal rounding criterion."""
        return abs(self.difference_pp) <= Decimal("0.0051")


def compare_shares(
    observations: Iterable[Observation],
    *,
    geo: str,
    period: str,
    cutoff: datetime,
) -> tuple[ShareComparison, ...]:
    """Compare B50 and D10 stock ratios with the ECB B50 and T10 percentage series.

    Require both independent percentages at cutoff, including their original
    capture identity. Differences remain visible even when the criterion fails.
    """
    visible = as_of(
        (
            o
            for o in observations
            if o.dataflow == "ECB:DWA" and o.geo == geo and o.period == period
        ),
        cutoff,
    )
    stocks = wealth_distribution(visible, geo=geo, period=period, cutoff=cutoff)
    shares = {
        o.dimensions: o
        for o in visible
        if dict(o.dimensions).get("unit") == "PT"
    }
    if (
        len(shares) != 2
        or len({(o.acquired_at, o.payload_sha256) for o in shares.values()})
        != 1
    ):
        raise ValueError("expected both official shares in one capture")
    output: list[ShareComparison] = []
    for group, source in (("B50", "B50"), ("D10", "T10")):
        row = shares.get(household_key(geo, source, shares=True))
        if row is None or row.value is None or row.confidentiality != "F":
            raise ValueError("invalid DWA share")
        output.append(
            ShareComparison(
                group,
                stocks.share_percent(group),
                row.value,
                stocks.payload_sha256,
                row.payload_sha256,
            )
        )
    return tuple(output)
