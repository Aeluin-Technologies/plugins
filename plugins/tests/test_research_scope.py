"""Qualify administrative workflow evidence and research against SDK ports."""

import hashlib
import json
import os
import unittest
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from unittest.mock import patch

import httpx
from galadril_plugin_sdk.scribe import (
    Dependencies,
    Question,
    TaskGraph,
    TaskResult,
    TaskSpec,
)
from galadril_plugins.contentieux_administratif.litigation.instruction import (
    Decomposition,
    Ground,
    instruct,
)
from galadril_plugins.contentieux_administratif.research import (
    piste_tools,
)
from galadril_plugins.contentieux_administratif.research.piste_references import (
    official_version,
)
from pydantic import JsonValue, TypeAdapter
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage


class Workflow:
    """Record host-visible task scopes without sharing any service implementation."""

    def __init__(self) -> None:
        self.results: dict[str, TaskResult] = {}
        self.waiting: dict[str, float] = {}
        self.specs: list[TaskSpec] = []

    async def run(self, spec: TaskSpec) -> TaskResult:
        """Provide deterministic task receipts for the decomposition and review."""
        self.specs.append(spec)
        if spec.id.endswith("-decomposition"):
            ground = Ground(
                id="m0",
                question="Question",
                cause="legalite_externe",
                branches=("procedure",),
                passages=("Original",),
            )
            content = Decomposition(grounds=(ground,)).model_dump_json()
        elif spec.role in {"question", "objections"}:
            content = json.dumps(
                {
                    "question_id": "m0",
                    "revision": "initial",
                    "analysis": "Verified exhibit"
                    if spec.evidence
                    else "Unresolved",
                    "conditions": [{"id": "c1", "proposition": "procedure"}],
                    "requested_evidence": [] if spec.evidence else [0],
                    "access_reason": "Check date",
                }
            )
        elif spec.role == "relecture":
            content = json.dumps(
                {
                    "draft_id": spec.input_ids[0],
                    "observations": [],
                    "pdf": "unavailable",
                    "relief_complete": True,
                    "relief": [],
                    "checks": [
                        "sources",
                        "evidence",
                        "procedure",
                        "reasoning",
                        "relief",
                        "privacy",
                    ],
                }
            )
        else:
            content = "Independent draft"
        result = TaskResult(
            id=spec.id, content=content, output_kind=spec.output_kind
        )
        self.results[spec.id] = result
        return result

    async def run_many(
        self, specs: tuple[TaskSpec, ...]
    ) -> tuple[TaskResult, ...]:
        return tuple([await self.run(spec) for spec in specs])

    async def investigate(
        self,
        questions: tuple[Question, ...],
        workers: dict[str, tuple[str, ...]],
        *,
        coordinator_calls: int = 0,
    ) -> tuple[TaskResult, ...]:
        raise AssertionError("Unexpected investigation")


@dataclass
class Session:
    client: httpx.AsyncClient
    progress: Callable[[str], Awaitable[None]] | None
    tools_url: str = "https://gateway.example/tools"
    capability: str = "fixture"
    provider_delay: int | None = None
    tasks: TaskGraph | None = None


def consultation(
    key: str, fields: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Bind the simulated authority's bytes to the requested document."""
    data: dict[str, JsonValue] = {
        "article" if key.startswith("LEGIARTI") else "text": {
            "id": key,
            **fields,
        }
    }
    return {
        "provider": "legifrance",
        "operation": "consult",
        "id": key,
        "data": data,
        "sha256": hashlib.sha256(
            json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest(),
    }


class ResearchScope(unittest.IsolatedAsyncioTestCase):
    async def test_archive_dispatch_and_receipt_boundaries(self) -> None:
        source = "https://opendata.justice-administrative.fr/recherche/shareFile/TA75/DTA_2300123_20230418"
        hit: dict[str, JsonValue] = {
            "official_url": source,
            "date": "2023-04-18",
            "docket_numbers": ["2300123"],
        }
        forged: dict[str, JsonValue] = {
            "official_version": {"identifier": "fake"},
            "source_sha256": "a" * 64,
        }
        verified: dict[str, JsonValue] = {
            **forged,
            "identity_verified": True,
            "passage_verified": True,
            "applicability_verified": False,
        }
        responses: list[dict[str, JsonValue]] = [
            {"hits": [hit]},
            {**hit, "date": "2024-01-01"},
            hit,
            {
                "status": "unavailable",
                "reason": "not_found",
                "stage": "request",
            },
            verified,
            {**verified, "passage_verified": False},
        ]
        async with httpx.AsyncClient() as client:
            ctx = RunContext[Dependencies](
                deps=Session(client, None), model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)

            async def invoke(name: str, **args: object) -> dict[str, JsonValue]:
                return TypeAdapter(dict[str, JsonValue]).validate_python(
                    await tools.call_tool(name, args, ctx, available[name])
                )

            from galadril_plugins.contentieux_administratif.research.legal import (
                DecisionSearch,
            )

            with patch.object(
                piste_tools, "delegated_call", side_effect=responses
            ) as provider:
                await invoke(
                    "search_decisions", request=DecisionSearch(query="mesures")
                )
                self.assertEqual(provider.await_count, 1)
                result = await invoke("get_decision", url="/decision/test")
                self.assertEqual(result["identity_status"], "mismatch")
                self.assertEqual(provider.await_count, 2)
                result = await invoke("get_decision", url="/decision/test")
                self.assertEqual(result["identity_status"], "interrupted")
                self.assertNotIn("official_version", result)
                for match in (True, False):
                    checked = await invoke(
                        "verify_official_citation",
                        provider="justice_administrative",
                        identifier="TA75-DTA-2300123-20230418",
                        court="Tribunal Administratif de Paris",
                        number="2300123",
                        decision_date=date(2023, 4, 18),
                        passage="Passage",
                    )
                    self.assertEqual("source_sha256" in checked, match)
                    self.assertNotIn("official_version", checked)

    async def test_refinements_and_independent_review_preserve_source_scope(
        self,
    ) -> None:
        graph = Workflow()
        for source, review in (("", ()), ("Original", (1,))):
            with self.assertRaises(ValueError):
                await instruct(graph, source, (), review)
        self.assertFalse(graph.specs)
        with self.assertRaisesRegex(ValueError, "Unauthorized exhibit request"):
            await instruct(graph, "Original", (), ())
        self.assertFalse(any(spec.evidence for spec in graph.specs))
        authorized = Workflow()
        result = await instruct(authorized, "Original", (0,), ())
        self.assertEqual(result["status"], "human_validation_required")
        owners = [s for s in authorized.specs if s.role == "question"]
        self.assertTrue(owners)
        for spec in owners:
            self.assertIn("fondements décisifs", spec.prompt)
        reviewers = [s for s in authorized.specs if s.sealed]
        self.assertEqual([s.evidence for s in reviewers], [()] * 3)
        self.assertEqual(len({s.input_ids for s in reviewers}), 1)
        research = [
            s for s in authorized.specs if s.role in {"question", "objections"}
        ]
        self.assertCountEqual(
            [s.evidence for s in research], [()] * 2 + [(0,)] * 2
        )

    def test_dated_directory_link_binds_all_three_dates(self) -> None:
        from galadril_plugins.contentieux_administratif.research.legal import (
            NormRead,
        )
        from galadril_plugins.contentieux_administratif.research.piste_references import (
            ArticleReference,
        )

        identity = "LEGIARTI000000000123"
        link = "https://www.legifrance.gouv.fr/codes/article_lc/" + identity
        day = date(2024, 2, 29)
        other = date(2024, 3, 1)
        for root in (
            "https://librejustice.fr/norm/fr/code-exemple/r101",
            "/norm/fr/legifrance/" + identity,
        ):
            for suffix, requested, official, expected in (
                ("/2024-02-29", day, "/2024-02-29", True),
                ("/2024-02-29/", None, "", True),
                ("/2024-02-29", None, "/2024-03-01", False),
                ("/2024-02-29", other, "", False),
                ("/2024-02-29", day, "/2024-03-01", False),
                ("/2024-02-29", other, "/2024-03-01", False),
                ("/2023-02-29", None, "", False),
                ("/2024-02-29/extra", day, "", False),
                ("/2024-02-29?date=2025", day, "", False),
            ):
                with self.subTest(
                    root=root,
                    suffix=suffix,
                    requested=requested,
                    official=official,
                ):
                    reference = ArticleReference.parse(
                        {"source_url": link + official, "number": "R101"},
                        NormRead(url=root + suffix, as_of=requested),
                    )
                    if expected:
                        assert reference is not None
                        self.assertEqual(
                            (reference.day, reference.identifier),
                            (day, identity),
                        )
                    else:
                        self.assertIsNone(reference)

    def test_explicit_norm_paths_pin_the_parent_or_exact_article(self) -> None:
        from galadril_plugins.contentieux_administratif.research.legal import (
            NormRead,
        )
        from galadril_plugins.contentieux_administratif.research.piste_references import (
            ArticleReference,
        )

        key = "LEGIARTI000000000123"
        parent = "LEGITEXT000000000670"
        slug = "/norm/fr/code-exemple/r101"
        lead: dict[str, JsonValue] = {
            "source_url": "https://www.legifrance.gouv.fr/codes/article_lc/"
            + key,
            "number": "R101",
        }
        exact = consultation(
            key,
            {
                "num": "R101",
                "texte": "Test",
                "dateDebut": "2021-01-01",
                "etat": "VIGUEUR",
                "textTitles": [{"cid": parent, "titre": "Code exemple"}],
            },
        )
        version = official_version(exact)
        assert version is not None
        for request, expected in (
            (NormRead(text_id=parent, article="r101"), True),
            (NormRead(text_id="LEGITEXT000000000671", article="r101"), False),
            (NormRead(text_id=key), True),
            (NormRead(text_id="LEGIARTI000000000125", article="r101"), False),
            (NormRead(url="https://librejustice.fr" + slug), True),
            (NormRead(url=slug.replace("r101", "r102")), False),
            (NormRead(url=slug.replace("exemple", "civil")), False),
            (NormRead(url="/norm/fr/legifrance/" + key), True),
        ):
            with self.subTest(request=request):
                ref = ArticleReference.parse(lead, request)
                self.assertEqual(
                    ref is not None and ref.supports(version, exact["data"]),
                    expected,
                )

    async def test_same_number_cannot_cross_official_codes(self) -> None:
        from galadril_plugins.contentieux_administratif.research.legal import (
            NormRead,
        )

        key = "LEGIARTI000000000123"
        link = "https://www.legifrance.gouv.fr/codes/article_lc/" + key
        day = date(2024, 2, 29)
        source = {"source_url": link, "number": "R. 101"}
        fields: dict[str, JsonValue] = {
            "num": "R101",
            "texte": "Texte synthétique",
            "etat": "VIGUEUR",
            "dateDebut": "2024-01-01",
        }
        code = "code-de-justice-administrative"
        async with httpx.AsyncClient() as client:
            ctx = RunContext[Dependencies](
                deps=Session(client, None), model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)
            for requested, parent, matched in (
                (code, "Code général des collectivités territoriales", False),
                (code, "", False),
                (code, "Code de justice administrative", True),
                ("cja", "Code de justice administrative", True),
                ("code-civil", "Code de justice administrative", False),
                ("code-civil", "Code civil", True),
                ("code-test", "Code test distinct", False),
                ("code-test", "Code test", True),
                (
                    "crpa",
                    "Code des relations entre le public et l’administration",
                    True,
                ),
            ):
                target = consultation(key, fields | {"texteTitre": parent})
                with (
                    self.subTest(requested=requested, parent=parent),
                    patch.dict(os.environ, GALADRIL_E2E_QUALIFICATION="draft"),
                    patch.object(
                        piste_tools, "_retain_public_version"
                    ) as retain,
                    patch.object(
                        piste_tools,
                        "delegated_call",
                        side_effect=[source, target],
                    ),
                ):
                    result = TypeAdapter(dict[str, JsonValue]).validate_python(
                        await tools.call_tool(
                            "get_norm",
                            {
                                "request": NormRead(
                                    code=requested, article="r101", as_of=day
                                )
                            },
                            ctx,
                            available["get_norm"],
                        )
                    )
                    self.assertEqual("official_version" in result, matched)
                    self.assertEqual(retain.call_count, int(matched))
                    if not matched:
                        self.assertNotIn("official_excerpt", result)
                        self.assertEqual(
                            result["identity_status"], "no_exact_match"
                        )

    async def test_dated_norm_source_requires_same_article_and_version(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.research.legal import (
            NormRead,
        )

        key = "LEGIARTI000000000123"
        link = "https://www.legifrance.gouv.fr/codes/article_lc/" + key
        day = date(2024, 2, 29)
        fields: dict[str, JsonValue] = {
            "num": "R101",
            "texte": "Texte original",
            "texteTitre": "Code test",
            "etat": "VIGUEUR",
            "dateDebut": "2024-01-01",
        }
        async with httpx.AsyncClient() as client:
            ctx = RunContext[Dependencies](
                deps=Session(client, None), model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)
            for url, number, start, expected in (
                (link + "/2024-02-29", "R101", "2024-01-01", True),
                (link, "R101", "2024-01-01", True),
                (link + "/2024-02-29", "R102", "2024-01-01", False),
                (link + "/2024-02-29", "R101", "2024-03-01", False),
                (link + "/2022-10-10", "R101", "2024-01-01", False),
                (link + "/2024-02-30", "R101", "2024-01-01", False),
                (
                    link.replace("www.", "www.fake."),
                    "R101",
                    "2024-01-01",
                    False,
                ),
                (link + "/2024-02-29/private", "R101", "2024-01-01", False),
            ):
                source = {
                    "source_url": url,
                    "number": "R. 101",
                    "text": "discovery",
                    "status": "VIGUEUR",
                }
                exact = consultation(
                    key, fields | {"num": number, "dateDebut": start}
                )
                with (
                    self.subTest(url=url, number=number, start=start),
                    patch.dict(os.environ, GALADRIL_E2E_QUALIFICATION="draft"),
                    patch.object(
                        piste_tools, "_retain_public_version"
                    ) as retain,
                    patch.object(
                        piste_tools,
                        "delegated_call",
                        side_effect=[source, exact],
                    ),
                ):
                    result = TypeAdapter(dict[str, JsonValue]).validate_python(
                        await tools.call_tool(
                            "get_norm",
                            {
                                "request": NormRead(
                                    code="code-test", article="r101", as_of=day
                                )
                            },
                            ctx,
                            available["get_norm"],
                        )
                    )
                    self.assertEqual("official_version" in result, expected)
                    self.assertEqual(retain.call_count, int(expected))
                    if expected:
                        self.assertEqual(
                            result["official_excerpt"], "Texte original"
                        )
                    else:
                        self.assertNotIn("official_excerpt", result)

    async def test_discovery_view_preserves_consulted_text(self) -> None:
        key = "CETATEXT000000000123"
        body = "Texte officiel intégral. " * 128
        source = consultation(
            key,
            {
                "num": "220",
                "juridiction": "Conseil d’État",
                "dateTexte": "2003-02-01",
                "texte": body,
            },
        )
        page: dict[str, JsonValue] = {
            "provider": "legifrance",
            "operation": "search",
            "citation_verified": False,
            "data": {
                "facets": [{"title": "x" * 8000}],
                "totalResultNumber": 32,
                "results": [
                    {
                        "id": key,
                        "sections": [{"extracts": [{"value": "z" * 1800}]}],
                    },
                    {
                        "id": "CETATEXT000000000222",
                        "title": "Solution contraire",
                    },
                ],
            },
            "librejustice": {
                "status": "ok",
                "hits": [
                    {"url": "https://example.test/1", "snippet": "y" * 1200}
                ],
            },
        }
        original = json.dumps(page)
        async with httpx.AsyncClient() as client:
            ctx = RunContext[Dependencies](
                deps=Session(client, None), model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)
            name = "search_official_law"
            output = TypeAdapter(dict[str, JsonValue])
            with patch.object(
                piste_tools,
                "delegated_call",
                side_effect=[page, source, page, source],
            ) as provider:
                view, full = [
                    output.validate_python(
                        await tools.call_tool(name, args, ctx, available[name])
                    )
                    for args in (
                        {"query": "220"},
                        {"query": "220", "full_metadata": True},
                    )
                ]
                self.assertEqual(provider.await_count, 4)
        self.assertEqual(json.dumps(page), original)
        self.assertLess(len(json.dumps(view)), len(json.dumps(full)) // 2)
        self.assertIn("Solution contraire", json.dumps(view))
        self.assertIn("totalResultNumber", json.dumps(view))
        self.assertIn("example.test/1", json.dumps(view))
        self.assertNotIn("y" * 1024, json.dumps(view))
        self.assertNotIn("z" * 1024, json.dumps(view))
        self.assertTrue(view["search_results_abbreviated"])
        self.assertFalse(view["citation_verified"])
        self.assertEqual(view["official_excerpt"], body)
        self.assertIs(view["excerpt_truncated"], False)
        for field in (
            "official_version",
            "source_sha256",
            "official_excerpt",
            "excerpt_truncated",
        ):
            self.assertEqual(view[field], full[field])
        for field in page:
            self.assertEqual(full[field], page[field])

    def test_discovery_keeps_failures_and_unrecognized_results(self) -> None:
        large: dict[str, JsonValue] = {
            "provider": "legifrance",
            "operation": "search",
            "citation_verified": False,
            "data": {"facets": ["f" * 5000], "results": [{"id": "X"}]},
        }
        cases: tuple[dict[str, JsonValue], ...] = (
            {"provider": "judilibre"},
            {"operation": "consult"},
            {"citation_verified": True},
            {"status": "unavailable"},
            {"legifrance_status": "rate_limited"},
            {"data": {"results": ["unknown" * 800]}},
            {"data": {"results": [{"text": "motifs" * 800}]}},
            {"data": {"results": [{"snippet": "court"}]}},
        )
        for change in cases:
            candidate = {**large, **change}
            self.assertIs(piste_tools.discovery(candidate), candidate)

    async def test_long_judgment_requires_an_explicit_complete_read(
        self,
    ) -> None:
        key = "CETATEXT000000000123"
        body = "Texte. " * 3000 + "Fin de la décision."
        source = consultation(
            key,
            {
                "num": "220",
                "juridiction": "Conseil d’État",
                "dateTexte": "2003-02-01",
                "texte": body,
            },
        )
        lead: dict[str, JsonValue] = {
            "data": {"results": [{"id": key}]},
            "source_sha256": "untrusted",
            "official_excerpt": "untrusted",
            "excerpt_truncated": False,
        }
        async with httpx.AsyncClient() as client:
            ctx = RunContext[Dependencies](
                deps=Session(client, None), model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)
            search, read = "search_official_law", "consult_official_law"
            output = TypeAdapter(dict[str, JsonValue])
            with patch.object(
                piste_tools,
                "delegated_call",
                side_effect=[
                    lead,
                    source,
                    source,
                    lead,
                    source | {"sha256": "stale"},
                ],
            ):
                preview = output.validate_python(
                    await tools.call_tool(
                        search, {"query": "220"}, ctx, available[search]
                    )
                )
                self.assertIs(preview["excerpt_truncated"], True)
                self.assertEqual(preview["official_excerpt"], body[:16000])
                self.assertEqual(preview["source_sha256"], source["sha256"])
                full = output.validate_python(
                    await tools.call_tool(
                        read,
                        {"provider": "legifrance", "identifier": key},
                        ctx,
                        available[read],
                    )
                )
                self.assertEqual(full["data"], source["data"])
                missing = output.validate_python(
                    await tools.call_tool(
                        search, {"query": "220"}, ctx, available[search]
                    )
                )
                self.assertFalse(
                    {
                        "official_version",
                        "source_sha256",
                        "official_excerpt",
                        "excerpt_truncated",
                    }
                    & missing.keys()
                )

    async def test_decision_identity_does_not_follow_first_homonymous_docket(
        self,
    ) -> None:
        first, second = "CETATEXT000000000123", "CETATEXT000000000124"
        common: dict[str, JsonValue] = {
            "num": "101",
            "juridiction": "Conseil d’État",
            "texte": "Procédure. " * 480 + "Motif décisif au point 8.",
        }
        wrong = consultation(first, common | {"dateTexte": "2021-01-02"})
        exact = consultation(
            second,
            common
            | {
                "dateTexte": "2000-01-01",
                "formation": "Assemblée",
                "nomUsuel": "Atelier",
            },
        )
        async with httpx.AsyncClient() as client:
            ctx = RunContext[Dependencies](
                deps=Session(client, None), model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)
            name = "search_official_law"
            leads = {
                "data": {"results": [{"id": first}, {"id": second}]},
                "official_version": "untrusted",
            }
            with (
                patch.dict(os.environ, GALADRIL_E2E_QUALIFICATION="draft"),
                patch.object(piste_tools, "_retain_public_version") as retain,
                patch.object(
                    piste_tools,
                    "delegated_call",
                    side_effect=[
                        leads.copy(),
                        wrong,
                        exact,
                        leads.copy(),
                        wrong,
                        exact,
                    ],
                ) as delegated,
            ):
                for day in (date(2000, 1, 1), date(2001, 1, 1)):
                    result = TypeAdapter(dict[str, JsonValue]).validate_python(
                        await tools.call_tool(
                            name,
                            {
                                "query": "principe et exception",
                                "decision_date": day,
                                "decision_number": "n° 101"
                                if day.year == 2000
                                else "101",
                            },
                            ctx,
                            available[name],
                        )
                    )
                    if day.year == 2000:
                        value = result.get("official_version")
                        assert isinstance(value, dict)
                        self.assertEqual(value["identifier"], second)
                        self.assertEqual(
                            result["official_excerpt"], common["texte"]
                        )
                        self.assertIs(result["excerpt_truncated"], False)
                        self.assertEqual(
                            result["source_sha256"], exact["sha256"]
                        )
                        self.assertEqual(
                            value["label"],
                            "CE, Ass., 1er janvier 2000, Atelier, n° 101",
                        )
                    else:
                        self.assertNotIn("official_version", result)
                        self.assertNotIn("official_excerpt", result)
                        self.assertEqual(
                            result["identity_status"], "no_exact_match"
                        )
                retain.assert_called_once()
                self.assertEqual(
                    [
                        call.kwargs["arguments"]["query"]
                        for call in delegated.await_args_list
                        if call.kwargs["tool"] == "search"
                    ],
                    ["101", "101"],
                )

    def test_council_formation_aliases_preserve_supplied_metadata(self) -> None:
        for formation, label in (
            ("ASSEMBLEE", "Ass."),
            ("ASSEMBLEE DU CONTENTIEUX", "Ass."),
            ("Assemblée", "Ass."),
            ("Chambre réunie", "Chambre réunie"),
        ):
            with self.subTest(formation=formation):
                version = official_version(
                    consultation(
                        "CETATEXT000000000321",
                        {
                            "juridiction": "Conseil d’Etat",
                            "dateTexte": "2021-01-01",
                            "num": "987654",
                            "texte": "Décision de contrôle.",
                            "formation": formation,
                        },
                    )
                )
                assert version is not None
                self.assertEqual(
                    version.label, f"CE, {label}, 1er janvier 2021, n° 987654"
                )

    def test_official_parent_titles_survive_citation_but_not_conflicts(
        self,
    ) -> None:
        key = "LEGIARTI000000000123"
        article: dict[str, JsonValue] = {
            "num": "R101",
            "texte": "Texte officiel",
            "dateDebut": "2020-01-01",
            "etat": "VIGUEUR",
            "cidTexte": None,
        }
        code: dict[str, JsonValue] = {
            "cid": "LEGITEXT000006070933",
            "titre": "Code de justice administrative",
        }
        parent: dict[str, JsonValue] = {"context": {"titreTxt": [code]}}
        titles: dict[str, JsonValue] = {
            "textTitles": [dict(code, nature="CODE")]
        }
        for fields in (parent, titles, parent | titles):
            with self.subTest(fields=fields):
                version = official_version(consultation(key, article | fields))
                assert version is not None
                self.assertEqual(version.label, "art. R. 101 du CJA")
        equivalent: dict[str, JsonValue] = {
            "textTitles": [dict(code, titre="Code de justice administrative.")],
        }
        version = official_version(
            consultation(key, article | parent | equivalent)
        )
        assert version is not None
        self.assertEqual(version.label, "art. R. 101 du CJA")
        wrong: dict[str, JsonValue] = {
            "cid": "LEGITEXT000006070633",
            "titre": "Code général des collectivités territoriales",
        }
        conflicts: tuple[dict[str, JsonValue], ...] = (
            {"textTitles": [wrong]},
            {"cidTexte": wrong["cid"]},
            {"texteTitre": wrong["titre"]},
            {"textTitles": [code, wrong]},
            {"textTitles": [dict(code, cid=wrong["cid"])]},
        )
        for conflict in conflicts:
            with self.subTest(conflict=conflict):
                self.assertIsNone(
                    official_version(
                        consultation(key, article | parent | conflict)
                    )
                )
        unrelated: tuple[dict[str, JsonValue], ...] = (
            {"lienCitations": [code]},
            {"lienModifications": [code]},
            {"context": {"titresTM": [code]}},
        )
        for metadata in unrelated:
            unlabelled = official_version(consultation(key, article | metadata))
            assert unlabelled is not None
            self.assertEqual(unlabelled.label, "art. R. 101")

    def test_digest_alone_cannot_validate_an_incomplete_version(self) -> None:
        article = "LEGIARTI000000000123"
        base: dict[str, JsonValue] = {
            "num": "R101",
            "texte": "Example text",
            "dateDebut": "2020-01-01",
            "etat": "VIGUEUR",
        }
        self.assertIsNotNone(official_version(consultation(article, base)))
        version = official_version(
            consultation(
                article, base | {"texteTitre": "Code de justice administrative"}
            )
        )
        assert version is not None
        self.assertEqual(version.label, "art. R. 101 du CJA")
        judgment = official_version(
            consultation(
                "CETATEXT000000000321",
                base
                | {
                    "juridiction": "Conseil d’Etat",
                    "dateTexte": "2021-01-01",
                    "num": "987654",
                },
            )
        )
        assert judgment is not None
        self.assertEqual(judgment.label, "CE, 1er janvier 2021, n° 987654")
        variants: tuple[dict[str, JsonValue], ...] = (
            {"num": ""},
            {"texte": ""},
            {"dateDebut": "unknown"},
            {"dateFin": "2019-01-01"},
            {"dateFin": "unknown"},
            {"etat": "EXPIRED"},
        )
        for change in variants:
            self.assertIsNone(
                official_version(consultation(article, base | change))
            )
        key = "CETATEXT000000000321"
        decision = base | {"dateTexte": "2021-01-01"}
        self.assertIsNone(official_version(consultation(key, decision)))
        self.assertIsNotNone(
            official_version(
                consultation(key, decision | {"juridiction": "Court"})
            )
        )

    def test_official_reading_excludes_navigation_but_preserves_conditions(
        self,
    ) -> None:
        links: list[JsonValue] = [
            {"textTitle": "Renvoi", "linkType": "CITATION"}
        ] * 100
        record = consultation(
            "LEGIARTI000000000123",
            {
                "num": "R101",
                "texte": "Prescription intégrale, sous réserve de la disposition suivante.",
                "nota": "Entrée en vigueur différée",
                "etat": "VIGUEUR",
                "dateDebut": "2020-01-01",
                "lienCitations": links,
                "lienConcordes": links[:1],
                "lienAutres": [],
                "articleVersions": [{"id": "ancienne"}],
                "lienModifications": [{"textTitle": "Décret modificatif"}],
            },
        )
        version = official_version(record)
        assert version is not None
        record["official_version"] = version.model_dump(mode="json")
        before = json.dumps(record)
        view = piste_tools.reading(record)
        self.assertEqual(json.dumps(record), before)
        self.assertLess(len(json.dumps(view)), len(before) // 2)
        self.assertEqual(view["source_sha256"], record["sha256"])
        self.assertEqual(
            view["omitted_metadata"],
            ["articleVersions", "lienAutres", "lienCitations", "lienConcordes"],
        )
        data = view["data"]
        assert isinstance(data, dict)
        raw = data["article"]
        assert isinstance(raw, dict)
        self.assertEqual(raw["nota"], "Entrée en vigueur différée")
        self.assertEqual(
            raw["lienModifications"], [{"textTitle": "Décret modificatif"}]
        )
        self.assertEqual(
            raw["texte"],
            "Prescription intégrale, sous réserve de la disposition suivante.",
        )
        self.assertNotIn("lienCitations", raw)
        self.assertIsNone(official_version(view))

    def test_official_reading_preserves_the_full_act_and_provenance(
        self,
    ) -> None:
        key = "LEGIARTI000000000123"
        body = "Texte officiel intégral. " * 300
        record = consultation(
            key,
            {
                "num": "R101",
                "texte": body,
                "etat": "VIGUEUR",
                "dateDebut": "2020-01-01",
                "nota": "Réserve",
                "texteHtml": body * 2,
            },
        )
        self.assertIs(piste_tools.reading(record), record)
        version = official_version(record)
        assert version is not None
        record["official_version"] = version.model_dump(mode="json")
        before = json.dumps(record)
        view = piste_tools.reading(record)
        self.assertEqual(json.dumps(record), before)
        self.assertEqual(view["source_sha256"], record["sha256"])
        self.assertNotIn("sha256", view)
        self.assertEqual(view["official_version"], record["official_version"])
        data = view["data"]
        assert isinstance(data, dict)
        article = data["article"]
        assert isinstance(article, dict)
        self.assertEqual(article["texte"], body)
        self.assertEqual(article["nota"], "Réserve")
        self.assertNotIn("texteHtml", article)
        self.assertLess(len(json.dumps(view)), len(before))
        self.assertIsNone(official_version(view))
        wrong = record | {"sha256": "0" * 64}
        self.assertIs(piste_tools.reading(wrong), wrong)

    async def test_search_requires_an_exact_consultation_and_records_throttling(
        self,
    ) -> None:
        events: list[str] = []

        async def progress(event: str) -> None:
            events.append(event)

        key = "LEGIARTI000000000123"
        version = consultation(
            key,
            {
                "num": "R101",
                "texte": "Example text",
                "dateDebut": "2020-01-01",
                "etat": "VIGUEUR",
            },
        )
        responses: list[dict[str, JsonValue]] = [
            {"data": {"results": [{"id": key}]}},
            version,
            {"status": "rate_limited", "retry_after": 15},
        ]
        async with httpx.AsyncClient() as client:
            session = Session(client, progress)
            ctx = RunContext[Dependencies](
                deps=session, model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)
            name = "search_official_law"
            with patch.object(
                piste_tools, "delegated_call", side_effect=responses
            ):
                result = TypeAdapter(dict[str, JsonValue]).validate_python(
                    await tools.call_tool(
                        name,
                        {"query": "public", "at_date": date(2021, 1, 1)},
                        ctx,
                        available[name],
                    )
                )
                self.assertIn(
                    "official_version",
                    result,
                )
                await tools.call_tool(
                    name, {"query": "next"}, ctx, available[name]
                )
            self.assertEqual(session.provider_delay, 15)
            self.assertEqual(events, ["mcp"] * 3)

            session.progress = None
            leads: dict[str, JsonValue] = {"data": {"results": [{"id": key}]}}
            with (
                patch.dict(os.environ, GALADRIL_E2E_QUALIFICATION="draft"),
                patch.object(piste_tools, "_retain_public_version") as retain,
                patch.object(
                    piste_tools,
                    "delegated_call",
                    side_effect=[
                        leads.copy(),
                        version,
                        {},
                        leads.copy(),
                        {"status": "unavailable"},
                    ],
                ),
            ):
                for excerpt in ("Example text", None, None):
                    answer = TypeAdapter(dict[str, JsonValue]).validate_python(
                        await tools.call_tool(
                            name, {"query": "next"}, ctx, available[name]
                        )
                    )
                    self.assertEqual(answer.get("official_excerpt"), excerpt)
                retain.assert_called_once()
            self.assertEqual(events, ["mcp"] * 3)
            self.assertEqual(session.provider_delay, 60)


class OrientationTests(unittest.IsolatedAsyncioTestCase):
    async def test_venue_uses_the_delegated_tool_without_minting_authority(
        self,
    ) -> None:
        async with httpx.AsyncClient() as client:
            ctx = RunContext[Dependencies](
                deps=Session(client, None), model=TestModel(), usage=RunUsage()
            )
            tools = piste_tools.research_tools()
            available = await tools.get_tools(ctx)
            name = "orient_filing"
            expected = {"request": {"rule": "seat", "location": "31555"}}
            with patch.object(
                piste_tools,
                "delegated_call",
                return_value={"status": "review", "official_version": "fake"},
            ) as call:
                from galadril_plugins.contentieux_administratif.litigation.venue import (
                    Orientation,
                )

                answer = TypeAdapter(dict[str, JsonValue]).validate_python(
                    await tools.call_tool(
                        name,
                        {"request": Orientation(rule="seat", location="31555")},
                        ctx,
                        available[name],
                    )
                )
                self.assertEqual(answer, {"status": "review"})
                self.assertEqual(call.call_args.kwargs["arguments"], expected)
                self.assertEqual(call.call_args.kwargs["tool"], name)
                from galadril_plugins.contentieux_administratif.research.registry import (
                    RegistryQuery,
                )

                office = "lookup_registered_office"
                query = RegistryQuery(siren="356000000", kind="private")
                await tools.call_tool(
                    office, {"request": query}, ctx, available[office]
                )
                self.assertEqual(
                    call.call_args.kwargs["arguments"],
                    {"request": {"siren": "356000000", "kind": "private"}},
                )
                self.assertEqual(call.call_args.kwargs["tool"], office)

    async def test_directory_checks_identity_and_separates_geography(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.research.orientation import (
            Orientation,
            orient,
        )

        for bad in ("client", "31555&x", "31555//", "3155", "31555 "):
            with self.assertRaises(ValueError):
                Orientation(rule="seat", municipality=bad)
        with self.assertRaises(ValueError):
            Orientation(rule="property", municipality="31555")
        identifier = "12345678-4321-4123-a123-123456789012"
        invalid = False

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(
                request.url.host, "api-lannuaire.service-public.gouv.fr"
            )
            self.assertNotIn("13055", str(request.url))
            self.assertNotIn("authorization", request.headers)
            if "competence-geographique" in request.url.path:
                row = {
                    "id_service_local": json.dumps([identifier]),
                    "code_insee_commune": "31555",
                    "code_type_service_local": "mairie",
                    "nom_commune": "Toulouse",
                }
            else:
                row = {
                    "id": identifier,
                    "nom": "Mairie - Toulouse",
                    "code_insee_commune": "31555",
                    "url_service_public": "https://lannuaire.service-public.gouv.fr/region/departement/"
                    + identifier,
                    "adresse": json.dumps(
                        [
                            {
                                "type_adresse": "Adresse",
                                "numero_voie": "1 place Exemple",
                                "code_postal": "31000",
                                "nom_commune": "Toulouse",
                            },
                            {
                                "type_adresse": "Adresse postale",
                                "service_distribution": "BP 10",
                                "nom_commune": "Toulouse Cedex",
                                "code_postal": "31001",
                            },
                        ]
                    ),
                }
                if invalid:
                    row["url_service_public"] = (
                        "https://example.org/" + identifier
                    )
            return httpx.Response(
                200, json={"total_count": 1, "results": [row]}
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            selection = Orientation(
                rule="property", municipality="31555", location="13055"
            )
            result = await orient(client, selection)
            self.assertEqual(
                result["court"], "Tribunal administratif de Marseille"
            )
            self.assertEqual(
                result["postal_address"], "BP 10, 31001 Toulouse Cedex"
            )
            self.assertEqual(result["status"], "review")
            invalid = True
            self.assertNotIn("postal_address", await orient(client, selection))

    async def test_exceptions_precede_geographic_default(self) -> None:
        from galadril_plugins.contentieux_administratif.research.orientation import (
            Orientation,
            orient,
        )

        def reject(request: httpx.Request) -> httpx.Response:
            self.fail("Unexpected external request")

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(reject)
        ) as client:
            for rule, expected in (
                ("naturalisation_art45", "Tribunal administratif de Nantes"),
                ("fps", "Tribunal du stationnement payant"),
                ("seat", "Tribunal administratif de Toulouse"),
                ("parking_fine", None),
                ("nationality_status", None),
                ("unknown", None),
            ):
                answer = await orient(
                    client,
                    Orientation.model_validate(
                        {"rule": rule, "location": "31555"}
                    ),
                )
                self.assertEqual(answer.get("court"), expected)
            self.assertNotIn(
                "court",
                await orient(
                    client, Orientation(rule="property", location="99999")
                ),
            )


if __name__ == "__main__":
    unittest.main()
