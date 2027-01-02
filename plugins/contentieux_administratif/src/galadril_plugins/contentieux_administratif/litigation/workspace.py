"""Cabinet-only documents and independent procedural reviews on live GOL rows."""

from datetime import UTC, date, datetime
from typing import Literal

from galadril_plugin_sdk.instances import Instance
from galadril_plugins.law.proceedings import (
    Finding,
    JoinderReview,
    JoinderStatus,
    WorkDocument,
    next_number,
)

from ..pleadings.graph import one, text
from ..pleadings.joinder import check_joinder
from ..pleadings.linked import LinkReview, verify_party, verify_work
from .linked import LinkedProceedings


async def _numbers(
    reads: LinkReview, docket: str, party: str
) -> frozenset[str]:
    await verify_party(reads, docket, party)
    occupied: dict[str, str] = {}

    def add(number: str, identifier: str) -> None:
        if occupied.setdefault(number, identifier) != identifier:
            raise ValueError("Conflicting local exhibit numbers")

    # Earlier releases without producer metadata require explicit attribution.
    originals = await reads.exhibits(docket)
    copies = await reads.query("Exhibit", proceeding=docket, party=party)
    for row in (*originals, *copies):
        if not text(row, "party", optional=True):
            raise ValueError("Verify historical producer before numbering")
        if text(row, "party") == party:
            add(text(row, "number"), row.instance_id)
    for row in await reads.query("ExhibitReference", source=docket):
        if row.body.fields.get("target_number"):
            raise ValueError("Confirm earlier reference producer")
    for row in await reads.query(
        "WorkDocument", proceeding=docket, party=party
    ):
        work = WorkDocument.from_body(row.body)
        if work.stage == "draft":
            await verify_work(reads, work)
        if work.number:
            add(work.number, work.copy_exhibit or row.instance_id)
    return frozenset(occupied)


class Workspace(LinkedProceedings):
    """Use a separate user-bound instance for every collaborator."""

    async def register(self, work: WorkDocument) -> Instance:
        """Register an accessible original without filing it."""
        if work.stage != "available" or work.registered_by != self.actor:
            raise ValueError("Only a new work document may be registered")
        reads = LinkReview(self.host.store)
        await verify_work(reads, work)
        await reads.recheck()
        return await self.host.create("WorkDocument", work.body())

    async def working(self, docket: str) -> tuple[Instance, ...]:
        """Include excluded records in authorized internal review."""
        reads = LinkReview(self.host.store)
        await reads.get(docket, "Proceeding")
        rows = await reads.query("WorkDocument", proceeding=docket)
        for row in rows:
            await verify_work(reads, WorkDocument.from_body(row.body))
        await reads.recheck()
        return rows

    async def next_label(self, docket: str, party: str) -> str:
        """Propose the next ordinal without allocating or overwriting any record."""
        reads = LinkReview(self.host.store)
        number = next_number(await _numbers(reads, docket, party))
        await reads.recheck()
        return number

    async def advance(
        self,
        key: str,
        expected: int,
        stage: Literal["consulted", "selected", "excluded", "draft"],
        at: datetime,
        reason: str | None = None,
    ) -> Instance:
        """Move one private record, never upload, file or send it."""
        reads = LinkReview(self.host.store)
        row = await reads.get(key, "WorkDocument")
        work = WorkDocument.from_body(row.body)
        await verify_work(reads, work)
        if stage == "consulted":
            revised = work.consult(self.actor, at)
        elif stage == "selected":
            revised = work.select(self.actor, at, reason)
        elif stage == "excluded":
            revised = work.exclude(self.actor, at, reason or "")
        elif stage == "draft":
            occupied = await _numbers(reads, work.proceeding, work.party)
            revised = work.draft(
                self.actor, at, next_number(occupied), occupied
            )
        else:
            raise ValueError("Invalid review")
        return await self._change(reads, row, expected, revised.body())

    async def match_production(
        self,
        key: str,
        expected: int,
        copy: str,
        at: datetime,
        receipt: str,
        title: str,
    ) -> Instance:
        """Match a recorded filing to an independently authorized local exemplar."""
        reads = LinkReview(self.host.store)
        row = await reads.get(key, "WorkDocument")
        work = WorkDocument.from_body(row.body)
        await verify_work(reads, work)
        local = await reads.get(copy, "Exhibit")
        produced = work.produce(
            self.actor, at, receipt, copy, one(local.body.documents), title
        )
        if produced.copy_body() != local.body:
            raise ValueError("Unconfirmed independent production")
        return await self._change(reads, row, expected, produced.body())

    async def retained(self, docket: str, party: str, copy: str) -> Instance:
        """Read an independently filed copy, never follow or revive the source."""
        reads = LinkReview(self.host.store)
        await verify_party(reads, docket, party)
        row = await reads.get(copy, "Exhibit")
        if text(row, "proceeding") != docket or text(row, "party") != party:
            raise ValueError("Unavailable copy")
        for key in (
            "production_receipt",
            "produced_on",
            "number",
            "fingerprint",
        ):
            text(row, key)
        one(row.body.documents)
        await reads.recheck()
        return row

    async def serve_copy(
        self,
        docket: str,
        party: str,
        copy: str,
        expected: int,
        at: datetime,
        receipt: str,
        recipients: tuple[str, ...],
    ) -> Instance:
        """Register a local service receipt independently of future source access."""
        reads = LinkReview(self.host.store)
        await verify_party(reads, docket, party)
        row = await reads.get(copy, "Exhibit")
        if (
            row != await self.retained(docket, party, copy)
            or text(row, "source_communication") != "pending"
            or any(
                k in row.body.fields
                for k in (
                    "communication_receipt",
                    "communicated_to",
                    "communicated_by",
                    "communicated_at",
                )
            )
            or at.utcoffset() is None
            or at.date() < date.fromisoformat(text(row, "produced_on"))
            or not receipt.strip()
            or len(receipt) > 256
            or receipt == text(row, "production_receipt")
            or not recipients
            or len(set(recipients)) != len(recipients)
            or not set(recipients)
            <= {p.instance_id for p in await reads.parties(docket)}
        ):
            raise ValueError("Invalid local service receipt")
        fields = row.body.fields.copy()
        fields.update(
            source_communication="communicated",
            communicated_by=self.actor,
            communicated_at=at.astimezone(UTC).strftime(
                "%Y-%m-%dT%H:%M:%S.%f000Z"
            ),
            communicated_to=[p for p in recipients],
            communication_receipt=receipt,
        )
        return await self._change(
            reads, row, expected, row.body.model_copy(update={"fields": fields})
        )

    async def consider(self, proposal: JoinderReview) -> Instance:
        """Keep even an adverse recommendation in the private record."""
        if proposal.status != "considered" or proposal.actor != self.actor:
            raise ValueError("Start a separate assessment")
        reads = LinkReview(self.host.store)
        await check_joinder(reads, proposal)
        await reads.recheck()
        return await self.host.create("JoinderReview", proposal.body())

    async def decide(
        self,
        key: str,
        expected: int,
        status: JoinderStatus,
        at: datetime,
        rationale: str,
        *,
        filing: str | None = None,
        decision: str | None = None,
        finding: Finding | None = None,
        locator: str | None = None,
    ) -> Instance:
        """Separate client advice, an actual request and a verified judicial finding."""
        reads = LinkReview(self.host.store)
        row = await reads.get(key, "JoinderReview")
        review = JoinderReview.from_body(row.body).review(
            status,
            self.actor,
            at,
            rationale,
            request_filing=filing,
            order_decision=decision,
            finding=finding,
            decision_locator=locator,
        )
        await check_joinder(reads, review)
        return await self._change(reads, row, expected, review.body())
