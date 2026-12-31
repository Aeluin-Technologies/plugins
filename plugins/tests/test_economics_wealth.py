"""Public ECB stock snapshots and independent distribution checks."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256

from galadril_plugins.economics.sdmx import as_of
from galadril_plugins.economics.wealth import (
    compare_shares,
    parse_ecb_shares,
    parse_ecb_stocks,
    wealth_distribution,
)

_CLOCK = datetime(2026, 12, 30, tzinfo=UTC)
_HEADER = b"KEY,FREQ,REF_AREA,REF_SECTOR,ACCOUNT_ENTRY,STO,INSTR_ASSET,DWA_GRP,UNIT_MEASURE,VALUATION,TRANSFORMATION,TIME_PERIOD,OBS_VALUE,OBS_STATUS,CONF_STATUS,PRE_BREAK_VALUE,COMMENT_OBS,TIME_FORMAT,COMMENT_TS,COMPILING_ORG,DATA_COMP,DECIMALS,DISS_ORG,TIME_PER_COLLECT,TITLE,TITLE_COMPL,UNIT_MULT\r\n"
_BSI = b"KEY,FREQ,REF_AREA,ADJUSTMENT,BS_REP_SECTOR,BS_ITEM,MATURITY_ORIG,DATA_TYPE,COUNT_AREA,BS_COUNT_SECTOR,CURRENCY_TRANS,BS_SUFFIX,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF,OBS_PRE_BREAK,OBS_COM,TIME_FORMAT,BREAKS,COLLECTION,COMPILING_ORG,DISS_ORG,DOM_SER_IDS,PUBL_ECB,PUBL_MU,PUBL_PUBLIC,UNIT_INDEX_BASE,COMPILATION,DECIMALS,NAT_TITLE,SOURCE_AGENCY,TITLE,TITLE_COMPL,UNIT,UNIT_MULT\r\n"
_MONEY = b"BSI.M.U2.Y.V.M30.X.1.U2.2300.Z01.E,M,U2,Y,V,M30,X,1,U2,2300,Z01,E,2026-03,1234.56,P,F,,,P1M,,E,,,,,,,,,2,,,M3,,EUR,6\r\n"


def _row(group: str, value: str) -> bytes:
    return f'DWA.Q.FR.S14.N.LE.NWA.{group}.EUR.S.N,Q,FR,S14,N,LE,NWA,{group},EUR,S,N,2026-Q2,{value},E,F,,,P3M,France,,,4,,E,"Households, stock",,6\r\n'.encode()


def _distribution(total: str = "100", bottom: str = "5") -> bytes:
    return _HEADER + b"".join(
        _row(group, value)
        for group, value in zip(
            ("B50", "D6", "D7", "D8", "D9", "D10", "_Z"),
            (bottom, "6", "8", "12", "15", "54", total),
            strict=True,
        )
    )


class TestWealth(unittest.TestCase):
    """Check acquisition, complete partitions, units and exact equality."""

    def test_share_clock_and_rounding(self) -> None:
        source = _distribution()
        rows = parse_ecb_stocks(source, acquired_at=_CLOCK)
        self.assertEqual(as_of(rows, _CLOCK - timedelta(microseconds=1)), ())
        result = wealth_distribution(
            reversed(rows), geo="FR", period="2026-Q2", cutoff=_CLOCK
        )
        self.assertEqual(result.share_percent("D10"), Decimal("54"))
        self.assertEqual(result.share_percent("B50"), Decimal("5"))
        self.assertEqual(result.payload_sha256, sha256(source).hexdigest())
        self.assertEqual(result.residual_millions, Decimal(0))
        self.assertIsNone(rows[0].published_at)
        with self.assertRaises(ValueError):
            result.share_percent("_Z")
        with self.assertRaises(ValueError):
            replace(result, groups=result.groups[:-1])
        with self.assertRaises(ValueError):
            wealth_distribution(
                (replace(rows[0], value=None), *rows[1:]),
                geo="FR",
                period="2026-Q2",
                cutoff=_CLOCK,
            )

    def test_incomplete_or_inconsistent_partition(self) -> None:
        first = parse_ecb_stocks(_distribution(), acquired_at=_CLOCK)
        later = _CLOCK + timedelta(days=1)
        subset = parse_ecb_stocks(_HEADER + _row("D6", "6"), acquired_at=later)
        for series in (
            subset,
            first + subset,
            parse_ecb_stocks(_distribution("100.051"), acquired_at=later),
            parse_ecb_stocks(_distribution("0"), acquired_at=later),
        ):
            with self.assertRaises(ValueError):
                wealth_distribution(
                    series, geo="FR", period="2026-Q2", cutoff=later
                )
        with self.assertRaises(ValueError):
            wealth_distribution(
                first, geo="I10", period="2026-Q2", cutoff=_CLOCK
            )

    def test_complete_replacement_and_no_splicing(self) -> None:
        old = parse_ecb_stocks(_distribution(), acquired_at=_CLOCK)
        new = parse_ecb_stocks(
            _distribution("105", "10"), acquired_at=_CLOCK + timedelta(days=1)
        )
        for order in (old + new, new + old):
            for elapsed, expected in ((0, "100"), (1, "105")):
                visible = wealth_distribution(
                    order,
                    geo="FR",
                    period="2026-Q2",
                    cutoff=_CLOCK + timedelta(days=elapsed),
                )
                self.assertEqual(visible.total_millions, Decimal(expected))

    def test_signed_wealth_and_tolerance(self) -> None:
        for index in range(-5, 6):
            expected = Decimal(index) / 100
            series = parse_ecb_stocks(
                _distribution(str(Decimal(94) - expected), "-1"),
                acquired_at=_CLOCK,
            )
            result = wealth_distribution(
                series, geo="FR", period="2026-Q2", cutoff=_CLOCK
            )
            self.assertEqual(result.residual_millions, expected)
            self.assertLess(result.share_percent("B50"), 0)

    def test_official_percentages_are_independent(self) -> None:
        source = (
            (_HEADER + _row("B50", "5") + _row("T10", "54.08"))
            .replace(b".N.LE.", b"._Z._Z.")
            .replace(b",N,LE,", b",_Z,_Z,")
            .replace(b"EUR", b"PT")
            .replace(b",6\r", b",0\r")
        )
        rows = parse_ecb_stocks(_distribution(), acquired_at=_CLOCK)
        later = _CLOCK + timedelta(seconds=30)
        official = parse_ecb_shares(source, acquired_at=later)
        with self.assertRaises(ValueError):
            parse_ecb_stocks(source, acquired_at=later)
        with self.assertRaises(ValueError):
            parse_ecb_shares(_distribution(), acquired_at=later)
        with self.assertRaises(ValueError):
            compare_shares(
                rows + official, geo="FR", period="2026-Q2", cutoff=_CLOCK
            )
        bottom, top = compare_shares(
            rows + official, geo="FR", period="2026-Q2", cutoff=later
        )
        with self.assertRaises(ValueError):
            compare_shares(
                (*rows, replace(official[0], confidentiality="C"), official[1]),
                geo="FR",
                period="2026-Q2",
                cutoff=later,
            )
        self.assertTrue(bottom.within_tolerance)
        self.assertFalse(top.within_tolerance)
        self.assertEqual(top.official_percent, Decimal("54.08"))
        self.assertEqual(top.computed_percent, Decimal("54"))
        self.assertEqual(top.difference_pp, Decimal("-0.08"))

    def test_money_and_credit(self) -> None:
        loans = _MONEY.replace(
            b"Y.V.M30.X.1.U2.2300", b"N.A.A20.A.1.U2.2250"
        ).replace(b"Y,V,M30,X,1,U2,2300", b"N,A,A20,A,1,U2,2250")
        rows = parse_ecb_stocks(_BSI + _MONEY + loans, acquired_at=_CLOCK)
        self.assertEqual(len(as_of(rows, _CLOCK)), 2)
        self.assertEqual(rows[1].value, Decimal("1234.56"))
        self.assertEqual(dict(rows[0].dimensions)["s_adj"], "Y")
        self.assertEqual(dict(rows[1].dimensions)["s_adj"], "N")

    def test_reject_drift(self) -> None:
        ok = _distribution()
        for bad in (
            b"",
            _HEADER,
            b"other",
            _HEADER + b"bad",
            _HEADER + b'"',
            ok + _row("B50", "1"),
            ok.replace(b",E,F", b",E,C"),
            ok.replace(b"NWA", b"F2M"),
            ok.replace(b"B50", b"D1"),
            ok.replace(b".FR.", b".I10."),
            ok.replace(b",6\r", b",3\r"),
            ok.replace(b",5,E", b",,E"),
            ok.replace(b",5,E", b",nan,E"),
            _BSI + _MONEY.replace(b"EUR", b"USD"),
            _BSI + _MONEY.replace(b"P1M", b"P3M"),
            _BSI + _MONEY.replace(b"1234.56", b"-1"),
            _BSI + _MONEY.replace(b"M30", b"M20"),
        ):
            with self.assertRaises(ValueError):
                parse_ecb_stocks(bad, acquired_at=_CLOCK)


if __name__ == "__main__":
    unittest.main()
