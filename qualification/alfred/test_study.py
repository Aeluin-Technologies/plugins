"""Offline behavior checks for annual revision evidence."""

import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from study import growth, rolling, run


class VintageTests(unittest.TestCase):
    def test_select_same_edition(self) -> None:
        payload = (
            b"observation_date,GDPC1_20240425\n2023-10-01,100\n2024-01-01,101\n"
        )
        self.assertAlmostEqual(growth(payload, date(2024, 4, 25), 1), 1)
        with self.assertRaises(ValueError):
            growth(payload, date(2024, 6, 27), 1)
        with self.assertRaises(ValueError):
            growth(payload, date(2024, 4, 25), 2)

    def test_refuse_malformed_history(self) -> None:
        payload = (
            b"observation_date,GDPC1_20240425\n2023-10-01,100\n2024-01-01,101\n"
        )
        for bad in (
            b"",
            payload + b"2024-01-01,102",
            payload.replace(b"100", b"."),
            payload.replace(b"101", b"0"),
            payload.replace(b"100", b"NaN"),
            payload + b"2024-04-01,102",
        ):
            with self.assertRaises(ValueError):
                growth(bad, date(2024, 4, 25), 1)

    def test_missing_or_changed_capture(self) -> None:
        with TemporaryDirectory() as root:
            directory = Path(root)
            with self.assertRaises(FileNotFoundError):
                run(directory)
            (directory / "2024-04-25.csv").write_bytes(
                b"observation_date,GDPC1_20240425"
            )
            with self.assertRaisesRegex(ValueError, "source drift"):
                run(directory)

    def test_prefix_independence(self) -> None:
        sample = ((1.0, 2.0), (2.0, 1.0), (1.0, 4.0), (1.0, 2.0))
        rows = rolling(sample)
        self.assertEqual(rows[1].bias, 0.0)
        self.assertEqual(rows[1].mae, 1.0)
        self.assertEqual(rows[1].rms, 1.0)
        self.assertEqual(rows[:3], rolling((*sample[:3], (2.0, 5.0)))[:3])
        with self.assertRaises(ValueError):
            rolling(sample[:3])


if __name__ == "__main__":
    unittest.main()
