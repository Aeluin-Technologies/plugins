"""Integrity, image composition and cache semantics for the transport experiment."""

import tempfile
import unittest
from pathlib import Path

from delivery import deliver, package


class DeliveryTests(unittest.TestCase):
    def test_cold_warm_and_corrupt(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source, replica = folder / "source", folder / "replica"
            source.write_bytes(b"01234567" * 51200)
            self.assertEqual(deliver(source, replica), 409600)
            self.assertEqual(source.read_bytes(), replica.read_bytes())
            self.assertEqual(deliver(source, replica), 0)
            replica.write_bytes(b"01234567" * 51199 + b"badbytes")
            with self.assertRaises(ValueError):
                deliver(source, replica)

    def test_reproducible_archive(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source = folder / "workload.py"
            source.write_text("print(1)")
            images = [folder / "a", folder / "b"]
            for image in images:
                package(image, [(source, "workload.py")])
            self.assertEqual(images[0].read_bytes(), images[1].read_bytes())


if __name__ == "__main__":
    unittest.main()
