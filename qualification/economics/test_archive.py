"""Registry review archives must never carry engine code or mutable inputs."""

import unittest
from importlib.resources import files
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from review_archive import submission


class SubmissionTest(unittest.TestCase):
    def test_inert_reproducible_subset_and_missing_skill(self) -> None:
        resources = (
            "plugin.json",
            "ontologies/macro.gol",
            "skills/review/README.md",
        )
        package = files("galadril_plugins.economics")
        with TemporaryDirectory() as work:
            wheel = Path(work) / "fixture.whl"
            with ZipFile(wheel, "w") as archive:
                for path in (*resources[:2], "handlers.py"):
                    archive.writestr(
                        "galadril_plugins/economics/" + path,
                        package.joinpath(path).read_bytes(),
                    )
            with self.assertRaises(ValueError):
                submission(wheel)
            with ZipFile(wheel, "a") as archive:
                archive.writestr(
                    "galadril_plugins/economics/" + resources[2],
                    package.joinpath(resources[2]).read_bytes(),
                )
            data = submission(wheel)
            self.assertEqual(data, submission(wheel))
            with ZipFile(BytesIO(data)) as review:
                self.assertEqual(review.namelist(), sorted(resources))
                for name in resources:
                    self.assertEqual(
                        review.read(name), package.joinpath(name).read_bytes()
                    )


if __name__ == "__main__":
    unittest.main()
