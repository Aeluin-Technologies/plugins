"""Measure delivery to a single local replica, without network or external state."""

import gzip
import hashlib
import os
import socket
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def _normalize(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
    if (
        "__pycache__" in Path(info.name).parts
        or "site-packages" in Path(info.name).parts
    ):
        return None
    info.uid = info.gid = info.mtime = 0
    info.uname = info.gname = ""
    return info


def package(image: Path, sources: list[tuple[Path, str]]) -> None:
    """Archive fixed runfiles with common gzip settings and normalized metadata."""
    with (
        image.open("xb") as file,
        gzip.GzipFile(
            filename="", mode="wb", fileobj=file, compresslevel=1, mtime=0
        ) as compressed,
        tarfile.open(fileobj=compressed, mode="w|") as archive,
    ):
        for path, target in sources:
            archive.add(
                path.resolve(strict=True), arcname=target, filter=_normalize
            )


def _identity(path: Path) -> bytes:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").digest()


def _send(channel: socket.socket, source: Path, identity: bytes) -> int:
    channel.sendall(identity)
    status = channel.recv(1)
    sent = 0
    if status == b"M":
        with source.open("rb") as file:
            while data := file.read(262144):
                channel.sendall(data)
                sent += len(data)
    elif status != b"H":
        raise ValueError("invalid delivery response")
    channel.shutdown(socket.SHUT_WR)
    return sent


def deliver(source: Path, replica: Path) -> int:
    """Return payload bytes sent, excluding the 32-byte identity and one-byte reply."""
    size = source.stat().st_size
    if not 0 < size <= 384 * 1024**2:
        raise ValueError("delivery outside the archive budget")
    identity = _identity(source)
    with ThreadPoolExecutor(max_workers=1) as pool:
        sender, receiver = socket.socketpair()
        with sender, receiver:
            sender.settimeout(30)
            receiver.settimeout(30)
            task = pool.submit(_send, sender, source, identity)
            received = bytearray()
            while len(received) < 32:
                block = receiver.recv(32 - len(received))
                if not block:
                    raise ValueError("truncated identity")
                received.extend(block)
            count = 0
            if replica.exists():
                receiver.sendall(b"H")
            else:
                receiver.sendall(b"M")
                with replica.open("xb") as file:
                    while data := receiver.recv(262144):
                        count += len(data)
                        if count > size:
                            raise ValueError("excess payload")
                        file.write(data)
                    file.flush()
                    os.fsync(file.fileno())
            if task.result() != count or bytes(received) != _identity(replica):
                raise ValueError("replica failed integrity check")
            return count
