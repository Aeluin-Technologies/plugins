"""Private WSGI adapter factories for immutable, independently pinned files."""

from datetime import datetime

from galadril_plugin_sdk.snapshot import SnapshotApp

from ..sdmx import DataStructure, parse_eurostat, parse_rtd


def dynare_source(payload: bytes, digest: str, credential: str) -> SnapshotApp:
    """Serve a bounded UTF-8 model as inert text, never interpreting directives.

    Raise ValueError on an invalid pin, credential, size or text representation.
    Only an isolated, approved parser can establish model validity.
    """
    snapshot = SnapshotApp(payload, digest, credential)
    if b"\x00" in payload or not payload.decode("utf-8").strip():
        raise ValueError("Invalid model text")
    return snapshot


def sdmx_source(
    payload: bytes,
    digest: str,
    credential: str,
    *,
    acquired_at: datetime,
    structure: DataStructure | None = None,
) -> SnapshotApp:
    """Validate a pinned Eurostat release before serving its exact CSV bytes.

    Supply the aware acquisition clock from the trusted retrieval record.
    Pass a reviewed DSD to enforce codelists and dimension order.
    Raise ValueError if validation fails. No request can trigger parsing.
    """
    snapshot = SnapshotApp(payload, digest, credential)
    if not parse_eurostat(
        payload, acquired_at=acquired_at, structure=structure
    ):
        raise ValueError("Empty statistical snapshot")
    return snapshot


def rtd_source(
    payload: bytes,
    digest: str,
    credential: str,
    *,
    acquired_at: datetime,
) -> SnapshotApp:
    """Serve one pinned ECB RTD archive partition through the worker port.

    Raise ValueError on an invalid pin, size, credential or archive history.
    Use disjoint reference periods for partitions so that a period's full
    sequence of revisions and withdrawals remains in a single capture.
    """
    snapshot = SnapshotApp(payload, digest, credential)
    archive = parse_rtd(payload, acquired_at=acquired_at)
    if archive.acquired_at is None:
        raise ValueError("Missing ECB capture time")
    return snapshot
