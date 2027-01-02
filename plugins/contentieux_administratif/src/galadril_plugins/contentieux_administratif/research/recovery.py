"""Recover statutory metadata from bounded, host-authorized PISTE consultations.

Search results and article notes are leads. A reviewer selects the relevant enacting
provision and, where needed, the consolidated transition before sealing the plan.
Only identifiers cross the transport. No question or participant is sent to PISTE.
"""

import hashlib
import json
import re
from collections.abc import Awaitable, Callable, Iterator
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from .applicability import Assessment, Check
from .piste_api import PisteUnavailable
from .piste_references import normalize_passage, official_date

type Fetch = Callable[[str], Awaitable[dict[str, JsonValue]]]
type OfficialId = Annotated[str, Field(pattern=r"^JORFTEXT[0-9]{12}$")]
type ArticleId = Annotated[str, Field(pattern=r"^LEGIARTI[0-9]{12}$")]


class Plan(BaseModel):
    """Reviewer-selected official references, outside the model's authority."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    creator: OfficialId | None = None
    provision: Annotated[str, Field(pattern=r"^JORFARTI[0-9]{12}$")] | None = (
        None
    )
    transition: ArticleId | None = None
    reviewed_transition: (
        Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None
    ) = None


def _articles(
    value: dict[str, JsonValue], depth: int = 0
) -> Iterator[dict[str, JsonValue]]:
    if depth > 16:
        raise ValueError("Invalid source hierarchy")
    entries = value.get("articles")
    if isinstance(entries, list):
        for item in entries:
            if isinstance(item, dict):
                yield item
    branches = value.get("sections")
    if isinstance(branches, list):
        for section in branches:
            if isinstance(section, dict):
                yield from _articles(section, depth + 1)


def _literal(s: str) -> str:
    return re.sub(r"\s+([.,])", r"\1", normalize_passage(s))


def passage_digest(text: str) -> str:
    """Bind the unabridged version, independently of HTML layout."""
    return hashlib.sha256(_literal(text).encode()).hexdigest()


def _rows(data: dict[str, JsonValue], key: str) -> list[dict[str, JsonValue]]:
    rows = data.get(key)
    return (
        [r for r in rows if isinstance(r, dict)]
        if isinstance(rows, list)
        else []
    )


async def _read(
    fetch: Fetch, key: str
) -> tuple[dict[str, JsonValue], str] | None:
    try:
        record = await fetch(key)
    except (PisteUnavailable, TimeoutError):
        return None
    data = record.get("data")
    if (
        record.get("provider") != "legifrance"
        or record.get("operation") != "consult"
        or record.get("id") != key
        or not isinstance(data, dict)
    ):
        return None
    digest = hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    if digest != record.get("sha256"):
        return None
    if key.startswith("LEGIARTI"):
        art = data.get("article")
        if not isinstance(art, dict) or art.get("id") != key:
            return None
        return art, digest
    return (data, digest) if data.get("cid") == key else None


def _start(article: dict[str, JsonValue]) -> date | None:
    return official_date(article.get("dateDebut"))


def _publication(data: dict[str, JsonValue]) -> date | None:
    return official_date(data.get("dateParution"))


async def _transition(fetch: Fetch, plan: Plan) -> list[Check]:
    key = plan.transition
    if not key:
        return []
    read = await _read(fetch, key)
    if read is None:
        return [Check(kind="transition", identifier=key, outcome="unavailable")]
    article, digest = read
    context = article.get("context")
    parents = _rows(context, "titreTxt") if isinstance(context, dict) else []
    bound = plan.creator is not None and any(
        p.get("cid") == plan.creator for p in parents
    )
    text = article.get("texte")
    reviewed = (
        isinstance(text, str)
        and passage_digest(text) == plan.reviewed_transition
    )
    checks: list[Check] = []
    for link in _rows(article, "lienModifications")[:8]:
        cid = link.get("textCid")
        if (
            not isinstance(cid, str)
            or not re.fullmatch("JORFTEXT[0-9]{12}", cid)
            or link.get("linkOrientation") != "source"
        ):
            continue
        change = await _read(fetch, cid)
        if not change:
            checks.append(
                Check(kind="amendment", identifier=cid, outcome="unavailable")
            )
            continue
        decree, pin = change
        day = _publication(decree)
        matched = (
            day is not None
            and day == official_date(link.get("datePubliTexte"))
            and any(
                row.get("num") == link.get("articleNum")
                and isinstance(row.get("content"), str)
                for row in _articles(decree)
            )
        )
        checks.append(
            Check(
                kind="amendment",
                identifier=cid,
                outcome="matched" if matched else "conflict",
                digest=pin,
                available_on=day,
            )
        )
    dates = [c.available_on for c in checks if c.available_on]
    checks.append(
        Check(
            kind="transition",
            identifier=key,
            outcome="matched" if bound and reviewed else "unresolved",
            digest=digest,
            available_on=max(dates) if dates else None,
        )
    )
    return checks


def _origin(article: dict[str, JsonValue]) -> tuple[str, str] | None:
    """Follow a single unambiguous inbound creation or amendment, never a citation."""
    links = {
        (cid, number)
        for link in _rows(article, "lienModifications")
        if (
            link.get("linkOrientation") == "source"
            and link.get("linkType")
            in ("CREATION", "MODIFICATION", "CODIFICATION")
            or link.get("linkOrientation") == "cible"
            and link.get("linkType") in ("CREE", "MODIFIE")
        )
        and isinstance(cid := link.get("textCid"), str)
        and re.fullmatch("JORFTEXT[0-9]{12}", cid)
        and isinstance(number := link.get("articleNum"), str)
        and number.strip()
    }
    return next(iter(links)) if len(links) == 1 else None


async def recover(
    seed: Assessment, fetch: Fetch, plan: Plan | None = None
) -> Assessment:
    """Return a new reviewed candidate. Never supply an access proof or move a cutoff."""
    plan = plan or Plan()
    read = await _read(fetch, seed.identifier)
    checks = list(seed.checks)
    if not read:
        checks.append(
            Check(
                kind="chronology",
                identifier=seed.identifier,
                outcome="unavailable",
            )
        )
        return seed.model_copy(update={"checks": tuple(checks)})
    article, pin = read
    body = article.get("texte")
    if (
        not isinstance(body, str)
        or not body.strip()
        or (seed.passage and seed.passage != passage_digest(body))
    ):
        checks.append(
            Check(
                kind="chronology",
                identifier=seed.identifier,
                outcome="conflict",
                digest=pin,
            )
        )
        return seed.model_copy(update={"checks": tuple(checks)})
    versions = [
        a
        for a in _rows(article, "articleVersions")
        if a.get("id") == seed.identifier
    ]
    starts = {d for a in [article, *versions] if (d := _start(a))}
    if seed.start:
        starts.add(seed.start)
    checks.append(
        Check(
            kind="chronology",
            identifier=seed.identifier,
            outcome="conflict" if len(starts) > 1 else "matched",
            digest=pin,
        )
    )
    start = next(iter(starts)) if len(starts) == 1 else seed.start
    end = official_date(article.get("dateFin"))
    opened = end == date(2999, 1, 1) and article.get("etat") == "VIGUEUR"
    if opened:
        end = None
    if (seed.end and (opened or end and seed.end != end)) or (
        seed.open_end and end
    ):
        checks.append(
            Check(
                kind="chronology",
                identifier=seed.identifier,
                outcome="conflict",
                digest=pin,
            )
        )
        end, opened = seed.end, seed.open_end
    publication = seed.published
    automatic = _origin(article) if not plan.creator else None
    creator = plan.creator or (automatic[0] if automatic else None)
    if creator:
        origin = await _read(fetch, creator)
        if origin is None:
            checks.append(
                Check(
                    kind="creator",
                    identifier=creator,
                    outcome="unavailable",
                )
            )
        else:
            decree, digest = origin
            day = _publication(decree)
            matched = [
                identifier
                for row in _articles(decree)
                if isinstance(identifier := row.get("id"), str)
                and re.fullmatch("JORFARTI[0-9]{12}", identifier)
                and (
                    row.get("num") == automatic[1]
                    if automatic
                    else identifier == plan.provision
                )
                and isinstance(content := row.get("content"), str)
                and _literal(body) in _literal(content)
            ]
            match = len(matched) == 1
            checks.append(
                Check(
                    kind="creator",
                    identifier=creator,
                    provision=matched[0] if match else plan.provision,
                    # An amending text may contain only a word substitution.
                    # Failure to reconstruct the consolidated text from it is
                    # not a contradiction of the official version.
                    outcome="matched"
                    if match
                    else "unresolved"
                    if automatic
                    else "conflict",
                    digest=digest,
                    available_on=day,
                )
            )
            if match and day:
                checks.append(
                    Check(
                        kind="publication",
                        identifier=creator,
                        outcome="matched"
                        if publication in (None, day)
                        else "conflict",
                        digest=digest,
                        available_on=day,
                    )
                )
                publication = publication or day
    elif publication is None:
        checks.append(
            Check(
                kind="creator", identifier=seed.identifier, outcome="unresolved"
            )
        )
    checks.extend(await _transition(fetch, plan))
    uncertainty = seed.uncertainty
    notice = article.get("nota")
    if (
        not plan.transition
        and isinstance(notice, str)
        and re.search(
            r"vigueur|transitoire|applicab|à compter", notice, re.IGNORECASE
        )
    ):
        checks.append(
            Check(
                kind="transition",
                identifier=seed.identifier,
                outcome="unresolved",
            )
        )
    if uncertainty == "none" and any(
        c.kind in ("transition", "amendment") and c.outcome != "matched"
        for c in checks
    ):
        uncertainty = "Portée de la disposition transitoire à confirmer."

    return Assessment.model_validate(
        {
            **seed.model_dump(),
            "checks": tuple(checks),
            "start": start,
            "end": end or seed.end,
            "open_end": opened or seed.open_end,
            "published": publication,
            "uncertainty": uncertainty,
            "passage": passage_digest(body),
        }
    )
