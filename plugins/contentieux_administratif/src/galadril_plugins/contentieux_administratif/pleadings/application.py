"""Resolve, review and refresh a single authorized pleading."""

from dataclasses import dataclass, field
from datetime import date

from galadril_plugin_sdk.instances import InstanceId
from galadril_plugins.contentieux_administratif.litigation.correspondence import (
    Source,
)
from galadril_plugins.contentieux_administratif.litigation.letter_request import (
    LetterBindings,
    document_request,
)
from galadril_plugins.contentieux_administratif.litigation.purpose import (
    FilingKind,
    specific_purpose,
)
from galadril_plugins.contentieux_administratif.pleadings.details import (
    challenged,
    check_pleading_text,
    chronology,
    event_day,
    inventory,
    parties,
    postal_address,
    print_paragraphs,
    references,
    subject_line,
    written_date,
)
from galadril_plugins.contentieux_administratif.pleadings.graph import (
    Evidence,
    PleadingRecords,
    Targets,
    one,
    text,
)
from galadril_plugins.contentieux_administratif.pleadings.prose import (
    ExhibitCheck,
    Scope,
    project,
)
from galadril_plugins.law.writing import FilingText, Page
from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter

from ..litigation.calendar import Measure
from ..litigation.mediation import Authorization
from ..research.identities import AddressResult, DirectorySpecialist
from ..research.temporal import Digest
from .joinder import JoinderRequest, project_request
from .linked import Appendix, appendices, linked_exhibits
from .opening import Opening
from .proof import (
    DatedEvent,
    DateGap,
    PageTexts,
    ProofReview,
    ProofTarget,
    date_gaps,
    proof_issues,
    proof_targets,
)


class Selection(BaseModel):
    """The signer confirms the place independently of the court and private address."""

    model_config = ConfigDict(
        frozen=True, strict=True, extra="forbid", hide_input_in_errors=True
    )
    case_id: InstanceId
    proceeding_id: InstanceId
    filing_id: InstanceId
    author_id: InstanceId
    signed_on: date
    historical: frozenset[Digest] = Field(
        default=frozenset(), max_length=60, repr=False
    )
    opening: Opening | None = Field(default=None, repr=False)
    mediation: Authorization | None = Field(default=None, repr=False)
    joinder: JoinderRequest | None = Field(default=None, repr=False)
    appendices: tuple[Appendix, ...] = Field(
        default=(), max_length=32, repr=False
    )
    linked_productions: tuple[InstanceId, ...] = Field(
        default=(), max_length=32, repr=False
    )
    exhibit_checks: tuple[ExhibitCheck, ...] = ()
    consulted_pages: frozenset[Page] = frozenset()
    proof_reviews: tuple[ProofReview, ...] = Field(
        default=(), repr=False, max_length=1024
    )
    signature_city: str | None = Field(
        default=None,
        max_length=128,
        pattern=r"^\p{L}(?:[\p{L}\p{M}0-9 .’'()-]*[\p{L}\p{M}0-9.)])?$",
    )


@dataclass(frozen=True, slots=True, repr=False)
class SourceGap:
    """Private candidates for review, not a decision to disclose or a defect."""

    elsewhere: frozenset[str]
    outside_inventory: frozenset[str]


@dataclass(frozen=True, slots=True, repr=False)
class Pleading:
    """Confidential review material for the signing user only."""

    selection: Selection
    workspace_id: str
    installation_id: str
    tenant_id: str
    actor_id: str
    variables: dict[str, str]
    sources: tuple[Source, ...]
    literal_body: str
    review_issues: tuple[str, ...] = ()
    proofs: tuple[ProofTarget, ...] = ()
    dated_events: tuple[DatedEvent, ...] = ()
    address_searches: tuple[tuple[str, AddressResult], ...] = field(
        default=(), repr=False, compare=False
    )

    address_alerts: tuple[str, ...] = field(default=(), repr=False)

    def date_gaps(self, pages: PageTexts) -> tuple[DateGap, ...]:
        """Review the current owner's cited originals without modifying the filing."""
        return date_gaps(
            self.proofs, self.dated_events, self.selection.exhibit_checks, pages
        )

    def compare_documents(
        self, ground: int, assessed: frozenset[str]
    ) -> SourceGap:
        """Compare a retained assessment to its own discussion or the facts (zero).

        Only the authorized owner supplies the reviewed document set. A source
        can inform private strategy without being necessary in the final text.
        This comparison never fetches a document or expands the inventory.
        """
        focus = tuple(p for p in self.proofs if p.ground == ground)
        if not focus:
            raise ValueError("Unknown ground")
        missing = assessed.difference(doc for p in focus for doc in p.documents)
        inventory = {
            doc
            for row in self.sources
            if row.definition.symbol == "Exhibit"
            for doc in row.documents
        }
        return SourceGap(
            missing.intersection(inventory), missing.difference(inventory)
        )


async def prepare_pleading(
    store: PleadingRecords,
    selection: Selection,
    *,
    identify_missing: DirectorySpecialist | None = None,
) -> Pleading:
    """Resolve the selected filing, parties, relief, authorities and exhibits.

    Uses an authenticated owner session. The filing body contains only
    reviewed plain text. The template supplies structure and signature.
    """
    evidence = Evidence(store)
    case = await evidence.entity(selection.case_id, "Case")
    proceeding_id = selection.proceeding_id
    filing_id = selection.filing_id
    one(
        await evidence.links(
            "CaseProceedings", target=proceeding_id, source=case.instance_id
        )
    )
    one(
        await evidence.links(
            "CaseFilings",
            target=filing_id,
            source=case.instance_id,
            proceeding=proceeding_id,
        )
    )
    proceeding, filing = await evidence.entities(
        ((proceeding_id, "Proceeding"), (filing_id, "Filing"))
    )
    participant_scope = {"source": proceeding_id}
    venues, claimants, defendants, acts = await evidence.related(
        Targets("ProceedingCourt", "Court", participant_scope),
        Targets("ProceedingClaimants", "Party", participant_scope),
        Targets("ProceedingDefendants", "Party", participant_scope),
        Targets("ProceedingContestedActs", "ContestedAct", participant_scope),
    )
    issues: set[str] = set()
    court = venues[0] if len(venues) == 1 else None
    kind = FilingKind(text(filing, "kind"))
    confirmed = court and (
        not kind.initial
        or (
            selection.opening
            and selection.opening.matches(court, selection.signed_on)
        )
    )
    if not confirmed:
        issues.add("court.review_required")
    display_court = (
        text(court, "name")
        if court and (confirmed or not selection.opening)
        else "Juridiction à confirmer"
    )
    details = await parties(
        evidence,
        proceeding_id,
        selection.author_id,
        filing,
        issues,
        selection.opening,
        selection.signed_on,
        claimants=claimants,
        defendants=defendants,
    )
    searches: list[tuple[str, AddressResult]] = []
    alerts: list[str] = []
    if details["nature"] == "requete":
        specialist = identify_missing or DirectorySpecialist(None, {})
        if selection.historical and specialist.allow_live:
            specialist = DirectorySpecialist(None, {})
        for party in (*claimants, *defendants):
            signer = party.instance_id == selection.author_id
            if signer and selection.opening:
                continue
            invalid = f"party.{party.instance_id}.postal_address" in issues
            if postal_address(party) and not invalid and not signer:
                continue
            if specialist.allow_live:
                await evidence.refresh()
            result = await specialist(party, refresh=True)
            if specialist.allow_live:
                await evidence.refresh()
            searches.append((party.instance_id, result))
            name = (
                text(party, "name", optional=True)
                if not signer
                else "la partie signataire"
            )
            action = {
                "client": "Ajouter le domicile depuis le coffre ou le demander au client.",
                "closed": "Recherche en ligne interdite dans ce périmètre. Vérifier les sources autorisées.",
                "identifier_required": "Identifier la personne morale ou son service dans un registre public.",
                "unconfirmed": "Lever l’ambiguïté du résultat officiel.",
                "unavailable": "Réessayer la recherche officielle indisponible.",
                "candidate": "Contrôler le rattachement, la date et la nature de l’adresse avant enregistrement.",
                "record": "Contrôler la fiche autorisée.",
            }[result.status]
            alerts.append(
                f"Adresse de {name or 'la partie'} à compléter. {action}"
            )
            issues.add(f"party.{party.instance_id}.lookup_required")
    scope = {
        "filing": filing_id,
        "source": case.instance_id,
        "proceeding": proceeding_id,
    }
    exhibits, positions = await evidence.related(
        Targets("CaseExhibits", "Exhibit", scope),
        Targets(
            "CasePositions", "Position", {**scope, "party": selection.author_id}
        ),
    )
    if any(
        "counterargument" in position.body.fields
        and position.body.fields["counterargument"]
        for position in positions
    ):
        raise ValueError("Confidential assessment linked as public relief")
    if not positions and details["nature"] != "note-delibere":
        raise ValueError("Missing author relief")
    relief = dict.fromkeys(
        request
        for position in positions
        if (
            request := text(
                position,
                "relief",
                optional=details["nature"] == "note-delibere",
            )
        )
    )
    requested = filing.body.fields.get("requested_measures")
    if kind.motion:
        measures = TypeAdapter(list[Measure]).validate_python(
            requested, strict=True
        )
        requests = [part for block in relief for part in block.split("\n\n")]
        if (
            len(positions) != 1
            or len(set(requests)) != len(requests)
            or not all(part.strip() for part in requests)
            or not measures
            or len(set(measures)) != len(measures)
            or len(measures) != len(requests)
        ):
            raise ValueError("Inconsistent requested measures")
    elif requested is not None:
        raise ValueError("Unexpected requested measures")
    contested = challenged(
        acts, "" if kind.letter_title else details["procedure"]
    )
    title = text(filing, "title")
    raw = text(filing, "body")
    prose = FilingText.decode(raw)
    if selection.appendices:
        exhibits += await appendices(
            evidence,
            proceeding_id,
            selection.author_id,
            selection.appendices,
            exhibits,
        )
    if selection.linked_productions:
        exhibits += await linked_exhibits(
            evidence,
            proceeding_id,
            selection.linked_productions,
            exhibits,
            prose.unconsulted(frozenset()) if prose else frozenset(),
        )
    if not specific_purpose(
        subject_line(title, acts, details["procedure"], kind)
        if kind.initial and not prose
        else title,
        kind,
        case=text(case, "title", optional=True),
        act=contested,
        procedure=details["procedure"],
        requests=tuple(relief),
    ):
        issues.add("filing.specific_purpose")
    subject = (
        title
        if prose
        else subject_line(title, acts, details["procedure"], kind)
    )
    if "filing.specific_purpose" in issues:
        subject = "Objet de cette production à préciser"
    labels: dict[str, str] = {}
    pinpoints: set[tuple[str, str, str]] = set()
    if selection.historical:
        issues.add("historical.review_only")
    audit = await references(
        evidence,
        positions,
        case.instance_id,
        proceeding_id,
        selection.signed_on,
        labels,
        pinpoints,
        historical=selection.historical,
    )
    events = await evidence.targets("CaseTimeline", "TimelineEntry", **scope)
    proofs: tuple[ProofTarget, ...] = ()
    if prose:
        if prose.unconsulted(selection.consulted_pages):
            issues.add("exhibits.page_not_consulted")
        facts, body = await project(
            prose,
            evidence,
            Scope(
                case.instance_id,
                proceeding_id,
                filing_id,
                selection.author_id,
                selection.signed_on,
            ),
            exhibits,
            events,
            labels,
            selection.exhibit_checks,
            pinpoints,
            issues,
            letter=bool(kind.letter_title),
        )
        proofs = await proof_targets(
            evidence,
            filing,
            selection.case_id,
            proceeding_id,
            selection.author_id,
            prose,
            selection.exhibit_checks,
        )
    else:
        body = print_paragraphs(
            raw, labels, {text(item, "number") for item in exhibits}
        )
        facts = "" if kind.letter_title else chronology(events, exhibits)
        if events:
            issues.add("facts.require_public_narrative")
    issues.update(proof_issues(proofs, selection.proof_reviews))
    if "[jonction]" in body:
        raise ValueError("Use a reviewed joinder request")
    if (kind == FilingKind.MEDIATION) != bool(selection.mediation):
        raise ValueError("Missing or unrelated client instruction")
    if selection.mediation:
        from ..litigation.monitor import CabinetScope, mediation_letter

        client = CabinetScope(
            case=selection.case_id,
            proceeding=proceeding_id,
            party=selection.author_id,
            side="claimant"
            if details["position"] == "requerant"
            else "defendant",
        )
        expected = await mediation_letter(
            evidence, client, selection.mediation, selection.signed_on
        )
        if (
            exhibits
            or events
            or audit
            or prose
            or len(positions) != 1
            or (subject, body, "".join(relief), text(one(positions), "grounds"))
            != expected
        ):
            raise ValueError("Altered mediation response")
    if selection.joinder:
        if kind.letter_title:
            raise ValueError("Review procedural correspondence separately")
        discussion, request_text = await project_request(
            evidence, proceeding_id, selection.joinder
        )
        body = discussion + "\n\n" + body
        relief = {request_text: None, **relief}
    variables = {
        **details,
        "court": display_court,
        "number": text(proceeding, "number", optional=True),
        "signature_city": selection.signature_city or "",
        "document_date": written_date(selection.signed_on),
        "contested": contested,
        "subject": subject,
        "body": body,
        "facts": facts,
        "exhibits": inventory(
            exhibits,
            initial=details["nature"] == "requete",
            signed_on=selection.signed_on,
        ),
        "references": audit,
        "relief": "\n\n".join(relief),
    }
    if kind.letter_title and any(
        "|" in request or "[" in request for request in relief
    ):
        raise ValueError("Unexpected control in letter request")
    check_pleading_text(variables)
    if not prose and "||P|" in variables["body"]:
        issues.add("exhibits.check_locators_against_originals")
    return Pleading(
        selection,
        case.workspace_id,
        case.installation_id,
        case.tenant_id,
        case.actor_id,
        variables,
        evidence.sources(),
        text(filing, "body"),
        tuple(sorted(issues)),
        proofs,
        tuple(
            (
                event_day(event),
                event.body.documents,
            )
            for event in events
        )
        if proofs
        else (),
        tuple(searches),
        tuple(alerts),
    )


async def reviewed_pleading(
    store: PleadingRecords, reviewed: Pleading, bindings: LetterBindings
) -> dict[str, JsonValue]:
    """Re-authorize every selected source before submitting to the owner vault endpoint.

    Bindings refer to the installed pleadings.json template and case-scoped
    signatory handles. Neither this request nor its preview is model input.
    """
    fresh = await prepare_pleading(store, reviewed.selection)
    if reviewed != fresh:
        raise ValueError("Review updated pleading sources before compilation")
    if fresh.review_issues:
        raise ValueError(
            "Incomplete filing review: " + ", ".join(fresh.review_issues)
        )
    opening = fresh.selection.opening
    if (
        opening
        and fresh.variables["nature"] == "requete"
        and (
            bindings.party_name != opening.party_name
            or bindings.party_address != opening.party_address
        )
    ):
        raise ValueError("Stale reviewed signatory")
    return await document_request(
        fresh.selection.case_id,
        fresh.sources,
        fresh.workspace_id,
        fresh.variables,
        bindings,
    )
