"""Use the central MCP with attenuated user authority, never PISTE credentials."""

import asyncio
import json
import os
import re
from datetime import date
from typing import Literal

from galadril_plugin_clients.mcp import MCPUnavailable, delegated_call
from galadril_plugin_sdk.scribe import Dependencies, MediatedToolset
from galadril_plugins.contentieux_administratif.litigation.venue import (
    Orientation,
)
from galadril_plugins.contentieux_administratif.research.legal import (
    DecisionSearch,
    NormRead,
    NormSearch,
)
from galadril_plugins.contentieux_administratif.research.piste_references import (
    ArticleReference,
    ReadingProvider,
    lead_ids,
    official_version,
)
from galadril_plugins.contentieux_administratif.research.registry import (
    RegistryQuery,
)
from pydantic import JsonValue
from pydantic_ai import RunContext
from pydantic_ai.toolsets import FunctionToolset
from structlog.stdlib import get_logger

from .diagnostics import delegated_failure

Provider = Literal["legifrance", "judilibre"]
Fund = Literal["CETAT", "JURI", "CODE_DATE", "LODA_DATE", "JORF"]


def _retain_public_version(payload: str) -> None:
    """Append public metadata to the disposable qualification container only."""
    data = (payload + "\n").encode()
    with os.fdopen(
        os.open(
            "/tmp/qualification-versions.jsonl",
            os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW,
            0o600,
        ),
        "ab",
        buffering=0,
    ) as stream:
        if stream.write(data) != len(data):
            raise OSError("Incomplete public version")


def _preview_hits(
    hits: list[JsonValue], *, extracts: bool = False, depth: int = 0
) -> list[JsonValue]:
    """Shorten only search snippets, retaining identifiers, order and qualifications."""
    if depth > 7:
        raise ValueError("Unexpected search depth")
    rows: list[JsonValue] = []
    for hit in hits:
        if not isinstance(hit, dict):
            raise ValueError("Unexpected search row")
        row = hit.copy()
        for key, value in hit.items():
            if key in {"sections", "extracts", "titles"} and isinstance(
                value, list
            ):
                row[key] = _preview_hits(
                    value, extracts=key == "extracts", depth=depth + 1
                )
            elif (
                (key == "snippet" or (extracts and key == "value"))
                and isinstance(value, str)
                and len(value) > 384
            ):
                row[key] = value[:384] + "…"
        rows.append(row)
    return rows


def discovery(record: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """Leave direct consultations and provider failures intact.

    Keep the version, original receipt, full consultation excerpt and its
    truncation status separate from all abbreviated discovery snippets.
    """
    data = record.get("data")
    if (
        record.get("provider") != "legifrance"
        or record.get("operation") != "search"
        or record.get("citation_verified") is not False
        or record.get("status") not in (None, "ok")
        or record.get("legifrance_status") not in (None, "ok")
        or not isinstance(data, dict)
        or not isinstance(results := data.get("results"), list)
    ):
        return record
    try:
        extra = record.get("librejustice")
        size = len(json.dumps([data, extra], ensure_ascii=False))
        if size < 4096:
            return record
        page = {
            k: v for k, v in data.items() if k not in ("facets", "facettes")
        }
        page["results"] = _preview_hits(results)
        view = record.copy()
        view["data"] = page
        if (
            isinstance(extra, dict)
            and extra.get("status") == "ok"
            and isinstance(hits := extra.get("hits"), list)
        ):
            view["librejustice"] = {**extra, "hits": _preview_hits(hits)}
        if (
            view == record
            or len(
                json.dumps([page, view.get("librejustice")], ensure_ascii=False)
            )
            + 64
            >= size
        ):
            return record
        view["search_results_abbreviated"] = True
        return view
    except (ValueError, RecursionError):
        return record


def reading(record: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """Present a locally verified source once, without alternate renderings.

    Keep the unabridged text, qualifications and version. The original digest
    identifies the source, never this projection. Callers can request the
    complete response, including navigation and related versions.
    """
    if not isinstance(record.get("official_version"), dict):
        return record
    version = official_version(record)
    if version is None or version.model_dump(mode="json") != record.get(
        "official_version"
    ):
        return record
    data = record.get("data")
    if not isinstance(data, dict):
        return record
    kind = "article" if version.identifier.startswith("LEGIARTI") else "text"
    raw = data.get(kind)
    if not isinstance(raw, dict):
        return record
    navigation = {
        "texteHtml",
        "textHtml",
        "versions",
        "liens",
        "liensRelatifs",
        "liensEntrants",
        "liensSortants",
        "articlesChrono",
        "arborescence",
    }
    if kind == "article":
        navigation.update(
            {"articleVersions", "lienCitations", "lienConcordes", "lienAutres"}
        )
    present = sorted(navigation.intersection(raw))
    if not present:
        return record
    body: dict[str, JsonValue] = {
        key: value for key, value in raw.items() if key not in navigation
    }
    return {
        **{key: value for key, value in record.items() if key != "sha256"},
        "operation": "reading",
        "data": {**data, kind: body},
        "source_sha256": record["sha256"],
        "omitted_metadata": list[JsonValue](present),
    }


def _search_reading(record: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """Bind the preview to the same body as the official version receipt.

    Return short judgments intact so the reasons following the procedural
    history can be read on the last tool round. Keep large results bounded
    and explicitly incomplete. Supplying text does not verify its meaning.
    """
    version = record.get("official_version")
    data = record.get("data")
    if not isinstance(version, dict) or not isinstance(data, dict):
        return {}
    identifier = version.get("identifier")
    if not isinstance(identifier, str) or identifier != record.get("id"):
        return {}
    article = identifier.startswith("LEGIARTI")
    raw = data.get("article" if article else "text")
    if not isinstance(raw, dict) or not isinstance(
        body := raw.get("texte"), str
    ):
        return {}
    limit = 2200 if article else 16000
    truncated = len(body) > limit
    if os.environ.get("GALADRIL_E2E_QUALIFICATION") == "draft":
        get_logger("galadril_scribe.plugin.research").info(
            "scribe.context.preview",
            kind="article" if article else "judgment",
            truncated=int(truncated),
        )
    return {
        "official_version": version,
        "official_excerpt": body[:limit],
        "excerpt_truncated": truncated,
        "source_sha256": record["sha256"],
    }


def research_tools() -> FunctionToolset[Dependencies]:
    result = MediatedToolset()
    result.replayable_names = (
        "search_decisions",
        "get_decision",
        "search_norms",
        "get_norm",
        "search_official_law",
        "consult_official_law",
        "verify_official_citation",
    )

    async def call(
        ctx: RunContext[Dependencies],
        tool: str,
        arguments: dict[str, JsonValue],
        expected: tuple[date, str] | ArticleReference | None = None,
        *,
        norm: NormRead | None = None,
    ) -> dict[str, JsonValue]:
        if ctx.deps.progress is not None:
            await ctx.deps.progress("mcp")
        try:
            result: dict[str, JsonValue] = await delegated_call(
                ctx.deps.client,
                ctx.deps.tools_url,
                ctx.deps.capability,
                capability_id="contentieux_administratif.mcp.research",
                resource="https://mcp.gravitalia.com/law/mcp",
                endpoint=os.environ.get(
                    "LAW_MCP_URL", "http://127.0.0.1:8098/law/mcp"
                ),
                tool=tool,
                arguments=arguments,
            )
        except MCPUnavailable as error:
            stage, reason, status_code = delegated_failure(error)
            get_logger("galadril_scribe.plugin.research").warning(
                "scribe.mcp.delegation_failed",
                operation=tool,
                stage=stage,
                reason=reason,
                http_status=status_code,
            )
            result = {
                "stage": stage,
                "reason": reason,
                "http_status": status_code,
                "status": "unavailable",
                "fallback": "Use authorized public web research. No source or citation has been verified by this failed call.",
            }

        # A quotation check returns a correlation digest, never an admission receipt.
        digest = result.get("source_sha256")
        checked = (
            tool == "verify_citation"
            and result.get("identity_verified") is True
            and result.get("passage_verified") is True
            and result.get("applicability_verified") is False
            and isinstance(digest, str)
            and re.fullmatch(r"[a-f0-9]{64}", digest)
        )
        # Only a digest-matched local consultation can mint a receipt or excerpt.
        result = {
            k: v
            for k, v in result.items()
            if k
            not in {
                "official_version",
                "official_excerpt",
                "excerpt_truncated",
                "source_sha256",
                "identity_status",
            }
        }
        if checked:
            result["source_sha256"] = digest
        status = result.get("legifrance_status", result.get("status"))
        reason_code = result.get("legifrance_reason", result.get("reason"))
        if status in ("rate_limited", "unavailable") and reason_code not in (
            "authentication",
            "access_denied",
            "invalid_credentials",
            "missing_credentials",
            "authority_expired",
            "catalogue_mismatch",
            "response_too_large",
            "invalid_response",
            "redirect",
            "invalid_filters",
        ):
            delay = result.get("retry_after")
            ctx.deps.provider_delay = max(
                ctx.deps.provider_delay or 0,
                delay if type(delay) is int and 0 < delay <= 86400 else 60,
            )
        if os.environ.get("GALADRIL_E2E_QUALIFICATION") == "draft":
            get_logger("galadril_scribe.plugin.research").info(
                "scribe.context.provider",
                consult=int(tool == "fetch"),
                throttled=int(status == "rate_limited"),
                failed=int(status in ("rate_limited", "unavailable")),
            )
        if (
            tool
            in {
                "search",
                "get_norm",
                "get_decision",
                "search_norms",
                "search_decisions",
            }
            and arguments.get("provider", "legifrance") == "legifrance"
            and status not in ("unavailable", "rate_limited")
        ):
            if norm:
                expected = ArticleReference.parse(result, norm)
                if expected is None:
                    result["identity_status"] = "unconfirmed"
                    return result
                leads = (expected.identifier,)
            else:
                leads = lead_ids(result)
            for lead in leads if expected else leads[:1]:
                source: ReadingProvider = "legifrance"
                if lead.startswith("TA"):
                    # Broad discovery must not download a monthly index per hit.
                    if tool != "get_decision":
                        continue
                    from .tribunal import TribunalKey

                    ref = TribunalKey.parse(lead)
                    dockets = result.get("docket_numbers")
                    if (
                        result.get("official_url")
                        not in (ref.url, ref.url + ".xml")
                        or result.get("date") != ref.day.isoformat()
                        or not isinstance(dockets, list)
                        or ref.number not in dockets
                    ):
                        result["identity_status"] = "mismatch"
                        return result
                    source = "justice_administrative"
                first = await consult(ctx, source, lead, expected)
                if first.get("status") in ("unavailable", "rate_limited"):
                    if source == "justice_administrative":
                        result["official_lookup"] = {
                            k: first.get(k)
                            for k in ("status", "stage", "reason")
                        }
                        result["identity_status"] = "interrupted"
                    if expected:
                        result["identity_status"] = "interrupted"
                    break
                if preview := _search_reading(first):
                    result.update(preview)
                    break
            else:
                if expected:
                    result["identity_status"] = "no_exact_match"
        return result

    @result.tool
    async def lookup_registered_office(
        ctx: RunContext[Dependencies], request: RegistryQuery
    ) -> dict[str, JsonValue]:
        """For a missing legal or administrative seat, supply only a verified public SIREN and entity type. Never search for individuals or fictional parties. The result requires confirmation against the original."""
        return await call(
            ctx,
            "lookup_registered_office",
            {"request": request.model_dump(mode="json")},
        )

    @result.tool
    async def orient_filing(
        ctx: RunContext[Dependencies], request: Orientation
    ) -> dict[str, JsonValue]:
        """Check special jurisdiction before territorial venue. Public INSEE codes only. Supply municipality only for a missing real town hall address. Verify leads with dated law and the case record."""
        return await call(
            ctx,
            "orient_filing",
            {"request": request.model_dump(mode="json", exclude_none=True)},
        )

    @result.tool
    async def search_decisions(
        ctx: RunContext[Dependencies], request: DecisionSearch
    ) -> dict[str, JsonValue]:
        """Search public decisions with separate solution, court and date filters. Send only public legal wording and filters, excluding any private dossier facts or identities."""
        return await call(
            ctx,
            "search_decisions",
            {"request": request.model_dump(mode="json")},
        )

    @result.tool
    async def get_decision(
        ctx: RunContext[Dependencies], url: str
    ) -> dict[str, JsonValue]:
        """Read the public decision. Check official_version and official_excerpt before citing. Use justice_administrative for TA archive IDs. Availability and relevance require separate review."""
        return await call(ctx, "get_decision", {"url": url})

    @result.tool
    async def search_norms(
        ctx: RunContext[Dependencies], request: NormSearch
    ) -> dict[str, JsonValue]:
        """Find public norms by code, jurisdiction, as_of and valid_from. Exclude private details from the query."""
        return await call(
            ctx, "search_norms", {"request": request.model_dump(mode="json")}
        )

    @result.tool
    async def get_norm(
        ctx: RunContext[Dependencies], request: NormRead
    ) -> dict[str, JsonValue]:
        """Read a public norm using the applicable legal date and compare it with the official publisher."""
        return await call(
            ctx,
            "get_norm",
            {"request": request.model_dump(mode="json")},
            norm=request,
        )

    @result.tool
    async def search_official_law(
        ctx: RunContext[Dependencies],
        query: str,
        provider: Provider = "legifrance",
        fund: Fund = "CETAT",
        at_date: date | None = None,
        page: int = 1,
        decision_date: date | None = None,
        decision_number: str | None = None,
        full_metadata: bool = False,
    ) -> dict[str, JsonValue]:
        """Search Légifrance and LibreJustice together by default. Use a short public legal question or keywords in French. Normative dated funds require at_date. Keep private case details out of the query. For a known judgment supply decision_date and decision_number together. An exact numeric CETAT lookup uses the docket instead of keywords. Ranked snippets may be shortened. Request full_metadata for complete leads. Read official_excerpt for the grounds. If excerpt_truncated is true, use consult_official_law before relying on omitted passages. Verify applicability separately."""
        expected = None
        if decision_date is not None or decision_number is not None:
            if (
                not decision_date
                or not decision_number
                or not decision_number.strip()
                or provider != "legifrance"
                or fund not in {"CETAT", "JURI"}
            ):
                raise ValueError(
                    "Specify a date and docket for an official decision"
                )
            number = decision_number.strip()
            if fund == "CETAT":
                # All words must match a single indexed field. Commentary and
                # informal case names can therefore exclude the requested act.
                digits = number.removeprefix("n°").strip()
                if (
                    digits.isascii()
                    and digits.isdecimal()
                    and len(digits) <= 12
                ):
                    query = number = digits
            expected = (decision_date, number)
        response = await call(
            ctx,
            "search",
            {
                "provider": provider,
                "query": query,
                "fund": fund,
                "at_date": at_date.isoformat() if at_date else None,
                "page": page,
            },
            expected,
        )
        return response if full_metadata else discovery(response)

    @result.tool
    async def consult_official_law(
        ctx: RunContext[Dependencies],
        provider: ReadingProvider,
        identifier: str,
        full_metadata: bool = False,
    ) -> dict[str, JsonValue]:
        """Read the exact official text. Request full_metadata for navigation, related versions or links. Check identity, grounds, facts and applicability separately."""
        result = await consult(ctx, provider, identifier)
        return result if full_metadata else reading(result)

    async def consult(
        ctx: RunContext[Dependencies],
        provider: ReadingProvider,
        identifier: str,
        expected: tuple[date, str] | ArticleReference | None = None,
    ) -> dict[str, JsonValue]:
        result = await call(
            ctx, "fetch", {"provider": provider, "identifier": identifier}
        )
        if result.get("status") in ("unavailable", "rate_limited"):
            return result
        version = official_version(result)
        if isinstance(expected, ArticleReference):
            if version is None or not expected.supports(
                version, result.get("data")
            ):
                return {"identity_status": "mismatch"}
        elif expected and version:
            data = result.get("data")
            decision = data.get("text") if isinstance(data, dict) else None
            if (
                version.start != expected[0]
                or not isinstance(decision, dict)
                or decision.get("num") != expected[1]
            ):
                return {"identity_status": "mismatch"}
        if (
            version is not None
            and version.identifier == identifier
            and provider in ("legifrance", "justice_administrative")
            and provider == result.get("provider")
        ):
            if os.environ.get("GALADRIL_E2E_QUALIFICATION") == "draft":
                await asyncio.to_thread(
                    _retain_public_version, version.model_dump_json()
                )
                get_logger("galadril_scribe.plugin.research").info(
                    "scribe.context.authority",
                    receipt=version.fingerprint(),
                    source=result["sha256"],
                )
            return {
                "official_version": version.model_dump(mode="json"),
                **result,
            }
        return result

    @result.tool
    async def verify_official_citation(
        ctx: RunContext[Dependencies],
        provider: ReadingProvider,
        identifier: str,
        number: str,
        court: str,
        decision_date: date,
        passage: str,
    ) -> dict[str, JsonValue]:
        """Check source identity and an exact passage. Use justice_administrative for archive keys beginning TA and legifrance for Légifrance IDs; discovery results never verify a citation."""
        return await call(
            ctx,
            "verify_citation",
            {
                "citation": {
                    "provider": provider,
                    "identifier": identifier,
                    "number": number,
                    "court": court,
                    "date": decision_date.isoformat(),
                    "passage": passage,
                }
            },
        )

    return result
