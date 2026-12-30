"""Isolated test of the two authored GCN optimization programs."""

import sys
import unittest

from galadril_plugins.economics.energy import Model


def _offline(event: str, _args: tuple[object, ...]) -> None:
    if event in {
        "socket.connect",
        "socket.sendto",
        "socket.sendmsg",
        "socket.getaddrinfo",
        "socket.gethostbyname",
        "socket.gethostbyaddr",
        "socket.getnameinfo",
    }:
        raise PermissionError("offline scientific test")


class Replication(unittest.TestCase):
    """Derive, evaluate, then perturb the competitive import condition."""

    def test_derivation(self) -> None:
        from worker import derive

        sys.addaudithook(_offline)
        with self.assertRaises(PermissionError):
            sys.audit("socket.connect", None, ("127.0.0.1", 1))
        base = derive(Model())
        candidate = derive(Model(eta=0.1))
        self.assertEqual(candidate.equations, base.equations + 2)
        for result in (base, candidate):
            self.assertLess(result.max_residual, 1.0e-8)
            self.assertLess(result.steady_error, 1.0e-8)
        self.assertEqual(base.fuel_conditions, 0)
        self.assertEqual(candidate.fuel_conditions, 1)
        self.assertGreater(candidate.duplicate_error, 1.0e-3)
        print(base, candidate)


if __name__ == "__main__":
    unittest.main()
