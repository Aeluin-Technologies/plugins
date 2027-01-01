"""Resolve previously served and current exhibits against the live case graph."""

import re
from dataclasses import dataclass
from datetime import date

from galadril_plugin_sdk.instances import Instance, InstanceId
from galadril_plugins.contentieux_administratif.pleadings.details import (
    print_paragraphs,
)
from galadril_plugins.contentieux_administratif.pleadings.graph import (
    Evidence,
    one,
    text,
)
from galadril_plugins.law.writing import (
    ANCHOR,
    FilingText,
    Narrative,
    Page,
    Passage,
    Record,
    literal,
)
from pydantic import Field


class ExhibitCheck(Record):
    """Owner-provided pin after opening the original, never a writer assertion.

    An earlier exhibit additionally requires its communication date and party.
    An exhibit number alone has no authority across filings.
    """

    exhibit: InstanceId
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    pages: int = Field(ge=1)
    party: InstanceId | None = None
    communicated_on: date | None = None


@dataclass(frozen=True, slots=True)
class Scope:
    """An authenticated and selected author, case and procedural instance."""

    case: str
    proceeding: str
    filing: str
    author: str
    day: date


async def _previous(
    evidence: Evidence, scope: Scope, filing: str, check: ExhibitCheck
) -> Instance:
    if (
        filing == scope.filing
        or not check.party
        or not check.communicated_on
        or check.communicated_on > scope.day
    ):
        raise ValueError("Missing or future service")
    case = {"source": scope.case, "proceeding": scope.proceeding}
    one(await evidence.links("CaseFilings", target=filing, **case))
    prior = await evidence.entity(filing, "Filing")
    if len(prior.body.documents) != 1:
        raise ValueError("Missing earlier pleading")
    if not await evidence.links(
        "CasePositions", filing=filing, party=check.party, **case
    ):
        raise ValueError("Missing earlier author")
    if check.party != scope.author:
        parties = (
            *await evidence.targets(
                "ProceedingClaimants", "Party", source=scope.proceeding
            ),
            *await evidence.targets(
                "ProceedingDefendants", "Party", source=scope.proceeding
            ),
        )
        if check.party not in {row.instance_id for row in parties}:
            raise ValueError("Unknown earlier party")
    rows = await evidence.targets(
        "CaseExhibits", "Exhibit", filing=filing, **case
    )
    return one(tuple(row for row in rows if row.instance_id == check.exhibit))


@dataclass(frozen=True, slots=True, repr=False)
class _Reference:
    display: str
    document: str


async def _page(
    page: Page,
    evidence: Evidence,
    scope: Scope,
    exhibits: dict[str, Instance],
    pins: dict[str, ExhibitCheck],
    issues: set[str],
) -> _Reference:
    check = pins.get(page.exhibit)
    if page.filing is not None:
        if check is None or page.exhibit in exhibits:
            raise ValueError("Unverified earlier production")
        row = await _previous(evidence, scope, page.filing, check)
    else:
        if page.exhibit not in exhibits:
            raise ValueError("Unfiled evidence")
        row = exhibits[page.exhibit]
    if check is None:
        issues.add("unverified.page")
    elif (
        text(row, "fingerprint") != check.fingerprint or page.page > check.pages
    ):
        raise ValueError("Changed original or page outside document")
    number = text(row, "number")
    if not re.fullmatch(r"[1-9][0-9]{0,3}", number):
        raise ValueError("Invalid printed exhibit number")
    document = one(row.body.documents)
    if page.filing is None:
        return _Reference(f"[piece:{number}:{page.page}]", document)
    if check is None or not check.party:
        raise ValueError("Unconfirmed earlier author")
    if check.party == scope.author:
        return _Reference(
            f"pièce n° {number} déjà produite, p. {page.page}", document
        )
    # Another party on the same side is not necessarily the opponent.
    party = await evidence.entity(check.party, "Party")
    return _Reference(
        f"{literal(text(party, 'name'))}, pièce n° {number}, p. {page.page}",
        document,
    )


def _paragraph(
    paragraph: Passage,
    pages: dict[Page, _Reference],
    labels: dict[str, str],
    numbers: set[str],
    pinpoints: set[tuple[str, str, str]],
) -> str:
    citations = {value: key for key, value in labels.items()}
    if (
        len(citations) != len(labels)
        or not set(paragraph.authorities) <= citations.keys()
    ):
        raise ValueError("Unverified legal basis")

    for key, locator in zip(
        paragraph.authorities, paragraph.locators, strict=False
    ):
        if locator:
            if (key, citations[key], locator) not in pinpoints:
                raise ValueError("Unreviewed pinpoint")
            citations[key] += ", " + locator
    local = {citations[k]: k for k in paragraph.authorities}
    if any("(" + label + ")" in paragraph.text for label in (*labels, *local)):
        raise ValueError("Unbound literal authority")

    def expand(match: re.Match[str]) -> str:
        index = int(match[2]) - 1
        value = (
            citations[paragraph.authorities[index]]
            if match[1] == "a"
            else pages[paragraph.pages[index]].display
        )
        left = match.string[: match.start()]
        right = match.string[match.end() :]
        if left.endswith("(") and right.startswith(")"):
            return value
        return (
            ("" if not left or left[-1].isspace() else " ") + "(" + value + ")"
        )

    normalized = re.sub(
        r"(?<=\w)\.\s*((?:\[[ap][1-9]\d*\]\s*)+)$",
        lambda m: " " + m[1].rstrip() + ".",
        paragraph.text,
    )
    # Move a sentence stop across a whole run of anchors, never across prose
    # or after a capital initial such as “M.” in an anonymized party name.
    normalized = re.sub(
        r"(?<=[a-zà-öø-ÿ0-9])(?<!\betc)\.\s+"
        r"(\[[ap][1-9]\d*\](?:\s*\[[ap][1-9]\d*\])*)(?=\s+[A-ZÀ-ÖØ-Þ])",
        r" \1.",
        normalized,
    )
    # A standalone long extract and its own locator use CitationPiece.
    block = re.fullmatch(r"(«[^«»]+»)\s+\[p1\]", normalized)
    if (
        block
        and len(block[1][1:-1].strip()) > 320
        and paragraph.pages[0].filing is None
    ):
        normalized = block[1] + " " + pages[paragraph.pages[0]].display
    rendered = ANCHOR.sub(expand, normalized)
    result = print_paragraphs(rendered, local, numbers)
    if result.startswith("||C|") and len(paragraph.named_pages) > 1:
        raise ValueError("A standalone extract can name only its own page")
    for ordinal in () if result.startswith("||C|") else paragraph.named_pages:
        link = pages[paragraph.pages[ordinal - 1]].display
        match = re.fullmatch(r"\[piece:(\d+):(\d+)\]", link)
        if not match:
            raise ValueError("Unbound principal exhibit")
        tag = f"|{match[1]}|{match[2]}||"
        if result.count("||P" + tag) != 1:
            raise ValueError("Ambiguous principal exhibit locator")
        result = result.replace("||P" + tag, "||I" + tag)
    for key in paragraph.authorities:
        if f"|{key}|" not in result:
            raise ValueError("Unprinted authority")
    return result


def _check_sources(
    fact: Narrative,
    timeline: dict[str, Instance],
    pages: dict[Page, _Reference],
) -> None:
    documents = {pages[source].document for source in fact.pages}
    linked: set[str] = set()
    for event in fact.events:
        if event not in timeline or not documents.intersection(
            timeline[event].body.documents
        ):
            raise ValueError("Missing narrative provenance")
        linked.update(timeline[event].body.documents)
    if not documents <= linked:
        raise ValueError("Unrelated narrative evidence")


async def project(
    prose: FilingText,
    evidence: Evidence,
    scope: Scope,
    exhibits: tuple[Instance, ...],
    events: tuple[Instance, ...],
    labels: dict[str, str],
    checks: tuple[ExhibitCheck, ...],
    pinpoints: set[tuple[str, str, str]],
    issues: set[str],
    *,
    letter: bool = False,
) -> tuple[str, str]:
    """Preserve authored order and fail on unbound facts or dropped authority pins."""
    pins = {check.exhibit: check for check in checks}
    if len(pins) != len(checks):
        raise ValueError("Ambiguous page checks")
    inventory = {row.instance_id: row for row in exhibits}
    numbers = {text(row, "number") for row in exhibits}
    timeline = {row.instance_id: row for row in events}
    pages: dict[Page, _Reference] = {}
    passages = [p for ground in prose.grounds for p in ground.paragraphs]
    if {key for p in passages for key in p.authorities} != set(labels.values()):
        raise ValueError("Missing or unverified public authority")
    for paragraph in (*prose.narrative, *passages):
        for page in paragraph.pages:
            if page not in pages:
                pages[page] = await _page(
                    page, evidence, scope, inventory, pins, issues
                )
    facts: list[str] = []
    for fact in prose.narrative:
        _check_sources(fact, timeline, pages)
        facts.append("0|" + _paragraph(fact, pages, labels, numbers, pinpoints))
    discussion: list[str] = []
    for ground in prose.grounds:
        if letter and ground.new:
            raise ValueError("New ground in correspondence")
        if not letter:
            discussion.append(
                ("[moyen-nouveau]" if ground.new else "[moyen]")
                + ground.heading
            )
        discussion.extend(
            _paragraph(p, pages, labels, numbers, pinpoints)
            for p in ground.paragraphs
        )
    return "\n\n".join(facts), "\n\n".join(discussion)
