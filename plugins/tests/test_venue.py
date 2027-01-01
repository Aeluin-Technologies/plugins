"""Check the venue proposal independently of any case or directory ranking."""

import json
import unittest
from itertools import permutations

from galadril_plugins.contentieux_administratif.litigation.venue import (
    Orientation,
    venue,
    venue_review,
)


class VenueTest(unittest.TestCase):
    def test_rep_against_local_authority_uses_legal_seat(self) -> None:
        for entries in permutations(
            ("ta:Nîmes", "ta:Montpellier", "ta:Toulouse", "tj:Toulouse")
        ):
            query = Orientation(
                rule="seat",
                municipality="13055",
                location="31555",
                candidates=entries,
                exceptions_checked=True,
            )
            result = venue_review(query)
            self.assertEqual(
                result["court"], "Tribunal administratif de Toulouse"
            )
            self.assertEqual(result["order"], "administratif")
            self.assertIn("R. 312-1", str(result["basis"]))
            self.assertIn("R. 221-3", str(result["basis"]))
            self.assertIn("R. 312-19", str(result["exceptions_examined"]))
            self.assertIn(
                "https://www.legifrance.gouv.fr/", str(result["sources"])
            )
            self.assertTrue(result["human_review_required"])
            self.assertEqual(result["certainty"], "conditional")
            self.assertEqual(venue(query)[0], result["court"])

    def test_directory_conflict_and_unchecked_exceptions_are_visible(
        self,
    ) -> None:
        for options in (
            {"candidates": ["ta:Nîmes", "caa:Toulouse"]},
            {"conflicting_rules": True},
            {"location": "99999"},
            {"location": "31000"},
        ):
            result = venue_review(
                Orientation.model_validate_json(
                    json.dumps({"rule": "seat", "location": "31555", **options})
                )
            )
            self.assertNotIn("court", result)
            self.assertEqual(result["status"], "unresolved")
            self.assertTrue(result["checks_pending"])
        pending = venue_review(Orientation(rule="seat", location="31555"))
        self.assertEqual(pending["exceptions_examined"], [])
        self.assertTrue(pending["checks_pending"])
        self.assertEqual(pending["certainty"], "tentative")
        with self.assertRaises(ValueError):
            Orientation(rule="seat", municipality="31555")
        self.assertNotIn(
            "court", venue_review(Orientation(rule="unknown", location="31555"))
        )

    def test_jurisdiction_precedes_territory(self) -> None:
        for rule, court, article in (
            (
                "naturalisation_art45",
                "Tribunal administratif de Nantes",
                "R. 312-18",
            ),
            ("consular_visa", "Tribunal administratif de Nantes", "R. 312-18"),
            ("fps", "Tribunal du stationnement payant", "L. 2333-87-2"),
            ("parking_fine", None, "521"),
            ("nationality_status", None, "29"),
        ):
            with self.subTest(rule=rule):
                query = Orientation.model_validate(
                    {
                        "rule": rule,
                        "location": "31555",
                        "candidates": ("ta:Toulouse",),
                    }
                )
                result = venue_review(query)
                self.assertEqual(result.get("court"), court)
                self.assertEqual(
                    result["order"], "administratif" if court else "judiciaire"
                )
                self.assertIn(article, str(result["basis"]))
                self.assertTrue(result["sources"])

    def test_territorial_exceptions_are_bound_to_the_legal_connecting_fact(
        self,
    ) -> None:
        for rule, article in (
            ("veteran_status", "6"),
            ("property", "7"),
            ("individual_police", "8"),
            ("assembly_election", "9"),
            ("professional_activity", "10"),
            ("contract_execution", "11"),
            ("public_service_transfer", "12"),
            ("local_pension", "13"),
            ("damage_event", "14"),
            ("oniam_l1221_14", "14-1"),
            ("nuclear_tests", "14-2"),
            ("body_operation", "15"),
            ("labour_l8253_1", "16"),
            ("local_fiscal_levy", "17"),
        ):
            with self.subTest(rule=rule):
                query = Orientation.model_validate(
                    {"rule": rule, "municipality": "31555", "location": "13055"}
                )
                result = venue_review(query)
                self.assertEqual(
                    result["court"], "Tribunal administratif de Marseille"
                )
                self.assertIn("R. 312-" + article, str(result["basis"]))
                self.assertIn(
                    "R. 312-" + article, str(result["exceptions_examined"])
                )
                self.assertTrue(result["connecting_fact"])

    def test_residual_venue_is_never_an_unknown_default(self) -> None:
        self.assertNotIn("court", venue_review(Orientation(rule="residual")))
        self.assertEqual(
            venue(Orientation(rule="residual", exceptions_checked=True))[0],
            "Tribunal administratif de Paris",
        )

    def test_airport_footprint_exception_requires_explicit_evidence(
        self,
    ) -> None:
        self.assertEqual(
            venue(Orientation(rule="property", location="91477"))[0],
            "Tribunal administratif de Versailles",
        )
        self.assertEqual(
            venue(
                Orientation(rule="property", location="91477", airport="orly")
            )[0],
            "Tribunal administratif de Melun",
        )
        self.assertEqual(
            venue(
                Orientation(rule="property", location="95527", airport="cdg")
            )[0],
            "Tribunal administratif de Montreuil",
        )
        self.assertIsNone(
            venue(
                Orientation(rule="property", location="31555", airport="orly")
            )[0]
        )


if __name__ == "__main__":
    unittest.main()
