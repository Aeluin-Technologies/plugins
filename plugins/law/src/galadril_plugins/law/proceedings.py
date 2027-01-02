"""Private document review and joinder assessments in one authorized cabinet."""

from datetime import date, datetime
from typing import Annotated, Literal, Self

from galadril_plugin_sdk.instances import DocumentId, InstanceBody, InstanceId
from pydantic import Field, JsonValue, model_validator

from .links import (
    DirectedRecord,
    Fingerprint,
    Instant,
    Label,
    PrivateRecord,
    ProceedingLink,
)

type Explanation = Annotated[str, Field(max_length=4096, pattern=r"\S")]
type Purpose = Literal[
    "adverse", "chronology", "uncertain", "strategy", "other"
]
type DocumentStage = Literal[
    "available",
    "consulted",
    "excluded",
    "selected",
    "draft",
    "produced",
    "communicated",
]
type JoinderStatus = Literal[
    "considered", "recommended", "requested", "effective", "dismissed", "moot"
]
type Finding = Literal["reasons", "operative_part"]


def next_number(occupied: frozenset[str]) -> str:
    """Continue a complete authorized party register without filling old gaps."""
    highest = 0
    for value in occupied:
        if (
            len(value) > 256
            or not value.isascii()
            or not value.isdecimal()
            or value.startswith("0")
        ):
            raise ValueError("Review nonstandard numbering before continuing")
        highest = max(highest, int(value))
    number = str(highest + 1)
    if len(number) > 256:
        raise ValueError("Exhibit numbering exhausted")
    return number


def _complete(expected: bool, *values: object) -> None:
    if any((value is not None) != expected for value in values):
        raise ValueError("Inconsistent procedural evidence")


def _chronology(*dates: datetime | None) -> None:
    previous = None
    for instant in dates:
        if instant is not None:
            if instant.utcoffset() is None or (previous and previous > instant):
                raise ValueError("Invalid chronology")
            previous = instant


class WorkDocument(PrivateRecord):
    """Private original, never a public exhibit. Review history lives in GOL revisions."""

    proceeding: InstanceId
    party: InstanceId
    document_id: DocumentId
    fingerprint: Fingerprint
    title: Label
    purpose: Purpose = "other"
    registered_by: Label
    registered_at: Instant
    link: InstanceId | None = None
    source_proceeding: InstanceId | None = None
    source_exhibit: InstanceId | None = None
    source_revision: str | None = Field(
        default=None, pattern=r"^[1-9][0-9]{0,18}$"
    )
    position: InstanceId | None = None
    fact: InstanceId | None = None
    event: InstanceId | None = None
    stage: DocumentStage = "available"
    reviewed_by: Label | None = None
    reviewed_at: Instant | None = None
    exclusion_reason: Explanation | None = None
    reason: Explanation | None = None
    number: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,255}$")
    produced_by: Label | None = None
    produced_at: Instant | None = None
    produced_on: str | None = Field(default=None, min_length=10, max_length=10)
    production_receipt: Label | None = None
    copy_exhibit: InstanceId | None = None
    public_title: Label | None = None
    copy_document_id: DocumentId | None = None
    communicated_by: Label | None = None
    communicated_at: Instant | None = None
    communication_receipt: Label | None = None
    communicated_to: tuple[InstanceId, ...] | None = Field(
        default=None, min_length=1, max_length=118
    )

    def _documents(self) -> tuple[str, ...]:
        return (self.document_id,)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        """A draft number or a consultation cannot stand in for production."""
        _complete(
            self.source_proceeding is not None,
            self.link,
            self.source_exhibit,
            self.source_revision,
        )
        if self.source_proceeding == self.proceeding or (
            self.source_revision and int(self.source_revision) > 2**63 - 1
        ):
            raise ValueError("Invalid external provenance")
        _complete(self.stage != "available", self.reviewed_by, self.reviewed_at)
        _complete(self.stage == "excluded", self.exclusion_reason)
        if self.stage in ("available", "consulted", "excluded") and self.reason:
            raise ValueError("Unexpected selection reason")
        _complete(
            self.stage in ("draft", "produced", "communicated"), self.number
        )
        _complete(
            self.stage in ("produced", "communicated"),
            self.produced_at,
            self.produced_on,
            self.produced_by,
            self.production_receipt,
            self.copy_exhibit,
            self.copy_document_id,
            self.public_title,
        )
        if self.produced_on and self.produced_at:
            local = date.fromisoformat(self.produced_on)
            if (
                local.isoformat() != self.produced_on
                or abs((local - self.produced_at.date()).days) > 1
            ):
                raise ValueError("Invalid production date")
        if self.copy_document_id == self.document_id or (
            self.copy_exhibit and self.copy_exhibit == self.source_exhibit
        ):
            raise ValueError("Autonomous copy required")
        _complete(
            self.stage == "communicated",
            self.communicated_at,
            self.communicated_by,
            self.communication_receipt,
            self.communicated_to,
        )
        if self.communicated_to and (
            len(self.communicated_to) != len(set(self.communicated_to))
            or self.production_receipt == self.communication_receipt
        ):
            raise ValueError("Invalid proof of service")
        _chronology(
            self.registered_at,
            self.reviewed_at,
            self.produced_at,
            self.communicated_at,
        )
        return self

    def _require(self, at: datetime, *allowed: DocumentStage) -> None:
        if self.stage not in allowed:
            raise ValueError("Unexpected document stage")
        _chronology(self.registered_at, self.reviewed_at, self.produced_at, at)

    def consult(self, actor: str, at: datetime) -> Self:
        """Record a completed consultation after a live authorized read."""
        self._require(at, "available", "excluded")
        return self._transition(
            stage="consulted",
            reviewed_by=actor,
            reviewed_at=at,
            exclusion_reason=None,
        )

    def exclude(self, actor: str, at: datetime, reason: str) -> Self:
        """Keep the internal reason without producing an exhibit."""
        self._require(at, "consulted", "selected", "draft")
        return self._transition(
            stage="excluded",
            reviewed_by=actor,
            reviewed_at=at,
            exclusion_reason=reason,
            reason=None,
            number=None,
        )

    def select(
        self, actor: str, at: datetime, reason: str | None = None
    ) -> Self:
        """Select after consultation, with no automatic production."""
        self._require(at, "consulted")
        return self._transition(
            stage="selected", reviewed_by=actor, reviewed_at=at, reason=reason
        )

    def draft(
        self, actor: str, at: datetime, number: str, occupied: frozenset[str]
    ) -> Self:
        """Reserve a draft number against this party's register in this proceeding."""
        self._require(at, "selected")
        if number != next_number(occupied):
            raise ValueError("Expected the next local exhibit number")
        return self._transition(
            stage="draft", reviewed_by=actor, reviewed_at=at, number=number
        )

    def produce(
        self,
        actor: str,
        at: datetime,
        receipt: str,
        copy_exhibit: str,
        copy_document_id: str,
        public_title: str,
    ) -> Self:
        """Record production only after the host verifies an independently admitted copy."""
        self._require(at, "draft")
        return self._transition(
            stage="produced",
            produced_by=actor,
            produced_at=at,
            produced_on=at.date().isoformat(),
            production_receipt=receipt,
            copy_exhibit=copy_exhibit,
            copy_document_id=copy_document_id,
            public_title=public_title,
        )

    def communicate(
        self,
        actor: str,
        at: datetime,
        receipt: str,
        recipients: tuple[str, ...],
    ) -> Self:
        """Record the exact addressees. This method has no transport effect."""
        self._require(at, "produced")
        return self._transition(
            stage="communicated",
            communicated_by=actor,
            communicated_at=at,
            communication_receipt=receipt,
            communicated_to=recipients,
        )

    def copy_body(self) -> InstanceBody:
        """Project the independent Exhibit without private notes or links to the original."""
        if not self.copy_document_id or not self.produced_at:
            raise ValueError("No production receipt")
        fields = self.body().fields
        allowed = {
            "proceeding",
            "number",
            "fingerprint",
            "party",
            "source_revision",
            "production_receipt",
            "produced_on",
            "communicated_by",
            "communicated_at",
            "communication_receipt",
            "communicated_to",
        }
        public: dict[str, JsonValue] = {
            k: v for k, v in fields.items() if k in allowed
        }
        public["title"] = fields["public_title"]
        public["source_communication"] = (
            "communicated" if self.communicated_to else "pending"
        )
        return InstanceBody(fields=public, documents=(self.copy_document_id,))


class JoinderReview(DirectedRecord):
    """Private strategic assessment, legally distinct from a court finding."""

    link: InstanceId
    actor: Label
    recorded_at: Instant
    rationale: Explanation
    status: JoinderStatus = "considered"
    same_case: bool = False
    same_parties: bool = False
    same_capacities: bool = False
    jurisdiction: bool = False
    procedures: bool = False
    stages: bool = False
    common_subject: bool = False
    common_issues: bool = False
    proper_administration: bool = False
    strategy: bool = False
    client_interest: bool = False
    deadlines: bool = False
    urgency: bool = False
    request_filing: InstanceId | None = None
    order_decision: InstanceId | None = None
    finding: Finding | None = None
    decision_locator: Explanation | None = None

    @model_validator(mode="after")
    def supported(self) -> Self:
        """Internal policy limits recommendations, never the court's own initiative."""
        if self.status == "recommended" and not all(
            (
                self.same_case,
                self.same_parties,
                self.same_capacities,
                self.jurisdiction,
                self.procedures,
                self.stages,
                self.common_subject,
                self.common_issues,
                self.proper_administration,
                self.strategy,
                self.client_interest,
                self.deadlines,
                self.urgency,
            )
        ):
            raise ValueError("Incomplete joinder assessment")
        if self.status == "requested" and not self.request_filing:
            raise ValueError("Missing request filing")
        if self.status in ("considered", "recommended") and self.request_filing:
            raise ValueError("Unexpected request")
        _complete(
            self.status == "effective",
            self.order_decision,
            self.finding,
            self.decision_locator,
        )
        return self

    def require_link(self, key: str, link: ProceedingLink) -> None:
        """Check the separately authorized link and both endpoints."""
        if (
            (key, link.source, link.target)
            != (self.link, self.source, self.target)
            or link.status != "confirmed"
            or link.kind == "reference_only"
        ):
            raise ValueError("A confirmed link is required")
        if self.status == "recommended":
            if link.kind == "formally_joined_with":
                raise ValueError("Joinder already established")
            _chronology(link.reviewed_at, self.recorded_at)

    def require_decision(self, key: str, decision: InstanceBody) -> None:
        """Verify an exact supporting passage in a separately authenticated judicial act."""
        field = "reasons" if self.finding == "reasons" else "disposition"
        text = decision.fields.get(field)
        if (
            self.status != "effective"
            or key != self.order_decision
            or decision.fields.get("formal_joinder") is not True
            or not isinstance(text, str)
            or not self.decision_locator
            or self.decision_locator not in text
        ):
            raise ValueError("Judicial finding not established")

    def review(
        self,
        status: JoinderStatus,
        actor: str,
        at: datetime,
        rationale: str,
        *,
        request_filing: str | None = None,
        order_decision: str | None = None,
        finding: Finding | None = None,
        decision_locator: str | None = None,
    ) -> Self:
        """Preserve any earlier request when recording a subsequent finding."""
        _chronology(self.recorded_at, at)
        if (
            self.status == "effective"
            or status == "considered"
            or (status == "recommended" and self.status != "considered")
            or (
                status == "requested"
                and self.status not in ("considered", "recommended")
            )
            or (request_filing and status != "requested")
        ):
            raise ValueError("Invalid joinder transition")
        return self._transition(
            status=status,
            actor=actor,
            recorded_at=at,
            rationale=rationale,
            request_filing=request_filing or self.request_filing,
            order_decision=order_decision,
            finding=finding,
            decision_locator=decision_locator,
        )
