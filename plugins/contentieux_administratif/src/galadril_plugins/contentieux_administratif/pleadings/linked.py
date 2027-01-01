"""Owner-side legal reuse. A relationship never conveys an access grant."""

from datetime import date, datetime

from galadril_plugin_sdk.instances import (
    Instance,
    InstanceBody,
    InstanceContext,
    InstanceId,
    InstanceSearch,
)
from galadril_plugins.law.links import (
    CrossReference,
    ExhibitReference,
    ProceedingLink,
    Signals,
)
from galadril_plugins.law.proceedings import WorkDocument
from galadril_plugins.law.writing import Page, Record
from pydantic import Field

from ..litigation.reads import revisions_match
from .graph import Evidence, PleadingRecords, one, text


class LinkReview:
    """Short-lived read set for one operation. Recheck before releasing the result."""

    def __init__(self, store: PleadingRecords) -> None:
        self.store = store
        self.rows: dict[str, Instance] = {}

    def admit(
        self, row: Instance, symbol: str, kind: str = "entity"
    ) -> Instance:
        pin = row.definition
        if (
            row.state != "active"
            or pin.ontology_id != "law.core"
            or pin.module_version != "0.10.0"
            or pin.symbol != symbol
            or pin.kind != kind
            or self.rows.get(row.instance_id, row) != row
        ):
            raise ValueError("Unavailable legal record")
        if row.instance_id not in self.rows:
            if len(self.rows) >= 256:
                raise ValueError("Narrow the legal review")
            if self.rows:
                InstanceContext(
                    version=1, instances=(next(iter(self.rows.values())), row)
                )
            self.rows[row.instance_id] = row
        return row

    async def get(self, key: str, symbol: str) -> Instance:
        row = self.rows.get(key) or await self.store.get(key)
        if row.instance_id != key:
            raise ValueError("Unavailable legal record")
        return self.admit(row, symbol)

    async def query(self, symbol: str, **fields: str) -> tuple[Instance, ...]:
        query = InstanceSearch(symbol=symbol, fields={**fields}, limit=64)
        rows = await self.store.search(query)
        if len(rows) >= query.limit or any(
            not fields.items() <= r.body.fields.items() for r in rows
        ):
            raise ValueError("Incomplete legal search")
        return tuple(self.admit(r, symbol) for r in rows)

    async def targets(
        self,
        key: str,
        relation: str,
        symbol: str,
        endpoint: str = "source",
        role: str = "target",
    ) -> tuple[Instance, ...]:
        rows = await self.store.search(
            InstanceSearch(symbol=relation, related_to=key, limit=64)
        )
        if len(rows) >= 64:
            raise ValueError("Incomplete legal relationships")
        found: dict[str, Instance] = {}
        for row in rows:
            if row.body.roles.get(endpoint) != (key,):
                continue
            self.admit(row, relation, "relation")
            for identifier in row.body.roles.get(role, ()):
                found[identifier] = await self.get(identifier, symbol)
        return tuple(found.values())

    async def recheck(self) -> None:
        if not await revisions_match(self.store, tuple(self.rows.values())):
            raise ValueError("Legal review changed")

    async def parties(self, key: str) -> tuple[Instance, ...]:
        rows: list[Instance] = []
        for name in ("Claimants", "Defendants", "Observers"):
            rows.extend(await self.targets(key, "Proceeding" + name, "Party"))
        rows.extend(
            await self.targets(
                key, "Appearance", "Party", "proceeding", "participant"
            )
        )
        return tuple(rows)

    async def exhibits(self, key: str) -> tuple[Instance, ...]:
        return await self.targets(key, "CaseExhibits", "Exhibit", "proceeding")

    async def signals(
        self, key: str, actor: str, cross: tuple[CrossReference, ...] = ()
    ) -> Signals:
        p = await self.get(key, "Proceeding")
        courts = await self.targets(key, "ProceedingCourt", "Court")
        opened = text(p, "opened_on", optional=True)

        def values(rows: tuple[Instance, ...], field: str) -> frozenset[str]:
            return frozenset(
                v for row in rows if (v := text(row, field, optional=True))
            )

        return Signals(
            tenant=p.tenant_id,
            actor=actor,
            workspace=p.workspace_id,
            proceeding=key,
            number=text(p, "number", optional=True) or None,
            court=text(one(courts), "name") if len(courts) == 1 else None,
            opened_on=date.fromisoformat(opened) if opened else None,
            acts=values(
                await self.targets(
                    key, "ProceedingContestedActs", "ContestedAct"
                ),
                "official_identifier",
            ),
            parties=values(await self.parties(key), "official_identifier"),
            fingerprints=values(
                tuple(x for x in await self.exhibits(key) if x.body.documents),
                "fingerprint",
            ),
            decisions=frozenset(
                r.instance_id
                for r in await self.targets(
                    key, "ProceedingDecisions", "JudicialDecision"
                )
            ),
            references=cross,
        )

    async def check(self, link: ProceedingLink) -> None:
        await self.get(link.source, "Proceeding")
        await self.get(link.target, "Proceeding")
        if link.reason == "shared_document":

            async def fingerprints(docket: str) -> set[str]:
                return {
                    digest.removeprefix("sha256:")
                    for row in await self.exhibits(docket)
                    if row.body.documents
                    and (digest := text(row, "fingerprint", optional=True))
                }

            if not (
                await fingerprints(link.source)
                & await fingerprints(link.target)
            ):
                raise ValueError("Shared document unavailable")
        if link.position and link.position not in {
            p.instance_id
            for p in await self.targets(
                link.source, "CasePositions", "Position", "proceeding"
            )
        }:
            raise ValueError("Ground not established in working proceeding")
        if link.order_decision:
            for docket in (
                (link.source, link.target)
                if link.kind == "formally_joined_with"
                else (link.target,)
            ):
                if link.order_decision not in {
                    x.instance_id
                    for x in await self.targets(
                        docket, "ProceedingDecisions", "JudicialDecision"
                    )
                }:
                    raise ValueError("Missing judicial decision")
            if link.kind == "formally_joined_with":
                order = await self.get(link.order_decision, "JudicialDecision")
                if order.body.fields.get("formal_joinder") is not True:
                    raise ValueError("Explicit joinder order required")
        if link.kind == "same_administrative_act":

            async def acts(key: str) -> set[str]:
                return {
                    v
                    for x in await self.targets(
                        key, "ProceedingContestedActs", "ContestedAct"
                    )
                    if (v := text(x, "official_identifier", optional=True))
                }

            if not (await acts(link.source) & await acts(link.target)):
                raise ValueError("Common act not established")
        if link.replaces:
            previous = ProceedingLink.from_body(
                (await self.get(link.replaces, "ProceedingLink")).body
            )
            if previous.source != link.source or previous.status != "replaced":
                raise ValueError("Supersede previous link first")

    async def open(
        self, key: str, exhibit: str
    ) -> tuple[ProceedingLink, Instance]:
        link = ProceedingLink.from_body(
            (await self.get(key, "ProceedingLink")).body
        )
        if link.status != "confirmed" or link.kind == "reference_only":
            raise ValueError("Substantive review required")
        await self.check(link)
        row = await self.get(exhibit, "Exhibit")
        edges = await self.store.search(
            InstanceSearch(symbol="CaseExhibits", related_to=exhibit, limit=64)
        )
        if len(edges) >= 64:
            raise ValueError("Incomplete source membership")
        membership = one(
            tuple(
                edge
                for edge in edges
                if edge.body.roles.get("proceeding") == (link.target,)
                and exhibit in edge.body.roles.get("target", ())
            )
        )
        self.admit(membership, "CaseExhibits", "relation")
        one(row.body.documents)
        return link, row

    async def resolve(self, row: Instance) -> ExhibitReference:
        ref = ExhibitReference.from_body(row.body)
        link, original = await self.open(ref.link, ref.source_exhibit)
        ref.require_link(ref.link, link)
        canonical = selection_from_source(
            link,
            ref.link,
            original,
            ref.page_start,
            ref.page_end,
            ref.selected_by,
            ref.selected_at,
            ref.start_offset,
            ref.end_offset,
        )
        if any(
            value != row.body.fields.get(field)
            for field, value in canonical.body().fields.items()
            if field != "stage"
        ):
            raise ValueError("Source changed, review required")
        return ref

    async def production(
        self, source: str
    ) -> tuple[tuple[ExhibitReference, ...], frozenset[str]]:
        await self.get(source, "Proceeding")
        occupied = {
            text(x, "number").strip().casefold()
            for x in await self.exhibits(source)
        }
        out: list[ExhibitReference] = []
        for row in await self.query("ExhibitReference", source=source):
            if ExhibitReference.from_body(row.body).stage == "selected":
                continue
            ref = await self.resolve(row)
            if (
                not ref.target_number
                or ref.target_number.casefold() in occupied
            ):
                raise ValueError("Conflicting local production")
            occupied.add(ref.target_number.casefold())
            out.append(ref)
        return tuple(out), frozenset(occupied)


def selection_from_source(
    link: ProceedingLink,
    key: str,
    row: Instance,
    start: int,
    end: int,
    actor: str,
    at: datetime,
    begin: int | None,
    stop: int | None,
) -> ExhibitReference:
    """Derive the private locator without copying the title or the passage."""
    status = text(row, "source_communication", optional=True) or "unknown"
    if status not in ("unknown", "pending", "communicated") or end > int(
        text(row, "page_count")
    ):
        raise ValueError("Incomplete original")
    return ExhibitReference(
        source=link.source,
        target=link.target,
        link=key,
        source_exhibit=row.instance_id,
        document_id=one(row.body.documents),
        fingerprint=text(row, "fingerprint"),
        author=text(row, "author"),
        document_date=text(row, "document_date"),
        source_revision=str(row.revision),
        page_start=start,
        page_end=end,
        start_offset=begin,
        end_offset=stop,
        source_communication=status,
        restrictions=text(row, "restrictions"),
        selected_by=actor,
        selected_at=at,
    )


async def linked_exhibits(
    evidence: Evidence,
    source: str,
    ids: tuple[str, ...],
    existing: tuple[Instance, ...],
    pages: frozenset[Page],
) -> tuple[Instance, ...]:
    """Project only explicit target productions, retaining every original pin."""
    if len(set(ids)) != len(ids) or len(ids) > 32:
        raise ValueError("Invalid production selection")
    review = LinkReview(evidence.store)
    seen = {x.instance_id for x in existing}
    documents = {key for x in existing for key in x.body.documents}
    local: list[Instance] = []
    for key in ids:
        row = await review.get(key, "ExhibitReference")
        ref = await review.resolve(row)
        if (
            ref.source != source
            or not ref.produced_at
            or not ref.target_number
            or ref.source_exhibit in seen
            or ref.document_id in documents
        ):
            raise ValueError("Missing or repeated local production")
        if any(
            page.exhibit == ref.source_exhibit
            and not ref.page_start <= page.page <= ref.page_end
            for page in pages
        ):
            raise ValueError("Citation outside selected pages")
        seen.add(ref.source_exhibit)
        documents.add(ref.document_id)
        original = await review.get(ref.source_exhibit, "Exhibit")
        # Only the display copy gets the local number. Evidence retains the original.
        body = InstanceBody(
            documents=original.body.documents,
            fields={
                "title": text(original, "title"),
                "fingerprint": ref.fingerprint,
                "number": ref.target_number,
                "produced_on": ref.produced_at.date().isoformat(),
            },
        )
        local.append(original.model_copy(update={"body": body}))
    await review.recheck()
    evidence.pin_production(tuple(review.rows.values()))
    return tuple(local)


async def verify_party(reads: LinkReview, docket: str, party: str) -> None:
    await reads.get(docket, "Proceeding")
    if party not in {p.instance_id for p in await reads.parties(docket)}:
        raise ValueError("Missing local participant")


async def verify_work(reads: LinkReview, work: WorkDocument) -> None:
    await verify_party(reads, work.proceeding, work.party)
    if work.link and work.source_exhibit:
        link, row = await reads.open(work.link, work.source_exhibit)
        if (
            (link.source, link.target)
            != (work.proceeding, work.source_proceeding)
            or str(row.revision) != work.source_revision
            or row.body.documents != (work.document_id,)
            or text(row, "fingerprint") != work.fingerprint
        ):
            raise ValueError("Source unavailable")
    for identifier, relation, symbol in (
        (work.position, "CasePositions", "Position"),
        (work.event, "CaseTimeline", "TimelineEntry"),
        (work.fact, "CaseFacts", "FactAssessment"),
    ):
        if identifier and identifier not in {
            row.instance_id
            for row in await reads.targets(
                work.proceeding, relation, symbol, "proceeding"
            )
        }:
            raise ValueError("Unrelated private assessment")


class Appendix(Record):
    """Pin one local production or approve a distinct public title for a draft."""

    record: InstanceId
    revision: int = Field(gt=0)
    title: str | None = Field(
        default=None, min_length=1, max_length=512, pattern=r"^[^\r\n|]+$"
    )


async def appendices(
    evidence: Evidence,
    docket: str,
    party: str,
    selections: tuple[Appendix, ...],
    existing: tuple[Instance, ...],
) -> tuple[Instance, ...]:
    """Print an explicit inventory, never reuse private labels or selection notes."""
    reads = LinkReview(evidence.store)
    await verify_party(reads, docket, party)
    documents = {doc for row in existing for doc in row.body.documents}
    local: list[Instance] = []
    for chosen in selections:
        if chosen.title is None:
            row = await reads.get(chosen.record, "Exhibit")
            if text(row, "party") != party or text(row, "proceeding") != docket:
                raise ValueError("Unrelated production")
            text(row, "production_receipt")
            text(row, "produced_on")
            entry = row
        else:
            row = await reads.get(chosen.record, "WorkDocument")
            work = WorkDocument.from_body(row.body)
            if (
                (work.proceeding, work.party, work.stage)
                != (docket, party, "draft")
                or not work.number
                or not chosen.title.strip()
            ):
                raise ValueError("Unapproved work document")
            await verify_work(reads, work)
            body = InstanceBody(
                documents=row.body.documents,
                fields={
                    "title": chosen.title,
                    "number": work.number,
                    "fingerprint": work.fingerprint,
                },
            )
            entry = row.model_copy(update={"body": body})
        document = one(row.body.documents)
        if row.revision != chosen.revision or document in documents:
            raise ValueError("Repeated or stale appendix")
        documents.add(document)
        local.append(entry)
    await reads.recheck()
    evidence.pin_production(tuple(reads.rows.values()))
    return tuple(local)
