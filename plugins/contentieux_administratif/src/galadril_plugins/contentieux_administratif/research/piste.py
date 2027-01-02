"""Serve public legal research independently of Pengolo and private dossiers."""

from __future__ import annotations

import asyncio
import logging
from datetime import date

import httpx
from galadril_plugin_clients.mcp import ToolScopeRequired
from galadril_plugins.contentieux_administratif.research.legal import (
    DecisionSearch,
    NormRead,
    NormSearch,
)
from galadril_plugins.contentieux_administratif.research.librejustice import (
    decision_path,
    read_norm,
    read_public,
    search_librejustice,
    search_params,
    shortlist,
)
from galadril_plugins.contentieux_administratif.research.orientation import (
    Orientation,
    orient,
)
from galadril_plugins.contentieux_administratif.research.piste_api import (
    Fund,
    PisteClient,
    PisteCredentials,
    PisteUnavailable,
    Provider,
)
from galadril_plugins.contentieux_administratif.research.piste_references import (
    Citation,
    ReadingProvider,
    verify_reference,
)
from galadril_plugins.contentieux_administratif.research.registry import (
    RegistryQuery,
    registered_office,
)
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import JsonValue, ValidationError

from .diagnostics import Failure, transport
from .tribunal import ArchiveFailure, read_decision


def _federated_result(
    official: dict[str, JsonValue] | None,
    libre: list[dict[str, JsonValue]] | None,
) -> dict[str, JsonValue]:
    """Assemble unverified leads and keep the official result for shared identities.

    The caller transfers ownership of the official response so its shortlist
    can be updated in place.
    """

    result: dict[str, JsonValue] = (
        official
        if official is not None
        else {
            "provider": "legifrance",
            "status": "partial",
            "legifrance_status": "unavailable",
        }
    )
    seen: set[str] = set()
    data = result.get("data")
    if isinstance(data, dict) and isinstance(hits := data.get("results"), list):
        data["results"] = shortlist(hits, seen)

    librejustice: dict[str, JsonValue] = {"status": "unavailable"}
    if libre is not None:
        overlap: list[str] = []
        librejustice = {
            "status": "ok",
            "hits": shortlist(libre, seen, overlap=overlap),
            "duplicates": list(overlap),
        }
    result["librejustice"] = librejustice
    result["citation_verified"] = False
    return result


def register(
    server: MCPServer[None], http: httpx.AsyncClient, *, unified: bool = False
) -> None:
    """Register public research without requiring secrets during discovery."""
    client: PisteClient | None = None
    concurrency = asyncio.Semaphore(8)
    annotations = ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=True,
    )
    scopes = ["workspace:use", "legal:read"] if unified else ["legal:read"]
    metadata = {"securitySchemes": [{"type": "oauth2", "scopes": scopes}]}

    def piste() -> PisteClient:
        """Load secrets only when a verified caller actually invokes a research tool."""
        nonlocal client
        if client is None:
            try:
                client = PisteClient(http, PisteCredentials.load())
            except ValidationError:
                raise PisteUnavailable(
                    "PISTE configuration unavailable"
                ) from None
        return client

    def unavailable(
        provider: ReadingProvider, failure: PisteUnavailable
    ) -> dict[str, JsonValue]:
        """Missing credentials are an availability result, never a fabricated legal source."""
        logging.getLogger("galadril_plugins.mcp").warning(
            "Legal provider unavailable",
            extra={
                "event.name": "mcp.legal.unavailable",
                "mcp.provider": provider,
                "mcp.failure.reason": failure.reason.value,
                "mcp.failure.stage": failure.stage,
            },
        )
        details: dict[str, JsonValue] = {
            "provider": provider,
            "stage": failure.stage,
            "reason": failure.reason.value,
        }
        if (
            provider != "justice_administrative"
            and client is not None
            and client.throttled(provider)
        ):
            return {
                **details,
                "status": "rate_limited",
                "retry_after": client.retry_after(provider),
                "verified": False,
                "fallback": "Do not retry this provider now. Record a gap. Discovery alone cannot verify a citation.",
            }
        return {
            **details,
            "status": "unavailable",
            "verified": False,
            "fallback": "Continue with authorized public web research or other tools. This call verified no source or citation.",
        }

    def require_legal_read() -> None:
        """The unified catalog does not grant access to a tool's data."""
        identity = get_access_token()
        if identity is None:
            raise ToolError("Legal research scope required")
        if "legal:read" not in identity.scopes:
            raise ToolScopeRequired("legal:read")

    @server.tool(annotations=annotations, meta=metadata)
    async def orient_filing(request: Orientation) -> dict[str, JsonValue]:
        """Propose a French venue and optionally retrieve the municipal address from DILA. Public INSEE codes only. Verify identity, rule and current jurisdiction before use."""
        require_legal_read()
        async with concurrency:
            return await orient(http, request)

    @server.tool(annotations=annotations, meta=metadata)
    async def lookup_registered_office(
        request: RegistryQuery,
    ) -> dict[str, JsonValue]:
        """Check the official French directory for the active head office by public SIREN, excluding private individuals and confidential data."""
        require_legal_read()
        async with concurrency:
            return await registered_office(http, request)

    async def official_search(
        provider: Provider,
        query: str,
        fund: Fund,
        at_date: date | None,
        page: int,
    ) -> dict[str, JsonValue] | PisteUnavailable:
        try:
            async with asyncio.timeout(25):
                return await piste().search(
                    provider, query, fund=fund, at_date=at_date, page=page
                )
        except PisteUnavailable as error:
            return error
        except TimeoutError:
            return PisteUnavailable(
                "Official search deadline",
                reason=Failure.TIMEOUT,
                stage="request",
            )

    @server.tool(annotations=annotations, meta=metadata)
    async def search_decisions(request: DecisionSearch) -> dict[str, JsonValue]:
        """Search public LibreJustice decisions with native solution, seat and date filters. Returns raw facets, total and pinned leads. Use opposite solution filters and short public legal queries; keep case details private."""
        require_legal_read()
        async with concurrency:
            return await read_public(
                http,
                "/api/search",
                search_params(request),
                operation="search_decisions",
            )

    @server.tool(annotations=annotations, meta=metadata)
    async def get_decision(url: str) -> dict[str, JsonValue]:
        """Read the full LibreJustice decision and appeal chronology from the returned public URL. Check citations separately with fetch and verify_citation on the official provider."""
        require_legal_read()
        try:
            path = decision_path(url)
        except ValueError:
            raise ToolError(
                "Provide the LibreJustice decision URL from search results"
            ) from None
        async with concurrency:
            return await read_public(http, path, [], operation="get_decision")

    @server.tool(annotations=annotations, meta=metadata)
    async def search_norms(request: NormSearch) -> dict[str, JsonValue]:
        """Find public norms by code, legal order, as_of and valid_from. Keep case details private. Inspect the applicable version and verify against the official publisher."""
        require_legal_read()
        async with concurrency:
            return await read_public(
                http,
                "/api/search-textes",
                search_params(request),
                operation="search_norms",
            )

    @server.tool(annotations=annotations, meta=metadata)
    async def get_norm(request: NormRead) -> dict[str, JsonValue]:
        """Read a public norm by LibreJustice URL, official text identifier or code and article. Set as_of to the legally relevant date."""
        require_legal_read()
        try:
            async with concurrency:
                return await read_norm(http, request)
        except ValueError:
            raise ToolError(
                "Provide a supported LibreJustice norm address"
            ) from None

    @server.tool(annotations=annotations, meta=metadata)
    async def search(
        query: str,
        provider: Provider = "legifrance",
        fund: Fund = "CETAT",
        at_date: date | None = None,
        page: int = 1,
    ) -> dict[str, JsonValue]:
        """Search Légifrance and LibreJustice in parallel, or request Judilibre. Use dated funds for norms. Results are leads only. Send public legal terms without private names, addresses, case files or mailbox content."""
        require_legal_read()
        if not query.strip() or len(query) > 512 or not 1 <= page <= 100:
            raise ToolError("Invalid legal search")
        if (
            provider == "legifrance"
            and fund in {"CODE_DATE", "LODA_DATE"}
            and at_date is None
        ):
            raise ToolError("Dated normative searches require an explicit date")
        async with concurrency:
            if provider == "judilibre":
                response = await official_search(
                    provider, query, fund, at_date, page
                )
                return (
                    unavailable(provider, response)
                    if isinstance(response, PisteUnavailable)
                    else response
                )
            official, libre = await asyncio.gather(
                official_search(provider, query, fund, at_date, page),
                search_librejustice(http, query, fund, at_date, page),
            )
        if isinstance(official, PisteUnavailable):
            if libre is None:
                return unavailable(provider, official)
            result = _federated_result(None, libre)
            result.update(
                legifrance_reason=official.reason.value,
                legifrance_stage=official.stage,
            )
        else:
            result = _federated_result(official, libre)
        if (
            isinstance(official, PisteUnavailable)
            and client is not None
            and client.throttled(provider)
        ):
            result["legifrance_status"] = "rate_limited"
            result["retry_after"] = client.retry_after(provider)
            result["fallback"] = (
                "Do not retry Légifrance now. Keep leads provisional."
            )
        return result

    async def official(
        provider: ReadingProvider, identifier: str
    ) -> dict[str, JsonValue]:
        if provider != "justice_administrative":
            return await piste().decision(provider, identifier)
        try:
            return await read_decision(http, identifier)
        except (httpx.HTTPError, TimeoutError, ValueError) as error:
            reason = (
                error.reason
                if isinstance(error, ArchiveFailure)
                else transport(error)
            )
            raise PisteUnavailable(
                "Administrative archive unavailable",
                reason=reason,
                stage="request",
            ) from None

    @server.tool(annotations=annotations, meta=metadata)
    async def fetch(
        identifier: str, provider: ReadingProvider = "legifrance"
    ) -> dict[str, JsonValue]:
        """Retrieve an exact official decision or article by ID. Returns its original metadata, text, retrieval date and source hash. Distinguish grounds, abstracts, rapporteur conclusions and doctrine."""
        require_legal_read()
        try:
            async with concurrency:
                return await official(provider, identifier)
        except PisteUnavailable as error:
            return unavailable(provider, error)

    @server.tool(annotations=annotations, meta=metadata)
    async def verify_citation(citation: Citation) -> dict[str, JsonValue]:
        """Re-fetch the official XML or Légifrance source and check identity and passage. Other providers supply discovery only."""
        require_legal_read()
        if citation.provider == "judilibre":
            return {
                "status": "unverified",
                "verified": False,
                "reason": "Légifrance identifier required",
            }
        try:
            async with concurrency:
                return verify_reference(
                    citation,
                    await official(citation.provider, citation.identifier),
                )
        except PisteUnavailable as error:
            return unavailable(citation.provider, error)
