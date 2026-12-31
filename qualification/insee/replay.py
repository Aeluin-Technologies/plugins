"""Offline qualification of two INSEE releases and a later Eurostat capture."""

import sys
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from re import fullmatch

from galadril_plugins.economics.sdmx import PROFILES, as_of, parse_eurostat

type Growth = tuple[Decimal, ...]
_LIMIT = 1_000_000
_PERIODS = ("2025-Q2", "2025-Q3", "2025-Q4", "2026-Q1")
_COLUMNS = ("", "2025T2", "2025T3", "2025T4", "2026T1", "2025", "2026 (acquis)")
_CAPTION = "Le PIB et ses composantes en volumes chaînés (variations en %, données CVS-CJO)"
_FIRST = date(2026, 4, 30)
_DETAIL = date(2026, 5, 29)
_PAGES = {
    _FIRST: (
        "8986227.html",
        "35b702abdfb7329e16182eedcd784f148171f95ca52fe54d96f0f84fd99d755e",
    ),
    _DETAIL: (
        "8999175.html",
        "e467b0487db228aec39b7ea4d48e57f46115d0ed169b1614f5cb5514d01d704f",
    ),
}
_EUROSTAT = "7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b"
_CAPTURE = datetime(2026, 12, 30, 22, 46, 5, 552558, tzinfo=UTC)


def verified(payload: bytes, digest: str) -> bytes:
    """Reject mutated or oversized inputs before interpretation."""
    if len(payload) > _LIMIT or sha256(payload).hexdigest() != digest:
        raise ValueError("unrecognized release bytes")
    return payload


def _load(directory: Path, name: str, digest: str) -> bytes:
    with (directory / name).open("rb") as stream:
        return verified(stream.read(_LIMIT + 1), digest)


class _Table(HTMLParser):
    """Read text from matching cells, ignoring unrelated tables and scripts."""

    def __init__(self) -> None:
        super().__init__()
        self.dates: list[str] = []
        self.headers: list[tuple[str, ...]] = []
        self.rows: list[tuple[str, ...]] = []
        self._active = False
        self.matches = 0
        self._capture = ""
        self._buffer: list[str] = []
        self._row: list[str] = []

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Track date banners, captions and the cells in a matching table."""
        classes = (dict(attrs).get("class") or "").split()
        if (
            tag == "caption"
            or (tag == "div" and "date-diffusion" in classes)
            or (self._active and tag in ("td", "th"))
        ):
            self._capture = tag
            self._buffer = []
        if tag == "tr":
            self._row = []

    def handle_data(self, data: str) -> None:
        """Preserve text across nested inline elements."""
        if self._capture:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Collect only the GDP row and matching table header."""
        if tag == self._capture:
            text = " ".join("".join(self._buffer).split())
            self._capture = ""
            if tag == "caption":
                self._active = text == _CAPTION
                if self._active:
                    self.matches += 1
            elif tag == "div":
                if text.startswith("Paru le"):
                    self.dates.append(text[-10:])
            else:
                self._row.append(text)
        if tag == "tr" and self._active and self._row:
            if self._row[0] == "PIB":
                self.rows.append(tuple(self._row))
            elif self._row[0] == "":
                self.headers.append(tuple(self._row))
        if tag == "table":
            self._active = False


def bulletin(payload: bytes, released: date) -> Growth:
    """Read the fixed four-quarter window, refusing missing or ambiguous cells."""
    if not 0 < len(payload) <= _LIMIT:
        raise ValueError("invalid bulletin size")
    table = _Table()
    table.feed(payload.decode("utf-8"))
    table.close()
    if (
        table.dates != [released.strftime("%d/%m/%Y")]
        or table.matches != 1
        or table.headers != [_COLUMNS]
        or len(table.rows) != 1
    ):
        raise ValueError("unexpected INSEE release or table")
    row = table.rows[0]
    if len(row) != len(_COLUMNS) or any(
        not fullmatch(r"-?[0-9]{1,3},[0-9]", v) for v in row[1:5]
    ):
        raise ValueError("invalid quarterly GDP changes")
    return tuple(Decimal(v.replace(",", ".")) for v in row[1:5])


def published_by(releases: dict[date, Growth], day: date) -> Growth | None:
    """Select the most recent prior calendar day, avoiding intraday assumptions."""
    eligible = [release for release in releases if release < day]
    return releases[max(eligible)] if eligible else None


def eurostat_growth(payload: bytes) -> Growth:
    """Convert consecutive adjusted French GDP levels into rounded growth rates."""
    (profile,) = tuple(
        item for item in PROFILES if item.identifier == "NAMQ_10_GDP"
    )
    observations = parse_eurostat(
        payload, acquired_at=_CAPTURE, profile=profile
    )
    levels: dict[str, Decimal] = {}
    for obs in as_of(observations, _CAPTURE):
        if obs.geo == "FR" and obs.value is not None and obs.value > 0:
            levels[obs.period] = obs.value
    periods = ("2025-Q1", *_PERIODS)
    if any(p not in levels for p in periods):
        raise ValueError("missing quarterly GDP level")
    return tuple(
        ((levels[b] / levels[a] - 1) * 100).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        for a, b in zip(periods[:-1], periods[1:], strict=True)
    )


def replay(directory: Path) -> None:
    """Verify all capture pins and report release revisions and subsequent gaps."""
    releases = {
        day: bulletin(_load(directory, *metadata), day)
        for day, metadata in _PAGES.items()
    }
    first = published_by(releases, date(2026, 5, 1))
    detailed = published_by(releases, date(2026, 5, 30))
    if (
        first is None
        or detailed is None
        or first[-1] != Decimal("0.0")
        or detailed[-1] != Decimal("-0.1")
    ):
        raise ValueError("headline mismatch")
    later = eurostat_growth(_load(directory, "gdp21.csv", _EUROSTAT))
    print(
        "period,first,detailed,revision_pp,december,december_minus_detailed_pp"
    )
    for period, a, b, c in zip(_PERIODS, first, detailed, later, strict=True):
        print(period, a, b, b - a, c, c - b, sep=",")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Expected an offline receipt directory")
    replay(Path(sys.argv[1]))
