"""Linked proceedings share references, never access or procedural effects."""

from datetime import UTC, date, datetime, timedelta
from itertools import product
from unittest import TestCase, main
from uuid import UUID

from galadril_plugin_sdk.instances import InstanceBody
from galadril_plugins.law.links import (
    CrossReference,
    ExhibitReference,
    ProceedingLink,
    Signals,
    detect,
)

A, B, E, D, LINK, EXHIBIT = (str(UUID(int=n)) for n in range(1, 7))
WHEN = datetime(2026, 1, 1, tzinfo=UTC)
HASH = "f" * 64
COURT = "TA"
USER = "avocat"
ACT = "refus-communication"


def request() -> Signals:
    """The applicant's appeal against the L2 Droit-Économie adjournment."""
    return Signals(
        tenant="cabinet",
        workspace="matters",
        actor=USER,
        proceeding=A,
        acts=frozenset({"ajournement"}),
        parties=frozenset({"university"}),
        references=(
            CrossReference(
                number="260002",
                court=COURT,
                kind="evidentiary_dependency",
                position=E,
            ),
        ),
    )


def refusal() -> Signals:
    """CADA litigation over the refusal to release A/B statistics."""
    return Signals(
        tenant="cabinet",
        workspace="matters",
        actor=USER,
        proceeding=B,
        number="260002",
        court=COURT,
        acts=frozenset({ACT}),
        parties=frozenset({"university"}),
    )


def selection() -> ExhibitReference:
    return ExhibitReference(
        source=A,
        target=B,
        link=LINK,
        source_exhibit=EXHIBIT,
        document_id="a" * 32,
        fingerprint=HASH,
        author="administration",
        document_date="2025-12-30",
        source_revision="3",
        page_start=2,
        page_end=3,
        start_offset=5,
        end_offset=60,
        source_communication="communicated",
        restrictions="acl-1",
        stage="selected",
        selected_by=USER,
        selected_at=WHEN,
    )


class Links(TestCase):
    def test_cada_dependency_is_not_an_exhibit_in_the_adjournment_case(
        self,
    ) -> None:
        b = refusal()
        original = b.model_dump_json()
        (candidate,) = detect(request(), b, USER, WHEN)
        self.assertEqual(
            (candidate.status, candidate.position, candidate.kind),
            ("proposed", E, "evidentiary_dependency"),
        )
        item = selection()
        with self.assertRaises(ValueError):
            item.require_link(LINK, candidate)
        link = candidate.review("confirmed", USER, WHEN)
        item.require_link(LINK, link)
        self.assertEqual(ProceedingLink.from_body(link.body()), link)
        self.assertFalse(item.body().documents)
        self.assertNotIn("target_number", item.body().fields)
        self.assertEqual(item.body().fields["page_start"], "2")
        self.assertNotIn("passage", item.body().fields)
        self.assertEqual(ExhibitReference.from_body(item.body()), item)
        with self.assertRaises(ValueError):
            item.communicate(USER, WHEN, "notice", (D,))
        with self.assertRaises(ValueError):
            item.produce(USER, WHEN, "7", "docket", frozenset({"7"}))
        produced = item.produce(USER, WHEN, "7", "docket", frozenset({"6"}))
        self.assertEqual(produced.stage, "produced")
        self.assertIsNone(produced.communicated_at)
        with self.assertRaises(ValueError):
            produced.communicate(
                USER, WHEN - timedelta(seconds=1), "notice", (D,)
            )
        for group in ((), (D, D)):
            with self.assertRaises(ValueError):
                produced.communicate(USER, WHEN, "notice", group)
        served = produced.communicate(USER, WHEN, "notice", (D,))
        self.assertEqual(served.stage, "communicated")
        self.assertEqual(ExhibitReference.from_body(served.body()), served)
        self.assertEqual(b.model_dump_json(), original)
        with self.assertRaises(ValueError):
            item.require_link(LINK, link.review("replaced", USER, WHEN))

    def test_never_infer_a_connection_from_the_parties_or_a_mention(
        self,
    ) -> None:
        source = request().model_copy(update={"references": ()})
        self.assertFalse(detect(source, refusal(), USER, WHEN))
        mention = CrossReference(number="260002", court=COURT)
        (candidate,) = detect(
            source.model_copy(update={"references": (mention,)}),
            refusal(),
            USER,
            WHEN,
        )
        self.assertEqual(candidate.kind, "reference_only")
        with self.assertRaises(ValueError):
            selection().require_link(
                LINK, candidate.review("confirmed", USER, WHEN)
            )

    def test_scope_and_self_link_exclusion_precede_comparison(self) -> None:
        for tenant, actor, workspace, proceeding in product(
            ("cabinet", "foreign"),
            (USER, "other"),
            ("matters", "other"),
            (A, B),
        ):
            if (tenant, actor, workspace, proceeding) == (
                "cabinet",
                USER,
                "matters",
                B,
            ):
                continue
            other = refusal().model_copy(
                update={
                    "tenant": tenant,
                    "workspace": workspace,
                    "actor": actor,
                    "proceeding": proceeding,
                }
            )
            self.assertFalse(detect(request(), other, USER, WHEN))
        self.assertFalse(detect(request(), refusal(), "another-actor", WHEN))

    def test_judicial_disposition_and_scope_are_not_inferred(self) -> None:
        for kind in (
            "formally_joined_with",
            "appeal_of",
            "cassation_of",
            "execution_of",
            "remand_of",
        ):
            cross = CrossReference.model_validate(
                {
                    "kind": kind,
                    "court": COURT,
                    "number": "260002",
                    "decision": D,
                }
            )
            source = request().model_copy(update={"references": (cross,)})
            self.assertFalse(detect(source, refusal(), USER, WHEN))
            target = refusal().model_copy(update={"decisions": frozenset({D})})
            (proposal,) = detect(source, target, USER, WHEN)
            self.assertEqual(
                (proposal.kind, proposal.order_decision, proposal.status),
                (kind, D, "proposed"),
            )
            self.assertFalse(
                detect(
                    source,
                    target.model_copy(update={"court": "another"}),
                    USER,
                    WHEN,
                )
            )
            dated = cross.model_copy(update={"date": date(2026, 1, 5)})
            self.assertFalse(
                detect(
                    source.model_copy(update={"references": (dated,)}),
                    target.model_copy(update={"opened_on": date(2026, 1, 2)}),
                    USER,
                    WHEN,
                )
            )

    def test_shared_act_and_document_are_suggestions_only(self) -> None:
        source = request().model_copy(
            update={
                "references": (),
                "acts": frozenset({ACT}),
                "fingerprints": frozenset({HASH}),
            }
        )
        target = refusal().model_copy(
            update={"fingerprints": frozenset({HASH})}
        )
        links = detect(source, target, USER, WHEN)
        self.assertEqual(
            {link.kind for link in links},
            {"same_administrative_act", "connected_to"},
        )
        self.assertTrue(all(link.status == "proposed" for link in links))

    def test_bad_receipts_ranges_and_preloaded_document_attachments_fail_closed(
        self,
    ) -> None:
        item = selection().body()
        for field, value in (
            ("stage", "produced"),
            ("target_number", "1"),
            ("end_offset", "5"),
            ("page_start", "4"),
            ("page_start", "0"),
            ("fingerprint", "weak"),
            ("source", B),
            ("passage", "secret"),
            ("selected_at", "2026-01-01"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                ExhibitReference.from_body(
                    InstanceBody(fields={**item.fields, field: value})
                )
        with self.assertRaises(ValueError):
            ExhibitReference.from_body(
                InstanceBody(fields=item.fields, documents=("b" * 32,))
            )

    def test_review_is_auditable_and_does_not_authorize_earlier_selections(
        self,
    ) -> None:
        (suggestion,) = detect(request(), refusal(), USER, WHEN)
        for outcome in ("rejected", "replaced"):
            closed = (
                suggestion.review("rejected", USER, WHEN)
                if outcome == "rejected"
                else suggestion.review("replaced", USER, WHEN)
            )
            with self.assertRaises(ValueError):
                closed.review("confirmed", USER, WHEN)
        later = suggestion.review("confirmed", USER, WHEN + timedelta(days=1))
        with self.assertRaises(ValueError):
            selection().require_link(LINK, later)
        with self.assertRaises(ValueError):
            later.review("replaced", USER, WHEN)
        self.assertNotIn(USER, repr(suggestion))
        for field in ("author", "source", "target"):
            self.assertNotIn(suggestion.body().fields[field], repr(suggestion))

    def test_every_transition_requires_a_distinct_receipt_and_recipients(
        self,
    ) -> None:
        ref = selection()
        produced = ref.produce(USER, WHEN, "8", "production", frozenset())
        for recipients in ((), (A, A), (D,)):
            with self.assertRaises(ValueError):
                produced.communicate(USER, WHEN, "production", recipients)
        served = produced.communicate(USER, WHEN, "notice", (D,))
        for record in (served, produced):
            with self.assertRaises(ValueError):
                record.produce(USER, WHEN, "10", "production2", frozenset())
        with self.assertRaises(ValueError):
            served.communicate(USER, WHEN, "notice2", (D,))

    def test_copied_models_cannot_skip_wire_validation(self) -> None:
        item = selection()
        with self.assertRaises(ValueError):
            item.model_copy(update={"stage": "communicated"}).body()
        self.assertEqual(
            item.body().fields["selected_at"], "2026-01-01T00:00:00.000000000Z"
        )
        for value in ("0", "-2", "3.9", "01", "abc", "9223372036854775808"):
            with self.assertRaises(ValueError):
                ExhibitReference.from_body(
                    InstanceBody(
                        fields={**item.body().fields, "source_revision": value}
                    )
                )

    def test_reasons_and_evidence_are_consistent(self) -> None:
        (suggestion,) = detect(request(), refusal(), USER, WHEN)
        for wrong in ("manual_review", "shared_document", "court_order"):
            with self.assertRaises(ValueError):
                ProceedingLink.from_body(
                    InstanceBody(
                        fields={**suggestion.body().fields, "reason": wrong}
                    )
                )


class Migration(TestCase):
    def test_round_trip_preserves_heads_and_rejects_lossy_or_mixed_scope_downgrade(
        self,
    ) -> None:
        from galadril_plugin_sdk.instances import DefinitionPin, Instance
        from galadril_plugins.law.link_migration import plan_migration

        old = DefinitionPin(
            ontology_id="law.core",
            module_version="0.9.0",
            generation="1" * 32,
            source_revision="old",
            sha256="2" * 64,
            symbol="Exhibit",
            kind="entity",
        )
        new = DefinitionPin(
            ontology_id="law.core",
            module_version="0.10.0",
            generation="3" * 32,
            source_revision="new",
            sha256="4" * 64,
            symbol="Exhibit",
            kind="entity",
        )
        head = Instance(
            tenant_id="office",
            actor_id=USER,
            workspace_id=A,
            installation_id=B,
            instance_id=EXHIBIT,
            revision=14,
            definition=old,
            state="active",
            body=InstanceBody(
                fields={"title": "Record", "number": "17"},
                documents=("f" * 32,),
            ),
        )
        before = head.model_dump_json()
        (upgrade,) = plan_migration((head,), (new,), (LINK,)).replacements
        self.assertEqual(
            (upgrade.expected_revision, upgrade.migrate_from), (14, old)
        )
        migrated = head.model_copy(
            update={"revision": 15, "definition": new, "body": upgrade.body}
        )
        (rollback,) = plan_migration((migrated,), (old,), (D,)).replacements
        self.assertEqual(
            (rollback.body, rollback.expected_revision, rollback.migrate_from),
            (head.body, 15, new),
        )
        self.assertEqual(head.model_dump_json(), before)
        other = head.model_copy(update={"instance_id": E, "tenant_id": "other"})
        with self.assertRaises(ValueError):
            plan_migration((head, other), (new, new), (LINK, D))
        changed = migrated.model_copy(
            update={
                "body": InstanceBody(
                    fields={**head.body.fields, "author": "organization"}
                )
            }
        )
        with self.assertRaises(ValueError):
            plan_migration((changed,), (old,), (D,))
        for symbol, field in (
            ("Filing", "joinder_requested"),
            ("JudicialDecision", "formal_joinder"),
        ):
            prior = old.model_copy(update={"symbol": symbol})
            current = new.model_copy(update={"symbol": symbol})
            record = migrated.model_copy(
                update={
                    "definition": current,
                    "body": InstanceBody(fields={field: False}),
                }
            )
            with self.assertRaises(ValueError):
                plan_migration((record,), (prior,), (D,))
        with self.assertRaises(ValueError):
            plan_migration((head,), (old,), (D,))


if __name__ == "__main__":
    main()
