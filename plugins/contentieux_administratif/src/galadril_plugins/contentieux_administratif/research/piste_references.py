"""Verify source identity and literal support without inferring legal relevance."""

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime
from html import unescape
from typing import Literal, Self

from galadril_plugins.contentieux_administratif.research.legal import NormRead
from galadril_plugins.contentieux_administratif.research.piste_api import (
    Provider,
)
from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator

from .tribunal import TribunalKey, public_lead

ReadingProvider = Provider | Literal["justice_administrative"]


class Citation(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True
    )
    provider: ReadingProvider
    identifier: str = Field(min_length=1, max_length=96)
    number: str = Field(min_length=1, max_length=128)
    court: str = Field(min_length=1, max_length=256)
    date: date
    passage: str = Field(min_length=1, max_length=8192)


def normalize_passage(value: str) -> str:
    """Ignore presentation differences without paraphrasing the source text."""
    return " ".join(
        unicodedata.normalize("NFC", unescape(re.sub(r"<[^>]*>", " ", value)))
        .replace("’", "'")
        .split()
    ).casefold()


def official_date(value: JsonValue) -> date | None:
    """Read an ISO date or millisecond timestamp from an official record.

    A Boolean carries no date, even though Python's int type accepts it.
    """

    if isinstance(value, bool):
        return None

    try:
        if isinstance(value, (float, int)):
            return datetime.fromtimestamp(value / 1000, UTC).date()
        if isinstance(value, str):
            return date.fromisoformat(value[:10])
    except (ValueError, OverflowError, OSError):
        return None
    return None


def _source_matches(citation: Citation, record: dict[str, JsonValue]) -> bool:
    """Require a fetched official document, rather than a search-result summary."""
    return (
        record.get("operation") == "consult"
        and record.get("provider") == citation.provider
        and record.get("id") == citation.identifier
    )


def _identity_matches(citation: Citation, raw: dict[str, JsonValue]) -> bool:
    """Match each identity field independently of any quoted passage."""
    court = raw.get("juridiction", raw.get("jurisdiction"))
    if not isinstance(court, str):
        return False
    return (
        raw.get("id") == citation.identifier
        and raw.get("num", raw.get("number")) == citation.number
        and normalize_passage(court) == normalize_passage(citation.court)
        and official_date(raw.get("dateTexte", raw.get("decision_date")))
        == citation.date
    )


def _supports_passage(citation: Citation, raw: dict[str, JsonValue]) -> bool:
    """Reject empty normalized quotes, which otherwise match every source."""
    text = raw.get("texte", raw.get("text"))
    passage = normalize_passage(citation.passage)
    return (
        bool(passage)
        and isinstance(text, str)
        and passage in normalize_passage(text)
    )


def verify_reference(
    citation: Citation, record: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Verify literal support without certifying relevance or legal applicability.

    Args:
        citation: Claimed official identity and exact quotation.
        record: Envelope returned by the fixed-origin official API adapter.

    Returns:
        Separate identity and quotation checks, with legal review still required.
    """
    data = record.get("data")
    raw = (
        data.get("text")
        if isinstance(data, dict)
        and citation.provider in ("legifrance", "justice_administrative")
        else data
    )
    identity = False
    passage = False
    if isinstance(raw, dict) and _source_matches(citation, record):
        identity = _identity_matches(citation, raw) and (
            citation.provider != "justice_administrative"
            or official_version(record) is not None
        )
        passage = identity and _supports_passage(citation, raw)
    return {
        "identity_verified": identity,
        "passage_verified": passage,
        "source_sha256": record.get("sha256"),
        "applicability_verified": False,
        "review_required": "Temporal/material scope, authoritative grounds versus summaries, and application to verified facts require separate legal review.",
    }


class OfficialVersion(BaseModel):
    """Public version identity. A receipt proves consultation, never material relevance."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True
    )
    identifier: str = Field(
        pattern=r"^(?:(?:LEGIARTI|CETATEXT|JURITEXT)[0-9]{12}|TA[0-9]{2,3}-(?:DTA|ORTA)-[0-9]{7}-[0-9]{8})$"
    )
    label: str = Field(min_length=2, max_length=200)
    start: date
    end: date | None

    @field_validator("end", mode="before")
    @classmethod
    def open_ended(cls, value: object) -> object:
        """Map the structured transport's empty string to an open interval."""
        return None if value == "" else value

    def applies(self, day: date, *, known_on: date | None = None) -> bool:
        """Check statutory effect or the judgment date, never presumed publication.

        Without a separate knowledge boundary keep the conservative same-day limit.
        Historical availability and the scope of a ruling require separate evidence.
        """
        if not self.identifier.startswith("LEGIARTI"):
            return self.end is None and self.start <= (known_on or day)
        return self.start <= day and (self.end is None or day < self.end)

    def fingerprint(self) -> str:
        """Bind the printable identity to the version actually consulted."""
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()


def _article_key(value: str) -> str:
    """Compare only spacing and punctuation of a public article prefix."""
    return re.sub(
        r"^([lrda])(?:\*|\.)?\s*(?=\d)", r"\1", value.strip().casefold()
    )


@dataclass(frozen=True, slots=True)
class ArticleReference:
    """A provider lead. The path never becomes a network destination."""

    identifier: str
    number: str
    day: date | None
    code: str | None

    @classmethod
    def parse(
        cls, record: dict[str, JsonValue], request: NormRead
    ) -> Self | None:
        """Bind the article returned by the provider to the requested point in time."""
        link, number = record.get("source_url"), record.get("number")
        if (
            not isinstance(link, str)
            or not isinstance(number, str)
            or not number.strip()
        ):
            return None
        match = re.fullmatch(
            r"https://(?:www\.)?legifrance\.gouv\.fr/codes/article_lc/"
            r"(LEGIARTI[0-9]{12})(?:/([0-9]{4}-[0-9]{2}-[0-9]{2}))?/?",
            link,
        )
        if not match:
            return None
        try:
            day = date.fromisoformat(match[2]) if match[2] else request.as_of
        except ValueError:
            return None
        if request.as_of and request.as_of != day:
            return None
        key = _article_key(number)
        if request.article and key != _article_key(request.article):
            return None
        code = request.code
        if request.url:
            path = re.fullmatch(
                r"(?:https://librejustice\.fr)?/norm/fr/([\w-]+)/([\w.-]+)"
                r"(?:/([0-9]{4}-[0-9]{2}-[0-9]{2}))?/?",
                request.url,
            )
            if path is None:
                return None
            if path[3]:
                try:
                    linked_day = date.fromisoformat(path[3])
                except ValueError:
                    return None
                if day is not None and day != linked_day:
                    return None
                day = linked_day
            if path[1] == "legifrance":
                if path[2] != match[1]:
                    return None
            else:
                code = path[1]
                if _article_key(path[2]) != key:
                    return None
        if request.text_id:
            target = request.text_id.rstrip("/").rsplit("/", 1)[-1]
            if target != match[1]:
                if not re.fullmatch("LEGITEXT[0-9]{12}", target):
                    return None
                code = target
        return cls(match[1], key, day, code)

    def supports(self, version: OfficialVersion, data: JsonValue) -> bool:
        """Require a matching, digest-checked official version before issuing a receipt."""
        article = data.get("article") if isinstance(data, dict) else None
        number = article.get("num") if isinstance(article, dict) else None
        return (
            isinstance(article, dict)
            and isinstance(number, str)
            and (self.code is None or _same_code(self.code, article))
            and _article_key(number) == self.number
            and self.identifier == version.identifier
            and (self.day is None or version.applies(self.day))
        )


def lead_ids(result: dict[str, JsonValue]) -> tuple[str, ...]:
    """Collect canonical public IDs from structured hits, never from free text."""
    found: dict[str, None] = {}

    def visit(value: JsonValue, depth: int) -> None:
        if depth > 7:
            return
        if isinstance(value, list):
            for item in value:
                visit(item, depth + 1)
        elif isinstance(value, dict):
            for key in (
                "legifrance_id",
                "id",
                "official_url",
                "source",
                "text_id",
            ):
                raw = value.get(key)
                if (
                    key == "official_url"
                    and isinstance(raw, str)
                    and (lead := public_lead(raw))
                ):
                    found[lead] = None
                if isinstance(raw, str) and (
                    match := re.fullmatch(
                        r"(?:https://(?:www[.])?legifrance[.]gouv[.]fr/[^?#]*)?((?:LEGIARTI|CETATEXT|JURITEXT)[0-9]{12})/?(?:[?#].*)?",
                        raw,
                    )
                ):
                    found[match.group(1)] = None
            for key in (
                "data",
                "results",
                "sections",
                "extracts",
                "titles",
                "hits",
                "items",
                "librejustice",
                "article",
                "norm",
                "decision",
            ):
                if key in value:
                    visit(value[key], depth + 1)

    visit(result, 0)
    return tuple(found)


_CODES = {
    "LEGITEXT000031366350": "CRPA",
    "LEGITEXT000006070933": "CJA",
    "LEGITEXT000006070633": "CGCT",
    "LEGITEXT000006070299": "CG3P",
}
_TITLES = {
    "code des relations entre le public et l'administration": "CRPA",
    "code de justice administrative": "CJA",
    "code général des collectivités territoriales": "CGCT",
    "code général de la propriété des personnes publiques": "CG3P",
}
_MONTHS = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
).split()


def _parent_text(article: dict[str, JsonValue]) -> tuple[str, str]:
    """Reconcile the parent text only, excluding citations and amending laws."""
    context = article.get("context")
    parents: list[dict[str, JsonValue]] = []
    titles = [article.get("titreTexte"), article.get("texteTitre")]
    identifiers = [article.get("cidTexte"), article.get("texteCid")]
    if isinstance(context, dict):
        parents.append(context)
    for entries in (
        article.get("textTitles"),
        context.get("titreTxt") if isinstance(context, dict) else None,
    ):
        if isinstance(entries, list):
            parents.extend(row for row in entries if isinstance(row, dict))
    for parent in parents:
        titles.append(parent.get("titre"))
        identifiers.append(parent.get("cid"))
    cids = {
        value.strip()
        for value in identifiers
        if isinstance(value, str) and value.strip()
    }
    names = {
        title.replace("’", "'").casefold(): title
        for value in titles
        if isinstance(value, str)
        and (title := " ".join(value.split()).rstrip("."))
    }
    if len(cids) > 1 or len(names) > 1:
        raise ValueError("Conflicting parent text identities")
    cid = next(iter(cids), "")
    name = next(iter(names), "")
    listed = _TITLES.get(name)
    short = _CODES.get(cid)
    if name and cid and listed != short:
        raise ValueError("Inconsistent official code")
    if abbreviation := short or listed:
        return cid, abbreviation
    return cid, names[name] if name.startswith("code ") else ""


def _code_slug(title: str) -> str:
    """Compare provider slugs to official parent titles, including accented names."""
    plain = "".join(
        char
        for char in unicodedata.normalize("NFD", title.casefold())
        if not unicodedata.combining(char)
    )
    return re.sub("[^a-z0-9]+", "-", plain).strip("-")


def _same_code(requested: str, article: dict[str, JsonValue]) -> bool:
    """Accept an official code title or its registered abbreviation only."""
    cid, identity = _parent_text(article)
    if requested.startswith("LEGITEXT"):
        return cid == requested
    if not identity:
        return False
    key = requested.casefold()
    if key == _code_slug(identity):
        return True
    return any(
        short == identity and key == _code_slug(title)
        for title, short in _TITLES.items()
    )


def _statute_label(article: dict[str, JsonValue], number: str) -> str:
    """Resolve the code from official metadata only, never from an article number."""
    _, short = _parent_text(article)
    article_number = re.sub(
        r"^([LRDA])(?:\*|\.)?\s*(?=\d)", r"\1. ", number.strip()
    )
    suffix = f" du {short}" if short else ""
    return f"art. {article_number}{suffix}"


def _caption(raw: dict[str, JsonValue], *keys: str) -> str:
    for key in keys:
        value = raw.get(key)
        if (
            isinstance(value, str)
            and re.fullmatch(r"[\w'’ .,\-()°]{1,100}", value)
            and value.strip()
        ):
            return " ".join(value.split())
    return ""


def _case_label(
    court: str, day: date, number: str, raw: dict[str, JsonValue]
) -> str:
    """Keep the supplied court and docket, with no inferred formation or nickname."""
    normalized = court.strip().replace("’", "'").casefold()
    if normalized in {"conseil d'etat", "conseil d'état"}:
        court = "CE"
    elif normalized.startswith("caa de "):
        court = "CAA " + court[7:].title()
    ordinal = "1er" if day.day == 1 else str(day.day)
    formation = _caption(raw, "formation", "formationJuridiction")
    if court == "CE":
        formation = {
            "assemblée": "Ass.",
            "assemblee": "Ass.",
            "assemblee du contentieux": "Ass.",
            "assemblée du contentieux": "Ass.",
            "section": "Sect.",
            "section du contentieux": "Sect.",
        }.get(formation.casefold(), formation)
    name = _caption(raw, "nomUsuel", "nomAffaire")
    return ", ".join(
        filter(
            None,
            (
                court,
                formation,
                f"{ordinal} {_MONTHS[day.month - 1]} {day.year}",
                name,
                f"n° {number}",
            ),
        )
    )


def official_version(record: dict[str, JsonValue]) -> OfficialVersion | None:
    """Derive a citation only from a full, digest-matched official consultation."""
    data = record.get("data")
    key = record.get("id")
    if (
        record.get("provider") not in ("legifrance", "justice_administrative")
        or record.get("operation") != "consult"
        or not isinstance(data, dict)
        or not isinstance(key, str)
        or hashlib.sha256(
            json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        != record.get("sha256")
    ):
        return None
    tribunal = record.get("provider") == "justice_administrative"
    if tribunal != key.startswith("TA"):
        return None
    statute = key.startswith("LEGIARTI")
    raw = data.get("article" if statute else "text")
    if not isinstance(raw, dict) or raw.get("id") != key:
        return None
    number, body = raw.get("num"), raw.get("texte")
    if (
        not isinstance(number, str)
        or not number.strip()
        or not isinstance(body, str)
        or not normalize_passage(body)
    ):
        return None
    start = official_date(raw.get("dateDebut" if statute else "dateTexte"))
    if statute and raw.get("dateDebut") is None:
        chronology = raw.get("articleVersions")
        if isinstance(chronology, list):
            matches = [
                a
                for a in chronology
                if isinstance(a, dict) and a.get("id") == key
            ]
            if len(matches) == 1:
                start = official_date(matches[0].get("dateDebut"))
    if start is None:
        return None
    end = official_date(raw.get("dateFin")) if statute else None
    if statute:
        if raw.get("dateFin") is not None and (end is None or end <= start):
            return None
        if end == date(2999, 1, 1):
            end = None
        if end is None and raw.get("etat") != "VIGUEUR":
            return None
        try:
            label = _statute_label(raw, number)
        except ValueError:
            return None
    else:
        court = raw.get("juridiction")
        if not isinstance(court, str) or not court.strip():
            return None
        if tribunal:
            try:
                ref = TribunalKey.parse(key)
            except ValueError:
                return None
            xml_digest = data.get("xml_sha256")
            if (
                ref.number != number
                or ref.day != start
                or ref.url != data.get("official_url")
                or ref.member != data.get("member")
                or ref.archive != data.get("archive")
                or not isinstance(xml_digest, str)
                or not re.fullmatch(r"[a-f0-9]{64}", xml_digest)
            ):
                return None
            court = re.sub(
                r"^tribunal administratif (?:de |d['’])",
                "TA ",
                court,
                flags=re.I,
            )
        label = _case_label(court, start, number, raw)
    try:
        return OfficialVersion(
            identifier=key, label=" ".join(label.split()), start=start, end=end
        )
    except ValueError:
        return None
