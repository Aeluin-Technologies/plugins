"""Verify every content-addressed layer, including content hidden by whiteouts."""

import hashlib
import sys
import tarfile
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, Field


class Descriptor(BaseModel):
    """Only content-addressed files in this OCI layout can be read."""

    digest: str = Field(pattern=r"^sha256:[a-f0-9]{64}$")
    size: int = Field(ge=0)

    def verify(self, layout: Path) -> Path:
        """Check blob integrity before parsing any content."""
        path = layout / "blobs" / "sha256" / self.digest.removeprefix("sha256:")
        assert path.stat().st_size == self.size
        with path.open("rb") as stream:
            assert (
                hashlib.file_digest(stream, "sha256").hexdigest()
                == self.digest[7:]
            )
        return path


class Index(BaseModel):
    manifests: tuple[Descriptor]


class Manifest(BaseModel):
    config: Descriptor
    layers: tuple[Descriptor, ...] = Field(min_length=1)


class Settings(BaseModel):
    user: str = Field(alias="User")
    command: tuple[str, ...] = Field(alias="Entrypoint")


class Runtime(BaseModel):
    architecture: str
    config: Settings


_ADMIN = "contentieux_administratif"
_PROPOSALS = {
    "economics": {"handlers.py", "nowcast.py", "selection.py"}
    | {
        f"{package}/{module}.py"
        for package, names in {
            "abm": "__init__ contrast proposals scenarios trajectory",
            "dsge": "__init__ equilibrium euro_area new_york",
            "energy": "__init__ composition equilibrium gecon inference proposals",
            "forecasts": "__init__ autoregression evaluation extensions nowcasting",
            "heterogeneity": "__init__ calibration equilibrium fiscal households",
            "networks": "__init__ balances demography figaro fiscal france generations production proposals",
            "qpm": "__init__ institutions projection union",
            "sdmx": "__init__ eurostat observations rtd structure",
        }.items()
        for module in names.split()
    },
    _ADMIN: {
        "litigation/__init__.py",
        "litigation/dossier.py",
        "litigation/evidence.py",
        "pipelines/evidence.py",
    },
    "law": {"pipelines/cases.py"},
    "utils": {"pipelines/proposals.py"},
}
_FORBIDDEN = {
    "galadril_plugin_clients",
    "galadril_mcp_service",
    "galadril_mcp_core",
    "galadril_scribe",
    "ray",
    "httpx",
    "cryptography",
    "fastapi",
}


HANDLERS = {
    "economics.forecast": "handlers.forecast",
    "economics.monetary": "handlers.monetary",
    "economics.fiscal": "handlers.fiscal",
    "economics.algorithm.beforeit_scenario": "abm.proposals.scenario",
    "economics.algorithm.beforeit_rule": "abm.proposals.rule",
    "economics.nowcast": "nowcast.nowcast",
    "economics.figaro": "networks.proposals.propagate",
    "economics.energy": "energy.proposals.compare",
}


class _Binding(BaseModel):
    proposal: str | None = None


class _Economics(BaseModel):
    id: str
    version: str
    bindings: dict[str, _Binding]


def check_economics(raw: bytes) -> None:
    """Check all entrypoints without importing anything from the image."""
    package = _Economics.model_validate_json(raw)
    assert package.id == "economics" and package.version == "0.1.0"
    assert {
        key: binding.proposal
        for key, binding in package.bindings.items()
        if binding.proposal is not None
    } == {
        key: "galadril_plugins.economics." + path
        for key, path in HANDLERS.items()
    }


def inspect_image(layout: Path, plugin: str, kind: str, machine: str) -> None:
    """Prove the inventory of one executable and each of its dependencies."""
    (entry,) = Index.model_validate_json(
        (layout / "index.json").read_bytes()
    ).manifests
    manifest = Manifest.model_validate_json(entry.verify(layout).read_bytes())
    runtime = Runtime.model_validate_json(
        manifest.config.verify(layout).read_bytes()
    )
    assert runtime.architecture == machine
    assert runtime.config.command == ("/app",)
    assert runtime.config.user == (
        "1000:1000" if kind == "service" else "65532:65532"
    )
    inventory: dict[str, set[str]] = {}
    required = {"app", "usr/bin/python3.13"}
    numeric = (
        {
            "site-packages/numpy/__init__.py",
            "site-packages/scipy/__init__.py",
            "usr/lib/libz.so.1",
            "usr/share/licenses/zlib/LICENSE",
        }
        if plugin == "economics"
        else set[str]()
    )
    for layer in manifest.layers:
        with tarfile.open(layer.verify(layout), mode="r|*") as archive:
            for member in archive:
                path = PurePosixPath(member.name)
                assert not path.is_absolute() and ".." not in path.parts
                if str(path) in required:
                    assert member.isfile() and member.mode & 0o111
                    required.remove(str(path))
                if str(path) in numeric:
                    assert member.isfile() and member.size > 0
                    numeric.remove(str(path))
                if plugin == "economics" and "galadril_plugins" in path.parts:
                    assert member.isfile() or member.isdir(), path
                    if (
                        str(path)
                        == "site-packages/galadril_plugins/economics/plugin.json"
                    ):
                        assert member.isfile() and member.size <= 256 * 1024
                        stream = archive.extractfile(member)
                        assert stream is not None
                        check_economics(stream.read())
                if kind == "proposal":
                    assert not _FORBIDDEN.intersection(path.parts), path
                    if "galadril_plugin_runtime" in path.parts:
                        assert path.name not in {
                            "credentials.py",
                            "ingestion.py",
                            "instances.py",
                            "telemetry.py",
                        }
                    assert path.suffix != ".whl", path
                if member.isfile() and "galadril_plugins" in path.parts:
                    package, *resource = path.parts[
                        path.parts.index("galadril_plugins") + 1 :
                    ]
                    observed = inventory.setdefault(package, set())
                    if plugin == "economics":
                        assert path.parts[:2] == (
                            "site-packages",
                            "galadril_plugins",
                        )
                        assert "/".join(resource) not in observed
                    observed.add("/".join(resource))
    assert not required, required
    assert not numeric, numeric
    expected = {plugin, "law"} if plugin == _ADMIN else {plugin}
    assert inventory.keys() == expected, inventory.keys()
    if kind == "proposal":
        minimal = {"__init__.py", "plugin.json"}
        if plugin == _ADMIN:
            assert inventory["law"] == minimal
        files = minimal | _PROPOSALS[plugin]
        if plugin != "economics":
            files.add("pipelines/__init__.py")
        assert inventory[plugin] == files, files.symmetric_difference(
            inventory[plugin]
        )
    else:
        if plugin == _ADMIN:
            assert {"plugin.json", "ontologies/core.gol"} <= inventory["law"]
            assert not any(
                name.startswith(("latex/", "research/"))
                for name in inventory["law"]
            )
        assert "plugin.json" in inventory[plugin]
        assert (
            "mcp_provider.py" if kind == "mcp" else "service.py"
        ) in inventory[plugin]


if __name__ == "__main__":
    inspect_image(Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4])
