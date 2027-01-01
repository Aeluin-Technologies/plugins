"""Private assessment of documentary support, independent of delivery receipts."""

import hashlib
import json
from dataclasses import dataclass
from typing import Literal, Self

from galadril_plugin_sdk.instances import DocumentId, Instance
from galadril_plugins.law.writing import FilingText, Passage, Record
from pydantic import Field, model_validator

from .graph import Evidence, one, text
from .prose import ExhibitCheck


class ProofReview(Record):
    """Owner finding after comparing the entire paragraph to unmasked originals.

    The reviewer supplies the documents actually needed to substantiate the
    paragraph, including any decisive source omitted from the published text.
    An unresolved identity remains a private question. Neither a page receipt
    nor a successful citation match is an assessment of meaning.
    """

    key: str = Field(pattern=r"^[a-f0-9]{64}$")
    publication: Literal[
        "pending", "suitable", "internal", "duty_unresolved", "overstated"
    ] = "pending"
    result: Literal[
        "supported",
        "unsupported",
        "identity_unresolved",
        "no_documentary_claim",
    ]
    documents: tuple[DocumentId, ...] = Field(
        default=(), repr=False, max_length=128
    )

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (
            len(set(self.documents)) != len(self.documents)
            or (self.result == "supported" and not self.documents)
            or (self.result == "no_documentary_claim" and self.documents)
        ):
            raise ValueError("Invalid documentary review")
        return self


@dataclass(frozen=True, slots=True, repr=False)
class ProofTarget:
    """A paragraph in the current owner scope. Its key is not a permission."""

    key: str
    ground: int
    ordinal: int
    heading: str | None
    passage: Passage
    documents: tuple[str, ...]


def _target(
    scope: bytes,
    ground: int,
    ordinal: int,
    heading: str | None,
    paragraph: Passage,
    exhibits: dict[str, Instance],
    checks: dict[str, ExhibitCheck],
) -> ProofTarget:
    documents: dict[str, None] = {}
    digest = hashlib.sha256(scope)
    digest.update(json.dumps((ground, ordinal, heading)).encode())
    digest.update(paragraph.model_dump_json().encode())
    for page in paragraph.pages:
        row = exhibits[page.exhibit]
        document = one(row.body.documents)
        documents[document] = None
        check = checks.get(page.exhibit)
        digest.update(
            json.dumps(
                (
                    row.instance_id,
                    row.revision,
                    document,
                    text(row, "fingerprint", optional=True),
                    check.model_dump_json() if check else None,
                )
            ).encode()
        )
    return ProofTarget(
        digest.hexdigest(),
        ground,
        ordinal,
        heading,
        paragraph,
        tuple(documents),
    )


async def proof_targets(
    evidence: Evidence,
    filing: Instance,
    case_id: str,
    proceeding_id: str,
    author_id: str,
    prose: FilingText,
    checks: tuple[ExhibitCheck, ...],
) -> tuple[ProofTarget, ...]:
    """Reuse only page bindings already authorized by the public projection."""
    scope = json.dumps(
        (
            "proof/1",
            filing.tenant_id,
            filing.actor_id,
            filing.workspace_id,
            filing.installation_id,
            case_id,
            proceeding_id,
            author_id,
            filing.instance_id,
            filing.revision,
            filing.definition.generation,
        )
    ).encode()
    pins = {item.exhibit: item for item in checks}
    passages: list[tuple[int, int, str | None, Passage]] = [
        (0, n, None, p) for n, p in enumerate(prose.narrative, 1)
    ]
    passages.extend(
        (i, n, g.heading, p)
        for i, g in enumerate(prose.grounds, 1)
        for n, p in enumerate(g.paragraphs, 1)
    )
    exhibits = {
        key: await evidence.entity(key, "Exhibit")
        for key in {page.exhibit for _, _, _, p in passages for page in p.pages}
    }
    return tuple(
        _target(scope, i, n, heading, paragraph, exhibits, pins)
        for i, n, heading, paragraph in passages
    )


def proof_issues(
    targets: tuple[ProofTarget, ...], reviews: tuple[ProofReview, ...]
) -> set[str]:
    """Report all independent gaps without exporting private source identifiers."""
    supplied = {review.key: review for review in reviews}
    if len(supplied) != len(reviews):
        raise ValueError("Duplicate support review")
    issues: set[str] = set()
    for target in targets:
        review = supplied.pop(target.key, None)
        if review is not None and review.publication != "suitable":
            issues.add("publication." + review.publication)
        if review is None:
            issues.add("evidence.review_required")
        elif review.result in ("unsupported", "identity_unresolved"):
            issues.add("evidence." + review.result)
        elif set(review.documents) - set(target.documents):
            issues.add("evidence.uncited_source")
        elif set(target.documents) - set(review.documents):
            issues.add("evidence.unverified_citation")
    if supplied:
        issues.add("evidence.stale_review")
    return issues
