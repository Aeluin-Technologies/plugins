"""Owner-side legal reuse. A relationship never conveys an access grant."""

from collections.abc import Awaitable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import uuid4

from galadril_plugin_sdk.instances import (
    Instance,
    InstanceBody,
    InstanceCommit,
)
from galadril_plugins.law.links import (
    CrossReference,
    ExhibitReference,
    ProceedingLink,
    Review,
    detect,
)

from ..pleadings.graph import PleadingRecords
from ..pleadings.linked import LinkReview, selection_from_source
from .purpose import FilingKind


class Ledger(PleadingRecords, Protocol):
    """Only the live Gateway session may authorize and commit a revision."""

    def commit(self, command: InstanceCommit) -> Awaitable[Instance]: ...


class Host(Protocol):
    """Reserve new resources through the existing authenticated host."""

    @property
    def store(self) -> Ledger: ...

    async def create(self, symbol: str, body: InstanceBody) -> Instance: ...


@dataclass(frozen=True, slots=True)
class LinkedProceedings:
    """Authenticated owner facade. Never give isolated workers this write port."""

    host: Host
    actor: str
    namespace: tuple[str, str, str, str] | None = None

    async def find(self, source: str, number: str) -> tuple[Instance, ...]:
        """Resolve an exact docket number without choosing between courts."""
        reads = LinkReview(self.host.store)
        await reads.get(source, "Proceeding")
        if not number.strip():
            raise ValueError("Docket number required")
        rows = await reads.query("Proceeding", number=number)
        await reads.recheck()
        return tuple(row for row in rows if row.instance_id != source)

    async def discover(
        self, source: str, at: datetime, cross: tuple[CrossReference, ...] = ()
    ) -> tuple[ProceedingLink, ...]:
        """Run bounded discovery in the authenticated workspace, never on a global index.

        With attributed mentions only the cited docket numbers are searched.
        Exact matches from different courts remain separate review candidates.
        """
        reads = LinkReview(self.host.store)
        origin = await reads.signals(source, self.actor, cross)
        candidates: dict[str, Instance] = {}
        if cross:
            numbers = {item.number for item in cross}
            if len(numbers) > 16:
                raise ValueError("Narrow referenced proceedings")
            for number in sorted(numbers):
                for row in await reads.query("Proceeding", number=number):
                    candidates[row.instance_id] = row
        else:
            for row in await reads.query("Proceeding"):
                candidates[row.instance_id] = row
        candidates.pop(source, None)
        if len(candidates) > 16:
            raise ValueError("Narrow proceeding discovery")
        proposals: list[ProceedingLink] = []
        for target in candidates:
            signals = await reads.signals(target, self.actor)
            for link in detect(origin, signals, self.actor, at):
                await reads.check(link)
                proposals.append(link)
        await reads.recheck()
        return tuple(proposals)

    async def suggest(
        self,
        source: str,
        target: str,
        at: datetime,
        cross: tuple[CrossReference, ...] = (),
    ) -> tuple[ProceedingLink, ...]:
        """Rehydrate authorized signals. A cached hit may supply IDs only."""
        reads = LinkReview(self.host.store)
        proposals = detect(
            await reads.signals(source, self.actor, cross),
            await reads.signals(target, self.actor),
            self.actor,
            at,
        )
        for link in proposals:
            await reads.check(link)
        await reads.recheck()
        return proposals

    async def record(self, proposal: ProceedingLink) -> Instance:
        """Save a pending suggestion. Confirmation is always a separate command."""
        if proposal.status != "proposed" or proposal.author != self.actor:
            raise ValueError("Pending proposal required")
        reads = LinkReview(self.host.store)
        await reads.check(proposal)
        await reads.recheck()
        return await self.host.create("ProceedingLink", proposal.body())

    async def _change(
        self,
        reads: LinkReview,
        old: Instance,
        expected: int,
        body: InstanceBody,
    ) -> Instance:
        if old.revision != expected:
            raise ValueError("Stale revision")
        await reads.recheck()
        saved = await self.host.store.commit(
            InstanceCommit(
                instance_id=old.instance_id,
                request_id=str(uuid4()),
                expected_revision=expected,
                definition=old.definition,
                body=body,
            )
        )
        if saved != old.model_copy(
            update={"revision": expected + 1, "body": body}
        ):
            raise ValueError("Unconfirmed revision")
        return saved

    async def review(
        self, key: str, expected: int, status: Review, at: datetime
    ) -> Instance:
        """Retire by revision, preserving previous decisions and both proceedings."""
        reads = LinkReview(self.host.store)
        row = await reads.get(key, "ProceedingLink")
        link = ProceedingLink.from_body(row.body)
        if status == "confirmed":
            await reads.check(link)
        else:
            await reads.get(link.source, "Proceeding")
            await reads.get(link.target, "Proceeding")
        return await self._change(
            reads, row, expected, link.review(status, self.actor, at).body()
        )

    async def consult(self, key: str, exhibit: str) -> Instance:
        """Return a live Library reference, never document bytes or a transferable token."""
        reads = LinkReview(self.host.store)
        _, row = await reads.open(key, exhibit)
        await reads.recheck()
        return row

    async def select(
        self,
        key: str,
        exhibit: str,
        start: int,
        end: int,
        at: datetime,
        *,
        begin: int | None = None,
        stop: int | None = None,
    ) -> Instance:
        """Capture a locator and provenance without creating a local exhibit."""
        reads = LinkReview(self.host.store)
        link, row = await reads.open(key, exhibit)
        ref = selection_from_source(
            link, key, row, start, end, self.actor, at, begin, stop
        )
        ref.require_link(key, link)
        await reads.recheck()
        return await self.host.create("ExhibitReference", ref.body())

    async def produce(
        self, key: str, expected: int, number: str, receipt: str, at: datetime
    ) -> Instance:
        """Record a separately decided production, without depositing anything."""
        reads = LinkReview(self.host.store)
        row = await reads.get(key, "ExhibitReference")
        ref = await reads.resolve(row)
        _, occupied = await reads.production(ref.source)
        return await self._change(
            reads,
            row,
            expected,
            ref.produce(self.actor, at, number, receipt, occupied).body(),
        )

    async def communicate(
        self,
        key: str,
        expected: int,
        recipients: tuple[str, ...],
        receipt: str,
        at: datetime,
    ) -> Instance:
        """Record service only to participants of this specific proceeding."""
        reads = LinkReview(self.host.store)
        row = await reads.get(key, "ExhibitReference")
        ref = await reads.resolve(row)
        if not set(recipients) <= {
            p.instance_id for p in await reads.parties(ref.source)
        }:
            raise ValueError("Unavailable recipient")
        await reads.production(ref.source)
        return await self._change(
            reads,
            row,
            expected,
            ref.communicate(self.actor, at, receipt, recipients).body(),
        )

    async def service_review(
        self,
        key: str,
        recipient: str,
        kind: FilingKind,
        *,
        new_material: bool | None = None,
        announced: bool | None = None,
        first_defence: bool | None = None,
    ) -> Literal["recorded", "required", "review", "no_automatic_duty"]:
        """Review ordinary CJA R.611-1 service for one affected party.

        A receipt is an operator attestation, not a finding of regularity.
        Special procedures, orders and unresolved circumstances require review.
        """
        reads = LinkReview(self.host.store)
        ref = await reads.resolve(await reads.get(key, "ExhibitReference"))
        if recipient not in {
            p.instance_id for p in await reads.parties(ref.source)
        }:
            raise ValueError("Unavailable recipient")
        await reads.recheck()
        if recipient in (ref.communicated_to or ()):
            return "recorded"
        if (
            ref.stage == "selected"
            or kind.letter_title
            or kind is FilingKind.OTHER
        ):
            return "review"
        mandatory = {
            FilingKind.APPLICATION: True,
            FilingKind.SUPPLEMENT: announced,
            FilingKind.DEFENCE: first_defence,
        }.get(kind, False)
        if mandatory is True or new_material is True:
            return "required"
        if mandatory is None or new_material is None:
            return "review"
        return "no_automatic_duty"

    async def inventory(self, source: str) -> tuple[ExhibitReference, ...]:
        """List the separately numbered cross-proceeding part of the production register."""
        reads = LinkReview(self.host.store)
        items, _ = await reads.production(source)
        await reads.recheck()
        return items

    async def flag(
        self, recipient: "LinkedProceedings", key: str, resource: str
    ) -> tuple[str, str]:
        """Relay only locators after two independent reads in one authorized project.

        The trusted host supplies both sessions. This never dispatches a message
        or gives a worker access to either session or to a source document.
        """

        async def validate(
            port: "LinkedProceedings",
        ) -> tuple[LinkReview, Instance]:
            reads = LinkReview(port.host.store)
            row = await reads.get(key, "ProceedingLink")
            link = ProceedingLink.from_body(row.body)
            if link.status != "confirmed" or link.kind == "reference_only":
                raise ValueError("Pending link")
            await reads.check(link)
            decisions = await reads.targets(
                link.target, "ProceedingDecisions", "JudicialDecision"
            )
            if resource not in {d.instance_id for d in decisions}:
                await reads.open(key, resource)
            return reads, row

        mine, row = await validate(self)
        # Compare authenticated session namespaces before sending any locator.
        if self.namespace != recipient.namespace or self.namespace != (
            row.tenant_id,
            row.workspace_id,
            row.installation_id,
            row.actor_id,
        ):
            raise PermissionError("Unavailable")
        theirs, other = await validate(recipient)
        if other != row or mine.rows[resource] != theirs.rows[resource]:
            raise PermissionError("Unavailable")
        await mine.recheck()
        await theirs.recheck()
        return key, resource
