"""BIS debt service and IMF growth replay, acquisition and sensitivity."""

import math
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from statistics import mean
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from galadril_plugins.economics.sdmx import as_of
from galadril_plugins.economics.stability import (
    ACQUIRED_AT,
    WEO_ACQUIRED_AT,
    Borrower,
    analyze,
    france_dsr,
    growth_index,
    replay_bis,
    replay_weo,
)


def _member() -> bytes:
    """Reshape bundled French values into an unordered bulk CSV with distractors."""
    periods = tuple(f"{1999 + i // 4}-Q{i % 4 + 1}" for i in range(110))
    header = "FREQ,Frequency,BORROWERS_CTY,Country,DSR_BORROWERS,Borrowers,DECIMALS,Dec,TITLE_TS,Series,"
    rows = [header + ",".join(periods)]
    observations = france_dsr()
    for sector in ("P", "H", "N"):
        values = [
            str(o.value)
            for o in observations
            if dict(o.dimensions)["DSR_BORROWERS"] == sector
        ]
        rows.append(
            f'Q,Quarterly,FR,France,{sector},"quoted, name",1,One,title,Q:FR:{sector},'
            + ",".join(values)
        )
    rows.extend(
        [
            "Q,Quarterly,IT,Italy,N,Other,1,One,title,Q:IT:N,999",
            "A,Annual,FR,France,P,Other,1,One,title,A:FR:P,999",
        ]
    )
    return "\n".join(rows).encode()


def _archive(member: bytes) -> bytes:
    """Match the fixed capture length with a legal ZIP comment."""
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr(ZipInfo("WS_DSR_csv_col.csv"), member)
    length = stream.tell()
    with ZipFile(stream, "a") as archive:
        archive.comment = b"x" * (10805 - length)
    return stream.getvalue()


class StabilityTests(unittest.TestCase):
    """No historical vintages can be inferred from this bulk release."""

    def test_bis_archive_reconstruction(self) -> None:
        member = _member()
        payload = _archive(member)
        self.assertEqual(len(payload), 10805)
        original = france_dsr()
        with patch(
            "galadril_plugins.economics.stability.bis._ARCHIVE",
            sha256(payload).hexdigest(),
        ):
            with self.assertRaisesRegex(ValueError, "member digest"):
                replay_bis(payload)
            with patch(
                "galadril_plugins.economics.stability.bis._CSV",
                sha256(member).hexdigest(),
            ):
                observations = replay_bis(payload)
                self.assertEqual(len(observations), 330)
                for seen, expected in zip(observations, original, strict=True):
                    self.assertEqual(seen.key, expected.key)
                    self.assertEqual(seen.value, expected.value)
                    self.assertEqual(
                        seen.payload_sha256, sha256(payload).hexdigest()
                    )
                with self.assertRaisesRegex(ValueError, "Unrecognised"):
                    replay_bis(payload[:-1] + b"z")

    def test_bis_csv_drift(self) -> None:
        member = _member()
        cases = (
            (member.replace(b"1999-Q1", b"1998-Q1"), "period mismatch"),
            (member.replace(b"15.2,", b"15.1,", 1), "projection"),
        )
        for raw, message in cases:
            payload = _archive(raw)
            with (
                self.subTest(message=message),
                patch(
                    "galadril_plugins.economics.stability.bis._ARCHIVE",
                    sha256(payload).hexdigest(),
                ),
                patch(
                    "galadril_plugins.economics.stability.bis._CSV",
                    sha256(raw).hexdigest(),
                ),
                self.assertRaisesRegex(ValueError, message),
            ):
                replay_bis(payload)

    def test_release(self) -> None:
        observations = france_dsr()
        self.assertEqual(len(observations), 330)
        self.assertEqual(
            as_of(observations, ACQUIRED_AT - timedelta(microseconds=1)), ()
        )
        self.assertEqual(len(as_of(observations, ACQUIRED_AT)), 330)
        self.assertEqual(len({o.key for o in observations}), 330)
        for o in observations:
            self.assertEqual(o.geo, "FR")
            self.assertIsNone(o.published_at)
            self.assertIsNone(o.vintage)
            self.assertIsNone(o.revision)
            self.assertEqual(o.dataflow, "BIS:WS_DSR(1.0)")
            self.assertEqual(dict(o.dimensions)["unit"], "PC_INCOME")

    def test_stress(self) -> None:
        for borrower, expected in (
            (Borrower.HOUSEHOLDS, 6.0),
            (Borrower.FIRMS, 59.4),
            (Borrower.PRIVATE, 20.3),
        ):
            ratios = [
                o.value
                for o in france_dsr()
                if dict(o.dimensions)["DSR_BORROWERS"] == borrower.value
                and o.value is not None
            ]
            self.assertEqual(len(ratios), 110)
            self.assertEqual(ratios[-1], Decimal(str(expected)))
            analysis = analyze(borrower, ACQUIRED_AT, -0.1)
            self.assertEqual(analysis.period, "2026-Q2")
            self.assertAlmostEqual(
                analysis.gap_pp,
                expected - float(mean(ratios[-41:-1])),
                delta=1e-10,
            )
            self.assertAlmostEqual(
                analysis.stressed_pct * 0.9, expected, delta=1e-10
            )
            self.assertEqual(
                analysis, analyze(borrower, ACQUIRED_AT.astimezone(), -0.1)
            )
            for k, period in (
                (1, analysis.persistence),
                (4, analysis.trailing_mean),
            ):
                errors = [
                    float(mean(ratios[i - k : i]) - ratios[i])
                    for i in range(44, 110)
                ]
                for sample, values in (
                    (period.full, errors),
                    (period.pandemic, errors[40:48]),
                ):
                    self.assertEqual(sample.count, len(values))
                    self.assertAlmostEqual(
                        sample.mae, mean(map(abs, values)), delta=1e-10
                    )
                    self.assertAlmostEqual(
                        sample.rmse,
                        math.sqrt(mean(x * x for x in values)),
                        delta=1e-10,
                    )
                    self.assertAlmostEqual(
                        sample.bias, mean(values), delta=1e-10
                    )

    def test_order_and_stress_boundaries(self) -> None:
        observations = france_dsr()
        self.assertEqual(
            as_of(observations, ACQUIRED_AT),
            as_of(reversed(observations), ACQUIRED_AT),
        )
        for borrower in Borrower:
            unchanged = analyze(borrower, ACQUIRED_AT, 0.0)
            loss = analyze(borrower, ACQUIRED_AT, -0.5)
            gain = analyze(borrower, ACQUIRED_AT, 1.0)
            self.assertEqual(loss.stressed_pct, unchanged.observed_pct * 2)
            self.assertEqual(gain.stressed_pct, unchanged.observed_pct / 2)
            self.assertEqual(loss.persistence, gain.persistence)
            self.assertEqual(unchanged.gap_pp, gain.gap_pp)
            self.assertEqual(
                unchanged.payload_sha256, observations[0].payload_sha256
            )
            self.assertEqual(unchanged.acquired_at, ACQUIRED_AT)

    def test_index(self) -> None:
        rates = (
            Decimal("10"),
            Decimal("-10"),
            Decimal("0"),
            Decimal("0"),
            Decimal("1"),
        )
        self.assertEqual(
            growth_index(rates),
            (
                Decimal("110"),
                Decimal("99"),
                Decimal("99"),
                Decimal("99"),
                Decimal("99.99"),
            ),
        )
        for invalid in (
            rates[:4],
            (Decimal("-100"),) * 5,
            (Decimal("NaN"),) * 5,
        ):
            with self.assertRaises(ValueError):
                growth_index(invalid)
        with self.assertRaises(ValueError):
            replay_weo(bytes(121784), WEO_ACQUIRED_AT)

    def test_rejections(self) -> None:
        for cutoff in (
            datetime(2026, 12, 30),
            ACQUIRED_AT - timedelta(seconds=1),
        ):
            with self.assertRaises(ValueError):
                analyze(Borrower.PRIVATE, cutoff, 0.0)
        for shock in (-1.0, -0.5001, 1.01, math.nan, math.inf, True):
            with self.assertRaises(ValueError):
                analyze(Borrower.PRIVATE, ACQUIRED_AT, shock)
        for payload in (b"", bytes(10805)):
            with self.assertRaises(ValueError):
                replay_bis(payload)


if __name__ == "__main__":
    unittest.main()
