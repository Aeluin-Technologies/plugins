"""Private, versioned procedural advice. No generated value authorizes a filing."""

from typing import Literal

from galadril_plugin_sdk.instances import InstanceId
from pydantic import Field

from .calendar import Act, Calendar, Kind
from .conditions import Record, Source, Statement

type Role = Literal[
    "procedure",
    "faits",
    "jurisprudence",
    "normes",
    "redaction",
    "appel",
    "cassation",
]


class JudgmentReview(Record):
    """Distinguish judicial omissions from an unfavorable decision on the merits."""

    visas: Statement
    reasons: Statement
    operative_part: Statement
    relief: Statement
    operative_grounds: Statement
    branches_and_arguments: Statement
    procedural_objections: Statement
    merits: Statement
    response_to_appeal: Statement


class Finding(Record):
    """A specialist's advice. Unknown evidence can only support an open question."""

    status: Literal["regular", "potential", "established", "cured", "grievance"]
    rule: Statement
    conditions: Statement
    facts: Statement
    uncertainty: Statement
    benefit: Statement
    risk: Statement
    action: Statement
    affected: tuple[Statement, ...] = Field(default=(), max_length=16)
    authorities: tuple[Source, ...] = Field(default=(), max_length=8)
    resolution: Statement | None = None
    judgment: JudgmentReview | None = None

    def verify(
        self, act: Act, verified: frozenset[Source], *, has_previous: bool
    ) -> None:
        """Require independent source and date checks before relying on an assessment."""
        if (act.kind == Kind.JUDGMENT) != (self.judgment is not None):
            raise ValueError("Missing or misplaced judgment review")
        if self.status == "grievance" and self.judgment is None:
            raise ValueError("Premature appellate grievance")
        if self.status == "cured" and (not self.resolution or not has_previous):
            raise ValueError("Missing prior incident or cure")
        if self.status != "potential" and not self.authorities:
            raise ValueError("Unverified procedural assessment")
        for source in self.authorities:
            if (
                source not in verified
                or source.scope == "unexamined"
                or source.verification != "checked"
                or source.version > act.at.date().isoformat()
                or not source.applies(act.at.date().isoformat())
            ):
                raise ValueError("Unsupported procedural authority")


class Alert(Record):
    """Minimal message to one collaborator in the same authenticated workflow."""

    role: Role
    message: Statement


class Decision(Record):
    """Internal prioritization, always subject to human approval."""

    strategy: Statement
    alerts: tuple[Alert, ...] = Field(min_length=1, max_length=7)

    def verify(self, appeal: Role | None) -> None:
        recipients = {item.role for item in self.alerts}
        if len(recipients) != len(self.alerts) or (
            appeal and appeal not in recipients
        ):
            raise ValueError("Missing or duplicate procedural alert")


class Acknowledgment(Record):
    """The actual effect on a colleague's work, not an external communication."""

    impact: Statement


class Revision(Record):
    """Append-only Position.argument under the client party without a filing role."""

    format: Literal["instance/1"] = "instance/1"
    trigger: Act
    prior: tuple[InstanceId, ...]
    submitted: tuple[InstanceId, ...]
    calendar: Calendar
    finding: Finding
    decision: Decision
    acknowledgments: tuple[Acknowledgment, ...]
    tasks: tuple[str, ...]
