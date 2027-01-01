"""Issue-scoped discovery for historical packets, independent of the model transport.

Only host-cleared public terms may leave this process. Search hits never constitute
a time-of-access receipt. Missing and incomplete coverage remain operator-visible.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from galadril_plugin_clients.mcp import MCPUnavailable
from pydantic import JsonValue

from ..research.diagnostics import delegated_failure, safe_failure
from ..research.legal import DecisionSearch, NormSearch
from ..research.piste_references import lead_ids

type Search = Callable[[DecisionSearch], Awaitable[dict[str, JsonValue]]]
type Norms = Callable[[NormSearch], Awaitable[dict[str, JsonValue]]]
type Court = Literal["TA", "CAA", "CE"]
type Outcome = Literal["GRANTED", "DISMISSED"]
_COURTS: tuple[Court, ...] = ("TA", "CAA", "CE")
_OUTCOMES: tuple[tuple[Outcome, ...], ...] = ((), ("GRANTED",), ("DISMISSED",))


@dataclass(frozen=True, slots=True)
class SearchTrace:
    """Operator-only evidence. Do not send counts, cursors or filtered hits to agents."""

    question: str
    provider_filter: str
    page: int
    status: str
    admitted: tuple[str, ...]
    stage: str | None = None
    reason: str | None = None
    http_status: int | None = None
    hit_count: int | None = None
    without_canonical_id: int | None = None
    pending_identifiers: int | None = None
    admitted_ranks: tuple[int, ...] = ()


async def collect(
    question: str,
    terms: tuple[str, ...],
    cutoff: date,
    as_of: tuple[date, ...],
    pages: int,
    admitted: frozenset[str],
    refresh: Callable[[], Awaitable[None]],
    search: Search | None,
    norms: Norms | None,
) -> tuple[SearchTrace, ...]:
    """Search both directions plus unfiltered outcomes. Revalidate each exchange."""
    records: list[SearchTrace] = []

    async def dispatch(
        label: str,
        page: int,
        last: bool,
        send: Callable[[], Awaitable[dict[str, JsonValue]]],
    ) -> str | None:
        await refresh()
        stage = reason = None
        http_status = None
        try:
            result = await send()
        except MCPUnavailable as error:
            stage, reason, http_status = delegated_failure(error)
            result = {"status": "unavailable"}
        await refresh()
        hits = result.get("hits")
        cursor = result.get("next_cursor")
        selected: tuple[str, ...] = ()
        hit_count = missing = pending = None
        ranks: tuple[int, ...] = ()
        status = "invalid_response"
        next_page = None
        if result.get("status") in (
            "unavailable",
            "rate_limited",
            "invalid_filters",
            "not_found",
        ):
            status = str(result["status"])
            if stage is None:
                stage, reason, http_status = safe_failure(
                    result.get("stage", "provider_result"),
                    result.get("reason", status),
                    result.get("http_status"),
                )
        elif isinstance(hits, list) and all(
            isinstance(hit, dict) for hit in hits
        ):
            # Pagination and admission are independent. Retain only aggregate
            # counts for withheld leads, never their identifiers or excerpts.
            groups = tuple(lead_ids({"hits": [hit]}) for hit in hits)
            identifiers = {key for group in groups for key in group}
            selected = tuple(sorted(identifiers & admitted))
            hit_count = len(groups)
            missing = sum(not group for group in groups)
            pending = len(identifiers - admitted)
            ranks = tuple(
                rank
                for rank, group in enumerate(groups, 1)
                if not admitted.isdisjoint(group)
            )
            status = (
                "reviewed"
                if selected
                else ("no_admitted_match" if hits else "empty")
            )
            if cursor is not None:
                if isinstance(cursor, str) and 0 < len(cursor) <= 4096:
                    next_page = cursor
                    if last:
                        status = "partial"
                else:
                    status = "invalid_cursor"
        records.append(
            SearchTrace(
                question,
                label,
                page,
                status,
                selected,
                stage,
                reason,
                http_status,
                hit_count=hit_count,
                without_canonical_id=missing,
                pending_identifiers=pending,
                admitted_ranks=ranks,
            )
        )
        return next_page

    for index, term in enumerate(terms):
        if norms is not None:
            for day in as_of:
                norm = NormSearch(query=term, as_of=day, limit=20)
                await dispatch(
                    f"{index}:norm:{day}",
                    1,
                    True,
                    lambda request=norm: norms(request),
                )
        if search is None:
            continue
        for court in _COURTS:
            for outcome in _OUTCOMES:
                label = f"{index}:{court}:{','.join(outcome) or 'ALL'}"
                cursor = None
                seen: set[str] = set()
                for page in range(1, pages + 1):
                    request = DecisionSearch(
                        query=term,
                        mode="lexical",
                        date_to=cutoff - timedelta(days=1),
                        jurisdiction_type=(court,),
                        solution=outcome,
                        ai_rerank=False,
                        cursor=cursor,
                    )
                    cursor = await dispatch(
                        label,
                        page,
                        page == pages,
                        lambda request=request: search(request),
                    )
                    if cursor is None:
                        break
                    if cursor in seen:
                        records.append(
                            SearchTrace(
                                question, label, page, "cursor_loop", ()
                            )
                        )
                        break
                    seen.add(cursor)
    return tuple(records)
