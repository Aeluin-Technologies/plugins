"""Integrity and negative controls for the reviewed numerical kernels."""

import unittest

import numpy as np
from differential import maximum, verify


class Controls(unittest.TestCase):
    def test_refuse_substitution(self) -> None:
        with self.assertRaises(ValueError):
            verify(b"not the approved source")

    def test_nonfinite_or_broadcast(self) -> None:
        for value in (np.array([[float("nan")]]), np.ones((2, 1))):
            with self.assertRaises(ValueError):
                maximum(value, np.ones((1, 1)))


if __name__ == "__main__":
    unittest.main()
