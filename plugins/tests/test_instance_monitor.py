"""Owner-visible events must not silently change the scope of instruction."""

import unittest
from datetime import UTC, datetime, timedelta
from uuid import UUID

from galadril_plugins.contentieux_administratif.litigation.calendar import (
    Act,
    Kind,
    detect,
)

BASE = datetime(2026, 1, 1, 10, tzinfo=UTC)


def act(kind: Kind, day: int, *, due: int | None = None) -> Act:
    return Act(
        event=str(UUID(int=day)),
        kind=kind,
        at=BASE + timedelta(days=day),
        available=BASE + timedelta(days=day),
        digest="e" * 64,
        due=BASE + timedelta(days=due) if due else None,
    )


class ProceduralTests(unittest.TestCase):
    def test_judgment_history_separates_requests_responses_and_copies(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.monitor import (
            judgment_history,
        )

        order = act(Kind.INQUIRY, 1, due=5).model_copy(
            update={"items": ("PV",), "measures": ("production",)}
        )
        answer = act(Kind.RESPONSE, 2).model_copy(
            update={
                "request": order.event,
                "satisfies": (order.event,),
                "items": ("PV",),
                "measures": ("production",),
            }
        )
        copy = act(Kind.FILING, 3).model_copy(
            update={"court_copy": str(UUID(int=20))}
        )
        order2 = act(Kind.ORDER, 4, due=9)
        history = (order, answer, copy, order2)
        visible = judgment_history(history, {copy.event: "Document"})
        self.assertEqual(visible[0]["items"], ["PV"])
        self.assertEqual(visible[1]["request_number"], 1)
        self.assertEqual(visible[1]["satisfies_numbers"], [1])
        self.assertEqual(visible[2]["submission_number"], 1)
        self.assertEqual(
            visible[3]["ordered_closure_at"],
            (BASE + timedelta(days=9)).isoformat(),
        )
        self.assertNotIn("deadline_at", visible[3])
        for item in history:
            self.assertNotIn(item.event, str(visible))
            self.assertNotIn(item.digest, str(visible))
        self.assertNotIn("Document", str(visible))
        self.assertNotIn(str(UUID(int=20)), str(visible))
        self.assertIsNone(judgment_history((answer,), {})[0]["request_number"])

    def test_scoped_submission_is_not_automatically_late(self) -> None:
        scope = act(Kind.LIMITED, 3).model_copy(update={"items": ("statuts",)})
        for requested in (True, False):
            piece = act(Kind.FILING, 4).model_copy(
                update={"items": ("statuts" if requested else "PV",)}
            )
            state = detect((act(Kind.CLOSE, 2), scope, piece), piece.at)
            self.assertEqual("late_materiality" in state.checks, not requested)

    def test_ordinary_summons_only_suggests_a_deadline(self) -> None:
        summons = act(Kind.SUMMONS, 2).model_copy(
            update={
                "ordinary_notice": True,
                "hearing": BASE + timedelta(days=12),
            }
        )
        result = detect((summons,), summons.at)
        self.assertEqual(
            result.candidate_closure, datetime(2026, 1, 10, tzinfo=UTC)
        )
        later = act(Kind.POSTPONE, 11)
        result = detect((summons, later), later.at)
        self.assertIsNone(result.candidate_closure)
        self.assertEqual(result.scope, "open")

    def test_report_for_another_hearing_preserves_the_active_notice(
        self,
    ) -> None:
        first = BASE + timedelta(days=12)
        second = BASE + timedelta(days=23)
        summons = act(Kind.SUMMONS, 1).model_copy(
            update={"ordinary_notice": True, "hearing": second}
        )
        expected = detect((summons,), summons.at).candidate_closure
        self.assertIsNotNone(expected)
        for kind in (Kind.POSTPONE, Kind.CANCEL_HEARING):
            other = act(kind, 3).model_copy(update={"previous_hearing": first})
            for events in ((summons, other), (other, summons)):
                result = detect(events, other.at)
                self.assertEqual(result.candidate_closure, expected)
                self.assertIn("verify_hearing_target", result.checks)
                self.assertEqual(result.scope, "open")
            correction = act(kind, 4).model_copy(
                update={"previous_hearing": second}
            )
            result = detect((summons, other, correction), correction.at)
            self.assertIsNone(result.candidate_closure)
            self.assertNotIn("verify_hearing_target", result.checks)
            order = act(Kind.ORDER, 2, due=15)
            result = detect((summons, order, other), other.at)
            self.assertEqual(result.candidate_closure, order.due)

    def test_expiry_report_and_recapitulation_are_not_orders(self) -> None:
        chronology = (act(Kind.DEMAND, 1, due=3), act(Kind.REMINDER, 4, due=6))
        self.assertEqual(
            detect(chronology, BASE + timedelta(days=45)).scope, "open"
        )
        closed = (*chronology, act(Kind.CLOSE, 47))
        for kind in (
            Kind.POSTPONE,
            Kind.RECAP,
            Kind.FILING,
            Kind.OFFICIAL_GROUND,
        ):
            self.assertEqual(
                detect(
                    (*closed, act(kind, 48)), BASE + timedelta(days=49)
                ).scope,
                "closed",
            )
        result = detect(closed, BASE + timedelta(days=48))
        self.assertIn("defence_trace_needed", result.checks)
        self.assertNotIn("acquiescence", result.checks)

    def test_reopening_is_limited_to_the_attested_request(self) -> None:
        request = act(Kind.LIMITED, 3).model_copy(
            update={"items": ("statuts",)}
        )
        chronology = (act(Kind.CLOSE, 2), request)
        result = detect(chronology, BASE + timedelta(days=4))
        self.assertEqual(
            (result.scope, result.items), ("limited", ("statuts",))
        )
        self.assertEqual(
            detect(
                (*chronology, act(Kind.REOPEN, 5)), BASE + timedelta(days=5)
            ).scope,
            "open",
        )
        with self.assertRaises(ValueError):
            detect(chronology, BASE + timedelta(days=2))

    def test_renewed_information_and_strict_month_boundary(self) -> None:
        warning = act(Kind.REMINDER, 1, due=3).model_copy(
            update={"hearing": BASE + timedelta(days=65), "reproduced": True}
        )
        for day in (34, 35):
            ordered = act(Kind.IMMEDIATE, day)
            observed = detect((warning, ordered), ordered.at)
            self.assertEqual(
                "check_immediate_closure" in observed.checks, day == 34
            )
        forecast = act(Kind.FORECAST, 1, due=2).model_copy(
            update={"informed": True, "hearing": BASE + timedelta(days=60)}
        )
        prior = (forecast, act(Kind.IMMEDIATE, 3), act(Kind.REOPEN, 4))
        closure = act(Kind.IMMEDIATE, 7)
        self.assertIn(
            "check_immediate_closure",
            detect((*prior, closure), closure.at).checks,
        )
        fresh = forecast.model_copy(
            update={
                "event": str(UUID(int=5)),
                "at": BASE + timedelta(days=5),
                "available": BASE + timedelta(days=5),
                "due": BASE + timedelta(days=6),
            }
        )
        self.assertNotIn(
            "check_immediate_closure",
            detect((*prior, fresh, closure), closure.at).checks,
        )

    def test_effective_defence_and_pending_terminal_evidence(self) -> None:
        warning = act(Kind.REMINDER, 1, due=3)
        closed = act(Kind.CLOSE, 10)
        state = detect((warning, act(Kind.DEFENCE, 9), closed), closed.at)
        self.assertNotIn("defence_trace_needed", state.checks)
        self.assertIn(
            "late_materiality",
            detect(
                (closed, act(Kind.FILING, 11)), BASE + timedelta(days=12)
            ).checks,
        )


if __name__ == "__main__":
    unittest.main()


class SignalTests(unittest.TestCase):
    def test_past_anomalies_are_not_reported_as_new_after_reopening(
        self,
    ) -> None:
        history = (act(Kind.IMMEDIATE, 1), act(Kind.FILING, 2))
        self.assertIn(
            "late_materiality", detect(history, history[-1].at).checks
        )
        fresh = act(Kind.REOPEN, 3)
        self.assertFalse(detect((*history, fresh), fresh.at).checks)

    def test_receipt_only_binds_indices_in_the_approved_source_list(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.conditions import (
            Source,
        )
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            Finding,
            ReviewDraft,
        )

        source = Source(
            identifier="authority",
            version="2025-01-01",
            passage="Excerpt",
            kind="statute",
            verification="checked",
            scope="relevant",
        )
        draft = ReviewDraft(
            status="regular",
            rule="Rule",
            conditions="Conditions",
            facts="Confirmed",
            uncertainty="Gaps",
            benefit="Benefit",
            risk="Risk",
            action="Check",
            authorities=(1,),
        )
        row = draft.bind((source,))
        self.assertEqual(row.authorities, (source,))
        self.assertEqual(
            Finding.model_validate_json(row.model_dump_json()), row
        )
        with self.assertRaises(ValueError):
            ReviewDraft.model_validate_json(row.model_dump_json())
        with self.assertRaises(ValueError):
            draft.bind(())
        for invalid in ((0,), (-1,), (2,), (1, 1), (True,), ("1",)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                ReviewDraft.model_validate(
                    {**draft.model_dump(), "authorities": invalid}
                ).bind((source,))
        with self.assertRaises(ValueError):
            draft.bind(
                (source.model_copy(update={"verification": "pending"}),)
            ).verify(
                act(Kind.FILING, 2), frozenset((source,)), has_previous=False
            )
        no_source = draft.model_copy(update={"authorities": ()})
        with self.assertRaises(ValueError):
            no_source.bind(()).verify(
                act(Kind.FILING, 2), frozenset(), has_previous=False
            )
        no_source.model_copy(update={"status": "potential"}).bind(()).verify(
            act(Kind.FILING, 2), frozenset(), has_previous=False
        )

    def test_judgment_status_requires_a_separate_supported_defect(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.calendar import (
            JudgmentSections,
        )
        from galadril_plugins.contentieux_administratif.litigation.conditions import (
            Source,
        )
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            Finding,
            ReviewDraft,
        )

        review = dict(
            visas="Claims and grounds listed",
            reasons="Reasons given",
            operative_part="Dismissal",
            relief="Both requests dismissed",
            operative_grounds="Both grounds addressed",
            branches_and_arguments="No independent plea",
            procedural_objections="None",
            merits="Unfavorable",
            response_to_appeal="Verify notice",
        )
        payload = dict(
            rule="Reasons",
            conditions="Operative plea",
            facts="Dismissed",
            uncertainty="Service pending",
            benefit="Check",
            risk="Time limit",
            action="Check service",
            authorities=(1,),
            judgment=review,
        )
        for status in ("grievance", "established"):
            with self.assertRaises(ValueError):
                ReviewDraft.model_validate({**payload, "status": status})
        regular = ReviewDraft.model_validate({**payload, "status": "regular"})
        source = Source(
            identifier="rule",
            version="2025-01-01",
            passage="Reasons",
            kind="statute",
            verification="checked",
            scope="relevant",
        )
        historical = regular.bind((source,)).model_copy(
            update={"status": "grievance"}
        )
        self.assertEqual(
            Finding.model_validate_json(historical.model_dump_json()),
            historical,
        )

        defect = dict(
            category="unanswered_ground",
            section="visas",
            excerpt="Separate ground",
            impact="Review before appeal",
        )
        disputed = {
            **payload,
            "judgment": {
                **review,
                "operative_grounds": "Second plea omitted",
                "defects": (defect,),
            },
        }
        with self.assertRaises(ValueError):
            ReviewDraft.model_validate({**disputed, "status": "regular"})
        incident = ReviewDraft.model_validate(
            {**disputed, "status": "grievance"}
        )
        decision = act(Kind.JUDGMENT, 3).model_copy(
            update={
                "decision_revision": 1,
                "judgment_sections": JudgmentSections(
                    visas="Separate ground raised",
                    reasons="First plea rejected",
                    disposition="Rejected",
                ),
            }
        )
        finding = incident.bind((source,))
        finding.verify(decision, frozenset((source,)), has_previous=False)
        changed = decision.model_copy(
            update={
                "judgment_sections": JudgmentSections(
                    visas="First plea",
                    reasons="Separate ground raised",
                    disposition="Rejected",
                )
            }
        )
        with self.assertRaises(ValueError):
            finding.verify(changed, frozenset((source,)), has_previous=False)

    def test_remedy_reading_matches_the_judgment_and_each_filing_in_order(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            Acknowledgment,
            RemedyReply,
        )

        judgment = "Article 1. Les demandes sont rejetées."
        copies = ("Nous demandons l'annulation.", "Nous maintenons la demande.")
        reply = RemedyReply(
            impact="Vérifier la réponse aux deux écritures",
            objection="Aucune notification jointe",
            judgment_excerpt="Les demandes sont rejetées.",
            filing_excerpts=("demandons l'annulation", "maintenons la demande"),
        )
        reply.verify(judgment, copies)
        for text, submissions in (
            (judgment, copies[::-1]),
            (judgment, copies[:1]),
            (judgment, (*copies, copies[0])),
            ("La demande est accueillie.", copies),
            (judgment, ("Note privée", copies[1])),
            (judgment * 2, copies),
        ):
            with (
                self.subTest(submissions=submissions),
                self.assertRaises(ValueError),
            ):
                reply.verify(text, submissions)
        with self.assertRaises(ValueError):
            RemedyReply.model_validate_json(
                Acknowledgment(impact="Lu").model_dump_json()
            )
        with self.assertRaises(ValueError):
            Acknowledgment.model_validate_json(reply.model_dump_json())


class ReleaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_revocation_stops_the_first_send_or_a_malformed_reply_retry(
        self,
    ) -> None:
        from galadril_plugin_sdk.scribe import Question, TaskResult, TaskSpec
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            RemedyReply,
        )
        from galadril_plugins.contentieux_administratif.litigation.review import (
            run_json,
        )

        class RevokingGraph:
            def __init__(self) -> None:
                self.granted = True
                self.sent: list[str] = []
                self.results: dict[str, TaskResult] = {}
                self.waiting: dict[str, float] = {}

            async def check(self) -> None:
                if not self.granted:
                    raise PermissionError("Revoked court copy")

            async def run(self, spec: TaskSpec) -> TaskResult:
                self.sent.append(spec.id)
                self.granted = False
                return TaskResult(
                    id=spec.id, content='{"impact":"No excerpts"}'
                )

            async def run_many(
                self, specs: tuple[TaskSpec, ...]
            ) -> tuple[TaskResult, ...]:
                raise AssertionError

            async def investigate(
                self,
                questions: tuple[Question, ...],
                workers: dict[str, tuple[str, ...]],
                *,
                coordinator_calls: int = 0,
            ) -> tuple[TaskResult, ...]:
                raise AssertionError

        spec = TaskSpec(
            id="remedy",
            skill_ids=("contentieux_administratif.skill.appel",),
            role="appel",
            prompt="Approved text",
        )
        for granted in (True, False):
            graph = RevokingGraph()
            graph.granted = granted
            with self.assertRaises(PermissionError):
                await run_json(
                    graph, RemedyReply, spec, before_send=graph.check
                )
            self.assertEqual(graph.sent, ["remedy"] if granted else [])
