"""Private, host-attested temporal provenance for historical legal research."""

import hashlib
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .piste_references import OfficialVersion

type Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
type Justification = Annotated[str, Field(min_length=1, max_length=512)]


class _Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        str_strip_whitespace=True,
    )


class Transition(_Record):
    """A separately reviewed rule preserving or displacing the ordinary version."""

    governing_on: date
    provision: Justification
    support: Digest
    reason: Justification


class Basis(_Record):
    """The assessor selects the date and office for one proposition, never a case."""

    on: date | None
    event: Literal[
        "act", "procedure", "regularization", "judgment", "other", "unknown"
    ]
    reason: Justification | None
    transition: Transition | None = None
    interpretation: (
        Literal["applicable", "limited", "superseded", "unresolved"] | None
    ) = None

    def supports(self, source: OfficialVersion, cutoff: date) -> bool:
        """Check dates without deciding the merits or inferring transitional law."""
        if (
            self.on is None
            or self.on > cutoff
            or self.event == "unknown"
            or not self.reason
        ):
            return False
        if not source.identifier.startswith("LEGIARTI"):
            return (
                self.transition is None
                and self.interpretation == "applicable"
                and source.applies(self.on, known_on=cutoff)
            )
        governing = self.transition.governing_on if self.transition else self.on
        return (
            self.interpretation is None
            and governing <= cutoff
            and source.applies(governing)
        )


class SourceHistory(_Record):
    """Unknown publication and expiry are not inferred from the version start."""

    version: OfficialVersion
    published_on: date | None
    available_at: AwareDatetime | None
    expiry: Literal["open", "closed", "unknown", "not_applicable"]
    access_proof: Digest | None
    passage: Digest

    def visible(self, cutoff: datetime) -> bool:
        """Require an independent entitlement as well as a historical timestamp."""
        if (
            not self.access_proof
            or self.available_at is None
            or cutoff.utcoffset() is None
        ):
            return False
        available = self.available_at.astimezone(UTC)
        if available > cutoff.astimezone(UTC):
            return False
        local = available.astimezone(cutoff.tzinfo).date()
        if self.published_on and self.published_on > local:
            return False
        if self.version.identifier.startswith("LEGIARTI"):
            return True
        return self.version.start <= local and (
            self.published_on is None or self.version.start <= self.published_on
        )

    def established(self) -> bool:
        """Classify end metadata independently of the absence of an end date."""
        if not self.version.identifier.startswith("LEGIARTI"):
            return self.expiry == "not_applicable" and self.version.end is None
        return self.published_on is not None and (
            (self.expiry == "open" and self.version.end is None)
            or (self.expiry == "closed" and self.version.end is not None)
        )


class Reading(_Record):
    """Audit actual retrieval and independent review, outside the simulated clock."""

    source: SourceHistory
    cutoff: AwareDatetime
    scope: Digest
    consulted_at: AwareDatetime | None = None
    checked_at: AwareDatetime | None = None
    reviewer: Digest | None = None

    @property
    def status(self) -> Literal["discovered", "consulted", "verified"]:
        if self.consulted_at is None:
            return "discovered"
        if (
            self.checked_at is None
            or not self.reviewer
            or self.checked_at.astimezone(UTC)
            < self.consulted_at.astimezone(UTC)
            or not self.source.visible(self.cutoff)
            or not self.source.established()
        ):
            return "consulted"
        return "verified"


class Reliance(_Record):
    """Link one reviewed proposition to its own temporal reasoning."""

    question: int = Field(ge=1, le=10)
    proposition: Digest
    basis: Basis
    reading: Reading


class TemporalReceipt(_Record):
    """The host binds a reviewed reading to specific, separately admitted uses."""

    schema_id: Literal["law.temporal/1"] = "law.temporal/1"
    uses: tuple[Reliance, ...] = Field(min_length=1, max_length=10)
    admitted_at: AwareDatetime

    @property
    def reading(self) -> Reading:
        """Return the latest check for the summary field, keeping every underlying read."""
        return max(
            self.uses,
            key=lambda u: (
                u.reading.checked_at.astimezone(UTC)
                if u.reading.checked_at
                else datetime.min.replace(tzinfo=UTC)
            ),
        ).reading

    def digest(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()

    def verify(self, source: OfficialVersion, day: date) -> None:
        """Reject contradictory or incomplete evidence before it reaches GOL."""
        if (
            len({use.question for use in self.uses}) != len(self.uses)
            or len(
                {
                    (u.reading.scope, u.reading.cutoff.isoformat())
                    for u in self.uses
                }
            )
            != 1
            or len(self.model_dump_json().encode()) > 32768
        ):
            raise ValueError("Ambiguous temporal basis")
        for use in self.uses:
            reading = use.reading
            if (
                reading.source.version != source
                or reading.status != "verified"
                or reading.checked_at is None
                or self.admitted_at.astimezone(UTC)
                < reading.checked_at.astimezone(UTC)
                or reading.cutoff.date() != day
                or not use.basis.supports(source, day)
            ):
                raise ValueError("Unverified temporal basis")

    def require_use(self, question: int, proposal: str, on: date) -> None:
        """Prohibit attaching a valid receipt to a rewritten or different issue."""
        if not any(
            use.question == question
            and use.basis.on == on
            and use.proposition == hashlib.sha256(proposal.encode()).hexdigest()
            for use in self.uses
        ):
            raise ValueError("Unbound temporal assessment")

    @staticmethod
    def package(
        rows: tuple["TemporalReceipt", ...], day: date
    ) -> dict[str, "TemporalReceipt"]:
        """Bind exceptions to an independent passage checked for the very same use."""
        reviews = {row.reading.source.version.identifier: row for row in rows}
        if (
            len(reviews) != len(rows)
            or len(
                {
                    (row.reading.scope, row.reading.cutoff.isoformat())
                    for row in rows
                }
            )
            > 1
        ):
            raise ValueError("Inconsistent historical research")
        for row in rows:
            row.verify(row.reading.source.version, day)
        for key, row in reviews.items():
            for use in row.uses:
                transition = use.basis.transition
                if transition and not any(
                    other_key != key
                    and other.question == use.question
                    and other.proposition == use.proposition
                    and other.basis.on == use.basis.on
                    and other.basis.transition is None
                    and other.reading.source.passage == transition.support
                    and transition.support != use.reading.source.passage
                    for other_key, record in reviews.items()
                    for other in record.uses
                ):
                    raise ValueError("Missing transitional authority")
        return reviews
