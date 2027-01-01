"""Exercise independently scoped proceedings through a serializing SDK adapter."""

import unittest
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from galadril_plugin_sdk.instances import (
    DefinitionPin,
    Instance,
    InstanceBody,
    InstanceCommit,
    InstanceSearch,
)
from galadril_plugins.contentieux_administratif.litigation.linked import (
    LinkedProceedings,
)
from galadril_plugins.law.links import (
    CrossReference,
    ExhibitReference,
    ProceedingLink,
)
from pydantic import JsonValue


def uid(n: int) -> str:
    return str(UUID(int=n))


NOW = datetime(2026, 9, 1, tzinfo=UTC)
LATER = NOW + timedelta(days=1)
DOC = "a" * 32


class Store:
    """Search never traverses another principal's authorized view."""

    def __init__(self) -> None:
        self.rows: dict[str, Instance] = {}
        self.denied: set[str] = set()
        self.closed: set[str] = set()
        self.tenant = "tenant"
        self.subject = "owner"

    @property
    def store(self) -> "Store":
        return self

    async def get(self, instance_id: str) -> Instance:
        row = self.rows.get(instance_id)
        if (
            row is None
            or instance_id in self.denied
            or row.tenant_id != self.tenant
            or row.actor_id != self.subject
            or self.closed.intersection(row.body.documents)
        ):
            raise PermissionError("Unavailable")
        return row

    async def search(self, query: InstanceSearch) -> tuple[Instance, ...]:
        out: list[Instance] = []
        for key in self.rows:
            try:
                row = await self.get(key)
            except PermissionError:
                continue
            if (
                row.definition.symbol == query.symbol
                and query.fields.items() <= row.body.fields.items()
                and (
                    not query.related_to
                    or any(
                        query.related_to in ids
                        for ids in row.body.roles.values()
                    )
                )
            ):
                out.append(row)
        return tuple(out[: query.limit])

    async def create(self, symbol: str, body: InstanceBody) -> Instance:
        row = Instance(
            tenant_id=self.tenant,
            actor_id=self.subject,
            workspace_id=uid(90),
            installation_id=uid(91),
            instance_id=uid(1 + len(self.rows)),
            revision=1,
            state="active",
            definition=DefinitionPin(
                ontology_id="law.core",
                module_version="0.10.0",
                source_revision="test",
                generation="a" * 32,
                sha256="b" * 64,
                symbol=symbol,
                kind="relation" if body.roles else "entity",
            ),
            body=body,
        )
        self.rows[row.instance_id] = Instance.model_validate_json(
            row.model_dump_json()
        )
        return row

    async def commit(self, command: InstanceCommit) -> Instance:
        old = await self.get(command.instance_id)
        if (
            old.revision != command.expected_revision
            or old.definition != command.definition
        ):
            raise ValueError("Conflict")
        row = old.model_copy(
            update={"body": command.body, "revision": old.revision + 1}
        )
        self.rows[row.instance_id] = Instance.model_validate_json(
            row.model_dump_json()
        )
        return row

    async def add(self, symbol: str, **fields: JsonValue) -> str:
        return (
            await self.create(symbol, InstanceBody(fields=fields))
        ).instance_id

    async def edge(self, symbol: str, **roles: str) -> None:
        await self.create(
            symbol, InstanceBody(roles={k: (v,) for k, v in roles.items()})
        )


class LinkedTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        s = self.s = Store()
        self.api = LinkedProceedings(
            s, "owner", ("tenant", uid(90), uid(91), "owner")
        )
        case = await s.add("Case", title="L2 Droit-Économie")
        other = await s.add("Case", title="Accès aux statistiques A/B")
        self.a = await s.add(
            "Proceeding", number="260001", procedure="Ajournement L2"
        )
        self.b = await s.add(
            "Proceeding", number="260002", procedure="Refus de communication"
        )
        court = await s.add("Court", name="TA témoin")
        self.party = await s.add(
            "Party", name="Université témoin", official_identifier="E1"
        )
        self.e = await s.add("Position", grounds="E", relief="Annulation")
        for p, c in ((self.a, case), (self.b, other)):
            await s.edge("CaseProceedings", source=c, target=p)
            await s.edge("ProceedingCourt", source=p, target=court)
            await s.edge("ProceedingDefendants", source=p, target=self.party)
            act = await s.add("ContestedAct", official_identifier=p)
            await s.edge("ProceedingContestedActs", source=p, target=act)
        await s.edge(
            "CasePositions",
            source=case,
            proceeding=self.a,
            target=self.e,
            party=self.party,
        )
        self.ex = await s.create(
            "Exhibit",
            InstanceBody(
                documents=(DOC,),
                fields=dict(
                    title="Statistiques A/B",
                    number="B7",
                    author="Service statistique",
                    document_date="2026-07-01",
                    page_count="9",
                    source_communication="communicated",
                    restrictions="registry",
                    fingerprint="b" * 64,
                ),
            ),
        )
        await s.edge(
            "CaseExhibits",
            source=other,
            proceeding=self.b,
            target=self.ex.instance_id,
        )
        self.cross = CrossReference(
            number="260002",
            court="TA témoin",
            kind="evidentiary_dependency",
            position=self.e,
        )

    async def confirmed(self) -> Instance:
        (proposal,) = await self.api.suggest(self.a, self.b, NOW, (self.cross,))
        self.assertEqual(proposal.position, self.e)
        link = await self.api.record(proposal)
        with self.assertRaises(ValueError):
            await self.api.consult(link.instance_id, self.ex.instance_id)
        return await self.api.review(
            link.instance_id, link.revision, "confirmed", LATER
        )

    async def test_discovery_tracks_only_current_authorized_signals(
        self,
    ) -> None:
        self.assertEqual(await self.api.discover(self.a, NOW), ())
        (link,) = await self.api.discover(self.a, NOW, (self.cross,))
        self.assertEqual(
            (link.source, link.target, link.position, link.status),
            (self.a, self.b, self.e, "proposed"),
        )
        self.s.denied.add(self.b)
        self.assertEqual(
            await self.api.discover(self.a, NOW, (self.cross,)), ()
        )

    async def test_service_is_specific_to_recipient_and_procedure(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.purpose import (
            FilingKind,
        )

        link = await self.confirmed()
        ref = await self.api.select(
            link.instance_id, self.ex.instance_id, 1, 1, LATER
        )
        await self.api.produce(ref.instance_id, 1, "1", "receipt", LATER)
        for kind in (
            FilingKind.APPLICATION,
            FilingKind.DEFENCE,
            FilingKind.SUPPLEMENT,
        ):
            status = await self.api.service_review(
                ref.instance_id,
                self.party,
                kind,
                new_material=False,
                announced=True,
                first_defence=True,
            )
            self.assertEqual(status, "required")
        self.assertEqual(
            await self.api.service_review(
                ref.instance_id, self.party, FilingKind.REPLY
            ),
            "review",
        )
        self.assertEqual(
            await self.api.service_review(
                ref.instance_id,
                self.party,
                FilingKind.REPLY,
                new_material=False,
            ),
            "no_automatic_duty",
        )
        self.assertEqual(
            await self.api.service_review(
                ref.instance_id, self.party, FilingKind.REPLY, new_material=True
            ),
            "required",
        )
        await self.api.communicate(
            ref.instance_id, 2, (self.party,), "notice", LATER
        )
        self.assertEqual(
            await self.api.service_review(
                ref.instance_id, self.party, FilingKind.REPLY
            ),
            "recorded",
        )
        with self.assertRaises(ValueError):
            await self.api.service_review(
                ref.instance_id, self.e, FilingKind.REPLY
            )

    async def test_cada_to_ground_e(self) -> None:
        history = dict(self.s.rows)
        link = await self.confirmed()
        self.assertEqual(
            await self.api.consult(link.instance_id, self.ex.instance_id),
            self.ex,
        )
        ref = await self.api.select(
            link.instance_id, self.ex.instance_id, 2, 4, LATER
        )
        self.assertEqual(await self.api.inventory(self.a), ())
        with self.assertRaises(ValueError):
            await self.api.communicate(
                ref.instance_id, 1, (self.party,), "notice", LATER
            )
        produced = await self.api.produce(
            ref.instance_id, 1, "8", "receipt", LATER
        )
        (item,) = await self.api.inventory(self.a)
        self.assertEqual(
            (item.target_number, item.stage, item.source_communication),
            ("8", "produced", "communicated"),
        )
        self.assertEqual(item.page_start, 2)
        with self.assertRaises(ValueError):
            await self.api.communicate(
                ref.instance_id, 2, (self.b,), "notice", LATER
            )
        saved = await self.api.communicate(
            ref.instance_id, produced.revision, (self.party,), "notice", LATER
        )
        self.assertEqual(
            ExhibitReference.from_body(saved.body).stage, "communicated"
        )
        for key, original in history.items():
            self.assertEqual(self.s.rows[key], original)

    async def test_identity_and_distinct_acts_do_not_link(self) -> None:
        self.assertEqual(await self.api.suggest(self.a, self.b, NOW), ())
        self.assertEqual(
            await self.api.find(self.a, "260002"), (await self.s.get(self.b),)
        )
        mention = CrossReference(number="260002", court="TA témoin")
        (candidate,) = await self.api.suggest(self.a, self.b, NOW, (mention,))
        item = await self.api.record(candidate)
        link = await self.api.review(item.instance_id, 1, "confirmed", LATER)
        with self.assertRaises(ValueError):
            await self.api.select(
                link.instance_id, self.ex.instance_id, 1, 1, LATER
            )

    async def test_revocation_after_prior_lookup(self) -> None:
        link = await self.confirmed()
        ref = await self.api.select(
            link.instance_id, self.ex.instance_id, 1, 1, LATER
        )
        await self.api.produce(ref.instance_id, 1, "1", "receipt", LATER)
        self.assertTrue(await self.api.inventory(self.a))
        self.s.closed.add(DOC)
        with self.assertRaises(PermissionError):
            await self.api.consult(link.instance_id, self.ex.instance_id)
        with self.assertRaises(PermissionError):
            await self.api.inventory(self.a)
        self.s.closed.clear()
        self.s.denied.add(self.b)
        self.assertEqual(await self.api.find(self.a, "260002"), ())
        with self.assertRaises(PermissionError):
            await self.api.inventory(self.a)
        self.s.denied.clear()
        self.s.tenant = "other"
        with self.assertRaises(PermissionError):
            await self.api.consult(link.instance_id, self.ex.instance_id)

    async def test_independent_signal_checks(self) -> None:
        link = await self.confirmed()
        other = Store()
        other.rows = dict(self.s.rows)
        peer = LinkedProceedings(other, "colleague", self.api.namespace)
        self.assertEqual(
            await self.api.flag(peer, link.instance_id, self.ex.instance_id),
            (link.instance_id, self.ex.instance_id),
        )
        other.closed.add(DOC)
        with self.assertRaises(PermissionError):
            await self.api.flag(peer, link.instance_id, self.ex.instance_id)
        other.closed.clear()
        other.tenant = "foreign"
        other.rows = {
            key: row.model_copy(update={"tenant_id": "foreign"})
            for key, row in self.s.rows.items()
        }
        isolated = LinkedProceedings(
            other, "owner", ("foreign", uid(90), uid(91), "owner")
        )
        with self.assertRaises(PermissionError):
            await self.api.flag(isolated, link.instance_id, self.ex.instance_id)

    async def test_joinder_requires_specific_decision(self) -> None:
        for formal in (False, True):
            decision = await self.s.add(
                "JudicialDecision", formal_joinder=formal
            )
            for docket in (self.a, self.b):
                await self.s.edge(
                    "ProceedingDecisions", source=docket, target=decision
                )
            proposal = ProceedingLink(
                source=self.a,
                target=self.b,
                author="owner",
                origin="manual",
                kind="formally_joined_with",
                order_decision=decision,
                reason="court_order",
                certainty="high",
                recorded_at=NOW,
            )
            if not formal:
                with self.assertRaises(ValueError):
                    await self.api.record(proposal)
                continue
            row = await self.api.record(proposal)
            await self.api.review(row.instance_id, 1, "confirmed", LATER)
            self.assertEqual(await self.api.inventory(self.a), ())

    async def test_unfiled_documents_and_local_copies(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.workspace import (
            Workspace,
        )
        from galadril_plugins.law.proceedings import WorkDocument

        api = Workspace(self.s, "owner")
        link = await self.confirmed()
        work = WorkDocument(
            proceeding=self.a,
            party=self.party,
            position=self.e,
            link=link.instance_id,
            source_proceeding=self.b,
            source_exhibit=self.ex.instance_id,
            source_revision="1",
            document_id=DOC,
            fingerprint="b" * 64,
            title="Private adverse analysis",
            purpose="adverse",
            registered_at=LATER,
            registered_by="owner",
        )
        row = await api.register(work)
        self.assertNotIn("number", row.body.fields)
        stages: tuple[
            tuple[
                Literal["consulted", "selected", "excluded", "draft"],
                str | None,
            ],
            ...,
        ] = (
            ("consulted", None),
            ("excluded", "Uncertain evidence"),
            ("consulted", None),
            ("selected", "Reply to objection"),
            ("draft", None),
        )
        for stage, why in stages:
            row = await api.advance(
                row.instance_id, row.revision, stage, LATER, why
            )
            self.assertEqual(row.body.fields["stage"], stage)
            if stage == "excluded":
                self.assertEqual(await api.working(self.a), (row,))
                self.assertEqual(await api.inventory(self.a), ())
        self.assertEqual(row.body.fields["number"], "1")
        self.assertEqual(await api.next_label(self.a, self.party), "2")
        other = await self.s.add("Party", name="Other")
        await self.s.edge("ProceedingClaimants", source=self.a, target=other)
        self.assertEqual(await api.next_label(self.a, other), "1")
        self.assertEqual(await api.inventory(self.a), ())
        prepared = WorkDocument.from_body(row.body).produce(
            "owner", LATER, "receipt", uid(1000), "d" * 32, "Public appendix"
        )
        public = await self.s.create("Exhibit", prepared.copy_body())
        await api.match_production(
            row.instance_id,
            row.revision,
            public.instance_id,
            LATER,
            "receipt",
            "Public appendix",
        )
        self.s.denied.add(self.b)
        with self.assertRaises(PermissionError):
            await api.working(self.a)
        saved = await api.retained(self.a, self.party, public.instance_id)
        self.assertEqual(saved, public)
        self.assertNotIn("Private", saved.model_dump_json())
        served = await api.serve_copy(
            self.a,
            self.party,
            public.instance_id,
            public.revision,
            LATER,
            "receipt-2",
            (other,),
        )
        self.assertEqual(
            served.body.fields["source_communication"], "communicated"
        )
        with self.assertRaises(ValueError):
            await api.serve_copy(
                self.a,
                self.party,
                public.instance_id,
                served.revision,
                LATER,
                "receipt-3",
                (other,),
            )
        self.s.closed.add("d" * 32)
        with self.assertRaises(PermissionError):
            await api.retained(self.a, self.party, public.instance_id)

    async def test_cada_dependency_is_insufficient_for_joinder(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.workspace import (
            Workspace,
        )
        from galadril_plugins.law.proceedings import JoinderReview

        api = Workspace(self.s, "owner")
        link = await self.confirmed()
        proposal = JoinderReview(
            source=self.a,
            target=self.b,
            link=link.instance_id,
            actor="owner",
            recorded_at=LATER,
            rationale="Distinct acts and purposes. Waiting risks delay.",
            common_issues=True,
        )
        saved = await api.consider(proposal)
        self.assertEqual(saved.body.fields["status"], "considered")
        with self.assertRaises(ValueError):
            await api.decide(
                saved.instance_id, 1, "recommended", LATER, "Not sufficient"
            )

    async def test_manual_review_and_withdrawal(self) -> None:
        link = await self.api.record(
            ProceedingLink(
                source=self.a,
                target=self.b,
                kind="connected_to",
                origin="manual",
                author="owner",
                reason="manual_review",
                certainty="medium",
                recorded_at=NOW,
                status="proposed",
            )
        )
        saved = await self.api.review(link.instance_id, 1, "confirmed", LATER)
        await self.api.review(
            link.instance_id, saved.revision, "replaced", LATER
        )
        with self.assertRaises(ValueError):
            await self.api.consult(link.instance_id, self.ex.instance_id)


if __name__ == "__main__":
    unittest.main()
