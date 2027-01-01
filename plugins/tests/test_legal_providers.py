"""Exercise the MCP legal provider's public-evidence boundaries."""

import asyncio
import os
import unittest
from datetime import date
from unittest.mock import patch

import httpx
from galadril_plugins.contentieux_administratif.research.legal import (
    NormRead,
)
from galadril_plugins.contentieux_administratif.research.librejustice import (
    read_norm,
    read_public,
    search_librejustice,
    shortlist,
)
from galadril_plugins.contentieux_administratif.research.piste_references import (
    Citation,
    verify_reference,
)
from pydantic import JsonValue


class LegalProviderTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "LIBREJUSTICE_API_KEY": "fixture",
                    "LIBREJUSTICE_API_KEY_FILE": "",
                },
            )
        )

    async def test_norm_resolution_preserves_public_route_and_reference_date(
        self,
    ) -> None:
        observed: list[str] = []

        def provider(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, "librejustice.fr")
            self.assertEqual(request.headers["authorization"], "Bearer fixture")
            self.assertEqual(request.url.params["as_of"], "2024-02-29")
            observed.append(request.url.path)
            return httpx.Response(
                200, json={"url": "/norm/fr/legifrance/LEGIARTI000000000001"}
            )

        as_of = date(2024, 2, 29)
        cases = (
            (
                NormRead(
                    url="https://librejustice.fr/norm/fr/example/47",
                    as_of=as_of,
                ),
                ["/api/norm/fr/example/47"],
            ),
            (
                NormRead(code="code-civil", article="47", as_of=as_of),
                ["/api/norm/code-civil/47"],
            ),
            (
                NormRead(text_id="BOI-BIC-PROV-50", article="130", as_of=as_of),
                ["/api/norm/BOI-BIC-PROV-50/130"],
            ),
            (
                NormRead(
                    text_id="https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000000000001",
                    article="47",
                    as_of=as_of,
                ),
                [
                    "/api/article/LEGIARTI000000000001",
                    "/api/norm/fr/legifrance/LEGIARTI000000000001/47",
                ],
            ),
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(provider)
        ) as http:
            for request, paths in cases:
                with self.subTest(paths=paths):
                    observed.clear()
                    await read_norm(http, request)
                    self.assertEqual(observed, paths)

            for invalid in (
                NormRead(text_id="https://other.example/LEGIARTI000000000001"),
                NormRead(text_id="unsupported-id"),
            ):
                with (
                    self.subTest(invalid=invalid),
                    self.assertRaises(ValueError),
                ):
                    observed.clear()
                    await read_norm(http, invalid)
                self.assertEqual(observed, [])

    async def test_article_redirect_is_limited_to_canonical_same_origin_route(
        self,
    ) -> None:
        observed: list[str] = []
        article = "/api/article/LEGIARTI000000000001"
        norm = "/api/norm/fr/legifrance/LEGIARTI000000000001"

        for location, paths, expected in (
            (norm, [article, norm], {"version": "canonical"}),
            (
                "https://other.example" + norm,
                [article],
                {
                    "status": "unavailable",
                    "reason": "redirect",
                    "stage": "request",
                    "http_status": 308,
                },
            ),
        ):

            def provider(
                request: httpx.Request, redirect: str = location
            ) -> httpx.Response:
                self.assertEqual(request.url.host, "librejustice.fr")
                observed.append(request.url.path)
                if request.url.path == article:
                    return httpx.Response(308, headers={"Location": redirect})
                return httpx.Response(200, json={"version": "canonical"})

            with self.subTest(location=location):
                observed.clear()
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(provider)
                ) as http:
                    self.assertEqual(
                        await read_public(
                            http, article, [], operation="get_norm"
                        ),
                        expected,
                    )
                self.assertEqual(observed, paths)

    async def test_provider_rejection_and_cancellation_remain_distinct(
        self,
    ) -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda request: httpx.Response(429))
        ) as http:
            self.assertEqual(
                await read_public(
                    http, "/api/search", [], operation="search_decisions"
                ),
                {"status": "rate_limited"},
            )

        entered = asyncio.Event()
        blocked = asyncio.Event()

        async def unresponsive_provider(
            request: httpx.Request,
        ) -> httpx.Response:
            entered.set()
            await blocked.wait()
            return httpx.Response(200, json={})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(unresponsive_provider)
        ) as http:
            request = asyncio.create_task(
                read_public(
                    http, "/api/search", [], operation="search_decisions"
                )
            )
            try:
                await asyncio.wait_for(entered.wait(), timeout=5)
            finally:
                request.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await request

    async def test_malformed_hit_does_not_hide_bounded_public_evidence(
        self,
    ) -> None:
        def provider(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.path, "/api/search")
            return httpx.Response(
                200,
                json={
                    "hits": [
                        None,
                        {"title": "Invalid type", "url": 7},
                        {
                            "title": "Foreign source",
                            "url": "https://other.example/results",
                        },
                        {"title": "Malformed source", "url": "https://["},
                        {
                            "title": "T" * 600,
                            "url": "/decision/ce/example",
                            "snippet": "S" * 1300,
                            "docket_numbers": ["X" * 150, 7],
                            "official_url": "https://www.legifrance.gouv.fr/ceta/id/CETATEXT000000000001",
                            "summary": "Generated text is not retained",
                        },
                        {
                            "title": "Valid source with malformed optional link",
                            "url": "https://librejustice.fr/decision/ce/next",
                            "official_url": "https://[",
                        },
                    ]
                },
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(provider)
        ) as http:
            self.assertEqual(
                await search_librejustice(
                    http, "public question", "CETAT", None, 1
                ),
                [
                    {
                        "title": "T" * 512,
                        "url": "https://librejustice.fr/decision/ce/example",
                        "snippet": "S" * 1200,
                        "docket_numbers": ["X" * 128],
                        "official_url": "https://www.legifrance.gouv.fr/ceta/id/CETATEXT000000000001",
                        "legifrance_id": "CETATEXT000000000001",
                    },
                    {
                        "title": "Valid source with malformed optional link",
                        "url": "https://librejustice.fr/decision/ce/next",
                    },
                ],
            )

    def test_boolean_dates_cannot_verify_an_official_citation(self) -> None:
        citation = Citation(
            provider="judilibre",
            identifier="fixture-decision",
            number="1",
            court="Cour de cassation",
            date=date(1970, 1, 1),
            passage="Literal evidence.",
        )
        for timestamp, verified in ((0, True), (False, False), (True, False)):
            record: dict[str, JsonValue] = {
                "provider": citation.provider,
                "operation": "consult",
                "id": citation.identifier,
                "data": {
                    "id": citation.identifier,
                    "number": citation.number,
                    "jurisdiction": citation.court,
                    "decision_date": timestamp,
                    "text": citation.passage,
                },
            }
            with self.subTest(timestamp=timestamp):
                verification = verify_reference(citation, record)
                self.assertIs(verification["identity_verified"], verified)
                self.assertIs(verification["passage_verified"], verified)

    def test_shortlist_reports_only_cross_provider_official_ids(self) -> None:
        shared = "CETATEXT000000000001"
        libre_only = "CETATEXT000000000002"
        first: dict[str, JsonValue] = {"id": libre_only, "title": "First lead"}
        next_ranked: dict[str, JsonValue] = {
            "url": "https://librejustice.fr/decision/ce/next",
        }
        seen: set[str] = set()
        official: dict[str, JsonValue] = {"titles": [{"id": shared}]}
        self.assertEqual(shortlist([official], seen), [official])

        duplicates: list[str] = []
        hits: list[JsonValue] = [
            {"id": shared},
            first,
            None,
            {"id": libre_only, "title": "Repeated lead"},
            {"id": shared, "title": "Repeated overlap"},
            next_ranked,
            next_ranked,
        ]
        self.assertEqual(
            shortlist(hits, seen, overlap=duplicates), [first, next_ranked]
        )
        self.assertEqual(duplicates, [shared])


class DiagnosticTest(unittest.IsolatedAsyncioTestCase):
    async def test_preserve_official_tribunal_leads_without_admitting_them(
        self,
    ) -> None:
        official = "https://opendata.justice-administrative.fr/recherche/shareFile/TA75/DTA_1234567_20201001"

        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "title": "Tribunal",
                            "url": "/decision/test",
                            "official_url": official,
                        },
                        {
                            "title": "Autre",
                            "url": "/decision/other",
                            "official_url": official + "?key=private",
                        },
                    ]
                },
            )

        with patch.dict(
            os.environ,
            {
                "LIBREJUSTICE_API_KEY": "fixture",
                "LIBREJUSTICE_API_KEY_FILE": "",
            },
        ):
            async with httpx.AsyncClient(
                transport=httpx.MockTransport(handler)
            ) as http:
                hits = await search_librejustice(
                    http, "juridiction", "CETAT", None, 1
                )
                if hits is None:
                    self.fail("missing results")
                self.assertEqual(hits[0].get("official_url"), official)
                self.assertNotIn("legifrance_id", hits[0])
                self.assertNotIn("official_url", hits[1])

    async def test_unavailable_reports_closed_reasons_without_payloads(
        self,
    ) -> None:
        for code, expected in (
            (401, "authentication"),
            (403, "access_denied"),
            (503, "upstream"),
            (504, "timeout"),
            (502, "upstream"),
            (200, "invalid_response"),
            (308, "redirect"),
            (0, "connection"),
            (-1, "read_timeout"),
        ):

            def provider(
                request: httpx.Request, status: int = code
            ) -> httpx.Response:
                if status == 0:
                    raise httpx.ConnectError("sensitive")
                if status == -1:
                    raise httpx.ReadTimeout("sensitive")
                return httpx.Response(status, content=b"sensitive")

            with (
                self.subTest(status=code),
                patch.dict(
                    os.environ,
                    {
                        "LIBREJUSTICE_API_KEY": "fixture",
                        "LIBREJUSTICE_API_KEY_FILE": "",
                    },
                ),
            ):
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(provider)
                ) as http:
                    result = await read_public(
                        http,
                        "/api/search",
                        [("query", "sensitive")],
                        operation="search_decisions",
                    )
                    self.assertEqual(
                        result,
                        {
                            "status": "unavailable",
                            "reason": expected,
                            "stage": "decode" if code == 200 else "request",
                            "http_status": code if code > 0 else None,
                        },
                    )
        with patch.dict(os.environ, {}, clear=True):
            async with httpx.AsyncClient(
                transport=httpx.MockTransport(provider)
            ) as http:
                self.assertEqual(
                    (
                        await read_public(
                            http,
                            "/api/search",
                            [],
                            operation="search_decisions",
                        )
                    ).get("reason"),
                    "missing_credentials",
                )


if __name__ == "__main__":
    unittest.main()
