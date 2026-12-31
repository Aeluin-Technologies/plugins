"""Restrict a Scribe drafting contract to evidence delivered in this owner session."""

import json
import re
from dataclasses import dataclass

from pydantic import JsonValue, TypeAdapter

from .writing import Page


def closed_preference(
    specification: str,
    prefix: str,
    authorized: frozenset[str],
    delivered: frozenset[str],
) -> str:
    """Bind compact reference fields to a fresh read of the same scoped originals.

    Call only after retrieval. The host supplies both sets after joining on
    authenticated identities and fingerprints. Document text and model answers
    cannot grant access. Page-level and original checks still apply separately.
    """
    header, separator, body = specification.partition("\n")
    if header != "application/json" or not separator or len(body) > 2000:
        raise ValueError("Invalid project shape")
    contract = TypeAdapter(dict[str, JsonValue]).validate_json(body)
    if not re.fullmatch("[A-Z]", prefix) or any(
        not re.fullmatch(prefix + "[0-9]{2,3}", key)
        for key in authorized | delivered
    ):
        raise ValueError("Invalid source alias")
    choices = sorted(authorized & delivered)
    if not 1 <= len(choices) <= 32:
        raise ValueError("Retrieve or group evidence before drafting")
    token = "code:" + prefix
    replacement = "enum:" + "|".join(choices)

    def visit(node: JsonValue) -> JsonValue:
        if isinstance(node, dict):
            return {k: visit(v) for k, v in node.items()}
        if isinstance(node, list):
            return [visit(v) for v in node]
        return replacement if node == token else node

    restricted = visit(contract)
    result = json.dumps(restricted, separators=(",", ":"), ensure_ascii=False)
    if restricted == contract or len(result) > 2000:
        raise ValueError("Missing or oversized evidence shape")
    return header + separator + result


@dataclass(frozen=True, slots=True, repr=False)
class Reading:
    """Host-proven page identity, including owner, matter and run in the scope key."""

    scope: str
    page: Page
    sha256: str

    def __post_init__(self) -> None:
        if not self.scope.strip() or not re.fullmatch(
            "[a-f0-9]{64}", self.sha256
        ):
            raise ValueError("Incomplete owner receipt")


def admitted_pages(
    scope: str, authorized: tuple[Reading, ...], delivered: tuple[Reading, ...]
) -> frozenset[Page]:
    """Join independent owner and delivery records without trusting model aliases."""
    current = {read for read in authorized if read.scope == scope}
    if len({read.page for read in current}) != len(current):
        raise ValueError("Conflicting original versions")
    return frozenset(read.page for read in current.intersection(delivered))


def declaration(
    authorized: frozenset[str],
    enclosed: frozenset[str],
    markers: dict[str, str],
) -> str:
    """Bind opted-in Scribe fields to this packet and anonymous retrieval markers.

    A direct alias is allowed only for a complete enclosure. Other aliases
    require a search hit. The full digest, ordered pages, original pins and
    the enclosure transport must still be checked after generation.
    """
    if (
        not enclosed <= authorized
        or not 1 <= len(authorized) <= 32
        or any(not re.fullmatch("[A-Z][0-9]{2,3}", name) for name in authorized)
    ):
        raise ValueError("Invalid source declaration")
    choices = {name: "direct" for name in enclosed}
    stamps: set[str] = set()
    for digest, name in markers.items():
        if (
            not re.fullmatch("[0-9a-f]{64}", digest)
            or name not in authorized
            or digest[:24] in stamps
        ):
            raise ValueError("Unbound or ambiguous source marker")
        stamps.add(digest[:24])
        choices.setdefault(name, digest[:24])
    if set(choices) != set(authorized):
        raise ValueError("Unbound source")
    return "@sources " + " ".join(
        f"{key}={choices[key]}" for key in sorted(choices)
    )
