"""Read bounded, authorized evidence from the public GOL SDK."""

from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Protocol

from galadril_plugin_sdk.instances import (
    Instance,
    InstanceContext,
    InstanceSearch,
)
from galadril_plugins.contentieux_administratif.litigation.correspondence import (
    MAX_REVIEWED_SOURCES,
    Source,
)
from galadril_plugins.contentieux_administratif.litigation.reads import (
    authorized_rows,
    ordered_map,
    revisions_match,
)


class PleadingRecords(Protocol):
    """The owner session supplies exact entity lookups and authorized relations."""

    def get(self, instance_id: str) -> Awaitable[Instance]: ...

    def search(
        self, query: InstanceSearch
    ) -> Awaitable[tuple[Instance, ...]]: ...


def one[T](items: tuple[T, ...]) -> T:
    """Reject implicit choices from incomplete or ambiguous evidence."""
    if len(items) != 1:
        raise ValueError("Missing or ambiguous pleading source")
    return items[0]


def role(row: Instance, name: str) -> str:
    """Resolve a mandatory single relation endpoint."""
    return one(row.body.roles.get(name, ()))


def text(row: Instance, key: str, *, optional: bool = False) -> str:
    """Restrict headings and locators to single lines without control characters."""
    value = row.body.fields.get(key)
    if optional and value is None:
        return ""
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value.encode()) > 32768
    ):
        raise ValueError("Invalid pleading field")
    clean = value.replace("\n", "") if key in {"body", "relief"} else value
    if not clean.replace("\u00a0", " ").replace("\u202f", " ").isprintable():
        raise ValueError("Invalid control in pleading")
    return value


@dataclass(frozen=True, slots=True)
class Targets:
    """One relation and its expected target type under the supplied scope."""

    relation: str
    entity: str
    roles: dict[str, str]


class Evidence:
    """Bound a preview independently of individual SDK reads.

    Each additional record must share the first record's full SDK scope
    before its fields or endpoints can be used. Keep every revision for
    review. The vault also checks the total encoded request size.

    Context responses can omit edges. Search each relation by its endpoint
    and reject a saturated page instead of silently truncating the filing.
    """

    def __init__(self, store: PleadingRecords) -> None:
        self.store = store
        self._selected: dict[str, Instance] = {}

    def _select(
        self, row: Instance, symbol: str, *, relation: bool
    ) -> Instance:
        pin = row.definition
        if (
            row.state != "active"
            or pin.ontology_id != "law.core"
            or pin.module_version not in {"0.8.0", "0.9.0", "0.10.0"}
            or pin.symbol != symbol
            or pin.kind != ("relation" if relation else "entity")
            or self._selected.get(row.instance_id, row) != row
        ):
            raise ValueError("Invalid or changed pleading source")
        if row.instance_id not in self._selected:
            if len(self._selected) >= MAX_REVIEWED_SOURCES:
                raise ValueError("Too many pleading preview sources")
            anchor = next(iter(self._selected.values()), None)
            if (
                anchor
                and anchor.definition.module_version != pin.module_version
            ):
                raise ValueError("Mixed legal schema generations")
            InstanceContext(
                version=1,
                instances=(row,) if anchor is None else (anchor, row),
            )
            self._selected[row.instance_id] = row
        return row

    async def entity(self, identifier: str, symbol: str) -> Instance:
        """Resolve a single entity without retrieving its entire neighborhood."""
        current = self._selected.get(identifier) or await self.store.get(
            identifier
        )
        if current.instance_id != identifier:
            raise ValueError("Mismatched pleading source")
        return self._select(current, symbol, relation=False)

    async def links(self, symbol: str, **roles: str) -> tuple[Instance, ...]:
        """Match every supplied role, starting with the narrowest endpoint."""
        endpoint = next(iter(roles.values()))
        results = await self.store.search(
            InstanceSearch(symbol=symbol, related_to=endpoint, limit=64)
        )
        if len(results) >= 64:
            raise ValueError("Too many pleading relations")
        # A reply and its request are both TimelineEntry endpoints. A reverse
        # edge is not a second release of the original request.
        if symbol == "CaseTimeline" and roles.get("target") == endpoint:
            results = tuple(
                row
                for row in results
                if not (
                    row.body.roles.get("request") == (endpoint,)
                    and endpoint not in row.body.roles.get("target", ())
                )
            )
        for row in results:
            if any(
                identifier not in row.body.roles.get(key, ())
                for key, identifier in roles.items()
            ):
                raise ValueError("Conflicting filing relation")
        return tuple(
            self._select(row, symbol, relation=True)
            for row in sorted(results, key=lambda match: match.instance_id)
        )

    async def entities(
        self, requests: tuple[tuple[str, str], ...]
    ) -> tuple[Instance, ...]:
        """Resolve independent endpoints once per preview, validating every occurrence."""
        expected: dict[str, str] = {}
        for identifier, symbol in requests:
            if expected.setdefault(identifier, symbol) != symbol:
                raise ValueError("Ambiguous target type")
        missing = tuple(key for key in expected if key not in self._selected)
        if len(self._selected) + len(missing) > MAX_REVIEWED_SOURCES:
            raise ValueError("Too many pleading preview sources")
        async for row in authorized_rows(self.store, missing):
            self._select(row, expected[row.instance_id], relation=False)
        return tuple(
            self._select(self._selected[key], symbol, relation=False)
            for key, symbol in requests
        )

    async def related(
        self, *requests: Targets
    ) -> tuple[tuple[Instance, ...], ...]:
        """Validate all edges before opening any targets, without nested fan-out."""

        async def endpoints(request: Targets) -> tuple[str, ...]:
            links = await self.links(request.relation, **request.roles)
            ids = [
                target
                for link in links
                for target in link.body.roles.get("target", ())
            ]
            if len(ids) != len(set(ids)) or len(ids) > 64:
                raise ValueError("Ambiguous or oversized target set")
            return tuple(sorted(ids))

        groups = await ordered_map(requests, endpoints)
        await self.entities(
            tuple(
                (key, request.entity)
                for request, ids in zip(requests, groups, strict=True)
                for key in ids
            )
        )
        return tuple(
            tuple(self._selected[key] for key in ids) for ids in groups
        )

    async def targets(
        self, symbol: str, entity: str, **roles: str
    ) -> tuple[Instance, ...]:
        """Resolve all unique targets in a stable order independent of row order."""
        return one(await self.related(Targets(symbol, entity, roles)))

    def pin_production(self, rows: tuple[Instance, ...]) -> None:
        """Bind original rows, including membership, before any public projection."""
        for row in rows:
            self._select(
                row,
                row.definition.symbol,
                relation=row.definition.kind == "relation",
            )
        if len(self._selected) > MAX_REVIEWED_SOURCES:
            raise ValueError("Too many reviewed sources")

    async def refresh(self) -> None:
        """Reauthorize the exact pinned rows before persisting a derived assessment."""
        if not await revisions_match(
            self.store, tuple(self._selected.values())
        ):
            raise ValueError("Source changed during review")

    def sources(self) -> tuple[Source, ...]:
        """Retain the complete, validated preview in deterministic order."""
        return tuple(
            Source(
                row.instance_id,
                row.revision,
                row.definition,
                row.body.documents,
            )
            for row in sorted(
                self._selected.values(), key=lambda item: item.instance_id
            )
        )
