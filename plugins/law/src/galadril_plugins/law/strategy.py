"""Private review of a party's positions before projecting a public filing."""

from typing import Annotated, Literal

from galadril_plugins.law.writing import (
    FilingText,
    Ground,
    Narrative,
    Record,
    literal,
)
from pydantic import Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9._-]{1,100}$")]


class Prior(Record):
    """Previous position from this authorized dossier, at its observed revision."""

    key: Key
    revision: int = Field(ge=1)
    ground: Ground


class Objection(Record):
    """An argument made by the opposing party, located in a served brief."""

    filing: Key
    page: int = Field(ge=1)


class Risk(Record):
    """One adverse circumstance. Keep contrary evidence and duties with its impact."""

    finding: str
    evidence: tuple[str, ...]
    impact: str
    communication: str

    @model_validator(mode="after")
    def documented(self) -> "Risk":
        if not all(
            v.strip()
            for v in (
                self.finding,
                self.impact,
                self.communication,
                *self.evidence,
            )
        ):
            raise ValueError("Incomplete confidential assessment")
        return self


def _plain(value: str) -> str:
    return " ".join(value.casefold().split())


class Reasoning(Record):
    """Separate the major premise from its evidence. Ordinals can share a paragraph."""

    applicability: Literal[
        "verified",
        "strongly_supported",
        "plausible_uncertain",
        "seriously_contested",
        "inapplicable",
        "authenticity_unverified",
    ]
    evidence: Literal["established", "partial", "disputed", "missing"]
    operative: Literal["yes", "no", "conditional"]
    merits: Literal["supported", "reserved", "rejected"]
    qualification: str = Field(min_length=1, repr=False)
    incidence: str = Field(min_length=1, repr=False)
    rule: int | None = Field(default=None, ge=1)
    facts: int | None = Field(default=None, ge=1)
    proof: int | None = Field(default=None, ge=1)
    effect: int | None = Field(default=None, ge=1)

    def verify(
        self, ground: Ground, required: frozenset[str], strength: str | None
    ) -> None:
        if (
            not self.qualification.strip()
            or not self.incidence.strip()
            or self.applicability
            in {
                "inapplicable",
                "authenticity_unverified",
                "seriously_contested",
            }
            or self.operative == "no"
            or self.merits == "rejected"
        ):
            raise ValueError("Unusable legal premise")
        if strength == "established" and (
            self.evidence != "established"
            or self.merits != "supported"
            or self.operative != "yes"
            or self.applicability != "verified"
        ):
            raise ValueError("Unsupported certainty")
        if self.rule is None or any(
            n is None or n > len(ground.paragraphs)
            for n in (self.rule, self.facts, self.proof, self.effect)
        ):
            raise ValueError("Missing or orphaned reasoning location")
        if not ground.paragraphs[self.rule - 1].authorities or not required <= {
            a for p in ground.paragraphs for a in p.authorities
        }:
            raise ValueError("Lost legal premise")


class Inquiry(Record):
    """Private disposition, distinct from a request approved for the discussion."""

    holder: str = Field(min_length=1, repr=False)
    indications: str = Field(min_length=1, repr=False)
    incidence: str = Field(min_length=1, repr=False)
    choice: Literal["obtain", "reserve", "unnecessary", "request"]
    reason: str = Field(min_length=1, repr=False)
    request: Ground | None = None

    @model_validator(mode="after")
    def documented(self) -> "Inquiry":
        if not all(
            v.strip()
            for v in (
                self.holder,
                self.indications,
                self.incidence,
                self.reason,
            )
        ):
            raise ValueError("Incomplete inquiry")
        if (self.choice == "request") != (self.request is not None):
            raise ValueError("Missing or unexpected judicial request")
        if self.request and (
            self.request.new
            or not any(p.authorities for p in self.request.paragraphs)
        ):
            raise ValueError("Unfounded judicial request")
        return self


class Assessment(Record):
    """One reasoned choice. A risk without public purpose stays in the audit."""

    key: Key
    change: Literal["initial", "maintain", "new", "reformulate", "withdraw"]
    use: Literal["answer", "support", "duty", "internal"]
    reason: str
    strength: (
        Literal["unfounded", "insufficient", "serious", "established"] | None
    ) = None
    instruction_target: str = Field(default="", repr=False)
    inquiry: Inquiry | None = Field(default=None, repr=False)
    reasoning: Reasoning | None = Field(default=None, repr=False)
    revision: int | None = Field(default=None, ge=1)
    ground: Ground | None = None
    objection: Objection | None = None
    procedure: str = ""
    alternative: str = ""
    risk: Risk | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def consistent(self) -> "Assessment":
        if self.inquiry and (
            not self.instruction_target.strip()
            or (
                self.inquiry.request
                and (
                    not self.ground
                    or self.use != "support"
                    or self.strength != "serious"
                )
            )
        ):
            raise ValueError("Unbound inquiry")
        if self.strength is not None:
            serious = self.strength in ("serious", "established")
            if serious != (self.ground is not None):
                raise ValueError("Inconsistent evidentiary disposition")
            if (
                self.strength == "serious"
                and not self.instruction_target.strip()
            ):
                raise ValueError("Missing targeted evidentiary inquiry")
        if self.risk and self.use not in ("internal", "duty"):
            raise ValueError(
                "A risk needs a private assessment or a reviewed procedural basis"
            )
        carry = self.change in ("maintain", "reformulate", "withdraw")
        if not self.reason.strip() or carry != (self.revision is not None):
            raise ValueError("Missing reason or prior revision")
        if (self.use == "answer") != (self.objection is not None):
            raise ValueError("Locate the actual adverse argument")
        if (
            self.change in ("new", "withdraw") or self.use == "duty"
        ) and not self.procedure.strip():
            raise ValueError("Missing procedural assessment")
        if self.change == "maintain" and self.use != "support":
            raise ValueError("A new reply requires a separate public argument")
        if self.change == "withdraw" and self.use != "internal":
            raise ValueError("An abandoned point is not an argument for relief")
        if self.use == "internal" and self.change not in (
            "initial",
            "withdraw",
        ):
            raise ValueError(
                "An internal observation cannot replace a prior ground"
            )
        publishes = self.use != "internal" and self.change != "maintain"
        if publishes != (self.ground is not None):
            raise ValueError("Inconsistent publication decision")
        # A first answer to newly served relief is new in the private history.
        # An independent ground requires its own public assessment.
        new_ground = self.change == "new" and self.use != "answer"
        if self.ground and self.ground.new != new_ground:
            raise ValueError("Inconsistent new ground")
        return self


type AdviceTopic = Literal[
    "admissibility", "merits", "risks", "proof", "strategy", "actions"
]
TOPICS: dict[AdviceTopic, str] = {
    "admissibility": "Recevabilité",
    "merits": "Fond",
    "risks": "Risques",
    "proof": "Preuves manquantes",
    "strategy": "Stratégie",
    "actions": "Actions prioritaires",
}


class AdviceParagraph(Record):
    """Agent-authored prose with private pointers to the assessed issues."""

    topic: AdviceTopic | None = None
    action: Literal["done", "cabinet", "client", "court"] | None = Field(
        default=None,
        description="For actions distinguish completed checks, immediate office research, client-only steps and proposed court requests.",
    )
    points: tuple[Key, ...] = Field(min_length=1, max_length=64)
    text: str = Field(repr=False)

    @model_validator(mode="after")
    def validate_text(self) -> "AdviceParagraph":
        literal(self.text)
        if self.action and self.topic != "actions":
            raise ValueError("Unexpected action category")
        if len(set(self.points)) != len(self.points):
            raise ValueError("Repeated advice reference")
        return self


class Advice(Record):
    """The agent supplies every substantive sentence, including its recommendation."""

    subject: str = Field(repr=False)
    paragraphs: tuple[AdviceParagraph, ...] = Field(
        min_length=1, max_length=96, repr=False
    )
    recommendation: str = Field(repr=False)

    def body(self) -> str:
        """Keep legacy letters intact and group new paragraphs under trusted labels."""
        if all(p.topic is None for p in self.paragraphs):
            return "\n\n".join(p.text for p in self.paragraphs)
        if any(p.topic is None for p in self.paragraphs):
            raise ValueError("Mixed consultation layouts")
        labels = {
            "done": "Vérifications effectuées",
            "cabinet": "À faire par le cabinet",
            "client": "À demander au client",
            "court": "Démarches juridictionnelles proposées",
        }

        def line(p: AdviceParagraph) -> str:
            return labels[p.action] + " — " + p.text if p.action else p.text

        return "\n\n".join(
            label
            + "\n\n"
            + "\n\n".join(line(p) for p in self.paragraphs if p.topic == key)
            for key, label in TOPICS.items()
            if any(p.topic == key for p in self.paragraphs)
        )

    @model_validator(mode="after")
    def validate_text(self) -> "Advice":
        literal(self.subject)
        literal(self.recommendation)
        if len(self.model_dump_json(exclude_none=True).encode()) > 32768:
            raise ValueError("Advice exceeds private document budget")
        return self

    def reconcile(
        self,
        points: tuple[Assessment, ...],
        *,
        unresolved: frozenset[str] = frozenset(),
    ) -> None:
        """Reject unknown references and silent omissions of private assessments."""
        cited = {k for paragraph in self.paragraphs for k in paragraph.points}
        required = {
            p.key for p in points if p.risk or p.use in {"internal", "duty"}
        } | unresolved
        if not required <= cited <= {p.key for p in points}:
            raise ValueError("Incomplete confidential advice")

    def check_public(self, public: str) -> None:
        """Catch verbatim disclosure. Semantic review remains necessary."""
        view = _plain(public)
        if any(
            _plain(t) in view
            for t in (self.recommendation, *(p.text for p in self.paragraphs))
        ):
            raise ValueError("Private advice in public writing")


class SelectionReview(Record):
    """Reconcile all prior positions without asking the writer to redo unchanged work."""

    assessments: tuple[Assessment, ...] = Field(min_length=1)
    narrative: tuple[Narrative, ...] = ()

    def check_reasoning(self, required: dict[str, frozenset[str]]) -> None:
        """A missing trigger cannot silently delete the controlling law."""
        points = {p.key: p for p in self.assessments}
        if not required.keys() <= points.keys():
            raise ValueError("Unassigned controlling rule")
        for point in self.assessments:
            if point.strength is not None and not point.reasoning:
                raise ValueError(
                    "Missing independent legal and evidentiary review"
                )
            if point.ground:
                if not point.reasoning:
                    raise ValueError("Unexamined public ground")
                point.reasoning.verify(
                    point.ground,
                    required.get(point.key, frozenset()),
                    point.strength,
                )
            elif required.get(point.key):
                raise ValueError("Controlling rule absent from filing")

    def requests(self, approved: frozenset[str]) -> tuple[Ground, ...]:
        """Require separate owner authority for precisely the proposed inquiries."""
        selected = {
            p.key: p.inquiry.request
            for p in self.assessments
            if p.inquiry and p.inquiry.request
        }
        if approved != selected.keys():
            raise ValueError("Unapproved or missing evidentiary request")
        return tuple(selected.values())

    def select(
        self,
        prior: tuple[Prior, ...],
        served: dict[str, int],
        *,
        recapitulate: bool,
        confirmed_withdrawals: frozenset[str] = frozenset(),
        known_risks: frozenset[str] = frozenset(),
        approved_duties: frozenset[str] = frozenset(),
        approved_support: frozenset[str] = frozenset(),
        approved_inquiries: frozenset[str] = frozenset(),
    ) -> FilingText:
        """Use fresh owner pins and previously authorized objection page limits.

        The operator determines the procedural need for a full recapitulation.
        No abandonment is inferred from silence or from an adverse document.
        """
        old = {p.key: p for p in prior}
        choices = {p.key: p for p in self.assessments}
        if (
            len(old) != len(prior)
            or len(choices) != len(self.assessments)
            or old.keys()
            != {p.key for p in self.assessments if p.revision is not None}
            or not known_risks <= {p.key for p in self.assessments if p.risk}
            or set(approved_duties)
            != {p.key for p in self.assessments if p.use == "duty"}
            or set(approved_support)
            != {
                p.key
                for p in self.assessments
                if p.use == "support" and p.change != "maintain"
            }
            or set(confirmed_withdrawals)
            != {p.key for p in self.assessments if p.change == "withdraw"}
        ):
            raise ValueError("Incomplete, ambiguous or unconfirmed disposition")
        public: list[Ground] = []
        for point in self.assessments:
            if (
                point.revision is not None
                and old[point.key].revision != point.revision
            ):
                raise ValueError("Stale position")
            if (
                point.objection
                and served.get(point.objection.filing, 0) < point.objection.page
            ):
                raise ValueError("Unknown adverse page")
            if point.change == "maintain" and recapitulate:
                public.append(
                    old[point.key].ground.model_copy(update={"new": False})
                )
            elif point.ground is not None:
                public.append(point.ground)
        public.extend(self.requests(approved_inquiries))
        filing = FilingText(narrative=self.narrative, grounds=tuple(public))
        self.check_confidentiality(filing.encode())
        return filing

    def check_confidentiality(self, public: str) -> None:
        """Catch verbatim leaks. Paraphrases and misleading omissions need human review."""
        view = _plain(public)
        if "note interne — confidentiel" in view:
            raise ValueError("Private note in public writing")
        for point in self.assessments:
            if point.use != "internal":
                continue
            private = [point.reason, point.alternative, point.procedure]
            if risk := point.risk:
                private.extend((risk.finding, risk.impact, risk.communication))
            if any(_plain(value) in view for value in private if value.strip()):
                raise ValueError("Private assessment in public writing")

    def confidential_note(self) -> str:
        """Render a plain-text owner copy, never a court exhibit or author input."""
        lines = ["NOTE INTERNE — CONFIDENTIEL — NE PAS COMMUNIQUER"]
        for item in self.assessments:
            lines.extend(
                ("", f"{item.key} · {item.change} · {item.use}", item.reason)
            )
            if risk := item.risk:
                lines.extend(
                    (
                        "Circonstance — " + risk.finding,
                        "Preuves contraires — "
                        + (" · ".join(risk.evidence) or "Aucune identifiée"),
                        "Incidence — " + risk.impact,
                        "Communication — " + risk.communication,
                    )
                )
            if item.procedure:
                lines.append("Procédure — " + item.procedure)
            if item.alternative:
                lines.append("Option — " + item.alternative)
        return "\n".join(lines)

    def private_positions(self) -> tuple[dict[str, str], ...]:
        """Fields of private law.core Positions, linked without the public filing role."""
        return tuple(
            {
                "grounds": point.key,
                "relief": point.change,
                "argument": point.use,
                "counterargument": point.model_dump_json(exclude_none=True),
            }
            for point in self.assessments
        )
