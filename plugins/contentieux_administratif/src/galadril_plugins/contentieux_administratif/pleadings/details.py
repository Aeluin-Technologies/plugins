"""Translate one procedural record into ordinary text for recoursadmin."""

import re
from datetime import date

from galadril_plugin_sdk.instances import Instance
from galadril_plugins.contentieux_administratif.litigation.dossier import (
    PartyKind,
    check_side,
)
from galadril_plugins.contentieux_administratif.litigation.purpose import (
    FilingKind,
)
from galadril_plugins.contentieux_administratif.litigation.reads import (
    ordered_map,
)
from galadril_plugins.contentieux_administratif.litigation.writings import (
    procedure_mode,
)
from galadril_plugins.contentieux_administratif.pleadings.graph import (
    Evidence,
    one,
    role,
    text,
)

from .consultations import is_historical, replay_version
from .opening import Opening


def document_type(
    proceeding: Instance, filing: Instance, defendant: bool
) -> dict[str, str]:
    """Restrict values interpreted by the class to its finite vocabulary."""
    procedure = procedure_mode(text(proceeding, "procedure"))
    kind = FilingKind(text(filing, "kind"))
    if kind is FilingKind.OTHER:
        raise ValueError("Unsupported filing")
    check_side(kind, defendant)
    number = text(filing, "brief_number", optional=True)
    if number and (
        kind.nature != "memoire" or not re.fullmatch(r"[1-9][0-9]{0,3}", number)
    ):
        raise ValueError("Invalid brief number")
    return {
        "procedure": procedure,
        "nature": kind.nature,
        "brief": kind.value if kind.nature == "memoire" else "",
        "brief_number": number,
        "position": "defendeur" if defendant else "requerant",
    }


async def _representation(
    evidence: Evidence,
    appearance: Instance,
    mode: str,
    kind: PartyKind | None,
    *,
    state: bool = False,
) -> str:
    """Never infer personal appearance from the absence of an agent."""
    linked = appearance.body.roles.get("representative")
    if mode == "self_represented":
        if linked:
            raise ValueError("Conflicting personal representation")
        return (
            "agissant en son nom propre, sans avocat"
            if kind is PartyKind.NATURAL
            else ""
        )
    if not linked and mode in {"", "other"}:
        return ""
    representative = await evidence.entity(
        role(appearance, "representative"), "Party"
    )
    name = text(representative, "name")
    match mode:
        case "counsel":
            return "ayant pour avocat " + name
        case "agent":
            return "ayant pour mandataire " + name
        case "statutory_representative":
            if kind is PartyKind.LEGAL:
                return (
                    "représenté par " if state else "représentée par "
                ) + name
            return "ayant pour représentant légal " + name
        case "" | "other":
            return "représentation par " + name
        case _:
            raise ValueError("Invalid representation")


async def _capacity(
    evidence: Evidence,
    appearance: Instance,
    *,
    opponent: bool,
    address: str,
    intro: str,
    kind: PartyKind | None,
    state: bool = False,
) -> str:
    capacity = await evidence.entity(
        role(appearance, "capacity"), "Participation"
    )
    quality = text(capacity, "quality")
    if opponent and quality.casefold() in {
        "partie défenderesse",
        "défenderesse",
        "défendeur",
    }:
        quality = ""
    mode = text(capacity, "representation", optional=True)
    representation = await _representation(
        evidence, appearance, mode, kind, state=state
    )
    location = " ".join(filter(None, (intro, address))) if address else ""
    return ", ".join(filter(None, (quality, location, representation)))


def postal_address(party: Instance) -> str:
    """Treat blank and diagnostic literals as missing, never as reviewed GOL data."""
    raw = party.body.fields.get("public_postal_address")
    if isinstance(raw, str) and (
        not raw.strip() or raw.strip().startswith("[")
    ):
        return ""
    return text(party, "public_postal_address", optional=True)


async def parties(
    evidence: Evidence,
    proceeding: str,
    author: str,
    filing: Instance,
    issues: set[str],
    opening: Opening | None,
    day: date,
    *,
    claimants: tuple[Instance, ...],
    defendants: tuple[Instance, ...],
) -> dict[str, str]:
    """Resolve the signing side and keep the signatory's identity out of plain variables."""
    claimant_ids = {row.instance_id for row in claimants}
    defendant_ids = {row.instance_id for row in defendants}
    if (
        not claimants
        or not defendants
        or claimant_ids & defendant_ids
        or author not in claimant_ids | defendant_ids
    ):
        raise ValueError("Incomplete or conflicting party roles")
    appearances = await evidence.links("Appearance", proceeding=proceeding)
    defendant = author in defendant_ids
    details = document_type(
        await evidence.entity(proceeding, "Proceeding"), filing, defendant
    )
    initial = details["nature"] == "requete"
    checked = (
        {item.party: item for item in opening.parties}
        if opening and initial
        else {}
    )
    if initial and (
        not opening
        or len(checked) != len(opening.parties)
        or set(checked) != claimant_ids | defendant_ids
    ):
        issues.add("parties.review_required")
    appearances_by_party: dict[str, Instance] = {}
    for member in (*claimants, *defendants):
        appearance = one(
            tuple(
                item
                for item in appearances
                if role(item, "participant") == member.instance_id
            )
        )
        if author in appearance.body.roles.get("representative", ()):
            raise ValueError("Cannot publish signatory as representative")
        appearances_by_party[member.instance_id] = appearance
    capacities = await evidence.entities(
        tuple(
            (role(item, "capacity"), "Participation")
            for item in appearances_by_party.values()
        )
    )
    agents: list[tuple[str, str]] = []
    for appearance, capacity in zip(
        appearances_by_party.values(), capacities, strict=True
    ):
        if appearance.body.roles.get("representative"):
            if (
                text(capacity, "representation", optional=True)
                == "self_represented"
            ):
                raise ValueError("Conflicting personal representation")
            agents.append((role(appearance, "representative"), "Party"))
    await evidence.entities(tuple(agents))
    for side, members in (
        ("coparties", defendants if defendant else claimants),
        ("opponents", claimants if defendant else defendants),
    ):
        descriptions: list[str] = []
        names: list[str] = []
        for party in members:
            appearance = appearances_by_party[party.instance_id]
            value = text(party, "party_kind", optional=True)
            kind = PartyKind(value) if value else None
            address = (
                ""
                if party.instance_id == author or details["nature"] != "requete"
                else postal_address(party)
            )
            identity = checked.get(party.instance_id)
            intro = kind.address_intro if kind and initial else ""
            if initial:
                if not kind or kind is PartyKind.OTHER:
                    issues.add(f"{side}.nature")
                if not text(party, "name", optional=True):
                    issues.add(f"{side}.name")
                if identity and identity.valid(party, kind, day):
                    intro = identity.introduction
                elif opening:
                    issues.add(f"{side}.identity")
                    address = ""
            if (
                details["nature"] == "requete"
                and party.instance_id != author
                and not address
            ):
                issues.add(f"{side}.postal_address")
                intro = ""
                party_name = text(party, "name", optional=True)
                address = (
                    f"[adresse de {party_name} manquante]"
                    if party_name
                    else "[adresse postale à vérifier]"
                )
                issues.add(f"party.{party.instance_id}.postal_address")
            if kind is PartyKind.LEGAL and not appearance.body.roles.get(
                "representative"
            ):
                issues.add(f"{side}.representation")
            quality = await _capacity(
                evidence,
                appearance,
                opponent=side == "opponents",
                state=identity is not None
                and identity.nature == "state"
                and identity.valid(party, kind, day),
                kind=kind,
                address=address,
                intro=intro,
            )
            if party.instance_id == author:
                details["quality"] = quality
                details["address_intro"] = intro
            else:
                name = (
                    text(party, "name", optional=True) or "Identité à confirmer"
                )
                names.append(name)
                descriptions.append(", ".join(filter(None, (name, quality))))
        details[
            "opponent_names" if side == "opponents" else "coparty_names"
        ] = " et ".join(names)
        details[side] = "\n\n".join(descriptions)
    return details


def _date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Invalid source date") from None
    if parsed.isoformat() != value:
        raise ValueError("Noncanonical source date")
    return parsed


def event_day(entry: Instance) -> date:
    """Parse a canonical calendar date without exposing the source on failure."""
    return _date(text(entry, "occurred_on"))


def challenged(acts: tuple[Instance, ...], procedure: str) -> str:
    """Require the challenged act for annulment and suspension requests."""
    if not acts and procedure in {"rep", "suspension"}:
        raise ValueError("Missing contested act")
    labels: list[str] = []
    for act in acts:
        title = text(act, "title")
        on = text(act, "date", optional=True)
        if on:
            day = _date(on)
            if not _has_date(title, day):
                title += f" du {written_date(day)}"
        labels.append(title)
    return ". ".join(labels)


def subject_line(
    title: str,
    acts: tuple[Instance, ...],
    procedure: str,
    kind: str = "requete",
) -> str:
    """Complete an existing subject without appending another copy of a dated act."""
    if kind != "requete":
        return title
    missing: list[str] = []
    for act in acts:
        name = text(act, "title")
        on = text(act, "date", optional=True)
        if name.casefold() not in title.casefold():
            missing.append(challenged((act,), procedure))
        elif on and not _has_date(title, _date(on)):
            title += f" (acte du {written_date(_date(on))})"
    return " — ".join((title, *missing))


_WORK_REFERENCE = re.compile(r"(?<!\w)[MD][0-9]{2}(?!\w)", re.IGNORECASE)
_FILE_LABEL = re.compile(
    r"(?i)(?:\.(?:docx?|png|pdf|jpe?g|eml|odt)$|^pièce\s+(?:n[°ºo]?\s*)?\d+\b|^(?:scan|img|dsc)[ _-]*\d)"
)
_VAGUE_AMOUNT = re.compile(
    r"(?i)\bune somme (?:au titre|à déterminer|non (?:chiffrée|précisée))\b"
)


def check_pleading_text(variables: dict[str, str]) -> None:
    """Fail before review and compilation. Never rewrite a signed request silently."""
    for name in ("subject", "contested", "facts", "body", "relief", "exhibits"):
        if _WORK_REFERENCE.search(variables[name]):
            raise ValueError(f"Unresolved working reference in {name}")
    if _VAGUE_AMOUNT.search(" ".join(variables["relief"].split())):
        raise ValueError("Unspecified monetary request")


def _production_label(exhibit: Instance, signed_on: date) -> str:
    """Keep unknown dates blank, even when the document itself has a date."""
    produced = text(exhibit, "produced_on", optional=True)
    if not produced:
        return ""
    if _date(produced) > signed_on:
        raise ValueError("Unconfirmed future exhibit production")
    return "|" + produced


def inventory(
    exhibits: tuple[Instance, ...], *, initial: bool, signed_on: date
) -> str:
    """Preserve continuous filing numbers and only explicitly sourced production dates."""
    labels: dict[int, str] = {}
    for exhibit in exhibits:
        if not exhibit.body.documents:
            raise ValueError("Exhibit requires a live Library attachment")
        raw = text(exhibit, "number")
        if not re.fullmatch(r"[1-9][0-9]{0,3}", raw) or int(raw) in labels:
            raise ValueError("Invalid exhibit number")
        title = text(exhibit, "title")
        if _FILE_LABEL.search(title.strip()):
            raise ValueError("Expected a descriptive exhibit title")
        labels[int(raw)] = (
            f"{raw}{_production_label(exhibit, signed_on)}. {title}"
        )
    start = 1 if initial else min(labels, default=1)
    if sorted(labels) != list(range(start, start + len(labels))):
        raise ValueError("Discontinuous inventory")
    return "\n\n".join(labels[number] for number in sorted(labels))


_MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


def written_date(day: date) -> str:
    """Use the civil date rather than a numeric technical serialization."""
    ordinal = "1er" if day.day == 1 else str(day.day)
    return f"{ordinal} {_MONTHS[day.month - 1]} {day.year}"


def _has_date(value: str, day: date) -> bool:
    return any(
        re.search(r"(?<!\d)" + re.escape(label) + r"(?!\d)", value.casefold())
        for label in (
            written_date(day),
            day.strftime("%d/%m/%Y"),
            day.isoformat(),
        )
    )


def chronology(
    entries: tuple[Instance, ...], exhibits: tuple[Instance, ...]
) -> str:
    """Preserve legacy statements verbatim. Their dates control order only."""
    numbers: dict[str, str] = {}
    for exhibit in exhibits:
        for document in exhibit.body.documents:
            number = text(exhibit, "number")
            if numbers.setdefault(document, number) != number:
                raise ValueError("Ambiguous filed original")
    paragraphs: list[str] = []
    for entry in sorted(
        entries,
        key=lambda row: (
            text(row, "occurred_on"),
            text(row, "description"),
            row.instance_id,
        ),
    ):
        event_day(entry)
        description = text(entry, "description")
        if not entry.body.documents:
            raise ValueError("Missing timeline evidence")
        source = next(
            (numbers[key] for key in entry.body.documents if key in numbers),
            "0",
        )
        if re.search(r"[|\r\n]|\[piece:", description) or _AUTHORITY.search(
            description
        ):
            raise ValueError("Reserved chronology control")
        paragraphs.append(f"{source}|{description}")
    return "\n\n".join(paragraphs)


async def _citations(
    evidence: Evidence,
    note: Instance,
    source: str,
    links: tuple[Instance, ...],
    signed_on: date,
    pinpoints: set[tuple[str, str, str]],
) -> set[str]:
    citations: set[str] = set()
    for link in links:
        citation = await evidence.entity(
            role(link, "citation"), "AuthorityCitation"
        )
        await evidence.entity(role(link, "jurisdiction"), "LegalOrder")
        if _date(text(citation, "assessed_on")) > signed_on:
            raise ValueError("Unreviewed citation on signature date")
        pinpoints.add(
            (
                text(note, "source_id"),
                text(citation, "citation"),
                text(citation, "locator"),
            )
        )
        citations.add(
            f"{text(citation, 'citation')}, {text(citation, 'locator')} — {source}"
        )
    return citations or {source}


async def references(
    evidence: Evidence,
    positions: tuple[Instance, ...],
    case: str,
    proceeding: str,
    signed_on: date,
    labels: dict[str, str],
    pinpoints: set[tuple[str, str, str]],
    *,
    historical: frozenset[str] = frozenset(),
) -> str:
    """Collect verified source identifiers for the selected positions, never the analyst's notes."""
    citations: set[str] = set()

    async def lookup(note: Instance) -> tuple[str, tuple[Instance, ...]]:
        verified = _date(text(note, "verified_on"))
        applicable = _date(text(note, "applicable_on"))
        if historical:
            replay_version(note, historical, signed_on)
        elif verified > signed_on or is_historical(note):
            raise ValueError("Unchecked authority on signature date")
        source = f"{text(note, 'source_id')} (version {text(note, 'source_version')}, au {applicable:%d/%m/%Y})"
        return source, await evidence.links(
            "AuthorityTreatment", research=note.instance_id
        )

    for position in positions:
        notes = await evidence.targets(
            "CaseResearch",
            "ResearchNote",
            position=position.instance_id,
            source=case,
            proceeding=proceeding,
        )
        treatments = await ordered_map(notes, lookup)
        for note, (source, links) in zip(notes, treatments, strict=True):
            citations.update(
                await _citations(
                    evidence, note, source, links, signed_on, pinpoints
                )
            )
            version, separator, label = text(note, "source_version").partition(
                " | "
            )
            if separator:
                _date(version)
                key = text(note, "source_id")
                if not label or labels.setdefault(label, key) != key:
                    raise ValueError("Ambiguous authority label")
    return "\n\n".join(sorted(citations))


_AUTHORITY = re.compile(
    r"(?:(?:LEGIARTI|CETATEXT|JURITEXT)[0-9]{12}|TA[0-9]{2,3}-(?:DTA|ORTA)-[0-9]{7}-[0-9]{8})"
)
_LOCATOR = re.compile(r"\[piece:([1-9][0-9]{0,3})(?::([1-9][0-9]{0,4}))?\]")


def print_paragraphs(
    value: str, labels: dict[str, str], numbers: set[str]
) -> str:
    """Emit bounded display tokens for the trusted class, never executable TeX.

    Only dated labels from authorized research links can produce URLs.
    Legacy plain paragraphs remain plain. Never guess exhibit numbers or pages.
    """
    if "||" in value or _AUTHORITY.search(value):
        raise ValueError("Reserved print control in filing")

    def locator(match: re.Match[str]) -> str:
        number, page = match.groups()
        if number not in numbers:
            raise ValueError("Unfiled evidence")
        return f"||P|{number}|{page or '-'}||"

    mapped: dict[str, str] = {}
    for label, key in labels.items():
        if not _AUTHORITY.fullmatch(key) or not re.fullmatch(
            r"[^|\[\]«»\r\n]{1,200}", label
        ):
            raise ValueError("Invalid authority identity")
        kind = "N" if key.startswith("LEGIARTI") else "A"
        mapped[f"({label})"] = f"(||{kind}|{key}|{label}||)"

    reference = r"\(\|\|[NA]\|(?:(?:LEGIARTI|CETATEXT|JURITEXT)[0-9]{12}|TA[0-9]{2,3}-(?:DTA|ORTA)-[0-9]{7}-[0-9]{8})\|[^|]+\|\|\)"
    chain = re.compile(rf"{reference}(?:\s+{reference})+")
    provision = re.compile(
        r"\|\|N\|(LEGIARTI[0-9]{12})\|art\. ([LRDA]\. [0-9-]+(?: bis)?) du ([^|,]+)\|\|"
    )

    def grouped(match: re.Match[str]) -> str:
        # Keep each link and the author's order, sharing only identical adjacent code names.
        groups: list[str] = []
        pending: list[tuple[str, str]] = []
        code = ""

        def flush() -> None:
            if pending:
                parts = [
                    f"||N|{key}|{'art. ' if i == 0 else ''}{number}{' du ' + code if i == len(pending) - 1 else ''}||"
                    for i, (key, number) in enumerate(pending)
                ]
                groups.append(
                    ", ".join(parts[:-1]) + " et " + parts[-1]
                    if len(parts) > 1
                    else parts[0]
                )
                pending.clear()

        for row in re.finditer(reference, match[0]):
            token = row[0][1:-1]
            item = provision.fullmatch(token)
            if not item or item[3] != code:
                flush()
            if item:
                code = item[3]
                pending.append((item[1], item[2]))
            else:
                groups.append(token)
        flush()
        return "(" + " ; ".join(groups) + ")"

    block = re.compile(r"«([^«»|\n]+)» +" + _LOCATOR.pattern)

    def compose(paragraph: str) -> str:
        # Only a self-contained literal followed by its own locator is
        # attributed. Inline references never become block quotations.
        if attributed := block.fullmatch(paragraph):
            quote, number, page = attributed.groups()
            inner = quote.strip()
            if len(inner) > 320:
                if number not in numbers or "[piece:" in inner:
                    raise ValueError("Invalid quotation source")
                return f"||C|{number}|{page or '-'}|{inner}||"

        if paragraph.startswith(("[moyen]", "[moyen-nouveau]")):
            if "[piece:" in paragraph or any(
                key in paragraph for key in mapped
            ):
                raise ValueError("Move references out of headings")
            return paragraph

        def token(match: re.Match[str]) -> str:
            original = match.group()
            if original.startswith("«"):
                inner = original[1:-1].strip()
                if not inner or "[piece:" in inner:
                    raise ValueError("Invalid quotation")
                kind = (
                    "B" if original == paragraph and len(inner) > 320 else "Q"
                )
                return f"||{kind}|{inner}||"
            if original.startswith("["):
                return locator(match)
            return mapped[original]

        result = tokens.sub(token, paragraph)
        if "[piece:" in result:
            raise ValueError("Invalid evidence locator")
        return result

    tokens = re.compile(
        "|".join([_LOCATOR.pattern, r"«[^«»|\n]+»", *map(re.escape, mapped)])
    )
    return "\n\n".join(
        chain.sub(grouped, compose(row))
        for row in re.split(r"\n+", value)
        if row.strip()
    )
