"""Registry leads require a single active, public head office of the requested kind."""

import hashlib
import unittest
from datetime import datetime

import httpx
from galadril_plugins.contentieux_administratif.research.registry import (
    RegistryQuery,
    registered_office,
)
from pydantic import JsonValue, ValidationError


def _entity() -> dict[str, JsonValue]:
    return {
        "siren": "213105554",
        "nature_juridique": "7210",
        "nom_raison_sociale": "COMMUNE DE TOULOUSE",
        "etat_administratif": "A",
        "statut_diffusion": "O",
        "dirigeants": [{"nom": "SECRET"}],
        "matching_etablissements": [{"adresse": "SECONDARY"}],
        "siege": {
            "siret": "21310555400017",
            "est_siege": True,
            "statut_diffusion_etablissement": "O",
            "etat_administratif": "A",
            "adresse": "1 PLACE DU CAPITOLE 31000 TOULOUSE",
            "code_postal": "31000",
            "libelle_commune": "TOULOUSE",
            "libelle_voie": "DU CAPITOLE",
        },
    }


class RegistryTests(unittest.IsolatedAsyncioTestCase):
    def test_only_exact_siren_and_closed_public_parameters(self) -> None:
        for bad in (
            "21310555400017",
            "213105553",
            "000000000",
            "213105554&x",
            "１２３４５６７８９",
            "Client",
        ):
            with self.assertRaises(ValidationError):
                RegistryQuery(siren=bad, kind="private")
        with self.assertRaises(ValidationError):
            RegistryQuery.model_validate(
                {"kind": "private", "siren": "213105554", "name": "Secret"}
            )
        with self.assertRaises(ValidationError):
            RegistryQuery.model_validate(
                {"kind": "natural_person", "siren": "213105554"}
            )

    async def lookup(
        self, response: httpx.Response, kind: str = "municipality"
    ) -> dict[str, JsonValue]:
        seen: list[str] = []

        def serve(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.method, "GET")
            self.assertEqual(
                request.url.host, "recherche-entreprises.api.gouv.fr"
            )
            self.assertEqual(
                dict(request.url.params),
                {
                    "q": "213105554",
                    "minimal": "true",
                    "include": "siege",
                    "per_page": "2",
                },
            )
            for header in ("authorization", "cookie", "x-secret"):
                self.assertNotIn(header, request.headers)
            seen.append(str(request.url))
            return response

        query = RegistryQuery.model_validate(
            {"kind": kind, "siren": "213105554"}
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(serve),
            headers={"Authorization": "SECRET", "X-Secret": "SECRET"},
            cookies={"token": "SECRET"},
            follow_redirects=True,
        ) as client:
            result = await registered_office(client, query)
        self.assertEqual(len(seen), 1)
        self.assertNotIn("SECRET", str(result))
        self.assertNotIn("SECONDARY", str(result))
        return result

    async def test_exact_legal_categories_and_provenance(self) -> None:
        for category, kind, seat in (
            ("7210", "municipality", "administrative"),
            ("7113", "administration", "administrative"),
            ("7389", "public_body", "administrative"),
            ("4110", "public_body", "administrative"),
            ("5710", "private", "registered"),
            ("9220", "private", "registered"),
        ):
            row = _entity() | {"nature_juridique": category}
            response = httpx.Response(
                200, json={"total_results": 1, "results": [row]}
            )
            result = await self.lookup(response, kind)
            self.assertEqual(result["status"], "review")
            self.assertEqual(result["address_status"], "candidate")
            self.assertEqual(result["legal_category"], category)
            self.assertEqual(result["address_kind"], seat)
            self.assertEqual(result["siren"], "213105554")
            self.assertEqual(result["siret"], "21310555400017")
            self.assertEqual(
                result["postal_address"], "1 PLACE DU CAPITOLE 31000 TOULOUSE"
            )
            self.assertEqual(result["source"], str(response.request.url))
            self.assertEqual(
                result["directory_sha256"],
                hashlib.sha256(response.content).hexdigest(),
            )
            self.assertIsNotNone(
                datetime.fromisoformat(str(result["consulted"])).tzinfo
            )

    async def test_unresolved_identity_never_exposes_an_address(self) -> None:
        row = _entity()
        for change in (
            {"siren": "356000000"},
            {"siren_conserve": "356000000"},
            {"nature_juridique": "1000"},
            {"nature_juridique": "5710"},
            {"statut_diffusion": "P"},
            {"etat_administratif": "C"},
            {"nom_raison_sociale": None},
            {"siege": None},
        ):
            result = await self.lookup(
                httpx.Response(
                    200, json={"total_results": 1, "results": [row | change]}
                )
            )
            self.assertEqual(result["status"], "unresolved")
            self.assertNotIn("postal_address", result)
            self.assertNotIn("name", result)
        for code in ("1000", "2110", "9210", "7389", "0000"):
            result = await self.lookup(
                httpx.Response(
                    200,
                    json={
                        "total_results": 1,
                        "results": [row | {"nature_juridique": code}],
                    },
                ),
                "private",
            )
            self.assertNotIn("postal_address", result)

    async def test_secondary_hidden_closed_incomplete_or_inconsistent(
        self,
    ) -> None:
        row = _entity()
        office = row["siege"]
        if not isinstance(office, dict):
            self.fail("Invalid fixture")
        for change in (
            {"est_siege": False},
            {"siret": "35600000000048"},
            {"siret": "21310555400018"},
            {"statut_diffusion_etablissement": "P"},
            {"etat_administratif": "F"},
            {"adresse": "31000 TOULOUSE"},
            {"code_postal": "31001"},
            {"libelle_commune": "Paris"},
            {"adresse": "SECRET\n1 PLACE DU CAPITOLE 31000 TOULOUSE"},
        ):
            result = await self.lookup(
                httpx.Response(
                    200,
                    json={
                        "total_results": 1,
                        "results": [row | {"siege": office | change}],
                    },
                )
            )
            self.assertNotIn("postal_address", result)

    async def test_no_arbitrary_first_result_or_redirect(self) -> None:
        row = _entity()
        for response in (
            httpx.Response(200, json={"total_results": 0, "results": []}),
            httpx.Response(200, json={"total_results": 2, "results": [row]}),
            httpx.Response(
                200, json={"total_results": 1, "results": [row, row]}
            ),
            httpx.Response(200, content=b"SECRET" * 50000),
            httpx.Response(200, content=b"bad"),
            httpx.Response(301, headers={"Location": "https://example.org/"}),
            httpx.Response(429),
            httpx.Response(503),
        ):
            result = await self.lookup(response)
            self.assertEqual(result["status"], "unresolved")
            self.assertNotIn("postal_address", result)


if __name__ == "__main__":
    unittest.main()
