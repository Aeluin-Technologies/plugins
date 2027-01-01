"""Persist a client-reviewed draft with a separate non-publishable audit trail."""

from dataclasses import dataclass
from typing import Literal, Protocol

from galadril_plugin_sdk.instances import Instance, InstanceContext
from galadril_plugins.contentieux_administratif.litigation.incidents import (
    InstructionPlan,
)
from galadril_plugins.contentieux_administratif.litigation.purpose import (
    FilingKind,
    specific_purpose,
)
from galadril_plugins.law.strategy import (
    TOPICS,
    Advice,
    Key,
    Prior,
    SelectionReview,
)
from galadril_plugins.law.writing import Page, Record, literal
from pydantic import Field, JsonValue, model_validator

from .consultations import Omission, ResearchReview
from .opening import Opening


class Writer(Protocol):
    """Owner-authorized GOL adapter. Each operation is subject to live authorization."""

    async def entity(
        self,
        symbol: str,
        *,
        documents: tuple[str, ...] = (),
        **fields: JsonValue,
    ) -> Instance: ...
    async def link(
        self, symbol: str, **roles: Instance | tuple[Instance, ...]
    ) -> None: ...


class FilingStrategy(Record):
    """Private decision about the scope of a single multi-act application."""

    acts: tuple[Key, ...] = Field(min_length=2)
    choice: Literal["single", "separate", "undecided"]
    reason: str = Field(min_length=1, repr=False)


class Submission(Record):
    """Author output. No power to grant access, alter the mandate or order filing."""

    kind: Literal[
        "requete",
        "defense",
        "replique",
        "duplique",
        "observations",
        "complementaire",
        "recapitulatif",
        "note_delibere",
        "demande_instruction",
        "renouvellement_instruction",
    ]
    subject: str
    review: SelectionReview
    advice: Advice = Field(repr=False)
    strategy: FilingStrategy | None = Field(default=None, repr=False)
    omitted_authorities: tuple[Omission, ...] = ()

    def reconcile_questions(
        self, questions: frozenset[str], acts: tuple[str, ...]
    ) -> None:
        """Never lose an issue between the authorized research plan and GOL."""
        points = {p.key: p for p in self.review.assessments}
        if (
            not questions
            or len(points) != len(self.review.assessments)
            or not questions <= points.keys()
            or any(points[k].strength is None for k in questions)
        ):
            raise ValueError("Unresolved research disposition")
        for point in points.values():
            if (
                point.strength == "serious" or point.instruction_target.strip()
            ) and not point.inquiry:
                raise ValueError("Missing reasoned inquiry disposition")
        if any(
            p.topic == "actions" and not p.action
            for p in self.advice.paragraphs
        ):
            raise ValueError("Unassigned confidential action")
        if {p.topic for p in self.advice.paragraphs} != set(TOPICS):
            raise ValueError("Incomplete advice sections")
        if len(acts) > 1:
            strategy = self.strategy
            if (
                not strategy
                or strategy.choice != "single"
                or sorted(strategy.acts) != sorted(acts)
                or not any(
                    p.topic == "strategy" and p.text == strategy.reason
                    for p in self.advice.paragraphs
                )
            ):
                raise ValueError(
                    "Separate or unreasoned applications require a different draft"
                )
        elif self.strategy:
            raise ValueError("Unexpected multi-act strategy")

    @model_validator(mode="after")
    def purpose(self) -> "Submission":
        self.advice.reconcile(self.review.assessments)
        if not specific_purpose(literal(self.subject), FilingKind(self.kind)):
            raise ValueError("Missing distinct filing purpose")
        return self


@dataclass(frozen=True, slots=True, repr=False)
class Dossier:
    """Fresh records and decisions supplied by the invoking owner, outside author JSON."""

    case: Instance
    proceeding: Instance
    author: Instance
    requests: tuple[str, ...]
    research_questions: frozenset[str] = frozenset()
    challenged_acts: tuple[str, ...] = ()
    prior: tuple[Prior, ...] = ()
    events: tuple[Instance, ...] = ()
    exhibits: tuple[Instance, ...] = ()
    authorities: tuple[Instance, ...] = ()
    opening: Opening | None = None
    instruction: InstructionPlan | None = None
    unresolved: frozenset[str] = frozenset()
    known_risks: frozenset[str] = frozenset()
    approved_duties: frozenset[str] = frozenset()
    approved_support: frozenset[str] = frozenset()
    approved_inquiries: frozenset[str] = frozenset()
    controlling: tuple[tuple[str, frozenset[str]], ...] = ()
    confirmed_withdrawals: frozenset[str] = frozenset()
    recapitulate: bool = False
    research: ResearchReview | None = None
    consulted_pages: frozenset[Page] = frozenset()


async def record_draft(
    writer: Writer,
    submission: Submission,
    dossier: Dossier,
    *,
    served: dict[str, int],
) -> Instance:
    """Build a review candidate. Link it to the case last, never mark it served.

    The caller controls the ordered requests, prior revisions, service receipts,
    procedural order and allowed initiatives. Draft projection independently
    checks current links, exhibit pages, research and roles before release.
    """
    if dossier.controlling or (
        dossier.research_questions and dossier.authorities
    ):
        if len(dict(dossier.controlling)) != len(dossier.controlling):
            raise ValueError("Duplicate legal issue")
        submission.review.check_reasoning(dict(dossier.controlling))
    if (
        dossier.research_questions
        or dossier.challenged_acts
        or submission.strategy
        or any(p.strength for p in submission.review.assessments)
    ):
        if not dossier.challenged_acts or len(
            set(dossier.challenged_acts)
        ) != len(dossier.challenged_acts):
            raise ValueError("Missing or repeated challenged act")
        submission.reconcile_questions(
            dossier.research_questions, dossier.challenged_acts
        )
    submission.advice.reconcile(
        submission.review.assessments, unresolved=dossier.unresolved
    )
    public = submission.review.select(
        dossier.prior,
        served,
        recapitulate=dossier.recapitulate or submission.kind == "recapitulatif",
        approved_duties=dossier.approved_duties,
        known_risks=dossier.known_risks,
        approved_support=dossier.approved_support,
        approved_inquiries=dossier.approved_inquiries,
        confirmed_withdrawals=dossier.confirmed_withdrawals,
    )
    kind = FilingKind(submission.kind)
    plan = dossier.instruction
    if kind.motion != (plan is not None) or (
        plan
        and (
            len(plan.measures) != len(dossier.requests)
            or any(
                "\n" in request or "\r" in request
                for request in dossier.requests
            )
        )
    ):
        raise ValueError("Missing or incomplete owner instruction")
    if kind.letter_title and any(g.new for g in public.grounds):
        raise ValueError("Cannot introduce a new ground through correspondence")
    if public.unconsulted(dossier.consulted_pages):
        raise ValueError("Unconsulted exhibit page in public draft")
    body = public.encode()
    resources = (
        ("Case", (dossier.case,)),
        ("Proceeding", (dossier.proceeding,)),
        ("Party", (dossier.author,)),
        ("TimelineEntry", dossier.events),
        ("Exhibit", dossier.exhibits),
        ("ResearchNote", dossier.authorities),
    )
    rows = tuple(row for _, records in resources for row in records)
    if len({row.instance_id for row in rows}) != len(rows):
        raise ValueError("Repeated dossier input")
    for row in rows[1:]:
        InstanceContext(version=1, instances=(dossier.case, row))
    if any(
        row.definition.symbol != symbol
        or row.state != "active"
        or row.definition.ontology_id != "law.core"
        or row.definition.module_version not in {"0.9.0", "0.10.0"}
        for symbol, records in resources
        for row in records
    ):
        raise ValueError("Invalid owner input")
    if len(set(dossier.requests)) != len(dossier.requests) or (
        not dossier.requests and submission.kind != "note_delibere"
    ):
        raise ValueError("Missing or repeated mandated request")
    if not specific_purpose(
        submission.subject,
        FilingKind(submission.kind),
        case=str(dossier.case.body.fields.get("title", "")),
        procedure="rep"
        if dossier.proceeding.body.fields.get("procedure")
        in ("exces_pouvoir", "exces_de_pouvoir")
        else "",
        requests=dossier.requests,
    ):
        raise ValueError("Missing distinct filing purpose")
    relief = "\n\n".join(literal(value) for value in dossier.requests)
    submission.review.check_confidentiality(submission.subject + "\n" + relief)
    submission.advice.check_public(
        "\n".join((submission.subject, relief, body))
    )
    if plan and any(
        secret.casefold()
        in " ".join((submission.subject, relief, body)).casefold()
        for secret in (plan.reason, plan.checks)
    ):
        raise ValueError("Private instruction in public text")
    keys = {
        k for g in public.grounds for p in g.paragraphs for k in p.authorities
    }
    if dossier.research is not None:
        dossier.research.verify(
            dossier.authorities, keys, submission.omitted_authorities
        )
    elif keys or dossier.authorities or submission.omitted_authorities:
        raise ValueError("Missing legal consultation register")
    if not {key for f in public.narrative for key in f.events} <= {
        e.instance_id for e in dossier.events
    }:
        raise ValueError("Missing event")
    common = {"source": dossier.case, "proceeding": dossier.proceeding}
    private = tuple(
        [
            await writer.entity(
                "Position",
                grounds=fields["grounds"],
                relief=fields["relief"],
                argument=fields["argument"],
                counterargument=fields["counterargument"],
            )
            for fields in submission.review.private_positions()
        ]
    )
    private += (
        await writer.entity(
            "Position",
            grounds="Note confidentielle",
            relief="Analyse interne",
            argument=submission.kind,
            counterargument=submission.review.confidential_note(),
        ),
        await writer.entity(
            "Position",
            grounds="Consultation confidentielle",
            relief="Analyse interne",
            argument="law.advice/1",
            counterargument=submission.advice.model_dump_json(
                exclude_none=True
            ),
        ),
    )
    if submission.strategy:
        private += (
            await writer.entity(
                "Position",
                grounds="Périmètre du recours",
                relief="Analyse interne",
                argument="law.strategy/1",
                counterargument=submission.strategy.model_dump_json(),
            ),
        )
    if plan:
        private += (
            await writer.entity(
                "Position",
                grounds="Mesures sollicitées",
                relief="Analyse interne",
                argument=submission.kind,
                counterargument=plan.model_dump_json(),
            ),
        )
    if dossier.opening and submission.kind == "requete":
        private += (
            await writer.entity(
                "Position",
                grounds="Identités et compétence",
                relief="Analyse interne",
                argument=submission.kind,
                counterargument=dossier.opening.audit(),
            ),
        )
    if dossier.research is not None:
        for omitted in submission.omitted_authorities:
            version = next(
                v
                for v in dossier.research.versions
                if v.identifier == omitted.identifier
            )
            private += (
                await writer.entity(
                    "Position",
                    relief="Analyse interne",
                    grounds="Autorité écartée",
                    argument=omitted.identifier + " " + version.fingerprint(),
                    counterargument=omitted.reason,
                ),
            )
    await writer.link(
        "CasePositions", **common, party=dossier.author, target=private
    )
    additions: dict[str, JsonValue] = {}
    if plan:
        additions["requested_measures"] = list(plan.measures)
    filing = await writer.entity(
        "Filing",
        title=submission.subject,
        kind=submission.kind,
        revision_number="1",
        body=body,
        documents=(),
        **additions,
    )
    scope = {**common, "filing": filing}
    for relation, targets in (
        ("CaseExhibits", dossier.exhibits),
        ("CaseTimeline", dossier.events),
    ):
        if targets:
            await writer.link(relation, **scope, target=targets)
    if relief or dossier.authorities:
        position = await writer.entity(
            "Position", grounds="dispositif", relief=relief
        )
        await writer.link(
            "CasePositions", **scope, party=dossier.author, target=position
        )
        if dossier.authorities:
            await writer.link(
                "CaseResearch",
                **common,
                position=position,
                target=dossier.authorities,
            )
    await writer.link("CaseFilings", **common, target=filing)
    return filing
