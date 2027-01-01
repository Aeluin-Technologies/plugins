"""Private assessment workflows never confer a procedural or access right."""

from datetime import UTC, datetime, timedelta, timezone
from unittest import TestCase, main
from uuid import UUID

from galadril_plugin_sdk.instances import InstanceBody
from galadril_plugins.law.links import ProceedingLink
from galadril_plugins.law.proceedings import JoinderReview, WorkDocument

A, B, P, Q, L, X, Y, D, F = (str(UUID(int=n)) for n in range(1, 10))
AT = datetime(2026, 1, 1, tzinfo=UTC)
USER = "reviewer"
DOC = "a" * 32
COPY = "b" * 32


def available() -> WorkDocument:
    return WorkDocument(
        proceeding=A,
        party=P,
        document_id=DOC,
        fingerprint="f" * 64,
        title="Statistiques",
        purpose="adverse",
        registered_by=USER,
        registered_at=AT,
        source_proceeding=B,
        link=L,
        source_exhibit=X,
        source_revision="4",
        position=D,
    )


class Documents(TestCase):
    def test_numbering_preserves_history_on_the_selected_register(self) -> None:
        selected = available().consult(USER, AT).select(USER, AT)
        history = frozenset({"1", "4", "5"})
        for value in ("0", "2", "5", "7", "06", "-1", "6a", "6 "):
            with self.subTest(value=value), self.assertRaises(ValueError):
                selected.draft(USER, AT, value, history)
        for ambiguous in ("abc", "003", "5bis", "0"):
            with self.assertRaises(ValueError):
                selected.draft(USER, AT, "6", history | {ambiguous})
        self.assertEqual(selected.draft(USER, AT, "6", history).number, "6")
        second = selected.model_copy(update={"party": Q})
        self.assertEqual(second.draft(USER, AT, "1", frozenset()).number, "1")
        with self.assertRaises(ValueError):
            selected.model_copy(update={"link": None}).body()

    def test_local_production_date_survives_utc_projection(self) -> None:
        draft = (
            available()
            .consult(USER, AT)
            .select(USER, AT)
            .draft(USER, AT, "1", frozenset())
        )
        local = datetime(2026, 1, 2, 0, 30, tzinfo=timezone(timedelta(hours=2)))
        made = draft.produce(USER, local, "receipt", Y, COPY, "Approved title")
        self.assertEqual(
            WorkDocument.from_body(made.body())
            .copy_body()
            .fields["produced_on"],
            "2026-01-02",
        )

    def test_receipts_and_autonomous_copy(self) -> None:
        record = available()
        consulted = record.consult(USER, AT)
        excluded = consulted.exclude(USER, AT, "Keep internal")
        self.assertEqual(excluded.exclusion_reason, "Keep internal")
        selected = consulted.select(USER, AT, "Necessary for reply")
        draft = selected.draft(USER, AT, "8", frozenset({"7"}))
        produced = draft.produce(
            USER, AT, "production", Y, COPY, "Tableau annuel"
        )
        served = produced.communicate(USER, AT, "notice", (Q,))
        for item in (
            record,
            consulted,
            excluded,
            selected,
            draft,
            produced,
            served,
        ):
            self.assertEqual(item.body().documents, (DOC,))
            self.assertEqual(WorkDocument.from_body(item.body()), item)
            if item.stage not in ("produced", "communicated"):
                with self.assertRaises(ValueError):
                    item.copy_body()
        self.assertEqual(served.copy_body().documents, (COPY,))
        self.assertEqual(served.copy_body().fields["party"], P)
        self.assertEqual(served.copy_body().fields["proceeding"], A)
        self.assertEqual(served.copy_body().fields["title"], "Tableau annuel")
        self.assertEqual(served.copy_body().fields["communicated_to"], [Q])
        self.assertEqual(served.copy_body().fields["source_revision"], "4")
        for marker in (
            X,
            L,
            "Statistiques",
            D,
            B,
            DOC,
            "Necessary for reply",
            "Keep internal",
            "adverse",
        ):
            self.assertNotIn(marker, served.copy_body().model_dump_json())
        self.assertNotIn("communication_receipt", produced.copy_body().fields)

    def test_production_and_service_are_not_implied(self) -> None:
        record = available()
        with self.assertRaises(ValueError):
            record.select(USER, AT)
        with self.assertRaises(ValueError):
            record.consult(USER, AT - timedelta(seconds=1))
        consulted = record.consult(USER, AT)
        with self.assertRaises(ValueError):
            consulted.exclude(USER, AT, " ")
        selected = consulted.select(USER, AT)
        with self.assertRaises(ValueError):
            selected.draft(USER, AT, "7", frozenset({"7"}))
        draft = selected.draft(USER, AT, "8", frozenset({"7"}))
        with self.assertRaises(ValueError):
            draft.produce(USER, AT, "receipt", Y, DOC, "Tableau annuel")
        with self.assertRaises(ValueError):
            draft.communicate(USER, AT, "receipt", (Q,))
        produced = draft.produce(USER, AT, "receipt", Y, COPY, "Tableau annuel")
        with self.assertRaises(ValueError):
            produced.communicate(USER, AT, "receipt", (Q,))
        with self.assertRaises(ValueError):
            produced.communicate(USER, AT, "another", (Q, Q))
        with self.assertRaises(ValueError):
            WorkDocument.from_body(
                InstanceBody(fields=draft.body().fields, documents=(COPY,))
            )


def assessed() -> JoinderReview:
    return JoinderReview(
        source=A,
        target=B,
        link=L,
        rationale="Related legal issues",
        actor=USER,
        recorded_at=AT,
        same_case=True,
        same_parties=True,
        same_capacities=True,
        jurisdiction=True,
        procedures=True,
        stages=True,
        common_subject=True,
        common_issues=True,
        proper_administration=True,
        strategy=True,
        client_interest=True,
        deadlines=True,
        urgency=True,
    )


class Joinder(TestCase):
    def test_recommendation_requires_every_finding(self) -> None:
        case = assessed()
        for key in (
            "same_case",
            "same_parties",
            "same_capacities",
            "jurisdiction",
            "procedures",
            "stages",
            "common_subject",
            "common_issues",
            "proper_administration",
            "strategy",
            "client_interest",
            "deadlines",
            "urgency",
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                case.model_copy(update={key: False}).review(
                    "recommended", USER, AT, "Propose"
                )
        proposal = case.review("recommended", USER, AT, "Propose")
        requested = proposal.review(
            "requested", USER, AT, "Requested", request_filing=F
        )
        self.assertEqual(JoinderReview.from_body(requested.body()), requested)
        self.assertIsNone(requested.order_decision)
        self.assertEqual(
            case.review("dismissed", USER, AT, "Delay").status, "dismissed"
        )
        self.assertEqual(
            requested.review("moot", USER, AT, "Ended").status, "moot"
        )

    def test_proven_request_is_a_fact_even_without_a_prior_recommendation(
        self,
    ) -> None:
        case = JoinderReview(
            source=A,
            target=B,
            link=L,
            rationale="Undetermined",
            actor=USER,
            recorded_at=AT,
        )
        with self.assertRaises(ValueError):
            case.review("requested", USER, AT, "Unsubstantiated")
        record = case.review(
            "requested", USER, AT, "Filing located", request_filing=F
        )
        self.assertEqual(record.request_filing, F)
        self.assertIsNone(record.order_decision)
        with self.assertRaises(ValueError):
            record.review("recommended", USER, AT, "Retrospective")
        with self.assertRaises(ValueError):
            record.review("effective", USER, AT, "No judicial finding")

    def test_judicial_finding_independent_of_recommendation(self) -> None:
        case = JoinderReview(
            source=A,
            target=B,
            link=L,
            rationale="Internal",
            actor=USER,
            recorded_at=AT,
        )
        link = ProceedingLink(
            source=A,
            target=B,
            origin="manual",
            kind="connected_to",
            reason="manual_review",
            author=USER,
            certainty="medium",
            recorded_at=AT,
        )
        with self.assertRaises(ValueError):
            case.require_link(L, link)
        case.require_link(L, link.review("confirmed", USER, AT))
        for finding in ("reasons", "operative_part"):
            text = "Il y a lieu de joindre ces deux requêtes."
            result = case.review(
                "effective",
                USER,
                AT,
                "Court's own initiative",
                order_decision=D,
                finding="reasons" if finding == "reasons" else "operative_part",
                decision_locator=text,
            )
            field = "reasons" if finding == "reasons" else "disposition"
            result.require_decision(
                D, InstanceBody(fields={"formal_joinder": True, field: text})
            )
            for fields in (
                {"formal_joinder": True, field: "Other ruling"},
                {"formal_joinder": False, field: text},
            ):
                with self.assertRaises(ValueError):
                    result.require_decision(
                        D, InstanceBody.model_validate({"fields": fields})
                    )
            self.assertEqual(JoinderReview.from_body(result.body()), result)


if __name__ == "__main__":
    main()
