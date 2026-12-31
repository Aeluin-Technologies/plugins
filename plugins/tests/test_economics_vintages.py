"""OECD historical edition invariants."""

import unittest
from datetime import UTC, datetime
from itertools import permutations

from galadril_plugins.economics.vintages import Timing, parse_archive, replay

_HEADER = "DATAFLOW,REF_AREA,FREQ,MEASURE,UNIT_MEASURE,ACTIVITY,EDITION,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MULT,DECIMALS,BASE_PER"
_GDP = "OECD.SDD.STES:DSD_STES_REVISIONS@DF_STES_REVISIONS(4.0),FRA,Q,B1GQ_Q,XDC,_T,"
_TIME = datetime(2026, 1, 1, tzinfo=UTC)


def _payload(*rows: str) -> bytes:
    return (
        _HEADER + "\r\n" + "".join(_GDP + row + "\r\n" for row in rows)
    ).encode()


class ArchiveTests(unittest.TestCase):
    def test_isolate_revisions(self) -> None:
        for rows in permutations(
            ("202005,2020-Q1,100,A,0,0,", "202006,2020-Q1,98,A,0,0,")
        ):
            archive = parse_archive(_payload(*rows), _TIME)
            self.assertEqual(archive.levels("202005"), {"2020-Q1": 100.0})
            self.assertEqual(archive.levels("202006"), {"2020-Q1": 98.0})
            self.assertEqual(archive.levels("202004"), {})
            self.assertEqual(archive.acquired_at, _TIME)

    def test_bad_records(self) -> None:
        good = "202005,2020-Q1,100,A,0,0,"
        for bad in ["202013", "202603", "202003"]:
            with self.assertRaises(ValueError):
                parse_archive(_payload(good.replace("202005", bad)), _TIME)
        for value in ("0", "NaN", "-1", "1e999", "inf", ""):
            with self.assertRaises(ValueError):
                parse_archive(_payload(good.replace("100", value)), _TIME)
        for payload in (
            _payload(good, good),
            _payload(good).replace(b"FRA", b"DEU"),
            _payload(good).replace(b"XDC", b"IX"),
            _payload(good).replace(b",0,0,", b",3,0,"),
            _payload(),
            b"",
        ):
            with self.assertRaises(ValueError):
                parse_archive(payload, _TIME)
        with self.assertRaises(ValueError):
            parse_archive(_payload(good), _TIME.replace(tzinfo=None))

    def test_break_not_imputed(self) -> None:
        capture = parse_archive(
            _payload("202005,2020-Q1,100,A,0,0,", "202006,2020-Q1,98,B,0,0,"),
            _TIME,
        )
        self.assertEqual(capture.levels("202006"), {})
        self.assertEqual(capture.editions["202006"][0].flag, "B")
        self.assertIsNone(capture.editions["202006"][0].published_at)

    def test_one_admissible_origin(self) -> None:
        def quarter(q: int) -> str:
            return f"{q // 4}-Q{1 + q % 4}"

        q0 = 2015 * 4
        gdp = parse_archive(
            _payload(
                *(
                    f"201506,{quarter(q)},{10000 + (q % 71) ** 2},A,0,0,"
                    for q in range(2000 * 4 + 3, q0 + 1)
                ),
                "201508,2015-Q1,100,A,0,0,",
                "201508,2015-Q2,101,A,0,0,",
                *(
                    f"202601,{quarter(q)},110,A,0,0,"
                    for q in range(q0, 2026 * 4)
                ),
            ),
            _TIME,
        )
        ip = _payload(
            *(
                f"201506,{m // 12}-{m % 12 + 1:02},{10000 + (m % 29) ** 2},A,0,1,2015"
                for m in range(2000 * 12 + 11, 2015 * 12 + 4)
            )
        ).replace(b"Q,B1GQ_Q,XDC,_T", b"M,PRVM,IX,BTE")
        industry = parse_archive(ip, _TIME)
        now = replay(gdp, industry, Timing.NOWCAST)
        self.assertEqual(now.origins, (("2015Q2", "201506"),))
        self.assertEqual(len(now.rows), 6)
        self.assertEqual(len(now.gaps), 42)
        later = replay(gdp, industry, Timing.THIRD)
        self.assertEqual(len(later.rows), 40)
        self.assertEqual(later.origins, (("2015Q1", "201506"),))
        self.assertEqual(later.truths[0], ("2015Q2", "201508"))
        self.assertFalse(replay(gdp, industry).rows)
        for row in (*now.rows, *later.rows):
            if row.horizon <= 1:
                self.assertAlmostEqual(row.truth, 1.0)
            if row.model == "persistence":
                self.assertAlmostEqual(
                    row.point,
                    100
                    * (
                        (10000 + (q0 % 71) ** 2)
                        / (10000 + ((q0 - 1) % 71) ** 2)
                        - 1
                    ),
                )


if __name__ == "__main__":
    unittest.main()
