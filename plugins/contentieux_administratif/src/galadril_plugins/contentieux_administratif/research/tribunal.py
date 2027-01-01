"""Read one administrative tribunal judgment from the publisher's monthly ZIP.

No caller-supplied host, archive name or member path. Neither the decision date
nor the archive timestamp establishes when the cabinet could read the text.
"""

import asyncio
import hashlib
import io
import json
import re
import zipfile
import zlib
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Self
from xml.etree import ElementTree

import httpx
from pydantic import JsonValue

from .diagnostics import Failure, rejected

_ORIGIN = "https://opendata.justice-administrative.fr"
_PUBLIC = _ORIGIN + "/recherche/shareFile/"
_KEY = re.compile(r"(TA[0-9]{2,3})-(DTA|ORTA)-([0-9]{7})-([0-9]{8})")
_DIRECTORY = 4 * 1024 * 1024
_LIMIT = 1024 * 1024


@dataclass(frozen=True, slots=True)
class TribunalKey:
    """Identify a single publication by court, document type, docket and date."""

    court: str
    kind: str
    number: str
    day: date

    @classmethod
    def parse(cls, key: str) -> Self:
        """Reject foreign paths and dates outside the published collection."""
        match = _KEY.fullmatch(key)
        if not match:
            raise ValueError("Invalid tribunal identifier")
        court, kind, number, day = match.groups()
        stamp = date.fromisoformat(day)
        if stamp < date(2022, 6, 30) or stamp > datetime.now(UTC).date():
            raise ValueError("Outside tribunal archive")
        return cls(court, kind, number, stamp)

    @property
    def member(self) -> str:
        return f"{self.court}/{self.kind}_{self.number}_{self.day:%Y%m%d}.xml"

    @property
    def url(self) -> str:
        return _PUBLIC + self.member.removesuffix(".xml")

    @property
    def archive(self) -> str:
        return f"{_ORIGIN}/DTA/{self.day:%Y/%m}/TA_{self.day:%Y%m}.zip"


def public_lead(url: str) -> str | None:
    """A public share link provides only a lookup key, never a receipt."""
    if not url.startswith(_PUBLIC):
        return None
    key = (
        url.removeprefix(_PUBLIC)
        .removesuffix(".xml")
        .replace("/", "-")
        .replace("_", "-")
    )
    try:
        ref = TribunalKey.parse(key)
    except ValueError:
        return None
    return key if url in {ref.url, ref.url + ".xml"} else None


class ArchiveFailure(ValueError):
    def __init__(self, reason: Failure) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class _Range:
    start: int
    total: int
    data: bytes


async def _part(
    http: httpx.AsyncClient,
    ref: TribunalKey,
    start: int | None = None,
    end: int | None = None,
) -> _Range:
    suffix = start is None
    span = f"-{_DIRECTORY}" if suffix else f"{start}-{end}"
    request = httpx.Request(
        "GET",
        ref.archive,
        headers={"Range": "bytes=" + span, "Accept-Encoding": "identity"},
    )
    response = await http.send(
        request, stream=True, auth=None, follow_redirects=False
    )
    try:
        if response.status_code != 206:
            raise ArchiveFailure(
                rejected(response.status_code)
                if response.status_code >= 300
                else Failure.PROTOCOL
            )
        parsed = re.fullmatch(
            r"bytes ([0-9]{1,10})-([0-9]{1,10})/([0-9]{1,10})",
            response.headers["content-range"]
            if "content-range" in response.headers
            else "",
        )
        if (
            not parsed
            or response.headers.get("content-encoding", "identity")
            != "identity"
        ):
            raise ArchiveFailure(Failure.PROTOCOL)
        first, last, total = map(int, parsed.groups())
        expected = (
            (max(0, total - _DIRECTORY), total - 1) if suffix else (start, end)
        )
        coordinates = (first, last)
        if (
            coordinates != expected
            or not 0 <= first <= last < total <= 512 * 1024 * 1024
        ):
            raise ArchiveFailure(Failure.PROTOCOL)
        size = last - first + 1
        data = bytearray()
        async for chunk in response.aiter_bytes():
            if len(data) + len(chunk) > size:
                raise ArchiveFailure(Failure.SIZE)
            data.extend(chunk)
        if len(data) != size:
            raise ArchiveFailure(Failure.INVALID)
        return _Range(first, total, bytes(data))
    finally:
        await response.aclose()


class _Window(io.BufferedIOBase):
    """Expose absolute ZIP offsets only within the two bounded byte ranges."""

    def __init__(self, tail: _Range) -> None:
        super().__init__()
        self.tail = tail
        self.member: _Range | None = None
        self.position = 0

    def tell(self) -> int:
        return self.position

    def seekable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = 0, /) -> int:
        self.position = (0, self.position, self.tail.total)[whence] + offset
        if not 0 <= self.position <= self.tail.total:
            raise OSError("Outside archive")
        return self.position

    def read(self, size: int | None = -1, /) -> bytes:
        end = (
            self.tail.total
            if size is None or size < 0
            else min(self.position + size, self.tail.total)
        )
        for part in (self.tail, self.member):
            if (
                part
                and part.start <= self.position
                and end <= part.start + len(part.data)
            ):
                begin = self.position - part.start
                self.position = end
                return part.data[begin : end - part.start]
        raise OSError("Missing archive range")


def _directory(window: _Window, ref: TribunalKey) -> zipfile.ZipInfo:
    with zipfile.ZipFile(window) as archive:
        if archive.namelist().count(ref.member) != 1:
            raise ArchiveFailure(Failure.NOT_FOUND)
        member = archive.getinfo(ref.member)
        if (
            member.flag_bits & 1
            or member.compress_type
            not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            or not 0 < member.file_size <= _LIMIT
            or not 0 < member.compress_size <= _LIMIT
            or not 0 <= member.header_offset < window.tail.total
        ):
            raise ArchiveFailure(Failure.INVALID)
        return member


def _parse(window: _Window, key: str, ref: TribunalKey) -> dict[str, JsonValue]:
    with zipfile.ZipFile(window) as archive:
        raw = archive.read(ref.member)
    text = raw.decode("utf-8-sig")
    if "<!" in text or "\x00" in text:
        raise ValueError("Unsupported XML")
    root = ElementTree.fromstring(text)
    if root.tag != "Document" or any(
        len(root.findall(name)) != 1
        for name in ("Donnees_Techniques", "Dossier", "Decision")
    ):
        raise ValueError("Unexpected root")

    def field(name: str) -> str:
        (node,) = root.findall(name)
        if len(node):
            raise ValueError("Malformed identity")
        return (node.text or "").strip()

    if (
        field("Donnees_Techniques/Identification") != ref.member.split("/")[1]
        or field("Dossier/Code_Juridiction") != ref.court
        or field("Dossier/Numero_Dossier") != ref.number
        or field("Dossier/Date_Lecture") != ref.day.isoformat()
    ):
        raise ValueError("Tribunal identity mismatch")
    court = field("Dossier/Nom_Juridiction")
    (integral,) = root.findall("Decision/Texte_Integral")
    body = "\n".join(s.strip() for s in integral.itertext() if s.strip())
    if not court.casefold().startswith("tribunal administratif ") or not body:
        raise ValueError("Empty decision")
    record: dict[str, JsonValue] = dict(
        id=key,
        num=ref.number,
        juridiction=court,
        dateTexte=ref.day.isoformat(),
        texte=body,
    )
    data: dict[str, JsonValue] = dict(
        text=record,
        official_url=ref.url,
        archive=ref.archive,
        member=ref.member,
        xml_sha256=hashlib.sha256(raw).hexdigest(),
    )
    return dict(
        provider="justice_administrative",
        operation="consult",
        id=key,
        origin=_ORIGIN,
        retrieved_at=datetime.now(UTC).isoformat(),
        citation_verified=False,
        data=data,
        sha256=hashlib.sha256(
            json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest(),
    )


async def read_decision(
    http: httpx.AsyncClient, key: str
) -> dict[str, JsonValue]:
    """Fail closed on an unavailable, oversized or nonmatching official member."""
    ref = TribunalKey.parse(key)
    try:
        async with asyncio.timeout(25):
            tail = await _part(http, ref)
            window = _Window(tail)
            member = await asyncio.to_thread(_directory, window, ref)
            start = member.header_offset
            if start < tail.start:
                end = min(tail.total - 1, start + member.compress_size + 4095)
                part = await _part(http, ref, start, end)
                if part.total != tail.total:
                    raise ArchiveFailure(Failure.INVALID)
                window.member = part
            return await asyncio.to_thread(_parse, window, key, ref)
    except (
        OSError,
        zipfile.BadZipFile,
        zlib.error,
        ElementTree.ParseError,
        NotImplementedError,
    ) as exc:
        if isinstance(exc, TimeoutError):
            raise
        raise ArchiveFailure(Failure.INVALID) from exc
