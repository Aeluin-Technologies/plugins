"""One-hop conversation discovery inside a single authorized mailbox window."""

import re
from collections import Counter
from collections.abc import Mapping, Set
from dataclasses import dataclass
from itertools import islice
from typing import Literal

from galadril_plugins.utils.models import MailMessage
from galadril_plugins.utils.search import normalize

_WORD = re.compile(r"\b[^\W_]{3,64}\b")
_ADDRESS = re.compile(r"(?<![^\s<>@,;])[^\s<>@,;]{1,320}@[^\s<>@,;]{1,320}")
_CUT = re.compile(
    r"(?i)^(?:on .+ wrote:|le .+ a écrit\s?:|(?:from|de)\s?:\s+.+|"
    r"-+\s*(?:original message|message d'origine|forwarded message|message transféré)\s*-+|--)$"
)
_COMMON = frozenset(
    "au aux ce de du en et il la le ne ou se sa un vos mon an to of in re "
    "avec cette comme dans des est les leur mais nous par pas pour que qui sur une vous "
    "bonjour cordialement salut merci bien bonne journee suite piece jointe objet message "
    "and are for from have that the this with you your dear hello regards thanks sent".split()
)
type MatchKind = Literal[
    "direct", "thread", "vocabulary", "participant", "mixed"
]


def _current_body(text: str) -> str:
    """Quoted correspondence and signature blocks cannot recruit another thread."""
    lines: list[str] = []
    for line in text[:16384].splitlines():
        stripped = line.strip()
        if _CUT.fullmatch(stripped):
            break
        if not stripped.startswith(">"):
            lines.append(line)
    return "\n".join(lines)


def _terms(text: str) -> frozenset[str]:
    """Never split an address into apparent topic terms."""
    cleaned = normalize(_ADDRESS.sub(" ", text))
    return frozenset(
        islice(
            (
                word
                for match in _WORD.finditer(cleaned)
                if (word := match.group()).isalpha() and word not in _COMMON
            ),
            256,
        )
    )


@dataclass(frozen=True, slots=True, repr=False)
class ConversationSignals:
    """Ephemeral evidence only. A shared address is neither an identity nor an ACL."""

    thread: str
    topic: frozenset[str]
    people: frozenset[str]

    def matches_person(self, terms: Set[str]) -> bool:
        """A search name must match the local part, never just a domain."""
        if not terms:
            return False
        for person in self.people:
            local, _, _ = person.partition("@")
            if terms == _terms(local) or terms == frozenset(
                re.findall(r"\w{2,}", normalize(person))
            ):
                return True
        return False

    @classmethod
    def from_message(
        cls, mail: MailMessage, owner: str = ""
    ) -> "ConversationSignals":
        """Keep subject and original body separate from actual envelope addresses."""
        addresses = frozenset(
            address.casefold()
            for address in (mail.sender, *mail.recipients)
            if len(address) <= 320
            and _ADDRESS.fullmatch(address)
            and address.casefold() != owner.casefold()
        )
        return cls(
            mail.thread_id or mail.message_id,
            _terms(mail.subject) | _terms(_current_body(mail.body)),
            addresses,
        )


@dataclass(frozen=True, slots=True)
class RelatedHit:
    """Expose the kind of corroboration without exposing another mail's content."""

    kind: MatchKind
    weight: float


@dataclass(frozen=True, slots=True, repr=False)
class _Anchor:
    thread: str
    terms: frozenset[str]
    people: frozenset[str]
    allow_person: bool

    def match(self, row: ConversationSignals) -> RelatedHit | None:
        if self.thread == row.thread:
            return RelatedHit("thread", 0.5)
        words = len(self.terms & row.topic)
        people = len(self.people & row.people)
        if words and people:
            return RelatedHit("mixed", 0.45)
        if words >= 2:
            return RelatedHit("vocabulary", min(0.4, 0.1 * words))
        if people >= 2 or (people and self.allow_person):
            return RelatedHit("participant", 0.1)
        return None


def _anchors(
    signals: Mapping[str, ConversationSignals],
    seeds: Mapping[str, float],
    query: str,
) -> list[tuple[_Anchor, float]]:
    """Count support by distinct thread. No pooling of unrelated seed evidence."""
    terms: dict[str, set[str]] = {}
    people: dict[str, set[str]] = {}
    best: dict[str, float] = {}
    for key, row in signals.items():
        terms.setdefault(row.thread, set()).update(row.topic)
        people.setdefault(row.thread, set()).update(row.people)
        if key in seeds:
            best[row.thread] = max(best.get(row.thread, 0.0), seeds[key])
    word_counts = Counter(word for group in terms.values() for word in group)
    person_counts = Counter(
        person for group in people.values() for person in group
    )
    count = len(terms)
    original = _terms(query)
    result: list[tuple[_Anchor, float]] = []
    for thread in sorted(best, key=lambda group: (-best[group], group))[:8]:
        words = frozenset(
            word
            for word in terms[thread] - original
            if 2 <= word_counts[word] <= max(2, count // 2)
        )
        contacts = frozenset(
            person
            for person in people[thread]
            if 2 <= person_counts[person] <= max(2, count // 10)
            and person_counts[person] < count
        )
        result.append(
            (
                _Anchor(
                    thread,
                    words,
                    contacts,
                    count >= 6 and len(people[thread]) <= 8,
                ),
                best[thread],
            )
        )
    return result


def conversation_hits(
    signals: Mapping[str, ConversationSignals],
    seeds: Mapping[str, float],
    query: str,
) -> dict[str, RelatedHit]:
    """Only direct hits may start a hop. Additional matches never become seeds."""
    if not seeds:
        return {}
    anchors = _anchors(signals, seeds, query)
    hits: dict[str, RelatedHit] = {}
    for key, row in signals.items():
        if key in seeds:
            continue
        for anchor, weight in anchors:
            hit = anchor.match(row)
            if hit is None:
                continue
            score = hit.weight * weight
            if key not in hits or hits[key].weight < score:
                hits[key] = RelatedHit(hit.kind, score)
    return hits


class MailboxWindow:
    """Collect only topic and address signals in one authorized bounded page scan."""

    def __init__(self, query: str, owner: str) -> None:
        self.query = query
        self.owner = owner
        self.terms = _terms(query)
        self.address = (
            query.strip().casefold()
            if _ADDRESS.fullmatch(query.strip())
            else ""
        )
        # Do not silently drop a short name, a reference number or a second
        # address from a compound search when picking its seed conversation.
        tokens = frozenset(re.findall(r"[^\W_]+", normalize(query)))
        self.required = tokens - self.terms
        self.enabled = bool(self.address) or (
            bool(self.terms)
            and "@" not in query
            and tokens <= self.terms | _COMMON
        )
        self.signals: dict[str, ConversationSignals] = {}
        self.seeds: dict[str, float] = {}

    def add(self, key: str, mail: MailMessage) -> None:
        """Only literal topic or participant matches can expand the query."""
        if not self.enabled:
            return
        row = ConversationSignals.from_message(mail, self.owner)
        self.signals[key] = row
        if self.address:
            eligible = self.address in row.people
        else:
            eligible = self.terms <= row.topic or row.matches_person(self.terms)
            if eligible and self.required:
                # A stop word cannot establish a relationship, but dropping one
                # from a compound query would admit a nonmatching seed.
                text = normalize(
                    " ".join(
                        (mail.subject, _current_body(mail.body), *row.people)
                    )
                )
                eligible = self.required <= set(re.findall(r"[^\W_]+", text))
        if eligible:
            self.seeds[key] = 1.0

    def related(self) -> dict[str, RelatedHit]:
        return conversation_hits(self.signals, self.seeds, self.query)
