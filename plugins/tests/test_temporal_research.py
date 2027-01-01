"""Synthetic tests for issue-specific authority dates and replay receipts."""

import unittest
from datetime import UTC, date, datetime, timedelta

from galadril_plugins.contentieux_administratif.research.piste_references import (
    OfficialVersion,
)


class TimeTest(unittest.TestCase):
    def test_interpretation_of_an_earlier_act_does_not_require_an_earlier_judgment(
        self,
    ) -> None:
        case = OfficialVersion(
            identifier="CETATEXT000000000123",
            label="Décision de contrôle",
            start=date(2025, 2, 1),
            end=None,
        )
        act = date(2024, 10, 1)
        self.assertTrue(case.applies(act, known_on=date(2025, 3, 1)))
        self.assertFalse(case.applies(act, known_on=date(2025, 1, 1)))
        self.assertFalse(case.applies(act))

    def test_independent_law_and_historical_clocks(self) -> None:
        from galadril_plugins.contentieux_administratif.research.temporal import (
            Basis,
            Reading,
            SourceHistory,
            Transition,
        )

        now = datetime(2026, 1, 1, tzinfo=UTC)
        cutoff = datetime(2025, 5, 1, tzinfo=UTC)
        act = date(2024, 11, 15)
        later = date(2025, 3, 1)
        statute = OfficialVersion(
            identifier="LEGIARTI000000000123",
            label="Version A",
            start=date(2023, 1, 1),
            end=date(2025, 1, 1),
        )
        amendment = OfficialVersion(
            identifier="LEGIARTI000000000124",
            label="Version B",
            start=date(2025, 1, 1),
            end=None,
        )
        heard = Basis(
            on=act, event="act", reason="Contrôle du vice de procédure initial."
        )
        remedy = Basis(
            on=later,
            event="regularization",
            reason="Régularisabilité du vice de fond examinée au jour du jugement.",
        )
        for use, expected in ((heard, [True, False]), (remedy, [False, True])):
            self.assertEqual(
                [use.supports(v, cutoff.date()) for v in (statute, amendment)],
                expected,
            )
        pending = Basis(
            on=None,
            event="judgment",
            reason="Refus d’abroger, jugement à intervenir.",
        )
        self.assertFalse(pending.supports(amendment, cutoff.date()))
        transition = Transition(
            governing_on=act,
            provision="Disposition de maintien",
            support="b" * 64,
            reason="Demandes en cours réservées par le texte.",
        )
        survival = remedy.model_copy(update={"transition": transition})
        self.assertTrue(survival.supports(statute, cutoff.date()))
        self.assertFalse(survival.supports(amendment, cutoff.date()))
        source = SourceHistory(
            version=amendment,
            published_on=date(2024, 12, 12),
            available_at=cutoff,
            expiry="open",
            access_proof="e" * 64,
            passage="d" * 64,
        )
        lead = Reading(source=source, scope="a" * 64, cutoff=cutoff)
        self.assertEqual(lead.status, "discovered")
        delivery = lead.model_copy(update={"consulted_at": now})
        self.assertEqual(delivery.status, "consulted")
        verified = delivery.model_copy(
            update={"checked_at": now, "reviewer": "f" * 64}
        )
        self.assertEqual(verified.status, "verified")
        self.assertFalse(
            source.model_copy(
                update={"available_at": cutoff + timedelta(seconds=1)}
            ).visible(cutoff)
        )
        for patch in (
            {"available_at": None},
            {"published_on": None},
            {"expiry": "unknown"},
            {"access_proof": None},
            {"published_on": now.date()},
        ):
            self.assertNotEqual(
                verified.model_copy(
                    update={"source": source.model_copy(update=patch)}
                ).status,
                "verified",
            )

    def test_pending_case_and_reversal_need_explicit_scope(self) -> None:
        from galadril_plugins.contentieux_administratif.research.temporal import (
            Basis,
            SourceHistory,
        )

        ruling = OfficialVersion(
            identifier="CETATEXT000000000123",
            label="Revirement",
            start=date(2025, 1, 2),
            end=None,
        )
        earlier = date(2024, 2, 1)
        cutoff = datetime(2025, 2, 3, tzinfo=UTC)
        advice = Basis(
            on=earlier,
            event="act",
            reason="Règle interprétative applicable aux instances pendantes.",
            interpretation="applicable",
        )
        source = SourceHistory(
            version=ruling,
            published_on=date(2025, 1, 3),
            available_at=cutoff,
            expiry="not_applicable",
            access_proof="e" * 64,
            passage="d" * 64,
        )
        self.assertTrue(source.visible(cutoff))
        self.assertFalse(source.visible(cutoff - timedelta(microseconds=1)))
        self.assertTrue(advice.supports(ruling, cutoff.date()))
        for state in (None, "limited", "unresolved", "superseded"):
            self.assertFalse(
                advice.model_copy(update={"interpretation": state}).supports(
                    ruling, cutoff.date()
                )
            )
        self.assertFalse(
            source.model_copy(update={"expiry": "open"}).established()
        )

    def test_receipt_binds_each_question_and_real_review(self) -> None:
        import hashlib

        from galadril_plugins.contentieux_administratif.litigation.inquiry import (
            Inquiry,
        )
        from galadril_plugins.contentieux_administratif.research.temporal import (
            Basis,
            Reading,
            Reliance,
            SourceHistory,
            TemporalReceipt,
        )

        cutoff = datetime(2025, 5, 1, tzinfo=UTC)
        actual = datetime(2026, 1, 1, tzinfo=UTC)
        ruling = OfficialVersion(
            identifier="CETATEXT000000000123",
            label="Interprétation",
            start=date(2025, 2, 2),
            end=None,
        )
        day = date(2024, 1, 1)
        plan = Inquiry.model_validate(
            {
                "versions": [ruling],
                "issues": [
                    {
                        "topic": topic,
                        "on": day + timedelta(days=i),
                        "rule": "Proposition",
                        "conditions": "Examen du dossier",
                        "support": [],
                        "against": [],
                        "gap": "Preuve manquante",
                        "objection": "Contestation",
                        "authorities": [ruling.identifier],
                    }
                    for i, topic in enumerate(
                        ("venue", "admissibility", "power", "merits")
                    )
                ],
            }
        )
        source = SourceHistory(
            version=ruling,
            published_on=date(2025, 2, 3),
            available_at=cutoff,
            expiry="not_applicable",
            access_proof="e" * 64,
            passage="d" * 64,
        )
        reading = Reading(
            source=source,
            scope="a" * 64,
            cutoff=cutoff,
            consulted_at=actual,
            checked_at=actual,
            reviewer="f" * 64,
        )
        uses = tuple(
            Reliance(
                question=i,
                proposition=hashlib.sha256(
                    issue.model_dump_json().encode()
                ).hexdigest(),
                reading=reading,
                basis=Basis(
                    on=issue.on,
                    event="act",
                    reason="Portée vérifiée",
                    interpretation="applicable",
                ),
            )
            for i, issue in enumerate(plan.issues, 1)
        )
        receipt = TemporalReceipt(uses=uses, admitted_at=actual)
        hashes = {ruling.fingerprint(): receipt.digest()}
        plan.validate_record(set(), hashes, cutoff.date(), temporal=(receipt,))
        self.assertEqual(
            TemporalReceipt.model_validate_json(receipt.model_dump_json()),
            receipt,
        )
        with self.assertRaises(ValueError):
            plan.validate_record(set(), hashes, cutoff.date())
        self.assertFalse(
            plan.review_consultations(
                [ruling], known_on=cutoff.date()
            ).follow_up
        )
        with self.assertRaises(ValueError):
            plan.model_copy(
                update={"issues": list(reversed(plan.issues))}
            ).validate_record(set(), hashes, cutoff.date(), temporal=(receipt,))
        with self.assertRaises(ValueError):
            plan.validate_record(
                set(),
                {ruling.fingerprint(): "c" * 64},
                cutoff.date(),
                temporal=(receipt,),
            )
        for patch in (
            {"checked_at": None},
            {"reviewer": None},
            {"scope": "e" * 64},
            {"checked_at": actual + timedelta(seconds=1)},
        ):
            invalid = uses[1].model_copy(
                update={"reading": reading.model_copy(update=patch)}
            )
            mixed = TemporalReceipt(
                uses=(uses[0], invalid, *uses[2:]), admitted_at=actual
            )
            with self.assertRaises(ValueError):
                mixed.verify(ruling, cutoff.date())

    def test_transition_requires_reviewed_support_on_the_same_proposition(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.petition import (
            Packet,
        )
        from galadril_plugins.contentieux_administratif.research.temporal import (
            Basis,
            Reading,
            Reliance,
            SourceHistory,
            TemporalReceipt,
            Transition,
        )

        actual = datetime(2026, 1, 1, tzinfo=UTC)
        cutoff = datetime(2025, 2, 1, tzinfo=UTC)
        old = date(2024, 1, 1)
        change = date(2025, 1, 1)

        def record(
            key: str,
            passage: str,
            transition: Transition | None = None,
            question: int = 1,
        ) -> TemporalReceipt:
            version = OfficialVersion(
                identifier=key,
                label="Article",
                start=old if transition else change,
                end=change if transition else None,
            )
            reading = Reading(
                source=SourceHistory(
                    version=version,
                    published_on=old,
                    available_at=cutoff,
                    expiry="closed" if transition else "open",
                    access_proof="d" * 64,
                    passage=passage,
                ),
                cutoff=cutoff,
                scope="a" * 64,
                consulted_at=actual,
                checked_at=actual,
                reviewer="f" * 64,
            )
            basis = Basis(
                on=cutoff.date(),
                event="procedure",
                reason="Instance en cours.",
                transition=transition,
            )
            return TemporalReceipt(
                uses=(
                    Reliance(
                        question=question,
                        proposition="b" * 64,
                        basis=basis,
                        reading=reading,
                    ),
                ),
                admitted_at=actual,
            )

        rule = Transition(
            governing_on=old,
            provision="Article de maintien",
            support="e" * 64,
            reason="Maintien exprès.",
        )
        preserved = record("LEGIARTI000000000123", "d" * 64, rule)
        support = record("LEGIARTI000000000124", "e" * 64)

        def packet(receipts: tuple[TemporalReceipt, ...]) -> Packet:
            return Packet(
                scope=preserved.reading.scope,
                cutoff=cutoff,
                mandate="Review the applicable version.",
                parties=("client", "authority"),
                acts=("decision",),
                evidence=(),
                route="rep",
                receipts=receipts,
            )

        for group in (
            (preserved,),
            (support, support),
            (preserved, record("LEGIARTI000000000124", "c" * 64)),
            (preserved, record("LEGIARTI000000000124", "e" * 64, question=2)),
        ):
            with self.assertRaises(ValueError):
                TemporalReceipt.package(group, cutoff.date())
            with self.assertRaises(ValueError):
                packet(group).verify()
        self.assertEqual(
            packet((preserved, support)).verify(),
            frozenset({"LEGIARTI000000000123", "LEGIARTI000000000124"}),
        )
        self.assertEqual(
            len(TemporalReceipt.package((preserved, support), cutoff.date())), 2
        )


if __name__ == "__main__":
    unittest.main()
