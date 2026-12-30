"""Exercise the legal condition matrix against synthetic, scoped reports."""

import itertools
import unittest

from galadril_plugins.contentieux_administratif.litigation.conditions import (
    Condition,
    Exhibit,
    MissingEvidence,
    Source,
    route_checks,
)
from galadril_plugins.contentieux_administratif.litigation.synthesis import (
    synthesize,
)
from pydantic import ValidationError

_PRO = Source(
    identifier="TEST-001",
    version="2025-01-02",
    passage="pt 2",
    kind="judgment",
    verification="checked",
    scope="relevant",
    position="supports",
)
_CONTRA = Source(
    identifier="TEST-002",
    version="2025-01-03",
    passage="pt 7",
    kind="judgment",
    verification="checked",
    scope="decisive",
    position="opposes",
)
_FILE = Exhibit(index=2, page=3, passage="Comparatif des candidatures")
_GAP = MissingEvidence(
    item="Grille de sélection",
    relevance="Apprécier les critères appliqués",
    holder="Administration",
    diligence="Demande préalable restée sans réponse",
    inquiry="Solliciter la production contradictoire de la grille expurgée",
)


def _condition(**updates: object) -> Condition:
    return Condition.model_validate(
        {"id": "selection", "proposition": "Égalité de traitement", **updates}
    )


class AssessmentTest(unittest.TestCase):
    def test_decisive_exception_outweighs_repeats_in_every_order(self) -> None:
        favorable = _condition(sources=(_PRO,))
        contrary = _condition(sources=(_CONTRA,))
        for order in itertools.permutations(
            (
                ("a", favorable),
                ("b", favorable),
                ("c", favorable),
                ("d", contrary),
            )
        ):
            (finding,) = synthesize(order)
            self.assertEqual(finding.position, "opposes")
            self.assertEqual(finding.leading_sources, (_CONTRA,))
            self.assertEqual(set(finding.task_ids), {"a", "b", "c", "d"})
            self.assertEqual(len(finding.references), 2)
            self.assertTrue(finding.human_review_required)

    def test_unknown_evidence_cannot_become_ineffective_or_a_negative(
        self,
    ) -> None:
        (finding,) = synthesize((("a", _condition()),))
        self.assertIn("indéterminé", " ".join(finding.guidance))
        self.assertNotIn("inopérant", " ".join(finding.guidance))
        self.assertTrue(finding.reservations)

    def test_primary_tie_and_pending_exception_remain_open(self) -> None:
        contrary = _condition(sources=(_CONTRA,))
        for key, value in (
            ("position", "supports"),
            ("kind", "opinion"),
            ("verification", "pending"),
            ("scope", "unexamined"),
        ):
            with self.subTest(key=key):
                source = Source.model_validate(
                    {
                        **_CONTRA.model_dump(),
                        "position": "supports",
                        "identifier": "TEST-003",
                        key: value,
                    }
                )
                (finding,) = synthesize(
                    (("a", contrary), ("b", _condition(sources=(source,))))
                )
                if key == "position":
                    self.assertEqual(finding.position, "unresolved")
                    self.assertIn("opposées", finding.follow_up)
                else:
                    self.assertEqual(finding.position, "opposes")
                    if key == "verification":
                        self.assertIn("en attente", finding.follow_up)

    def test_mismatched_clauses_and_dates_do_not_cancel_each_other(
        self,
    ) -> None:
        first = _condition(sources=(_PRO,), on="2025-01-03")
        second = _condition(
            sources=(_CONTRA,), on="2025-04-04", proposition="Autre prémisse"
        )
        third = _condition(sources=(_PRO,), id="other")
        other, clause = synthesize((("a", first), ("b", second), ("b", third)))
        self.assertEqual(other.condition_id, "other")
        self.assertEqual(other.position, "supports")
        self.assertEqual(clause.position, "unresolved")
        self.assertIn("Dates", clause.follow_up)
        self.assertIn("Prémisses", clause.follow_up)

    def test_application_of_exclusive_version_end(self) -> None:
        statute = Source.model_validate(
            {
                **_CONTRA.model_dump(),
                "kind": "statute",
                "valid_until": "2026-01-01",
            }
        )
        for day, expected in (
            (None, "unresolved"),
            ("2025-01-02", "unresolved"),
            ("2025-01-03", "opposes"),
            ("2025-12-31", "opposes"),
            ("2026-01-01", "unresolved"),
        ):
            with self.subTest(day=day):
                (finding,) = synthesize(
                    (("a", _condition(sources=(statute,), on=day)),)
                )
                self.assertEqual(finding.position, expected)
                if expected == "unresolved":
                    self.assertIn("version", finding.follow_up)

    def test_privacy_safe_scope_and_invalid_locators(self) -> None:
        for field in ("support", "contrary"):
            condition = _condition(**{field: (_FILE,)})
            condition.check_scope((2, 4))
            with self.assertRaisesRegex(ValueError, "scope") as raised:
                condition.check_scope((1, 3))
            self.assertNotIn(_FILE.passage, str(raised.exception))
        for data in (
            {"index": -1},
            {"index": True},
            {"page": 0},
            {"page": "1"},
            {"passage": "  "},
            {"vault": "unavailable"},
        ):
            with self.assertRaises(ValidationError):
                Exhibit.model_validate({**_FILE.model_dump(), **data})
        for row in (
            {"identifier": " "},
            {"version": "01.01.2026"},
            {"version": "2025-02-29"},
            {"valid_until": "2026-01-02"},
            {"passage": " "},
            {"kind": "statute", "valid_until": "2024-01-01"},
        ):
            with self.assertRaises(ValidationError):
                Source.model_validate({**_PRO.model_dump(), **row})
        for row in (
            {"sources": (_PRO, _PRO)},
            {"evidence_status": "established"},
            {
                "evidence_status": "contradicted",
                "support": (_FILE,),
                "fact": "Poste ouvert",
            },
            {"on": "2025-02-29"},
            {"support": (_FILE,) * 9},
            {"id": "judgment/other"},
        ):
            with self.assertRaises(ValidationError):
                _condition(**row)

    def test_graded_evidence_and_preservation_of_contested_established_facts(
        self,
    ) -> None:
        for status, marker in (
            ("unsubstantiated", "Simple allégation"),
            ("plausible", "Hypothèse"),
            ("seriously_supported", "Indices sérieux"),
            ("corroborated", "convergents"),
            ("established", "fait établi"),
            ("contradicted", "preuve contraire"),
        ):
            item = _condition(
                fact="Poste vacant",
                support=(_FILE,)
                if status not in {"unsubstantiated", "contradicted"}
                else (),
                contrary=(_FILE,) if status == "contradicted" else (),
                evidence_status=status,
                adversarial_status="disputed",
            )
            (finding,) = synthesize((("a", item),))
            text = " ".join(finding.guidance)
            self.assertIn(marker, text)
            self.assertIn("contestation", text)
            self.assertNotIn("L. 911-", text)
            self.assertNotIn("silence", text)

    def test_serious_unanswered_claim_supports_targeted_inquiry_not_an_order(
        self,
    ) -> None:
        claim = _condition(
            fact="Poste vacant",
            evidence_status="seriously_supported",
            adversarial_status="not_disputed",
            support=(_FILE,),
            missing_evidence=(_GAP,),
        )
        (finding,) = synthesize((("a", claim),))
        text = " ".join(finding.guidance)
        for marker in (
            "silence ne suffit pas",
            "Administration",
            "grille expurgée",
        ):
            self.assertIn(marker, text)
        self.assertNotIn("L. 911-", text)
        self.assertIn("Preuves manquantes", finding.follow_up)

    def test_discrimination_requires_its_own_regime(self) -> None:
        for regime, marker in (
            ("discrimination", "justifications objectives"),
            ("special", "texte spécial"),
            ("ordinary", "silence"),
        ):
            item = _condition(
                fact="Disparité de traitement",
                proof_regime=regime,
                evidence_status="seriously_supported",
                adversarial_status="not_disputed",
                support=(_FILE,),
            )
            (finding,) = synthesize((("a", item),))
            self.assertIn(marker, " ".join(finding.guidance))
            self.assertEqual(
                "Perreux" in " ".join(finding.guidance),
                regime == "discrimination",
            )

    def test_execution_turns_on_necessary_effects_not_evidence_strength(
        self,
    ) -> None:
        direct = {
            "priority": "principal",
            "consequence": "specific_measure",
            "residual_discretion": False,
            "reason": "Compétence liée",
        }
        reconsider = {
            "priority": "subsidiary",
            "consequence": "new_decision",
            "residual_discretion": True,
            "reason": "Critères à réexaminer",
        }
        for residual in (True, None):
            with self.assertRaisesRegex(ValidationError, "residual discretion"):
                _condition(
                    relief=({**direct, "residual_discretion": residual},)
                )
        with self.assertRaisesRegex(ValidationError, "Ambiguous"):
            _condition(relief=(direct, direct))
        (reexam,) = synthesize((("a", _condition(relief=(reconsider,))),))
        text = " ".join(reexam.guidance)
        self.assertNotIn("L. 911-1", text)
        self.assertIn("réexamen", text)
        (both,) = synthesize((("a", _condition(relief=(reconsider, direct))),))
        text = " ".join(both.guidance)
        self.assertLess(text.index("L. 911-1"), text.index("L. 911-2"))
        (open_effect,) = synthesize(
            (
                (
                    "a",
                    _condition(
                        relief=({**reconsider, "consequence": "undetermined"},)
                    ),
                ),
            )
        )
        self.assertIn("Ne pas ajouter", " ".join(open_effect.guidance))

    def test_obstacles_are_distinct_and_not_lost_on_replay(self) -> None:
        for field, obstacle, marker in (
            ("admissibility", "late", "tardiveté"),
            ("admissibility", "inadmissible", "irrecevabilité"),
            ("operability", "ineffective", "inopérant"),
            ("incidence", "none", "sans incidence"),
            ("merits", "unfounded", "non fondé"),
        ):
            item = _condition(
                **{field: obstacle},
                legal_status="disputed",
                objection="Vérifier la date",
                relief=(
                    {
                        "priority": "principal",
                        "consequence": "new_decision",
                        "reason": "Réexamen",
                    },
                ),
            )
            (finding,) = synthesize((("a", item),))
            self.assertEqual(synthesize((("a", item), ("a", item))), (finding,))
            self.assertIn(marker, " ".join(finding.guidance))
            self.assertNotIn("L. 911-", " ".join(finding.guidance))
            self.assertIn("Objection", finding.follow_up)
            self.assertIn("Interprétation", finding.follow_up)

    def test_distinct_summary_proceedings_have_distinct_guardrails(
        self,
    ) -> None:
        for route, expected, excluded in (
            ("refere_suspension", "Doute sérieux", "Illégalité manifeste"),
            ("refere_liberte", "quarante-huit heures", "Doute sérieux"),
            ("refere_mesures_utiles", "absence d’obstacle", "Doute sérieux"),
            ("refere_constat", "seuls faits", "Urgence"),
            ("refere_expertise", "technique contradictoire", "Urgence"),
            ("refere_provision", "non sérieusement contestable", "Urgence"),
            ("rep", "annulation", "réformation"),
            ("plein_contentieux", "réformation", "Doute sérieux"),
            ("appel", "Effet dévolutif", "quarante-huit heures"),
            ("cassation", "dénaturation", "Effet dévolutif"),
        ):
            checks = " ".join(route_checks(route))
            self.assertIn(expected, checks)
            self.assertNotIn(excluded, checks)
        with self.assertRaisesRegex(ValueError, "Unknown procedural route"):
            route_checks("refere_unknown")

    def test_dissent_by_axis_preserves_both_original_records(self) -> None:
        a = _condition(operability="ineffective", incidence="possible")
        b = _condition(operability="operative", incidence="none")
        (finding,) = synthesize((("a", a), ("b", b)))
        self.assertEqual(finding.task_ids, ("a", "b"))
        self.assertIn("opérance", finding.follow_up)
        self.assertIn("incidence", finding.follow_up)


if __name__ == "__main__":
    unittest.main()
