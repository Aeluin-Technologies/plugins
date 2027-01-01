"""Bound independent GOL operations for one freshly authorized principal."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
from typing import Protocol

from galadril_plugin_sdk.instances import Instance


class ReadingPort(Protocol):
    """Authorize each read independently, including previously seen records."""

    def get(self, identifier: str, /) -> Awaitable[Instance]: ...


_CONCURRENCY = 4


async def _batches[K, T](
    keys: tuple[K, ...], operation: Callable[[K], Coroutine[object, object, T]]
) -> AsyncIterator[tuple[T, ...]]:
    """Stop at a failed group. The caller retains responsibility for committed writes."""
    for start in range(0, len(keys), _CONCURRENCY):
        batch = keys[start : start + _CONCURRENCY]
        try:
            async with asyncio.TaskGroup() as group:
                requests = [group.create_task(operation(key)) for key in batch]
        except ExceptionGroup as failures:
            # Keep single SDK denials catchable without flattening unrelated errors.
            first = failures.exceptions[0]
            if all(type(item) is type(first) for item in failures.exceptions):
                raise first from failures
            raise
        yield tuple(request.result() for request in requests)


async def ordered_map[K, T](
    keys: tuple[K, ...], operation: Callable[[K], Coroutine[object, object, T]]
) -> tuple[T, ...]:
    """Collect independent operations in caller order without sharing authorizations."""
    result: list[T] = []
    async for batch in _batches(keys, operation):
        result.extend(batch)
    return tuple(result)


async def authorized_rows(
    store: ReadingPort, keys: tuple[str, ...]
) -> AsyncIterator[Instance]:
    """Read in input order and join each group before exposing any of its rows."""

    async def read(key: str) -> Instance:
        row = await store.get(key)
        if row.instance_id != key:
            raise ValueError("Mismatched pleading source")
        return row

    async for rows in _batches(keys, read):
        for row in rows:
            yield row


class _RevisionChanged(Exception):
    """Stop independent workers on the first stale revision."""


async def revisions_match(
    store: ReadingPort, pins: tuple[Instance, ...]
) -> bool:
    """Reauthorize every pin independently without retaining access decisions."""
    remaining = iter(pins)

    async def verify(_: int) -> None:
        # The event loop advances the shared iterator before each suspension.
        for pin in remaining:
            current = await store.get(pin.instance_id)
            if current.instance_id != pin.instance_id:
                raise ValueError("Mismatched pleading source")
            if current != pin:
                raise _RevisionChanged

    try:
        await ordered_map(tuple(range(min(len(pins), _CONCURRENCY))), verify)
    except _RevisionChanged:
        return False
    return True
