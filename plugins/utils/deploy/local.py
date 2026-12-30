"""Provision an isolated operator development directory without rotating keys."""

import os
import stat
import sys
from pathlib import Path

from galadril_plugins.utils.provision import initialize, initialize_tracking


def _directory(path: Path) -> None:
    if path.is_symlink():
        raise ValueError("Operator directory cannot be a symbolic link")
    path.mkdir(exist_ok=True, mode=0o700)
    path.chmod(0o700)


def _catalog(path: Path, initial: bytes) -> None:
    try:
        with path.open("xb") as target:
            target.write(initial)
    except FileExistsError:
        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid catalog path") from None


def _keys(path: Path) -> None:
    if not path.exists():
        initialize(path)
        return
    _directory(path)
    for filename in ("service-key", "keyring.json", "tracking-key"):
        file = path / filename
        if (
            filename == "tracking-key"
            and not file.exists()
            and not file.is_symlink()
        ):
            initialize_tracking(path)
        info = file.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("Expected private regular key files")


def prepare(root: Path, uid: int) -> None:
    """Retain prior approvals and private state when upgrading an installation."""
    _directory(root)
    _directory(root / "data")
    _keys(root / "private")
    _catalog(root / "executable-capabilities.json", b'{"capabilities":[]}\n')
    _catalog(root / "extension-services.json", b'{"version":1,"services":[]}\n')
    if uid == 0:
        for path in (root, *root.rglob("*")):
            if path.is_symlink() or (
                path.is_file() and path.stat().st_nlink != 1
            ):
                raise ValueError("Refusing shared deployment files")
            os.chown(path, 1000, 1000, follow_symlinks=False)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), os.getuid())
