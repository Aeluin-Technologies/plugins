"""Archived ECB changes use validity times and explicit deletion."""

import unittest
from datetime import UTC, datetime, timedelta
from itertools import permutations

from galadril_plugins.economics.sdmx import parse_rtd

_HEADER = b"KEY,FREQ,REF_AREA,ADJUSTMENT,RT_ECON_CONCEPT,RT_DENOM,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF,OBS_PRE_BREAK,OBS_COM,TIME_FORMAT,COLLECTION,COMPILING_ORG,DISS_ORG,DOM_SER_IDS,PUBL_MU,PUBL_PUBLIC,UNIT_INDEX_BASE,UNIT_PRICE_BASE,AGG_EQUN,COMPILATION,COVERAGE,DECIMALS,SOURCE_AGENCY,SOURCE_DETAIL,TITLE,TITLE_COMPL,UNIT,UNIT_MULT,ACTION,VALID_FROM,VALID_TO\n"
_PREFIX = b"RTD.Q.S0.S.G_GDPM_TO_C.E,Q,S0,S,G_GDPM_TO_C,E,2019-Q4,"
_FIRST = (
    _PREFIX
    + b"1.50,A,F,,,P3M,S,,,series,,,,,,,,2,,,Title,Title,EUR,6,Replace,2020-03-01T10:00:00Z,\n"
)
_DELETE = _PREFIX + b"," * 24 + b"Delete,,2020-04-01T10:00:00Z\n"
_LATER = _FIRST.replace(b"1.50", b"3.0").replace(
    b"03-01T10:00:00", b"04-01T10:00:01"
)
_INSTANT = datetime(2020, 4, 1, 10, tzinfo=UTC)


class TestHistory(unittest.TestCase):
    """Use synthetic history including a single-second withdrawal."""

    def test_release_order_and_delete(self) -> None:
        for rows in permutations((_FIRST, _DELETE, _LATER)):
            series = parse_rtd(_HEADER + b"".join(rows))
            first = series.first_release("2019-Q4")
            self.assertEqual(first, datetime(2020, 3, 1, 10, tzinfo=UTC))
            self.assertEqual(
                series.as_of(first - timedelta(microseconds=1)), {}
            )
            self.assertEqual(series.as_of(first), {"2019-Q4": 1.5})
            self.assertEqual(series.as_of(_INSTANT), {})
            self.assertEqual(
                series.as_of(_INSTANT + timedelta(seconds=1)), {"2019-Q4": 3.0}
            )
            with self.assertRaises(KeyError):
                series.first_release("2020-Q2")

    def test_production_and_capture_receipt(self) -> None:
        row = (
            _FIRST.replace(
                _PREFIX, b"RTD.M.S0.Y.I_XCONS.X,M,S0,Y,I_XCONS,X,2019-12,"
            )
            .replace(b"P3M,S,,,series,,,,", b"P1M,A,,,series,,,2021=100,")
            .replace(b"EUR,6", b"IX,0")
        )
        series = parse_rtd(_HEADER + row, acquired_at=_INSTANT)
        self.assertEqual(series.acquired_at, _INSTANT)
        self.assertEqual(series.as_of(_INSTANT), {"2019-12": 1.5})
        with self.assertRaises(ValueError):
            parse_rtd(_HEADER + row.replace(b"2021=100", b"2015=100"))

    def test_invalid_representation(self) -> None:
        for payload in (
            b"",
            b"\x00",
            b"wrong",
            _HEADER,
            _HEADER + b'"',
            _HEADER + b"short",
        ):
            with self.assertRaises(ValueError):
                parse_rtd(payload)

    def test_invalid_archive(self) -> None:
        for row in (
            _FIRST + _FIRST,
            _FIRST.replace(b"Replace", b"Delete"),
            _FIRST.replace(b"1.50", b"inf"),
            _FIRST.replace(b"EUR", b"USD"),
            _FIRST.replace(b"2019-Q4", b"2019-13"),
            _FIRST.replace(b"S0", b"EA20"),
            _FIRST.replace(b"Z,", b","),
            _DELETE,
            _FIRST.replace(b"A,F", b"A,C"),
            _FIRST.replace(b"1.50", b"0"),
            _FIRST.replace(b"1.50", b""),
            _FIRST.replace(b"Replace", b"Insert"),
        ):
            with self.assertRaises(ValueError):
                parse_rtd(_HEADER + row)


if __name__ == "__main__":
    unittest.main()
