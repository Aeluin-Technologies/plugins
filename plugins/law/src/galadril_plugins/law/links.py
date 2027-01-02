"""Private, non-authorizing relationships between autonomous proceedings.

All inputs must be projected by the host for the current actor. No client,
model, cache or previous consultation is an authority for a new read.
"""

from datetime import UTC, datetime
from datetime import date as CalendarDate
from typing import Annotated, Literal, Self

from galadril_plugin_sdk.instances import DocumentId, InstanceBody, InstanceId
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    PlainSerializer,
    TypeAdapter,
    model_validator,
)

type LinkKind = Literal[
    "appeal_of",
    "cassation_of",
    "execution_of",
    "remand_of",
    "formally_joined_with",
    "connected_to",
    "evidentiary_dependency",
    "same_administrative_act",
    "reference_only",
]
type Reason = Literal[
    "docket_reference",
    "decision_reference",
    "court_order",
    "shared_act",
    "shared_document",
    "ground_dependency",
    "manual_review",
]
type Certainty = Literal["low", "medium", "high"]
type Review = Literal["confirmed", "rejected", "replaced"]
type Label = Annotated[str, Field(min_length=1, max_length=256, pattern=r"\S")]
type Fingerprint = Annotated[str, Field(pattern=r"^(?:sha256:)?[0-9a-f]{64}$")]
type Page = Annotated[int, Field(gt=0, le=2**32 - 1)]
type Offset = Annotated[int, Field(ge=0, le=2**32 - 1)]


def _instant(value: datetime) -> str:
    return (
        value.astimezone(UTC)
        .isoformat(timespec="microseconds")
        .removesuffix("+00:00")
        + "000Z"
    )


type Instant = Annotated[
    datetime, AwareDatetime, PlainSerializer(_instant, when_used="json")
]

_DECISIONS = frozenset(
    {
        "appeal_of",
        "cassation_of",
        "execution_of",
        "remand_of",
        "formally_joined_with",
    }
)
_BASIS: dict[LinkKind, frozenset[str]] = {
    "appeal_of": frozenset({"decision_reference"}),
    "cassation_of": frozenset({"decision_reference"}),
    "execution_of": frozenset({"decision_reference"}),
    "remand_of": frozenset({"decision_reference"}),
    "formally_joined_with": frozenset({"court_order"}),
    "connected_to": frozenset({"shared_document", "docket_reference"}),
    "reference_only": frozenset({"docket_reference"}),
    "same_administrative_act": frozenset({"shared_act"}),
    "evidentiary_dependency": frozenset({"ground_dependency"}),
}
_FIELDS = TypeAdapter(dict[str, JsonValue])
_INTEGERS = frozenset({"page_start", "page_end", "start_offset", "end_offset"})


class _Private(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
        revalidate_instances="always",
    )

    def __repr_args__(self) -> tuple[tuple[str, str], ...]:
        return (("payload", "restricted"),)


class PrivateRecord(_Private):
    """Canonical restricted GOL record with explicit attachment policy."""

    def _documents(self) -> tuple[str, ...]:
        return ()

    def body(self) -> InstanceBody:
        """Encode GOL integers as decimal strings and Instants at UTC nanosecond scale."""
        validated = type(self).model_validate(self)
        fields = _FIELDS.validate_json(
            validated.model_dump_json(exclude_none=True)
        )
        for key in _INTEGERS.intersection(fields):
            fields[key] = str(fields[key])
        return InstanceBody(fields=fields, documents=validated._documents())

    @classmethod
    def from_body(cls, body: InstanceBody) -> Self:
        """Reject embedded documents and unverifiable or lossy wire conversions."""
        if body.roles or body.assertions:
            raise ValueError("Invalid record metadata")
        fields = body.fields.copy()
        for key in _INTEGERS.intersection(fields):
            value = fields[key]
            if (
                not isinstance(value, str)
                or len(value) > 10
                or not value.isascii()
                or not value.isdecimal()
            ):
                raise ValueError("Invalid GOL integer")
            fields[key] = int(value)
        result = cls.model_validate_json(_FIELDS.dump_json(fields))
        if result.body() != body:
            raise ValueError("Noncanonical record")
        return result

    def _transition(
        self, **changes: str | datetime | tuple[str, ...] | None
    ) -> Self:
        return type(self).model_validate(self.model_copy(update=changes))


class DirectedRecord(PrivateRecord):
    source: InstanceId
    target: InstanceId

    @model_validator(mode="after")
    def distinct(self) -> Self:
        """A link may never collapse the two proceedings into one."""
        if self.source == self.target:
            raise ValueError("Distinct proceedings required")
        return self


class ProceedingLink(DirectedRecord):
    """Directed, versioned review. Only the host can verify a court order."""

    kind: LinkKind
    origin: Literal["manual", "automatic"]
    author: Label
    reason: Reason
    certainty: Certainty
    recorded_at: Instant
    status: Literal["proposed", "confirmed", "rejected", "replaced"] = (
        "proposed"
    )
    position: InstanceId | None = None
    order_decision: InstanceId | None = None
    replaces: InstanceId | None = None
    reviewed_by: Label | None = None
    reviewed_at: Instant | None = None

    @model_validator(mode="after")
    def justified(self) -> Self:
        """A formal joinder is a judicial act, never a similarity inference."""
        if self.reason not in _BASIS[self.kind] and not (
            self.origin == "manual" and self.reason == "manual_review"
        ):
            raise ValueError("Incompatible basis for this relationship")
        if self.kind in _DECISIONS and not self.order_decision:
            raise ValueError("A judicial decision is required")
        if self.kind == "formally_joined_with" and self.reason != "court_order":
            raise ValueError("A specific joinder order is required")
        if self.kind == "evidentiary_dependency" and not self.position:
            raise ValueError("Identify the dependent ground")
        reviewed = self.status != "proposed"
        if (
            reviewed != (self.reviewed_by is not None)
            or reviewed != (self.reviewed_at is not None)
            or (self.reviewed_at and self.reviewed_at < self.recorded_at)
        ):
            raise ValueError("Review metadata required only after review")
        return self

    def review(self, status: Review, actor: str, at: datetime) -> Self:
        """A correction supersedes the earlier revision without deleting it."""
        allowed = (
            ("confirmed", "rejected", "replaced")
            if self.status == "proposed"
            else ("replaced",)
            if self.status == "confirmed"
            else ()
        )
        if (
            at.utcoffset() is None
            or status not in allowed
            or (self.reviewed_at and at < self.reviewed_at)
        ):
            raise ValueError("Invalid link review")
        return self._transition(
            status=status, reviewed_by=actor, reviewed_at=at
        )


class ExhibitReference(DirectedRecord):
    """Immutable document coordinates and independent target-side receipts."""

    link: InstanceId
    source_exhibit: InstanceId
    document_id: DocumentId
    fingerprint: Fingerprint
    author: Label
    document_date: Label
    source_revision: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    page_start: Page
    page_end: Page
    start_offset: Offset | None = None
    end_offset: Offset | None = None
    source_communication: Literal["unknown", "pending", "communicated"]
    restrictions: Label
    stage: Literal["selected", "produced", "communicated"] = "selected"
    selected_by: Label
    selected_at: Instant
    target_number: Label | None = None
    produced_by: Label | None = None
    produced_at: Instant | None = None
    production_receipt: Label | None = None
    communicated_by: Label | None = None
    communicated_at: Instant | None = None
    communication_receipt: Label | None = None
    communicated_to: tuple[InstanceId, ...] | None = Field(
        default=None, min_length=1, max_length=124
    )

    @model_validator(mode="after")
    def traceable(self) -> Self:
        """Half-open offsets refer to the whole pinned source revision."""
        if int(self.source_revision) > 2**63 - 1:
            raise ValueError("Invalid source revision")
        if (
            CalendarDate.fromisoformat(self.document_date).isoformat()
            != self.document_date
        ):
            raise ValueError("Expected ISO document date")
        if (
            self.page_end < self.page_start
            or ((self.start_offset is None) != (self.end_offset is None))
            or (
                self.start_offset is not None
                and self.end_offset is not None
                and self.end_offset <= self.start_offset
            )
        ):
            raise ValueError("Invalid exhibit locator")
        production = (
            self.produced_at,
            self.produced_by,
            self.production_receipt,
            self.target_number,
        )
        if self.communicated_to and len(self.communicated_to) != len(
            set(self.communicated_to)
        ):
            raise ValueError("Duplicate recipients")
        service = (
            self.communicated_to,
            self.communicated_at,
            self.communicated_by,
            self.communication_receipt,
        )
        if any(
            (v is not None) != (self.stage != "selected") for v in production
        ) or any(
            (v is not None) != (self.stage == "communicated") for v in service
        ):
            raise ValueError("Receipts must match the stage")
        if self.produced_at and self.produced_at < self.selected_at:
            raise ValueError("Production precedes selection")
        if (
            self.communicated_at
            and self.produced_at
            and (
                self.communicated_at < self.produced_at
                or self.communication_receipt == self.production_receipt
            )
        ):
            raise ValueError("Independent communication receipt required")
        return self

    def require_link(self, link_id: str, link: ProceedingLink) -> None:
        """Check consistency only. A matching link never grants a read."""
        if (
            (link_id, link.source, link.target)
            != (self.link, self.source, self.target)
            or link.status != "confirmed"
            or link.kind == "reference_only"
            or link.reviewed_at is None
            or self.selected_at < link.reviewed_at
        ):
            raise ValueError("A confirmed substantive link is required")

    def produce(
        self,
        actor: str,
        at: datetime,
        number: str,
        receipt: str,
        occupied: frozenset[str],
    ) -> Self:
        """Record an explicit, independently evidenced production, never send a file."""
        if (
            self.stage != "selected"
            or number.strip() != number
            or number.casefold() in {key.strip().casefold() for key in occupied}
        ):
            raise ValueError("Expected a new local exhibit number")
        return self._transition(
            stage="produced",
            produced_by=actor,
            produced_at=at,
            target_number=number,
            production_receipt=receipt,
        )

    def communicate(
        self,
        actor: str,
        at: datetime,
        receipt: str,
        recipients: tuple[str, ...],
    ) -> Self:
        """Record evidence of service in this proceeding only."""
        if self.stage != "produced":
            raise ValueError("Production required before communication")
        return self._transition(
            stage="communicated",
            communicated_by=actor,
            communicated_at=at,
            communication_receipt=receipt,
            communicated_to=recipients,
        )


class CrossReference(_Private):
    """An attributed mention, qualified from the source rather than guessed."""

    number: Label
    court: Label
    kind: LinkKind = "reference_only"
    position: InstanceId | None = None
    decision: InstanceId | None = None
    date: CalendarDate | None = None


class Signals(_Private):
    """A bounded, ephemeral projection after live authorization of every input.

    Acts and parties use established identifiers, never names or titles.
    Fingerprints must come from individually readable documents.
    """

    tenant: Label
    workspace: Label
    actor: Label
    proceeding: InstanceId
    number: Label | None = None
    court: Label | None = None
    opened_on: CalendarDate | None = None
    acts: frozenset[Label] = Field(default=frozenset(), max_length=256)
    parties: frozenset[Label] = Field(default=frozenset(), max_length=256)
    fingerprints: frozenset[Fingerprint] = Field(
        default=frozenset(), max_length=256
    )
    decisions: frozenset[InstanceId] = Field(
        default=frozenset(), max_length=256
    )
    references: tuple[CrossReference, ...] = Field(default=(), max_length=256)


def _reason(cross: CrossReference, target: Signals) -> Reason | None:
    if (
        cross.number != target.number
        or cross.court != target.court
        or (cross.date and cross.date != target.opened_on)
    ):
        return None
    if cross.kind in _DECISIONS:
        if not cross.decision or cross.decision not in target.decisions:
            return None
        return (
            "court_order"
            if cross.kind == "formally_joined_with"
            else "decision_reference"
        )
    if cross.kind == "evidentiary_dependency":
        return "ground_dependency" if cross.position else None
    if cross.kind == "same_administrative_act":
        return None
    return "docket_reference"


def detect(
    source: Signals, target: Signals, actor: str, at: datetime
) -> tuple[ProceedingLink, ...]:
    """Suggest, never confirm. The caller must filter before projecting signals."""
    if (
        source.actor != actor
        or target.actor != actor
        or source.tenant != target.tenant
        or source.workspace != target.workspace
        or source.proceeding == target.proceeding
    ):
        return ()
    suggestions: dict[tuple[str, str | None, str | None], ProceedingLink] = {}

    def propose(
        kind: LinkKind,
        reason: Reason,
        certainty: Certainty,
        position: str | None = None,
        decision: str | None = None,
    ) -> None:
        suggestions[(kind, position, decision)] = ProceedingLink(
            source=source.proceeding,
            target=target.proceeding,
            kind=kind,
            origin="automatic",
            author=actor,
            reason=reason,
            certainty=certainty,
            recorded_at=at,
            position=position,
            order_decision=decision,
        )

    if source.acts & target.acts:
        propose("same_administrative_act", "shared_act", "high")
    if source.fingerprints & target.fingerprints:
        propose(
            "connected_to",
            "shared_document",
            "medium" if source.parties & target.parties else "low",
        )
    for cross in source.references:
        reason = _reason(cross, target)
        if reason is None:
            continue
        certainty: Certainty = (
            "high" if cross.date or cross.kind in _DECISIONS else "medium"
        )
        propose(
            cross.kind,
            reason,
            certainty,
            cross.position,
            cross.decision if cross.kind in _DECISIONS else None,
        )
    return tuple(suggestions.values())
