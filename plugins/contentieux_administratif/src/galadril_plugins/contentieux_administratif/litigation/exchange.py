"""Authenticated, bounded correspondence reconstructed from Scribe checkpoints."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Annotated, Literal

from galadril_plugin_sdk.scribe import TaskResult
from pydantic import Field, model_validator

from .conditions import Condition, Record, Source, Statement
from .planning import Ground, IncidenceCheck
from .staff import RESEARCHERS, SPECIALISTS
from .synthesis import Finding, synthesize

type Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,31}$")]
type Revision = Annotated[
    str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$")
]


class Notice(Record):
    """Only a participant and a locator in the sender's own report may be selected."""

    recipient: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,31}\.[a-z]+$")
    condition_id: Key
    source_index: int = Field(ge=0, lt=12)
    proposition: Statement
    impact: Statement
    action: Literal["verify", "consult", "investigate", "challenge", "notify"]
    urgent: bool = False


class Receipt(Record):
    """A recipient must describe how it treated each released item."""

    message_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    disposition: Literal[
        "confirmed", "qualified", "disputed", "unresolved", "irrelevant"
    ]
    effect: Statement


class Delivery(Record):
    """Append-only ledger item. Author, version and source come from the workflow."""

    message_id: str
    task_id: str
    sender: str
    revision: Revision
    source: Source
    notice: Notice
    derived_from: tuple[str, ...]
    processed_by: str | None = None
    receipt: Receipt | None = None


class ResearchReport(Record):
    """One scoped assessment. Any cross-question disclosure requires a typed notice."""

    question_id: Key
    revision: Revision
    analysis: str = Field(min_length=1, max_length=12000)
    conditions: tuple[Condition, ...] = Field(min_length=1, max_length=16)
    incidence: tuple[IncidenceCheck, ...] = Field(default=(), max_length=16)
    messages: tuple[Notice, ...] = Field(default=(), max_length=8)
    receipts: tuple[Receipt, ...] = Field(default=(), max_length=8)
    follow_up_question: str = Field(default="", max_length=1024)
    requested_evidence: tuple[int, ...] = Field(default=(), max_length=8)
    access_reason: str = Field(default="", max_length=512)

    @model_validator(mode="after")
    def unique(self) -> ResearchReport:
        """Neither an ambiguous key nor an unexplained request can grant access."""
        keys = {item.id for item in self.conditions}
        if len(keys) != len(self.conditions):
            raise ValueError("Duplicate condition")
        if self.requested_evidence and not self.access_reason:
            raise ValueError("Missing justification")
        return self

    def source(self, notice: Notice) -> Source:
        """Resolve the actual passage, rejecting fabricated offsets."""
        for item in self.conditions:
            if item.id == notice.condition_id and notice.source_index < len(
                item.sources
            ):
                return item.sources[notice.source_index]
        raise ValueError("Missing source for notice")


@dataclass(frozen=True, slots=True)
class Assessment:
    """An immutable public report with lineage, never a private conversation."""

    author: str
    task: TaskResult
    report: ResearchReport
    evidence: tuple[int, ...]
    received: tuple[str, ...]
    prior: str | None
    premises: tuple[str, ...] = ()


def identifier(*parts: object) -> str:
    """Use a stable unambiguous digest for task and event deduplication."""
    return hashlib.sha256(
        json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


class Register:
    """One internal case revision. No global memory, external addresses or sealed readers."""

    def __init__(
        self,
        questions: dict[str, Ground],
        revision: Revision,
        decomposition_id: str,
    ) -> None:
        self.members = tuple(
            f"{q}.{role}"
            for q in questions
            for role in (*RESEARCHERS, *SPECIALISTS)
        )
        self.grounds = questions
        self.decomposition_id = decomposition_id
        self.leads: dict[str, dict[str, str]] = {}
        self.blockers: list[str] = []
        self.stale: set[str] = set()
        self.retries: list[str] = []
        self.revision = revision
        self.assessments: list[Assessment] = []
        self.ledger: dict[str, Delivery] = {}
        self.latest: dict[str, Assessment] = {}
        self.exhausted: list[str] = []

    def directory(self, active: set[str]) -> dict[str, str]:
        """Resolve each authorized mission before launching the independent batch."""
        return {
            member: (
                "active"
                if member in active
                else "completed"
                if member in self.latest
                else "available"
            )
            for member in self.members
        }

    def active(self, question: str) -> tuple[tuple[Assessment, Condition], ...]:
        """Only the same author can supersede an assessment under the same key."""
        return tuple(
            (row, condition)
            for row in self.latest.values()
            if row.report.question_id == question
            and row.author not in self.stale
            for condition in row.report.conditions
        )

    def current(self) -> tuple[Assessment, ...]:
        """Only versions still relying on active premises may inform a draft."""
        return tuple(
            row for row in self.latest.values() if row.author not in self.stale
        )

    def findings(self, question: str) -> tuple[Finding, ...]:
        """Compare current positions without dropping another author’s dissent."""
        return synthesize(
            tuple(
                (item.task.id, condition)
                for item, condition in self.active(question)
            )
        )

    def compose(self, row: Assessment, notice: Notice) -> Delivery:
        """Bind the untrusted message to an authenticated worker and its own authority."""
        if (
            notice.recipient not in self.members
            or notice.recipient == row.author
        ):
            raise ValueError("Unknown or invalid recipient")
        source = row.report.source(notice)
        key = identifier(
            self.revision,
            row.author,
            notice.recipient,
            notice.condition_id,
            source.model_dump(),
            notice.proposition,
            notice.impact,
            notice.action,
        )
        return Delivery(
            message_id=key,
            task_id=row.task.id,
            sender=row.author,
            revision=self.revision,
            source=source,
            notice=notice,
            derived_from=(*row.received, *row.premises),
        )

    def record(self, row: Assessment) -> None:
        """Commit a complete validated delivery batch without overwriting dissent."""
        report = row.report
        if (
            row.author not in self.members
            or row.author.partition(".")[0] != report.question_id
            or report.revision != self.revision
        ):
            raise ValueError("Report scope mismatch")
        if sorted(row.received) != sorted(
            r.message_id for r in report.receipts
        ):
            raise ValueError("Unprocessed or foreign correspondence")
        if {c.id: c.proposition for c in report.conditions} != self.grounds[
            report.question_id
        ].conditions:
            raise ValueError("Report changed the assigned legal conditions")
        for condition in report.conditions:
            condition.check_scope(row.evidence)
        outgoing = [self.compose(row, n) for n in report.messages]
        handled = [self.resolve(row, r) for r in report.receipts]
        self.assessments.append(row)
        self.latest[row.author] = row
        self.stale.discard(row.author)
        for message in outgoing:
            self.ledger.setdefault(message.message_id, message)
            if message.notice.action == "investigate":
                self.leads.setdefault(
                    message.message_id,
                    {
                        "status": "lead",
                        "question": message.notice.proposition,
                        "parent": message.notice.recipient.partition(".")[0],
                        "assigned_to": message.notice.recipient,
                        "origin": message.task_id,
                        "disposition": "pending",
                    },
                )
        for event in handled:
            self.ledger[event.message_id] = event
            if (lead := self.leads.get(event.message_id)) and event.receipt:
                lead.update(
                    disposition=event.receipt.disposition,
                    effect=event.receipt.effect,
                    assessed_by=row.task.id,
                )

    def resolve(self, row: Assessment, receipt: Receipt) -> Delivery:
        """Only the named recipient can acknowledge an unprocessed message."""
        event = self.ledger.get(receipt.message_id)
        if (
            event is None
            or event.receipt
            or event.notice.recipient != row.author
        ):
            raise ValueError("Unauthorized receipt")
        return event.model_copy(
            update={"processed_by": row.task.id, "receipt": receipt}
        )

    def pending(self) -> dict[str, list[Delivery]]:
        """Schedule urgent passages first and retain overflow for the next round."""
        pending: dict[str, list[Delivery]] = {}
        for message in sorted(
            self.ledger.values(), key=lambda m: not m.notice.urgent
        ):
            if message.receipt is None:
                pending.setdefault(message.notice.recipient, []).append(message)
        return pending

    def discoveries(self) -> list[dict[str, object]]:
        """Retain authorship, condition scope, revision and transmitted provenance."""
        return [
            {
                "finding_id": identifier(
                    self.revision, row.task.id, condition.id
                ),
                "author": row.author,
                "scope": row.report.question_id,
                "task_id": row.task.id,
                "revision": self.revision,
                "prior_task": row.prior,
                "active": self.latest.get(row.author) is row
                and row.author not in self.stale,
                "derived_from": (*row.received, *row.premises),
                "independent": not row.received
                and not row.premises
                and row.prior is None,
                "condition": condition.model_dump(
                    mode="json", exclude_defaults=True
                ),
                "impact": condition.effect or condition.incidence,
                "requested_action": row.report.follow_up_question
                or "synthesize",
            }
            for row in self.assessments
            for condition in row.report.conditions
        ]
