"""Validate legal propositions independently from the prose of a pleading."""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence, Set
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from itertools import zip_longest
from typing import Annotated, Literal

from galadril_plugins.contentieux_administratif.research.piste_references import (
    OfficialVersion,
)
from galadril_plugins.contentieux_administratif.research.temporal import (
    TemporalReceipt,
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError

_MAX_ISSUES = 10
_MAX_AUTHORITIES_PER_ISSUE = 6

type EvidenceKey = Annotated[str, Field(pattern=r"^[MD]\d{2,3}$")]
type Statement = Annotated[str, Field(min_length=1, max_length=900)]
type Question = Annotated[str, Field(min_length=2, max_length=180)]


type Rejection = Literal[
    "future_assessment",
    "evidence_not_delivered",
    "duplicate_evidence",
    "unmarked_gap",
    "duplicate_authority",
    "unknown_version",
    "inapplicable_version",
    "duplicate_version",
    "missing_consultation",
    "invalid_receipt",
    "missing_axis",
    "unbound_source",
    "missing_original",
    "ambiguous_original",
    "stale_scope",
    "no_verified_basis",
]


class PreparationRejected(ValueError):
    """Report only a closed code. Never propagate proposal text into telemetry."""

    def __init__(self, reason: Rejection) -> None:
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True, repr=False)
class AttachmentDirectory:
    """Ephemeral leads, rebuilt from the host's ordered, currently authorized originals."""

    parents: tuple[tuple[str, ...], ...]
    mail_count: int

    @classmethod
    def scoped(
        cls,
        admitted: tuple[str, ...],
        selected: tuple[str, ...],
        permitted: Mapping[str, Set[str]],
    ) -> "AttachmentDirectory":
        """Keep neither raw identifiers nor links outside the authorized intersection."""
        keys = admitted + selected
        if (
            not all(keys)
            or len(keys) != len(set(keys))
            or max(len(admitted), len(selected)) > 999
        ):
            raise PreparationRejected("ambiguous_original")
        parents = tuple(
            tuple(
                f"M{number:02}"
                for number, key in enumerate(admitted, 1)
                if key in permitted.get(document, frozenset())
            )
            for document in selected
        )
        return cls(parents, len(admitted))

    def leads(self, delivered: set[str]) -> dict[str, list[str]]:
        """Only point from a transmitted message to a selected attachment. Never issue receipts."""
        result: dict[str, list[str]] = {}
        for number, parents in enumerate(self.parents, 1):
            for parent in parents:
                if parent in delivered:
                    result.setdefault(parent, []).append(f"D{number:02}")
        return result

    def review(
        self, used: set[str], delivered: set[str], listed: set[str]
    ) -> dict[str, dict[str, str]]:
        """Expose gaps for private review. A listed attachment need not prove a mail assertion."""
        messages = {f"M{n:02}" for n in range(1, self.mail_count + 1)}
        documents = {f"D{n:02}" for n in range(1, len(self.parents) + 1)}
        if not delivered <= messages | documents or not listed <= documents:
            raise PreparationRejected("stale_scope")
        if not (used | listed) <= delivered:
            raise PreparationRejected("evidence_not_delivered")
        links = self.leads(delivered)
        return {
            parent: {
                key: "listed"
                if key in listed
                else "delivered_only"
                if key in delivered
                else "unread"
                for key in links.get(parent, ())
            }
            for parent in sorted(used & messages)
        }


type PassageKey = tuple[str, bytes]


def passage_key(document: str, text: str) -> PassageKey:
    """Identify a projected span inside one already authorized document revision."""
    if not document or not text.strip():
        raise ValueError("Missing document or passage")
    return document, sha256(text.encode()).digest()


def attachment_leads(
    rankings: Sequence[Iterable[tuple[str, str]]],
    available: frozenset[str],
) -> dict[str, list[str]]:
    """Identify candidate parents independently from passage reuse.

    Keep the first 24 distinct hits across questions. If some are already
    available, spend their unused parent slots on hits within the same top
    six per question as mail search. Never infer delivery from a match.
    The host must authorize the corpus and meter every new parent separately.
    """
    if len(rankings) > 12:
        raise ValueError("Too many research questions")
    seen: set[str] = set()
    leads: dict[str, list[str]] = {}
    for depth, hits in enumerate(zip_longest(*rankings)):
        for hit in hits:
            if depth >= 6 and len(seen) >= 24:
                return leads
            if hit is None:
                continue
            document, passage = hit
            if document in seen:
                continue
            seen.add(document)
            if document not in available:
                leads[document] = [passage]
                if len(leads) == 24:
                    return leads
    return leads


def complementary_passages(
    rankings: Sequence[Iterable[tuple[str, str]]],
    projected: frozenset[PassageKey],
    *,
    limit: int = 24,
) -> dict[str, list[str]]:
    """Give each question a turn at a new passage within the disclosure budget.

    The caller reauthorizes the same case, revisions and searchable batches
    before supplying prior keys. They prevent duplicate indexing only. They
    never attest model delivery or authorize reading a document. Keep distinct
    sources even when their wording coincides.
    """
    if not 1 <= limit <= 24 or len(rankings) > 12:
        raise ValueError("Invalid supplemental research budget")
    selected: dict[str, list[str]] = {}
    pending = [iter(queue) for queue in rankings]
    while pending:
        following: list[Iterator[tuple[str, str]]] = []
        for queue in pending:
            for document, span in queue:
                if document not in selected and len(selected) >= limit:
                    continue
                spans = selected.get(document, [])
                if len(spans) == 2 or span in spans:
                    continue
                if passage_key(document, span) in projected:
                    continue
                selected.setdefault(document, []).append(span)
                following.append(queue)
                break
        pending = following
    return selected


class AnalysisRecord(BaseModel):
    """Restrict the working record to finite, reviewed members."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        str_strip_whitespace=True,
    )


class Issue(AnalysisRecord):
    """One proposition, its predicates, competing evidence and residual uncertainty."""

    topic: Literal[
        "venue", "admissibility", "power", "procedure", "merits", "relief"
    ]
    rule: Statement
    conditions: Statement
    on: date
    support: list[EvidenceKey] = Field(max_length=12)
    against: list[EvidenceKey] = Field(max_length=12)
    both: list[EvidenceKey] = Field(default_factory=list, max_length=12)
    objection: Statement
    gap: str = Field(max_length=512)
    authorities: list[str] = Field(max_length=_MAX_AUTHORITIES_PER_ISSUE)

    def verify(
        self,
        delivered: set[str],
        versions: dict[str, OfficialVersion],
        day: date,
        *,
        question: int = 0,
        reviews: Mapping[str, TemporalReceipt] | None = None,
    ) -> None:
        """Check evidence membership separately from temporal applicability."""
        references = self.support + self.against + self.both
        if self.on > day:
            raise PreparationRejected("future_assessment")
        if not set(references) <= delivered:
            raise PreparationRejected("evidence_not_delivered")
        if len(set(references)) != len(references):
            raise PreparationRejected("duplicate_evidence")
        if not self.gap and (
            not (self.support or self.both) or not self.authorities
        ):
            raise PreparationRejected("unmarked_gap")
        if len(set(self.authorities)) != len(self.authorities):
            raise PreparationRejected("duplicate_authority")
        for key in self.authorities:
            if key not in versions:
                raise PreparationRejected("unknown_version")
            if reviews:
                try:
                    reviews[key].require_use(
                        question, self.model_dump_json(), self.on
                    )
                except (KeyError, ValueError):
                    raise PreparationRejected("invalid_receipt") from None
            elif not versions[key].applies(self.on):
                raise PreparationRejected("inapplicable_version")


type AuthorityGap = Literal[
    "not_proposed", "not_in_catalog", "outside_interval"
]


@dataclass(frozen=True, slots=True, repr=False)
class ConsultationReview:
    """Keep distinct questions separate even when they share a topic or an authority.

    Only the filtered inquiry can reach persistence after receipt validation.
    The follow-up directory carries no text, document aliases or rejected keys.
    """

    inquiry: "Inquiry"
    follow_up: dict[str, tuple[AuthorityGap, ...]]


class Inquiry(AnalysisRecord):
    """Research can retain open questions. Filing cannot silently promote them."""

    issues: list[Issue] = Field(min_length=4, max_length=_MAX_ISSUES)
    # The catalog is the union of per-issue citations, not one authority per issue.
    versions: list[OfficialVersion] = Field(
        default_factory=list,
        max_length=_MAX_ISSUES * _MAX_AUTHORITIES_PER_ISSUE,
    )
    questions: list[Question] = Field(default_factory=list, max_length=12)

    @classmethod
    def parse_response(cls, text: str) -> "Inquiry":
        """Describe schema failures without reflecting keys, values or free-form messages."""
        try:
            return cls.model_validate_json(text)
        except ValidationError as error:
            codes: set[str] = set()
            known = (
                set(cls.model_fields)
                | set(Issue.model_fields)
                | set(OfficialVersion.model_fields)
            )
            for problem in error.errors(
                include_input=False, include_context=False, include_url=False
            ):
                path = ".".join(
                    key
                    for key in problem["loc"]
                    if isinstance(key, str) and key in known
                )
                codes.add((path or "root") + ":" + problem["type"])
            raise ValueError(",".join(sorted(codes)[:12])) from None

    def bind_consultations(self, sources: list[OfficialVersion]) -> "Inquiry":
        """Resolve suggestions against official records. Unconfirmed leads stay open."""
        return self.review_consultations(sources).inquiry

    def review_consultations(
        self,
        sources: list[OfficialVersion],
        *,
        known_on: date | None = None,
        temporal: tuple[TemporalReceipt, ...] = (),
    ) -> ConsultationReview:
        """Separate an omitted proposal from an absent or out-of-period version."""
        if temporal and known_on is None:
            raise PreparationRejected("invalid_receipt")
        reviews = (
            TemporalReceipt.package(temporal, known_on)
            if known_on is not None
            else {}
        )
        follow_up: dict[str, tuple[AuthorityGap, ...]] = {}
        available: dict[str, OfficialVersion] = {}
        for source in sources:
            if source != available.setdefault(source.identifier, source):
                raise PreparationRejected("duplicate_version")
        used: dict[str, OfficialVersion] = {}
        issues: list[Issue] = []
        for number, issue in enumerate(self.issues, 1):
            keys: list[str] = []
            reasons: set[AuthorityGap] = set()
            if not issue.authorities:
                reasons.add("not_proposed")
            for key in issue.authorities:
                source = available.get(key)
                if source is None:
                    reasons.add("not_in_catalog")
                elif reviews:
                    review = reviews.get(key)
                    if (
                        review is None
                        or review.reading.source.version != source
                    ):
                        raise PreparationRejected("invalid_receipt")
                    review.require_use(
                        number, issue.model_dump_json(), issue.on
                    )
                    keys.append(key)
                    used[key] = source
                elif not source.applies(issue.on, known_on=known_on):
                    reasons.add("outside_interval")
                else:
                    keys.append(key)
                    used[key] = source
            if reasons:
                follow_up[f"q{number}"] = tuple(sorted(reasons))
            gap = issue.gap
            if len(keys) != len(issue.authorities) and not gap:
                gap = "Fondement à vérifier dans une version officielle applicable."
            supporting = dict.fromkeys(issue.support)
            contrary = dict.fromkeys(issue.against)
            shared = dict.fromkeys(
                [*issue.both, *(ref for ref in supporting if ref in contrary)]
            )
            issues.append(
                Issue.model_validate(
                    {
                        **issue.model_dump(),
                        "authorities": list(dict.fromkeys(keys)),
                        "gap": gap,
                        "support": [
                            ref for ref in supporting if ref not in shared
                        ],
                        "against": [
                            ref for ref in contrary if ref not in shared
                        ],
                        "both": list(shared),
                    }
                )
            )
        return ConsultationReview(
            inquiry=Inquiry(
                issues=issues,
                versions=list(used.values()),
                questions=self.questions,
            ),
            follow_up=follow_up,
        )

    def defer_unseen(self, delivered: set[str]) -> "Inquiry":
        """Keep unresolved pointers as lookup requests only, never as evidence links."""
        issues: list[Issue] = []
        for issue in self.issues:
            missing = (
                set(issue.support + issue.against + issue.both) - delivered
            )
            if not missing:
                issues.append(issue)
                continue
            gap = (
                "À rechercher avant toute utilisation : "
                + ", ".join(sorted(missing))
                + "."
            )
            if issue.gap:
                gap += " " + issue.gap
            issues.append(
                Issue.model_validate(
                    {
                        **issue.model_dump(),
                        "gap": gap,
                        "support": [
                            item for item in issue.support if item in delivered
                        ],
                        "against": [
                            item for item in issue.against if item in delivered
                        ],
                        "both": [
                            item for item in issue.both if item in delivered
                        ],
                    }
                )
            )
        return self.model_copy(update={"issues": issues})

    def validate_record(
        self,
        delivered: set[str],
        consulted: dict[str, str],
        day: date,
        *,
        temporal: tuple[TemporalReceipt, ...] = (),
    ) -> None:
        """Require complete review axes and scope-bound independent lookup receipts."""
        versions = {row.identifier: row for row in self.versions}
        if len(versions) != len(self.versions):
            raise PreparationRejected("duplicate_version")
        try:
            reviews = TemporalReceipt.package(temporal, day)
        except ValueError:
            raise PreparationRejected("invalid_receipt") from None
        if temporal and reviews.keys() != versions.keys():
            raise PreparationRejected("invalid_receipt")
        for version in self.versions:
            receipt = consulted.get(version.fingerprint())
            if receipt is None:
                raise PreparationRejected("missing_consultation")
            if not re.fullmatch(r"[a-f0-9]{64}", receipt):
                raise PreparationRejected("invalid_receipt")
            if reviews:
                review = reviews[version.identifier]
                try:
                    review.verify(version, day)
                except ValueError:
                    raise PreparationRejected("inapplicable_version") from None
                if review.digest() != receipt or {
                    use.question for use in review.uses
                } != {
                    n
                    for n, issue in enumerate(self.issues, 1)
                    if version.identifier in issue.authorities
                }:
                    raise PreparationRejected("invalid_receipt")
        if not {"venue", "admissibility", "power", "merits"} <= {
            issue.topic for issue in self.issues
        }:
            raise PreparationRejected("missing_axis")
        for number, issue in enumerate(self.issues, 1):
            issue.verify(
                delivered, versions, day, question=number, reviews=reviews
            )
        if set(versions) != {
            key for issue in self.issues for key in issue.authorities
        }:
            raise PreparationRejected("unbound_source")

    def evidence(self) -> set[str]:
        """Count evidence once even if it supports several propositions."""
        return {
            key
            for issue in self.issues
            for key in (*issue.support, *issue.against, *issue.both)
        }
