"""Synthetic release tables and negative controls for pinned replay."""

import unittest
from datetime import date
from decimal import Decimal
from hashlib import sha256

from .replay import bulletin, eurostat_growth, published_by, verified

_RELEASE = date(2026, 4, 30)
_PAGE = """<div class="date-diffusion"><span>Paru le :</span>30/04/2026</div>
<table><caption>Le PIB et ses composantes en volumes chaînés (variations en&nbsp;%, données CVS-CJO)</caption>
<tr><th></th><th>2025T2</th><th>2025T3</th><th>2025T4</th><th>2026T1</th><th>2025</th><th>2026 (acquis)</th></tr>
<tr><th>PIB </th><td>0,2</td><td>0,3</td><td>-1,1</td><td>2,9</td><td>9,0</td><td>9,5</td></tr></table>""".encode()


class TestReplay(unittest.TestCase):
    """Distinguish release calendar from economic reference periods."""

    def test_quarterly_only(self) -> None:
        series = bulletin(_PAGE, _RELEASE)
        self.assertEqual(
            series,
            (Decimal("0.2"), Decimal("0.3"), Decimal("-1.1"), Decimal("2.9")),
        )
        self.assertIsNone(published_by({_RELEASE: series}, _RELEASE))
        self.assertEqual(
            published_by({_RELEASE: series}, date(2026, 5, 1)), series
        )

    def test_reject_drift(self) -> None:
        for page in (
            _PAGE + _PAGE,
            _PAGE.replace(
                b"</table>",
                b"</table><table>"
                + _PAGE.split(b"<table>")[1].split(b"<tr>")[0]
                + b"</table>",
            ),
            _PAGE.replace(b"CVS-CJO", b"NSA"),
            _PAGE.replace(b"30/04", b"01/05"),
            _PAGE.replace(b"2026T1", b"2026T2"),
            _PAGE.replace(b"2,9", b"nan"),
            _PAGE.replace(b"PIB", b"Other"),
            b"",
        ):
            with self.assertRaises(ValueError):
                bulletin(page, _RELEASE)

    def test_calendar_revisions(self) -> None:
        early = bulletin(_PAGE, _RELEASE)
        revised = tuple(v - Decimal("0.1") for v in early)
        releases = {date(2026, 5, 29): revised, _RELEASE: early}
        self.assertEqual(published_by(releases, date(2026, 5, 29)), early)
        self.assertEqual(published_by(releases, date(2026, 5, 30)), revised)

    def test_adjacent_growth_and_no_cross_area_fill(self) -> None:
        header = b"DATAFLOW,LAST UPDATE,freq,unit,s_adj,na_item,geo,TIME_PERIOD,OBS_VALUE,OBS_FLAG,CONF_STATUS\n"
        rows = [
            f"ESTAT:NAMQ_10_GDP(1.0),23/12/26 11:00:00,Q,CLV20_MEUR,SCA,B1GQ,FR,{quarter},{value},,\n".encode()
            for quarter, value in zip(
                ("2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4", "2026-Q1"),
                ("100", "100.05", "100", "99.95", "100"),
                strict=True,
            )
        ]
        self.assertEqual(
            eurostat_growth(header + b"".join(reversed(rows))),
            (Decimal("0.1"), Decimal("0.0"), Decimal("-0.1"), Decimal("0.1")),
        )
        source = header + b"".join(rows)
        for incomplete in (
            source.replace(b"FR,2025-Q2", b"EA21,2025-Q2"),
            source.replace(b",100.05,", b",,"),
            source.replace(b",100.05,", b",0,"),
        ):
            with self.assertRaises(ValueError):
                eurostat_growth(incomplete)

    def test_pin(self) -> None:
        self.assertEqual(verified(_PAGE, sha256(_PAGE).hexdigest()), _PAGE)
        with self.assertRaises(ValueError):
            verified(_PAGE, "0" * 64)


if __name__ == "__main__":
    unittest.main()
