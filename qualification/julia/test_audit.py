"""Remote metadata inspection never executes or extracts dependency code."""

import io
import tarfile
import unittest

from audit import tree_hash


class TreeTests(unittest.TestCase):
    """Characterize Git's tree encoding and reject ambiguous paths."""

    def test_empty_tree(self) -> None:
        with tarfile.open(fileobj=io.BytesIO(bytes(10240))) as archive:
            self.assertEqual(
                tree_hash(archive), "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
            )

    def test_duplicate_entry(self) -> None:
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w") as archive:
            for _ in range(2):
                archive.addfile(tarfile.TarInfo("Project.toml"))
        data.seek(0)
        with (
            tarfile.open(fileobj=data) as archive,
            self.assertRaises(ValueError),
        ):
            tree_hash(archive)


if __name__ == "__main__":
    unittest.main()
