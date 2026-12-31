"""Compare the differentiated and compiled CPU kernels."""

import unittest

from cpu_adapters import compiled, symbolic
from differential import check, sample


class KernelTest(unittest.TestCase):
    def test_derivatives(self) -> None:
        data = sample()
        print("SymPy", check(data, symbolic(data)))
        print("Numba", check(data, compiled(data)))


if __name__ == "__main__":
    unittest.main(argv=["test_symbolic"])
