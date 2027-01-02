"""An omitted extraction field is neither an exclusion nor evidence of availability."""

import hashlib
import json
import unittest
from datetime import UTC, date, datetime, timedelta

from galadril_plugins.contentieux_administratif.research.applicability import (
    Assessment,
    Check,
    Grade,
)
from galadril_plugins.contentieux_administratif.research.recovery import (
    Plan,
    passage_digest,
    recover,
)
from pydantic import JsonValue

NOW = datetime(2026, 1, 1, tzinfo=UTC)
CUTOFF = datetime(2025, 2, 1, tzinfo=UTC)


def assessment(**updates: object) -> Assessment:
    fields: dict[str, object] = dict(
        identifier="LEGIARTI000000000123",
        scope="a" * 64,
        passage="b" * 64,
        question=1,
        proposition="Condition de renouvellement",
        on=date(2025, 1, 1),
        start=date(2020, 1, 1),
        published=date(2019, 12, 30),
        open_end=True,
        available_at=CUTOFF,
        access_proof="d" * 64,
        checked_at=NOW,
        reason="Vérification indépendante du régime.",
        impact="Risque d’irrecevabilité",
        checks=(
            Check(
                kind="chronology",
                identifier="LEGIARTI000000000123",
                outcome="matched",
                digest="b" * 64,
            ),
        ),
        uncertainty="none",
    )
    return Assessment.model_validate({**fields, **updates})


class UseTest(unittest.TestCase):
    def test_present_text_is_not_automatically_retroactive(self) -> None:
        from galadril_plugins.contentieux_administratif.research.applicability import (
            StatuteReview,
        )

        article = assessment(on=CUTOFF.date(), start=None, indispensable=True)
        reference = StatuteReview(
            issue="procedure",
            article=article,
            event="act",
            appraisal=date(2023, 1, 1),
            fallback="Official earlier text unavailable",
        )
        result = reference.project(CUTOFF, "a" * 64)
        self.assertEqual(result["use"], "priority_review")
        self.assertEqual(result["wording"], "conditional")
        self.assertEqual(result["appraisal"], "2023-01-01")
        self.assertEqual(result["on"], "2025-02-01")
        for changed in (
            {"available_at": None},
            {"access_proof": None},
            {"start": date(2024, 1, 1)},
            {"displaced": True},
            {"scope": "b" * 64},
        ):
            with self.assertRaises(ValueError):
                reference.model_copy(
                    update={"article": article.model_copy(update=changed)}
                ).project(CUTOFF, "a" * 64)
        earlier = assessment(open_end=False, end=date(2025, 1, 15))
        self.assertEqual(
            StatuteReview(
                issue="merits",
                article=earlier,
                event="act",
                appraisal=earlier.on,
            ).project(CUTOFF, "a" * 64)["use"],
            "basis",
        )

    def test_metadata_is_not_a_legal_objection(self) -> None:
        known = assessment()
        self.assertEqual(known.grade, Grade.VERIFIED)
        partial = assessment(published=None)
        self.assertEqual(partial.grade, Grade.STRONG)

        def project(value: Assessment) -> dict[str, JsonValue]:
            result = value.release(CUTOFF, "a" * 64)
            assert result is not None
            return result

        self.assertEqual(project(partial)["use"], "supplement")
        self.assertNotIn("publication", str(project(partial)))
        self.assertIn("publication", partial.private_note())
        unknown = assessment(start=None)
        self.assertEqual(unknown.grade, Grade.PLAUSIBLE)
        self.assertEqual(project(unknown)["use"], "supplement")
        self.assertEqual(
            project(assessment(start=None, indispensable=True))["use"],
            "priority_review",
        )
        self.assertEqual(
            project(assessment(uncertainty="ambiguïté transitoire"))["wording"],
            "conditional",
        )
        self.assertEqual(
            assessment(conflict=True, uncertainty="Conflit de versions").grade,
            Grade.CONTESTED,
        )
        self.assertEqual(assessment(passage=None).grade, Grade.UNVERIFIED)
        self.assertEqual(
            assessment(open_end=False, end=date(2025, 1, 1)).grade,
            Grade.EXCLUDED,
        )

    def test_visibility_never_follows_from_confidence(self) -> None:
        for record in (
            assessment(available_at=None),
            assessment(access_proof=None),
            assessment(available_at=CUTOFF + timedelta(microseconds=1)),
            assessment(passage=None),
            assessment(start=date(2025, 1, 2)),
            assessment(published=date(2026, 1, 1)),
        ):
            self.assertIsNone(record.release(CUTOFF, "a" * 64))
        self.assertIsNone(assessment().release(CUTOFF, "f" * 64))
        self.assertIsNone(
            assessment().release(CUTOFF.replace(tzinfo=None), "a" * 64)
        )
        self.assertEqual(assessment(available_at=None).grade, Grade.VERIFIED)
        self.assertEqual(assessment(open_end=False).grade, Grade.STRONG)
        self.assertEqual(
            assessment(published=None, open_end=False).grade, Grade.PLAUSIBLE
        )
        self.assertIsNone(
            assessment(conflict=True, uncertainty="Deux sources").release(
                CUTOFF, "a" * 64
            )
        )


class RecoveryTest(unittest.IsolatedAsyncioTestCase):
    async def test_bound_chronology_and_publication(self) -> None:
        key = "LEGIARTI000000000123"
        creator = "JORFTEXT000000000234"
        provision = "JORFARTI000000000345"
        article: dict[str, JsonValue] = {
            "id": key,
            "texte": "Texte intégral du cas synthétique.",
            "articleVersions": [
                {"id": key, "dateDebut": "2020-01-01"},
                {"id": "other", "dateDebut": "2010-01-01"},
            ],
            "dateFin": "2999-01-01",
            "etat": "VIGUEUR",
            "lienModifications": [
                {
                    "linkOrientation": "source",
                    "linkType": "CREATION",
                    "textCid": creator,
                    "articleNum": "9",
                }
            ],
        }
        decree: dict[str, JsonValue] = {
            "cid": creator,
            "dateParution": "2019-12-30",
            "articles": [
                {
                    "id": provision,
                    "num": "9",
                    "content": "Article témoin. Texte intégral du cas synthétique.",
                }
            ],
        }
        calls: list[str] = []

        async def fetch(k: str) -> dict[str, JsonValue]:
            calls.append(k)
            data: dict[str, JsonValue] = (
                {"article": article} if k == key else decree
            )
            return {
                "operation": "consult",
                "provider": "legifrance",
                "id": k,
                "data": data,
                "sha256": hashlib.sha256(
                    json.dumps(
                        data, sort_keys=True, ensure_ascii=False
                    ).encode()
                ).hexdigest(),
            }

        seed = assessment(
            start=None,
            open_end=False,
            published=None,
            checks=(),
            passage=passage_digest("Texte intégral du cas synthétique."),
        )
        recovered = await recover(seed, fetch, Plan())
        self.assertEqual(calls, [key, creator])
        self.assertEqual(recovered.grade, Grade.VERIFIED)
        self.assertEqual(recovered.published, date(2019, 12, 30))
        self.assertIn(provision, recovered.private_note())
        self.assertIsNotNone(recovered.release(CUTOFF, seed.scope))
        self.assertIsNone(seed.start)
        original = decree["articles"]
        decree["articles"] = [
            {"id": provision, "num": "9", "content": "Remplacer un mot."}
        ]
        incomplete = await recover(seed, fetch)
        self.assertEqual(incomplete.grade, Grade.PLAUSIBLE)
        self.assertIsNotNone(incomplete.release(CUTOFF, seed.scope))
        self.assertIsNone(incomplete.published)
        decree["articles"] = original
        article["lienModifications"] = [
            {
                "linkOrientation": "cible",
                "linkType": "MODIFIE",
                "textCid": creator,
                "articleNum": "9",
            }
        ]
        self.assertEqual((await recover(seed, fetch)).grade, Grade.VERIFIED)
        wrong = await recover(
            seed, fetch, Plan(creator=creator, provision="JORFARTI000000000111")
        )
        self.assertEqual(wrong.grade, Grade.CONTESTED)
        self.assertIsNone(wrong.release(CUTOFF, seed.scope))
        article["nota"] = (
            "Une disposition transitoire précise la date d’entrée en vigueur."
        )
        pending = await recover(seed, fetch, Plan())
        self.assertEqual(pending.grade, Grade.PLAUSIBLE)
        self.assertNotEqual(pending.uncertainty, "none")
        article["dateDebut"] = "2021-01-01"
        conflicting = await recover(seed, fetch, Plan())
        self.assertEqual(conflicting.grade, Grade.CONTESTED)
        article["texte"] = "Autre rédaction."
        mismatch = await recover(seed, fetch, Plan())
        self.assertIsNone(mismatch.release(CUTOFF, seed.scope))

        async def offline(k: str) -> dict[str, JsonValue]:
            raise TimeoutError

        unavailable = await recover(seed, offline, Plan())
        self.assertEqual(unavailable.grade, Grade.UNVERIFIED)
        self.assertIsNone(unavailable.release(CUTOFF, seed.scope))

    async def test_unavailable_creator_never_erases_authenticated_version(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.tools import (
            Cabinet,
        )

        key = "LEGIARTI000000000123"
        creator = "JORFTEXT000000000987"
        text = "Rédaction témoin sous contrôle."
        calls: list[str] = []

        async def fetch(k: str) -> dict[str, JsonValue]:
            calls.append(k)
            if k != key:
                raise TimeoutError
            data: dict[str, JsonValue] = {
                "article": {
                    "id": key,
                    "texte": text,
                    "dateDebut": "2020-01-01",
                    "dateFin": "2999-01-01",
                    "etat": "VIGUEUR",
                    "lienModifications": [
                        {
                            "linkType": "CREATION",
                            "linkOrientation": "source",
                            "textCid": creator,
                            "articleNum": "2",
                        }
                    ],
                }
            }
            return dict(
                id=k,
                provider="legifrance",
                operation="consult",
                data=data,
                sha256=hashlib.sha256(
                    json.dumps(
                        data, sort_keys=True, ensure_ascii=False
                    ).encode()
                ).hexdigest(),
            )

        for essential in (True, False):
            seed = assessment(
                checks=(),
                start=None,
                published=None,
                open_end=False,
                passage=passage_digest(text),
                indispensable=essential,
            )
            calls.clear()
            record = await Cabinet.assess_statute(seed, fetch)
            self.assertEqual(calls, [key, creator])
            self.assertEqual(record.start, date(2020, 1, 1))
            self.assertEqual(record.grade, Grade.PLAUSIBLE)
            release = record.release(CUTOFF, seed.scope)
            assert release is not None
            self.assertEqual(
                release["use"], "priority_review" if essential else "supplement"
            )
            self.assertIn("unavailable", record.private_note())
            for field in ("available_at", "access_proof"):
                self.assertIsNone(
                    record.model_copy(update={field: None}).release(
                        CUTOFF, seed.scope
                    )
                )
            self.assertIsNone(
                record.model_copy(update={"on": date(2019, 12, 31)}).release(
                    CUTOFF, seed.scope
                )
            )
