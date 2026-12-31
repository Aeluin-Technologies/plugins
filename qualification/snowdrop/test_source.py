"""Reject edited source and plausible-looking invalid equilibrium candidates."""

import unittest
from dataclasses import dataclass

import numpy as np
from replication import Matrix, Solution, compare
from source import extract, verify


@dataclass(frozen=True)
class _Invalid:
    warning: bool

    def solve_quadratic_equation(
        self,
        F: Matrix,
        C: Matrix,
        L: Matrix,
        c: Matrix,
        psi: Matrix,
        /,
        N: int,
        TOLERANCE: float,
    ) -> Solution:
        if self.warning:
            print("did not converge")
        return np.zeros_like(F), c, psi, F, C


class KernelSource(unittest.TestCase):
    def test_digest_gate(self) -> None:
        for payload in (b"", b"x" * 11340, b"x" * 11341):
            with self.assertRaises(ValueError):
                extract(payload)
        with self.assertRaises(ValueError):
            verify(b"x" * 3170)

    def test_warning(self) -> None:
        with self.assertRaisesRegex(ValueError, "warning"):
            compare(_Invalid(True), 2.0)

    def test_invalid_solution(self) -> None:
        with self.assertRaisesRegex(ValueError, "Disagreement"):
            compare(_Invalid(False), 2.0)


if __name__ == "__main__":
    unittest.main()
