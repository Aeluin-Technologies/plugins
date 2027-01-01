"""Bound legal transport diagnostics to a closed vocabulary across MCP and OTLP."""

from enum import StrEnum

import httpx
from galadril_plugin_clients.mcp import ResponseTooLarge
from opentelemetry import trace


class Failure(StrEnum):
    """No query, document, credential, provider error or response body is exported."""

    MISSING = "missing_credentials"
    CREDENTIALS = "invalid_credentials"
    AUTH = "authentication"
    DENIED = "access_denied"
    LIMIT = "rate_limited"
    FILTER = "invalid_filters"
    NOT_FOUND = "not_found"
    REDIRECT = "redirect"
    HTTP = "http_error"
    UPSTREAM = "upstream"
    CONNECT = "connection"
    READ = "read_timeout"
    OPEN = "connect_timeout"
    POOL = "pool_timeout"
    TIMEOUT = "timeout"
    PROTOCOL = "protocol"
    NETWORK = "transport"
    SIZE = "response_too_large"
    INVALID = "invalid_response"

    def record(self, span: trace.Span, stage: str) -> None:
        """Attach stable attributes to a child span even for handled failures."""
        span.set_attribute("mcp.failure.reason", self.value)
        span.set_attribute("mcp.failure.stage", stage)
        span.set_attribute("error.type", self.value)
        span.set_status(trace.StatusCode.ERROR)


def rejected(status: int) -> Failure:
    """Map rejected requests separately from transport and decoding failures."""
    if 300 <= status < 400:
        return Failure.REDIRECT
    return {
        400: Failure.FILTER,
        401: Failure.AUTH,
        403: Failure.DENIED,
        404: Failure.NOT_FOUND,
        408: Failure.TIMEOUT,
        422: Failure.FILTER,
        429: Failure.LIMIT,
        504: Failure.TIMEOUT,
    }.get(status, Failure.UPSTREAM if status >= 500 else Failure.HTTP)


def transport(error: Exception) -> Failure:
    """Classify by exception type only, never by interpolating its details."""
    match error:
        case ResponseTooLarge():
            return Failure.SIZE
        case httpx.ReadTimeout():
            return Failure.READ
        case httpx.ConnectTimeout():
            return Failure.OPEN
        case httpx.PoolTimeout():
            return Failure.POOL
        case httpx.TimeoutException() | TimeoutError():
            return Failure.TIMEOUT
        case httpx.ConnectError():
            return Failure.CONNECT
        case httpx.ProtocolError():
            return Failure.PROTOCOL
        case httpx.HTTPError():
            return Failure.NETWORK
        case _:
            return Failure.INVALID


def delegated_failure(error: Exception) -> tuple[str, str, int | None]:
    """Support prior MCP clients without trusting arbitrary exception attributes."""
    kind: object = getattr(error, "kind", None)
    stage: object = getattr(error, "stage", None)
    status: object = getattr(error, "status", None)
    return safe_failure(stage, kind, status)


def safe_failure(
    stage: object, kind: object, status: object
) -> tuple[str, str, int | None]:
    """Accept only closed vocabulary metadata from a transport or tool response."""
    known = {
        *(f.value for f in Failure),
        "catalogue_mismatch",
        "unsupported_encoding",
        "authority_expired",
        "multiple_failures",
        "unavailable",
        "unconfirmed",
    }
    stages = {
        "credentials",
        "oauth",
        "request",
        "cooldown",
        "decode",
        "gateway_transport",
        "delegation_rejected",
        "delegation_response",
        "provider_transport",
        "provider_result",
    }
    return (
        str(stage)
        if isinstance(stage, str) and stage in stages
        else "unconfirmed",
        str(kind) if isinstance(kind, str) and kind in known else "unconfirmed",
        status if type(status) is int and 100 <= status <= 599 else None,
    )
