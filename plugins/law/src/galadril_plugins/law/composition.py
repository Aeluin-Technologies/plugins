"""Bind author-supplied aliases to local, ordered paragraph references."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from .writing import AuthorityId, Ground, Narrative, Page, Passage

_PAGE = re.compile(r"\[pD?([0-9]{1,3}):([1-9][0-9]{0,4})(!?)\]")
_LAW = re.compile(r"\[a([1-9][0-9]*)\]")


def _lines(value: str) -> tuple[str, ...]:
    if not value.strip() or re.search(r"\[p\d+\]", value):
        raise ValueError("Missing paragraph or page number")
    return tuple(line.strip() for line in value.splitlines() if line.strip())


@dataclass(frozen=True, slots=True, repr=False)
class Binder:
    """The host supplies only checked, delivered pages and linked timeline IDs.

    Page numbers address a stable document alias across the submission.
    Authority ordinals address one ground only. Neither is a public exhibit number.
    """

    pages: Mapping[tuple[str, int], Page]
    events: Mapping[str, tuple[str, ...]]

    def _passage(self, line: str, basis: tuple[AuthorityId, ...]) -> Passage:
        pages: list[Page] = []
        authorities: list[AuthorityId] = []

        featured: int | None = None

        def locate(match: re.Match[str]) -> str:
            nonlocal featured
            key = (f"D{int(match[1]):02}", int(match[2]))
            if key not in self.pages:
                raise ValueError("Unknown exhibit page")
            page = self.pages[key]
            if page.page != key[1]:
                raise ValueError("Mismatched exhibit page")
            if page not in pages:
                pages.append(page)
            ordinal = 1 + pages.index(page)
            if match[3]:
                if featured is not None:
                    raise ValueError("Ambiguous principal exhibit")
                featured = ordinal
            return f"[p{ordinal}]"

        def cite(match: re.Match[str]) -> str:
            ordinal = int(match[1])
            if ordinal > len(basis):
                raise ValueError("Unbound authority")
            key = basis[ordinal - 1]
            if key not in authorities:
                authorities.append(key)
            return f"[a{1 + authorities.index(key)}]"

        bound = _LAW.sub(cite, _PAGE.sub(locate, line))
        return Passage(
            text=bound,
            featured=featured,
            pages=tuple(pages),
            authorities=tuple(authorities),
        )

    def narrate(self, text: str) -> tuple[Narrative, ...]:
        """Retain the writer's paragraph order and attach matching source events."""
        result: list[Narrative] = []
        for line in _lines(text):
            paragraph = self._passage(line, ())
            if any(
                not self.events.get(page.exhibit) for page in paragraph.pages
            ):
                raise ValueError("Unbound narrative source")
            events = dict.fromkeys(
                event
                for page in paragraph.pages
                for event in self.events[page.exhibit]
            )
            result.append(
                Narrative(
                    text=paragraph.text,
                    pages=paragraph.pages,
                    featured=paragraph.featured,
                    events=tuple(events),
                )
            )
        return tuple(result)

    def ground(
        self,
        heading: str,
        text: str,
        basis: tuple[AuthorityId, ...],
        *,
        new: bool = False,
    ) -> Ground:
        """Localize anchored authorities without moving one to a different paragraph."""
        parts = tuple(self._passage(line, basis) for line in _lines(text))
        if len(set(basis)) != len(basis) or set(basis) != {
            k for p in parts for k in p.authorities
        }:
            raise ValueError("Unplaced or duplicate authority")
        return Ground(heading=heading, paragraphs=parts, new=new)
