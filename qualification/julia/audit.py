"""Remote-only review of pinned Julia trees. No file extraction or code loading."""

from __future__ import annotations

import gzip
import io
import re
import tarfile
from hashlib import sha1, sha256
from http.client import HTTPSConnection
from pathlib import Path

_MIB = 1024 * 1024
_LIMIT = 32 * _MIB
# This tree includes model fixtures. Its gzip trailer declares 22,731,776
# uncompressed bytes, within the normal per-package expansion limit.
_MACRO_TREE = "159c04bc569300a59aeb1ab096231b6c134b2ead"
_MACRO_BYTES = 15_959_787


def _object(kind: str, data: bytes) -> bytes:
    # Julia General records Git's SHA-1 object identifiers. Bazel separately
    # verifies SHA-256 transport digests before materializing any test input.
    return sha1(f"{kind} {len(data)}\0".encode() + data).digest()


def tree_hash(archive: tarfile.TarFile) -> str:
    """Compute Git's tree identifier without writing any files or following links."""
    trees: dict[str, dict[str, bytes]] = {"": {}}
    seen: set[str] = set()
    for entry in archive:
        name = re.sub(r"^\./", "", entry.name).rstrip("/")
        if not name and entry.isdir():
            continue
        if name in seen or {"..", ".", ""}.intersection(name.split("/")):
            raise ValueError("ambiguous archive entry")
        seen.add(name)
        if entry.isdir():
            continue
        parent, _, leaf = name.rpartition("/")
        if entry.issym():
            mode = "120000"
            data = entry.linkname.encode()
        elif entry.isfile() and entry.size <= 64 * _MIB:
            stream = archive.extractfile(entry)
            if stream is None:
                raise ValueError("missing file contents")
            data = stream.read()
            mode = "100755" if entry.mode & 0o111 else "100644"
        else:
            raise ValueError("unsupported tar member")
        trees.setdefault(parent, {})[leaf] = (
            f"{mode} {leaf}\0".encode() + _object("blob", data)
        )
        while parent:
            trees.setdefault(parent, {})
            parent = parent.rpartition("/")[0]
    for name in sorted(trees, key=len, reverse=True):
        content = b"".join(trees[name][leaf] for leaf in sorted(trees[name]))
        tree = _object("tree", content)
        if not name:
            return tree.hex()
        parent, _, leaf = name.rpartition("/")
        trees[parent][leaf + "/"] = f"40000 {leaf}\0".encode() + tree
    raise ValueError("missing root")


def review() -> None:
    """Verify repository-pinned trees in memory with bounded, public GET requests."""
    budget = _LIMIT
    connection = HTTPSConnection("storage.julialang.net", timeout=20)
    try:
        for record in (
            Path(__file__).with_name("sources.tsv").read_text().splitlines()
        ):
            name, uuid, tree = record.split("\t")
            if not re.fullmatch(r"[a-f0-9]{40}", tree):
                raise ValueError("bad tree identifier")
            if uuid == "artifact":
                route = "/artifact/"
            elif re.fullmatch(
                r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", uuid
            ):
                route = "/package/" + uuid + "/"
            else:
                raise ValueError("bad package identifier")
            connection.request("GET", route + tree)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError(f"{name} returned HTTP {response.status}")
                limit = min(
                    budget, _MACRO_BYTES if tree == _MACRO_TREE else 8 * _MIB
                )
                payload = response.read(limit + 1)
                if len(payload) > limit:
                    raise ValueError(f"review budget exceeded at {name}")
                if tree == _MACRO_TREE and len(payload) != _MACRO_BYTES:
                    raise ValueError("unexpected MacroModelling archive size")
                budget -= len(payload)
            with gzip.GzipFile(fileobj=io.BytesIO(payload)) as source:
                raw = source.read(64 * _MIB + 1)
            if len(raw) > 64 * _MIB:
                raise ValueError("expanded package too large")
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
                if tree_hash(archive) != tree:
                    raise ValueError(f"tree mismatch for {name}")
                if "deps/build.jl" in archive.getnames():
                    print("REVIEW_BUILD", name)
                if "Artifacts.toml" in archive.getnames():
                    print("REVIEW_ARTIFACTS", name)
            print(
                "VERIFIED",
                name,
                tree,
                sha256(payload).hexdigest(),
                len(payload),
                flush=True,
            )
    finally:
        connection.close()


if __name__ == "__main__":
    review()
