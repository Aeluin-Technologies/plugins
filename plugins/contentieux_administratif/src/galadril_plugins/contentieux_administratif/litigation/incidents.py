"""Private, versioned procedural advice. No generated value authorizes a filing."""

from operator import not_
from typing import Annotated, Literal, Self

from galadril_plugin_sdk.instances import InstanceId
from pydantic import Field, field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema

from .calendar import Act, Calendar, JudgmentSections, Kind, Measure
from .conditions import Record, Source, Statement
from .mediation import Advice

type Role = Literal[
    "procedure",
    "faits",
    "question",
    "redaction",
    "appel",
    "cassation",
]


class JudicialDefect(Record):
    """Anchor a claimed irregularity to the section under review, not the outcome."""

    category: Literal[
        "omitted_relief",
        "unanswered_ground",
        "insufficient_reasons",
        "procedure",
        "other_irregularity",
    ]
    section: Literal["visas", "reasons", "disposition"]
    excerpt: Statement
    impact: Statement

    def verify(self, sections: JudgmentSections) -> None:
        """A verbatim anchor establishes provenance, not legal sufficiency."""
        passage = {
            "visas": sections.visas,
            "reasons": sections.reasons,
            "disposition": sections.disposition,
        }[self.section]
        if not passage or self.excerpt not in passage:
            raise ValueError("Unbound judicial defect")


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
    defects: tuple[JudicialDefect, ...] = Field(
        default=(), max_length=16, exclude_if=not_
    )


class InstructionPlan(Record):
    """Private suggestions for the judge, never an order, public text or a deadline."""

    measures: tuple[Measure, ...] = Field(min_length=1, max_length=9)
    reason: Statement
    checks: Statement

    @field_validator("measures")
    @classmethod
    def distinct(cls, values: tuple[Measure, ...]) -> tuple[Measure, ...]:
        """Maintain one explicit disposition per requested measure."""
        if len(set(values)) != len(values):
            raise ValueError("Repeated measure")
        return values


def _absent(value: object) -> bool:
    return value is None


class _Advice[T](Record):
    """A specialist's advice. Unknown evidence can only support an open question."""

    status: Literal["regular", "potential", "established", "cured", "grievance"]
    rule: Statement
    conditions: Statement
    facts: Statement
    uncertainty: Statement
    benefit: Statement
    risk: Statement
    action: Statement
    initiative: InstructionPlan | None = Field(default=None, exclude_if=_absent)
    affected: tuple[Statement, ...] = Field(default=(), max_length=16)
    authorities: tuple[T, ...] = Field(default=(), max_length=8)
    resolution: Statement | None = None
    judgment: JudgmentReview | None = None


class ReviewDraft(_Advice[Annotated[int, Field(ge=1)]]):
    """Only the current receipt can supply a source, its version and its verification."""

    @model_validator(mode="after")
    def consistent_disposition(self) -> Self:
        """Constrain new allegations without rewriting legacy private assessments."""
        if self.judgment is not None and bool(self.judgment.defects) != (
            self.status in ("established", "grievance")
        ):
            raise ValueError("Judicial incident and reported defects disagree")
        return self

    def bind(self, sources: tuple[Source, ...]) -> "Finding":
        """Resolve distinct one-based selections before verifying date and legal scope."""
        if len(set(self.authorities)) != len(self.authorities) or any(
            not 1 <= number <= len(sources) for number in self.authorities
        ):
            raise ValueError("Invalid procedural authority selection")
        return Finding.model_validate(
            {
                **self.model_dump(exclude={"authorities"}),
                "authorities": tuple(
                    sources[number - 1] for number in self.authorities
                ),
            }
        )


class MediationDraft(ReviewDraft):
    """Request negotiation advice only for actual proposals."""

    mediation: Advice


class Finding(_Advice[Source]):
    """Persist full authorities even when the generation used local ordinals."""

    mediation: Advice | None = Field(default=None, exclude_if=_absent)

    def verify(
        self, act: Act, verified: frozenset[Source], *, has_previous: bool
    ) -> None:
        """Require independent source and date checks before relying on an assessment."""
        if (act.mediation == "proposal") != bool(self.mediation):
            raise ValueError("Missing or misplaced mediation review")
        if (act.kind == Kind.JUDGMENT) != (self.judgment is not None):
            raise ValueError("Missing or misplaced judgment review")
        if (
            self.judgment
            and self.status != "potential"
            and not (
                act.decision_revision
                and act.judgment_sections
                and act.judgment_sections.complete
            )
        ):
            raise ValueError(
                "Incomplete judicial decision requires a provisional assessment"
            )
        if self.judgment and act.judgment_sections:
            for defect in self.judgment.defects:
                defect.verify(act.judgment_sections)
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

    # Historical addresses are readable, but new decisions must route by question.
    role: Role | SkipJsonSchema[Literal["normes", "jurisprudence"]]
    message: Statement


class Decision(Record):
    """Internal prioritization, always subject to human approval."""

    strategy: Statement
    initiative: InstructionPlan | None = Field(default=None, exclude_if=_absent)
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
    initiative: InstructionPlan | None = Field(default=None, exclude_if=_absent)


type Passage = Annotated[str, Field(min_length=1, max_length=240)]


class RemedyReply(Acknowledgment):
    """Bind the remedy specialist's comparison to the exact authorized text projections."""

    judgment_excerpt: Passage
    filing_excerpts: tuple[Passage, ...] = Field(min_length=1, max_length=32)
    objection: Statement

    def verify(self, judgment: str, copies: tuple[str, ...]) -> None:
        """Reject missing, misattributed and ambiguous excerpts before private persistence."""
        if len(copies) != len(self.filing_excerpts):
            raise ValueError("Incomplete remedy review")
        for text, excerpt in zip(
            (judgment, *copies),
            (self.judgment_excerpt, *self.filing_excerpts),
            strict=True,
        ):
            if text.find(excerpt) < 0 or text.find(excerpt) != text.rfind(
                excerpt
            ):
                raise ValueError("Unbound remedy excerpt")


class Revision(Record):
    """Append-only Position.argument under the client party without a filing role."""

    format: Literal["instance/1"] = "instance/1"
    history_digest: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    trigger: Act
    prior: tuple[InstanceId, ...]
    submitted: tuple[InstanceId, ...]
    calendar: Calendar
    finding: Finding
    decision: Decision
    acknowledgments: tuple[RemedyReply | Acknowledgment, ...]
    tasks: tuple[str, ...]
