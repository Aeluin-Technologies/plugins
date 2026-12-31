"""Research-only native reference execution on content-pinned inputs."""

import re
import shutil
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from runtime import install, unpack

_SCRIPTS = {
    "beforeit": "qualify.jl",
    "eu27": "eu27.jl",
    "small_states": "small_states.jl",
    "scenario": "simulate.jl",
    "multiseed": "multiseed.jl",
    "micro": "micro.jl",
    "fine": "fine.jl",
    "widened": "widened.jl",
    "widened_fr": "widened_fr.jl",
    "widened_it": "widened_it.jl",
    "abcredit": "qualify_credit.jl",
    "macro": "macro.jl",
    "frbny": "frbny.jl",
}


_EU27 = frozenset(
    f"{code}.jld2"
    for code in "AT BE BG CY CZ DE DK EE EL ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()
)


def classify(name: str, profile: str) -> Path:
    """Map a repository archive name to its unique installation directory."""
    if profile not in _SCRIPTS:
        raise ValueError("unknown qualification profile")
    if profile in ("eu27", "small_states") and name in _EU27:
        return Path("data") / name
    if profile in (
        "beforeit",
        "multiseed",
        "micro",
        "scenario",
        "fine",
        "widened",
        "widened_fr",
        "widened_it",
    ) and name in (
        "FR.jld2",
        "IT.jld2",
    ):
        return Path("data") / name
    if re.fullmatch(r"[a-f0-9]{40}\.tar\.gz", name):
        return Path("depot/artifacts") / name.removesuffix(".tar.gz")
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*\.tar\.gz", name):
        return Path("packages") / name.removesuffix(".tar.gz")
    raise ValueError("unknown qualification file")


def headless_entrypoint(source: bytes) -> bytes:
    """Specialize only the module's plotting and packet imports for this commit."""
    if sha256(source).hexdigest() != (
        "892bd57378650bd1cbca95db62662438bda46ef3623ec2e3f5f16763163fd0b1"
    ):
        raise ValueError("unapproved FRBNY entry point")
    lines = source.splitlines(keepends=True)
    return b"".join(
        line.replace(
            b"using StateSpaceRoutines, StatsPlots",
            b"using StateSpaceRoutines, ColorTypes",
        )
        for line in lines
        if not line.startswith((b'    include("plot/', b'    include("packet/'))
    )


def build_hdf5(binary: Path, env: dict[str, str], script: Path) -> None:
    """Generate HDF5 0.16.16's JLL binding from the reviewed offline build script."""
    if sha256(script.read_bytes()).hexdigest() != (
        "75a583b570bcd33f95d02a41967cbab5ad426236d6bbcabdb7c6f59d2a2865af"
    ):
        raise ValueError("unapproved HDF5 build script")
    subprocess.run(
        [binary, "--startup-file=no", "--history-file=no", script],
        cwd=script.parent,
        env=env,
        timeout=30,
        check=True,
    )


def execute(
    root: Path,
    profile: str,
    runtime: Path,
    files: list[Path],
    arguments: tuple[str, ...] = (),
) -> str:
    """Execute one fixed qualification script with only its pinned package set."""
    name = _SCRIPTS[profile]
    (script,) = [file for file in files if file.name == name]
    binary, env = install(root, runtime)
    env["JULIA_LOAD_PATH"] = f"{root / 'packages'}:@stdlib"
    for file in files:
        if profile == "frbny" and file.name == "Project.toml":
            package = root / "packages/DSGE"
            package.parent.mkdir(exist_ok=True)
            shutil.copytree(
                file.absolute().parent, package, copy_function=shutil.copyfile
            )
            entry = package / "src/DSGE.jl"
            entry.write_bytes(headless_entrypoint(entry.read_bytes()))
            continue
        if file.suffix == ".jl":
            continue
        target = root / classify(file.name, profile)
        if file.suffix == ".jld2":
            env["ABM_" + file.stem] = str(file.absolute())
        else:
            unpack(file, target)
    if profile == "frbny":
        build_hdf5(binary, env, root / "packages/HDF5/deps/build.jl")
    result = subprocess.run(
        [
            binary,
            "--startup-file=no",
            "--history-file=no",
            "--compiled-modules=no",
            *(["-O1", "--heap-size-hint=1500M"] if profile == "frbny" else []),
            script.absolute(),
            *arguments,
        ],
        env=env,
        cwd=root,
        timeout=500,
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    print(result.stdout, end="")
    result.check_returncode()
    return result.stdout


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        execute(
            Path(directory),
            sys.argv[1],
            Path(sys.argv[2]),
            list(map(Path, sys.argv[3:])),
        )
