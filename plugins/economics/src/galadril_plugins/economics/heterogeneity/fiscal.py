"""A reviewed, synthetic interpretation of law.core 0.8.0 projections."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Provision(BaseModel):
    """Selected law.core Provision fields, still subject to LegalData."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    reference: str
    url: str | None


class NormativeVersion(BaseModel):
    """Version metadata projected from an authorized instance."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    provision: UUID
    official_version_id: str
    published_reference: str
    effective_at: datetime | None
    verified_at: datetime


class Rule(BaseModel):
    """Join a provision instance with its dated normative version."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    provision_id: UUID
    provision: Provision
    version: NormativeVersion


@dataclass(frozen=True, slots=True)
class Proposal:
    """Quarterly model inputs with their interpretation and explicit closure."""

    source: Rule
    start: date
    levy: tuple[float, ...]
    base: str = "resident labor earnings"
    exclusions: tuple[str, ...] = ("nonresident earnings", "capital income")
    household_equation: str = "disposable earnings = earnings * (1 - levy)"
    assumption: str = "public purchases rise by additional revenue"


def synthetic_rule() -> Rule:
    """Return a fictitious provision with a reviewed mathematical mapping."""
    key = UUID("56592b13-c65d-4c30-b28f-5280d148880c")
    return Rule(
        provision_id=key,
        provision=Provision(
            reference="Synthetic Act §1: +100 bp on resident labor earnings in 2027Q1 only, excluding capital income",
            url=None,
        ),
        version=NormativeVersion(
            provision=key,
            official_version_id="synthetic-fiscal-1",
            published_reference="Synthetic Gazette 2026/01",
            effective_at=datetime(2027, 1, 1, tzinfo=UTC),
            verified_at=datetime(2026, 9, 1, tzinfo=UTC),
        ),
    )


def propose_reform(rule: Rule, start: date, quarters: int) -> Proposal:
    """Translate only the reviewed version, failing closed on stale evidence."""
    if rule != synthetic_rule() or rule.version.effective_at is None:
        raise ValueError("unreviewed legal interpretation")
    if type(start) is not date or start.day != 1 or start.month % 3 != 1:
        raise ValueError("expected first day of a quarter")
    if start < rule.version.verified_at.date():
        raise ValueError("rule not verified at scenario origin")
    if type(quarters) is not int or not 1 <= quarters <= 40:
        raise ValueError("expected one to forty quarters")
    effective = rule.version.effective_at.astimezone(UTC).date()
    index = (effective.year - start.year) * 4 + (
        effective.month - start.month
    ) // 3
    return Proposal(
        rule, start, tuple(0.01 if t == index else 0.0 for t in range(quarters))
    )
