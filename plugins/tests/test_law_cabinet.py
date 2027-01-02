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
    def test_each_researcher_can_investigate_all_three_dimensions(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.tools import (
            tools,
        )

        cabinet = tools()
        self.assertIn("question", cabinet.workers)
        self.assertFalse(
            any(
                k.startswith(("normes", "jurisprudence", "authorities"))
                for k in cabinet.workers
            )
        )
        for role, assignments in cabinet.workers.items():
            self.assertIn(role, cabinet.library_workers)
            self.assertIn(role, cabinet.research_workers)
            self.assertTrue(
                {PREFIX + k for k in ("faits", "normes", "jurisprudence")}
                <= set(assignments)
            )
        self.assertIn("question", cabinet.library_tasks)
        self.assertNotIn("partie-adverse", cabinet.library_tasks)

    def test_specialist_findings_allow_long_private_reports(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.petition import (
            Findings,
        )

        text = "é" * 196608
        report = Findings(
            checked=("one",), findings=text, references=(), gaps=()
        )
        self.assertEqual(report.findings, text)
        with self.assertRaises(ValueError):
            Findings(
                checked=("one",), findings=text + "x", references=(), gaps=()
            )

    def test_foundations_are_shared_without_conferring_library_access(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.tools import (
            tools,
        )

        cabinet = tools()
        for mission in (
            "suivi-instance",
            "coordination",
            "synthese",
            "redaction",
            "relecture",
            "partie-adverse",
        ):
            self.assertNotIn(mission, cabinet.library_tasks)
            for route in ROUTES:
                ids = skills(route, mission, latex=True)
                self.assertLessEqual(len(ids), 8)
                self.assertEqual(len(set(ids)), len(ids))
                for name in ("normes", "jurisprudence", "faits"):
                    self.assertIn(PREFIX + name, ids)

    def test_incident_research_uses_an_issue_owner_but_history_is_readable(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            Decision,
        )

        schema = json.dumps(Decision.model_json_schema())
        self.assertIn('"question"', schema)
        for legacy in ("normes", "jurisprudence"):
            self.assertNotIn('"' + legacy + '"', schema)
            record = Decision.model_validate_json(
                json.dumps(
                    {
                        "strategy": "Réexamen",
                        "alerts": [{"role": legacy, "message": "Contrôle"}],
                    }
                )
            )
            self.assertEqual(record.alerts[0].role, legacy)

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
            recipient="q2.question",
            condition_id="c1",
            source_index=0,
            proposition="Exception",
            impact="Délai",
            action="investigate" if self.invalid == "lead" else "verify",
        )
        if self.invalid == "recipient":
            notice["recipient"] = "defense.question"
        if self.invalid == "source":
            notice["source_index"] = 1
        messages = (
            [
                notice,
                notice,
                {**notice, "recipient": "q1.procedure", "action": "consult"},
            ]
            if q == "q1" and spec.role == "question"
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
    async def test_partial_pages_distinguish_missing_ids_from_pending_review(
        self,
    ) -> None:
        from datetime import date

        from galadril_plugins.contentieux_administratif.litigation.precedents import (
            collect,
        )
        from galadril_plugins.contentieux_administratif.research.legal import (
            DecisionSearch,
        )
        from pydantic import JsonValue

        async def permit() -> None:
            return None

        verified = "CETATEXT000000000123"
        unknown = "CETATEXT000000000124"

        async def lookup(query: DecisionSearch) -> dict[str, JsonValue]:
            return {
                "hits": [
                    {
                        "official_url": "https://opendata.justice-administrative.fr/recherche/shareFile/AAA/BBB",
                        "snippet": "private",
                    },
                    {"id": unknown},
                    {"id": verified},
                    {"id": verified},
                ],
                "official_version": {"identifier": unknown},
                "next_cursor": "private",
            }

        traces = await collect(
            "issue",
            ("term",),
            date(2025, 1, 1),
            (),
            1,
            frozenset({verified}),
            permit,
            lookup,
            None,
        )
        self.assertEqual(len(traces), 9)
        for row in traces:
            self.assertEqual(row.status, "partial")
            self.assertEqual(row.admitted, (verified,))
            self.assertEqual(row.hit_count, 4)
            self.assertEqual(row.without_canonical_id, 1)
            self.assertEqual(row.pending_identifiers, 1)
            self.assertEqual(row.admitted_ranks, (3, 4))
            self.assertNotIn(unknown, repr(row))
            self.assertNotIn("private", repr(row))

    async def test_issue_discovery_keeps_safe_failure_causes(self) -> None:
        from datetime import date

        from galadril_plugin_clients.mcp import MCPUnavailable
        from galadril_plugins.contentieux_administratif.litigation.precedents import (
            collect,
        )
        from galadril_plugins.contentieux_administratif.research.legal import (
            DecisionSearch,
            NormSearch,
        )
        from pydantic import JsonValue

        async def permit() -> None:
            return None

        async def decisions(query: DecisionSearch) -> dict[str, JsonValue]:
            if query.jurisdiction_type == ("TA",):
                raise MCPUnavailable("secret detail")
            if query.jurisdiction_type == ("CAA",):
                return {
                    "status": "unavailable",
                    "reason": "secret detail",
                    "stage": "secret detail",
                    "http_status": True,
                }
            return {
                "status": "unavailable",
                "reason": "read_timeout",
                "stage": "provider_transport",
                "http_status": 504,
            }

        async def norms(query: NormSearch) -> dict[str, JsonValue]:
            return {"status": "rate_limited", "reason": "rate_limited"}

        day = date(2025, 1, 1)
        traces = await collect(
            "condition",
            ("public",),
            day,
            (day,),
            1,
            frozenset(),
            permit,
            decisions,
            norms,
        )
        self.assertEqual(len(traces), 10)
        self.assertEqual(traces[0].reason, "rate_limited")
        self.assertEqual(traces[1].stage, "unconfirmed")
        self.assertEqual(traces[4].reason, "unconfirmed")
        self.assertEqual(traces[4].stage, "unconfirmed")
        self.assertIsNone(traces[4].http_status)
        self.assertEqual(traces[-1].reason, "read_timeout")
        self.assertEqual(traces[-1].stage, "provider_transport")
        self.assertEqual(traces[-1].http_status, 504)
        self.assertNotIn("secret", repr(traces))

    async def test_initiating_application_requires_each_specialist(
        self,
    ) -> None:
        await self._exercise_petition(discover=False)

    async def test_investigate_new_questions_and_persist_before_drafting(
        self,
    ) -> None:
        await self._exercise_petition(discover=True)

    async def _exercise_petition(self, *, discover: bool) -> None:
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
        from galadril_plugins.contentieux_administratif.pleadings.authoring import (
            FilingStrategy,
        )
        from galadril_plugins.law.strategy import TOPICS

        strategy = FilingStrategy(
            acts=packet.acts,
            choice="single",
            reason="Les deux refus procèdent de la même instruction.",
        )
        answer = Submission(
            strategy=strategy,
            kind="requete",
            subject="Annulation de deux refus",
            review=SelectionReview(
                assessments=(
                    Assessment(
                        key="risk",
                        use="internal",
                        reason="Point à vérifier",
                        strength="insufficient",
                        change="initial",
                    ),
                    Assessment(
                        key="substance",
                        use="support",
                        reason="Constat",
                        strength="established",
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
                paragraphs=tuple(
                    AdviceParagraph(
                        topic=k,
                        action="client" if k == "actions" else None,
                        points=("risk",),
                        text=strategy.reason
                        if k == "strategy"
                        else "Incidence interne.",
                    )
                    for k in TOPICS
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
                            questions={
                                "substance": "Les conditions sont-elles remplies ?",
                                "risk": "La demande est-elle recevable ?",
                            }
                            if spec.role == "procedure"
                            else {},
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

        from galadril_plugins.contentieux_administratif.research.legal import (
            DecisionSearch,
        )
        from pydantic import JsonValue

        queries: list[DecisionSearch] = []

        async def lookup(query: DecisionSearch) -> dict[str, JsonValue]:
            queries.append(query)
            return {
                "hits": [
                    {
                        "snippet": "HIDDEN MATERIAL",
                        "official_url": "https://www.legifrance.gouv.fr/ceta/id/CETATEXT000000000001",
                    }
                ],
                "next_cursor": None if query.cursor else "next",
            }

        async def authorized() -> Packet:
            return packet

        before = Graph()
        with self.assertRaisesRegex(ValueError, "party register"):
            await Workflow.prepare_application(before, authorized)
        self.assertFalse(before.specs)
        from galadril_plugins.contentieux_administratif.litigation.identification import (
            AppearanceCheck,
            PartyRegister,
            fingerprint,
        )

        owner = AppearanceCheck(
            party="client",
            side="claimant",
            nature="private",
            representation_checked=True,
            source="vault",
            receipt="b" * 64,
            available_at=packet.cutoff,
            name_hash=fingerprint("Association"),
            address_kind="registered",
            address_hash=fingerprint("1 rue Nord"),
            confirmed=True,
        )
        respondent = AppearanceCheck(
            party="administration",
            side="respondent",
            nature="public",
            representation_checked=True,
            source="directory",
            receipt="c" * 64,
            available_at=packet.cutoff,
            name_hash=fingerprint("Commune"),
            address_kind="administrative",
            address_hash=fingerprint("2 rue Sud"),
            confirmed=True,
        )
        register = PartyRegister(
            scope=packet.scope,
            mandate_receipt="d" * 64,
            members=(owner, respondent),
        )
        packet = packet.model_copy(update={"party_register": register})
        rows = (
            ("client", "claimant", "Association", "1 rue Nord"),
            ("administration", "respondent", "Commune", "2 rue Sud"),
        )
        register.check_projection(rows)
        for broken in (
            rows[:-1],
            rows[::-1],
            (rows[0], (*rows[1][:3], "1 rue Nord")),
            (rows[0], (*rows[1][:3], "")),
        ):
            with self.assertRaises(ValueError):
                register.check_projection(broken)
        extra = owner.model_copy(update={"party": "second"})
        with self.assertRaisesRegex(ValueError, "party register"):
            register.model_copy(
                update={"members": (owner, extra, respondent)}
            ).verify(packet.scope, packet.parties, packet.cutoff)
        for delta in (
            {"source": "closed"},
            {"address_kind": "correspondence"},
            {"address_hash": None},
            {"confirmed": False},
            {"available_at": None},
            {"representation_checked": False},
        ):
            incomplete_register = register.model_copy(
                update={"members": (owner, respondent.model_copy(update=delta))}
            )

            async def missing(
                current: PartyRegister = incomplete_register,
            ) -> Packet:
                return packet.model_copy(update={"party_register": current})

            with self.assertRaisesRegex(
                ValueError, "Incomplete party identification"
            ):
                await Workflow.prepare_application(before, missing)
        self.assertFalse(before.specs)

        if discover:
            from galadril_plugins.contentieux_administratif.litigation.petition import (
                Issue,
                PublicSearchPlan,
                ResearchArchive,
            )
            from galadril_plugins.contentieux_administratif.research.legal import (
                NormSearch,
            )

            dynamic = Graph()
            archives: list[ResearchArchive] = []
            terms: list[tuple[str, date | None]] = []

            async def norms(request: NormSearch) -> dict[str, JsonValue]:
                terms.append((request.query, request.as_of))
                return {"hits": []}

            async def approve(issue: Issue) -> PublicSearchPlan:
                self.assertEqual(issue.scope, packet.scope)
                self.assertNotIn(issue.text, repr(issue))
                return PublicSearchPlan(
                    binding=issue.binding,
                    terms=(
                        "contrôle public"
                        if issue.key == "substance"
                        else "recevabilité",
                    ),
                    dates=(
                        date(2022, 1, 1)
                        if issue.key == "substance"
                        else date(2023, 1, 1),
                    ),
                )

            async def save(archive: ResearchArchive) -> None:
                self.assertNotIn("redaction", [s.role for s in dynamic.specs])
                self.assertNotIn("Constat de test", repr(archive))
                archives.append(archive)

            queries.clear()
            dynamic_review = await Workflow.prepare_application(
                dynamic,
                authorized,
                search_decisions=lookup,
                search_norms=norms,
                approve_search=approve,
                record_research=save,
            )
            self.assertEqual(
                terms,
                [
                    ("contrôle public", date(2022, 1, 1)),
                    ("recevabilité", date(2023, 1, 1)),
                ],
            )
            self.assertEqual(len(queries), 36)
            self.assertEqual(
                {q.query for q in queries}, {"contrôle public", "recevabilité"}
            )
            tasks = [
                task.prompt for task in dynamic.specs if task.role == "question"
            ]
            self.assertIn("2022-01-01", tasks[0])
            self.assertNotIn("2022-01-01", tasks[1])
            self.assertTrue(
                all("contrôle public" not in text for text in tasks)
            )
            self.assertEqual(len(archives), 1)
            archive = archives[0]
            self.assertEqual(
                ResearchArchive.model_validate_json(archive.model_dump_json()),
                archive,
            )
            self.assertEqual(archive.trace, dynamic_review.trace[:-1])
            self.assertEqual(archive.reports, dynamic_review.reports)
            self.assertEqual(archive.questions, dynamic_review.questions)
            self.assertEqual(archive.searches, dynamic_review.searches)
            self.assertEqual(
                [q for q in archive.issue_keys if q], ["substance", "risk"]
            )
            self.assertEqual(
                len(set(t[1] for t in archive.trace)), len(archive.reports)
            )
            self.assertNotIn("HIDDEN MATERIAL", archive.model_dump_json())

            async def decline(_: Issue) -> None:
                return None

            queries.clear()
            incomplete = await Workflow.prepare_application(
                Graph(),
                authorized,
                search_decisions=lookup,
                approve_search=decline,
            )
            self.assertIn("discovery.substance", incomplete.unresolved)
            self.assertFalse(queries)

            async def revoked_grant(issue: Issue) -> PublicSearchPlan | None:
                return None if queries else await approve(issue)

            with self.assertRaises(PermissionError):
                await Workflow.prepare_application(
                    Graph(),
                    authorized,
                    search_decisions=lookup,
                    approve_search=revoked_grant,
                )
            self.assertEqual(len(queries), 1)
            queries.clear()

            async def mismatched(issue: Issue) -> PublicSearchPlan:
                return (await approve(issue)).model_copy(
                    update={"binding": "b" * 64}
                )

            async def future(issue: Issue) -> PublicSearchPlan:
                return (await approve(issue)).model_copy(
                    update={"dates": (date(2023, 1, 2),)}
                )

            for reject in (mismatched, future):
                with self.assertRaises(ValueError):
                    await Workflow.prepare_application(
                        Graph(),
                        authorized,
                        search_decisions=lookup,
                        approve_search=reject,
                    )
            self.assertFalse(queries)

            async def failed(_: ResearchArchive) -> None:
                raise OSError("storage unavailable")

            interrupted = Graph()
            with self.assertRaises(OSError):
                await Workflow.prepare_application(
                    interrupted, authorized, record_research=failed
                )
            self.assertEqual(interrupted.specs[-1].role, "synthese")

            return

        planned = packet.model_copy(
            update={
                "questions": {
                    "substance": "Les conditions sont-elles remplies ?",
                    "risk": "La demande est-elle recevable ?",
                },
                "public_queries": {
                    "substance": ("acte administratif",),
                    "risk": ("intérêt à agir",),
                },
                "pages_per_search": 2,
            }
        )

        async def permit() -> Packet:
            return planned

        checked_graph = Graph()
        checked_result = await Workflow.prepare_application(
            checked_graph, permit, search_decisions=lookup
        )
        self.assertEqual(len(queries), 36)
        self.assertEqual(
            {q.jurisdiction_type for q in queries}, {("CE",), ("CAA",), ("TA",)}
        )
        self.assertEqual(
            {q.solution for q in queries}, {(), ("GRANTED",), ("DISMISSED",)}
        )
        self.assertEqual(
            {q.query for q in queries}, {"acte administratif", "intérêt à agir"}
        )
        self.assertTrue(
            all(
                q.date_to == date(2022, 12, 31) and q.ai_rerank is False
                for q in queries
            )
        )
        self.assertEqual(len(checked_result.searches), 36)
        self.assertTrue(all(not s.admitted for s in checked_result.searches))
        self.assertFalse(
            any(
                "HIDDEN MATERIAL" in s.prompt
                or "CETATEXT000000000001" in s.prompt
                for s in checked_graph.specs
            )
        )
        queries.clear()

        async def change() -> Packet:
            if queries:
                raise PermissionError
            return planned

        with self.assertRaises(PermissionError):
            await Workflow.prepare_application(
                Graph(), change, search_decisions=lookup
            )
        self.assertEqual(len(queries), 1)

        graph = Graph()

        result = await Workflow.prepare_application(graph, authorized)
        self.assertEqual(
            [s.role for s in graph.specs],
            [
                "procedure",
                "faits",
                "question",
                "question",
                "objections",
                "synthese",
                "redaction",
            ],
        )
        self.assertTrue(all(s.output_kind == "internal" for s in graph.specs))
        self.assertEqual(result.submission, answer)
        self.assertEqual(len(result.trace), 7)
        self.assertIn("Actions prioritaires", answer.advice.body())
        with self.assertRaises(ValueError):
            answer.reconcile_questions(frozenset({"lost"}), packet.acts)
        with self.assertRaises(ValueError):
            answer.model_copy(
                update={
                    "strategy": strategy.model_copy(
                        update={"choice": "separate"}
                    )
                }
            ).reconcile_questions(frozenset({"risk"}), packet.acts)
        with self.assertRaises(ValueError):
            Assessment(
                key="lost",
                change="initial",
                use="internal",
                strength="serious",
                reason="À instruire",
                instruction_target="Plans",
            )

        serious = answer.review.assessments[1].model_copy(
            update={"strength": "serious", "instruction_target": "plans"}
        )

        def reassess(point: Assessment) -> Submission:
            return answer.model_copy(
                update={
                    "review": answer.review.model_copy(
                        update={
                            "assessments": (answer.review.assessments[0], point)
                        }
                    )
                }
            )

        with self.assertRaisesRegex(ValueError, "inquiry"):
            reassess(serious).reconcile_questions(
                frozenset({"risk", "substance"}), packet.acts
            )
        self.assertIn("jurisprudence.risk", result.unresolved)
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
        self.assertEqual(len(graph.batches[0]), 4)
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
            ["question", "question", "objections"],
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
            next(s.prompt for s in graph.specs if "-q2-question-1" in s.id),
        )

    async def test_finite_budget_blocks_an_unhandled_discovery(self) -> None:
        with self.assertRaisesRegex(ValueError, "Budget"):
            await instruct(SyntheticGraph(), "fait", (0,), (), task_budget=5)
        result = await instruct(
            SyntheticGraph(), "fait", (0,), (), task_budget=6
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
            "q1.question",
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
                if spec.role == "question" and (
                    "q1-question-0" in spec.id or "-repair-" in spec.id
                ):
                    self.attempts += 1
                    if self.attempts <= self.remaining:
                        return '{"secret":"PRIVATE_BAD_DATA"'
                return super()._research(spec)

        graph = Broken()
        result = await instruct(graph, "fait", (0,), ())
        self.assertEqual(graph.attempts, 2)
        self.assertNotIn("PRIVATE_BAD_DATA", str(result))
        self.assertIn("q1-question-0", str(result["retries"]))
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
                if "-q3-question-" in spec.id:
                    return "{"
                return super()._research(spec)

        with self.assertRaisesRegex(ValueError, "no repair budget"):
            await instruct(LateFailure(), "fait", (0,), (), task_budget=6)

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
