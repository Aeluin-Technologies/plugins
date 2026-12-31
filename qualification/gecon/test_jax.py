"""Run the NumPyro distribution through JAX differentiation on CPU."""

import unittest

from differential import check, sample
from jax_adapter import compiled


class JaxTest(unittest.TestCase):
    def test_derivatives(self) -> None:
        data = sample()
        print("NumPyro + JAX", check(data, compiled(data)))


if __name__ == "__main__":
    unittest.main(argv=["test_jax"])
