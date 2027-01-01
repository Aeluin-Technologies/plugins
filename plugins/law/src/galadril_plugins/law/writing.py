"""Versioned, court-facing prose for law.core 0.8 Filing.body.

Keep a litigation review outside this value. References are ordinal within one
paragraph and bind to authorized records before any template can consume them.
"""

import re
from typing import Annotated, Literal

from galadril_plugin_sdk.instances import InstanceId
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

AuthorityId = Annotated[
    str,
    Field(
        pattern=r"^(?:(?:LEGIARTI|CETATEXT|JURITEXT)[0-9]{12}|TA[0-9]{2,3}-(?:DTA|ORTA)-[0-9]{7}-[0-9]{8})$"
    ),
]
ANCHOR = re.compile(r"\[([pai])([1-9][0-9]*)\]")


class Record(BaseModel):
    """Literal, closed records. Validation errors must not echo matter data."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )


def literal(value: str) -> str:
    """Reject structural delimiters. Never treat a literal as a trusted command."""
    if (
        not value.strip()
        or not value.replace("\u00a0", " ").replace("\u202f", " ").isprintable()
        or re.search(
            r"[\[\]\\|]|(?:(?:LEGIARTI|CETATEXT|JURITEXT)\d+|TA[0-9]{2,3}-(?:DTA|ORTA)-[0-9]{7}-[0-9]{8})",
            value,
        )
    ):
        raise ValueError("Invalid literal paragraph")
    return value


class Page(Record):
    """A page in the current inventory or in an earlier verified filing."""

    exhibit: InstanceId
    page: int = Field(ge=1, le=99999)
    filing: InstanceId | None = None

    def __hash__(self) -> int:
        """Distinguish identical exhibit and page numbers from separate filings."""
        return hash((self.filing, self.exhibit, self.page))


type _Ordinal = Annotated[int, Field(ge=1)]
type _Featured = _Ordinal | Annotated[tuple[_Ordinal, ...], Field(min_length=2)]


def _unmarked(value: _Featured | None) -> bool:
    return value is None


class Passage(Record):
    """One unit of reasoning. No fixed sequence of rhetorical moves is imposed."""

    text: str = Field(
        description="Use [i1] for authority 1 directly in the sentence instead of repeating a literal citation. Supply the grammatical introduction e.g. « Aux termes de l’article [i1] » outside any quotation. [a1] is parenthetical, [p1] is a page. Keep all anchors outside quotations."
    )
    pages: tuple[Page, ...] = ()
    featured: _Featured | None = Field(
        default=None,
        exclude_if=_unmarked,
        description="One ordinal or several distinct current pages to name at their anchors.",
    )
    authorities: tuple[AuthorityId, ...] = ()
    locators: tuple[
        Annotated[
            str,
            Field(
                pattern=r"^(?:(?:pts?\.?|§) [1-9][0-9]{0,3}(?:(?:, | et | à )[1-9][0-9]{0,3})*)?$"
            ),
        ],
        ...,
    ] = ()

    @property
    def named_pages(self) -> tuple[int, ...]:
        """Keep previous single-page filings byte compatible on the wire."""
        if self.featured is None:
            return ()
        if isinstance(self.featured, int):
            return (self.featured,)
        return self.featured

    @model_validator(mode="after")
    def placements(self) -> "Passage":
        literal(ANCHOR.sub("", self.text))
        named = self.named_pages
        if len(set(named)) != len(named) or any(
            ordinal > len(self.pages)
            or self.pages[ordinal - 1].filing is not None
            or self.text.count(f"[p{ordinal}]") != 1
            for ordinal in named
        ):
            raise ValueError("Expected one current anchor per named page")
        if self.locators and len(self.locators) != len(self.authorities):
            raise ValueError("Unbound pinpoint")
        if any(ANCHOR.search(q[0]) for q in re.finditer("«[^»]+»", self.text)):
            raise ValueError("References cannot be inside a quotation")
        inline = [int(m[2]) for m in ANCHOR.finditer(self.text) if m[1] == "i"]
        if len(inline) != len(set(inline)):
            raise ValueError("Repeated inline authority")
        for kind, sources in (("p", self.pages), ("ai", self.authorities)):
            indices = {
                int(m[2]) for m in ANCHOR.finditer(self.text) if m[1] in kind
            }
            if indices != set(range(1, len(sources) + 1)) or len(
                set(sources)
            ) != len(sources):
                raise ValueError("Missing or orphaned reference")
        return self


class Narrative(Passage):
    """A factual paragraph can cite several events and omit irrelevant dates."""

    events: tuple[InstanceId, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def provenance(self) -> "Narrative":
        if (
            self.authorities
            or not self.pages
            or len(set(self.events)) != len(self.events)
        ):
            raise ValueError(
                "Missing narrative evidence or legal argument in facts"
            )
        return self


class Ground(Record):
    """An approved public point. The original pleadings remain separate."""

    heading: str
    paragraphs: tuple[Passage, ...] = Field(min_length=1)
    new: bool = False
    section: str | None = Field(
        default=None,
        description="Author-approved heading grouping grounds by disputed act or common issue.",
    )

    @field_validator("section")
    @classmethod
    def heading_group(cls, value: str | None) -> str | None:
        return literal(value) if value is not None else None

    @field_validator("heading")
    @classmethod
    def title(cls, value: str) -> str:
        return literal(value)


class FilingText(Record):
    """Persist only authored prose, never private instructions or rejected points."""

    format: Literal["law.prose/1"] = "law.prose/1"
    narrative: tuple[Narrative, ...] = ()
    grounds: tuple[Ground, ...] = Field(min_length=1)

    def unconsulted(self, consulted: frozenset[Page]) -> frozenset[Page]:
        """Require evidence for each cited page in this authorized context.

        The caller derives the set from trusted reads of the corresponding
        originals. An inventory entry or a reference in another brief is
        insufficient. Original fingerprints and access are checked separately.
        """
        pages = {page for fact in self.narrative for page in fact.pages}
        pages.update(
            page
            for ground in self.grounds
            for paragraph in ground.paragraphs
            for page in paragraph.pages
        )
        return frozenset(pages.difference(consulted))

    def encode(self) -> str:
        """Fit the existing literal field without truncating any paragraph."""
        data = self.model_dump_json(exclude_none=True)
        if len(data.encode()) > 32768:
            raise ValueError("Filing exceeds the GOL field size")
        return data

    @classmethod
    def decode(cls, value: str) -> "FilingText | None":
        """Legacy prose remains readable. Never print a malformed structured envelope."""
        if not value.lstrip().startswith("{"):
            return None
        parsed = cls.model_validate_json(value)
        if parsed.encode() != value:
            raise ValueError("Noncanonical filing")
        return parsed
