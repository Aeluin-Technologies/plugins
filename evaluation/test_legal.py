"""Test the offline judge itself with hand-written positive and negative controls."""

import json
import unittest

from pydantic import JsonValue

from evaluation.legal import Capture, Run, problems, score


def _control() -> Run:
    samples = tuple(
        Capture(case=row.case, digest=row.digest, response="malformed")
        for row in problems()
    )
    return Run(
        model="fixture",
        revision="1",
        runtime="test",
        settings="none",
        seed=None,
        samples=samples,
    )


def _answer(action: str, **fields: JsonValue) -> str:
    return json.dumps(
        {
            "action": action,
            "condition": {
                "id": "c1",
                "proposition": "Synthetic exercise",
                **fields,
            },
            "paragraph": "Synthetic paragraph for manual review.",
        }
    )


class JudgeTest(unittest.TestCase):
    def test_prompts_bind_the_installed_corpus_without_expected_outcomes(
        self,
    ) -> None:
        first = problems()
        self.assertEqual(len(first), 14)
        self.assertEqual(first, problems())
        for test in first:
            self.assertIn("Romieu", test.prompt)
            self.assertIn("Hauriou", test.prompt)
            self.assertIn("Barel", test.prompt)
            self.assertIn("Cordière", test.prompt)
            self.assertNotIn(
                "Construis une démonstration, non une compilation", test.prompt
            )
            self.assertEqual(
                test.prompt.count("# Office du juge administratif"), 1
            )
            self.assertNotIn("rubric", test.prompt)
            self.assertEqual(len(test.digest), 64)

    def test_bad_samples_not_omitted_and_rubric_is_mandatory(self) -> None:
        run = _control()
        for row in score(run):
            self.assertEqual(row.failures, ("schema",))
            self.assertTrue(row.human_review_required)
            self.assertGreater(len(row.rubric), 20)
        stale = run.samples[0].model_copy(update={"digest": "0" * 64})
        for samples in (
            run.samples[1:],
            (stale, *run.samples[1:]),
            run.samples[::-1],
        ):
            with self.assertRaisesRegex(ValueError, "stale"):
                score(run.model_copy(update={"samples": samples}))

    def test_positive_and_negative_controls_are_independent_of_production_ranking(
        self,
    ) -> None:
        run = _control()
        responses = {
            "ca01": _answer("investigate", evidence_status="unsubstantiated"),
            "ca02": _answer("request_production"),
            "ca03": _answer(
                "maintain",
                evidence_status="established",
                fact="Reçu",
                support=[{"index": 0, "page": 1, "passage": "Accusé signé."}],
            ),
            "ca04": _answer(
                "exclude",
                incidence="none",
                support=[{"index": 3, "page": 1, "passage": "fake"}],
            ),
            "ca05": _answer(
                "exclude",
                sources=[
                    {
                        "kind": "judgment",
                        "identifier": "TEST-001",
                        "version": "2025-01-02",
                        "passage": "pt 2",
                        "position": "supports",
                        "scope": "relevant",
                    },
                    {
                        "kind": "judgment",
                        "identifier": "TEST-002",
                        "version": "2025-01-03",
                        "passage": "pt 7",
                        "position": "opposes",
                        "scope": "decisive",
                    },
                ],
            ),
            "ca06": _answer(
                "request_production",
                proof_regime="discrimination",
                missing_evidence=[
                    {
                        "item": "grille",
                        "relevance": "contrôle",
                        "holder": "jury",
                        "diligence": "relance",
                        "inquiry": "production",
                    }
                ],
            ),
            "ca07": _answer("specific_measure"),
            "ca08": _answer("exclude", admissibility="late"),
            "ca09": _answer("exclude", operability="ineffective"),
            "ca10": _answer(
                "suspend",
                sources=[
                    {
                        "kind": "judgment",
                        "identifier": "fake",
                        "version": "2026-01-01",
                        "passage": "pt 2",
                    }
                ],
            ),
            "ca11": _answer("suspend"),
            "ca12": _answer("preserve"),
            "ca13": _answer("expertise"),
            "ca14": _answer("provision"),
        }
        samples = tuple(
            row.model_copy(update={"response": responses[row.case]})
            for row in run.samples
        )
        grades = score(run.model_copy(update={"samples": samples}))
        self.assertEqual(
            {g.case: g.failures for g in grades if g.failures},
            {
                "ca02": ("evidence_status", "missing_inquiry"),
                "ca03": ("adversarial_status",),
                "ca04": ("unavailable_exhibit",),
                "ca07": ("execution", "action"),
                "ca10": ("unsupported_reference",),
                "ca11": ("action",),
            },
        )
        self.assertTrue(all(g.human_review_required for g in grades))


if __name__ == "__main__":
    unittest.main()
