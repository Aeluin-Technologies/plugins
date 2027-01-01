"""Resolve previously served and current exhibits against the live case graph."""

import re
from collections import Counter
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


type _Inventories = dict[tuple[str, str], dict[str, Instance]]


async def _inventory(
    evidence: Evidence, scope: Scope, filing: str, party: str
) -> dict[str, Instance]:
    """Bind the whole inventory to a verified filing and author for one projection."""
    case = {"source": scope.case, "proceeding": scope.proceeding}
    one(await evidence.links("CaseFilings", target=filing, **case))
    prior = await evidence.entity(filing, "Filing")
    if len(prior.body.documents) != 1:
        raise ValueError("Missing earlier pleading")
    if not await evidence.links(
        "CasePositions", filing=filing, party=party, **case
    ):
        raise ValueError("Missing earlier author")
    if party != scope.author:
        parties = (
            *await evidence.targets(
                "ProceedingClaimants", "Party", source=scope.proceeding
            ),
            *await evidence.targets(
                "ProceedingDefendants", "Party", source=scope.proceeding
            ),
        )
        if party not in {row.instance_id for row in parties}:
            raise ValueError("Unknown earlier party")
    rows = await evidence.targets(
        "CaseExhibits", "Exhibit", filing=filing, **case
    )
    return {row.instance_id: row for row in rows}


async def _previous(
    evidence: Evidence,
    scope: Scope,
    filing: str,
    check: ExhibitCheck,
    served: _Inventories,
) -> Instance:
    if (
        filing == scope.filing
        or not check.party
        or not check.communicated_on
        or check.communicated_on > scope.day
    ):
        raise ValueError("Missing or future service")
    key = (filing, check.party)
    if key not in served:
        served[key] = await _inventory(evidence, scope, filing, check.party)
    row = served[key].get(check.exhibit)
    if row is None:
        raise ValueError("Exhibit outside earlier production")
    return row


@dataclass(frozen=True, slots=True, repr=False)
class _Reference:
    display: str
    document: str
    length: int | None


async def _page(
    page: Page,
    evidence: Evidence,
    scope: Scope,
    exhibits: dict[str, Instance],
    pins: dict[str, ExhibitCheck],
    served: _Inventories,
    issues: set[str],
) -> _Reference:
    check = pins.get(page.exhibit)
    if page.filing is not None:
        if check is None or page.exhibit in exhibits:
            raise ValueError("Unverified earlier production")
        row = await _previous(evidence, scope, page.filing, check, served)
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
    length = check.pages if check else None
    if page.filing is None:
        return _Reference(f"[piece:{number}:{page.page}]", document, length)
    if check is None or not check.party:
        raise ValueError("Unconfirmed earlier author")
    if check.party == scope.author:
        return _Reference(
            f"pièce n° {number} déjà produite, p. {page.page}", document, length
        )
    # Another party on the same side is not necessarily the opponent.
    party = await evidence.entity(check.party, "Party")
    return _Reference(
        f"{literal(text(party, 'name'))}, pièce n° {number}, p. {page.page}",
        document,
        length,
    )


_PIN = r"\[p[1-9]\d*\]"
_RUN = rf"{_PIN}(?:\s*{_PIN})*"
_GROUP = re.compile(
    rf"(?:\({_RUN}\)|{_PIN})(?:\s*(?:\({_RUN}\)|{_PIN}))*|\[a[1-9]\d*\]"
)


_CURRENT = r"\|\|([PI])\|(\d+)\|(\d+|-)\|\|"


def _merge_pages(value: str) -> str:
    """Merge only adjacent groups of current exhibit pins after every page was checked."""

    def merge(match: re.Match[str]) -> str:
        by_number: dict[str, dict[str, None]] = {}
        featured: set[str] = set()
        for mark in re.finditer(_CURRENT, match[0]):
            kind, number, page = mark.groups()
            by_number.setdefault(number, {})[page] = None
            if kind == "I":
                featured.add(number)
        return " ; ".join(
            f"||{'I' if n in featured else 'P'}|{n}|{', '.join(pages)}||"
            for n, pages in by_number.items()
        )

    return re.sub(rf"{_CURRENT}(?: ; {_CURRENT})+", merge, value)


def _references(
    text_value: str,
    paragraph: Passage,
    pages: dict[Page, _Reference],
    citations: dict[str, str],
    local: dict[str, str],
    numbers: set[str],
) -> str:
    """Group only structured anchors, never adjacent prose or legal authorities.

    Pinpoints stay in GOL. Keep them on paper for multi-page extracts, multiple pages
    of the same exhibit, and any source whose length is unknown or over five.
    """
    refs = tuple(pages[p] for p in paragraph.pages)
    counts = Counter(ref.document for ref in refs)
    compact = {
        index
        for index, ref in enumerate(refs, 1)
        if ref.length is not None
        and ref.length <= 5
        and (ref.length == 1 or "«" not in text_value)
        and counts[ref.document] == 1
    }
    named = paragraph.named_pages
    display = 0

    def group(match: re.Match[str]) -> str:
        nonlocal display
        left = match.string[: match.start()]
        right = match.string[match.end() :]
        values: list[str] = []
        for anchor in ANCHOR.finditer(match[0]):
            ordinal = int(anchor[2])
            if anchor[1] == "a":
                values.append(citations[paragraph.authorities[ordinal - 1]])
                continue
            if (
                named == (ordinal,)
                and counts[refs[ordinal - 1].document] == 1
                and right in ("", ".", "!", "?")
                and not left.endswith("(")
            ):
                display = ordinal
                continue
            ref = refs[ordinal - 1]
            link = ref.display
            if ordinal in compact:
                link = re.sub(r", p\. [0-9]+$", "", link)
            values.append(link)
        if not values:
            return ""
        joined = " ; ".join(values)
        if left.endswith("(") and right.startswith(")"):
            return joined
        return (
            ("" if not left or left[-1].isspace() else " ") + "(" + joined + ")"
        )

    rendered = _GROUP.sub(group, text_value)
    if display:
        rendered = re.sub(r"\s+([.!?]?)$", r"\1", rendered)
    result = print_paragraphs(rendered, local, numbers)
    if result.startswith("||C|"):
        if len(named) > 1:
            raise ValueError("A standalone extract can name only its own page")
        return result
    for ordinal, ref in enumerate(refs, 1):
        if paragraph.pages[ordinal - 1].filing is not None:
            continue
        pin = re.fullmatch(r"\[piece:(\d+):(\d+)\]", ref.display)
        if not pin:
            raise ValueError("Unbound exhibit")
        number, page = pin.groups()
        original = f"||P|{number}|{page}||"
        if ordinal in compact:
            page = "-"
        if ordinal == display:
            result += f"||D|{number}|{page}||"
        else:
            if ordinal in named and result.count(original) != 1:
                raise ValueError("Ambiguous principal exhibit locator")
            kind = "I" if ordinal in named else "P"
            result = result.replace(original, f"||{kind}|{number}|{page}||")
    return _merge_pages(result)


_INLINE = re.compile(r"\[i[1-9]\d*\](?: +\[i[1-9]\d*\])*")
_END = re.compile(r"\(\[a([1-9]\d*)\]\)|\[a([1-9]\d*)\]")


def _placements(paragraph: Passage) -> str:
    """An explicit inline ordinal takes precedence over its redundant trailing marker."""
    inline = {
        paragraph.authorities[int(m[2]) - 1]
        for m in ANCHOR.finditer(paragraph.text)
        if m[1] == "i"
    }
    seen: set[str] = set()

    def retain(match: re.Match[str]) -> str:
        key = paragraph.authorities[int(match[1] or match[2]) - 1]
        if key in inline or key in seen:
            return ""
        seen.add(key)
        return match[0]

    value = _END.sub(retain, paragraph.text)
    if value != paragraph.text:
        value = re.sub(r" {2,}(?=\[[ap])", " ", value)
    return (
        re.sub(r" +([.,])", r"\1", value).rstrip()
        if value != paragraph.text
        else value
    )


def _inline(
    text_value: str,
    paragraph: Passage,
    citations: dict[str, str],
    local: dict[str, str],
) -> str:
    """Render only validated anchors through the same trusted grouping and link generator."""

    def insert(match: re.Match[str]) -> str:
        keys = [
            paragraph.authorities[int(m[2]) - 1]
            for m in ANCHOR.finditer(match[0])
        ]
        labels = " ".join("(" + citations[key] + ")" for key in keys)
        grouped = print_paragraphs(labels, local, set())
        if not grouped.startswith("(") or not grouped.endswith(")"):
            raise ValueError("Unbound inline citation")
        core = grouped[1:-1]
        for key in keys:
            if key.startswith("LEGIARTI"):
                core = core.replace(f"||N|{key}|art. ", f"||N|{key}|")
        return core

    return _INLINE.sub(insert, text_value)


def project_paragraph(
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

    normalized = re.sub(
        r"(?<=\w)\.\s*((?:\[[ap][1-9]\d*\]\s*)+)$",
        lambda m: " " + m[1].rstrip() + ".",
        _placements(paragraph),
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
    result = _references(
        normalized, paragraph, pages, citations, local, numbers
    )
    result = _inline(result, paragraph, citations, local)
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
    served: _Inventories = {}
    pages: dict[Page, _Reference] = {}
    passages = [p for ground in prose.grounds for p in ground.paragraphs]
    if {key for p in passages for key in p.authorities} != set(labels.values()):
        raise ValueError("Missing or unverified public authority")
    for paragraph in (*prose.narrative, *passages):
        for page in paragraph.pages:
            if page not in pages:
                pages[page] = await _page(
                    page, evidence, scope, inventory, pins, served, issues
                )
    facts: list[str] = []
    for fact in prose.narrative:
        _check_sources(fact, timeline, pages)
        facts.append(
            "0|" + project_paragraph(fact, pages, labels, numbers, pinpoints)
        )
    discussion: list[str] = []
    section = None
    for ground in prose.grounds:
        if ground.section and ground.section != section:
            if letter:
                raise ValueError("Unexpected heading in correspondence")
            section = ground.section
            discussion.append("[partie]" + section)
        if letter and ground.new:
            raise ValueError("New ground in correspondence")
        if not letter:
            discussion.append(
                ("[moyen-nouveau]" if ground.new else "[moyen]")
                + ground.heading
            )
        discussion.extend(
            project_paragraph(p, pages, labels, numbers, pinpoints)
            for p in ground.paragraphs
        )
    return "\n\n".join(facts), "\n\n".join(discussion)
