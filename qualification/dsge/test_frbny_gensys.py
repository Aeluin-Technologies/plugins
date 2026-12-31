"""Reject malformed native outputs and nonunique equilibria."""

import unittest
from struct import pack_into

from frbny_gensys import compare


class NativeQualification(unittest.TestCase):
    def test_bad_output(self) -> None:
        for output in ("", "0\t1\n1\n0\n1", "1\t1\n1\n0\n1"):
            with self.assertRaises(ValueError):
                compare(output, bytes(75296))

    def test_augmented_stride_and_rejection(self) -> None:
        data = bytearray(75296)
        pack_into("<d", data, 58496 + 8 * (84 * 23 + 67), 0.125)
        initial = (
            "1\t1\n"
            + "0\t" * (68**2 - 1)
            + "0\n"
            + "0\t" * 67
            + "0\n"
            + "0\t" * (68 * 24 - 1)
        )
        self.assertEqual(
            compare(initial + "0.125", bytes(data)), (0.0, 0.0, 0.0)
        )
        for value in ("0.10", "nan", "inf"):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                compare(initial + value, bytes(data))


if __name__ == "__main__":
    unittest.main()
