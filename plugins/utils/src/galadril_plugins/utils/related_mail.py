"""Lexical ranking within one caller-authorized account and document set."""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from math import fsum, log1p

from galadril_plugins.utils.conversation_search import (
    ConversationSignals,
    conversation_hits,
)
from galadril_plugins.utils.models import MailMessage


@dataclass(frozen=True, slots=True)
class SearchableMail:
    """Normalized terms and an account-local thread key. Neither leaves the search."""

    text: str = field(repr=False)
    thread: str = field(repr=False)
    signals: ConversationSignals | None = field(default=None, repr=False)

    @classmethod
    def from_message(
        cls, message: MailMessage, *, text: str, owner: str = ""
    ) -> "SearchableMail":
        """Keep normalized BM25 input and envelope-derived evidence distinct.

        The caller supplies normalized text, including authorized attachment spans.
        Only the original conversation supplies vocabulary and visible addresses.
        """
        signals = ConversationSignals.from_message(message, owner)
        return cls(text, signals.thread, signals)


@dataclass(frozen=True, slots=True)
class _Corpus:
    """BM25 collection statistics are local to the current authorization scope."""

    terms: dict[str, Counter[str]] = field(repr=False)
    idf: dict[str, float] = field(repr=False)
    average: float

    @classmethod
    def from_text(cls, texts: Mapping[str, str]) -> "_Corpus":
        terms = {key: Counter(text.split()) for key, text in texts.items()}
        frequency = Counter(word for row in terms.values() for word in row)
        count = len(terms)
        return cls(
            terms,
            {
                term: log1p((count - hits + 0.5) / (hits + 0.5))
                for term, hits in frequency.items()
            },
            max(
                1.0, sum(row.total() for row in terms.values()) / max(1, count)
            ),
        )

    def scores(
        self, query: Mapping[str, float], minimum: int
    ) -> dict[str, float]:
        """Score shared terms without treating a sender address as an entire message."""
        results: dict[str, float] = {}
        for key, row in self.terms.items():
            shared = row.keys() & query.keys()
            if len(shared) < minimum:
                continue
            penalty = 1.2 * (0.25 + 0.75 * row.total() / self.average)
            results[key] = fsum(
                self.idf[word]
                * query[word]
                * row[word]
                * 2.2
                / (row[word] + penalty)
                for word in shared
            )
        return results


def _related_terms(
    query: Mapping[str, float], library: Mapping[str, str], mail: _Corpus
) -> dict[str, float]:
    """Expand once through matching documents. Repeated copies add no votes."""
    if not library or not query:
        return {}
    sources = _Corpus.from_text(library)
    matches = sources.scores(query, min(2, len(query)))
    if not matches:
        return {}
    peak = max(matches.values())
    support: dict[str, float] = {}
    for source, value in matches.items():
        for word in sources.terms[source]:
            if word in mail.idf and word not in query and len(word) >= 3:
                support[word] = max(support.get(word, 0.0), value / peak)
    ordered = sorted(
        support, key=lambda word: (-support[word] * mail.idf[word], word)
    )
    return {word: support[word] for word in ordered[:256]}


def _with_replies(
    scores: Mapping[str, float], groups: Mapping[str, Sequence[str]]
) -> dict[str, float]:
    """A reply receives at most half of its strongest sibling's original score."""
    result = dict(scores)
    for members in groups.values():
        if len(members) < 2:
            continue
        best = max(members, key=lambda key: scores.get(key, 0.0))
        strongest = scores.get(best, 0.0)
        if not strongest:
            continue
        other = max(scores.get(key, 0.0) for key in members if key != best)
        for key in members:
            result[key] = scores.get(key, 0.0) + 0.5 * (
                other if key == best else strongest
            )
    return result


def rank_related_mail(
    messages: Mapping[str, SearchableMail],
    library: Mapping[str, str],
    query: str,
    *,
    threads: bool,
) -> list[str]:
    """Rank normalized mail and optional Library text using only current account data.

    The caller supplies authorized, tokenized strings without quoted replies.
    Two distinct shared terms are required for an indirect document match.
    With threads enabled, structured messages may also discover other threads
    from direct matches. Inputs without an envelope keep their original ranking.
    No query, document frequency or thread state survives this invocation.
    """
    direct = dict.fromkeys(query.split(), 1.0)
    if not direct or not messages:
        return []
    mail = _Corpus.from_text({key: row.text for key, row in messages.items()})
    scores = mail.scores(direct, 1)
    observations = {
        key: row.signals
        for key, row in messages.items()
        if threads and row.signals is not None
    }
    # Select seeds before Library expansion or thread weighting. Require a real
    # topic overlap, never just tokens such as a common e-mail domain.
    seeds = {
        key: scores[key]
        for key, row in observations.items()
        if key in scores
        and (
            len(row.topic & direct.keys()) >= min(2, len(direct))
            or row.matches_person(direct.keys())
        )
    }
    related = conversation_hits(observations, seeds, query)
    expansion = _related_terms(direct, library, mail)
    for key, value in mail.scores(expansion, 2).items():
        scores[key] = scores.get(key, 0.0) + 0.5 * value
    if threads:
        groups: dict[str, list[str]] = defaultdict(list)
        for key, row in messages.items():
            if row.thread:
                groups[row.thread].append(key)
        scores = _with_replies(scores, groups)
        for key, hit in related.items():
            if hit.kind != "thread":
                scores[key] = scores.get(key, 0.0) + hit.weight
    return sorted(scores, key=lambda key: (-scores[key], key))
