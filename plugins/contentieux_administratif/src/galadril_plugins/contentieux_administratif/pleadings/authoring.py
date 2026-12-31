"""Persist a client-reviewed draft with a separate non-publishable audit trail."""

from dataclasses import dataclass
from typing import Literal, Protocol

from galadril_plugin_sdk.instances import Instance, InstanceContext
from galadril_plugins.contentieux_administratif.pleadings.graph import text
from galadril_plugins.law.strategy import Prior, SelectionReview
from galadril_plugins.law.writing import Page, Record, literal
from pydantic import JsonValue, field_validator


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
    ]
    subject: str
    review: SelectionReview

    @field_validator("subject")
    @classmethod
    def purpose(cls, value: str) -> str:
        return literal(value)


@dataclass(frozen=True, slots=True, repr=False)
class Dossier:
    """Fresh records and decisions supplied by the invoking owner, outside author JSON."""

    case: Instance
    proceeding: Instance
    author: Instance
    requests: tuple[str, ...]
    prior: tuple[Prior, ...] = ()
    events: tuple[Instance, ...] = ()
    exhibits: tuple[Instance, ...] = ()
    authorities: tuple[Instance, ...] = ()
    approved_support: frozenset[str] = frozenset()
    confirmed_withdrawals: frozenset[str] = frozenset()
    recapitulate: bool = False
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
    public = submission.review.select(
        dossier.prior,
        served,
        recapitulate=dossier.recapitulate or submission.kind == "recapitulatif",
        approved_support=dossier.approved_support,
        confirmed_withdrawals=dossier.confirmed_withdrawals,
    )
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
        or row.definition.module_version != "0.8.0"
        for symbol, records in resources
        for row in records
    ):
        raise ValueError("Invalid owner input")
    if len(set(dossier.requests)) != len(dossier.requests) or (
        not dossier.requests and submission.kind != "note_delibere"
    ):
        raise ValueError("Missing or repeated mandated request")
    relief = "\n\n".join(literal(value) for value in dossier.requests)
    keys = {
        k for g in public.grounds for p in g.paragraphs for k in p.authorities
    }
    if keys != {text(row, "source_id") for row in dossier.authorities}:
        raise ValueError("Mismatch between cited and selected research")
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
    await writer.link(
        "CasePositions", **common, party=dossier.author, target=private
    )
    filing = await writer.entity(
        "Filing",
        title=submission.subject,
        kind=submission.kind,
        revision_number="1",
        body=body,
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
