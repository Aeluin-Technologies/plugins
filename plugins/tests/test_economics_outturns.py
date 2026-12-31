"""Annual comparisons must keep price bases and release roles separate."""

import unittest
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from itertools import permutations
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from galadril_plugins.economics.outturns import (
    Area,
    Spring,
    VolumePath,
    archive,
    compare,
    parse_spring,
    replay,
)

_TIME = datetime(2026, 12, 30, tzinfo=UTC)


def _path(year: int, area: Area = Area.FRANCE) -> VolumePath:
    return VolumePath(
        area,
        year,
        2015 if year < 2025 else 2020,
        "billion EUR",
        tuple(map(Decimal, (100, 110, 121, 125, 150, 165))),
    )


def _spring(year: int) -> Spring:
    listed = date(year, 5, 15)
    return Spring(
        listed,
        listed,
        _TIME,
        f"{year:064x}",
        _path(year),
        _path(year, Area.EURO_AREA_20),
    )


def _chapter() -> bytes:
    header = "CODE;COUNTRY;SUB-CHAPTER;TITLE;UNIT;" + "".join(
        f"{year};" for year in range(1960, 2027)
    )
    path = (
        ";GDP;Gross domestic product at 2020 reference levels ;billion EUR;"
        + "NA;" * 61
    )
    return "\r\n".join(
        (
            header,
            "EA20.1.2.0.0.OVGD;other basis",
            "EA20.1.1.0.0.OVGD;Euro area" + path + "500;510;520;530;540;550   ",
            "FRA.1.1.0.0.OVGD;France" + path + "100;110;121;125;150;165   ",
        )
    ).encode("ascii")


def _zip(chapter: bytes) -> bytes:
    data = BytesIO()
    with ZipFile(data, "w") as archive_file:
        member = ZipInfo("AMECO6.TXT", (2025, 5, 26, 12, 11, 0))
        archive_file.writestr(member, chapter)
    return data.getvalue()


def _parse_fixture(chapter: bytes) -> Spring:
    payload = _zip(chapter)
    pins = {sha256(payload).hexdigest(): date(2025, 5, 19)}
    with patch.object(archive, "_SPRINGS", pins):
        return parse_spring(payload, _TIME)


class SpringTests(unittest.TestCase):
    def test_exact_capture_and_series_selection(self) -> None:
        payload = _zip(_chapter())
        digest = sha256(payload).hexdigest()
        result = _parse_fixture(_chapter())
        self.assertEqual(result.sha256, digest)
        self.assertEqual(result.acquired_at, _TIME)
        self.assertEqual(result.listed, date(2025, 5, 19))
        self.assertEqual(result.member_modified, date(2025, 5, 26))
        self.assertEqual(result.france, _path(2025))
        self.assertEqual(
            result.euro_area.levels,
            tuple(map(Decimal, (500, 510, 520, 530, 540, 550))),
        )
        with self.assertRaisesRegex(ValueError, "unapproved"):
            parse_spring(payload, _TIME)
        with (
            patch.object(archive, "_SPRINGS", {digest: date(2025, 5, 19)}),
            self.assertRaisesRegex(ValueError, "unapproved"),
        ):
            parse_spring(_zip(_chapter().replace(b"165", b"166")), _TIME)

    def test_pinned_chapter_must_still_match_annual_profile(self) -> None:
        data = _chapter()
        for bad, reason in (
            (data.replace(b"2026;", b"2025;"), "annual layout"),
            (data.replace(b"EA20.", b"EA21."), "missing or ambiguous"),
            (data + b"\r\n" + data.splitlines()[-1], "missing or ambiguous"),
            (data.replace(b"125;150;", b"125;"), "annual columns"),
            (
                data.replace(b"2020 reference", b"2010 reference"),
                "GDP metadata",
            ),
            (data.replace(b"125;150;", b"125;NA;"), "missing volume"),
            (bytes(4_000_001), "member size limit"),
        ):
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(ValueError, reason),
            ):
                _parse_fixture(bad)

    def test_unknown_archive_is_not_backdated(self) -> None:
        with self.assertRaisesRegex(ValueError, "unapproved"):
            parse_spring(b"untrusted zip", _TIME)
        with self.assertRaisesRegex(ValueError, "size limit"):
            parse_spring(bytes(8_000_001), _TIME)
        with self.assertRaises(ValueError):
            parse_spring(b"", _TIME.replace(tzinfo=None))
        with self.assertRaises(ValueError):
            replace(
                _spring(2025),
                member_modified=date(2025, 5, 26),
                acquired_at=datetime(2025, 5, 20, tzinfo=UTC),
            )
        with self.assertRaises(ValueError):
            replace(_spring(2024), france=_path(2025))

    def test_rebasing_keeps_growth_and_never_uses_later_data_for_benchmarks(
        self,
    ) -> None:
        issue = _path(2024)
        later = _path(2025)
        for k in (1, 3, 7, 100):
            observation = replace(
                later, levels=tuple(x * k for x in later.levels)
            )
            row = compare(issue, observation)
            self.assertEqual(row.forecast, 20)
            self.assertAlmostEqual(row.estimate, 400 / 121)
            self.assertAlmostEqual(row.error, 20 - 400 / 121)
            self.assertAlmostEqual(row.persistence, 400 / 121)
            self.assertAlmostEqual(row.mean_three, (20 + 400 / 121) / 3)
        self.assertEqual(compare(issue, _path(2026)).forecast, 10)

    def test_unmatched_and_missing(self) -> None:
        issue = _path(2023)
        with self.assertRaisesRegex(ValueError, "invalid annual profile"):
            replace(issue, reference_year=2017)
        for later in (
            _path(2023),
            _path(2026),
            _path(2024, Area.EURO_AREA_20),
            replace(_path(2024), unit="other"),
        ):
            with self.assertRaises(ValueError):
                compare(issue, later)
        for levels in (
            issue.levels[:-1],
            (Decimal("NaN"),) * 6,
            (Decimal(0),) * 6,
        ):
            with self.assertRaises(ValueError):
                replace(issue, levels=levels)
        for y in (2019, 2025):
            with self.assertRaises(ValueError):
                issue.growth(y)
        with self.assertRaises(ValueError):
            replay((_spring(2024),) * 4)

    def test_order_and_complete_panel(self) -> None:
        archives = tuple(_spring(year) for year in range(2023, 2027))
        expected = replay(archives)
        self.assertEqual(tuple(len(s.rows) for s in expected), (3, 2, 3, 2))
        for s in expected:
            self.assertFalse(s.passed)
            self.assertEqual(s.persistence_rmse, 0)
            self.assertAlmostEqual(s.rmse, s.mae)
            self.assertAlmostEqual(s.bias, s.mae)
        for ordering in permutations(archives):
            self.assertEqual(replay(ordering), expected)


if __name__ == "__main__":
    unittest.main()
