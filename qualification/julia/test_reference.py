"""Research profile separation and external archive name validation."""

import tempfile
import unittest
from pathlib import Path

from reference import build_hdf5, classify, headless_entrypoint


class ReferenceTests(unittest.TestCase):
    """Fail closed on unintended inputs."""

    def test_external_package_and_artifact(self) -> None:
        self.assertEqual(
            classify("BeforeIT.tar.gz", "beforeit"), Path("packages/BeforeIT")
        )
        digest = "f" * 40
        self.assertEqual(
            classify(f"{digest}.tar.gz", "beforeit"),
            Path("depot/artifacts") / digest,
        )

    def test_hdf5_rejects_modified_build_script(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "build.jl"
            script.write_bytes(b"error()")
            with self.assertRaises(ValueError):
                build_hdf5(Path("unused"), {}, script)

    def test_headless_rejects_modified_entrypoint(self) -> None:
        with self.assertRaises(ValueError):
            headless_entrypoint(b"using StateSpaceRoutines, StatsPlots")

    def test_european_calibrations_are_separate(self) -> None:
        self.assertEqual(classify("DE.jld2", "eu27"), Path("data/DE.jld2"))
        for name, profile in (("DE.jld2", "beforeit"), ("US.jld2", "eu27")):
            with self.assertRaises(ValueError):
                classify(name, profile)

    def test_profile_isolation(self) -> None:
        for name in ("FR.jld2", "IT.jld2", "../bad.tar.gz", "untrusted.jl"):
            with self.assertRaises(ValueError):
                classify(name, "abcredit")


if __name__ == "__main__":
    unittest.main()
