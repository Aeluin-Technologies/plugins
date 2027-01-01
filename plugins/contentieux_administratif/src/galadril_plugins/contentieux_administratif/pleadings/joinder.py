"""Keep a discretionary procedural request separate from private strategy and merits."""

import re

from galadril_plugin_sdk.instances import InstanceId, InstanceSearch
from galadril_plugins.law.links import ProceedingLink
from galadril_plugins.law.proceedings import JoinderReview
from galadril_plugins.law.writing import Record, literal
from pydantic import Field

from .graph import Evidence, one, role, text
from .linked import LinkReview


class JoinderRequest(Record):
    """Owner-approved public explanation, independent of the private assessment."""

    review: InstanceId
    revision: int = Field(gt=0)
    authorization: str = Field(min_length=1, max_length=256, repr=False)
    common_issue: str = Field(
        min_length=1,
        max_length=4096,
        description="Public paragraph identifying the question to resolve in each proceeding.",
    )
    explanation: str = Field(
        min_length=1,
        max_length=4096,
        description="Public paragraph explaining the concrete benefit of joint examination.",
    )


async def _case(reads: LinkReview, docket: str) -> str:
    edges = await reads.store.search(
        InstanceSearch(symbol="CaseProceedings", related_to=docket, limit=64)
    )
    edge = one(edges)
    reads.admit(edge, "CaseProceedings", "relation")
    if docket not in edge.body.roles.get("target", ()):
        raise ValueError("Unconfirmed case membership")
    return (await reads.get(role(edge, "source"), "Case")).instance_id


async def _appearances(reads: LinkReview, docket: str) -> set[tuple[str, str]]:
    """Compare established identities and procedural roles, never infer a mandate."""
    parties: set[tuple[str, str]] = set()
    for symbol in ("Claimants", "Defendants", "Observers"):
        for person in await reads.targets(
            docket, "Proceeding" + symbol, "Party"
        ):
            parties.add((person.instance_id, symbol))
    edges = await reads.store.search(
        InstanceSearch(symbol="Appearance", related_to=docket, limit=64)
    )
    if len(edges) >= 64:
        raise ValueError("Incomplete participation list")
    for edge in edges:
        reads.admit(edge, "Appearance", "relation")
        if role(edge, "proceeding") != docket:
            raise ValueError("Unrelated mandate")
        party = await reads.get(role(edge, "participant"), "Party")
        capacity = await reads.get(role(edge, "capacity"), "Participation")
        parties.add((party.instance_id, text(capacity, "quality")))
    if len({identifier for identifier, _ in parties}) < 2:
        raise ValueError("Party review incomplete")
    return parties


async def check_joinder(reads: LinkReview, review: JoinderReview) -> None:
    """Apply the firm's cumulative recommendation policy only to its advice."""
    relation = await reads.get(review.link, "ProceedingLink")
    link = ProceedingLink.from_body(relation.body)
    review.require_link(relation.instance_id, link)
    await reads.check(link)
    source, target = review.source, review.target
    if review.status == "recommended":
        if link.kind == "formally_joined_with":
            raise ValueError("Already joined")
        if await _case(reads, source) != await _case(reads, target):
            raise ValueError("Different internal matters")
        if await _appearances(reads, source) != await _appearances(
            reads, target
        ):
            raise ValueError("Review parties and capacities")
        courts: set[str] = set()
        numbers: set[str] = set()
        for docket in (source, target):
            row = await reads.get(docket, "Proceeding")
            if text(row, "status") != "pending":
                raise ValueError("Review current procedural stage")
            numbers.add(text(row, "number"))
            courts.add(
                one(
                    await reads.targets(docket, "ProceedingCourt", "Court")
                ).instance_id
            )
        if len(courts) != 1 or len(numbers) != 2:
            raise ValueError("Ambiguous jurisdiction or docket")
    if review.status == "requested":
        filing = one(
            tuple(
                x
                for x in await reads.targets(
                    source, "CaseFilings", "Filing", "proceeding"
                )
                if x.instance_id == review.request_filing
            )
        )
        number = text(await reads.get(target, "Proceeding"), "number")
        if (
            not filing.body.documents
            or filing.body.fields.get("joinder_requested") is not True
            or not re.search(
                r"(?<!\w)" + re.escape(number) + r"(?!\w)", text(filing, "body")
            )
        ):
            raise ValueError("Unestablished joinder request")
    if review.status == "effective":
        for docket in (source, target):
            decision = one(
                tuple(
                    x
                    for x in await reads.targets(
                        docket, "ProceedingDecisions", "JudicialDecision"
                    )
                    if x.instance_id == review.order_decision
                )
            )
            review.require_decision(decision.instance_id, decision.body)


async def project_request(
    evidence: Evidence, source: str, request: JoinderRequest
) -> tuple[str, str]:
    """Build paired discussion and procedural relief from one approved request."""
    issue = literal(request.common_issue.strip())
    benefit = literal(request.explanation.strip())
    if issue.casefold() == benefit.casefold():
        raise ValueError(
            "Explain why hearing the shared issue together is useful"
        )
    reads = LinkReview(evidence.store)
    row = await reads.get(request.review, "JoinderReview")
    review = JoinderReview.from_body(row.body)
    if (
        row.revision != request.revision
        or review.source != source
        or review.status != "recommended"
        or not request.authorization.strip()
        or review.rationale.strip().casefold()
        in f"{issue} {benefit}".casefold()
    ):
        raise ValueError("No current authorization to seek joinder")
    await check_joinder(reads, review)
    a = literal(text(await reads.get(source, "Proceeding"), "number"))
    b = literal(text(await reads.get(review.target, "Proceeding"), "number"))
    await reads.recheck()
    evidence.pin_production(tuple(reads.rows.values()))
    cases = f"les instances nos {a} et {b}"
    # This fixed procedural reference is part of the reviewed compiler contract.
    authority = (
        "||A|CETATEXT000031360879|CE, Sect., 23 octobre 2015, n° 370251, pt 3||"
    )
    body = (
        "[jonction]\n\n"
        f"Les instances nos {a} et {b} opposent les mêmes parties. {issue}\n\n"
        f"{benefit}\n\n"
        "Le juge administratif peut joindre plusieurs affaires "
        "||Q|dans l’intérêt d’une bonne administration de la justice|| "
        f"({authority}). La jonction des deux instances est sollicitée à ce titre."
    )
    return body, f"Joindre {cases} pour y statuer par une seule décision."
