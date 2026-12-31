"""Reject input substitutions and incorrect input-output normalization."""

import unittest

from replication import normalize, replicate, unit_cost


class StaticInputs(unittest.TestCase):
    def test_ces(self) -> None:
        self.assertAlmostEqual(unit_cost((0.2, 0.8), (2.0, 2.0), 0.4), 2.0)
        self.assertAlmostEqual(unit_cost((0.5, 0.5), (1.0, 4.0), 0.5), 2.25)
        with self.assertRaises(ValueError):
            unit_cost((0.5, 0.5), (1.0, 0.0), 0.4)

    def test_digest(self) -> None:
        for bad in (b"", b"x" * 55985):
            with self.assertRaises(ValueError):
                replicate(bad, b"")

    def test_weights(self) -> None:
        self.assertEqual(normalize((1, 2, 1)), (0.25, 0.5, 0.25))
        for bad in ((), (0, 0), (-1, 4)):
            with self.assertRaises(ValueError):
                normalize(bad)


if __name__ == "__main__":
    unittest.main()
