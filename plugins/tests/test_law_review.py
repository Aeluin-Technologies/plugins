"""Regression cases for editorial releases, bounded repair and exact document identity."""

import json
import unittest
from collections import Counter

from galadril_plugin_sdk.scribe import Question, TaskResult, TaskSpec
from galadril_plugins.contentieux_administratif.litigation.exchange import (
    identifier,
)
from galadril_plugins.contentieux_administratif.litigation.instruction import (
    instruct,
)
from galadril_plugins.contentieux_administratif.litigation.research import Scope
from galadril_plugins.contentieux_administratif.litigation.review import (
    PdfMode,
    Render,
)

_CLAIM = "Annuler la décision."
_FINAL = "Annulation de la décision contestée."
_BRIEF = "Original confidentiel. " + _CLAIM


def scope() -> Scope:
    return Scope(
        revision="initial",
        instance="rep",
        special_regime="",
        evidence=(0,),
        shared=(),
        latex=True,
        refinements=1,
        task_budget=16,
    )


class ReviewGraph:
    """Cache even invalid completions, as the real host does before JSON parsing."""

    def __init__(self) -> None:
        self.results: dict[str, TaskResult] = {}
        self.waiting: dict[str, float] = {}
        self.specs: list[TaskSpec] = []
        self.mode: PdfMode = "document"
        self.invalid: Counter[str] = Counter()
        self.quote = _FINAL
        self.omit = False
        self.complete = True
        self.document_matches = True

    def pdf_review_mode(self, index: int) -> PdfMode:
        return self.mode

    async def investigate(
        self,
        questions: tuple[Question, ...],
        workers: dict[str, tuple[str, ...]],
        *,
        coordinator_calls: int = 0,
    ) -> tuple[TaskResult, ...]:
        raise AssertionError("Unexpected investigation")

    async def run_many(
        self, specs: tuple[TaskSpec, ...]
    ) -> tuple[TaskResult, ...]:
        return tuple([await self.run(spec) for spec in specs])

    async def run(self, spec: TaskSpec) -> TaskResult:
        if spec.id in self.results:
            return self.results[spec.id]
        self.specs.append(spec)
        text = self.answer(spec)
        result = TaskResult(
            id=spec.id, content=text, output_kind=spec.output_kind
        )
        self.results[spec.id] = result
        return result

    def answer(self, spec: TaskSpec) -> str:
        if self.invalid[spec.role]:
            self.invalid[spec.role] -= 1
            return "{"
        if spec.role == "pdf-review":
            return json.dumps(
                dict(
                    draft_id=spec.input_ids[0],
                    matches_draft=self.document_matches,
                    checks=[
                        "text",
                        "pages",
                        "links",
                        "metadata",
                        "signatures",
                        "inventory",
                    ],
                    observations=[],
                )
            )
        if spec.role == "decomposition":
            return json.dumps(
                dict(
                    grounds=[
                        dict(
                            id="q1",
                            question="Délai ?",
                            cause="externe",
                            branches=["Délai"],
                            passages=[_CLAIM],
                        )
                    ],
                    relief=[_CLAIM],
                )
            )
        if spec.role == "relecture":
            return json.dumps(
                dict(
                    draft_id=spec.input_ids[0],
                    checks=[
                        "sources",
                        "evidence",
                        "procedure",
                        "reasoning",
                        "relief",
                        "privacy",
                    ],
                    observations=[],
                    pdf="unavailable",
                    relief_complete=self.complete,
                    relief=[]
                    if self.omit
                    else [dict(index=0, passage=self.quote)],
                )
            )
        if spec.sealed:
            return "Objection"
        if spec.output_kind == "draft":
            return _FINAL
        return json.dumps(
            dict(
                question_id="q1",
                revision="initial",
                analysis="analyse",
                conditions=[dict(id="c1", proposition="Délai")],
            )
        )


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_simulated_objections_stay_internal_through_repair(
        self,
    ) -> None:
        graph = ReviewGraph()
        graph.complete = False
        await instruct(graph, _CLAIM, (0,), ())

        drafts = [task for task in graph.specs if task.output_kind == "draft"]
        self.assertEqual(len(drafts), 3)
        for task in drafts:
            with self.subTest(task=task.id):
                self.assertIn(
                    "contentieux_administratif.skill.redaction", task.skill_ids
                )
                self.assertIn("objections simulées", task.prompt)
                self.assertIn("moyens adverses non soulevés", task.prompt)

    async def test_internal_exhibit_zero_cannot_become_a_display_number(
        self,
    ) -> None:
        class Unnumbered(ReviewGraph):
            def answer(self, spec: TaskSpec) -> str:
                if spec.output_kind == "draft":
                    return _FINAL + " (pièce n° 0, page 1)"
                return super().answer(spec)

        graph = Unnumbered()
        outcome = await instruct(graph, _CLAIM, (0,), ())
        self.assertIsNone(outcome["project"])
        self.assertIn("numéro", str(outcome["verification"]))
        self.assertEqual(
            len([s for s in graph.specs if s.role == "relecture"]), 2
        )

    async def test_old_pdf_cannot_follow_a_changed_draft_with_same_id(
        self,
    ) -> None:
        graph = ReviewGraph()
        draft = TaskResult(
            id="case-revision", content=_FINAL, output_kind="draft"
        )
        result = await Render(1, draft.id, identifier("prior")).verify(
            graph, draft, scope()
        )
        self.assertEqual(result, (None, None, False))
        self.assertFalse(graph.specs)

    async def test_pdf_repair_and_projection(self) -> None:
        for mode in ("document", "projected_text", "unavailable"):
            graph = ReviewGraph()
            graph.mode = mode
            graph.invalid["pdf-review"] = 1
            draft = TaskResult(
                id="case-revision", content=_FINAL, output_kind="draft"
            )
            render = Render(1, draft.id, identifier(draft.content))
            result = await render.verify(graph, draft, scope())
            self.assertEqual(result[2], mode == "document")
            if mode == "projected_text":
                report = result[1]
                assert report is not None
                self.assertEqual(report.checks, ("text",))
                self.assertFalse(report.matches_draft)
            self.assertEqual(
                len(graph.specs), 0 if mode == "unavailable" else 2
            )
            for spec in graph.specs:
                self.assertEqual(spec.input_ids, (draft.id,))
                self.assertEqual(spec.evidence, (1,))

    async def test_repair_replays_only_the_failed_json_and_keeps_scope(
        self,
    ) -> None:
        graph = ReviewGraph()
        graph.invalid.update(["decomposition", "relecture"])
        outcome = await instruct(graph, _BRIEF, (0,), ())
        self.assertEqual(outcome["project"], _FINAL)
        for task in graph.specs:
            if task.sealed:
                self.assertFalse(task.prompt)
                self.assertFalse(task.evidence)
                self.assertEqual(len(task.input_ids), 1)
            if task.role == "decomposition":
                self.assertFalse(task.evidence)
            if task.role in {"redaction", "revision", "relecture"}:
                self.assertIn(_BRIEF, task.prompt)
        self.assertEqual(
            sum(task.role == "decomposition" for task in graph.specs), 2
        )
        self.assertEqual(
            sum(task.role == "relecture" for task in graph.specs), 2
        )
        originals = [
            task.id
            for task in graph.specs
            if task.role in {"decomposition", "relecture"}
            and not task.id.endswith("-retry")
        ]
        self.assertEqual(outcome["retries"], originals)
        self.assertEqual(
            outcome["task_ids"],
            [task.id for task in graph.specs if task.id not in originals],
        )
        before = list(graph.specs)
        self.assertEqual(await instruct(graph, _BRIEF, (0,), ()), outcome)
        self.assertEqual(graph.specs, before)

    async def test_missing_claim_or_untraceable_quote_blocks_delivery(
        self,
    ) -> None:
        for complete, quote in ((False, _FINAL), (True, "Inventé")):
            graph = ReviewGraph()
            graph.complete = complete
            graph.quote = quote
            outcome = await instruct(graph, _BRIEF, (), ())
            self.assertIsNone(outcome["project"])
            self.assertIn("relief_incomplete", str(outcome["blocking_reasons"]))
            self.assertEqual(
                sum(task.role == "relecture" for task in graph.specs), 2
            )

    async def test_invalid_pdf_scope_and_missing_digest_rejected_before_work(
        self,
    ) -> None:
        graph = ReviewGraph()
        for index, digest in (
            (1, None),
            (0, identifier(_FINAL)),
            (9, identifier(_FINAL)),
            (1, "bad"),
        ):
            with self.assertRaises(ValueError):
                await instruct(
                    graph,
                    _BRIEF,
                    (0,),
                    (),
                    pdf_index=index,
                    pdf_draft_id="draft",
                    pdf_draft_digest=digest,
                )
        self.assertFalse(graph.specs)

    async def test_malformed_result_retried_only_once(self) -> None:
        graph = ReviewGraph()
        graph.invalid["decomposition"] = 5
        with self.assertRaises(ValueError):
            await instruct(graph, _BRIEF, (0,), ())
        initial, retry = graph.specs
        self.assertEqual(retry.depends_on, (initial.id,))
        self.assertNotEqual(initial.id, retry.id)
        self.assertFalse(retry.evidence)

    async def test_pdf_reviewer_must_confirm_document_content(self) -> None:
        graph = ReviewGraph()
        graph.document_matches = False
        draft = TaskResult(
            id="case-revision", content=_FINAL, output_kind="draft"
        )
        result = await Render(1, draft.id, identifier(draft.content)).verify(
            graph, draft, scope()
        )
        self.assertFalse(result[2])

    async def test_long_original_reaches_every_internal_editor(self) -> None:
        graph = ReviewGraph()
        original = _BRIEF.ljust(59999, "x") + "€"
        await instruct(graph, original, (), (), special_regime="z" * 512)
        for task in graph.specs:
            if task.role in {
                "decomposition",
                "redaction",
                "revision",
                "relecture",
            }:
                self.assertIn(original, task.prompt)

    async def test_report_claiming_success_requires_all_locators(self) -> None:
        graph = ReviewGraph()
        graph.omit = True
        verdict = await instruct(graph, _BRIEF, (), ())
        self.assertIn("relief_incomplete", str(verdict["blocking_reasons"]))
        self.assertIsNone(verdict["project"])

    async def test_rendered_document_is_verified_against_the_current_revision(
        self,
    ) -> None:
        graph = ReviewGraph()
        pending = await instruct(graph, _BRIEF, (), (), latex=True)
        self.assertIsNone(pending["project"])
        self.assertIn("pdf_review_required", str(pending["blocking_reasons"]))
        draft_id = str(pending["draft_id"])
        digest = str(pending["draft_digest"])
        stale = await instruct(
            graph,
            _BRIEF,
            (),
            (),
            latex=True,
            pdf_draft_id=draft_id,
            pdf_draft_digest=identifier("other"),
            pdf_index=1,
        )
        self.assertIsNone(stale["project"])
        self.assertFalse(any(task.role == "pdf-review" for task in graph.specs))
        result = await instruct(
            graph,
            _BRIEF,
            (),
            (),
            latex=True,
            pdf_draft_id=draft_id,
            pdf_draft_digest=digest,
            pdf_index=1,
        )
        self.assertTrue(result["pdf_verified"])
        self.assertTrue(result["human_validation_required"])
        self.assertEqual(result["project"], _FINAL)

    async def test_foreign_completion_is_never_retried_or_shared(self) -> None:
        class Foreign(ReviewGraph):
            async def run(self, spec: TaskSpec) -> TaskResult:
                result = await super().run(spec)
                return result.model_copy(update={"id": "foreign"})

        graph = Foreign()
        with self.assertRaisesRegex(ValueError, "identity"):
            await instruct(graph, _BRIEF, (), ())
        self.assertEqual(len(graph.specs), 1)


if __name__ == "__main__":
    unittest.main()
