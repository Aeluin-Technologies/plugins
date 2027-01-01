"""Check scoped consultation, composition and review using synthetic observations."""

import json
import unittest

from galadril_plugin_runtime import PluginRegistry
from galadril_plugin_sdk.scribe import Question, TaskResult, TaskSpec
from galadril_plugins.contentieux_administratif.litigation.instruction import (
    instruct,
)
from galadril_plugins.contentieux_administratif.litigation.staff import (
    ROUTES,
    skills,
)

PREFIX = "contentieux_administratif.skill."
SOURCE = dict(
    identifier="CE-12345", version="2025-01-02", passage="pt 2", kind="judgment"
)
CHECKS = ["sources", "evidence", "procedure", "reasoning", "relief", "privacy"]


class Registration(unittest.TestCase):
    def test_exact_instance_and_shared_law_for_each_mission(self) -> None:
        registry = PluginRegistry.discover()
        installed = {s.capability.id: s.instructions for s in registry.skills()}
        self.assertEqual(len(set(ROUTES.values())), len(ROUTES))
        for route, sheet in ROUTES.items():
            for mission in (
                "normes",
                "objections",
                "redaction",
                "partie-adverse",
                "relecture",
                "faits",
            ):
                identifiers = skills(route, mission)
                corpus = "\n".join(installed[k] for k in identifiers)
                for marker in (
                    "Romieu",
                    "Blum",
                    "Hauriou",
                    "Perreux",
                    "Danthony",
                    "motivation en droit et en fait",
                ):
                    self.assertIn(marker, corpus)
                self.assertEqual(
                    set(identifiers) & {PREFIX + s for s in ROUTES.values()},
                    {PREFIX + sheet},
                )
                self.assertNotIn(PREFIX + "recoursadmin", identifiers)
                if mission == "partie-adverse":
                    self.assertNotIn(PREFIX + "collaboration", identifiers)
            self.assertIn(
                PREFIX + "recoursadmin", skills(route, "redaction", latex=True)
            )
        self.assertNotIn(PREFIX + "citations", installed)
        self.assertNotIn(PREFIX + "veille", skills("rep", "normes"))
        self.assertIn(PREFIX + "objections", skills("appel", "objections"))


class SyntheticGraph:
    """Expose the SDK port and deterministic adverse replies without service state."""

    def __init__(self) -> None:
        self.results: dict[str, TaskResult] = {}
        self.waiting: dict[str, float] = {}
        self.specs: list[TaskSpec] = []
        self.blocks = 1
        self.review_count = 0
        self.invalid = ""
        self.batches: list[tuple[TaskSpec, ...]] = []

    async def investigate(
        self,
        questions: tuple[Question, ...],
        workers: dict[str, tuple[str, ...]],
        *,
        coordinator_calls: int = 0,
    ) -> tuple[TaskResult, ...]:
        raise AssertionError("The workflow uses explicit TaskSpecs")

    async def run_many(
        self, specs: tuple[TaskSpec, ...]
    ) -> tuple[TaskResult, ...]:
        self.batches.append(specs)
        return tuple([await self.run(spec) for spec in specs])

    def _research(self, spec: TaskSpec) -> str:
        from pydantic import JsonValue, TypeAdapter

        mission = TypeAdapter(dict[str, JsonValue]).validate_json(
            spec.prompt.split("Mission JSON :\n")[1]
        )
        q = mission["question_id"]
        incoming = mission["inbox"]
        assert isinstance(incoming, list)
        deliveries: list[dict[str, str]] = []
        for item in incoming:
            assert isinstance(item, dict)
            deliveries.append(
                dict(
                    message_id=str(item["message_id"]),
                    disposition="confirmed",
                    effect="Examiner l'exception.",
                )
            )
        notice = dict(
            recipient="q2.normes",
            condition_id="c1",
            source_index=0,
            proposition="Exception",
            impact="Délai",
            action="investigate" if self.invalid == "lead" else "verify",
        )
        if self.invalid == "recipient":
            notice["recipient"] = "defense.normes"
        if self.invalid == "source":
            notice["source_index"] = 1
        messages = (
            [
                notice,
                notice,
                {**notice, "recipient": "q1.procedure", "action": "consult"},
            ]
            if q == "q1" and spec.role == "normes"
            else []
        )
        return json.dumps(
            dict(
                question_id=q,
                revision="wrong" if self.invalid == "revision" else "initial",
                analysis="Analyse",
                conditions=[
                    dict(
                        id="delai" if self.invalid == "key" else "c1",
                        proposition="Autre"
                        if self.invalid == "proposition"
                        else "Délai",
                        sources=[SOURCE],
                    )
                ],
                messages=messages,
                receipts=[] if self.invalid == "receipt" else deliveries,
            )
        )

    def _check(self, spec: TaskSpec) -> str:
        self.review_count += 1
        issues = (
            [
                dict(
                    severity="blocking",
                    location="§ 2",
                    source="CE-12345",
                    action="Retirer la citation.",
                    reason="Citation inexacte",
                )
            ]
            if self.review_count <= self.blocks
            else []
        )
        return json.dumps(
            dict(
                draft_id=spec.input_ids[0]
                if self.invalid != "draft"
                else "wrong",
                checks=CHECKS,
                relief_complete=True,
                relief=[],
                observations=issues,
                pdf="unavailable",
            )
        )

    async def run(self, spec: TaskSpec) -> TaskResult:
        self.specs.append(spec)
        if spec.role == "decomposition":
            text = json.dumps(
                dict(
                    grounds=[
                        dict(
                            id=q,
                            question="Délai ?",
                            cause="externe",
                            branches=["Délai"],
                            passages=["fait"],
                            evidence=[]
                            if self.invalid == "text"
                            or (q == "q3" and self.invalid == "missing")
                            else [0],
                            depends_on=["q1"] if q == "q3" else [],
                        )
                        for q in ("q1", "q2", "q3")
                    ]
                )
            )
        elif spec.sealed:
            text = "Objection publique."
        elif spec.role == "relecture":
            text = self._check(spec)
        elif spec.output_kind == "draft":
            text = "Projet " + spec.id
        else:
            text = self._research(spec)
        result = TaskResult(
            id=spec.id,
            content=text,
            report_id=spec.id,
            output_kind=spec.output_kind,
        )
        self.results[result.id] = result
        return result


class Cabinet(unittest.IsolatedAsyncioTestCase):
    async def test_initiating_application_requires_each_specialist(
        self,
    ) -> None:
        from datetime import UTC, date, datetime

        from galadril_plugins.contentieux_administratif.litigation.computation import (
            Regime,
        )
        from galadril_plugins.contentieux_administratif.litigation.petition import (
            Packet,
            Timing,
        )
        from galadril_plugins.contentieux_administratif.litigation.tools import (
            Cabinet as Workflow,
        )
        from galadril_plugins.contentieux_administratif.pleadings import (
            Submission,
        )
        from galadril_plugins.law.strategy import (
            Advice,
            AdviceParagraph,
            Assessment,
            SelectionReview,
        )
        from galadril_plugins.law.writing import Ground, Passage

        packet = Packet(
            scope="a" * 64,
            cutoff=datetime(2023, 1, 1, tzinfo=UTC),
            mandate="Contester les deux refus",
            parties=("client", "administration"),
            acts=("act1", "act2"),
            evidence=(0,),
            route="rep",
            timing=(
                Timing(
                    trigger=date(2022, 12, 30),
                    regime=Regime(
                        rule="exemple", version="v1", unit="clear", count=2
                    ),
                ),
                Timing(trigger=None, regime=None),
            ),
        )
        self.assertEqual(packet.dates(), ("2023-01-02", None))
        answer = Submission(
            kind="requete",
            subject="Annulation de deux refus",
            review=SelectionReview(
                assessments=(
                    Assessment(
                        key="risk",
                        use="internal",
                        reason="Point à vérifier",
                        change="initial",
                    ),
                    Assessment(
                        key="substance",
                        use="support",
                        reason="Constat",
                        change="initial",
                        ground=Ground(
                            section="Sur les deux actes",
                            heading="Le défaut de procédure",
                            paragraphs=(Passage(text="Constat de test."),),
                        ),
                    ),
                ),
            ),
            advice=Advice(
                subject="Contrôle",
                paragraphs=(
                    AdviceParagraph(
                        points=("risk",), text="Incidence interne."
                    ),
                ),
                recommendation="Contrôle prioritaire.",
            ),
        )

        class Graph(SyntheticGraph):
            coverage: tuple[str, ...] = packet.parties + packet.acts

            async def run(self, spec: TaskSpec) -> TaskResult:
                self.specs.append(spec)
                if self.invalid == "shape":
                    content = "{}"
                elif spec.role == "redaction":
                    content = answer.model_dump_json()
                else:
                    content = json.dumps(
                        dict(
                            findings="Constat de test",
                            gaps=["Réserve"],
                            checked=list(
                                self.coverage
                                if spec.role == "procedure"
                                else packet.acts
                            ),
                            references=[],
                        )
                    )
                return TaskResult(
                    id=spec.id, content=content, report_id=spec.id
                )

        graph = Graph()

        async def authorized() -> Packet:
            return packet

        result = await Workflow.prepare_application(graph, authorized)
        self.assertEqual(
            [s.role for s in graph.specs],
            [
                "procedure",
                "faits",
                "normes",
                "jurisprudence",
                "objections",
                "synthese",
                "redaction",
            ],
        )
        self.assertTrue(all(s.output_kind == "internal" for s in graph.specs))
        self.assertEqual(result.submission, answer)
        self.assertEqual(len(result.trace), 7)
        self.assertIn("jurisprudence", result.unresolved)
        self.assertNotIn("Incidence interne", repr(result))
        graph = Graph()
        graph.invalid = "shape"
        with self.assertRaises(ValueError):
            await Workflow.prepare_application(graph, authorized)
        self.assertEqual(len(graph.specs), 1)
        for coverage in (
            packet.parties[:-1] + packet.acts,
            packet.parties + ("out-of-scope",),
            packet.parties + packet.parties,
        ):
            graph = Graph()
            graph.coverage = coverage
            with self.assertRaises(ValueError):
                await Workflow.prepare_application(graph, authorized)
            self.assertEqual(len(graph.specs), 1)
        graph = Graph()

        async def revoked() -> Packet:
            if len(graph.specs) >= 5:
                raise PermissionError
            return packet

        with self.assertRaises(PermissionError):
            await Workflow.prepare_application(graph, revoked)
        self.assertEqual(len(graph.specs), 5)

    async def test_messages_premises_and_blocking_recheck(self) -> None:
        graph = SyntheticGraph()
        result = await instruct(graph, "fait", (0, 1), (1,))
        self.assertEqual(result["status"], "human_validation_required")
        self.assertEqual(graph.review_count, 2)
        self.assertEqual(len(graph.batches[0]), 8)
        self.assertIn("q2", graph.batches[0][1].prompt)
        self.assertIn("CE-12345", graph.batches[1][0].prompt)
        self.assertEqual(
            len(
                [
                    s
                    for s in graph.specs
                    if s.role == "procedure" and not s.sealed
                ]
            ),
            1,
        )
        self.assertEqual(
            result["project"],
            graph.results[graph.specs[-1].input_ids[0]].content,
        )
        defenders = [s for s in graph.specs if s.sealed]
        self.assertEqual(len(defenders), 3)
        for task in defenders:
            self.assertEqual(task.evidence, (1,))
            self.assertEqual(task.prompt, "")
            self.assertEqual(len(task.input_ids), 1)
            self.assertEqual(
                graph.results[task.input_ids[0]].output_kind, "draft"
            )
        from pydantic import JsonValue, TypeAdapter

        messages = TypeAdapter(list[JsonValue]).validate_python(
            result["messages"]
        )
        self.assertEqual(len(messages), 2)
        self.assertIn("confirmed", str(messages))

    async def test_unresolved_blocker_never_delivers_a_final_project(
        self,
    ) -> None:
        graph = SyntheticGraph()
        graph.blocks = 99
        result = await instruct(graph, "fait", (0,), ())
        self.assertEqual(result["status"], "corrections_required")
        self.assertIsNone(result["project"])
        self.assertEqual(graph.review_count, 2)

    async def test_reject_bad_scopes_and_unprocessed_notices(self) -> None:
        for invalid in ("revision", "recipient", "source", "receipt", "draft"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                graph = SyntheticGraph()
                graph.invalid = invalid
                await instruct(graph, "fait", (0,), ())
        graph = SyntheticGraph()
        with self.assertRaises(ValueError):
            await instruct(graph, "fait", (0,), (1,))
        self.assertEqual(graph.specs, [])

    async def test_canonical_conditions_cannot_be_renamed_by_individual_workers(
        self,
    ) -> None:
        for mode in ("key", "proposition"):
            graph = SyntheticGraph()
            graph.invalid = mode
            with (
                self.subTest(mode=mode),
                self.assertRaisesRegex(ValueError, "condition"),
            ):
                await instruct(graph, "fait", (0,), ())

    async def test_dependency_changes_reopen_every_affected_role(self) -> None:
        graph = SyntheticGraph()
        result = await instruct(graph, "fait", (0,), ())
        repeated = [
            s.role
            for s in graph.specs
            if "-q3-" in s.id and not s.id.endswith("-0")
        ]
        self.assertCountEqual(
            repeated,
            ["normes", "normes", "jurisprudence", "preuves", "objections"],
        )
        self.assertEqual(graph.specs[0].evidence, ())
        self.assertEqual(result["status"], "human_validation_required")
        for spec in graph.specs:
            if spec.output_kind == "draft" or spec.role == "relecture":
                self.assertIn("fait", spec.prompt)

    async def test_restricted_premises_never_disappear_silently(self) -> None:
        graph = SyntheticGraph()
        graph.invalid = "missing"
        result = await instruct(graph, "fait", (0,), ())
        for spec in graph.specs:
            if "-q3-" in spec.id:
                self.assertEqual(spec.evidence, ())
                self.assertNotIn("CE-12345", spec.prompt)
        self.assertIn("premise_unavailable", str(result["blocking_reasons"]))
        self.assertIsNone(result["project"])

    async def test_secondary_investigation_is_a_tracked_lead(self) -> None:
        graph = SyntheticGraph()
        graph.invalid = "lead"
        result = await instruct(graph, "fait", (0,), ())
        self.assertIn("Exception", str(result["leads"]))
        self.assertIn("lead", str(result["leads"]))
        self.assertIn("confirmed", str(result["leads"]))
        self.assertIn(
            "Exception",
            next(s.prompt for s in graph.specs if s.role == "redaction"),
        )
        self.assertIn(
            "Exception",
            next(s.prompt for s in graph.specs if "-q2-normes-1" in s.id),
        )

    async def test_finite_budget_blocks_an_unhandled_discovery(self) -> None:
        with self.assertRaisesRegex(ValueError, "Budget"):
            await instruct(SyntheticGraph(), "fait", (0,), (), task_budget=11)
        result = await instruct(
            SyntheticGraph(), "fait", (0,), (), task_budget=12
        )
        self.assertIn(
            "research_budget_exhausted", str(result["blocking_reasons"])
        )
        self.assertIsNone(result["project"])

    async def test_registered_text_driver_exposes_only_a_blocked_working_draft(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.tools import (
            tools,
        )

        graph = SyntheticGraph()
        workflow = tools()
        for request in ("fait", "instance=nope\nfait", "instance=rep\n "):
            with self.assertRaises(ValueError):
                await workflow.run_text_workflow(graph, request)
        self.assertEqual(graph.specs, [])
        graph.invalid = "text"
        answer = await workflow.run_text_workflow(graph, "instance=rep\nfait")
        self.assertIn("Brouillon", answer)
        self.assertIn("validation humaine", answer)
        self.assertIn("Projet ", answer)
        for hidden in (
            "CE-12345",
            "Exception",
            "task_id",
            "q1.normes",
            "Objection publique",
        ):
            self.assertNotIn(hidden, answer)

    async def test_invalid_reports_are_repaired_once_or_fail_closed(
        self,
    ) -> None:
        class Broken(SyntheticGraph):
            attempts = 0
            remaining = 1

            def _research(self, spec: TaskSpec) -> str:
                if spec.role == "normes" and (
                    "q1-normes-0" in spec.id or "-repair-" in spec.id
                ):
                    self.attempts += 1
                    if self.attempts <= self.remaining:
                        return '{"secret":"PRIVATE_BAD_DATA"'
                return super()._research(spec)

        graph = Broken()
        result = await instruct(graph, "fait", (0,), ())
        self.assertEqual(graph.attempts, 2)
        self.assertNotIn("PRIVATE_BAD_DATA", str(result))
        self.assertIn("q1-normes-0", str(result["retries"]))
        retry = next(spec for spec in graph.specs if "-repair-" in spec.id)
        self.assertNotIn("PRIVATE_BAD_DATA", retry.prompt)
        self.assertEqual(retry.evidence, (0,))

        graph = Broken()
        graph.remaining = 2
        with self.assertRaisesRegex(
            ValueError, "Invalid workflow response"
        ) as refused:
            await instruct(graph, "fait", (0,), ())
        self.assertNotIn("PRIVATE_BAD_DATA", str(refused.exception))
        self.assertEqual(graph.attempts, 2)

        class LateFailure(SyntheticGraph):
            def _research(self, spec: TaskSpec) -> str:
                if "-q3-normes-" in spec.id:
                    return "{"
                return super()._research(spec)

        with self.assertRaisesRegex(ValueError, "no repair budget"):
            await instruct(LateFailure(), "fait", (0,), (), task_budget=12)

    async def test_text_driver_withholds_even_the_draft_after_a_review_veto(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.tools import (
            tools,
        )

        graph = SyntheticGraph()
        graph.invalid = "text"
        graph.blocks = 99
        answer = await tools().run_text_workflow(graph, "instance=rep\nfait")
        self.assertIn("Projet bloqué", answer)
        self.assertNotIn("Projet i", answer)


if __name__ == "__main__":
    unittest.main()
